"""
Cache Checker Lambda - Check if URL analysis is cached (with URL normalization + diagnostics).

Input:
{
    "request_id": "req_xxx",
    "url": "https://example.com",
    "force_refresh": false,
    "include_reasoning": true
}

Output (cache hit):
{
    "request_id": "req_xxx",
    "url": "https://example.com",
    "force_refresh": false,
    "include_reasoning": true,
    "cache_hit": true,
    "cached_result": {...}
}

Output (cache miss):
{
    "request_id": "req_xxx",
    "url": "https://example.com",
    "force_refresh": false,
    "include_reasoning": true,
    "cache_hit": false,
    "cached_result": null
}
"""

import json
import os
import sys
from pathlib import Path
import asyncio
import logging
from datetime import datetime

# Add shared directory to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from shared.services.database_service import DatabaseService
from shared.utils.logging_utils import setup_logging, get_context_logger

setup_logging(os.environ.get("LOG_LEVEL", "INFO"))
logger = logging.getLogger(__name__)

# Database service (singleton)
db_service: DatabaseService = None


async def check_cache(event: dict) -> dict:
    """
    Check if URL is cached.

    Args:
        event: Lambda event with request_id, url, force_refresh

    Returns:
        Dict with cache_hit boolean and cached_result if found
    """
    global db_service

    logger.info(f"[CHECK_CACHE] Starting with event keys: {list(event.keys())}")

    request_id = event['request_id']
    url = event['url']
    force_refresh = event.get('force_refresh', False)
    include_reasoning = event.get('include_reasoning', True)

    logger.info(f"[CHECK_CACHE] request_id={request_id}, url={url}, force_refresh={force_refresh}")

    ctx_logger = get_context_logger(__name__, request_id=request_id, url=url)

    # Skip cache if force_refresh is true
    if force_refresh:
        ctx_logger.info("Force refresh requested, skipping cache")
        return {
            **event,
            "cache_hit": False,
            "cached_result": None
        }

    # Initialize database connection
    logger.info(f"[CHECK_CACHE] db_service is None: {db_service is None}")
    if db_service is None:
        logger.info("[CHECK_CACHE] Initializing DatabaseService")
        db_service = DatabaseService()
        logger.info("[CHECK_CACHE] Connecting to database")
        await db_service.connect()
        logger.info("[CHECK_CACHE] Database connected successfully")

    # Query cache
    ctx_logger.info("Checking content cache")
    logger.info(f"[CHECK_CACHE] Calling db_service.get_cache_by_url({url})")
    cache_entry = await db_service.get_cache_by_url(url)
    logger.info(f"[CHECK_CACHE] get_cache_by_url returned: {cache_entry is not None}")

    if cache_entry:
        ctx_logger.info(
            f"Cache hit - expires at {cache_entry.cache_expires_at}",
            extra={
                "cache_expires_at": cache_entry.cache_expires_at.isoformat(),
                "original_processing_time_ms": cache_entry.processing_time_ms
            }
        )

        # Build cached result
        cached_result = {
            "request_id": request_id,
            "url": url,
            "metadata": cache_entry.metadata,
            "matches": cache_entry.matches,
            "suggested_new_path": cache_entry.suggested_new_path,
            "cached": True,
            "cache_expires_at": cache_entry.cache_expires_at.isoformat() + "Z",
            "processing_time_ms": 0,  # Will be updated with actual cache lookup time
            "original_processing_time_ms": cache_entry.processing_time_ms
        }

        return {
            **event,
            "cache_hit": True,
            "cached_result": cached_result
        }
    else:
        ctx_logger.info("Cache miss")
        return {
            **event,
            "cache_hit": False,
            "cached_result": None
        }


def lambda_handler(event: dict, context) -> dict:
    """
    Lambda handler entry point.

    Args:
        event: Step Functions event
        context: Lambda context

    Returns:
        Cache check result
    """
    logger.info(f"[HANDLER] cache_checker invoked with event: {json.dumps(event)}")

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

        logger.info("[HANDLER] Event loop ready, calling check_cache")
        # Run async cache check
        result = loop.run_until_complete(check_cache(event))
        logger.info(f"[HANDLER] check_cache returned: cache_hit={result.get('cache_hit')}")
        return result

    except Exception as e:
        logger.error(f"[HANDLER] Cache check failed: {str(e)}", exc_info=True)
        # On error, return cache miss to continue workflow
        return {
            **event,
            "cache_hit": False,
            "cached_result": None,
            "cache_error": str(e)
        }
