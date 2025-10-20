"""
Schema Initialization Lambda - One-time database schema setup.

This Lambda is used to initialize the database schema after deployment.
It should be invoked manually once after stack deployment.

Input:
{
    "action": "init_schema"
}

Output:
{
    "status": "success",
    "message": "Database schema initialized successfully",
    "tables_created": ["learning_paths", "content_cache", "match_feedback", "api_metrics"],
    "extensions_created": ["vector", "pg_trgm", "uuid-ossp"],
    "functions_created": ["hybrid_match_learning_paths", "update_updated_at_column"]
}
"""

import json
import os
import sys
from pathlib import Path
import asyncio
import logging
import asyncpg

# Setup logging
logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"))
logger = logging.getLogger(__name__)

# Schema SQL
SCHEMA_SQL = """
-- AI-Powered Learning Path Matcher - Database Schema
-- PostgreSQL 15.5 with pgvector extension

-- ============================================================================
-- Extensions
-- ============================================================================

CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- ============================================================================
-- Table: learning_paths
-- Purpose: Store 159 predefined learning path categories with embeddings
-- ============================================================================

CREATE TABLE IF NOT EXISTS learning_paths (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR(255) UNIQUE NOT NULL,
    description TEXT,
    keywords TEXT[] NOT NULL DEFAULT '{}',
    embedding vector(1024),
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),

    -- Validation constraints
    CONSTRAINT keywords_not_empty CHECK (array_length(keywords, 1) >= 1)
);

-- Indexes for learning_paths
CREATE INDEX IF NOT EXISTS idx_learning_paths_embedding
    ON learning_paths
    USING hnsw (embedding vector_cosine_ops)
    WITH (m = 16, ef_construction = 256);

CREATE INDEX IF NOT EXISTS idx_learning_paths_keywords
    ON learning_paths
    USING GIN (keywords);

CREATE INDEX IF NOT EXISTS idx_learning_paths_name
    ON learning_paths (name);

-- ============================================================================
-- Table: content_cache
-- Purpose: Cache analyzed URL results with embeddings for 30 days
-- ============================================================================

CREATE TABLE IF NOT EXISTS content_cache (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    url TEXT UNIQUE NOT NULL,
    url_hash VARCHAR(64) GENERATED ALWAYS AS (encode(sha256(url::bytea), 'hex')) STORED,
    content_type VARCHAR(50),
    metadata JSONB NOT NULL,
    embedding vector(1024),
    matches JSONB NOT NULL,
    suggested_new_path JSONB,
    extraction_timestamp TIMESTAMP WITH TIME ZONE NOT NULL,
    cache_expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
    processing_time_ms INTEGER,
    extraction_confidence DECIMAL(3,2),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),

    -- Validation constraints
    CONSTRAINT cache_expiry_valid CHECK (cache_expires_at > extraction_timestamp),
    CONSTRAINT extraction_confidence_range CHECK (extraction_confidence >= 0.0 AND extraction_confidence <= 1.0),
    CONSTRAINT processing_time_positive CHECK (processing_time_ms IS NULL OR processing_time_ms > 0)
);

-- Indexes for content_cache
CREATE INDEX IF NOT EXISTS idx_cache_url_hash
    ON content_cache (url_hash);

CREATE INDEX IF NOT EXISTS idx_cache_expires
    ON content_cache (cache_expires_at);

CREATE INDEX IF NOT EXISTS idx_cache_created
    ON content_cache (created_at);

-- ============================================================================
-- Table: match_feedback
-- Purpose: Capture user feedback for continuous improvement
-- ============================================================================

CREATE TABLE IF NOT EXISTS match_feedback (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    request_id VARCHAR(255) NOT NULL,
    url TEXT NOT NULL,
    learning_path VARCHAR(255) NOT NULL,
    confidence_score DECIMAL(3,2),
    was_helpful BOOLEAN,
    actual_engagement VARCHAR(50),
    user_rating INTEGER,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),

    -- Validation constraints
    CONSTRAINT confidence_score_range CHECK (confidence_score IS NULL OR (confidence_score >= 0.0 AND confidence_score <= 1.0)),
    CONSTRAINT user_rating_range CHECK (user_rating IS NULL OR (user_rating >= 1 AND user_rating <= 5)),
    CONSTRAINT feedback_not_empty CHECK (
        was_helpful IS NOT NULL OR
        actual_engagement IS NOT NULL OR
        user_rating IS NOT NULL
    )
);

-- Indexes for match_feedback
CREATE INDEX IF NOT EXISTS idx_feedback_created
    ON match_feedback (created_at);

CREATE INDEX IF NOT EXISTS idx_feedback_learning_path
    ON match_feedback (learning_path);

CREATE INDEX IF NOT EXISTS idx_feedback_request_id
    ON match_feedback (request_id);

-- ============================================================================
-- Table: api_metrics
-- Purpose: Record all API requests for observability and cost tracking
-- ============================================================================

CREATE TABLE IF NOT EXISTS api_metrics (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    request_id VARCHAR(255) UNIQUE NOT NULL,
    endpoint VARCHAR(100),
    processing_time_ms INTEGER,
    cache_hit BOOLEAN DEFAULT FALSE,
    model_tokens_used INTEGER,
    error_occurred BOOLEAN DEFAULT FALSE,
    error_message TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),

    -- Validation constraints
    CONSTRAINT processing_time_positive CHECK (processing_time_ms IS NULL OR processing_time_ms > 0),
    CONSTRAINT error_message_required CHECK (
        (error_occurred = FALSE AND error_message IS NULL) OR
        (error_occurred = TRUE AND error_message IS NOT NULL)
    )
);

-- Indexes for api_metrics
CREATE INDEX IF NOT EXISTS idx_metrics_created
    ON api_metrics (created_at);

CREATE INDEX IF NOT EXISTS idx_metrics_request_id
    ON api_metrics (request_id);

-- ============================================================================
-- Function: hybrid_match_learning_paths
-- Purpose: Optimized hybrid vector similarity + keyword overlap matching
-- ============================================================================

CREATE OR REPLACE FUNCTION hybrid_match_learning_paths(
    query_embedding vector(1024),
    query_keywords TEXT[],
    limit_count INT DEFAULT 10
)
RETURNS TABLE (
    path_id UUID,
    path_name VARCHAR(255),
    path_description TEXT,
    vector_similarity FLOAT,
    keyword_overlap FLOAT,
    combined_score FLOAT
)
LANGUAGE plpgsql
AS $$
BEGIN
    RETURN QUERY
    WITH similarity_scores AS (
        SELECT
            lp.id,
            lp.name,
            lp.description,
            -- Cosine similarity (convert distance to similarity: 1 - distance)
            CASE
                WHEN lp.embedding IS NOT NULL AND query_embedding IS NOT NULL
                THEN 1 - (lp.embedding <=> query_embedding)
                ELSE 0.0
            END AS vec_similarity,
            -- Keyword overlap (Jaccard similarity)
            CASE
                WHEN array_length(lp.keywords, 1) > 0 AND array_length(query_keywords, 1) > 0
                THEN (
                    SELECT COUNT(DISTINCT keyword)::FLOAT
                    FROM unnest(lp.keywords) AS keyword
                    WHERE keyword = ANY(query_keywords)
                ) / (
                    SELECT COUNT(DISTINCT keyword)::FLOAT
                    FROM unnest(lp.keywords || query_keywords) AS keyword
                )
                ELSE 0.0
            END AS kw_overlap
        FROM learning_paths lp
    )
    SELECT
        id,
        name,
        description,
        vec_similarity,
        kw_overlap,
        -- Weighted combination: 70% vector + 30% keyword
        (0.7 * vec_similarity + 0.3 * kw_overlap) AS combined
    FROM similarity_scores
    ORDER BY combined DESC
    LIMIT limit_count;
END;
$$;

-- ============================================================================
-- Function: update_updated_at_column
-- Purpose: Trigger function to auto-update updated_at timestamps
-- ============================================================================

CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- ============================================================================
-- Triggers: Auto-update updated_at on UPDATE
-- ============================================================================

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_trigger WHERE tgname = 'update_learning_paths_updated_at') THEN
        CREATE TRIGGER update_learning_paths_updated_at
            BEFORE UPDATE ON learning_paths
            FOR EACH ROW
            EXECUTE FUNCTION update_updated_at_column();
    END IF;

    IF NOT EXISTS (SELECT 1 FROM pg_trigger WHERE tgname = 'update_content_cache_updated_at') THEN
        CREATE TRIGGER update_content_cache_updated_at
            BEFORE UPDATE ON content_cache
            FOR EACH ROW
            EXECUTE FUNCTION update_updated_at_column();
    END IF;
END $$;

-- ============================================================================
-- Comments for documentation
-- ============================================================================

COMMENT ON TABLE learning_paths IS 'Predefined learning path categories with semantic embeddings';
COMMENT ON TABLE content_cache IS 'Cached URL analysis results with 30-day expiration';
COMMENT ON TABLE match_feedback IS 'User feedback on match quality for continuous improvement';
COMMENT ON TABLE api_metrics IS 'API request telemetry for observability and cost tracking';
COMMENT ON FUNCTION hybrid_match_learning_paths IS 'Hybrid vector + keyword matching (70/30 weighted)';
"""


async def get_db_credentials():
    """Fetch database credentials from Secrets Manager."""
    import boto3

    secret_arn = os.environ["DB_SECRET_ARN"]
    region = os.environ.get("AWS_REGION", "us-east-1")

    session = boto3.session.Session()
    client = session.client(service_name='secretsmanager', region_name=region)

    response = client.get_secret_value(SecretId=secret_arn)
    secret = json.loads(response['SecretString'])

    return {
        "host": secret["host"],
        "port": secret.get("port", 5432),
        "database": secret.get("dbname", "learning_matcher"),
        "user": secret["username"],
        "password": secret["password"]
    }


async def initialize_schema() -> dict:
    """
    Initialize database schema.

    Returns:
        Dict with initialization result
    """
    conn = None

    try:
        logger.info("Starting database schema initialization")

        # Get database credentials
        logger.info("Fetching database credentials from Secrets Manager")
        creds = await get_db_credentials()

        # Connect to database
        logger.info(f"Connecting to database at {creds['host']}")
        conn = await asyncpg.connect(
            host=creds["host"],
            port=creds["port"],
            database=creds["database"],
            user=creds["user"],
            password=creds["password"],
            timeout=30
        )
        logger.info("Database connection established")

        # Execute schema SQL
        logger.info("Executing schema SQL...")
        await conn.execute(SCHEMA_SQL)
        logger.info("Schema SQL executed successfully")

        # Verify tables were created
        tables = await conn.fetch("""
            SELECT tablename
            FROM pg_tables
            WHERE schemaname = 'public'
            ORDER BY tablename
        """)
        table_names = [row['tablename'] for row in tables]
        logger.info(f"Tables created: {table_names}")

        # Verify extensions
        extensions = await conn.fetch("""
            SELECT extname
            FROM pg_extension
            WHERE extname IN ('vector', 'pg_trgm', 'uuid-ossp')
            ORDER BY extname
        """)
        extension_names = [row['extname'] for row in extensions]
        logger.info(f"Extensions enabled: {extension_names}")

        # Verify functions
        functions = await conn.fetch("""
            SELECT proname
            FROM pg_proc
            WHERE proname IN ('hybrid_match_learning_paths', 'update_updated_at_column')
            ORDER BY proname
        """)
        function_names = [row['proname'] for row in functions]
        logger.info(f"Functions created: {function_names}")

        return {
            "status": "success",
            "message": "Database schema initialized successfully",
            "tables_created": table_names,
            "extensions_created": extension_names,
            "functions_created": function_names
        }

    except Exception as e:
        logger.error(f"Schema initialization failed: {str(e)}", exc_info=True)
        return {
            "status": "error",
            "message": f"Schema initialization failed: {str(e)}"
        }

    finally:
        if conn:
            await conn.close()
            logger.info("Database connection closed")


def lambda_handler(event: dict, context) -> dict:
    """
    Lambda handler entry point.

    Args:
        event: Lambda event (expects {"action": "init_schema"})
        context: Lambda context

    Returns:
        Initialization result
    """
    try:
        action = event.get("action")

        if action != "init_schema":
            return {
                "statusCode": 400,
                "body": json.dumps({
                    "error": "Invalid action",
                    "message": "Expected action='init_schema'"
                })
            }

        # Run async schema initialization
        result = asyncio.run(initialize_schema())

        status_code = 200 if result["status"] == "success" else 500

        return {
            "statusCode": status_code,
            "body": json.dumps(result)
        }

    except Exception as e:
        logger.error(f"Lambda handler failed: {str(e)}", exc_info=True)
        return {
            "statusCode": 500,
            "body": json.dumps({
                "status": "error",
                "message": f"Lambda handler failed: {str(e)}"
            })
        }
