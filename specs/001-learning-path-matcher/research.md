# Research: AI-Powered Learning Path Matcher

**Feature**: 001-learning-path-matcher
**Date**: 2025-10-15
**Purpose**: Technology decisions and best practices research for AWS AI Agent Hackathon implementation

## Research Areas

This document consolidates research findings for all technology choices in the Technical Context section of plan.md. Each decision includes rationale, alternatives considered, and implementation recommendations.

---

## 1. Amazon Bedrock - Claude 3.5 Sonnet & Titan Embeddings

### Decision: Use Claude Sonnet 4.5 + Titan Embeddings V2 with adaptive retry strategy

**Bedrock Configuration**:
- **Claude Model**: `anthropic.claude-sonnet-4-5-20250929-v1:0`
- **Titan Model**: `amazon.titan-embed-text-v2:0`
- **Retry Strategy**: Exponential backoff with 10 max attempts (vs AWS default 3)
- **Token Limit**: <3000 tokens per request (balance cost vs context)

**Rationale**:
- Claude Sonnet 4.5 provides latest reasoning capabilities with improved accuracy over 3.5
- Titan V2 offers 1024-dimensional embeddings (33% cost savings vs V1) with 99% accuracy when normalized
- Adaptive retry handles transient throttling (50 req/min quota) without cascading failures
- Token optimization critical: Bedrock costs $3 per million input tokens ($15 output)

**Implementation Recommendations**:
```python
# Bedrock client with optimized retry config
import boto3
from botocore.config import Config

bedrock_config = Config(
    retries={
        'max_attempts': 10,
        'mode': 'adaptive'
    },
    read_timeout=30,
    connect_timeout=10
)

bedrock_runtime = boto3.client(
    'bedrock-runtime',
    region_name='us-east-1',
    config=bedrock_config
)

# Claude 3.5 Sonnet invocation
response = bedrock_runtime.invoke_model(
    modelId='anthropic.claude-sonnet-4-5-20250929-v1:0',
    body=json.dumps({
        'anthropic_version': 'bedrock-2023-05-31',
        'max_tokens': 2000,  # Under 3000 limit
        'temperature': 0.1,  # Low for consistent reasoning
        'messages': [{
            'role': 'user',
            'content': prompt
        }]
    })
)

# Titan Embeddings V2 invocation
embedding_response = bedrock_runtime.invoke_model(
    modelId='amazon.titan-embed-text-v2:0',
    body=json.dumps({
        'inputText': text[:2000],  # Titan token limit
        'dimensions': 1024,
        'normalize': True  # Critical for cosine similarity
    })
)
```

**Error Handling**:
- `ThrottlingException`: Wait 60s before retry (quota: 50 req/min)
- `ServiceUnavailableException`: Auto-retry with exponential backoff
- `ValidationException`: Log and fail fast (bad input, don't retry)
- `ModelTimeoutException`: Retry up to 3 times, then fallback to cached results

**Alternatives Considered**:
- ❌ OpenAI GPT-4: Violates hackathon requirement (must use AWS-hosted LLMs)
- ❌ SageMaker JumpStart: Higher operational overhead, slower cold starts
- ❌ Anthropic Direct API: Not AWS-hosted, no unified billing/security
- ✅ Bedrock: Unified interface, regional availability, AWS security integration

**Cost Optimization**:
- Cache embeddings aggressively (30-day TTL)
- Batch multiple requests when possible
- Use Claude for reasoning only (not simple tasks)
- Monitor token usage via CloudWatch metrics

---

## 2. Aurora PostgreSQL Serverless v2 with pgvector

### Decision: Aurora PostgreSQL 16.4 Serverless v2 (0.5-1 ACU) with pgvector 0.8.0 + HNSW indexes

**Configuration**:
- **Engine**: Aurora PostgreSQL 16.4 (latest stable)
- **Scaling**: 0.5 ACU min, 1 ACU max (can burst to 2 ACU if needed)
- **pgvector Version**: 0.8.0 (9x faster queries vs 0.5.0)
- **Index Type**: HNSW (Hierarchical Navigable Small World) for <100ms queries
- **Connection Pooling**: RDS Proxy with asyncpg (2-10 connections per Lambda)

**Rationale**:
- Serverless v2 auto-scales from 0.5 ACU ($0.12/hr) to match workload
- pgvector 0.8.0 provides up to 100x more relevant results vs older versions
- HNSW indexes deliver sub-100ms vector similarity search (vs IVFFlat 500ms+)
- RDS Proxy prevents connection exhaustion from Lambda concurrency

**HNSW Index Configuration**:
```sql
-- Create pgvector extension
CREATE EXTENSION IF NOT EXISTS vector;

-- Optimal HNSW index for 1024 dimensions
CREATE INDEX idx_learning_paths_embedding
ON learning_paths
USING hnsw (embedding vector_cosine_ops)
WITH (
    m = 16,                    -- Connections per layer (balance accuracy/speed)
    ef_construction = 256      -- Build-time search depth (30x faster parallel builds)
);

-- Query-time optimization
SET hnsw.ef_search = 40;      -- Runtime search depth (default 40 optimal for top-10)
SET enable_seqscan = off;      -- Force index usage
```

**Performance Benchmarks**:
- HNSW vs IVFFlat: 9x faster queries, 100x better recall
- ef_construction=256: 30x faster index builds with parallel processing
- Relaxed order scans: Up to 4x faster when combined with filtering

**Connection Pooling Strategy**:
```python
import asyncpg

class DatabasePool:
    def __init__(self):
        self.pool = None

    async def get_pool(self):
        if not self.pool:
            self.pool = await asyncpg.create_pool(
                host=os.environ['DB_PROXY_ENDPOINT'],  # RDS Proxy
                database='learning_matcher',
                user=os.environ['DB_USER'],
                password=os.environ['DB_PASSWORD'],
                min_size=2,    # Min connections per Lambda
                max_size=10,   # Max connections per Lambda
                command_timeout=10,
                max_cached_statement_lifetime=300  # 5-min prepared statement cache
            )
        return self.pool

db_pool = DatabasePool()

# Usage in Lambda
async with (await db_pool.get_pool()).acquire() as conn:
    result = await conn.fetch(query, params)
```

**ACU Scaling Strategy**:
- 0.5 ACU min: Handles 1-10 req/sec (~$90/month if always on)
- 1 ACU max: Handles burst to 50 req/sec
- Scales in 0.5 ACU increments automatically
- Scale-to-zero: Not recommended (30s cold start penalty)

**Alternatives Considered**:
- ❌ RDS PostgreSQL Provisioned: Fixed cost ($100+/month), no auto-scaling
- ❌ DynamoDB + vector library: No native vector support, complex querying
- ❌ OpenSearch: Higher cost ($150+/month), overkill for 159 categories
- ✅ Aurora Serverless v2: Auto-scaling, pay-per-use, native pgvector support

**Cost Optimization**:
- Start at 0.5 ACU, monitor CPU utilization (target <70%)
- Use RDS Proxy to reduce connection overhead
- Archive expired cache entries monthly (reduce storage costs)
- Enable Performance Insights for 7 days free monitoring

---

## 3. Step Functions Express Workflows

### Decision: Express Synchronous workflows with coordinated timeouts

**Configuration**:
- **Type**: Express Workflows (vs Standard)
- **Execution Mode**: Synchronous (blocking until complete)
- **Timeout Strategy**: 5 minutes total, 30s per Lambda state
- **Logging**: CloudWatch Logs ALL events + X-Ray tracing
- **Retry Strategy**: Per-state with exponential backoff

**Rationale**:
- Express workflows 25x cheaper: $1/million vs $25/million (Standard)
- Synchronous mode returns result directly to API Gateway (no polling)
- 5-minute timeout sufficient for worst-case: cache miss + slow content fetch + Bedrock processing
- X-Ray provides full distributed tracing across all states

**Critical Gotcha**: HTTP 200 ≠ Success
```python
# WRONG: Assuming HTTP 200 means success
response = stepfunctions.start_sync_execution(
    stateMachineArn=state_machine_arn,
    input=json.dumps(input_data)
)
# response['status'] == 'SUCCEEDED' or 'FAILED' or 'TIMED_OUT'
# Must check status field!

# CORRECT: Check execution status
if response['status'] == 'SUCCEEDED':
    result = json.loads(response['output'])
    return result
elif response['status'] == 'FAILED':
    error = json.loads(response['error'])
    raise Exception(f"Workflow failed: {error}")
else:
    raise Exception(f"Workflow timed out after 5 minutes")
```

**Timeout Coordination**:
```json
{
  "Comment": "Learning Path Matcher Workflow",
  "TimeoutSeconds": 300,
  "States": {
    "CheckCache": {
      "Type": "Task",
      "Resource": "arn:aws:lambda:us-east-1:ACCOUNT:function:cache-checker",
      "TimeoutSeconds": 30,
      "Retry": [
        {
          "ErrorEquals": ["Lambda.ServiceException"],
          "IntervalSeconds": 2,
          "MaxAttempts": 3,
          "BackoffRate": 2.0
        }
      ],
      "Catch": [
        {
          "ErrorEquals": ["States.Timeout"],
          "ResultPath": "$.error",
          "Next": "HandleTimeout"
        }
      ],
      "Next": "CacheDecision"
    }
  }
}
```

**Cost Analysis** (10,000 executions/month):
- Express: ~$0.01 (effectively free)
- Standard: ~$0.25
- Savings: $0.24/month (96% reduction)
- At scale (100K/month): Express $0.10 vs Standard $2.50

**Alternatives Considered**:
- ❌ Standard Workflows: 25x more expensive, unnecessary state persistence
- ❌ Lambda orchestration: Complex error handling, no built-in retry logic
- ❌ AWS Batch: Overkill for sub-minute tasks
- ✅ Express Workflows: Perfect for synchronous API-backed workflows <5 minutes

**Implementation Recommendations**:
- Set API Gateway timeout to 29s (just under Express 30s timeout)
- Use Step Functions Local for local testing
- Enable CloudWatch Logs Level: ALL (debugging essential)
- Monitor StateTransition CloudWatch metric for performance

---

## 4. AWS Lambda Python 3.12 Optimization

### Decision: ARM64 architecture with right-sized memory allocation + asyncpg connection pooling

**Lambda Configuration**:
- **Runtime**: Python 3.12 on ARM64 (Graviton2)
- **Memory Sizing**:
  - Cache Checker: 512 MB (simple DB query)
  - Content Analyzer: 1024 MB (web scraping + BeautifulSoup)
  - Hybrid Matcher: 2048 MB (vector operations + Bedrock calls)
  - API Handler: 512 MB (request validation only)
- **Timeout**: 30 seconds (coordinated with Step Functions)
- **Concurrent Executions**: 100 reserved (prevent throttling)

**Rationale**:
- ARM64 provides 20% better price/performance vs x86
- Right-sizing memory optimizes cost: pay for what you need
- asyncpg with connection pooling: 20-30% faster than psycopg2
- Provisioned concurrency NOT needed (cold starts acceptable for demo)

**Cold Start Optimization** (<2s target):
```python
# 1. Lazy initialization - only import when needed
def lambda_handler(event, context):
    # Import inside handler for faster cold start
    import boto3
    import asyncpg

    # Initialize clients on first invocation only
    global bedrock_client
    if 'bedrock_client' not in globals():
        bedrock_client = boto3.client('bedrock-runtime')

    return process_request(event)

# 2. Lambda Layers for shared dependencies
# Layer contents: boto3, asyncpg, beautifulsoup4, requests
# Size: <20 MB (under 50 MB limit)

# 3. Minimize package size
# requirements.txt:
boto3==1.34.0        # AWS SDK
asyncpg==0.29.0      # PostgreSQL async driver
beautifulsoup4==4.12.3
requests==2.31.0
# Total compressed: ~15 MB
```

**asyncpg Connection Pooling**:
```python
import asyncpg
import os

# Global pool (reused across invocations)
db_pool = None

async def get_db_pool():
    global db_pool
    if db_pool is None:
        db_pool = await asyncpg.create_pool(
            host=os.environ['DB_HOST'],
            port=5432,
            user=os.environ['DB_USER'],
            password=os.environ['DB_PASSWORD'],
            database='learning_matcher',
            min_size=2,
            max_size=10,
            command_timeout=10,
            server_settings={
                'application_name': 'lambda_function'
            }
        )
    return db_pool

# Usage
async def query_database(sql, params):
    pool = await get_db_pool()
    async with pool.acquire() as conn:
        # Prepared statements automatically cached
        result = await conn.fetch(sql, *params)
        return result
```

**X-Ray Tracing with AWS Powertools**:
```python
from aws_lambda_powertools import Tracer
from aws_lambda_powertools.utilities.typing import LambdaContext

tracer = Tracer()

@tracer.capture_lambda_handler
def lambda_handler(event: dict, context: LambdaContext) -> dict:
    # Automatic X-Ray subsegment creation
    return process_request(event)

@tracer.capture_method
def call_bedrock(prompt: str) -> dict:
    # Traced automatically with method name as subsegment
    response = bedrock_client.invoke_model(...)
    return response
```

**Memory Sizing Strategy**:
- Start with 1024 MB baseline
- Run CloudWatch Logs Insights query for actual memory usage:
  ```
  fields @memorySize, @maxMemoryUsed, @duration
  | stats avg(@maxMemoryUsed) as avgMemory, max(@maxMemoryUsed) as maxMemory
  | sort avgMemory desc
  ```
- Right-size to 1.25x max memory used (safety margin)
- CPU scales with memory: 1792 MB = 1 full vCPU

**Alternatives Considered**:
- ❌ Provisioned Concurrency: $50+/month for always-warm, not needed for demo
- ❌ Python 3.11: Slightly slower than 3.12, no async improvements
- ❌ psycopg2: Synchronous only, 30% slower than asyncpg
- ✅ ARM64 + asyncpg + Lambda Layers: Best price/performance balance

**Cost Optimization**:
- Use ARM64 for 20% savings
- Right-size memory (2048 MB vs 512 MB = 4x cost)
- Minimize cold starts: keep functions warm with CloudWatch Events (optional)
- Monitor Lambda Insights for cost/performance tradeoffs

---

## 5. AWS CDK (Python) Infrastructure

### Decision: Single stack with logical construct separation + Lambda Layers

**CDK Stack Strategy**:
- **Stack Count**: 1 (LearningMatcherStack)
- **Logical Separation**: Nested constructs (Network, Database, Lambda, API)
- **VPC**: 2 AZs + 1 NAT Gateway (save $64/month vs multi-NAT)
- **Lambda Layers**: Single shared layer for all dependencies
- **Secrets**: AWS Secrets Manager with Lambda Extension caching

**Rationale**:
- Single stack simplifies deployment: one `cdk deploy` command
- Nested constructs provide logical organization without multi-stack complexity
- Tightly coupled components (Lambda ↔ Aurora ↔ Step Functions) benefit from single stack
- Easier rollback: single CloudFormation stack to revert
- 1 NAT Gateway sufficient for hackathon demo (not production multi-AZ redundancy)

**CDK Stack Structure**:
```python
from aws_cdk import (
    Stack,
    aws_lambda as lambda_,
    aws_apigateway as apigw,
    aws_stepfunctions as sfn,
    aws_rds as rds,
    aws_ec2 as ec2,
    Duration
)
from constructs import Construct

class LearningMatcherStack(Stack):
    def __init__(self, scope: Construct, id: str, **kwargs):
        super().__init__(scope, id, **kwargs)

        # 1. Network (VPC with 2 AZs, 1 NAT)
        vpc = ec2.Vpc(self, "VPC",
            max_azs=2,
            nat_gateways=1,  # Save $64/month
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
                )
            ]
        )

        # 2. Database (Aurora Serverless v2)
        db_cluster = rds.DatabaseCluster(self, "Database",
            engine=rds.DatabaseClusterEngine.aurora_postgres(
                version=rds.AuroraPostgresEngineVersion.VER_16_4
            ),
            serverless_v2_scaling_configuration=rds.ServerlessV2ScalingConfiguration(
                min_capacity=0.5,
                max_capacity=1
            ),
            vpc=vpc,
            writer=rds.ClusterInstance.serverless_v2("Writer"),
            default_database_name="learning_matcher",
            enable_data_api=True,
            removal_policy=RemovalPolicy.DESTROY  # Hackathon only!
        )

        # 3. Lambda Layer (shared dependencies)
        deps_layer = lambda_.LayerVersion(self, "DepsLayer",
            code=lambda_.Code.from_asset("layers/dependencies"),
            compatible_runtimes=[lambda_.Runtime.PYTHON_3_12],
            compatible_architectures=[lambda_.Architecture.ARM_64],
            description="Shared dependencies: boto3, asyncpg, beautifulsoup4"
        )

        # 4. Lambda Functions
        cache_checker = lambda_.Function(self, "CacheChecker",
            runtime=lambda_.Runtime.PYTHON_3_12,
            architecture=lambda_.Architecture.ARM_64,
            code=lambda_.Code.from_asset("lambdas/cache_checker"),
            handler="handler.lambda_handler",
            environment={
                "DB_HOST": db_cluster.cluster_endpoint.hostname,
                "DB_NAME": "learning_matcher"
            },
            layers=[deps_layer],
            timeout=Duration.seconds(30),
            memory_size=512,
            vpc=vpc
        )

        # Grant database access
        db_cluster.grant_data_api_access(cache_checker)

        # 5. Step Functions
        definition = sfn.Chain.start(...)  # Workflow definition
        state_machine = sfn.StateMachine(self, "Workflow",
            definition_body=sfn.DefinitionBody.from_chainable(definition),
            state_machine_type=sfn.StateMachineType.EXPRESS,
            logs=sfn.LogOptions(
                destination=logs.LogGroup(self, "WorkflowLogs"),
                level=sfn.LogLevel.ALL
            )
        )

        # 6. API Gateway
        api = apigw.RestApi(self, "API",
            rest_api_name="learning-matcher-api",
            deploy_options=apigw.StageOptions(
                stage_name="v1",
                throttling_rate_limit=100,
                throttling_burst_limit=200
            )
        )
```

**Lambda Layer Creation**:
```bash
# Create layer directory
mkdir -p layers/dependencies/python

# Install dependencies
pip install \
    boto3==1.34.0 \
    asyncpg==0.29.0 \
    beautifulsoup4==4.12.3 \
    requests==2.31.0 \
    -t layers/dependencies/python

# Verify size (<50 MB required)
du -sh layers/dependencies/python
# Output: ~15 MB

# CDK will zip and upload automatically
```

**Secrets Management**:
```python
from aws_cdk import aws_secretsmanager as secretsmanager

# Create secret for DB credentials
db_secret = secretsmanager.Secret(self, "DBSecret",
    generate_secret_string=secretsmanager.SecretStringGenerator(
        secret_string_template=json.dumps({"username": "admin"}),
        generate_string_key="password",
        exclude_characters="/@\" "
    )
)

# Lambda environment: use secret ARN
lambda_function = lambda_.Function(self, "Function",
    environment={
        "DB_SECRET_ARN": db_secret.secret_arn
    },
    layers=[
        # AWS Lambda Powertools Layer (includes Secrets extension)
        lambda_.LayerVersion.from_layer_version_arn(
            self, "PowertoolsLayer",
            "arn:aws:lambda:us-east-1:017000801446:layer:AWSLambdaPowertoolsPythonV2-Arm64:59"
        )
    ]
)

# Grant read access
db_secret.grant_read(lambda_function)

# In Lambda code: cache secrets for 5 minutes
import os
import json
from aws_lambda_powertools.utilities import parameters

db_creds = parameters.get_secret(os.environ['DB_SECRET_ARN'], max_age=300)
password = json.loads(db_creds)['password']
```

**Alternatives Considered**:
- ❌ Multi-Stack (Network, Database, Compute): Complex dependencies, slower deployments
- ❌ CloudFormation YAML: Less readable, no type safety, harder to refactor
- ❌ Terraform: Not native AWS, separate state management
- ✅ Single CDK Stack: Fastest deployment, easiest rollback, native AWS integration

**Cost Optimization**:
- 1 NAT Gateway (vs 3): Save $64/month ($0.045/hour x 2 gateways x 730 hrs)
- VPC Endpoints for S3/DynamoDB: Free egress (if needed later)
- Lambda ARM64: 20% cheaper than x86
- Aurora 0.5 ACU minimum: ~$45/month minimum (can pause if needed)

**Deployment Commands**:
```bash
# Bootstrap CDK (one-time)
cdk bootstrap aws://ACCOUNT-ID/us-east-1 --profile wpengine2

# Synthesize CloudFormation
cdk synth --profile wpengine2

# Deploy
cdk deploy LearningMatcherStack \
    --profile wpengine2 \
    --region us-east-1 \
    --require-approval never

# Destroy (cleanup after hackathon)
cdk destroy LearningMatcherStack --profile wpengine2
```

---

## Summary of Key Decisions

| Technology | Decision | Primary Benefit |
|-----------|----------|----------------|
| **Bedrock** | Claude Sonnet 4.5 + Titan V2 | Latest reasoning + 33% embedding cost savings |
| **Database** | Aurora Serverless v2 (0.5-1 ACU) + pgvector 0.8.0 | Auto-scaling, 9x faster queries |
| **Orchestration** | Step Functions Express Synchronous | 25x cheaper than Standard workflows |
| **Compute** | Lambda ARM64 Python 3.12 + asyncpg | 20% savings + 30% faster DB operations |
| **IaC** | Single CDK Stack | Simplest deployment, fastest rollback |

**Total Estimated Monthly Cost** (10,000 API requests):
- Bedrock Claude: ~$35
- Bedrock Titan: ~$1
- Aurora 0.5 ACU: ~$45
- Lambda (ARM64): ~$5
- Step Functions Express: ~$0.01
- NAT Gateway: ~$32
- CloudWatch: ~$10
- **Total**: ~$128/month

With 60% cache hit rate: ~$80/month (Bedrock savings)

**Next Phase**: Data model design and API contract definition (Phase 1)
