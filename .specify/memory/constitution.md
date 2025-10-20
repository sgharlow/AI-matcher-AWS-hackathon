<!--
SYNC IMPACT REPORT - Constitution v1.0.0 (Initial Creation)
===========================================================
Version: 0.0.0 → 1.0.0 (MAJOR - Initial constitution creation)
Date: 2025-10-15

PRINCIPLES ESTABLISHED:
- I. AWS Bedrock First - Mandatory use of AWS Bedrock AI services
- II. Hackathon Compliance - Adherence to AWS AI Agent Hackathon rules
- III. Serverless Architecture - Lambda/Step Functions for orchestration
- IV. Performance First - P50 < 5 seconds response time
- V. Observability & Monitoring - CloudWatch/X-Ray integration
- VI. Cost Optimization - 30-day caching, intelligent resource sizing

SECTIONS ADDED:
- Technical Constraints (AWS services, architecture requirements)
- Quality Gates (testing, deployment validation)
- Governance (amendment process, compliance verification)

TEMPLATES REQUIRING UPDATES:
✅ plan-template.md - Constitution Check section will reference these principles
✅ spec-template.md - Success criteria aligned with performance targets
✅ tasks-template.md - Task categorization reflects AWS deployment phases

FOLLOW-UP ITEMS:
- None - All placeholders filled
-->

# AI-Powered Learning Path Matcher Constitution

## Core Principles

### I. AWS Bedrock First
**MUST** use Amazon Bedrock as the primary AI/ML service for all LLM and embedding operations.

- Claude 3.5 Sonnet v2 MUST be used for reasoning and content analysis
- Titan Embeddings V2 MUST be used for vector embeddings (1024 dimensions)
- NO alternative AI services (OpenAI, Anthropic direct API, etc.) permitted
- Bedrock Agent primitives SHOULD be leveraged when applicable for agent orchestration
- All AI operations MUST use the `bedrock-runtime` client with proper error handling

**Rationale**: Hackathon requirement mandates AWS-hosted LLMs. Bedrock provides unified interface, regional availability, and integrated AWS security/monitoring.

### II. Hackathon Compliance
**MUST** meet all AWS AI Agent Global Hackathon requirements for eligibility.

- Solution MUST demonstrate autonomous agent capabilities (reasoning, task execution)
- Agent MUST integrate with external resources (databases, APIs, tools)
- Architecture diagram MUST be included in submission
- 3-minute demo video MUST showcase core functionality
- Public GitHub repository MUST contain complete source code with setup instructions
- Deployment URL MUST be provided for judging
- Scoring criteria alignment (Technical Execution 50%, Value/Impact 20%, Functionality 10%, Demo 10%, Creativity 10%)

**Rationale**: Non-compliance = disqualification. These requirements are non-negotiable for hackathon participation.

### III. Serverless Architecture
**MUST** use serverless AWS services for compute, orchestration, and data storage.

- AWS Lambda (Python 3.12) for all compute functions
- Step Functions Express Workflows for orchestration
- Aurora PostgreSQL Serverless v2 (16.4) with pgvector for vector storage
- API Gateway REST API for HTTP endpoints
- NO EC2 instances, containers, or persistent servers
- Functions MUST be stateless and idempotent
- Cold start optimization required (< 2 second initialization)

**Rationale**: Serverless architecture minimizes operational overhead, reduces costs, enables automatic scaling, and aligns with AWS best practices for hackathon demos.

### IV. Performance First
**MUST** achieve P50 response time < 5 seconds for cache misses, < 500ms for cache hits.

- Intelligent 30-day caching with PostgreSQL MUST be implemented
- Step Functions timeout: 30 seconds maximum per Lambda
- Database queries MUST use HNSW indexes for vector similarity (< 100ms)
- Bedrock API calls MUST have 30-second timeouts with retry logic
- Content extraction MUST complete within 10 seconds
- Parallel execution MUST be used where possible (embeddings + metadata)

**Rationale**: User experience depends on responsive AI interactions. Performance targets are explicitly stated in api-spec.md and critical for demo quality.

### V. Observability & Monitoring
**MUST** implement comprehensive logging, tracing, and metrics for all components.

- CloudWatch Logs MUST capture all Lambda execution logs with structured JSON
- X-Ray tracing MUST be enabled for all Lambda functions and Step Functions
- Custom metrics MUST track: cache hit rate, processing time, Bedrock token usage, error rates
- Database performance MUST be monitored (query latency, connection pool)
- `api_metrics` table MUST record every API request with detailed telemetry
- Error handling MUST be explicit with actionable error messages

**Rationale**: Debugging serverless workflows requires distributed tracing. Metrics enable performance optimization and cost analysis. Essential for production readiness and judging criteria.

### VI. Cost Optimization
**MUST** minimize AWS service costs while maintaining performance and quality.

- 30-day intelligent caching MUST reduce redundant Bedrock API calls
- Lambda memory sizing MUST be optimized per function (512MB-2048MB range)
- Aurora Serverless v2 scaling: 0.5-1 ACU (minimal viable configuration)
- Bedrock token limits enforced (< 3000 tokens per request)
- Unused resources MUST be cleaned up (expired cache entries, old logs)
- Target: < $100/month for 10,000 analyses (per api-spec.md estimate)

**Rationale**: Hackathon budget constraints and production viability require cost-conscious design. Caching dramatically reduces Bedrock costs (most expensive component).

## Technical Constraints

### Required AWS Services
- **AI/ML**: Amazon Bedrock (Claude 3.5 Sonnet v2, Titan Embeddings V2) - MANDATORY
- **Compute**: AWS Lambda (Python 3.12 runtime) - MANDATORY
- **Orchestration**: AWS Step Functions (Express Workflows) - MANDATORY
- **Database**: Aurora PostgreSQL 16.4 Serverless v2 with pgvector extension - MANDATORY
- **API**: API Gateway REST API with API key authentication - MANDATORY
- **Monitoring**: CloudWatch Logs, CloudWatch Metrics, X-Ray - MANDATORY
- **IaC**: AWS CDK (Python) for infrastructure provisioning - RECOMMENDED

### Architecture Requirements
- Step Functions workflow MUST implement: Cache Check → Content Analyzer → Hybrid Matcher → Cache Saver → Response Formatter
- Database schema MUST include: learning_paths, content_cache, match_feedback, api_metrics tables
- Hybrid matching MUST combine: vector similarity (70%) + keyword overlap (30%)
- Vector search MUST use pgvector HNSW indexes with cosine distance
- Response format MUST include: top 3 matches with confidence scores, reasoning, metadata, optional new path suggestions

### Regional Constraints
- **Primary Region**: us-east-1 (AWS credentials profile: wpengine2)
- Bedrock models MUST be available in us-east-1
- All services MUST be deployed in us-east-1 for minimal latency

## Quality Gates

### Pre-Deployment Validation
**GATE 1: Constitution Compliance** (BLOCKING)
- [ ] All AWS Bedrock calls use approved models (Claude 3.5 Sonnet v2, Titan Embeddings V2)
- [ ] No external AI services integrated
- [ ] Serverless architecture verified (no EC2/containers)
- [ ] us-east-1 region confirmed for all resources
- [ ] wpengine2 AWS profile credentials configured

**GATE 2: Performance Validation** (BLOCKING)
- [ ] Cache hit response time < 500ms (P50)
- [ ] Cache miss response time < 5 seconds (P50)
- [ ] Database vector search < 100ms (measured)
- [ ] Step Functions execution < 30 seconds worst case

**GATE 3: Observability** (BLOCKING)
- [ ] CloudWatch Logs enabled for all Lambdas
- [ ] X-Ray tracing active and validated
- [ ] Custom metrics publishing successfully
- [ ] Error scenarios logged with actionable messages

**GATE 4: Hackathon Deliverables** (BLOCKING)
- [ ] Public GitHub repository with complete source code
- [ ] README with setup instructions (CDK deployment steps)
- [ ] Architecture diagram (Mermaid or PNG)
- [ ] 3-minute demo video recorded
- [ ] Deployed API endpoint URL available
- [ ] Example API requests/responses documented

### Testing Requirements
- **Contract Tests**: OPTIONAL (time-boxed hackathon scope)
- **Integration Tests**: RECOMMENDED for Step Functions workflow
- **Load Tests**: RECOMMENDED to validate performance targets
- **Manual Demo Test**: REQUIRED - full end-to-end user journey walkthrough

## Governance

### Amendment Process
1. Identify constitutional violation or missing principle
2. Document justification with specific use case and alternatives rejected
3. Propose amendment with version bump rationale (MAJOR/MINOR/PATCH)
4. Update dependent templates (plan, spec, tasks)
5. Record change in Sync Impact Report (HTML comment header)
6. Commit with message format: `docs: amend constitution to vX.Y.Z (description)`

### Versioning Policy
- **MAJOR**: Breaking changes (e.g., switching from Bedrock to SageMaker - NOT ALLOWED per Principle II)
- **MINOR**: New principles added (e.g., adding security scanning requirements)
- **PATCH**: Clarifications, typo fixes, non-semantic improvements

### Compliance Verification
- All pull requests MUST verify constitution compliance before merge
- Implementation plan MUST include "Constitution Check" section referencing applicable principles
- Task generation MUST align with architecture requirements (serverless Lambda functions only)
- Code reviews MUST flag deviations (e.g., adding external AI APIs, using EC2)

### Complexity Justification
If any principle must be violated:
1. Document in plan.md "Complexity Tracking" table
2. Explain why needed and what simpler alternative was rejected
3. Obtain explicit approval before proceeding
4. Consider constitution amendment if violation becomes recurring pattern

**Version**: 1.0.0 | **Ratified**: 2025-10-15 | **Last Amended**: 2025-10-15
