# AWS Best Practices Guide for AI Agent Hackathon Project
## Learning Path Matcher System

**Document Version:** 1.0
**Last Updated:** 2025-10-15
**Target Deployment:** AWS Production Environment

---

## Table of Contents

1. [Amazon Bedrock Best Practices](#1-amazon-bedrock-best-practices)
2. [Aurora PostgreSQL Serverless v2 Best Practices](#2-aurora-postgresql-serverless-v2-best-practices)
3. [Step Functions Express Workflows](#3-step-functions-express-workflows)
4. [AWS Lambda Python 3.12](#4-aws-lambda-python-312)
5. [AWS CDK Python Best Practices](#5-aws-cdk-python-best-practices)
6. [Cross-Service Integration Patterns](#6-cross-service-integration-patterns)
7. [Cost Optimization Summary](#7-cost-optimization-summary)
8. [Well-Architected Framework Alignment](#8-well-architected-framework-alignment)

---

## 1. Amazon Bedrock Best Practices

### 1.1 Claude 3.5 Sonnet (anthropic.claude-sonnet-4-5-20250929-v1:0)

#### Decision: Implement Adaptive Retry with Exponential Backoff

**Rationale:**
- Claude 3.5 Sonnet has a fixed quota of 50 requests and 400,000 tokens per minute (non-adjustable)
- ThrottlingException errors are common during high-load scenarios
- Exponential backoff with jitter prevents thundering herd problems

**Implementation Recommendations:**

```python
from botocore.config import Config
import boto3

# Configure Bedrock client with adaptive retry mode
config = Config(
    retries={
        'max_attempts': 10,  # Increased from default 3
        'mode': 'adaptive'   # Uses adaptive retry strategy
    },
    read_timeout=60,
    connect_timeout=10
)

bedrock_runtime = boto3.client(
    'bedrock-runtime',
    region_name='us-east-1',
    config=config
)
```

**Alternatives Considered:**
- Standard retry mode (max 3 attempts) - Rejected: Insufficient for production workloads
- No retry logic - Rejected: Unacceptable user experience during throttling
- Manual retry with fixed delays - Rejected: Doesn't adapt to API behavior

**Critical Implementation Details:**

1. **Ensure 1-minute backoff alignment:**
   ```python
   # For quota errors, ensure retry waits full minute
   import time

   def invoke_with_quota_handling(model_id, payload):
       try:
           return bedrock_runtime.invoke_model(
               modelId=model_id,
               body=json.dumps(payload)
           )
       except Exception as e:
           if 'ThrottlingException' in str(e):
               # Wait for quota refresh (60 seconds)
               time.sleep(60)
               return bedrock_runtime.invoke_model(
                   modelId=model_id,
                   body=json.dumps(payload)
               )
           raise
   ```

2. **Use Cross-Region Inference Profiles (if available):**
   - Claude 3.5 Sonnet v2 requires inference profiles in certain regions
   - Distributes traffic across regions when one is unavailable
   - Check availability: `us-east-1`, `us-west-2`, `eu-west-1`

3. **Token Optimization (<3000 tokens/request):**
   ```python
   def optimize_claude_request(metadata: dict, candidates: list) -> dict:
       """Optimize prompt to stay under 3000 tokens"""

       # Limit candidate descriptions to essential info
       condensed_candidates = [
           {
               'name': c['path_name'],
               'similarity': f"{c['combined_score']:.2f}"
           }
           for c in candidates[:5]  # Only top 5 candidates
       ]

       # Compress metadata
       prompt = f"""Analyze and match (be concise):

   Content: {metadata.get('title', '')[:200]}
   Topics: {', '.join(metadata.get('topics', [])[:10])}

   Candidates: {json.dumps(condensed_candidates)}

   Return JSON with top 3 matches, confidence scores, and brief reasoning."""

       return {
           "anthropic_version": "bedrock-2023-05-31",
           "max_tokens": 2000,  # Set close to expected output
           "messages": [{"role": "user", "content": prompt}],
           "temperature": 0.1
       }
   ```

4. **Monitor with CloudWatch:**
   ```python
   import boto3

   cloudwatch = boto3.client('cloudwatch')

   # Track token usage
   cloudwatch.put_metric_data(
       Namespace='LearningMatcher/Bedrock',
       MetricData=[
           {
               'MetricName': 'TokensUsed',
               'Value': response_tokens,
               'Unit': 'Count',
               'Dimensions': [
                   {'Name': 'ModelId', 'Value': 'claude-3.5-sonnet'}
               ]
           }
       ]
   )
   ```

---

### 1.2 Titan Embeddings V2 (amazon.titan-embed-text-v2:0)

#### Decision: Use 1024 dimensions with normalization enabled

**Rationale:**
- Balances accuracy (99% of 1536-dim performance) with cost savings (33% reduction)
- Normalized embeddings improve RAG accuracy for cosine similarity
- 1024 dimensions align with pgvector index configuration

**Implementation Recommendations:**

```python
def generate_embedding(text: str, dimension: int = 1024) -> list:
    """Generate optimized Titan V2 embedding"""

    # Segment long documents (keep under 8192 tokens)
    # Average: 4.7 chars/token in English
    max_chars = 8192 * 4.7
    text_segment = text[:int(max_chars)]

    response = bedrock_runtime.invoke_model(
        modelId='amazon.titan-embed-text-v2:0',
        body=json.dumps({
            "inputText": text_segment,
            "dimensions": dimension,  # 256, 512, or 1024
            "normalize": True  # Critical for cosine similarity
        })
    )

    result = json.loads(response['body'].read())
    return result['embedding']
```

**Dimension Selection Matrix:**

| Dimensions | Accuracy vs 1024 | Storage Savings | Use Case |
|------------|------------------|-----------------|----------|
| 256 | 97% | 75% | High-volume, cost-sensitive |
| 512 | 99% | 50% | Balanced production workload |
| 1024 | 100% (baseline) | 33% vs 1536 | High-accuracy requirements |

**Decision for This Project: 1024 dimensions**
- Meeting <100ms query requirement needs HNSW index efficiency
- 1024 provides best accuracy without excessive storage costs
- Aligns with pgvector index configuration

**Alternatives Considered:**
- 1536 dimensions (V1 default) - Rejected: Unnecessary cost, marginal accuracy gain
- 512 dimensions - Considered: Good candidate if cost becomes primary concern
- 256 dimensions - Rejected: 3% accuracy loss too significant for matching quality

**Text Preprocessing Best Practices:**

```python
def prepare_text_for_embedding(metadata: dict) -> str:
    """Combine and optimize text for embedding generation"""

    components = []

    # Title (highest weight)
    if metadata.get('title'):
        components.append(metadata['title'])

    # Description (medium weight)
    if metadata.get('description'):
        # Limit to prevent token overflow
        components.append(metadata['description'][:500])

    # Topics and keywords (semantic richness)
    if metadata.get('topics'):
        components.append(' '.join(metadata['topics'][:10]))

    if metadata.get('keywords'):
        components.append(' '.join(metadata['keywords'][:10]))

    combined = ' '.join(components)

    # Ensure under token limit (8192 tokens = ~38,500 chars)
    return combined[:30000]
```

**Cost Optimization:**

```python
# Batch embeddings during off-peak if possible
# Pricing: $0.02 per million tokens

def estimate_embedding_cost(text: str) -> float:
    """Estimate cost for embedding generation"""
    # Average: 4.7 chars per token
    estimated_tokens = len(text) / 4.7
    cost_per_token = 0.02 / 1_000_000
    return estimated_tokens * cost_per_token

# Example: 2000 character text
# Estimated tokens: 2000 / 4.7 = 425 tokens
# Cost: 425 * ($0.02 / 1M) = $0.0000085
```

---

### 1.3 Error Handling and Monitoring

#### Decision: Separate monitoring for ThrottlingException vs ServiceUnavailableException

**Implementation:**

```python
import logging
from datetime import datetime

logger = logging.getLogger(__name__)

def invoke_bedrock_with_monitoring(model_id: str, payload: dict,
                                   operation: str = 'inference'):
    """Invoke Bedrock with comprehensive error handling"""

    start_time = datetime.now()

    try:
        response = bedrock_runtime.invoke_model(
            modelId=model_id,
            body=json.dumps(payload)
        )

        # Log success metrics
        duration_ms = (datetime.now() - start_time).total_seconds() * 1000
        log_metric('bedrock_success', duration_ms, operation)

        return json.loads(response['body'].read())

    except Exception as e:
        error_type = type(e).__name__

        if 'ThrottlingException' in str(e):
            # Quota exceeded - wait and retry
            logger.warning(f"Throttling on {model_id}: {str(e)}")
            log_metric('bedrock_throttle', 1, operation)
            raise

        elif 'ServiceUnavailableException' in str(e):
            # Temporary capacity issue - auto-resolves
            logger.info(f"Service unavailable (temporary): {str(e)}")
            log_metric('bedrock_unavailable', 1, operation)
            raise

        else:
            # Other errors
            logger.error(f"Bedrock error: {error_type} - {str(e)}")
            log_metric('bedrock_error', 1, operation, error_type)
            raise

def log_metric(metric_name: str, value: float, operation: str,
               error_type: str = None):
    """Send custom metrics to CloudWatch"""

    dimensions = [
        {'Name': 'Operation', 'Value': operation}
    ]

    if error_type:
        dimensions.append({'Name': 'ErrorType', 'Value': error_type})

    cloudwatch.put_metric_data(
        Namespace='LearningMatcher/Bedrock',
        MetricData=[{
            'MetricName': metric_name,
            'Value': value,
            'Unit': 'Count' if 'error' in metric_name else 'Milliseconds',
            'Dimensions': dimensions,
            'Timestamp': datetime.now()
        }]
    )
```

---

## 2. Aurora PostgreSQL Serverless v2 Best Practices

### 2.1 pgvector Extension Setup

#### Decision: Use pgvector 0.8.0 with HNSW indexing and relaxed_order scans

**Rationale:**
- pgvector 0.8.0 provides up to 9x faster queries and 100x more relevant results
- HNSW index delivers <100ms query performance for vector similarity
- Iterative scans solve the "overfiltering" problem when combining vector search with SQL filters
- Available on Aurora PostgreSQL 16.4 (your target version)

**Implementation Recommendations:**

```sql
-- Enable pgvector extension (in Aurora PostgreSQL 16.4)
CREATE EXTENSION IF NOT EXISTS vector;

-- Verify version (should be 0.8.0)
SELECT * FROM pg_available_extensions WHERE name = 'vector';

-- Create learning_paths table with optimized vector column
CREATE TABLE learning_paths (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR(255) UNIQUE NOT NULL,
    description TEXT,
    keywords TEXT[] NOT NULL,
    embedding vector(1024),  -- Titan V2 1024-dimensional
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Create HNSW index for fast similarity search
-- Target: <100ms query performance
CREATE INDEX idx_learning_paths_embedding
ON learning_paths
USING hnsw (embedding vector_cosine_ops)
WITH (ef_construction = 256);  -- Recommended for pgvector 0.6.0+

-- Additional indexes for hybrid search
CREATE INDEX idx_learning_paths_keywords
ON learning_paths
USING gin(keywords);

-- Enable parallel index building (pgvector 0.7.0+)
-- This makes index creation up to 30x faster
SET max_parallel_maintenance_workers = 4;
```

**HNSW Index Configuration Parameters:**

| Parameter | Recommended Value | Rationale |
|-----------|------------------|-----------|
| `ef_construction` | 256 | Optimal for pgvector 0.6.0+ with parallel builds |
| `m` | 16 (default) | Good balance of recall and index size |
| Memory overhead | 90GB for 1M vectors | Plan ACU capacity accordingly |

**Query Optimization with pgvector 0.8.0:**

```sql
-- Configure iterative scan parameters for optimal performance
-- These settings provide best balance of recall and latency

-- SET for session or configure in parameter group
SET hnsw.relaxed_order = true;  -- Enable relaxed ordering (95-99% recall, sub-second latency)
SET hnsw.max_scan_tuples = 1000;  -- Control recall vs performance tradeoff
SET hnsw.scan_mem_multiplier = 2;  -- Improve recall (multiple of work_mem)

-- Example query with filters (pgvector 0.8.0 handles this efficiently)
SELECT
    id,
    name,
    description,
    1 - (embedding <=> $1::vector) as similarity,
    keywords
FROM learning_paths
WHERE
    -- pgvector 0.8.0's iterative scan handles filters efficiently
    'machine-learning' = ANY(keywords)
    AND metadata->>'difficulty' = 'intermediate'
ORDER BY embedding <=> $1::vector
LIMIT 10;
```

**Alternatives Considered:**
- IVFFlat index - Rejected: HNSW provides better accuracy and performance
- pgvector 0.5.1 - Rejected: Significantly slower index builds and filtered queries
- No index (sequential scan) - Only viable for <1000 vectors

**Performance Benchmarks:**
- HNSW index build: 30x faster with pgvector 0.7.0+ parallel builds
- Binary quantization: 67x faster builds (with recall tradeoff - test before use)
- Scalar quantization (halfvec): 50% storage savings with similar accuracy

---

### 2.2 ACU Scaling Configuration (0.5-1 ACU Target)

#### Decision: Set minimum 0.5 ACU, maximum 2 ACU with RDS Proxy for connection pooling

**Rationale:**
- 0.5 ACU minimum supports working set in buffer pool during idle periods
- RDS Proxy required for Lambda connection pooling (Data API not available in v2)
- Conservative scale-down prevents cache eviction and performance degradation
- 2 ACU maximum handles HNSW index memory requirements with headroom

**Implementation Recommendations:**

```python
# CDK Stack Configuration
from aws_cdk import (
    aws_rds as rds,
    aws_ec2 as ec2,
)

# Aurora Serverless v2 cluster
db_cluster = rds.DatabaseCluster(self, "Database",
    engine=rds.DatabaseClusterEngine.aurora_postgres(
        version=rds.AuroraPostgresEngineVersion.VER_16_4
    ),
    serverless_v2_min_capacity=0.5,  # Minimum for working set
    serverless_v2_max_capacity=2.0,  # Handles HNSW index + queries
    vpc=vpc,
    vpc_subnets=ec2.SubnetSelection(
        subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS
    ),
    default_database_name="learning_matcher",
    removal_policy=RemovalPolicy.SNAPSHOT,
    backup=rds.BackupProps(
        retention=Duration.days(7)
    ),
    cloudwatch_logs_exports=['postgresql'],  # Enable query logging
    parameters={
        'max_connections': 'LEAST({DBInstanceClassMemory/9531392},5000)',
        'shared_buffers': '{DBInstanceClassMemory/32768}',  # Auto-tuned
        'work_mem': '64MB',  # For HNSW index operations
        'maintenance_work_mem': '512MB'  # For index builds
    }
)

# RDS Proxy for connection pooling (critical for Lambda)
db_proxy = rds.DatabaseProxy(self, "DatabaseProxy",
    proxy_target=rds.ProxyTarget.from_cluster(db_cluster),
    secrets=[db_cluster.secret],
    vpc=vpc,
    db_proxy_name="learning-matcher-proxy",
    require_tls=True,
    max_connections_percent=90,  # Leave 10% headroom
    max_idle_connections_percent=50,
    connection_borrow_timeout=Duration.seconds(120),
    init_query="SET search_path TO public"
)
```

**Connection Pooling Strategy:**

```python
import asyncpg
import os
from functools import lru_cache

# Connection pool configuration
DB_PROXY_ENDPOINT = os.environ['DB_PROXY_ENDPOINT']
DB_NAME = os.environ['DB_NAME']
DB_SECRET_ARN = os.environ['DB_SECRET_ARN']

@lru_cache(maxsize=1)
def get_connection_pool():
    """Create singleton connection pool"""
    # Note: In Lambda, pool persists across warm invocations
    return asyncpg.create_pool(
        host=DB_PROXY_ENDPOINT,
        port=5432,
        database=DB_NAME,
        user=get_secret_value('username'),
        password=get_secret_value('password'),
        min_size=2,   # Minimum connections in pool
        max_size=10,  # Maximum connections per Lambda instance
        command_timeout=60,
        timeout=30,
        max_queries=50000,  # Recycle connection after 50k queries
        max_inactive_connection_lifetime=300  # 5 min idle timeout
    )

async def query_with_pool(query: str, *args):
    """Execute query using connection pool"""
    pool = get_connection_pool()
    async with pool.acquire() as conn:
        return await conn.fetch(query, *args)
```

**ACU Scaling Considerations:**

| ACU | Memory | Use Case | Cost/Hour |
|-----|--------|----------|-----------|
| 0.5 | 1 GB | Idle/light queries | $0.06 |
| 1.0 | 2 GB | Normal operation | $0.12 |
| 2.0 | 4 GB | HNSW index queries + concurrent requests | $0.24 |

**Important Configuration Notes:**

1. **max_connections Calculation:**
   - Aurora formula: increases by 1,000 when memory doubles
   - At 0.5 ACU (1GB): max_connections capped at 2,000 for PostgreSQL
   - RDS Proxy allows more client connections while limiting DB connections

2. **Parameters Affecting Scaling:**
   ```sql
   -- Check current parameters
   SHOW max_connections;
   SHOW shared_buffers;
   SHOW work_mem;

   -- Ensure parameters don't prevent scale-down to 0.5 ACU
   -- Avoid large static allocations
   ```

3. **Automatic Pause (Optional):**
   ```python
   # Enable pause during inactivity
   serverless_v2_min_capacity=0  # Enables pause behavior
   ```
   - Useful for dev/test environments
   - Not recommended for production (cold start penalty)

**Monitoring ACU Usage:**

```python
import boto3

cloudwatch = boto3.client('cloudwatch')

# Monitor ACU utilization
response = cloudwatch.get_metric_statistics(
    Namespace='AWS/RDS',
    MetricName='ServerlessDatabaseCapacity',
    Dimensions=[
        {'Name': 'DBClusterIdentifier', 'Value': 'learning-matcher-cluster'}
    ],
    StartTime=datetime.now() - timedelta(hours=1),
    EndTime=datetime.now(),
    Period=60,
    Statistics=['Average', 'Maximum']
)
```

**Alternatives Considered:**
- Aurora Serverless v1 - Rejected: End-of-life March 31, 2025; lacks granular scaling
- Provisioned Aurora - Rejected: Over-provisioned for variable workload; higher cost
- RDS PostgreSQL - Rejected: No serverless scaling; manual capacity planning

---

### 2.3 HNSW Index Performance Optimization

#### Decision: Use cosine distance operator with relaxed_order for <100ms queries

**Implementation:**

```sql
-- Hybrid matching function optimized for pgvector 0.8.0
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
) AS $$
BEGIN
    -- pgvector 0.8.0 handles this efficiently with iterative scans
    RETURN QUERY
    WITH similarity_scores AS (
        SELECT
            lp.id,
            lp.name,
            lp.description,
            -- Cosine distance: 1 - distance = similarity
            1 - (lp.embedding <=> query_embedding) as vector_sim,
            -- Keyword overlap calculation
            CASE
                WHEN ARRAY_LENGTH(lp.keywords, 1) > 0 THEN
                    COALESCE(
                        ARRAY_LENGTH(
                            ARRAY(
                                SELECT unnest(lp.keywords)
                                INTERSECT
                                SELECT unnest(query_keywords)
                            ), 1
                        )::FLOAT / ARRAY_LENGTH(lp.keywords, 1),
                        0
                    )
                ELSE 0
            END as keyword_sim
        FROM learning_paths lp
        WHERE lp.embedding IS NOT NULL
        ORDER BY lp.embedding <=> query_embedding  -- Uses HNSW index
        LIMIT limit_count * 2  -- Get more candidates for filtering
    )
    SELECT
        id as path_id,
        name as path_name,
        description as path_description,
        vector_sim as vector_similarity,
        keyword_sim as keyword_overlap,
        -- Weighted combination (tune weights based on performance)
        (0.7 * vector_sim + 0.3 * keyword_sim) as combined_score
    FROM similarity_scores
    ORDER BY combined_score DESC
    LIMIT limit_count;
END;
$$ LANGUAGE plpgsql STABLE;

-- Create index on function for plan caching
CREATE INDEX idx_hybrid_match ON learning_paths(embedding);
```

**Distance Operators in pgvector:**

| Operator | Distance Type | Use Case | HNSW Support |
|----------|--------------|----------|--------------|
| `<->` | Euclidean (L2) | Magnitude matters | Yes |
| `<=>` | Cosine | Direction matters (normalized) | Yes |
| `<#>` | Inner product | Pre-normalized vectors | Yes |

**Decision: Use `<=>` (cosine distance)**
- Best for semantic similarity (direction matters, not magnitude)
- Titan V2 embeddings are normalized
- Aligns with `vector_cosine_ops` index

**Query Performance Tuning:**

```sql
-- Analyze query plans
EXPLAIN (ANALYZE, BUFFERS)
SELECT * FROM hybrid_match_learning_paths(
    '[0.1, 0.2, ...]'::vector,
    ARRAY['machine-learning', 'python'],
    10
);

-- Expected output should show:
-- Index Scan using idx_learning_paths_embedding on learning_paths
-- (not Seq Scan)

-- If HNSW index not used, check:
-- 1. Statistics up to date?
ANALYZE learning_paths;

-- 2. Index valid?
SELECT * FROM pg_indexes WHERE indexname = 'idx_learning_paths_embedding';

-- 3. Query syntax aligned with index?
-- Ensure query uses same operator as index (vector_cosine_ops)
```

**Index Maintenance:**

```sql
-- Rebuild index if needed (rare)
REINDEX INDEX CONCURRENTLY idx_learning_paths_embedding;

-- Monitor index bloat
SELECT
    schemaname,
    tablename,
    indexname,
    pg_size_pretty(pg_relation_size(indexrelid)) as index_size
FROM pg_stat_user_indexes
WHERE indexname LIKE '%embedding%';
```

---

### 2.4 Connection Pooling for Lambda

#### Decision: Use RDS Proxy with asyncpg connection pooling

**Implementation:**

```python
# Lambda function with optimized connection handling
import asyncpg
import asyncio
import os
import boto3
import json
from typing import Optional

# Global connection pool (persists across warm invocations)
_connection_pool: Optional[asyncpg.Pool] = None

def get_secret_value(secret_name: str) -> dict:
    """Retrieve database credentials from Secrets Manager"""
    secrets_client = boto3.client('secretsmanager')
    response = secrets_client.get_secret_value(SecretId=secret_name)
    return json.loads(response['SecretString'])

async def get_pool() -> asyncpg.Pool:
    """Get or create connection pool"""
    global _connection_pool

    if _connection_pool is None:
        # Get credentials from Secrets Manager
        secret = get_secret_value(os.environ['DB_SECRET_ARN'])

        _connection_pool = await asyncpg.create_pool(
            host=os.environ['DB_PROXY_ENDPOINT'],
            port=5432,
            database=os.environ['DB_NAME'],
            user=secret['username'],
            password=secret['password'],
            min_size=2,
            max_size=10,
            command_timeout=60,
            timeout=30,
            max_queries=50000,
            max_inactive_connection_lifetime=300
        )

    return _connection_pool

async def execute_query(query: str, *args):
    """Execute query with connection pool"""
    pool = await get_pool()
    async with pool.acquire() as conn:
        return await conn.fetch(query, *args)

def lambda_handler(event, context):
    """Lambda handler with async database operations"""

    # Example: Check cache
    url = event['url']

    async def check_cache_async():
        query = """
            SELECT metadata, matches, cache_expires_at
            FROM content_cache
            WHERE url = $1 AND cache_expires_at > NOW()
            LIMIT 1
        """
        result = await execute_query(query, url)
        return result

    # Run async code
    result = asyncio.run(check_cache_async())

    return {
        'cache_hit': len(result) > 0,
        'data': dict(result[0]) if result else None
    }

# Lambda lifecycle hook - close pool on shutdown
def cleanup():
    """Close connection pool on Lambda shutdown"""
    global _connection_pool
    if _connection_pool:
        asyncio.run(_connection_pool.close())
```

**RDS Proxy Benefits:**
1. Connection pooling: Maintains fewer DB connections
2. Automatic failover: Redirects to healthy reader/writer
3. IAM authentication: No password management
4. Connection management: Handles Lambda concurrency spikes

**Connection Pool Sizing:**

```
Total DB Connections = (Number of Lambda Instances) × (max_size)

Example:
- 50 concurrent Lambda invocations
- max_size = 10 connections per Lambda
- Total: 50 × 10 = 500 connections

RDS Proxy pools these to ~50-100 actual DB connections
```

**Monitoring:**

```python
# Add X-Ray instrumentation
from aws_xray_sdk.core import xray_recorder
from aws_xray_sdk.ext.postgresql import unpatch, patch

# Patch asyncpg for X-Ray tracing
patch()

@xray_recorder.capture('database_query')
async def execute_query_traced(query: str, *args):
    """Execute query with X-Ray tracing"""
    pool = await get_pool()
    async with pool.acquire() as conn:
        return await conn.fetch(query, *args)
```

---

## 3. Step Functions Express Workflows

### 3.1 Synchronous Execution Pattern

#### Decision: Use Express Synchronous Workflows with 30-second Lambda timeouts

**Rationale:**
- Express workflows are 25x cheaper than Standard ($1 vs $25 per million executions)
- Synchronous mode required for API Gateway integration (returns response)
- 30-second timeout per Lambda aligns with 5-minute workflow max duration
- At-least-once execution model acceptable for idempotent operations

**Implementation Recommendations:**

```python
# CDK Stack - Step Functions State Machine
from aws_cdk import (
    aws_stepfunctions as sfn,
    aws_stepfunctions_tasks as sfn_tasks,
    aws_logs as logs,
    Duration
)

# Define Express Synchronous workflow
state_machine = sfn.StateMachine(self, "MatcherStateMachine",
    state_machine_type=sfn.StateMachineType.EXPRESS,
    definition_body=sfn.DefinitionBody.from_chainable(definition),
    logs=sfn.LogOptions(
        destination=logs.LogGroup(self, "StateMachineLogs",
            retention=logs.RetentionDays.ONE_WEEK,  # Cost optimization
            removal_policy=RemovalPolicy.DESTROY
        ),
        level=sfn.LogLevel.ALL,  # Full logging for debugging
        include_execution_data=True
    ),
    tracing_enabled=True,  # Enable X-Ray tracing
    timeout=Duration.minutes(5)  # Maximum for Express workflows
)

# Grant Lambda invocation permissions
api_handler.add_to_role_policy(iam.PolicyStatement(
    actions=['states:StartSyncExecution'],
    resources=[state_machine.state_machine_arn]
))
```

**State Machine Definition with Error Handling:**

```json
{
  "Comment": "Learning Path Matcher - Express Sync Workflow",
  "StartAt": "CheckCache",
  "States": {
    "CheckCache": {
      "Type": "Task",
      "Resource": "arn:aws:states:::lambda:invoke",
      "Parameters": {
        "FunctionName": "${CacheCheckerArn}",
        "Payload": {
          "url.$": "$.url",
          "force_refresh.$": "$.force_refresh"
        }
      },
      "ResultPath": "$.cache_result",
      "TimeoutSeconds": 30,
      "Retry": [
        {
          "ErrorEquals": [
            "Lambda.ServiceException",
            "Lambda.AWSLambdaException",
            "Lambda.SdkClientException"
          ],
          "IntervalSeconds": 2,
          "MaxAttempts": 3,
          "BackoffRate": 2.0
        },
        {
          "ErrorEquals": ["States.TaskFailed"],
          "IntervalSeconds": 1,
          "MaxAttempts": 2,
          "BackoffRate": 1.5
        }
      ],
      "Catch": [
        {
          "ErrorEquals": ["States.ALL"],
          "ResultPath": "$.error",
          "Next": "HandleCacheError"
        }
      ],
      "Next": "CacheDecision"
    },

    "CacheDecision": {
      "Type": "Choice",
      "Choices": [
        {
          "Variable": "$.cache_result.Payload.cache_hit",
          "BooleanEquals": true,
          "Next": "ReturnCachedResult"
        }
      ],
      "Default": "ExtractMetadata"
    },

    "ExtractMetadata": {
      "Type": "Task",
      "Resource": "arn:aws:states:::lambda:invoke",
      "Parameters": {
        "FunctionName": "${ContentAnalyzerArn}",
        "Payload": {
          "url.$": "$.url",
          "request_id.$": "$.request_id"
        }
      },
      "ResultPath": "$.metadata",
      "TimeoutSeconds": 30,
      "Retry": [
        {
          "ErrorEquals": ["States.TaskFailed"],
          "IntervalSeconds": 2,
          "MaxAttempts": 2,
          "BackoffRate": 2.0
        }
      ],
      "Catch": [
        {
          "ErrorEquals": ["States.ALL"],
          "ResultPath": "$.error",
          "Next": "HandleExtractionError"
        }
      ],
      "Next": "PerformMatching"
    },

    "PerformMatching": {
      "Type": "Task",
      "Resource": "arn:aws:states:::lambda:invoke",
      "Parameters": {
        "FunctionName": "${HybridMatcherArn}",
        "Payload": {
          "metadata.$": "$.metadata.Payload",
          "request_id.$": "$.request_id"
        }
      },
      "ResultPath": "$.matching_result",
      "TimeoutSeconds": 30,
      "Retry": [
        {
          "ErrorEquals": ["ThrottlingException"],
          "IntervalSeconds": 60,
          "MaxAttempts": 2,
          "BackoffRate": 1.0
        }
      ],
      "Next": "SaveToCache"
    },

    "SaveToCache": {
      "Type": "Task",
      "Resource": "arn:aws:states:::lambda:invoke",
      "Parameters": {
        "FunctionName": "${CacheSaverArn}",
        "Payload": {
          "url.$": "$.url",
          "metadata.$": "$.metadata.Payload",
          "matches.$": "$.matching_result.Payload"
        }
      },
      "ResultPath": "$.cache_save",
      "TimeoutSeconds": 10,
      "Next": "FormatResponse"
    },

    "FormatResponse": {
      "Type": "Pass",
      "Parameters": {
        "request_id.$": "$.request_id",
        "url.$": "$.url",
        "matches.$": "$.matching_result.Payload.matches",
        "suggested_new_path.$": "$.matching_result.Payload.suggested_new_path",
        "metadata.$": "$.metadata.Payload",
        "cached": false,
        "processing_time_ms.$": "$$.State.EnteredTime"
      },
      "End": true
    },

    "ReturnCachedResult": {
      "Type": "Pass",
      "Parameters": {
        "request_id.$": "$.request_id",
        "url.$": "$.url",
        "matches.$": "$.cache_result.Payload.data.matches",
        "suggested_new_path.$": "$.cache_result.Payload.data.suggested_new_path",
        "metadata.$": "$.cache_result.Payload.data.metadata",
        "cached": true,
        "cache_expires_at.$": "$.cache_result.Payload.data.cache_expires_at"
      },
      "End": true
    },

    "HandleCacheError": {
      "Type": "Pass",
      "Result": {"cache_hit": false, "error": "cache_check_failed"},
      "ResultPath": "$.cache_result",
      "Next": "ExtractMetadata"
    },

    "HandleExtractionError": {
      "Type": "Fail",
      "Error": "MetadataExtractionFailed",
      "Cause": "Unable to extract metadata from URL"
    }
  }
}
```

**Critical Implementation Details:**

1. **Check Execution Status, Not Just HTTP Response:**

```python
# API Handler Lambda
import boto3
import json

stepfunctions = boto3.client('stepfunctions')

def invoke_workflow(state_machine_arn: str, input_data: dict) -> dict:
    """Invoke Express Sync workflow and check status"""

    response = stepfunctions.start_sync_execution(
        stateMachineArn=state_machine_arn,
        input=json.dumps(input_data)
    )

    # CRITICAL: HTTP 200 does NOT mean success
    # Check 'status' field in response
    if response['status'] == 'SUCCEEDED':
        return {
            'success': True,
            'output': json.loads(response['output'])
        }
    elif response['status'] == 'FAILED':
        return {
            'success': False,
            'error': response.get('error', 'Unknown error'),
            'cause': response.get('cause', 'No details')
        }
    elif response['status'] == 'TIMED_OUT':
        return {
            'success': False,
            'error': 'Workflow timed out after 5 minutes'
        }
    else:
        return {
            'success': False,
            'error': f"Unexpected status: {response['status']}"
        }
```

2. **Idempotency Design:**

```python
# Ensure all Lambda functions are idempotent
import hashlib
import json

def make_idempotent_key(url: str, force_refresh: bool) -> str:
    """Generate idempotency key for request"""
    data = f"{url}:{force_refresh}"
    return hashlib.sha256(data.encode()).hexdigest()

# In cache_saver.py
async def save_to_cache(url: str, metadata: dict, matches: list):
    """Idempotent cache save operation"""

    # Use UPSERT to handle duplicate executions
    query = """
        INSERT INTO content_cache (
            url, metadata, matches, extraction_timestamp, cache_expires_at
        ) VALUES ($1, $2, $3, NOW(), NOW() + INTERVAL '30 days')
        ON CONFLICT (url) DO UPDATE SET
            metadata = EXCLUDED.metadata,
            matches = EXCLUDED.matches,
            extraction_timestamp = EXCLUDED.extraction_timestamp,
            cache_expires_at = EXCLUDED.cache_expires_at,
            updated_at = NOW()
    """

    await execute_query(
        query,
        url,
        json.dumps(metadata),
        json.dumps(matches)
    )
```

3. **Timeout Coordination:**

```
API Gateway: 29 seconds max
  ↓
API Handler Lambda: 30 seconds
  ↓
Step Functions Express: 5 minutes max
  ↓
Individual Lambda Tasks: 30 seconds each
  ↓
Bedrock API calls: Retry with backoff
```

**Configuration Matrix:**

| Component | Timeout | Rationale |
|-----------|---------|-----------|
| API Gateway | 29s | AWS maximum for REST API |
| API Handler Lambda | 30s | Slightly > API Gateway |
| Step Functions | 300s (5m) | Express workflow maximum |
| Task Lambdas | 30s | Allows retries within workflow |
| Database queries | 60s | asyncpg command_timeout |

---

### 3.2 Cost Optimization Techniques

#### Decision: Use Express workflows with CloudWatch Logs retention optimization

**Cost Breakdown:**

```
Express Workflows Pricing:
- $1.00 per million requests
- Duration: $0.00001667 per GB-second
- Memory: Based on state machine execution

Example: 10,000 requests/month
- Request cost: 10,000 / 1,000,000 × $1 = $0.01
- Duration cost: 10,000 × 3s × 64MB / 1024 × $0.00001667 ≈ $0.003
- Total: ~$0.013/month

vs Standard Workflows: $0.25/month (19x more expensive)
```

**Optimization Strategies:**

1. **Minimize Execution Duration:**

```python
# Parallel execution where possible
"Parallel": {
    "Type": "Parallel",
    "Branches": [
        {
            "StartAt": "GenerateEmbedding",
            "States": {...}
        },
        {
            "StartAt": "ExtractKeywords",
            "States": {...}
        }
    ],
    "Next": "CombineResults"
}
```

2. **Optimize CloudWatch Logs:**

```python
logs=sfn.LogOptions(
    destination=logs.LogGroup(self, "StateMachineLogs",
        retention=logs.RetentionDays.ONE_WEEK  # vs ONE_MONTH
    ),
    level=sfn.LogLevel.ERROR,  # Production: only errors
    include_execution_data=False  # Reduce log volume
)
```

3. **Memory Estimation Formula:**

```python
# From AWS documentation
workflow_memory_mb = (
    50  # Base memory
    + state_machine_definition_size_mb
    + execution_data_size_mb * number_of_parallel_or_map_steps
)

# Example calculation for our workflow:
# - State machine definition: ~5 KB = 0.005 MB
# - Execution data: ~100 KB = 0.1 MB
# - Parallel steps: 0 (sequential workflow)
# Total: 50 + 0.005 + 0.1 = 50.105 MB

# Cost per execution:
# Duration: 3 seconds
# Memory: 50.105 MB
# Cost: 3 × (50.105 / 1024) × $0.00001667 = $0.0000024
```

**Alternatives Considered:**
- Standard Workflows - Rejected: 25x more expensive, unnecessary execution history
- Direct Lambda invocation - Rejected: No orchestration, complex error handling
- AWS Batch - Rejected: Over-engineered for simple workflow

---

### 3.3 Error Handling Best Practices

#### Decision: Implement tiered retry strategy with fallback error states

**Retry Configuration Matrix:**

| Error Type | Max Attempts | Interval | Backoff Rate | Use Case |
|------------|-------------|----------|--------------|----------|
| Lambda.ServiceException | 3 | 2s | 2.0 | AWS service issues |
| States.TaskFailed | 2 | 1s | 1.5 | Application errors |
| ThrottlingException | 2 | 60s | 1.0 | Bedrock quota limits |
| States.Timeout | 0 | N/A | N/A | Don't retry timeouts |

**Monitoring and Alerting:**

```python
# CloudWatch alarm for workflow failures
from aws_cdk import aws_cloudwatch as cloudwatch

workflow_failures = cloudwatch.Metric(
    namespace='AWS/States',
    metric_name='ExecutionsFailed',
    dimensions_map={
        'StateMachineArn': state_machine.state_machine_arn
    }
)

alarm = cloudwatch.Alarm(self, "WorkflowFailureAlarm",
    metric=workflow_failures,
    threshold=10,
    evaluation_periods=1,
    datapoints_to_alarm=1,
    treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING
)
```

---

## 4. AWS Lambda Python 3.12

### 4.1 Cold Start Optimization (<2s Target)

#### Decision: Use Python 3.12 with SnapStart and optimized initialization

**Rationale:**
- Python 3.12 is the fastest interpreted runtime for Lambda
- SnapStart support added in 2024 (preview) reduces cold starts to sub-second
- Deployment package optimization provides immediate benefits
- Memory allocation directly affects cold start time

**Implementation Recommendations:**

1. **Memory Sizing Strategy (512MB-2048MB):**

```python
# CDK Stack - Optimized Lambda configuration
from aws_cdk import (
    aws_lambda as lambda_,
    Duration
)

# Cache Checker: Lightweight database queries
cache_checker = lambda_.Function(self, "CacheChecker",
    runtime=lambda_.Runtime.PYTHON_3_12,
    code=lambda_.Code.from_asset("lambdas/cache_checker"),
    handler="handler.lambda_handler",
    memory_size=512,  # Sufficient for simple queries
    timeout=Duration.seconds(30),
    architecture=lambda_.Architecture.ARM_64,  # 20% better price/performance
    environment={
        'DB_PROXY_ENDPOINT': db_proxy.endpoint,
        'PYTHONPATH': '/opt/python'
    },
    layers=[shared_layer]
)

# Content Analyzer: Web scraping + AI inference
content_analyzer = lambda_.Function(self, "ContentAnalyzer",
    runtime=lambda_.Runtime.PYTHON_3_12,
    code=lambda_.Code.from_asset("lambdas/content_analyzer"),
    handler="handler.lambda_handler",
    memory_size=1024,  # Balance: web requests + Bedrock calls
    timeout=Duration.seconds(30),
    architecture=lambda_.Architecture.ARM_64,
    environment={
        'BEDROCK_REGION': 'us-east-1'
    },
    layers=[shared_layer]
)

# Hybrid Matcher: Embedding generation + vector operations
hybrid_matcher = lambda_.Function(self, "HybridMatcher",
    runtime=lambda_.Runtime.PYTHON_3_12,
    code=lambda_.Code.from_asset("lambdas/hybrid_matcher"),
    handler="handler.lambda_handler",
    memory_size=2048,  # Higher for vector operations
    timeout=Duration.seconds(30),
    architecture=lambda_.Architecture.ARM_64,
    environment={
        'DB_PROXY_ENDPOINT': db_proxy.endpoint,
        'BEDROCK_REGION': 'us-east-1'
    },
    layers=[shared_layer],
    reserved_concurrent_executions=10  # Prevent runaway concurrency
)
```

**Memory Sizing Decision Matrix:**

| Lambda Function | Memory | CPU Equivalent | Cold Start | Use Case |
|----------------|--------|----------------|------------|----------|
| Cache Checker | 512 MB | 0.3 vCPU | ~1.2s | Simple DB queries |
| Content Analyzer | 1024 MB | 0.6 vCPU | ~1.5s | Web scraping + AI |
| Hybrid Matcher | 2048 MB | 1.2 vCPU | ~1.8s | Vector ops + embeddings |
| API Handler | 512 MB | 0.3 vCPU | ~1.0s | Request routing |

**Rule: Higher memory = More CPU = Faster execution = Lower cost (if reduces duration)**

2. **Deployment Package Optimization:**

```python
# requirements.txt - Minimal dependencies
asyncpg==0.29.0
boto3==1.34.0
beautifulsoup4==4.12.0
requests==2.31.0
aws-xray-sdk==2.13.0

# requirements-dev.txt - NOT included in deployment
pytest==7.4.0
black==23.12.0
mypy==1.8.0
```

```bash
#!/bin/bash
# build_layer.sh - Create optimized Lambda layer

set -e

LAYER_DIR="layers/dependencies/python"
rm -rf $LAYER_DIR
mkdir -p $LAYER_DIR

# Install only production dependencies
pip install \
    --platform manylinux2014_x86_64 \
    --target=$LAYER_DIR \
    --implementation cp \
    --python-version 3.12 \
    --only-binary=:all: \
    --upgrade \
    -r requirements.txt

# Remove unnecessary files to reduce package size
cd $LAYER_DIR
find . -type d -name "tests" -exec rm -rf {} +
find . -type d -name "__pycache__" -exec rm -rf {} +
find . -name "*.pyc" -delete
find . -name "*.pyo" -delete
find . -name "*.dist-info" -exec rm -rf {} +

# Remove boto3/botocore (available in Lambda runtime)
rm -rf boto3* botocore*

echo "Layer size: $(du -sh . | cut -f1)"
```

**Package Size Targets:**
- Lambda layer: <50 MB (aim for <20 MB)
- Individual function code: <5 MB
- Total (layer + code): <55 MB

3. **Initialization Code Optimization:**

```python
# handler.py - GOOD: Minimal global initialization

import json
import os
from typing import Optional

# GOOD: Import only what's needed
import asyncpg

# GOOD: Initialize lightweight clients globally
import boto3
bedrock_runtime = boto3.client('bedrock-runtime')

# BAD: Don't initialize heavy resources globally
# connection_pool = asyncpg.create_pool(...)  # ❌ Synchronous in global scope

# GOOD: Lazy initialization pattern
_connection_pool: Optional[asyncpg.Pool] = None

async def get_connection_pool() -> asyncpg.Pool:
    """Lazy initialization of connection pool"""
    global _connection_pool

    if _connection_pool is None:
        # Initialize only when first needed
        _connection_pool = await asyncpg.create_pool(
            host=os.environ['DB_PROXY_ENDPOINT'],
            database='learning_matcher',
            min_size=2,
            max_size=10
        )

    return _connection_pool

def lambda_handler(event, context):
    """Handler with optimized initialization"""
    import asyncio

    # Async operations inside handler
    return asyncio.run(async_handler(event, context))

async def async_handler(event, context):
    """Actual async handler logic"""
    # Connection pool initialized on first invocation only
    pool = await get_connection_pool()

    # ... rest of logic
```

**Optimization Principles:**

| Pattern | Cold Start Impact | Recommendation |
|---------|------------------|----------------|
| Import statements | +50-200ms | Move non-critical imports inside functions |
| boto3 client init | +100-300ms | Initialize globally (lightweight) |
| Database connections | +200-500ms | Lazy init + reuse across invocations |
| Large libraries (pandas, numpy) | +500-2000ms | Avoid or use layers |
| Environment variable reads | +1-5ms | Read in global scope |

4. **SnapStart Configuration (Python 3.12 Preview):**

```python
# Enable SnapStart for Python 3.12 (when GA)
from aws_cdk import aws_lambda as lambda_

cache_checker = lambda_.Function(self, "CacheChecker",
    runtime=lambda_.Runtime.PYTHON_3_12,
    snap_start=lambda_.SnapStart.ON_PUBLISHED_VERSIONS,
    # ... other config
)
```

**SnapStart Considerations:**
- Reduces cold starts from 1-2s to <500ms
- Works by pre-initializing and snapshotting function
- Requires handler to reinitialize stateful connections (use after-restore hooks)

```python
# After-restore hook for SnapStart
import os

def restore_handler():
    """Called after SnapStart restores function"""
    global _connection_pool

    # Reconnect to database (old connections invalid)
    if _connection_pool:
        _connection_pool = None  # Force reconnection

    # Refresh secrets/credentials
    # Generate new unique IDs
    # Reestablish network connections

# Register restore hook (SnapStart feature)
if os.environ.get('AWS_LAMBDA_FUNCTION_NAME'):
    # Register hook when available
    pass
```

**Alternatives Considered:**
- Provisioned Concurrency - Rejected: $4.13/month per instance vs on-demand cold starts
- Java runtime - Rejected: 3x slower cold starts than Python
- Node.js - Considered: Similar performance to Python, team preference for Python

---

### 4.2 Async Database Operations with asyncpg

#### Decision: Use asyncpg with connection pooling and prepared statements

**Implementation:**

```python
# database.py - Centralized database module
import asyncpg
import os
import json
from typing import List, Dict, Any, Optional
from functools import lru_cache

class DatabaseClient:
    """Async database client with connection pooling"""

    def __init__(self):
        self._pool: Optional[asyncpg.Pool] = None

    async def get_pool(self) -> asyncpg.Pool:
        """Get or create connection pool"""
        if self._pool is None:
            self._pool = await asyncpg.create_pool(
                host=os.environ['DB_PROXY_ENDPOINT'],
                port=5432,
                database=os.environ.get('DB_NAME', 'learning_matcher'),
                user=os.environ['DB_USER'],
                password=os.environ['DB_PASSWORD'],
                min_size=2,
                max_size=10,
                command_timeout=60,
                timeout=30,
                max_queries=50000,
                max_inactive_connection_lifetime=300,
                # Prepared statement configuration
                statement_cache_size=100
            )

        return self._pool

    async def execute(self, query: str, *args) -> str:
        """Execute query (INSERT/UPDATE/DELETE)"""
        pool = await self.get_pool()
        async with pool.acquire() as conn:
            return await conn.execute(query, *args)

    async def fetch_one(self, query: str, *args) -> Optional[Dict[str, Any]]:
        """Fetch single row"""
        pool = await self.get_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow(query, *args)
            return dict(row) if row else None

    async def fetch_many(self, query: str, *args) -> List[Dict[str, Any]]:
        """Fetch multiple rows"""
        pool = await self.get_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(query, *args)
            return [dict(row) for row in rows]

    async def fetch_val(self, query: str, *args) -> Any:
        """Fetch single value"""
        pool = await self.get_pool()
        async with pool.acquire() as conn:
            return await conn.fetchval(query, *args)

    async def transaction(self, queries: List[tuple]):
        """Execute multiple queries in transaction"""
        pool = await self.get_pool()
        async with pool.acquire() as conn:
            async with conn.transaction():
                results = []
                for query, args in queries:
                    result = await conn.fetch(query, *args)
                    results.append(result)
                return results

    async def close(self):
        """Close connection pool"""
        if self._pool:
            await self._pool.close()
            self._pool = None

# Singleton instance
_db_client: Optional[DatabaseClient] = None

def get_db_client() -> DatabaseClient:
    """Get singleton database client"""
    global _db_client
    if _db_client is None:
        _db_client = DatabaseClient()
    return _db_client


# cache_checker.py - Example usage
import asyncio
from database import get_db_client

async def check_cache(url: str) -> dict:
    """Check cache using async database operations"""
    db = get_db_client()

    query = """
        SELECT
            metadata,
            matches,
            suggested_new_path,
            cache_expires_at,
            processing_time_ms
        FROM content_cache
        WHERE url = $1
            AND cache_expires_at > NOW()
        ORDER BY created_at DESC
        LIMIT 1
    """

    result = await db.fetch_one(query, url)

    if result:
        return {
            'cache_hit': True,
            'data': {
                'metadata': json.loads(result['metadata']),
                'matches': json.loads(result['matches']),
                'suggested_new_path': json.loads(result['suggested_new_path'])
                    if result['suggested_new_path'] else None,
                'cache_expires_at': result['cache_expires_at'].isoformat(),
                'processing_time_ms': result['processing_time_ms']
            }
        }
    else:
        return {'cache_hit': False}

def lambda_handler(event, context):
    """Lambda handler"""
    url = event['url']
    result = asyncio.run(check_cache(url))
    return result
```

**Performance Optimizations:**

1. **Prepared Statements (automatic with asyncpg):**
   - First execution: Parse and plan query
   - Subsequent: Reuse cached plan
   - ~20-30% performance improvement for repeated queries

2. **Connection Reuse:**
   ```python
   # BAD: New connection per invocation
   async def bad_query():
       conn = await asyncpg.connect(...)  # ❌ Slow
       result = await conn.fetch(...)
       await conn.close()
       return result

   # GOOD: Connection pool
   async def good_query():
       pool = await get_pool()
       async with pool.acquire() as conn:  # ✓ Fast (reuses connection)
           return await conn.fetch(...)
   ```

3. **Batch Operations:**
   ```python
   async def save_multiple_feedback(feedback_items: List[dict]):
       """Batch insert for better performance"""
       db = get_db_client()

       query = """
           INSERT INTO match_feedback (
               request_id, url, learning_path, confidence_score, was_helpful
           ) VALUES ($1, $2, $3, $4, $5)
       """

       pool = await db.get_pool()
       async with pool.acquire() as conn:
           # Use executemany for batch insert
           await conn.executemany(
               query,
               [(f['request_id'], f['url'], f['learning_path'],
                 f['confidence'], f['helpful'])
                for f in feedback_items]
           )
   ```

**Error Handling:**

```python
import asyncpg.exceptions
from datetime import datetime

async def safe_database_operation(operation_fn):
    """Wrapper for database operations with error handling"""
    max_retries = 3

    for attempt in range(max_retries):
        try:
            return await operation_fn()

        except asyncpg.exceptions.TooManyConnectionsError:
            # Connection pool exhausted
            if attempt < max_retries - 1:
                await asyncio.sleep(0.5 * (attempt + 1))
                continue
            raise

        except asyncpg.exceptions.QueryCanceledError:
            # Query timeout
            print(f"Query canceled (timeout)")
            raise

        except asyncpg.exceptions.PostgresError as e:
            # Database error
            print(f"Database error: {e.sqlstate} - {e.message}")
            raise

        except Exception as e:
            print(f"Unexpected error: {str(e)}")
            raise

# Usage
result = await safe_database_operation(
    lambda: db.fetch_one("SELECT ...", url)
)
```

---

### 4.3 X-Ray Tracing Integration

#### Decision: Use AWS Powertools for Lambda (Python) with X-Ray SDK

**Rationale:**
- Powertools implements serverless best practices with minimal code
- Automatic instrumentation for boto3, requests, asyncpg
- Built-in sampling (1 req/sec + 5% additional) prevents cost explosion
- Subsegments enable detailed performance analysis

**Implementation:**

```python
# requirements.txt
aws-lambda-powertools==2.35.0
aws-xray-sdk==2.13.0

# handler.py - Using Powertools
from aws_lambda_powertools import Tracer, Logger, Metrics
from aws_lambda_powertools.metrics import MetricUnit
from typing import Dict, Any

# Initialize Powertools
tracer = Tracer(service="learning-matcher")
logger = Logger(service="learning-matcher")
metrics = Metrics(namespace="LearningMatcher", service="learning-matcher")

@tracer.capture_lambda_handler
@logger.inject_lambda_context(log_event=True)
@metrics.log_metrics(capture_cold_start_metric=True)
def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Handler with automatic tracing"""

    url = event['url']

    # Add custom annotations (indexed for filtering)
    tracer.put_annotation(key="url_domain", value=extract_domain(url))

    # Add metadata (not indexed, detailed info)
    tracer.put_metadata(key="request", value=event)

    # Custom metrics
    metrics.add_metric(name="CacheCheckRequests", unit=MetricUnit.Count, value=1)

    # Business logic
    result = check_cache_sync(url)

    if result['cache_hit']:
        metrics.add_metric(name="CacheHits", unit=MetricUnit.Count, value=1)

    return result

@tracer.capture_method
def check_cache_sync(url: str) -> dict:
    """Method with automatic subsegment"""
    import asyncio
    return asyncio.run(check_cache_async(url))

@tracer.capture_method
async def check_cache_async(url: str) -> dict:
    """Async method with tracing"""

    # Database operation (automatically traced)
    db = get_db_client()
    result = await db.fetch_one(
        "SELECT * FROM content_cache WHERE url = $1",
        url
    )

    return {'cache_hit': result is not None, 'data': result}

def extract_domain(url: str) -> str:
    """Extract domain from URL"""
    from urllib.parse import urlparse
    return urlparse(url).netloc
```

**Instrumenting External Calls:**

```python
# Patch AWS SDK and HTTP libraries
from aws_xray_sdk.core import xray_recorder, patch_all

# Patch common libraries
patch_all()  # Patches: boto3, botocore, requests, httplib, sqlite3

# For asyncpg (manual instrumentation)
import asyncpg
from aws_xray_sdk.core import xray_recorder

@tracer.capture_method
async def execute_db_query(query: str, *args):
    """Database query with X-Ray subsegment"""

    # Create subsegment for database operation
    subsegment = xray_recorder.begin_subsegment('database_query')

    try:
        subsegment.put_annotation('query_type', 'SELECT')
        subsegment.put_metadata('query', query)

        pool = await get_pool()
        async with pool.acquire() as conn:
            result = await conn.fetch(query, *args)

        subsegment.put_metadata('row_count', len(result))
        return result

    except Exception as e:
        subsegment.put_annotation('error', True)
        subsegment.put_metadata('exception', str(e))
        raise

    finally:
        xray_recorder.end_subsegment()
```

**CDK Stack - Enable Tracing:**

```python
# Enable X-Ray tracing on Lambda functions
cache_checker = lambda_.Function(self, "CacheChecker",
    runtime=lambda_.Runtime.PYTHON_3_12,
    tracing=lambda_.Tracing.ACTIVE,  # Enable X-Ray
    # ... other config
)

# Enable on API Gateway
api = apigw.RestApi(self, "LearningMatcherAPI",
    deploy_options=apigw.StageOptions(
        tracing_enabled=True,  # Enable X-Ray
        # ... other config
    )
)

# Enable on Step Functions
state_machine = sfn.StateMachine(self, "MatcherStateMachine",
    tracing_enabled=True,  # Enable X-Ray
    # ... other config
)
```

**Environment Variables for Powertools:**

```python
# Lambda environment configuration
environment={
    'POWERTOOLS_SERVICE_NAME': 'learning-matcher',
    'POWERTOOLS_METRICS_NAMESPACE': 'LearningMatcher',
    'POWERTOOLS_LOG_LEVEL': 'INFO',  # DEBUG, INFO, WARNING, ERROR
    'POWERTOOLS_LOGGER_SAMPLE_RATE': '0.1',  # Sample 10% of logs
    'POWERTOOLS_LOGGER_LOG_EVENT': 'true',
    'POWERTOOLS_TRACER_CAPTURE_RESPONSE': 'true',
    'POWERTOOLS_TRACER_CAPTURE_ERROR': 'true'
}
```

**CloudWatch Insights Queries:**

```
# Find slowest database queries
fields @timestamp, @message
| filter @message like /database_query/
| stats avg(duration) as avg_duration, max(duration) as max_duration by query_type
| sort max_duration desc

# Track cache hit rate
fields @timestamp
| filter @message like /CacheHits/ or @message like /CacheCheckRequests/
| stats sum(CacheHits) / sum(CacheCheckRequests) * 100 as cache_hit_rate by bin(5m)

# Identify cold starts
fields @timestamp, @message
| filter @message like /INIT_START/ or @message like /REPORT/
| stats count(*) as cold_starts by bin(1h)
```

**Cost Monitoring:**

```
X-Ray Pricing:
- First 100,000 traces/month: Free
- Additional traces: $5 per 1 million

Expected for 10,000 API requests:
- Traces: ~30,000 (1 API request = ~3 traces across services)
- Cost: $0 (within free tier)
```

**Alternatives Considered:**
- CloudWatch Logs only - Rejected: No distributed tracing across services
- OpenTelemetry - Considered: More vendor-neutral, but X-Ray native integration is simpler
- Custom instrumentation - Rejected: Powertools provides production-ready patterns

---

## 5. AWS CDK Python Best Practices

### 5.1 Single Stack vs Multi-Stack Decision

#### Decision: Use single stack with logical construct separation

**Rationale:**
- This project has tightly coupled components (Lambda → Step Functions → Aurora)
- Single deployment simplifies dependency management
- Cross-stack references add complexity without benefits for this scope
- Easier rollback and deployment coordination
- Multi-stack better for large teams with independent deployment schedules

**Implementation:**

```python
# app.py
#!/usr/bin/env python3
import aws_cdk as cdk
from stacks.learning_matcher_stack import LearningMatcherStack

app = cdk.App()

# Single stack containing all resources
LearningMatcherStack(app, "LearningMatcherStack",
    env=cdk.Environment(
        account=app.node.try_get_context("account"),
        region=app.node.try_get_context("region") or "us-east-1"
    ),
    description="AI-Powered Learning Path Matcher System"
)

app.synth()


# stacks/learning_matcher_stack.py
from aws_cdk import Stack, RemovalPolicy, Duration
from constructs import Construct
from constructs.database_construct import DatabaseConstruct
from constructs.lambda_construct import LambdaConstruct
from constructs.api_construct import ApiConstruct

class LearningMatcherStack(Stack):
    """Main stack with logical construct separation"""

    def __init__(self, scope: Construct, id: str, **kwargs):
        super().__init__(scope, id, **kwargs)

        # 1. Database infrastructure (VPC, Aurora, RDS Proxy)
        database = DatabaseConstruct(self, "Database")

        # 2. Lambda functions (uses database construct)
        lambdas = LambdaConstruct(self, "Lambdas",
            vpc=database.vpc,
            db_proxy=database.db_proxy,
            shared_layer=database.shared_layer
        )

        # 3. Step Functions orchestration
        workflow = WorkflowConstruct(self, "Workflow",
            cache_checker=lambdas.cache_checker,
            content_analyzer=lambdas.content_analyzer,
            hybrid_matcher=lambdas.hybrid_matcher
        )

        # 4. API Gateway
        api = ApiConstruct(self, "API",
            state_machine=workflow.state_machine
        )

        # Outputs
        cdk.CfnOutput(self, "ApiEndpoint",
            value=api.rest_api.url,
            description="API Gateway endpoint URL"
        )

        cdk.CfnOutput(self, "DatabaseEndpoint",
            value=database.cluster.cluster_endpoint.hostname,
            description="Aurora cluster endpoint"
        )
```

**Construct Organization:**

```
stacks/
├── learning_matcher_stack.py    # Main stack
└── constructs/
    ├── database_construct.py     # VPC, Aurora, RDS Proxy
    ├── lambda_construct.py       # Lambda functions, layers
    ├── workflow_construct.py     # Step Functions
    └── api_construct.py          # API Gateway, usage plans
```

**When to Use Multi-Stack:**

| Scenario | Single Stack | Multi-Stack |
|----------|-------------|-------------|
| Team size | <5 developers | >5 developers with different services |
| Deployment frequency | Coordinated deploys | Independent service deploys |
| Component coupling | Tightly coupled | Loosely coupled |
| Environment promotion | Same config across envs | Different configs per env |
| Blast radius concern | Low (hackathon/MVP) | High (production at scale) |

**Alternative Pattern (if scaling to multi-stack):**

```python
# For future scaling: Separate into stacks by lifecycle

# Network stack (rarely changes)
network_stack = NetworkStack(app, "Network")

# Data stack (moderate changes)
data_stack = DataStack(app, "Data",
    vpc=network_stack.vpc
)

# Application stack (frequent changes)
app_stack = ApplicationStack(app, "Application",
    vpc=network_stack.vpc,
    database=data_stack.database
)
```

---

### 5.2 VPC Configuration for Aurora

#### Decision: Use 2 AZs with private subnets and NAT Gateway

**Implementation:**

```python
# constructs/database_construct.py
from aws_cdk import (
    aws_ec2 as ec2,
    aws_rds as rds,
    RemovalPolicy,
    Duration
)
from constructs import Construct

class DatabaseConstruct(Construct):
    """Database infrastructure construct"""

    def __init__(self, scope: Construct, id: str):
        super().__init__(scope, id)

        # VPC with optimized configuration
        self.vpc = ec2.Vpc(self, "VPC",
            max_azs=2,  # Cost optimization (vs 3 AZs)
            nat_gateways=1,  # Single NAT for cost ($32/month vs $96)
            subnet_configuration=[
                ec2.SubnetConfiguration(
                    name="Public",
                    subnet_type=ec2.SubnetType.PUBLIC,
                    cidr_mask=24
                ),
                ec2.SubnetConfiguration(
                    name="Private",
                    subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS,
                    cidr_mask=24
                ),
                ec2.SubnetConfiguration(
                    name="Isolated",
                    subnet_type=ec2.SubnetType.PRIVATE_ISOLATED,
                    cidr_mask=24
                )
            ],
            enable_dns_hostnames=True,
            enable_dns_support=True
        )

        # Security group for Aurora
        self.db_security_group = ec2.SecurityGroup(self, "DatabaseSG",
            vpc=self.vpc,
            description="Security group for Aurora PostgreSQL",
            allow_all_outbound=False  # Principle of least privilege
        )

        # Allow inbound from Lambda security group (added later)
        self.db_security_group.add_ingress_rule(
            peer=ec2.Peer.ipv4(self.vpc.vpc_cidr_block),
            connection=ec2.Port.tcp(5432),
            description="Allow PostgreSQL from VPC"
        )

        # Aurora Serverless v2 cluster
        self.cluster = rds.DatabaseCluster(self, "Cluster",
            engine=rds.DatabaseClusterEngine.aurora_postgres(
                version=rds.AuroraPostgresEngineVersion.VER_16_4
            ),
            serverless_v2_min_capacity=0.5,
            serverless_v2_max_capacity=2,
            writer=rds.ClusterInstance.serverless_v2("Writer"),
            readers=[
                # Optional: Add reader for read scaling
                # rds.ClusterInstance.serverless_v2("Reader",
                #     scale_with_writer=True
                # )
            ],
            vpc=self.vpc,
            vpc_subnets=ec2.SubnetSelection(
                subnet_type=ec2.SubnetType.PRIVATE_ISOLATED  # Database in isolated subnet
            ),
            security_groups=[self.db_security_group],
            default_database_name="learning_matcher",
            credentials=rds.Credentials.from_generated_secret(
                username="postgres",
                secret_name="learning-matcher-db-credentials"
            ),
            backup=rds.BackupProps(
                retention=Duration.days(7),
                preferred_window="03:00-04:00"  # Low-traffic window
            ),
            cloudwatch_logs_exports=['postgresql'],
            monitoring_interval=Duration.seconds(60),
            removal_policy=RemovalPolicy.SNAPSHOT,  # Protect data
            storage_encrypted=True,
            parameters={
                'rds.force_ssl': '1',  # Enforce SSL
                'shared_preload_libraries': 'pg_stat_statements',
                'pg_stat_statements.track': 'all'
            }
        )

        # RDS Proxy for connection pooling
        self.db_proxy = rds.DatabaseProxy(self, "Proxy",
            proxy_target=rds.ProxyTarget.from_cluster(self.cluster),
            secrets=[self.cluster.secret],
            vpc=self.vpc,
            vpc_subnets=ec2.SubnetSelection(
                subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS
            ),
            security_groups=[self.db_security_group],
            db_proxy_name="learning-matcher-proxy",
            require_tls=True,
            max_connections_percent=90,
            max_idle_connections_percent=50,
            connection_borrow_timeout=Duration.seconds(120),
            init_query="SET search_path TO public"
        )

        # VPC Endpoints for AWS services (avoid NAT gateway charges)
        self.vpc.add_gateway_endpoint("S3Endpoint",
            service=ec2.GatewayVpcEndpointAwsService.S3,
            subnets=[ec2.SubnetSelection(
                subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS
            )]
        )

        self.vpc.add_interface_endpoint("BedrockEndpoint",
            service=ec2.InterfaceVpcEndpointAwsService.BEDROCK_RUNTIME,
            subnets=ec2.SubnetSelection(
                subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS
            )
        )
```

**VPC Cost Analysis:**

| Component | Configuration | Monthly Cost |
|-----------|--------------|--------------|
| NAT Gateway | 1 (vs 3) | $32 (saves $64) |
| VPC Endpoints | S3 (gateway) | $0 |
| VPC Endpoints | Bedrock (interface) | $7.20 |
| Data transfer | Through NAT | ~$5-10 |
| **Total** | | **~$45** |

**Alternatives Considered:**
- Public subnet for Aurora - Rejected: Security risk
- 3 NAT Gateways (HA) - Considered: $96/month, overkill for hackathon
- No VPC (public Lambda) - Rejected: Can't access Aurora in VPC
- VPC Peering - Not applicable: Single account deployment

---

### 5.3 Lambda Layers for Shared Dependencies

#### Decision: Single shared layer for all Python dependencies

**Implementation:**

```python
# constructs/lambda_construct.py
from aws_cdk import (
    aws_lambda as lambda_,
    aws_ec2 as ec2,
    Duration
)
from constructs import Construct

class LambdaConstruct(Construct):
    """Lambda functions construct"""

    def __init__(self, scope: Construct, id: str,
                 vpc: ec2.Vpc, db_proxy: rds.DatabaseProxy, **kwargs):
        super().__init__(scope, id)

        # Shared dependencies layer
        shared_layer = lambda_.LayerVersion(self, "SharedLayer",
            code=lambda_.Code.from_asset("layers/dependencies"),
            compatible_runtimes=[lambda_.Runtime.PYTHON_3_12],
            compatible_architectures=[lambda_.Architecture.ARM_64],
            description="Shared dependencies: asyncpg, beautifulsoup4, requests, boto3, powertools",
            removal_policy=RemovalPolicy.DESTROY
        )

        # Security group for Lambda functions
        lambda_sg = ec2.SecurityGroup(self, "LambdaSG",
            vpc=vpc,
            description="Security group for Lambda functions",
            allow_all_outbound=True
        )

        # Common Lambda configuration
        common_config = {
            'runtime': lambda_.Runtime.PYTHON_3_12,
            'architecture': lambda_.Architecture.ARM_64,
            'layers': [shared_layer],
            'timeout': Duration.seconds(30),
            'tracing': lambda_.Tracing.ACTIVE,
            'environment': {
                'DB_PROXY_ENDPOINT': db_proxy.endpoint,
                'DB_NAME': 'learning_matcher',
                'DB_SECRET_ARN': db_proxy.secret.secret_arn,
                'BEDROCK_REGION': 'us-east-1',
                'POWERTOOLS_SERVICE_NAME': 'learning-matcher',
                'POWERTOOLS_METRICS_NAMESPACE': 'LearningMatcher',
                'LOG_LEVEL': 'INFO'
            },
            'vpc': vpc,
            'vpc_subnets': ec2.SubnetSelection(
                subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS
            ),
            'security_groups': [lambda_sg]
        }

        # Cache Checker Lambda
        self.cache_checker = lambda_.Function(self, "CacheChecker",
            code=lambda_.Code.from_asset("lambdas/cache_checker"),
            handler="handler.lambda_handler",
            memory_size=512,
            description="Check content cache in Aurora",
            **common_config
        )

        # Content Analyzer Lambda
        self.content_analyzer = lambda_.Function(self, "ContentAnalyzer",
            code=lambda_.Code.from_asset("lambdas/content_analyzer"),
            handler="handler.lambda_handler",
            memory_size=1024,
            description="Extract metadata from educational content",
            **common_config
        )

        # Hybrid Matcher Lambda
        self.hybrid_matcher = lambda_.Function(self, "HybridMatcher",
            code=lambda_.Code.from_asset("lambdas/hybrid_matcher"),
            handler="handler.lambda_handler",
            memory_size=2048,
            description="Match content to learning paths using embeddings + LLM",
            reserved_concurrent_executions=10,
            **common_config
        )

        # Grant permissions
        db_proxy.grant_connect(self.cache_checker)
        db_proxy.grant_connect(self.hybrid_matcher)

        # Bedrock permissions
        bedrock_policy = iam.PolicyStatement(
            actions=[
                'bedrock:InvokeModel',
                'bedrock:InvokeModelWithResponseStream'
            ],
            resources=['*']
        )

        self.content_analyzer.add_to_role_policy(bedrock_policy)
        self.hybrid_matcher.add_to_role_policy(bedrock_policy)

        # Secrets Manager permissions
        db_proxy.secret.grant_read(self.cache_checker)
        db_proxy.secret.grant_read(self.hybrid_matcher)
```

**Layer Build Script:**

```bash
#!/bin/bash
# build-layer.sh

set -e

echo "Building Lambda layer..."

LAYER_DIR="layers/dependencies/python"
rm -rf $LAYER_DIR
mkdir -p $LAYER_DIR

# Install dependencies for ARM64
pip install \
    --platform manylinux2014_aarch64 \
    --target=$LAYER_DIR \
    --implementation cp \
    --python-version 3.12 \
    --only-binary=:all: \
    --upgrade \
    asyncpg==0.29.0 \
    beautifulsoup4==4.12.0 \
    requests==2.31.0 \
    aws-lambda-powertools==2.35.0 \
    aws-xray-sdk==2.13.0

# Cleanup
cd $LAYER_DIR
find . -type d -name "tests" -exec rm -rf {} + 2>/dev/null || true
find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
find . -name "*.pyc" -delete
find . -name "*.pyo" -delete
find . -type d -name "*.dist-info" -exec rm -rf {} + 2>/dev/null || true

# Remove boto3/botocore (provided by Lambda runtime)
rm -rf boto3* botocore* 2>/dev/null || true

echo "Layer built successfully"
echo "Size: $(du -sh . | cut -f1)"

# Verify structure
echo ""
echo "Layer structure:"
ls -la
```

**Layer Size Limits:**
- Unzipped: 250 MB
- Zipped: 50 MB (direct upload) or 250 MB (S3)
- Target: <20 MB zipped for fast cold starts

**Alternatives Considered:**
- Multiple layers by function - Rejected: Adds complexity, minimal benefit
- No layers (bundle deps with code) - Rejected: Slow deploys, large package size
- Docker container images - Considered: More flexible but slower cold starts

---

### 5.4 Environment Variable Management

#### Decision: Use AWS Secrets Manager with Lambda Extension for caching

**Implementation:**

```python
# Secrets stored in Secrets Manager, referenced in Lambda
from aws_cdk import (
    aws_secretsmanager as secretsmanager,
    aws_lambda as lambda_
)

# Database credentials (auto-generated by RDS)
db_secret = cluster.secret  # Generated by Aurora construct

# Additional secrets
bedrock_config = secretsmanager.Secret(self, "BedrockConfig",
    secret_name="learning-matcher/bedrock-config",
    description="Bedrock configuration",
    generate_secret_string=secretsmanager.SecretStringGenerator(
        secret_string_template=json.dumps({
            "region": "us-east-1",
            "claude_model": "anthropic.claude-sonnet-4-5-20250929-v1:0",
            "titan_model": "amazon.titan-embed-text-v2:0"
        }),
        generate_string_key="api_key"  # Placeholder
    )
)

# Lambda configuration
lambda_function = lambda_.Function(self, "Function",
    # ... other config
    environment={
        # Non-sensitive config
        'DB_PROXY_ENDPOINT': db_proxy.endpoint,
        'DB_NAME': 'learning_matcher',
        'LOG_LEVEL': 'INFO',

        # Secret ARNs (fetched at runtime)
        'DB_SECRET_ARN': db_secret.secret_arn,
        'BEDROCK_CONFIG_SECRET_ARN': bedrock_config.secret_arn,

        # Lambda Extension config
        'SECRETS_MANAGER_TTL': '300',  # Cache for 5 minutes
        'PARAMETERS_SECRETS_EXTENSION_LOG_LEVEL': 'info'
    }
)

# Grant read permissions
db_secret.grant_read(lambda_function)
bedrock_config.grant_read(lambda_function)

# Add Secrets Manager Lambda Extension layer
lambda_function.add_layers(
    lambda_.LayerVersion.from_layer_version_arn(
        self, "SecretsExtension",
        # ARM64 version
        layer_version_arn=f"arn:aws:lambda:{self.region}:177933569100:layer:AWS-Parameters-and-Secrets-Lambda-Extension-Arm64:11"
    )
)
```

**Lambda Code - Retrieve Secrets:**

```python
# utils/secrets.py
import os
import json
import urllib.request
from functools import lru_cache

# Lambda Extension local HTTP endpoint
SECRETS_EXTENSION_ENDPOINT = "http://localhost:2773/secretsmanager/get"
HEADERS = {"X-Aws-Parameters-Secrets-Token": os.environ.get("AWS_SESSION_TOKEN")}

@lru_cache(maxsize=10)
def get_secret(secret_arn: str) -> dict:
    """
    Get secret from Secrets Manager via Lambda Extension
    Cached for 5 minutes (configurable via SECRETS_MANAGER_TTL)
    """
    url = f"{SECRETS_EXTENSION_ENDPOINT}?secretId={secret_arn}"

    req = urllib.request.Request(url, headers=HEADERS)
    response = urllib.request.urlopen(req)

    secret_data = json.loads(response.read())
    return json.loads(secret_data['SecretString'])

# Usage in handler
def lambda_handler(event, context):
    # Get database credentials
    db_secret_arn = os.environ['DB_SECRET_ARN']
    db_creds = get_secret(db_secret_arn)

    username = db_creds['username']
    password = db_creds['password']

    # Connect to database...
```

**Secret Rotation Configuration:**

```python
# Enable automatic rotation
from aws_cdk import aws_secretsmanager as secretsmanager

db_secret.add_rotation_schedule("RotationSchedule",
    automatically_after=Duration.days(30),
    hosted_rotation=secretsmanager.HostedRotation.postgres_single_user(
        vpc=vpc,
        vpc_subnets=ec2.SubnetSelection(
            subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS
        )
    )
)
```

**Cost Analysis:**

```
Secrets Manager:
- $0.40 per secret per month
- $0.05 per 10,000 API calls

Example: 3 secrets, 100,000 Lambda invocations/month
- Secret storage: 3 × $0.40 = $1.20
- API calls: 0 (Lambda Extension caches secrets)
- Total: $1.20/month

vs Environment Variables:
- Free, but exposed in console, CloudFormation, logs
- No rotation support
```

**Alternatives Considered:**
- Environment variables for secrets - Rejected: Security risk, no rotation
- AWS Systems Manager Parameter Store - Considered: Free tier, but Secrets Manager provides rotation
- HashiCorp Vault - Rejected: Over-engineered for this scope

---

## 6. Cross-Service Integration Patterns

### 6.1 API Gateway → Lambda → Step Functions

**Pattern: Synchronous Orchestration**

```python
# API Handler Lambda
import boto3
import json
from typing import Dict, Any

stepfunctions = boto3.client('stepfunctions')

def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    API Gateway → Lambda → Step Functions (Synchronous)
    """

    try:
        # Parse API Gateway request
        body = json.loads(event.get('body', '{}'))
        url = body.get('url')

        # Validate input
        if not url:
            return error_response(400, "URL is required")

        # Prepare Step Functions input
        sf_input = {
            'request_id': context.request_id,
            'url': url,
            'force_refresh': body.get('force_refresh', False),
            'timestamp': datetime.now(timezone.utc).isoformat()
        }

        # Invoke Step Functions synchronously
        response = stepfunctions.start_sync_execution(
            stateMachineArn=os.environ['STATE_MACHINE_ARN'],
            name=f"exec-{context.request_id}",  # Idempotency
            input=json.dumps(sf_input)
        )

        # Check execution status (CRITICAL: HTTP 200 ≠ success)
        if response['status'] == 'SUCCEEDED':
            output = json.loads(response['output'])
            return success_response(output)

        elif response['status'] == 'FAILED':
            error = response.get('error', 'WorkflowFailed')
            cause = response.get('cause', 'No details')
            return error_response(500, f"{error}: {cause}")

        elif response['status'] == 'TIMED_OUT':
            return error_response(504, "Request processing timed out")

        else:
            return error_response(500, f"Unexpected status: {response['status']}")

    except Exception as e:
        print(f"Error: {str(e)}")
        return error_response(500, "Internal server error")

def success_response(data: dict) -> dict:
    return {
        'statusCode': 200,
        'headers': {
            'Content-Type': 'application/json',
            'Access-Control-Allow-Origin': '*',
            'X-Request-ID': data.get('request_id')
        },
        'body': json.dumps(data)
    }

def error_response(status_code: int, message: str) -> dict:
    return {
        'statusCode': status_code,
        'headers': {
            'Content-Type': 'application/json',
            'Access-Control-Allow-Origin': '*'
        },
        'body': json.dumps({'error': message})
    }
```

---

### 6.2 Lambda → Bedrock Best Practices

**Pattern: Retry with Exponential Backoff**

```python
import boto3
import json
import time
from botocore.config import Config
from botocore.exceptions import ClientError

# Configure Bedrock client
config = Config(
    retries={'max_attempts': 10, 'mode': 'adaptive'},
    read_timeout=60,
    connect_timeout=10
)

bedrock_runtime = boto3.client('bedrock-runtime', config=config)

def invoke_claude(prompt: str, max_tokens: int = 2000) -> dict:
    """Invoke Claude with comprehensive error handling"""

    payload = {
        "anthropic_version": "bedrock-2023-05-31",
        "max_tokens": max_tokens,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.1
    }

    try:
        response = bedrock_runtime.invoke_model(
            modelId='anthropic.claude-sonnet-4-5-20250929-v1:0',
            body=json.dumps(payload)
        )

        result = json.loads(response['body'].read())
        return {
            'success': True,
            'content': result['content'][0]['text'],
            'usage': result['usage']
        }

    except ClientError as e:
        error_code = e.response['Error']['Code']

        if error_code == 'ThrottlingException':
            # Quota exceeded - wait 60 seconds
            print(f"Throttled: {e}")
            time.sleep(60)
            return invoke_claude(prompt, max_tokens)  # Retry once

        elif error_code == 'ServiceUnavailableException':
            # Temporary - retry with backoff
            print(f"Service unavailable: {e}")
            raise  # Let adaptive retry handle it

        else:
            print(f"Bedrock error: {error_code} - {e}")
            raise
```

---

### 6.3 Lambda → Aurora via RDS Proxy

**Pattern: Connection Pooling with IAM Authentication**

```python
import asyncpg
import boto3
import json
from functools import lru_cache

# Global connection pool
_pool: Optional[asyncpg.Pool] = None

def get_db_credentials() -> dict:
    """Get credentials from Secrets Manager via Extension"""
    # Using Lambda Extension (cached)
    secret_arn = os.environ['DB_SECRET_ARN']
    return get_secret(secret_arn)

async def get_pool() -> asyncpg.Pool:
    """Get or create connection pool to RDS Proxy"""
    global _pool

    if _pool is None:
        creds = get_db_credentials()

        _pool = await asyncpg.create_pool(
            host=os.environ['DB_PROXY_ENDPOINT'],
            port=5432,
            database=os.environ['DB_NAME'],
            user=creds['username'],
            password=creds['password'],
            min_size=2,
            max_size=10,
            command_timeout=60,
            timeout=30
        )

    return _pool

async def query_database(sql: str, *args):
    """Execute query via connection pool"""
    pool = await get_pool()
    async with pool.acquire() as conn:
        return await conn.fetch(sql, *args)
```

---

## 7. Cost Optimization Summary

### Monthly Cost Estimate (10,000 API Requests)

| Service | Configuration | Monthly Cost |
|---------|--------------|--------------|
| **Aurora Serverless v2** | 0.5-1 ACU average | $30 |
| **RDS Proxy** | 1 instance | $13 |
| **NAT Gateway** | 1 gateway | $32 |
| **VPC Endpoints** | Bedrock interface | $7 |
| **Lambda** | 10K invocations, avg 1s | $5 |
| **Step Functions Express** | 10K executions | $0.01 |
| **Bedrock Claude** | 10K requests, 2K tokens avg | $35 |
| **Bedrock Titan** | 10K embeddings | $1 |
| **API Gateway** | 10K requests | $0.04 |
| **CloudWatch** | Logs + metrics | $5 |
| **Secrets Manager** | 3 secrets | $1.20 |
| **X-Ray** | 30K traces | $0 (free tier) |
| **S3** | CDK bootstrap | $1 |
| **Total** | | **~$130/month** |

**Cost Optimization Strategies:**

1. **Cache Hit Rate Impact:**
   - 50% cache hit rate → $65/month savings on Bedrock
   - 80% cache hit rate → $87/month savings

2. **Scale to 100,000 Requests:**
   - Aurora: $45 (scales to 2 ACU)
   - Lambda: $50
   - Bedrock: $350
   - Step Functions: $0.10
   - Total: ~$550/month

3. **Dev/Test Environment Optimization:**
   - Use Aurora pause (min 0 ACU)
   - Single AZ deployment
   - Reduced log retention
   - Estimated savings: 60%

---

## 8. Well-Architected Framework Alignment

### 8.1 Operational Excellence

**Decision**: CloudWatch Dashboards + X-Ray Tracing

- ✅ Centralized logging with structured JSON
- ✅ X-Ray distributed tracing across services
- ✅ Custom metrics for business KPIs
- ✅ CloudWatch Insights for log analysis

### 8.2 Security

**Decision**: Defense in Depth

- ✅ VPC isolation for database
- ✅ RDS Proxy with IAM authentication
- ✅ Secrets Manager for credentials
- ✅ TLS encryption in transit
- ✅ Encryption at rest (Aurora, Secrets)
- ✅ Least privilege IAM roles

### 8.3 Reliability

**Decision**: Multi-AZ with Automated Failover

- ✅ Aurora multi-AZ deployment
- ✅ RDS Proxy automatic failover
- ✅ Step Functions retry logic
- ✅ Lambda automatic retries
- ✅ 30-day cache reduces external dependencies

### 8.4 Performance Efficiency

**Decision**: Right-Sizing with Auto-Scaling

- ✅ Aurora Serverless v2 (0.5-2 ACU)
- ✅ Lambda memory optimization (512-2048 MB)
- ✅ HNSW index for <100ms queries
- ✅ Connection pooling via RDS Proxy
- ✅ ARM64 architecture (20% better price/performance)

### 8.5 Cost Optimization

**Decision**: Serverless with Aggressive Caching

- ✅ Express Workflows (25x cheaper than Standard)
- ✅ Aurora Serverless v2 (scale to zero option)
- ✅ 30-day cache reduces API calls
- ✅ Single NAT Gateway
- ✅ ARM64 Lambda (20% savings)

### 8.6 Sustainability

**Decision**: Minimize Resource Waste

- ✅ Serverless auto-scaling (no idle resources)
- ✅ ARM64 architecture (better energy efficiency)
- ✅ Intelligent caching reduces redundant processing
- ✅ Right-sized memory allocations

---

## Summary Recommendation Matrix

| Technology | Recommended Configuration | Rationale |
|------------|--------------------------|-----------|
| **Claude 3.5 Sonnet** | Adaptive retry, 10 max attempts, <3000 tokens | Quota management, cost control |
| **Titan V2** | 1024 dimensions, normalized | Balance accuracy + storage |
| **Aurora Serverless v2** | 0.5-2 ACU, pgvector 0.8.0, HNSW index | <100ms queries, cost-efficient |
| **RDS Proxy** | 90% max connections, 120s timeout | Lambda connection pooling |
| **Step Functions** | Express Sync, 30s Lambda timeout | 25x cost savings, API integration |
| **Lambda** | Python 3.12, ARM64, 512-2048 MB | Fast cold starts, price/performance |
| **CDK** | Single stack, logical constructs | Simplified deployment, tight coupling |
| **VPC** | 2 AZs, 1 NAT, private subnets | Cost optimization, security |
| **Monitoring** | X-Ray + Powertools + CloudWatch | Full observability, minimal overhead |

---

**Document Prepared By:** Claude (Anthropic)
**For:** AWS AI Agent Hackathon - Learning Path Matcher System
**Last Updated:** 2025-10-15

