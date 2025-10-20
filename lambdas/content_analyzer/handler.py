"""
Content Analyzer Lambda - Scrape URL and analyze with Bedrock Claude.
Updated: 2025-10-17

Input:
{
    "request_id": "req_xxx",
    "url": "https://example.com",
    "include_reasoning": true
}

Output:
{
    "request_id": "req_xxx",
    "url": "https://example.com",
    "include_reasoning": true,
    "metadata": {...},
    "embedding": [0.1, 0.2, ...],
    "keywords": ["python", "ml"],
    "extraction_confidence": 0.92,
    "analysis_time_ms": 2847
}
"""

import json
import os
import sys
from pathlib import Path
import logging
import time
import requests
from bs4 import BeautifulSoup

# Add shared directory to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from shared.services.bedrock_service import BedrockService
from shared.utils.logging_utils import setup_logging, get_context_logger
from shared.utils.validation_utils import validate_url, extract_keywords_from_text, truncate_text

setup_logging(os.environ.get("LOG_LEVEL", "INFO"))
logger = logging.getLogger(__name__)

# Bedrock service (singleton)
bedrock_service: BedrockService = None


def lambda_handler(event: dict, context) -> dict:
    """
    Lambda handler entry point.

    Args:
        event: Step Functions event
        context: Lambda context

    Returns:
        Content analysis result
    """
    global bedrock_service

    start_time = time.time()

    request_id = event['request_id']
    url = event['url']
    include_reasoning = event.get('include_reasoning', True)

    ctx_logger = get_context_logger(__name__, request_id=request_id, url=url)

    try:
        # Validate URL
        if not validate_url(url):
            raise ValueError(f"Invalid URL format: {url}")

        ctx_logger.info(f"Analyzing content from URL: {url}")

        # Initialize Bedrock service
        if bedrock_service is None:
            bedrock_service = BedrockService(
                region_name=os.environ.get('AWS_REGION', 'us-east-1')
            )

        # Fetch URL content
        ctx_logger.info("Fetching URL content")
        html_content = fetch_url_content(url)

        # Extract text content with BeautifulSoup
        soup = BeautifulSoup(html_content, 'html.parser')

        # Remove script and style elements
        for script in soup(["script", "style"]):
            script.decompose()

        # Get text
        text_content = soup.get_text(separator='\n', strip=True)
        text_content = truncate_text(text_content, max_chars=5000)

        ctx_logger.info(f"Extracted {len(text_content)} chars of text content")

        # Use Bedrock Claude to analyze content
        ctx_logger.info("Analyzing content with Claude")
        metadata = bedrock_service.analyze_content_with_claude(
            html_content=text_content,
            url=url
        )

        # Extract token usage
        token_usage = metadata.pop('_token_usage', {})
        ctx_logger.info(
            f"Claude analysis complete",
            extra={
                "input_tokens": token_usage.get('input_tokens', 0),
                "output_tokens": token_usage.get('output_tokens', 0)
            }
        )

        # Extract keywords from title and description
        title = metadata.get('title', '')
        description = metadata.get('description', '')
        topics = metadata.get('topics', [])

        keywords = extract_keywords_from_text(
            f"{title} {description} {' '.join(topics)}",
            max_keywords=20
        )

        ctx_logger.info(f"Extracted {len(keywords)} keywords")

        # Generate embedding using Titan V2
        ctx_logger.info("Generating embedding with Titan V2")
        embedding = bedrock_service.generate_content_embedding(
            title=metadata.get('title', 'Unknown'),
            description=metadata.get('description'),
            topics=metadata.get('topics', []),
            keywords=keywords
        )

        ctx_logger.info(f"Generated {len(embedding)}-dimensional embedding")

        # Calculate processing time
        analysis_time_ms = int((time.time() - start_time) * 1000)

        # Check extraction confidence - skip matching if too low
        extraction_confidence = metadata.get('extraction_confidence', 0.5)
        skip_matching = extraction_confidence < 0.3

        if skip_matching:
            ctx_logger.warning(
                f"Low extraction confidence ({extraction_confidence:.2f}), skipping Claude matching to save costs"
            )

        # Build response
        result = {
            "request_id": request_id,
            "url": url,
            "include_reasoning": include_reasoning,
            "metadata": metadata,
            "embedding": embedding,
            "keywords": keywords,
            "extraction_confidence": extraction_confidence,
            "skip_matching": skip_matching,
            "analysis_time_ms": analysis_time_ms
        }

        ctx_logger.info(
            f"Content analysis complete",
            extra={
                "processing_time_ms": analysis_time_ms,
                "skip_matching": skip_matching,
                "extraction_confidence": extraction_confidence
            }
        )

        return result

    except Exception as e:
        ctx_logger.error(f"Content analysis failed: {str(e)}", exc_info=True)
        raise


def fetch_url_content(url: str, timeout: int = 30, max_retries: int = 3) -> str:
    """
    Fetch content from URL with retries and robust error handling.

    Args:
        url: URL to fetch
        timeout: Request timeout in seconds (default: 30s for slow documentation sites)
        max_retries: Maximum number of retry attempts (default: 3)

    Returns:
        HTML content as string

    Raises:
        requests.HTTPError: If fetch fails with 4xx client error (no retry)
        requests.Timeout: If fetch times out after all retries
        requests.RequestException: If fetch fails after all retries
    """
    # Realistic Chrome browser headers to bypass bot detection
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.9',
        'Accept-Encoding': 'gzip, deflate, br',
        'DNT': '1',
        'Connection': 'keep-alive',
        'Upgrade-Insecure-Requests': '1',
        'Sec-Fetch-Dest': 'document',
        'Sec-Fetch-Mode': 'navigate',
        'Sec-Fetch-Site': 'none',
        'Sec-Fetch-User': '?1',
        'Cache-Control': 'max-age=0',
    }

    last_exception = None

    for attempt in range(max_retries):
        try:
            logger.info(f"Fetching URL (attempt {attempt+1}/{max_retries}): {url}")

            # Create session to maintain cookies
            session = requests.Session()
            session.headers.update(headers)

            response = session.get(url, timeout=timeout, allow_redirects=True)
            response.raise_for_status()

            content_length = len(response.text)
            logger.info(f"Successfully fetched {content_length} characters from {url}")

            return response.text

        except requests.Timeout as e:
            last_exception = e
            logger.warning(
                f"Timeout on attempt {attempt+1}/{max_retries} for {url}: {str(e)}"
            )
            if attempt < max_retries - 1:
                # Exponential backoff: 2^attempt seconds (2s, 4s, 8s)
                backoff_time = 2 ** attempt
                logger.info(f"Waiting {backoff_time}s before retry...")
                time.sleep(backoff_time)
                continue
            else:
                logger.error(f"Failed to fetch {url} after {max_retries} attempts: Timeout")
                raise

        except requests.HTTPError as e:
            last_exception = e
            status_code = e.response.status_code

            # 4xx errors are client errors - don't retry
            if 400 <= status_code < 500:
                logger.error(
                    f"Client error {status_code} for {url}: {str(e)}. Not retrying."
                )
                raise

            # 5xx errors might be transient - retry
            logger.warning(
                f"Server error {status_code} on attempt {attempt+1}/{max_retries} for {url}: {str(e)}"
            )
            if attempt < max_retries - 1:
                backoff_time = 2 ** attempt
                logger.info(f"Waiting {backoff_time}s before retry...")
                time.sleep(backoff_time)
                continue
            else:
                logger.error(f"Failed to fetch {url} after {max_retries} attempts: HTTP {status_code}")
                raise

        except requests.RequestException as e:
            last_exception = e
            logger.warning(
                f"Request failed on attempt {attempt+1}/{max_retries} for {url}: {str(e)}"
            )
            if attempt < max_retries - 1:
                backoff_time = 2 ** attempt
                logger.info(f"Waiting {backoff_time}s before retry...")
                time.sleep(backoff_time)
                continue
            else:
                logger.error(f"Failed to fetch {url} after {max_retries} attempts: {str(e)}")
                raise

    # Should never reach here, but just in case
    if last_exception:
        raise last_exception
    raise Exception(f"Failed to fetch {url} after {max_retries} attempts")
