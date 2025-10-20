#!/usr/bin/env python3
"""
Seed learning paths with embeddings into Aurora PostgreSQL.

Reads 159 learning path categories from ai-learning-categories-150.txt,
generates Titan Embeddings V2 for each, and inserts into learning_paths table.
"""

import asyncio
import argparse
import sys
import os
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from shared.services.database_service import DatabaseService
from shared.services.bedrock_service import BedrockService
from shared.utils.logging_utils import setup_logging, get_logger

setup_logging("INFO")
logger = get_logger(__name__)


async def seed_learning_paths(
    db_endpoint: str,
    db_password: str,
    categories_file: str,
    bedrock_region: str = "us-east-1",
    bedrock_profile: str = None
):
    """
    Seed learning paths with embeddings.

    Args:
        db_endpoint: Aurora database endpoint
        db_password: Database password
        categories_file: Path to categories text file
        bedrock_region: AWS region for Bedrock
        bedrock_profile: AWS profile name (optional)
    """
    # Initialize services
    db = DatabaseService(
        host=db_endpoint,
        password=db_password
    )

    bedrock = BedrockService(
        region_name=bedrock_region,
        profile_name=bedrock_profile
    )

    # Read categories
    logger.info(f"Reading categories from {categories_file}")
    with open(categories_file, 'r', encoding='utf-8') as f:
        categories = [line.strip() for line in f if line.strip()]

    logger.info(f"Found {len(categories)} learning path categories")

    # Connect to database
    await db.connect()

    # Process each category
    successful = 0
    failed = 0

    for idx, category in enumerate(categories, 1):
        try:
            logger.info(f"[{idx}/{len(categories)}] Processing: {category}")

            # Extract keywords from category name
            keywords = category.lower().split()

            # Generate embedding using Titan V2
            embedding = bedrock.generate_learning_path_embedding(
                name=category,
                keywords=keywords
            )

            # Insert into database
            path_id = await db.insert_learning_path(
                name=category,
                description=None,  # Can be added later
                keywords=keywords,
                embedding=embedding,
                metadata={}
            )

            logger.info(f"✅ Seeded: {category} (ID: {path_id})")
            successful += 1

        except Exception as e:
            logger.error(f"❌ Failed to seed {category}: {e}")
            failed += 1
            continue

    # Close connection
    await db.close()

    # Summary
    logger.info("=" * 60)
    logger.info(f"Seeding completed!")
    logger.info(f"  Successful: {successful}")
    logger.info(f"  Failed: {failed}")
    logger.info(f"  Total: {len(categories)}")
    logger.info("=" * 60)

    return successful, failed


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Seed learning paths with embeddings"
    )
    parser.add_argument(
        "--db-endpoint",
        required=True,
        help="Aurora database endpoint"
    )
    parser.add_argument(
        "--db-password",
        help="Database password (or set DB_PASSWORD env var)"
    )
    parser.add_argument(
        "--categories-file",
        default="ai-learning-categories-150.txt",
        help="Path to categories file (default: ai-learning-categories-150.txt)"
    )
    parser.add_argument(
        "--bedrock-region",
        default="us-east-1",
        help="AWS region for Bedrock (default: us-east-1)"
    )
    parser.add_argument(
        "--bedrock-profile",
        help="AWS profile name (default: none)"
    )

    args = parser.parse_args()

    # Get password from args or env
    db_password = args.db_password or os.environ.get("DB_PASSWORD")
    if not db_password:
        logger.error("Database password required (--db-password or DB_PASSWORD env var)")
        sys.exit(1)

    # Check categories file exists
    if not os.path.exists(args.categories_file):
        logger.error(f"Categories file not found: {args.categories_file}")
        sys.exit(1)

    # Run seeding
    try:
        successful, failed = asyncio.run(
            seed_learning_paths(
                db_endpoint=args.db_endpoint,
                db_password=db_password,
                categories_file=args.categories_file,
                bedrock_region=args.bedrock_region,
                bedrock_profile=args.bedrock_profile
            )
        )

        if failed > 0:
            sys.exit(1)

    except KeyboardInterrupt:
        logger.info("\nSeeding interrupted by user")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Seeding failed: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
