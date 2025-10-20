"""
Hybrid Matcher Lambda - Vector similarity + keyword overlap + Claude reasoning.

Input:
{
    "request_id": "req_xxx",
    "url": "https://example.com",
    "metadata": {...},
    "embedding": [0.1, 0.2, ...],
    "keywords": ["python", "ml"],
    "include_reasoning": true
}

Output:
{
    "request_id": "req_xxx",
    "url": "https://example.com",
    "metadata": {...},
    "matches": [
        {
            "learning_path": "...",
            "confidence": 0.87,
            "reasoning": "...",
            "match_factors": {
                "semantic_similarity": 0.89,
                "keyword_overlap": 0.75,
                "topic_coverage": 0.92
            }
        }
    ],
    "suggested_new_path": {...} or null,
    "embedding": [...],
    "matching_time_ms": 1234
}
"""

import json
import os
import sys
from pathlib import Path
import asyncio
import logging
import time
from typing import List, Dict, Any, Optional

# Add shared directory to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from shared.services.database_service import DatabaseService
from shared.services.bedrock_service import BedrockService
from shared.utils.logging_utils import setup_logging, get_context_logger

setup_logging(os.environ.get("LOG_LEVEL", "INFO"))
logger = logging.getLogger(__name__)

# Services (singletons)
db_service: DatabaseService = None
bedrock_service: BedrockService = None

# Thresholds
LOW_CONFIDENCE_THRESHOLD = 0.3
TOP_K_CANDIDATES = 10  # Get 10 candidates for Claude semantic scoring (reduced from 30 to avoid timeout)
TOP_K_MATCHES = 3  # Return top 3 matches after Claude scoring


async def perform_hybrid_matching(event: dict) -> dict:
    """
    Perform hybrid vector + keyword matching with Claude reasoning.

    Args:
        event: Lambda event with metadata, embedding, keywords

    Returns:
        Dict with matches and suggested_new_path
    """
    global db_service, bedrock_service

    start_time = time.time()

    request_id = event['request_id']
    url = event['url']
    metadata = event['metadata']
    embedding = event['embedding']
    keywords = event['keywords']
    include_reasoning = event.get('include_reasoning', True)

    ctx_logger = get_context_logger(__name__, request_id=request_id, url=url)

    # Initialize services
    if db_service is None:
        db_service = DatabaseService()
        await db_service.connect()

    if bedrock_service is None:
        bedrock_service = BedrockService(
            region_name=os.environ.get('AWS_REGION', 'us-east-1')
        )

    # Perform hybrid matching to get candidates
    ctx_logger.info(f"Performing hybrid matching with {len(keywords)} keywords")

    hybrid_results = await db_service.hybrid_match_learning_paths(
        query_embedding=embedding,
        query_keywords=keywords,
        limit=TOP_K_CANDIDATES  # Get 30 candidates for Claude to evaluate
    )

    ctx_logger.info(f"Found {len(hybrid_results)} candidate matches")

    # Build matches with Claude semantic scoring
    matches = []
    suggested_new_path = None

    if hybrid_results:
        # Convert database results to format for Claude scoring
        candidates = []
        for result in hybrid_results:
            candidates.append({
                'path_name': result.path_name,
                'description': result.path_description,
                'vector_similarity': result.vector_similarity,
                'keyword_overlap': result.keyword_overlap,
                'combined': result.combined_score
            })

        # Use Claude to semantically score all candidates
        ctx_logger.info(f"Using Claude to semantically score {len(candidates)} candidates")
        scored_paths = bedrock_service.claude_semantic_scoring(
            content_metadata=metadata,
            candidate_paths=candidates
        )

        ctx_logger.info(f"Claude scoring complete. Top match: {scored_paths[0]['path_name']} ({scored_paths[0]['confidence']:.2%})")

        # Take top 3 from Claude's scoring
        top_results = scored_paths[:TOP_K_MATCHES]

        for result in top_results:
            match_factors = {
                "semantic_similarity": round(result.get('vector_similarity', 0), 2),
                "keyword_overlap": round(result.get('keyword_overlap', 0), 2),
                "claude_semantic_score": round(result.get('claude_semantic_score', 0), 2)
            }

            # Use Claude's reasoning from semantic scoring
            reasoning = result.get('claude_reasoning', f"Confidence: {result['confidence']:.2f}")

            match = {
                "learning_path": result['path_name'],
                "confidence": round(result['confidence'], 2),
                "reasoning": reasoning,
                "match_factors": match_factors
            }

            matches.append(match)

        # Check if top match is low confidence
        if matches[0]['confidence'] < LOW_CONFIDENCE_THRESHOLD:
            ctx_logger.info("Low confidence matches - suggesting new learning path")
            suggested_new_path = suggest_new_path(metadata, keywords, bedrock_service)
    else:
        # No matches found
        ctx_logger.info("No matches found - suggesting new learning path")
        suggested_new_path = suggest_new_path(metadata, keywords, bedrock_service)

    # Calculate processing time
    matching_time_ms = int((time.time() - start_time) * 1000)

    result = {
        "request_id": request_id,
        "url": url,
        "metadata": metadata,
        "matches": matches,
        "suggested_new_path": suggested_new_path,
        "embedding": embedding,
        "matching_time_ms": matching_time_ms
    }

    ctx_logger.info(
        f"Hybrid matching complete",
        extra={
            "num_matches": len(matches),
            "has_suggestion": suggested_new_path is not None,
            "processing_time_ms": matching_time_ms
        }
    )

    return result


def suggest_new_path(
    metadata: Dict[str, Any],
    keywords: List[str],
    bedrock: BedrockService
) -> Optional[Dict[str, Any]]:
    """
    Suggest a new learning path when no good matches exist.

    Args:
        metadata: Content metadata
        keywords: Extracted keywords
        bedrock: Bedrock service instance

    Returns:
        Suggested path dict or None
    """
    try:
        # Use Claude to suggest new learning path
        system_prompt = """You are an expert educational curriculum designer.
Suggest a concise, specific learning path name for educational content that doesn't
match existing categories. Return JSON only."""

        topics = metadata.get('topics', [])
        title = metadata.get('title', 'Unknown')

        user_prompt = f"""Based on this educational content, suggest a new learning path:

Title: {title}
Topics: {', '.join(topics)}
Keywords: {', '.join(keywords[:10])}

Return JSON:
{{
  "name": "Specific Learning Path Name",
  "reasoning": "Why this new path is needed (1-2 sentences)",
  "extracted_topics": ["topic1", "topic2", "topic3"],
  "confidence": 0.0-1.0
}}"""

        response = bedrock.invoke_claude(
            prompt=user_prompt,
            system_prompt=system_prompt,
            max_tokens=300,
            temperature=0.3
        )

        # Parse JSON response
        suggestion = json.loads(response['text'])
        return suggestion

    except Exception as e:
        logger.error(f"Failed to generate new path suggestion: {e}")
        return None


def lambda_handler(event: dict, context) -> dict:
    """
    Lambda handler entry point.

    Args:
        event: Step Functions event
        context: Lambda context

    Returns:
        Hybrid matching result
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

        # Run async hybrid matching
        result = loop.run_until_complete(perform_hybrid_matching(event))
        return result

    except Exception as e:
        logger.error(f"Hybrid matching failed: {str(e)}", exc_info=True)
        raise
