"""
Cache Saver Lambda - Save analysis results to content_cache table (with URL normalization + diagnostics).

Input:
{
    "request_id": "req_xxx",
    "url": "https://example.com",
    "metadata": {...},
    "matches": [...],
    "suggested_new_path": {...} or null,
    "embedding": [...],
    "matching_time_ms": 1234
}

Output:
{
    "request_id": "req_xxx",
    "url": "https://example.com",
    "metadata": {...},
    "matches": [...],
    "suggested_new_path": {...} or null,
    "cached": false,
    "cache_expires_at": "2025-11-14T20:15:30Z",
    "processing_time_ms": 4567,
    "original_processing_time_ms": null
}
"""

import os
import sys
from pathlib import Path
import asyncio
import logging
from datetime import datetime, timedelta

# Add shared directory to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from shared.services.database_service import DatabaseService
from shared.utils.logging_utils import setup_logging, get_context_logger

setup_logging(os.environ.get("LOG_LEVEL", "INFO"))
logger = logging.getLogger(__name__)

# Database service (singleton)
db_service: DatabaseService = None


async def save_to_cache(event: dict) -> dict:
    """
    Save analysis results to cache.

    Args:
        event: Lambda event with URL, metadata, matches, embedding

    Returns:
        Dict with cache information added
    """
    global db_service

    request_id = event['request_id']
    url = event['url']
    metadata = event['metadata']
    matches = event['matches']
    suggested_new_path = event.get('suggested_new_path')
    embedding = event['embedding']
    matching_time_ms = event.get('matching_time_ms', 0)
    analysis_time_ms = event.get('analysis_time_ms', 0)

    ctx_logger = get_context_logger(__name__, request_id=request_id, url=url)

    # Initialize database connection
    if db_service is None:
        db_service = DatabaseService()
        await db_service.connect()

    # Calculate total processing time
    processing_time_ms = analysis_time_ms + matching_time_ms

    # Save to cache
    ctx_logger.info(f"Saving results to cache (expires in 30 days)")

    content_type = metadata.get('content_type')
    extraction_confidence = metadata.get('extraction_confidence', 0.5)

    cache_id = await db_service.insert_or_update_cache(
        url=url,
        content_type=content_type,
        metadata=metadata,
        embedding=embedding,
        matches=matches,
        suggested_new_path=suggested_new_path,
        processing_time_ms=processing_time_ms,
        extraction_confidence=extraction_confidence,
        cache_days=30
    )

    # Calculate cache expiration
    cache_expires_at = datetime.utcnow() + timedelta(days=30)

    ctx_logger.info(
        f"Saved to cache",
        extra={
            "cache_id": str(cache_id),
            "cache_expires_at": cache_expires_at.isoformat(),
            "processing_time_ms": processing_time_ms
        }
    )

    # Build final response
    result = {
        "request_id": request_id,
        "url": url,
        "metadata": metadata,
        "matches": matches,
        "suggested_new_path": suggested_new_path,
        "cached": False,  # This is a fresh analysis
        "cache_expires_at": cache_expires_at.isoformat() + "Z",
        "processing_time_ms": processing_time_ms,
        "original_processing_time_ms": None  # Not a cached result
    }

    return result


def lambda_handler(event: dict, context) -> dict:
    """
    Lambda handler entry point.

    Args:
        event: Step Functions event
        context: Lambda context

    Returns:
        Result with cache information
    """
    try:
        # Get or create event loop for Lambda environment
        try:
            loop = asyncio.get_event_loop()
            if loop.is_closed():
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)

        # Run async cache save
        result = loop.run_until_complete(save_to_cache(event))
        return result

    except Exception as e:
        logger.error(f"Cache save failed: {str(e)}", exc_info=True)
        # On error, still return result (caching is not critical for workflow success)
        return {
            **event,
            "cached": False,
            "cache_error": str(e)
        }
