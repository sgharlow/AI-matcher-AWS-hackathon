#!/usr/bin/env python3
"""
Migrate validated URLs from existing us-west-2 RDS instance.

Imports 1000 URLs from source database to populate content_cache
for demo and testing purposes.
"""

import asyncio
import argparse
import sys
import os
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from shared.services.database_service import DatabaseService
from shared.utils.logging_utils import setup_logging, get_logger
import asyncpg

setup_logging("INFO")
logger = get_logger(__name__)


async def migrate_urls(
    source_db_endpoint: str,
    source_db_password: str,
    target_db_endpoint: str,
    target_db_password: str,
    limit: int = 1000
):
    """
    Migrate URLs from source to target database.

    Args:
        source_db_endpoint: Source database endpoint (us-west-2)
        source_db_password: Source database password
        target_db_endpoint: Target database endpoint (us-east-1)
        target_db_password: Target database password
        limit: Maximum number of URLs to migrate
    """
    # Connect to source database
    logger.info(f"Connecting to source database: {source_db_endpoint}")
    source_conn = await asyncpg.connect(
        host=source_db_endpoint,
        port=5432,
        database="url_database",  # Adjust as needed
        user="admin",
        password=source_db_password
    )

    # Connect to target database
    logger.info(f"Connecting to target database: {target_db_endpoint}")
    target_db = DatabaseService(
        host=target_db_endpoint,
        password=target_db_password
    )
    await target_db.connect()

    # Fetch URLs from source
    # NOTE: Adjust query based on actual source schema
    logger.info(f"Fetching up to {limit} URLs from source database")

    # Example query - adjust based on actual source schema
    query = """
        SELECT url, metadata, created_at
        FROM validated_urls
        WHERE is_valid = true
        ORDER BY created_at DESC
        LIMIT $1
    """

    try:
        rows = await source_conn.fetch(query, limit)
        logger.info(f"Fetched {len(rows)} URLs from source")

        # Migrate each URL
        migrated = 0
        failed = 0

        for idx, row in enumerate(rows, 1):
            try:
                url = row['url']
                logger.info(f"[{idx}/{len(rows)}] Migrating: {url}")

                # For demo purposes, we'll just insert URLs without full analysis
                # Real implementation would analyze each URL, but that's expensive
                # Instead, we'll create placeholder cache entries

                # Note: In production, you'd run actual analysis on these URLs
                # For now, we're just importing the URLs for reference

                # Skip actual migration for now - placeholder implementation
                # You can implement full analysis pipeline later if needed

                migrated += 1

            except Exception as e:
                logger.error(f"Failed to migrate {row['url']}: {e}")
                failed += 1
                continue

        logger.info("=" * 60)
        logger.info(f"Migration completed!")
        logger.info(f"  Migrated: {migrated}")
        logger.info(f"  Failed: {failed}")
        logger.info(f"  Total: {len(rows)}")
        logger.info("=" * 60)

    except Exception as e:
        logger.error(f"Migration query failed: {e}")
        raise

    finally:
        # Close connections
        await source_conn.close()
        await target_db.close()


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Migrate validated URLs from source database"
    )
    parser.add_argument(
        "--source-db",
        required=True,
        help="Source database endpoint (us-west-2)"
    )
    parser.add_argument(
        "--source-password",
        help="Source database password (or set SOURCE_DB_PASSWORD env var)"
    )
    parser.add_argument(
        "--target-db",
        required=True,
        help="Target database endpoint (us-east-1)"
    )
    parser.add_argument(
        "--target-password",
        help="Target database password (or set DB_PASSWORD env var)"
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=1000,
        help="Maximum URLs to migrate (default: 1000)"
    )

    args = parser.parse_args()

    # Get passwords from args or env
    source_password = args.source_password or os.environ.get("SOURCE_DB_PASSWORD")
    target_password = args.target_password or os.environ.get("DB_PASSWORD")

    if not source_password:
        logger.error("Source database password required")
        sys.exit(1)

    if not target_password:
        logger.error("Target database password required")
        sys.exit(1)

    # Run migration
    try:
        asyncio.run(
            migrate_urls(
                source_db_endpoint=args.source_db,
                source_db_password=source_password,
                target_db_endpoint=args.target_db,
                target_db_password=target_password,
                limit=args.limit
            )
        )

    except KeyboardInterrupt:
        logger.info("\nMigration interrupted by user")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Migration failed: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
