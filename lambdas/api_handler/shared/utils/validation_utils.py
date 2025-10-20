"""Validation utilities for input validation."""

import re
import uuid
from typing import Optional
from urllib.parse import urlparse, urlunparse


def validate_url(url: str) -> bool:
    """
    Validate URL format.

    Args:
        url: URL string to validate

    Returns:
        True if valid HTTP/HTTPS URL, False otherwise
    """
    try:
        result = urlparse(url)
        return all([
            result.scheme in ['http', 'https'],
            result.netloc,
        ])
    except Exception:
        return False


def validate_confidence_score(score: float) -> bool:
    """
    Validate confidence score range.

    Args:
        score: Confidence score to validate

    Returns:
        True if score is between 0.0 and 1.0 (inclusive)
    """
    return 0.0 <= score <= 1.0


def validate_user_rating(rating: int) -> bool:
    """
    Validate user rating range.

    Args:
        rating: User rating to validate

    Returns:
        True if rating is between 1 and 5 (inclusive)
    """
    return 1 <= rating <= 5


def validate_request_id(request_id: str) -> bool:
    """
    Validate request ID format.

    Args:
        request_id: Request ID to validate

    Returns:
        True if matches expected format (req_<alphanumeric>)
    """
    pattern = r'^req_[a-zA-Z0-9]+$'
    return bool(re.match(pattern, request_id))


def generate_request_id() -> str:
    """
    Generate unique request ID.

    Returns:
        Request ID in format: req_<12_char_hex>
    """
    return f"req_{uuid.uuid4().hex[:12]}"


def validate_learning_path_name(name: str) -> bool:
    """
    Validate learning path name.

    Args:
        name: Learning path name to validate

    Returns:
        True if name is valid (non-empty, reasonable length)
    """
    return bool(name and 0 < len(name) <= 255)


def sanitize_html_content(html: str, max_length: int = 100000) -> str:
    """
    Sanitize HTML content for processing.

    Args:
        html: HTML content to sanitize
        max_length: Maximum content length

    Returns:
        Sanitized HTML string
    """
    if not html:
        return ""

    # Truncate if too long
    if len(html) > max_length:
        html = html[:max_length]

    return html


def extract_keywords_from_text(text: str, max_keywords: int = 20) -> list:
    """
    Extract keywords from text (simple implementation).

    Args:
        text: Text to extract keywords from
        max_keywords: Maximum number of keywords to extract

    Returns:
        List of lowercase keywords
    """
    if not text:
        return []

    # Simple keyword extraction: split on whitespace and punctuation
    # Remove common stop words
    stop_words = {
        'a', 'an', 'and', 'are', 'as', 'at', 'be', 'by', 'for', 'from',
        'has', 'he', 'in', 'is', 'it', 'its', 'of', 'on', 'that', 'the',
        'to', 'was', 'will', 'with', 'this', 'you', 'your', 'can', 'or'
    }

    # Extract words
    words = re.findall(r'\b[a-z]+\b', text.lower())

    # Filter stop words and duplicates
    keywords = []
    seen = set()
    for word in words:
        if word not in stop_words and word not in seen and len(word) > 2:
            keywords.append(word)
            seen.add(word)
            if len(keywords) >= max_keywords:
                break

    return keywords


def validate_embedding_dimensions(embedding: list, expected_dims: int = 1024) -> bool:
    """
    Validate embedding vector dimensions.

    Args:
        embedding: Embedding vector
        expected_dims: Expected number of dimensions

    Returns:
        True if embedding has correct dimensions
    """
    return isinstance(embedding, list) and len(embedding) == expected_dims


def truncate_text(text: str, max_chars: int = 5000) -> str:
    """
    Truncate text to maximum character count.

    Args:
        text: Text to truncate
        max_chars: Maximum characters

    Returns:
        Truncated text with ellipsis if needed
    """
    if len(text) <= max_chars:
        return text

    return text[:max_chars] + "..."


def normalize_url(url: str) -> str:
    """
    Normalize URL for consistent cache lookups.

    Normalization rules:
    - Convert scheme to lowercase
    - Convert domain (netloc) to lowercase
    - Remove trailing slashes from path (except root)
    - Remove URL fragments (#)
    - Remove default ports (:80 for http, :443 for https)
    - Preserve query parameters as-is

    Args:
        url: URL to normalize

    Returns:
        Normalized URL string

    Raises:
        ValueError: If URL is invalid

    Examples:
        >>> normalize_url("HTTPS://Example.com/Path/")
        'https://example.com/Path'
        >>> normalize_url("http://example.com:80/")
        'http://example.com/'
    """
    if not url:
        raise ValueError("URL cannot be empty")

    try:
        parsed = urlparse(url)
    except Exception as e:
        raise ValueError(f"Invalid URL: {e}")

    # Normalize scheme (convert to lowercase, default to https)
    scheme = (parsed.scheme or 'https').lower()
    if scheme not in ['http', 'https']:
        raise ValueError(f"Unsupported URL scheme: {scheme}")

    # Normalize netloc (domain) - convert to lowercase
    netloc = parsed.netloc.lower() if parsed.netloc else ''
    if not netloc:
        raise ValueError("URL must have a valid domain")

    # Remove default ports
    if netloc.endswith(':443') and scheme == 'https':
        netloc = netloc[:-4]
    elif netloc.endswith(':80') and scheme == 'http':
        netloc = netloc[:-3]

    # Normalize path - remove trailing slash (except for root path)
    path = parsed.path
    if path and path != '/':
        path = path.rstrip('/')
    elif not path:
        path = '/'

    # Reconstruct URL without fragment
    normalized = urlunparse((
        scheme,
        netloc,
        path,
        '',  # params (deprecated)
        parsed.query,  # Preserve query params
        ''   # Remove fragment
    ))

    return normalized
