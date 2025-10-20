# Implementation Plan: AI-Powered Learning Path Matcher

**Branch**: `001-learning-path-matcher` | **Date**: 2025-10-15 | **Spec**: [spec.md](./spec.md)
**Input**: Feature specification from `/specs/001-learning-path-matcher/spec.md`

**Note**: This template is filled in by the `/speckit.plan` command. See `.specify/templates/commands/plan.md` for the execution workflow.

## Summary

Build an autonomous AI agent system that analyzes educational content URLs and intelligently matches them to 159 predefined learning path categories using hybrid embedding/LLM reasoning. The system uses Amazon Bedrock (Claude 3.5 Sonnet + Titan Embeddings V2) with serverless AWS infrastructure (Lambda, Step Functions, Aurora PostgreSQL) to deliver explainable results with <5s response time and 30-day intelligent caching.

**Technical Approach**: Step Functions orchestrates a workflow: Cache Check → Content Analyzer (web scraping + AI metadata extraction) → Hybrid Matcher (pgvector similarity + keyword overlap → Claude reasoning) → Cache Saver → Response Formatter. All components deployed via AWS CDK with comprehensive observability (CloudWatch + X-Ray).

## Technical Context

**Language/Version**: Python 3.12 (AWS Lambda runtime)
**Primary Dependencies**:
  - AWS SDK (boto3) for Bedrock, Step Functions, Lambda
  - asyncpg for PostgreSQL async connections
  - BeautifulSoup4 for HTML parsing
  - requests for HTTP content fetching
  - AWS CDK (Python) for infrastructure as code

**Storage**: Aurora PostgreSQL 16.4 Serverless v2 (0.5-1 ACU) with pgvector extension for vector similarity search

**Testing**:
  - pytest for unit tests (Lambda function logic)
  - pytest-asyncio for async database operations
  - moto for mocking AWS services (Bedrock, Step Functions)
  - integration tests for Step Functions workflow end-to-end
  - contract tests for API Gateway endpoints (request/response validation)

**Target Platform**: AWS Cloud (us-east-1 region)
  - API Gateway REST API (public endpoint with API key auth)
  - Lambda functions (serverless compute, 512MB-2048MB memory)
  - Step Functions Express Workflows (synchronous execution)
  - Aurora PostgreSQL Serverless v2 (managed database)

**Project Type**: single (serverless API backend with AWS CDK infrastructure)

**Performance Goals**:
  - P50 response time: <5 seconds (cache miss), <500ms (cache hit)
  - Database vector search: <100ms (pgvector HNSW index)
  - Bedrock API calls: <30s timeout with retry logic
  - Step Functions total execution: <30 seconds
  - Cold start: <2 seconds for Lambda initialization

**Constraints**:
  - Bedrock models: MUST use anthropic.claude-sonnet-4-5-20250929-v1:0 and amazon.titan-embed-text-v2:0
  - Region: us-east-1 only (wpengine2 AWS profile)
  - Serverless only: NO EC2 instances or containers
  - Cost target: <$100/month for 10,000 analyses
  - Token limit: <3000 tokens per Bedrock request

**Scale/Scope**:
  - 159 learning path categories with pre-generated embeddings
  - 1000 pre-seeded educational URLs (from us-west-2 RDS instance)
  - Support 10,000 analyses/month
  - 30-day cache TTL reducing Bedrock API costs by 60%+

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

### ✅ Principle I: AWS Bedrock First
- [x] Claude 3.5 Sonnet v4.5 (anthropic.claude-sonnet-4-5-20250929-v1:0) specified for reasoning
- [x] Titan Embeddings V2 (amazon.titan-embed-text-v2:0) specified for 1024-dim vectors
- [x] NO alternative AI services (OpenAI, Anthropic direct) in architecture
- [x] All AI operations use bedrock-runtime client with error handling

### ✅ Principle II: Hackathon Compliance
- [x] Autonomous agent capabilities demonstrated (Step Functions orchestration)
- [x] Integrates with external resources (PostgreSQL, web scraping, Bedrock APIs)
- [x] Architecture diagram planned (Mermaid in docs/)
- [x] 3-minute demo video in scope (User Story 5)
- [x] Public GitHub repository structure defined
- [x] Deployed URL via API Gateway
- [x] Scoring criteria aligned (50% Technical, 20% Value, 10% each Functionality/Demo/Creativity)

### ✅ Principle III: Serverless Architecture
- [x] AWS Lambda (Python 3.12) for all compute
- [x] Step Functions Express Workflows for orchestration
- [x] Aurora PostgreSQL Serverless v2 (16.4) with pgvector
- [x] API Gateway REST API for HTTP endpoints
- [x] NO EC2/containers in design
- [x] Stateless/idempotent Lambda functions
- [x] Cold start optimization target: <2s

### ✅ Principle IV: Performance First
- [x] P50 <5s (cache miss), <500ms (cache hit) in success criteria
- [x] 30-day PostgreSQL caching implemented
- [x] Step Functions 30s timeout per Lambda
- [x] HNSW indexes for <100ms vector search
- [x] Bedrock 30s timeout with retry logic
- [x] Content extraction 10s limit
- [x] Parallel execution planned (embeddings + metadata)

### ✅ Principle V: Observability & Monitoring
- [x] CloudWatch Logs with structured JSON (request_id correlation)
- [x] X-Ray tracing enabled (Lambda + Step Functions)
- [x] Custom metrics: cache hit rate, processing time, token usage, errors
- [x] Database performance monitoring (query latency)
- [x] api_metrics table for telemetry
- [x] Explicit error handling with actionable messages

### ✅ Principle VI: Cost Optimization
- [x] 30-day caching reduces Bedrock calls
- [x] Lambda memory optimized: 512MB-2048MB per function
- [x] Aurora Serverless v2: 0.5-1 ACU
- [x] Bedrock token limits: <3000 per request
- [x] Resource cleanup planned (expired cache, old logs)
- [x] Target: <$100/month for 10k analyses

**GATE STATUS**: ✅ **PASS** - All constitutional principles satisfied. No violations requiring justification.

## Project Structure

### Documentation (this feature)

```
specs/001-learning-path-matcher/
├── plan.md              # This file (/speckit.plan command output)
├── research.md          # Phase 0 output (/speckit.plan command)
├── data-model.md        # Phase 1 output (/speckit.plan command)
├── quickstart.md        # Phase 1 output (/speckit.plan command)
├── contracts/           # Phase 1 output (/speckit.plan command)
│   └── api-endpoints.yaml
└── tasks.md             # Phase 2 output (/speckit.tasks command - NOT created by /speckit.plan)
```

### Source Code (repository root)

```
content-analyzer/
├── infrastructure/
│   ├── app.py                      # CDK app entry point
│   ├── stacks/
│   │   └── learning_matcher_stack.py  # Main infrastructure stack
│   └── cdk.json
│
├── lambdas/
│   ├── api_handler/
│   │   ├── handler.py              # API Gateway handler
│   │   └── requirements.txt
│   ├── cache_checker/
│   │   ├── handler.py              # Cache lookup logic
│   │   └── requirements.txt
│   ├── content_analyzer/
│   │   ├── handler.py              # Web scraping + AI metadata extraction
│   │   └── requirements.txt
│   ├── hybrid_matcher/
│   │   ├── handler.py              # Vector search + LLM reasoning
│   │   └── requirements.txt
│   ├── cache_saver/
│   │   ├── handler.py              # Save results to PostgreSQL
│   │   └── requirements.txt
│   └── response_formatter/
│       ├── handler.py              # Format final API response
│       └── requirements.txt
│
├── shared/
│   ├── models/
│   │   ├── learning_path.py        # LearningPath data model
│   │   ├── content_cache.py        # ContentCache data model
│   │   └── api_metrics.py          # APIMetrics data model
│   ├── services/
│   │   ├── bedrock_client.py       # Bedrock API wrapper
│   │   └── db_client.py            # PostgreSQL connection pool
│   └── utils/
│       ├── logger.py               # Structured logging utility
│       └── validators.py           # URL validation
│
├── database/
│   ├── schema.sql                  # PostgreSQL schema + pgvector setup
│   ├── migrations/
│   │   └── 001_initial_schema.sql
│   └── seed_data/
│       ├── seed_learning_paths.py  # Script to seed 159 categories
│       └── migrate_urls.py         # Script to import 1000 URLs from us-west-2 RDS
│
├── tests/
│   ├── unit/
│   │   ├── test_content_analyzer.py
│   │   ├── test_hybrid_matcher.py
│   │   └── test_cache_checker.py
│   ├── integration/
│   │   ├── test_step_functions_workflow.py
│   │   └── test_end_to_end.py
│   └── contract/
│       └── test_api_gateway.py
│
├── scripts/
│   ├── deploy.sh                   # CDK deployment script
│   ├── demo.py                     # Demo script with example API calls
│   └── cleanup.sh                  # Resource cleanup script
│
├── docs/
│   ├── architecture.md             # Mermaid architecture diagram
│   ├── api-documentation.md        # API endpoint documentation
│   └── demo-script.md              # 3-minute demo walkthrough
│
├── .gitignore
├── README.md
├── requirements.txt                # Python dependencies
└── pytest.ini
```

**Structure Decision**: Single serverless project with Lambda functions organized by responsibility. CDK infrastructure code separated from Lambda application code. Shared libraries (models, services, utils) centralized for reuse across Lambdas. Database scripts isolated for schema management and data seeding. Comprehensive testing structure (unit, integration, contract) aligned with automated testing requirements.

## Complexity Tracking

*Fill ONLY if Constitution Check has violations that must be justified*

**No violations** - All constitutional principles satisfied without exceptions.

