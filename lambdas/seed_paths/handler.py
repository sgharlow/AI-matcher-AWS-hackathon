"""
Data Seeding Lambda - Populate learning paths with embeddings.

This Lambda is used to seed the learning_paths table with 159 predefined categories
and generate embeddings for each using Amazon Bedrock Titan Embed.

Input:
{
    "action": "seed_paths"
}

Output:
{
    "status": "success",
    "message": "Successfully seeded 159 learning paths",
    "paths_seeded": 159,
    "embeddings_generated": 159
}
"""

import json
import os
import asyncio
import logging
import asyncpg
import boto3

# Setup logging
logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"))
logger = logging.getLogger(__name__)

# Import rich descriptions and synonym expansion
from rich_descriptions import get_description
from synonyms import process_keywords_with_synonyms

# 159 AI Learning Path Categories
LEARNING_PATHS = [
    "Python Programming for Machine Learning",
    "Mathematical Foundations for AI",
    "Statistical Methods for Machine Learning",
    "Linear Algebra for Neural Networks",
    "Probability Theory and Distributions",
    "Calculus and Optimization for ML",
    "Data Structures and Algorithms for AI",
    "Scientific Computing Fundamentals",
    "Data Analysis and Exploration",
    "Feature Engineering and Selection",
    "Data Preprocessing and Transformation",
    "Exploratory Data Analysis Techniques",
    "Supervised Learning Foundations",
    "Unsupervised Learning Methods",
    "Semi-Supervised Learning Approaches",
    "Linear Models and Regression",
    "Tree-Based Methods and Ensembles",
    "Support Vector Machines and Kernel Methods",
    "Clustering Algorithms and Applications",
    "Dimensionality Reduction Techniques",
    "Anomaly Detection and Outlier Analysis",
    "Time Series Analysis and Forecasting",
    "Bayesian Methods in Machine Learning",
    "Probabilistic Graphical Models",
    "Reinforcement Learning Fundamentals",
    "Deep Reinforcement Learning",
    "Multi-Armed Bandits and Optimization",
    "Neural Network Architecture Design",
    "Convolutional Neural Networks for Vision",
    "Recurrent Networks for Sequential Data",
    "Attention Mechanisms and Transformers",
    "Generative Adversarial Networks",
    "Variational Autoencoders and Generative Models",
    "Deep Learning Optimization Techniques",
    "Regularization and Generalization in Deep Learning",
    "Transfer Learning and Domain Adaptation",
    "Multi-Task and Meta-Learning",
    "Few-Shot and Zero-Shot Learning",
    "Self-Supervised Learning Methods",
    "Contrastive Learning Approaches",
    "Large Language Model Fundamentals",
    "Prompt Engineering and In-Context Learning",
    "Fine-Tuning Language Models",
    "Retrieval-Augmented Generation Systems",
    "Language Model Alignment and Control",
    "Conversational AI and Dialog Systems",
    "Code Generation with Language Models",
    "Multimodal Foundation Models",
    "Diffusion Models for Generation",
    "Neural Image Synthesis",
    "Audio Generation and Synthesis",
    "Video Generation and Manipulation",
    "Natural Language Understanding",
    "Text Classification and Categorization",
    "Information Extraction from Text",
    "Named Entity Recognition and Linking",
    "Sentiment Analysis and Opinion Mining",
    "Question Answering Systems",
    "Text Summarization Techniques",
    "Machine Translation and Multilingual NLP",
    "Speech Recognition and Processing",
    "Document Understanding and Analysis",
    "Topic Modeling and Text Mining",
    "Language Model Evaluation Methods",
    "Computer Vision Fundamentals",
    "Image Classification and Recognition",
    "Object Detection and Localization",
    "Image Segmentation Methods",
    "Face Recognition and Analysis",
    "Human Pose Estimation",
    "Scene Understanding and Reconstruction",
    "Video Analysis and Understanding",
    "Action Recognition in Video",
    "3D Computer Vision",
    "Medical Image Analysis",
    "Optical Character Recognition",
    "Visual Question Answering",
    "Image Enhancement and Restoration",
    "Data Pipeline Architecture",
    "Stream Processing for Real-Time ML",
    "Batch Processing at Scale",
    "Data Quality and Validation",
    "Feature Store Design and Management",
    "Data Versioning and Lineage",
    "Vector Database Systems",
    "Graph Databases for ML",
    "Time Series Data Management",
    "Distributed Computing for ML",
    "Model Deployment Strategies",
    "Model Serving and Inference Optimization",
    "Model Monitoring and Observability",
    "A/B Testing and Experimentation",
    "Continuous Integration for ML",
    "Model Versioning and Registry",
    "Container Orchestration for ML",
    "Edge Deployment and Optimization",
    "Model Compression and Quantization",
    "Hardware Acceleration for ML",
    "API Design for ML Services",
    "Microservices Architecture for AI",
    "Event-Driven ML Systems",
    "Serverless Machine Learning",
    "ML Infrastructure Automation",
    "Fairness in Machine Learning",
    "Bias Detection and Mitigation",
    "Model Interpretability and Explainability",
    "Privacy-Preserving Machine Learning",
    "Differential Privacy Techniques",
    "Federated Learning Systems",
    "Adversarial Robustness",
    "AI Safety and Alignment",
    "Ethical AI Development",
    "Regulatory Compliance for AI",
    "Data Governance for ML",
    "Model Risk Management",
    "Healthcare Predictive Analytics",
    "Clinical Decision Support Systems",
    "Drug Discovery and Development",
    "Genomics and Personalized Medicine",
    "Medical Imaging Diagnostics",
    "Financial Risk Modeling",
    "Algorithmic Trading Strategies",
    "Fraud Detection and Prevention",
    "Credit Scoring and Underwriting",
    "Insurance Risk Assessment",
    "Customer Behavior Analytics",
    "Recommendation Systems Design",
    "Personalization Engines",
    "Dynamic Pricing and Revenue Optimization",
    "Churn Prediction and Retention",
    "Manufacturing Quality Control",
    "Predictive Maintenance Systems",
    "Supply Chain Optimization",
    "Demand Forecasting Methods",
    "Inventory Management with ML",
    "Autonomous Systems Development",
    "Robotics Perception and Control",
    "Navigation and Path Planning",
    "Sensor Fusion and Integration",
    "Smart City Applications",
    "Energy Systems Optimization",
    "Climate and Weather Modeling",
    "Agricultural Technology Applications",
    "Retail Analytics and Optimization",
    "Marketing Attribution Modeling",
    "Content Moderation Systems",
    "Social Media Analytics",
    "Search and Ranking Systems",
    "Ad Targeting and Optimization",
    "Educational Technology Systems",
    "Legal Document Analysis",
    "HR Analytics and Talent Management",
    "Real Estate Valuation Models",
    "Logistics and Route Optimization",
    "Cybersecurity Threat Detection",
    "Network Traffic Analysis",
    "Sports Performance Analytics",
    "Entertainment and Media AI",
    "Scientific Research Applications"
]


async def get_db_credentials():
    """Fetch database credentials from Secrets Manager."""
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


def generate_embedding(text: str) -> list:
    """Generate embedding using Amazon Bedrock Titan Embed."""
    bedrock_runtime = boto3.client('bedrock-runtime', region_name='us-east-1')

    try:
        response = bedrock_runtime.invoke_model(
            modelId='amazon.titan-embed-text-v2:0',
            body=json.dumps({
                "inputText": text,
                "dimensions": 1024,
                "normalize": True
            })
        )

        result = json.loads(response['body'].read())
        return result['embedding']
    except Exception as e:
        logger.error(f"Error generating embedding for '{text}': {str(e)}")
        raise


def extract_keywords(path_name: str) -> list:
    """Extract keywords from learning path name."""
    # Simple keyword extraction: split by common separators
    import re
    words = re.findall(r'\w+', path_name.lower())
    # Remove common stop words
    stop_words = {'for', 'and', 'the', 'with', 'in', 'to', 'of', 'on'}
    keywords = [word for word in words if word not in stop_words and len(word) > 2]
    return keywords


def extract_keywords_from_description(description: str, max_keywords: int = 20) -> list:
    """
    Extract keywords from description text (not just name).
    This provides much richer keyword sets for better matching.
    """
    if not description:
        return []

    import re

    # Extract words
    words = re.findall(r'\b[a-z]+\b', description.lower())

    # Extended stop words list
    stop_words = {
        'a', 'an', 'and', 'are', 'as', 'at', 'be', 'by', 'for', 'from',
        'has', 'he', 'in', 'is', 'it', 'its', 'of', 'on', 'that', 'the',
        'to', 'was', 'will', 'with', 'this', 'you', 'your', 'can', 'or',
        'learn', 'master', 'covering', 'covers', 'includes', 'including'
    }

    # Filter and deduplicate
    keywords = []
    seen = set()
    for word in words:
        if word not in stop_words and word not in seen and len(word) > 2:
            keywords.append(word)
            seen.add(word)
            if len(keywords) >= max_keywords:
                break

    return keywords


def extract_topics_from_description(description: str, max_topics: int = 5) -> list:
    """
    Extract main topics from a learning path description.
    Uses pattern matching to identify key ML/AI themes.
    """
    if not description:
        return []

    import re

    # Common ML/AI topic patterns
    topic_patterns = [
        r'neural network',
        r'deep learning',
        r'machine learning',
        r'reinforcement learning',
        r'computer vision',
        r'natural language',
        r'optimization',
        r'training',
        r'deployment',
        r'supervised learning',
        r'unsupervised learning',
        r'classification',
        r'regression',
        r'clustering',
        r'transformer',
        r'attention',
        r'convolution',
        r'recurrent',
        r'data engineering',
        r'mlops',
        r'fairness',
        r'ethics',
        r'architecture',
        r'regularization',
    ]

    topics = []
    desc_lower = description.lower()

    for pattern in topic_patterns:
        if pattern in desc_lower and len(topics) < max_topics:
            # Capitalize each word
            topic = ' '.join(word.capitalize() for word in pattern.split())
            if topic not in topics:
                topics.append(topic)

    return topics


async def seed_learning_paths(force_reseed: bool = False) -> dict:
    """
    Seed learning paths with embeddings.

    Args:
        force_reseed: If True, truncate tables before seeding

    Returns:
        Dict with seeding result
    """
    conn = None
    paths_seeded = 0
    embeddings_generated = 0

    try:
        logger.info(f"Starting to seed {len(LEARNING_PATHS)} learning paths (force_reseed={force_reseed})")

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

        # If force_reseed, truncate tables
        if force_reseed:
            logger.info("Force reseed requested - truncating tables")
            await conn.execute("TRUNCATE learning_paths CASCADE")
            await conn.execute("TRUNCATE content_cache CASCADE")
            logger.info("Tables truncated successfully")
        else:
            # Check if data already exists
            existing_count = await conn.fetchval("SELECT COUNT(*) FROM learning_paths")
            if existing_count > 0:
                logger.info(f"Found {existing_count} existing learning paths. Skipping seeding.")
                return {
                    "status": "skipped",
                    "message": f"Database already contains {existing_count} learning paths",
                    "paths_seeded": 0,
                    "embeddings_generated": 0
                }

        # Process each learning path
        for idx, path_name in enumerate(LEARNING_PATHS, 1):
            try:
                logger.info(f"Processing {idx}/{len(LEARNING_PATHS)}: {path_name}")

                # Get rich description FIRST
                description = get_description(path_name)

                # Extract keywords from DESCRIPTION (not just name!)
                raw_keywords = extract_keywords_from_description(description, max_keywords=20)
                logger.info(f"  Extracted {len(raw_keywords)} raw keywords: {raw_keywords[:5]}")

                # Expand with synonyms and normalize
                keywords = process_keywords_with_synonyms(raw_keywords, max_keywords=30)
                logger.info(f"  Expanded to {len(keywords)} keywords with synonyms: {keywords[:8]}")

                # Extract topics from DESCRIPTION
                topics = extract_topics_from_description(description, max_topics=5)
                logger.info(f"  Extracted {len(topics)} topics: {topics}")

                # Generate embedding with SAME structure as content embeddings
                # This ensures embeddings are in the same semantic space!
                embedding_text_parts = [f"Title: {path_name}"]
                if description:
                    embedding_text_parts.append(f"Description: {description[:500]}")
                if topics:
                    embedding_text_parts.append(f"Topics: {', '.join(topics)}")
                if keywords:
                    embedding_text_parts.append(f"Keywords: {', '.join(keywords)}")

                embedding_text = "\n".join(embedding_text_parts)
                embedding = generate_embedding(embedding_text)
                embeddings_generated += 1
                logger.info(f"  Generated symmetric embedding (dimension: {len(embedding)})")

                # Insert into database
                # Convert embedding list to string format for PostgreSQL vector type
                # Use same format as database_service: no spaces between elements
                embedding_str = '[' + ','.join(str(x) for x in embedding) + ']'
                await conn.execute("""
                    INSERT INTO learning_paths (name, description, keywords, embedding, metadata)
                    VALUES ($1, $2, $3, $4::vector, $5)
                    ON CONFLICT (name) DO NOTHING
                """,
                    path_name,
                    description,
                    keywords,
                    embedding_str,
                    json.dumps({"category": "ai", "source": "seeded"})
                )
                paths_seeded += 1
                logger.info(f"  Inserted into database (total: {paths_seeded})")

                # Log progress every 10 paths
                if idx % 10 == 0:
                    logger.info(f"Progress: {idx}/{len(LEARNING_PATHS)} completed ({100*idx/len(LEARNING_PATHS):.1f}%)")

            except Exception as e:
                logger.error(f"Error processing path '{path_name}': {str(e)}")
                # Continue with next path instead of failing completely
                continue

        # Verify final count
        final_count = await conn.fetchval("SELECT COUNT(*) FROM learning_paths")
        logger.info(f"Seeding complete. Total paths in database: {final_count}")

        return {
            "status": "success",
            "message": f"Successfully seeded {paths_seeded} learning paths",
            "paths_seeded": paths_seeded,
            "embeddings_generated": embeddings_generated,
            "total_in_database": final_count
        }

    except Exception as e:
        logger.error(f"Seeding failed: {str(e)}", exc_info=True)
        return {
            "status": "error",
            "message": f"Seeding failed: {str(e)}",
            "paths_seeded": paths_seeded,
            "embeddings_generated": embeddings_generated
        }

    finally:
        if conn:
            await conn.close()
            logger.info("Database connection closed")


async def run_database_migration() -> dict:
    """Run database schema migrations."""
    conn = None
    try:
        logger.info("Starting database migration...")

        # Get database credentials
        creds = await get_db_credentials()

        # Connect to database
        conn = await asyncpg.connect(
            host=creds["host"],
            port=creds["port"],
            database=creds["database"],
            user=creds["user"],
            password=creds["password"],
            timeout=30
        )

        # Update hybrid_match_learning_paths function with Dice coefficient and new weights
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

        await conn.execute(migration_sql)
        logger.info("Migration complete: Updated hybrid_match_learning_paths function")

        return {
            "status": "success",
            "message": "Database migration completed successfully",
            "changes": [
                "Updated hybrid_match_learning_paths to use Dice coefficient",
                "Changed formula weights to 0.6 vector + 0.4 keyword"
            ]
        }

    except Exception as e:
        logger.error(f"Migration failed: {str(e)}", exc_info=True)
        return {
            "status": "error",
            "message": f"Migration failed: {str(e)}"
        }

    finally:
        if conn:
            await conn.close()


def lambda_handler(event: dict, context) -> dict:
    """
    Lambda handler entry point.

    Args:
        event: Lambda event (expects {"action": "seed_paths"}, {"action": "force_reseed"}, or {"action": "migrate"})
        context: Lambda context

    Returns:
        Seeding or migration result
    """
    try:
        action = event.get("action")

        if action not in ["seed_paths", "force_reseed", "migrate"]:
            return {
                "statusCode": 400,
                "body": json.dumps({
                    "error": "Invalid action",
                    "message": "Expected action='seed_paths', 'force_reseed', or 'migrate'"
                })
            }

        if action == "migrate":
            # Run database migration
            result = asyncio.run(run_database_migration())
            status_code = 200 if result["status"] == "success" else 500
            return {
                "statusCode": status_code,
                "body": json.dumps(result)
            }
        else:
            # Run async seeding with force flag if requested
            force_reseed = (action == "force_reseed")
            result = asyncio.run(seed_learning_paths(force_reseed=force_reseed))
            status_code = 200 if result["status"] in ["success", "skipped"] else 500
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
