"""Database service for Aurora PostgreSQL with pgvector support."""

import asyncpg
import os
import json
from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta
from uuid import UUID
import logging

from ..models.internal_models import LearningPath, CacheEntry, HybridMatchResult
from ..utils.secrets_utils import get_database_credentials
from ..utils import normalize_url

logger = logging.getLogger(__name__)


class DatabaseService:
    """Aurora PostgreSQL database service with connection pooling."""

    def __init__(
        self,
        host: Optional[str] = None,
        port: int = 5432,
        database: str = "learning_matcher",
        user: Optional[str] = None,
        password: Optional[str] = None,
        min_pool_size: int = 2,
        max_pool_size: int = 10,
        use_secrets_manager: bool = True,
    ):
        """
        Initialize database service.

        Args:
            host: Database hostname (defaults to DB_HOST env var or Secrets Manager)
            port: Database port
            database: Database name
            user: Database user (defaults to Secrets Manager)
            password: Database password (defaults to Secrets Manager)
            min_pool_size: Minimum connection pool size
            max_pool_size: Maximum connection pool size
            use_secrets_manager: Fetch credentials from Secrets Manager (default: True)
        """
        self.use_secrets_manager = use_secrets_manager and os.environ.get("DB_SECRET_ARN")

        # If using Secrets Manager, credentials will be fetched during connect()
        # Otherwise use provided values or environment variables
        if not self.use_secrets_manager:
            self.host = host or os.environ.get("DB_HOST")
            self.port = port
            self.database = database
            self.user = user or os.environ.get("DB_USER", "dbadmin")
            self.password = password or os.environ.get("DB_PASSWORD")
        else:
            # Credentials will be fetched from Secrets Manager
            self.host = None
            self.port = port
            self.database = database
            self.user = None
            self.password = None

        self.min_pool_size = min_pool_size
        self.max_pool_size = max_pool_size
        self._pool: Optional[asyncpg.Pool] = None

    async def connect(self) -> None:
        """Create connection pool."""
        if self._pool is None:
            # Fetch credentials from Secrets Manager if enabled
            if self.use_secrets_manager:
                logger.info("Fetching database credentials from Secrets Manager")
                creds = get_database_credentials()
                self.host = creds["host"]
                self.port = creds["port"]
                self.database = creds["dbname"]
                self.user = creds["username"]
                self.password = creds["password"]

            logger.info(f"Creating database connection pool to {self.host}")
            self._pool = await asyncpg.create_pool(
                host=self.host,
                port=self.port,
                database=self.database,
                user=self.user,
                password=self.password,
                min_size=self.min_pool_size,
                max_size=self.max_pool_size,
                command_timeout=30,
            )
            logger.info("Database connection pool created successfully")

    async def close(self) -> None:
        """Close connection pool."""
        if self._pool:
            logger.info("Closing database connection pool")
            await self._pool.close()
            self._pool = None

    async def _ensure_connection(self) -> None:
        """Ensure connection pool exists."""
        if self._pool is None:
            await self.connect()

    # ========================================================================
    # Learning Paths Operations
    # ========================================================================

    async def get_learning_path_by_name(self, name: str) -> Optional[LearningPath]:
        """Get learning path by name."""
        await self._ensure_connection()

        query = """
            SELECT id, name, description, keywords, embedding, metadata, created_at, updated_at
            FROM learning_paths
            WHERE name = $1
        """

        row = await self._pool.fetchrow(query, name)
        if row:
            return LearningPath(
                id=row['id'],
                name=row['name'],
                description=row['description'],
                keywords=row['keywords'],
                embedding=row['embedding'],
                metadata=row['metadata'],
                created_at=row['created_at'],
                updated_at=row['updated_at']
            )
        return None

    async def insert_learning_path(
        self,
        name: str,
        description: Optional[str],
        keywords: List[str],
        embedding: Optional[List[float]],
        metadata: Optional[Dict[str, Any]] = None
    ) -> UUID:
        """Insert new learning path and return ID."""
        await self._ensure_connection()

        query = """
            INSERT INTO learning_paths (name, description, keywords, embedding, metadata)
            VALUES ($1, $2, $3, $4, $5)
            ON CONFLICT (name) DO UPDATE
            SET description = EXCLUDED.description,
                keywords = EXCLUDED.keywords,
                embedding = EXCLUDED.embedding,
                metadata = EXCLUDED.metadata,
                updated_at = NOW()
            RETURNING id
        """

        result = await self._pool.fetchval(
            query,
            name,
            description,
            keywords,
            embedding,
            metadata or {}
        )

        logger.info(f"Inserted/updated learning path: {name} (ID: {result})")
        return result

    async def get_all_learning_paths(self) -> List[LearningPath]:
        """Get all learning paths."""
        await self._ensure_connection()

        query = """
            SELECT id, name, description, keywords, embedding, metadata, created_at, updated_at
            FROM learning_paths
            ORDER BY name
        """

        rows = await self._pool.fetch(query)
        return [
            LearningPath(
                id=row['id'],
                name=row['name'],
                description=row['description'],
                keywords=row['keywords'],
                embedding=row['embedding'],
                metadata=row['metadata'],
                created_at=row['created_at'],
                updated_at=row['updated_at']
            )
            for row in rows
        ]

    # ========================================================================
    # Content Cache Operations
    # ========================================================================

    async def get_cache_by_url(self, url: str) -> Optional[CacheEntry]:
        """Get cached content by URL (with URL normalization for consistent lookups)."""
        await self._ensure_connection()

        # Normalize URL for consistent cache lookups
        logger.info(f"[CACHE-GET] Original URL: {url}")
        try:
            normalized_url = normalize_url(url)
            logger.info(f"[CACHE-GET] Normalized URL: {normalized_url}")
        except ValueError as e:
            logger.warning(f"[CACHE-GET] URL normalization ValueError for {url}: {e}")
            normalized_url = url  # Fall back to original URL
        except Exception as e:
            logger.error(f"[CACHE-GET] Unexpected normalization error for {url}: {e}", exc_info=True)
            normalized_url = url  # Fall back to original URL

        query = """
            SELECT id, url, url_hash, content_type, metadata, embedding, matches,
                   suggested_new_path, extraction_timestamp, cache_expires_at,
                   processing_time_ms, extraction_confidence, created_at, updated_at
            FROM content_cache
            WHERE url = $1 AND cache_expires_at > NOW()
        """

        logger.info(f"[CACHE-GET] Querying database with: {normalized_url}")
        row = await self._pool.fetchrow(query, normalized_url)

        if row:
            logger.info(f"[CACHE-GET] FOUND cache entry for: {normalized_url}")
        else:
            logger.warning(f"[CACHE-GET] NO cache entry found for: {normalized_url}")
        if row:
            # Parse JSONB fields (PostgreSQL returns them as strings when using fetchrow)
            metadata = json.loads(row['metadata']) if isinstance(row['metadata'], str) else row['metadata']
            matches = json.loads(row['matches']) if isinstance(row['matches'], str) else row['matches']
            suggested_new_path = json.loads(row['suggested_new_path']) if row['suggested_new_path'] and isinstance(row['suggested_new_path'], str) else row['suggested_new_path']

            # Parse embedding vector (stored as text representation of array)
            embedding = json.loads(row['embedding']) if isinstance(row['embedding'], str) else row['embedding']

            return CacheEntry(
                id=row['id'],
                url=row['url'],
                url_hash=row['url_hash'],
                content_type=row['content_type'],
                metadata=metadata,
                embedding=embedding,
                matches=matches,
                suggested_new_path=suggested_new_path,
                extraction_timestamp=row['extraction_timestamp'],
                cache_expires_at=row['cache_expires_at'],
                processing_time_ms=row['processing_time_ms'],
                extraction_confidence=row['extraction_confidence'],
                created_at=row['created_at'],
                updated_at=row['updated_at']
            )
        return None

    async def insert_or_update_cache(
        self,
        url: str,
        content_type: Optional[str],
        metadata: Dict[str, Any],
        embedding: List[float],
        matches: List[Dict[str, Any]],
        suggested_new_path: Optional[Dict[str, Any]],
        processing_time_ms: int,
        extraction_confidence: float,
        cache_days: int = 30
    ) -> UUID:
        """Insert or update cache entry (with URL normalization)."""
        await self._ensure_connection()

        # Normalize URL for consistent cache storage
        logger.info(f"[CACHE-SAVE] Original URL: {url}")
        try:
            normalized_url = normalize_url(url)
            logger.info(f"[CACHE-SAVE] Normalized URL: {normalized_url}")
        except ValueError as e:
            logger.warning(f"[CACHE-SAVE] URL normalization ValueError for {url}: {e}")
            normalized_url = url  # Fall back to original URL
        except Exception as e:
            logger.error(f"[CACHE-SAVE] Unexpected normalization error for {url}: {e}", exc_info=True)
            normalized_url = url  # Fall back to original URL

        extraction_timestamp = datetime.utcnow()
        cache_expires_at = extraction_timestamp + timedelta(days=cache_days)

        # Convert embedding list to PostgreSQL vector format string
        embedding_str = '[' + ','.join(str(x) for x in embedding) + ']'

        query = """
            INSERT INTO content_cache
            (url, content_type, metadata, embedding, matches, suggested_new_path,
             extraction_timestamp, cache_expires_at, processing_time_ms, extraction_confidence)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
            ON CONFLICT (url) DO UPDATE
            SET content_type = EXCLUDED.content_type,
                metadata = EXCLUDED.metadata,
                embedding = EXCLUDED.embedding,
                matches = EXCLUDED.matches,
                suggested_new_path = EXCLUDED.suggested_new_path,
                extraction_timestamp = EXCLUDED.extraction_timestamp,
                cache_expires_at = EXCLUDED.cache_expires_at,
                processing_time_ms = EXCLUDED.processing_time_ms,
                extraction_confidence = EXCLUDED.extraction_confidence,
                updated_at = NOW()
            RETURNING id
        """

        logger.info(f"[CACHE-SAVE] Saving to database with URL: {normalized_url}")
        result = await self._pool.fetchval(
            query,
            normalized_url,
            content_type,
            json.dumps(metadata),
            embedding_str,
            json.dumps(matches),
            json.dumps(suggested_new_path) if suggested_new_path else None,
            extraction_timestamp,
            cache_expires_at,
            processing_time_ms,
            extraction_confidence
        )

        logger.info(f"[CACHE-SAVE] SUCCESS - Cached entry ID: {result}, URL: {normalized_url}, Expires: {cache_expires_at}")
        return result

    # ========================================================================
    # Hybrid Matching Operations
    # ========================================================================

    async def hybrid_match_learning_paths(
        self,
        query_embedding: List[float],
        query_keywords: List[str],
        limit: int = 10
    ) -> List[HybridMatchResult]:
        """
        Execute hybrid vector + keyword matching.

        Args:
            query_embedding: 1024-dimensional embedding vector
            query_keywords: List of keywords for overlap matching
            limit: Maximum number of results to return

        Returns:
            List of hybrid match results sorted by combined score
        """
        await self._ensure_connection()

        # Convert embedding list to PostgreSQL vector format string
        embedding_str = '[' + ','.join(str(x) for x in query_embedding) + ']'

        query = """
            SELECT * FROM hybrid_match_learning_paths($1::vector(1024), $2::TEXT[], $3::INT)
        """

        rows = await self._pool.fetch(query, embedding_str, query_keywords, limit)
        return [
            HybridMatchResult(
                path_id=row['path_id'],
                path_name=row['path_name'],
                path_description=row['path_description'],
                vector_similarity=row['vector_similarity'],
                keyword_overlap=row['keyword_overlap'],
                combined_score=row['combined_score']
            )
            for row in rows
        ]

    # ========================================================================
    # Feedback Operations
    # ========================================================================

    async def insert_feedback(
        self,
        request_id: str,
        url: str,
        learning_path: str,
        confidence_score: Optional[float],
        was_helpful: Optional[bool],
        actual_engagement: Optional[str],
        user_rating: Optional[int]
    ) -> UUID:
        """Insert user feedback."""
        await self._ensure_connection()

        query = """
            INSERT INTO match_feedback
            (request_id, url, learning_path, confidence_score, was_helpful,
             actual_engagement, user_rating)
            VALUES ($1, $2, $3, $4, $5, $6, $7)
            RETURNING id
        """

        result = await self._pool.fetchval(
            query,
            request_id,
            url,
            learning_path,
            confidence_score,
            was_helpful,
            actual_engagement,
            user_rating
        )

        logger.info(f"Recorded feedback for request: {request_id}")
        return result

    # ========================================================================
    # Metrics Operations
    # ========================================================================

    async def insert_api_metrics(
        self,
        request_id: str,
        endpoint: str,
        processing_time_ms: int,
        cache_hit: bool,
        model_tokens_used: Optional[int] = None,
        error_occurred: bool = False,
        error_message: Optional[str] = None
    ) -> UUID:
        """Insert API metrics."""
        await self._ensure_connection()

        query = """
            INSERT INTO api_metrics
            (request_id, endpoint, processing_time_ms, cache_hit, model_tokens_used,
             error_occurred, error_message)
            VALUES ($1, $2, $3, $4, $5, $6, $7)
            RETURNING id
        """

        result = await self._pool.fetchval(
            query,
            request_id,
            endpoint,
            processing_time_ms,
            cache_hit,
            model_tokens_used,
            error_occurred,
            error_message
        )

        logger.debug(f"Recorded metrics for request: {request_id}")
        return result

    # ========================================================================
    # Health Check
    # ========================================================================

    async def health_check(self) -> bool:
        """Verify database connectivity."""
        try:
            await self._ensure_connection()
            result = await self._pool.fetchval("SELECT 1")
            return result == 1
        except Exception as e:
            logger.error(f"Database health check failed: {e}")
            return False

    # ========================================================================
    # Schema Management
    # ========================================================================

    async def execute_sql(self, sql: str) -> str:
        """
        Execute raw SQL statements.

        Args:
            sql: SQL statements to execute

        Returns:
            Result message

        Note: Used primarily for schema initialization.
        """
        await self._ensure_connection()

        try:
            async with self._pool.acquire() as conn:
                # Execute SQL (may contain multiple statements)
                await conn.execute(sql)
                logger.info("SQL executed successfully")
                return "SQL executed successfully"
        except Exception as e:
            logger.error(f"SQL execution failed: {str(e)}", exc_info=True)
            raise
