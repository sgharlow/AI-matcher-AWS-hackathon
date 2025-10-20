"""
Database Seeder Lambda - Runs inside VPC to seed learning paths with embeddings.

This Lambda function:
1. Reads learning path categories from embedded data
2. Generates descriptions using Claude
3. Generates embeddings using Bedrock Titan
4. Inserts paths with embeddings into database

Can be invoked manually or via CloudFormation custom resource.
"""

import json
import os
import asyncio
import logging
from typing import List, Dict, Any
import boto3

# Import shared services
from shared.services.database_service import DatabaseService
from shared.services.bedrock_service import BedrockService
from shared.utils.logging_utils import setup_logging

setup_logging(os.environ.get("LOG_LEVEL", "INFO"))
logger = logging.getLogger(__name__)

# Learning path categories (embedded to avoid file I/O issues in Lambda)
LEARNING_PATHS = [
    "Deep Learning Fundamentals",
    "Neural Networks and Backpropagation",
    "Convolutional Neural Networks (CNNs)",
    "Recurrent Neural Networks (RNNs)",
    "Long Short-Term Memory (LSTM) Networks",
    "Transformer Architecture and Attention Mechanisms",
    "Natural Language Processing (NLP) Basics",
    "Computer Vision Fundamentals",
    "Generative Adversarial Networks (GANs)",
    "Reinforcement Learning Basics",
    "Machine Learning Foundations",
    "Supervised Learning Algorithms",
    "Unsupervised Learning and Clustering",
    "Transfer Learning and Fine-Tuning",
    "Model Training and Optimization",
    "Gradient Descent and Optimizers",
    "Regularization Techniques",
    "Hyperparameter Tuning",
    "Model Evaluation and Metrics",
    "Cross-Validation and Test Strategies",
    "Image Classification and Recognition",
    "Object Detection and Localization",
    "Semantic Segmentation",
    "Instance Segmentation",
    "Image Generation and Synthesis",
    "Style Transfer and Image-to-Image Translation",
    "Video Understanding and Analysis",
    "Optical Character Recognition (OCR)",
    "Facial Recognition and Detection",
    "Pose Estimation and Tracking",
    "Text Classification and Sentiment Analysis",
    "Named Entity Recognition (NER)",
    "Machine Translation",
    "Text Summarization",
    "Question Answering Systems",
    "Chatbots and Conversational AI",
    "Speech Recognition and Synthesis",
    "Language Modeling",
    "Word Embeddings (Word2Vec, GloVe)",
    "Contextual Embeddings (BERT, ELMo)",
    "Sequence-to-Sequence Models",
    "Encoder-Decoder Architectures",
    "Beam Search and Decoding Strategies",
    "Graph Neural Networks (GNNs)",
    "Attention Mechanisms",
    "Self-Attention and Multi-Head Attention",
    "BERT and Transformer-based Models",
    "GPT Models and Language Generation",
    "Large Language Models (LLMs)",
]


async def seed_database(
    db: DatabaseService,
    bedrock: BedrockService,
    paths: List[str],
    batch_size: int = 10
) -> Dict[str, Any]:
    """
    Seed database with learning paths.

    Args:
        db: Database service instance
        bedrock: Bedrock service instance
        paths: List of learning path names
        batch_size: Number of paths to process in each batch

    Returns:
        Dict with success/failure counts and details
    """
    successful = 0
    failed = 0
    errors = []

    logger.info(f"Starting to seed {len(paths)} learning paths")

    for i in range(0, len(paths), batch_size):
        batch = paths[i:i + batch_size]
        logger.info(f"Processing batch {i//batch_size + 1}: {len(batch)} paths")

        for path_name in batch:
            try:
                # Check if path already exists
                existing_count = await db.get_learning_path_count()
                if existing_count > 0:
                    # Check if this specific path exists
                    query = "SELECT COUNT(*) FROM learning_paths WHERE name = $1"
                    count = await db._pool.fetchval(query, path_name)
                    if count > 0:
                        logger.info(f"Skipping existing path: {path_name}")
                        successful += 1
                        continue

                # Generate description using Claude
                description_prompt = f"""Generate a concise 2-3 sentence description for the learning path: "{path_name}"

This description will help match educational content to appropriate learning paths.
Focus on key concepts, skills, and typical applications.

Return only the description, no preamble."""

                response = bedrock.invoke_claude(
                    prompt=description_prompt,
                    max_tokens=200,
                    temperature=0.3
                )
                description = response['text'].strip()

                # Generate keywords from name and description
                keywords = extract_keywords(path_name, description)

                # Generate embedding using combined text
                embedding_text = f"{path_name}. {description}"
                embedding = bedrock.generate_embedding(embedding_text)

                # Insert into database
                await db.insert_learning_path(
                    name=path_name,
                    description=description,
                    keywords=keywords,
                    embedding=embedding
                )

                successful += 1
                logger.info(f"✓ Seeded: {path_name}")

            except Exception as e:
                failed += 1
                error_msg = f"Failed to seed {path_name}: {str(e)}"
                logger.error(error_msg)
                errors.append(error_msg)

        # Small delay between batches to avoid rate limits
        if i + batch_size < len(paths):
            await asyncio.sleep(1)

    result = {
        "total": len(paths),
        "successful": successful,
        "failed": failed,
        "errors": errors[:10]  # Return first 10 errors
    }

    logger.info(f"Seeding complete: {successful} successful, {failed} failed")
    return result


def extract_keywords(name: str, description: str) -> List[str]:
    """Extract keywords from path name and description."""
    import re

    # Combine name and description
    text = f"{name} {description}".lower()

    # Remove special characters and split
    words = re.findall(r'\b[a-z]{3,}\b', text)

    # Remove common stop words
    stop_words = {'the', 'and', 'for', 'with', 'this', 'that', 'from', 'are', 'can',
                  'will', 'use', 'used', 'using', 'has', 'have', 'been', 'into'}
    keywords = [w for w in words if w not in stop_words]

    # Return unique keywords (up to 15)
    return list(dict.fromkeys(keywords))[:15]


def lambda_handler(event: dict, context) -> dict:
    """
    Lambda handler for database seeding.

    Event can contain:
    - action: "seed" | "verify" | "clear_cache"
    - batch_size: number of paths per batch (default: 10)
    """
    try:
        action = event.get('action', 'seed')
        batch_size = event.get('batch_size', 10)

        logger.info(f"DB Seeder invoked with action: {action}")

        # Get or create event loop
        try:
            loop = asyncio.get_event_loop()
            if loop.is_closed():
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)

        # Initialize services
        db = DatabaseService()
        bedrock = BedrockService(
            region_name=os.environ.get('AWS_REGION', 'us-east-1')
        )

        # Connect to database
        loop.run_until_complete(db.connect())

        if action == 'seed':
            # Seed the database
            result = loop.run_until_complete(
                seed_database(db, bedrock, LEARNING_PATHS, batch_size)
            )

            return {
                'statusCode': 200,
                'body': json.dumps({
                    'message': 'Database seeding completed',
                    'result': result
                })
            }

        elif action == 'verify':
            # Verify database state
            query = """
                SELECT
                    COUNT(*) as total,
                    COUNT(embedding) as with_embeddings,
                    COUNT(CASE WHEN array_length(keywords, 1) > 0 THEN 1 END) as with_keywords
                FROM learning_paths
            """
            row = loop.run_until_complete(db._pool.fetchrow(query))

            return {
                'statusCode': 200,
                'body': json.dumps({
                    'message': 'Database verification complete',
                    'stats': {
                        'total_paths': row['total'],
                        'with_embeddings': row['with_embeddings'],
                        'with_keywords': row['with_keywords'],
                        'embedding_coverage': f"{row['with_embeddings']/max(row['total'],1)*100:.1f}%"
                    }
                })
            }

        elif action == 'clear_cache':
            # Clear low-confidence cache entries
            query = "DELETE FROM content_cache WHERE confidence < 0.5 RETURNING url"
            rows = loop.run_until_complete(db._pool.fetch(query))

            return {
                'statusCode': 200,
                'body': json.dumps({
                    'message': 'Cache cleared',
                    'deleted_count': len(rows)
                })
            }

        elif action == 'migrate':
            # Run database migrations
            logger.info("Running database migrations...")

            # Update hybrid_match_learning_paths to use Dice coefficient and new weights
            migration_sql = """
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
                        -- Keyword overlap (Dice coefficient - more lenient than Jaccard)
                        CASE
                            WHEN array_length(lp.keywords, 1) > 0 AND array_length(query_keywords, 1) > 0
                            THEN (
                                2.0 * (
                                    SELECT COUNT(DISTINCT keyword)::FLOAT
                                    FROM unnest(lp.keywords) AS keyword
                                    WHERE keyword = ANY(query_keywords)
                                )
                            ) / (
                                array_length(lp.keywords, 1)::FLOAT + array_length(query_keywords, 1)::FLOAT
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
                    -- Multi-signal weighted combination
                    -- Optimized weights: 60% vector + 40% keyword (gives keywords more influence)
                    (0.6 * vec_similarity + 0.4 * kw_overlap) AS combined
                FROM similarity_scores
                ORDER BY combined DESC
                LIMIT limit_count;
            END;
            $$;
            """

            loop.run_until_complete(db._pool.execute(migration_sql))
            logger.info("Migration complete: Updated hybrid_match_learning_paths function")

            return {
                'statusCode': 200,
                'body': json.dumps({
                    'message': 'Database migration completed successfully',
                    'changes': [
                        'Updated hybrid_match_learning_paths to use Dice coefficient',
                        'Changed formula weights to 0.6 vector + 0.4 keyword'
                    ]
                })
            }

        else:
            return {
                'statusCode': 400,
                'body': json.dumps({
                    'error': f'Unknown action: {action}',
                    'valid_actions': ['seed', 'verify', 'clear_cache', 'migrate']
                })
            }

    except Exception as e:
        logger.error(f"Seeding Lambda failed: {str(e)}", exc_info=True)
        return {
            'statusCode': 500,
            'body': json.dumps({
                'error': str(e)
            })
        }
