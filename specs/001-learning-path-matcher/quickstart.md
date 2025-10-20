# Quickstart Guide: AI-Powered Learning Path Matcher

**Feature**: 001-learning-path-matcher
**Last Updated**: 2025-10-15
**Estimated Setup Time**: 30-45 minutes

## Prerequisites

Before starting, ensure you have:

✅ AWS account with Bedrock enabled (Claude Sonnet 4.5 + Titan Embeddings V2)
✅ AWS CLI configured with `wpengine2` profile
✅ AWS CDK CLI installed (`npm install -g aws-cdk`)
✅ Python 3.12 installed
✅ PostgreSQL client (psql) for database operations
✅ Access to us-west-2 RDS instance (for importing 1000 URLs)

## Quick Start (30 minutes)

### 1. Bootstrap AWS CDK (one-time setup)

```bash
# Set AWS profile and region
export AWS_PROFILE=wpengine2
export AWS_REGION=us-east-1

# Bootstrap CDK (creates S3 bucket for deployments)
cdk bootstrap aws://ACCOUNT_ID/us-east-1 --profile wpengine2
```

### 2. Deploy Infrastructure

```bash
# Deploy entire stack (VPC, Aurora, Lambda, Step Functions, API Gateway)
cd infrastructure
cdk deploy LearningMatcherStack \
    --profile wpengine2 \
    --region us-east-1 \
    --require-approval never

# Deployment takes ~15-20 minutes (Aurora Serverless v2 provisioning)
# Output will include:
#   - API Gateway endpoint URL
#   - Aurora database endpoint
#   - API key value
```

**Expected Output**:
```
✅ LearningMatcherStack

Outputs:
LearningMatcherStack.ApiEndpoint = https://abc123.execute-api.us-east-1.amazonaws.com/v1
LearningMatcherStack.DatabaseEndpoint = learning-matcher-db.cluster-xyz.us-east-1.rds.amazonaws.com
LearningMatcherStack.ApiKeyValue = ********************
```

### 3. Initialize Database

```bash
# Connect to Aurora PostgreSQL
export DB_ENDPOINT="learning-matcher-db.cluster-xyz.us-east-1.rds.amazonaws.com"
export DB_PASSWORD="<from AWS Secrets Manager>"

psql -h $DB_ENDPOINT -U admin -d learning_matcher

# Run schema creation
\i database/schema.sql

# Verify extensions
SELECT * FROM pg_extension WHERE extname IN ('vector', 'pg_trgm', 'uuid-ossp');
```

### 4. Seed Learning Paths (159 categories)

```bash
# Generate embeddings for all 159 learning paths
python database/seed_data/seed_learning_paths.py \
    --db-endpoint $DB_ENDPOINT \
    --categories-file ai-learning-categories-150.txt \
    --bedrock-profile wpengine2

# Takes ~5-7 minutes (Titan Embeddings V2 API calls)
# Output: "✅ Seeded 159 learning paths with embeddings"
```

### 5. Import Demo URLs (optional)

```bash
# Import 1000 validated URLs from us-west-2 RDS
python database/seed_data/migrate_urls.py \
    --source-db us-west-2-rds-endpoint \
    --target-db $DB_ENDPOINT \
    --limit 1000

# Output: "✅ Imported 1000 URLs from source database"
```

### 6. Test API

```bash
# Set API key from deployment output
export API_KEY="your-api-key-from-cdk-output"
export API_ENDPOINT="https://abc123.execute-api.us-east-1.amazonaws.com/v1"

# Test with example URL
curl -X POST "$API_ENDPOINT/match" \
  -H "X-API-Key: $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://www.coursera.org/learn/machine-learning",
    "include_reasoning": true
  }'

# Expected: HTTP 200 with top 3 matches in ~4-5 seconds
```

## Architecture Overview

```
┌─────────────────┐
│  API Gateway    │  ← HTTPS POST /match with API key
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  Lambda Handler │  ← Validate request, start Step Functions
└────────┬────────┘
         │
         ▼
┌──────────────────────────────────────────────────┐
│         Step Functions Express Workflow          │
│  ┌──────────┐  ┌─────────┐  ┌──────────┐       │
│  │  Cache   │→ │ Content │→ │  Hybrid  │       │
│  │ Checker  │  │Analyzer │  │ Matcher  │       │
│  └──────────┘  └─────────┘  └──────────┘       │
│       ↓             ↓              ↓            │
│  ┌──────────────────────────────────────┐      │
│  │     Aurora PostgreSQL (pgvector)     │      │
│  └──────────────────────────────────────┘      │
└──────────────────────────────────────────────────┘
         ↓
┌─────────────────┐
│  Amazon Bedrock │  ← Claude Sonnet 4.5 + Titan V2
└─────────────────┘
```

##Detailed Deployment Steps

### Step 1: Verify Bedrock Model Access

```bash
# Check Claude Sonnet 4.5 access
aws bedrock list-foundation-models \
    --profile wpengine2 \
    --region us-east-1 \
    --query "modelSummaries[?contains(modelId, 'claude-sonnet-4-5')].modelId"

# Expected output:
# [
#     "anthropic.claude-sonnet-4-5-20250929-v1:0"
# ]

# Check Titan Embeddings V2 access
aws bedrock list-foundation-models \
    --profile wpengine2 \
    --region us-east-1 \
    --query "modelSummaries[?contains(modelId, 'titan-embed')].modelId"

# If models not listed, request access in Bedrock console:
# https://console.aws.amazon.com/bedrock/home?region=us-east-1#/modelaccess
```

### Step 2: Create Lambda Layers

```bash
# Build dependencies layer
mkdir -p layers/dependencies/python
pip install \
    boto3==1.34.0 \
    asyncpg==0.29.0 \
    beautifulsoup4==4.12.3 \
    requests==2.31.0 \
    -t layers/dependencies/python

# Verify size (<50 MB required)
du -sh layers/dependencies/python
# Output should be ~15-20 MB
```

### Step 3: Deploy with CDK

```bash
# Synthesize CloudFormation template
cdk synth --profile wpengine2

# Review generated template (optional)
cat cdk.out/LearningMatcherStack.template.json

# Deploy
cdk deploy LearningMatcherStack \
    --profile wpengine2 \
    --region us-east-1 \
    --outputs-file outputs.json

# Monitor deployment
# Watch for:
#   ✅ VPC creation (~2 min)
#   ✅ Aurora cluster creation (~10 min)
#   ✅ Lambda functions (~3 min)
#   ✅ Step Functions (~1 min)
#   ✅ API Gateway (~2 min)
```

### Step 4: Database Schema Setup

```sql
-- Connect to database
psql -h <DB_ENDPOINT> -U admin -d learning_matcher

-- Run full schema
\i database/schema.sql

-- Verify tables
\dt
-- Expected output:
-- learning_paths
-- content_cache
-- match_feedback
-- api_metrics

-- Verify pgvector installation
SELECT * FROM pg_extension WHERE extname = 'vector';

-- Verify HNSW index function
\df hybrid_match_learning_paths
```

### Step 5: Seed Learning Paths

```python
# database/seed_data/seed_learning_paths.py
import boto3
import asyncpg
import asyncio

async def seed_learning_paths():
    # Load 159 categories from file
    with open('ai-learning-categories-150.txt') as f:
        categories = [line.strip() for line in f if line.strip()]

    # Connect to Aurora
    conn = await asyncpg.connect(
        host=os.environ['DB_ENDPOINT'],
        database='learning_matcher',
        user='admin',
        password=os.environ['DB_PASSWORD']
    )

    bedrock = boto3.client('bedrock-runtime', region_name='us-east-1')

    for category in categories:
        # Generate embedding
        response = bedrock.invoke_model(
            modelId='amazon.titan-embed-text-v2:0',
            body=json.dumps({
                'inputText': category,
                'dimensions': 1024,
                'normalize': True
            })
        )
        embedding = json.loads(response['body'].read())['embedding']

        # Insert with embedding
        await conn.execute(
            '''INSERT INTO learning_paths (name, embedding, keywords)
               VALUES ($1, $2, $3)
               ON CONFLICT (name) DO NOTHING''',
            category,
            embedding,
            category.lower().split()
        )

        print(f"✅ Seeded: {category}")

    await conn.close()

# Run: python database/seed_data/seed_learning_paths.py
```

## Testing

### Unit Tests

```bash
# Run all unit tests
pytest tests/unit/ -v

# Run specific test
pytest tests/unit/test_hybrid_matcher.py::test_vector_similarity -v

# With coverage
pytest tests/unit/ --cov=lambdas --cov-report=html
```

### Integration Tests

```bash
# Test Step Functions workflow end-to-end
pytest tests/integration/test_step_functions_workflow.py -v

# Test API Gateway contract
pytest tests/contract/test_api_gateway.py -v
```

### Manual API Testing

```bash
# Test 1: Cache Miss (first request)
time curl -X POST "$API_ENDPOINT/match" \
  -H "X-API-Key: $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"url": "https://www.coursera.org/learn/machine-learning"}'

# Expected: ~4-5 seconds, cached=false

# Test 2: Cache Hit (repeat same URL)
time curl -X POST "$API_ENDPOINT/match" \
  -H "X-API-Key: $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"url": "https://www.coursera.org/learn/machine-learning"}'

# Expected: <500ms, cached=true

# Test 3: Force Refresh
curl -X POST "$API_ENDPOINT/match" \
  -H "X-API-Key: $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://www.coursera.org/learn/machine-learning",
    "force_refresh": true
  }'

# Expected: ~4-5 seconds, cached=false, cache updated
```

## Monitoring & Debugging

### CloudWatch Logs

```bash
# View Lambda logs
aws logs tail /aws/lambda/learning-matcher-hybrid-matcher \
    --profile wpengine2 \
    --follow

# View Step Functions execution logs
aws logs tail /aws/states/LearningMatcherWorkflow \
    --profile wpengine2 \
    --follow
```

### X-Ray Traces

```bash
# Get recent traces
aws xray get-trace-summaries \
    --start-time $(date -u -d '10 minutes ago' +%s) \
    --end-time $(date -u +%s) \
    --profile wpengine2 \
    --region us-east-1

# View specific trace
aws xray get-trace-graph \
    --trace-ids "1-67890abc-def12345" \
    --profile wpengine2
```

### Database Performance

```sql
-- Check cache hit rate
SELECT
    COUNT(*) FILTER (WHERE cached = true) * 100.0 / COUNT(*) AS cache_hit_rate,
    AVG(processing_time_ms) FILTER (WHERE cached = false) AS avg_cache_miss_ms,
    AVG(processing_time_ms) FILTER (WHERE cached = true) AS avg_cache_hit_ms
FROM api_metrics
WHERE created_at > NOW() - INTERVAL '1 hour';

-- Check vector search performance
EXPLAIN ANALYZE
SELECT * FROM hybrid_match_learning_paths(
    (SELECT embedding FROM content_cache LIMIT 1),
    ARRAY['python', 'machine learning'],
    10
);
-- Expected: <100ms execution time with HNSW index
```

## Cost Monitoring

```bash
# View AWS Cost Explorer (last 7 days)
aws ce get-cost-and-usage \
    --time-period Start=$(date -d '7 days ago' +%Y-%m-%d),End=$(date +%Y-%m-%d) \
    --granularity DAILY \
    --metrics UnblendedCost \
    --group-by Type=SERVICE \
    --profile wpengine2 \
    --region us-east-1

# Expected monthly costs:
# - Bedrock Claude: ~$35
# - Bedrock Titan: ~$1
# - Aurora 0.5 ACU: ~$45
# - Lambda: ~$5
# - Step Functions: ~$0.01
# - NAT Gateway: ~$32
# - CloudWatch: ~$10
# Total: ~$128/month for 10K requests
# With 60% cache hit rate: ~$80/month
```

## Cleanup

```bash
# Destroy all resources
cdk destroy LearningMatcherStack \
    --profile wpengine2 \
    --region us-east-1 \
    --force

# Delete S3 CDK bootstrap bucket (optional)
aws s3 rb s3://cdk-bootstrap-bucket-wpengine2 --force --profile wpengine2

# Confirm deletion
aws cloudformation list-stacks \
    --profile wpengine2 \
    --region us-east-1 \
    --stack-status-filter DELETE_COMPLETE
```

## Troubleshooting

### Issue: Aurora connection timeout

**Solution**: Check VPC security group allows Lambda access on port 5432

```bash
aws ec2 describe-security-groups \
    --filters "Name=group-name,Values=learning-matcher-db-sg" \
    --profile wpengine2
# Verify inbound rule: TCP 5432 from Lambda security group
```

### Issue: Bedrock throttling errors

**Solution**: Implement exponential backoff retry in Lambda

```python
from botocore.config import Config

bedrock_config = Config(
    retries={'max_attempts': 10, 'mode': 'adaptive'}
)
bedrock = boto3.client('bedrock-runtime', config=bedrock_config)
```

### Issue: Step Functions timeout

**Solution**: Check individual Lambda timeouts and increase if needed

```bash
aws lambda get-function-configuration \
    --function-name learning-matcher-hybrid-matcher \
    --profile wpengine2 \
    --query 'Timeout'
# Should be 30 seconds
```

## Next Steps

1. **Run `/speckit.tasks`** to generate implementation task list
2. **Implement Lambda functions** following generated tasks
3. **Run tests** (unit → integration → contract)
4. **Deploy to production** via CDK
5. **Monitor performance** and optimize based on CloudWatch metrics
6. **Prepare hackathon demo** using `scripts/demo.py`

## Resources

- **API Documentation**: `contracts/api-endpoints.yaml` (OpenAPI 3.0 spec)
- **Data Model**: `data-model.md` (PostgreSQL schema)
- **Architecture Diagram**: `docs/architecture.md` (Mermaid)
- **AWS Best Practices**: `research.md` (detailed technical decisions)

## Support

For issues or questions:
- Check CloudWatch Logs for detailed error messages
- Review X-Ray traces for performance bottlenecks
- Consult `specs/001-learning-path-matcher/plan.md` for architecture details
