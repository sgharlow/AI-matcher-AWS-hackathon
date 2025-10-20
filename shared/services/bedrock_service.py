"""Amazon Bedrock service for Claude and Titan Embeddings."""

import boto3
import json
import logging
import os
from typing import List, Dict, Any, Optional
from botocore.config import Config
from botocore.exceptions import ClientError

logger = logging.getLogger(__name__)

# Bedrock model IDs
# Use Claude Sonnet 4.5 via inference profile (pass profile ID directly to invoke_model)
CLAUDE_MODEL_ID = "us.anthropic.claude-sonnet-4-5-20250929-v1:0"
TITAN_EMBEDDINGS_MODEL_ID = "amazon.titan-embed-text-v2:0"

# Token limits
MAX_CLAUDE_INPUT_TOKENS = 3000
MAX_CLAUDE_OUTPUT_TOKENS = 2000


class BedrockService:
    """Service for Amazon Bedrock Runtime API calls."""

    def __init__(
        self,
        region_name: str = "us-east-1",
        profile_name: Optional[str] = None,
        max_retries: int = 10
    ):
        """
        Initialize Bedrock service.

        Args:
            region_name: AWS region
            profile_name: AWS profile name (optional)
            max_retries: Maximum retry attempts for throttling
        """
        self.region_name = region_name

        # Configure adaptive retry with exponential backoff
        config = Config(
            region_name=region_name,
            retries={'max_attempts': max_retries, 'mode': 'adaptive'}
        )

        # Create session with optional profile
        if profile_name:
            session = boto3.Session(profile_name=profile_name)
            self.client = session.client('bedrock-runtime', config=config)
        else:
            self.client = boto3.client('bedrock-runtime', config=config)

        # Get account ID from environment (set by CDK) or STS
        self.account_id = os.environ.get('AWS_ACCOUNT_ID')
        if not self.account_id:
            # Fallback to STS if not in environment
            sts_client = boto3.client('sts')
            self.account_id = sts_client.get_caller_identity()['Account']

        logger.info(f"Initialized Bedrock service in region {region_name} for account {self.account_id}")

    # ========================================================================
    # Claude Sonnet 4.5 Operations
    # ========================================================================

    def invoke_claude(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        max_tokens: int = MAX_CLAUDE_OUTPUT_TOKENS,
        temperature: float = 0.0
    ) -> Dict[str, Any]:
        """
        Invoke Claude Sonnet 4.5 for reasoning and analysis.

        Args:
            prompt: User prompt
            system_prompt: System prompt for Claude behavior
            max_tokens: Maximum output tokens
            temperature: Sampling temperature (0.0 = deterministic)

        Returns:
            Dict with response text, token usage, and metadata

        Raises:
            ClientError: If Bedrock API call fails
        """
        # Build messages
        messages = [
            {
                "role": "user",
                "content": prompt
            }
        ]

        # Build request body - Claude 4.5 doesn't allow both temperature and top_p
        request_body = {
            "anthropic_version": "bedrock-2023-05-31",
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature
        }

        if system_prompt:
            request_body["system"] = system_prompt

        try:
            logger.debug(f"Invoking Claude with prompt length: {len(prompt)} chars")
            logger.debug(f"Using model ID: {CLAUDE_MODEL_ID}")

            response = self.client.invoke_model(
                modelId=CLAUDE_MODEL_ID,
                body=json.dumps(request_body)
            )

            response_body = json.loads(response['body'].read())

            # Extract text from content blocks
            response_text = ""
            if 'content' in response_body:
                for content in response_body['content']:
                    if content.get('type') == 'text':
                        response_text += content.get('text', '')

            result = {
                "text": response_text,
                "input_tokens": response_body.get('usage', {}).get('input_tokens', 0),
                "output_tokens": response_body.get('usage', {}).get('output_tokens', 0),
                "stop_reason": response_body.get('stop_reason'),
                "model_id": CLAUDE_MODEL_ID
            }

            logger.info(
                f"Claude invocation successful. "
                f"Input tokens: {result['input_tokens']}, "
                f"Output tokens: {result['output_tokens']}"
            )

            return result

        except ClientError as e:
            error_code = e.response['Error']['Code']
            error_message = e.response['Error']['Message']
            logger.error(f"Claude invocation failed: {error_code} - {error_message}")
            raise

    def analyze_content_with_claude(
        self,
        html_content: str,
        url: str
    ) -> Dict[str, Any]:
        """
        Use Claude to extract structured metadata from educational content.

        Args:
            html_content: HTML content from URL
            url: Source URL

        Returns:
            Dict with extracted metadata (title, author, topics, etc.)
        """
        system_prompt = """You are an expert educational content analyzer.
Extract structured metadata from educational web pages with high accuracy.
Focus on identifying: title, author, duration, description, topics, keywords,
content type (course/video/article/tutorial/documentation), and difficulty level.
Return valid JSON only, no additional text."""

        user_prompt = f"""Analyze this educational content from {url}:

{html_content[:5000]}  # Limit to first 5000 chars to stay within token limits

Extract and return JSON with this exact structure:
{{
  "title": "string",
  "author": "string or null",
  "duration": "string or null",
  "description": "string or null",
  "topics": ["topic1", "topic2", ...],
  "keywords": ["keyword1", "keyword2", ...],
  "content_type": "course|video|article|tutorial|documentation",
  "difficulty_level": "beginner|intermediate|advanced or null",
  "language": "en",
  "extraction_confidence": 0.0-1.0
}}

Be thorough but concise. Extract all relevant technical topics and keywords."""

        response = self.invoke_claude(
            prompt=user_prompt,
            system_prompt=system_prompt,
            max_tokens=1500,
            temperature=0.0
        )

        try:
            # Parse JSON from response
            # Claude might wrap JSON in markdown code blocks, so handle that
            response_text = response['text'].strip()

            # Remove markdown code blocks if present
            if response_text.startswith('```'):
                lines = response_text.split('\n')
                # Remove first line (```json or ```) and last line (```)
                if len(lines) >= 3:
                    response_text = '\n'.join(lines[1:-1])

            metadata = json.loads(response_text)
            metadata['_token_usage'] = {
                'input_tokens': response['input_tokens'],
                'output_tokens': response['output_tokens']
            }
            return metadata
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse Claude JSON response: {e}")
            logger.error(f"Raw response: {response['text'][:500]}")
            # Return minimal metadata on parse failure with ALL required fields
            return {
                "title": "Unknown",
                "author": None,
                "duration": None,
                "description": None,
                "topics": [],
                "keywords": [],
                "content_type": "article",  # Default content type
                "difficulty_level": None,
                "language": "en",
                "extraction_confidence": 0.1,
                "_token_usage": {
                    'input_tokens': response['input_tokens'],
                    'output_tokens': response['output_tokens']
                }
            }

    def generate_match_reasoning(
        self,
        content_metadata: Dict[str, Any],
        learning_path_name: str,
        learning_path_description: Optional[str],
        vector_similarity: float,
        keyword_overlap: float
    ) -> str:
        """
        Use Claude to generate detailed reasoning for a learning path match.

        Args:
            content_metadata: Extracted content metadata
            learning_path_name: Learning path name
            learning_path_description: Learning path description
            vector_similarity: Vector similarity score
            keyword_overlap: Keyword overlap score

        Returns:
            Detailed reasoning text
        """
        system_prompt = """You are an expert educational advisor.
Generate concise, insightful explanations for why educational content matches
a specific learning path. Focus on topic overlap, skill coverage, and learning progression.
Keep explanations to 1-2 sentences."""

        user_prompt = f"""Explain why this content matches the learning path:

Content:
- Title: {content_metadata.get('title', 'Unknown')}
- Topics: {', '.join(content_metadata.get('topics', []))}
- Type: {content_metadata.get('content_type', 'unknown')}
- Description: {(content_metadata.get('description') or 'N/A')[:200]}

Learning Path:
- Name: {learning_path_name}
- Description: {learning_path_description or 'N/A'}

Similarity Scores:
- Semantic similarity: {vector_similarity:.2f}
- Keyword overlap: {keyword_overlap:.2f}

Generate a concise 1-2 sentence explanation of the match quality."""

        response = self.invoke_claude(
            prompt=user_prompt,
            system_prompt=system_prompt,
            max_tokens=200,
            temperature=0.3
        )

        return response['text'].strip()

    def claude_semantic_scoring(
        self,
        content_metadata: Dict[str, Any],
        candidate_paths: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        Use Claude to semantically score and rank candidate learning paths.

        This is the CORE of the improved matching system. Instead of relying
        solely on vector similarity, Claude evaluates semantic fit and provides
        nuanced scoring based on topic relevance, skill alignment, and learning progression.

        Args:
            content_metadata: Extracted content metadata with title, topics, description
            candidate_paths: List of candidate learning paths from hybrid search
                Each dict should contain: path_name, description, vector_similarity, keyword_overlap

        Returns:
            List of paths with Claude's semantic scores, sorted by score descending
        """
        system_prompt = """You are an expert educational advisor specializing in AI/ML curriculum design.
Your task is to evaluate how well educational content matches learning paths.

Scoring criteria:
- Topic alignment: Does the content cover topics central to this learning path?
- Skill progression: Does the content fit the learning path's skill level?
- Conceptual relevance: Is the content semantically related to the path's core concepts?
- Learning value: Would this content benefit someone following this learning path?

Return ONLY valid JSON with no additional text."""

        # Build candidate summary (limit to preserve tokens and avoid timeout)
        candidates_summary = []
        for i, path in enumerate(candidate_paths[:10], 1):  # Limit to 10 candidates to avoid timeout
            candidates_summary.append({
                "id": i,
                "name": path.get('path_name', 'Unknown'),
                "description": (path.get('description') or '')[:300]  # Truncate descriptions
            })

        user_prompt = f"""Evaluate how well this content matches each learning path candidate and identify the TOP 3 best matches.

Content:
- Title: {content_metadata.get('title', 'Unknown')}
- Topics: {', '.join(content_metadata.get('topics', [])[:10])}
- Type: {content_metadata.get('content_type', 'unknown')}

Candidates:
{json.dumps(candidates_summary, indent=2)}

Return ONLY the top 3 matches as JSON (sorted by match quality):
[
  {{"id": 1, "semantic_score": 0.85, "reasoning": "Brief 1-sentence explanation"}},
  {{"id": 2, "semantic_score": 0.72, "reasoning": "Brief 1-sentence explanation"}},
  {{"id": 3, "semantic_score": 0.65, "reasoning": "Brief 1-sentence explanation"}}
]"""

        try:
            response = self.invoke_claude(
                prompt=user_prompt,
                system_prompt=system_prompt,
                max_tokens=800,  # Reduced - only top 3 with brief reasoning
                temperature=0.0   # Deterministic scoring
            )

            # Parse JSON response
            response_text = response['text'].strip()

            # Remove markdown code blocks if present
            if response_text.startswith('```'):
                lines = response_text.split('\n')
                if len(lines) >= 3:
                    response_text = '\n'.join(lines[1:-1])

            claude_scores = json.loads(response_text)

            # Merge Claude scores back into candidate paths
            scored_paths = []
            for score_entry in claude_scores:
                candidate_id = score_entry['id']
                if 1 <= candidate_id <= len(candidate_paths):
                    path = candidate_paths[candidate_id - 1].copy()
                    path['claude_semantic_score'] = score_entry['semantic_score']
                    path['claude_reasoning'] = score_entry['reasoning']
                    # Compute final confidence using Claude's score
                    # Blend: 70% Claude semantic + 15% vector + 15% keyword
                    path['confidence'] = (
                        0.70 * score_entry['semantic_score'] +
                        0.15 * path.get('vector_similarity', 0) +
                        0.15 * path.get('keyword_overlap', 0)
                    )
                    scored_paths.append(path)

            # Sort by final confidence score
            scored_paths.sort(key=lambda x: x['confidence'], reverse=True)

            logger.info(
                f"Claude semantic scoring complete. "
                f"Top match: {scored_paths[0]['path_name']} "
                f"(confidence: {scored_paths[0]['confidence']:.2%}, "
                f"claude_score: {scored_paths[0]['claude_semantic_score']:.2%})"
            )

            return scored_paths

        except (json.JSONDecodeError, KeyError, IndexError) as e:
            logger.error(f"Failed to parse Claude semantic scoring response: {e}")
            logger.error(f"Raw response: {response.get('text', '')[:500]}")
            # Fallback: Return original candidates sorted by vector similarity
            logger.warning("Falling back to original hybrid scores")
            return sorted(
                candidate_paths,
                key=lambda x: x.get('combined', 0),
                reverse=True
            )

    # ========================================================================
    # Titan Embeddings V2 Operations
    # ========================================================================

    def generate_embedding(
        self,
        text: str,
        dimensions: int = 1024,
        normalize: bool = True
    ) -> List[float]:
        """
        Generate embedding using Titan Embeddings V2.

        Args:
            text: Input text to embed
            dimensions: Embedding dimensions (256, 512, or 1024)
            normalize: Normalize to unit vector (L2 norm = 1)

        Returns:
            List of floats representing the embedding vector

        Raises:
            ClientError: If Bedrock API call fails
        """
        if dimensions not in [256, 512, 1024]:
            raise ValueError("Dimensions must be 256, 512, or 1024")

        request_body = {
            "inputText": text,
            "dimensions": dimensions,
            "normalize": normalize
        }

        try:
            logger.debug(f"Generating embedding for text length: {len(text)} chars")

            response = self.client.invoke_model(
                modelId=TITAN_EMBEDDINGS_MODEL_ID,
                body=json.dumps(request_body)
            )

            response_body = json.loads(response['body'].read())
            embedding = response_body.get('embedding', [])

            logger.debug(f"Generated {dimensions}-dimensional embedding")
            return embedding

        except ClientError as e:
            error_code = e.response['Error']['Code']
            error_message = e.response['Error']['Message']
            logger.error(f"Titan embedding failed: {error_code} - {error_message}")
            raise

    def generate_content_embedding(
        self,
        title: str,
        description: Optional[str],
        topics: List[str],
        keywords: List[str]
    ) -> List[float]:
        """
        Generate embedding for educational content.

        Combines title, description, topics, and keywords into semantic representation.

        Args:
            title: Content title
            description: Content description
            topics: List of topics
            keywords: List of keywords

        Returns:
            1024-dimensional embedding vector
        """
        # Combine all text fields with weights
        text_parts = [f"Title: {title}"]

        if description:
            text_parts.append(f"Description: {description[:500]}")  # Limit desc length

        if topics:
            text_parts.append(f"Topics: {', '.join(topics)}")

        if keywords:
            text_parts.append(f"Keywords: {', '.join(keywords)}")

        combined_text = "\n".join(text_parts)

        return self.generate_embedding(
            text=combined_text,
            dimensions=1024,
            normalize=True
        )

    def generate_learning_path_embedding(
        self,
        name: str,
        description: Optional[str] = None,
        keywords: Optional[List[str]] = None
    ) -> List[float]:
        """
        Generate embedding for a learning path.

        Args:
            name: Learning path name
            description: Learning path description
            keywords: Learning path keywords

        Returns:
            1024-dimensional embedding vector
        """
        text_parts = [f"Learning Path: {name}"]

        if description:
            text_parts.append(f"Description: {description}")

        if keywords:
            text_parts.append(f"Keywords: {', '.join(keywords)}")

        combined_text = "\n".join(text_parts)

        return self.generate_embedding(
            text=combined_text,
            dimensions=1024,
            normalize=True
        )
