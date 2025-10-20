# Feature Specification: AI-Powered Learning Path Matcher

**Feature Branch**: `001-learning-path-matcher`
**Created**: 2025-10-15
**Status**: Draft
**Input**: AWS AI Agent Global Hackathon - Autonomous AI agent for matching educational content to learning paths

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Content URL Analysis & Matching (Priority: P1) 🎯 MVP

A learning platform administrator submits a course URL and receives intelligent learning path recommendations with confidence scores and reasoning.

**Why this priority**: Core functionality - demonstrates autonomous AI agent capabilities with hybrid reasoning (embeddings + LLM). Delivers immediate value and is independently demonstrable for hackathon judging.

**Independent Test**: Submit a single educational URL via API, verify response contains top 3 learning path matches with confidence scores (0-1), detailed reasoning, and metadata extraction - all within 5 seconds.

**Acceptance Scenarios**:

1. **Given** a valid educational URL (e.g., Coursera ML course), **When** submitted to `/match` endpoint with API key, **Then** returns HTTP 200 with top 3 learning path matches, each with confidence score >0.5, specific reasoning mentioning course topics, and extracted metadata (title, author, duration)

2. **Given** the same URL submitted twice within 30 days, **When** requesting match analysis, **Then** returns cached result within 500ms with `cached: true` flag and original processing time

3. **Given** a URL for obscure content not matching existing learning paths well (all confidence <0.3), **When** analysis completes, **Then** includes `suggested_new_path` with proposed category name, reasoning, and extracted topics

**Edge Cases**:
- Invalid URL format → HTTP 400 with clear error message
- URL timeout (>10s to fetch) → Fallback to URL domain analysis with lower confidence
- Content extraction fails → Minimal metadata (domain name only) with confidence <0.5

---

### User Story 2 - Performance Optimization & Caching (Priority: P2)

System maintains sub-5-second response times for cache misses and sub-500ms for cache hits through intelligent 30-day caching strategy.

**Why this priority**: Performance is critical for user experience and hackathon demo quality. Caching also dramatically reduces Bedrock costs (primary expense).

**Independent Test**: Submit 100 unique URLs, measure P50 response time <5s, then resubmit same URLs and verify P50 <500ms with cache hits.

**Acceptance Scenarios**:

1. **Given** a cache miss (new URL), **When** analysis runs, **Then** completes within 5 seconds (P50), stores result in PostgreSQL with 30-day TTL, and logs processing time to `api_metrics` table

2. **Given** a cached URL with valid TTL, **When** requesting analysis, **Then** returns within 500ms from PostgreSQL without calling Bedrock APIs

3. **Given** `force_refresh: true` parameter, **When** requesting cached URL, **Then** bypasses cache, re-analyzes content, updates cache entry with new expiration

**Edge Cases**:
- Expired cache (>30 days) → Treat as cache miss, re-analyze
- Database connection failure → Return error, do not proceed without cache check

---

### User Story 3 - Observability & Monitoring (Priority: P3)

System provides comprehensive logging, tracing, and metrics for debugging, performance optimization, and cost analysis.

**Why this priority**: Essential for production readiness and troubleshooting serverless workflows. Required for demonstrating technical execution quality to judges.

**Independent Test**: Execute full workflow, verify CloudWatch Logs contain structured JSON for all Lambda functions, X-Ray shows complete trace, and custom metrics published (cache hit rate, Bedrock token usage).

**Acceptance Scenarios**:

1. **Given** any API request, **When** workflow executes, **Then** X-Ray trace shows all Step Functions states, Lambda invocations, and Bedrock API calls with latency breakdowns

2. **Given** Lambda execution, **When** processing occurs, **Then** CloudWatch Logs contain structured JSON with request_id, timestamp, processing stage, and any errors with actionable messages

3. **Given** completed request, **When** recorded to `api_metrics` table, **Then** includes: request_id, endpoint, processing_time_ms, cache_hit boolean, model_tokens_used, error_occurred flag

**Edge Cases**:
- Bedrock throttling → Logged as error with retry attempt count
- Database slow query (>100ms) → Warning logged with query details

---

### User Story 4 - Hybrid Matching Algorithm (Priority: P1)

System combines vector similarity (70%) and keyword overlap (30%) using pgvector, then refines with Claude 3.5 Sonnet reasoning for explainable results.

**Why this priority**: Core differentiator - demonstrates sophisticated AI agent reasoning. Hybrid approach balances semantic understanding with keyword precision.

**Independent Test**: Submit URL, verify response includes `match_factors` with semantic_similarity, keyword_overlap, and topic_coverage scores, plus human-readable reasoning.

**Acceptance Scenarios**:

1. **Given** extracted content metadata, **When** generating embedding with Titan V2, **Then** produces 1024-dimensional vector normalized for cosine similarity

2. **Given** content embedding and keywords, **When** querying PostgreSQL with `hybrid_match_learning_paths()`, **Then** returns top 10 candidates with vector_similarity and keyword_overlap scores within 100ms using HNSW index

3. **Given** top 10 candidates, **When** Claude 3.5 Sonnet analyzes matches, **Then** returns refined top 3 with confidence scores, specific reasoning citing actual topics, and breakdown of match_factors

**Edge Cases**:
- No learning paths in database → Return empty matches, suggest new path
- Bedrock API failure → Fallback to vector similarity scores only, flag in response

---

### User Story 5 - Demo & Documentation (Priority: P2)

Comprehensive documentation, demo script, and example requests enable judges to understand and test the system independently.

**Why this priority**: Hackathon submission requirement. Clear documentation and demo quality directly impact judging scores (10% Demo Presentation).

**Independent Test**: Follow README setup instructions from scratch, deploy to AWS, run demo script, verify all example requests succeed.

**Acceptance Scenarios**:

1. **Given** fresh AWS account with Bedrock enabled, **When** following README deployment steps, **Then** CDK stack deploys successfully, database schema created, 159 learning paths seeded with embeddings

2. **Given** deployed API endpoint, **When** running demo script examples, **Then** all curl/Python requests return valid responses showcasing cache hit/miss, high/low confidence matches, new path suggestions

3. **Given** docs/ folder, **When** reviewing architecture diagram, **Then** clearly shows Step Functions workflow, Bedrock integration, PostgreSQL caching, and API Gateway flow

**Edge Cases**:
- CDK deployment fails → Rollback instructions provided
- API key not configured → Clear error message in demo script

---

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST accept HTTP POST requests to `/match` endpoint with URL and optional parameters (force_refresh, include_reasoning)
- **FR-002**: System MUST validate URL format and return HTTP 400 for invalid URLs
- **FR-003**: System MUST extract metadata from educational content URLs (title, description, author, duration, keywords, topics)
- **FR-004**: System MUST generate 1024-dimensional embeddings using Titan Embeddings V2 for content and learning paths
- **FR-005**: System MUST perform hybrid matching combining vector similarity (70%) and keyword overlap (30%)
- **FR-006**: System MUST use Claude 3.5 Sonnet (anthropic.claude-sonnet-4-5-20250929-v1:0) for reasoning and match refinement
- **FR-007**: System MUST return top 3 learning path matches with confidence scores (0-1 scale)
- **FR-008**: System MUST provide detailed reasoning for each match citing specific topics and concepts
- **FR-009**: System MUST suggest new learning path categories when no good matches found (all confidence <0.3)
- **FR-010**: System MUST cache analysis results for 30 days in PostgreSQL with URL hash indexing
- **FR-011**: System MUST check cache before processing and return cached results when valid
- **FR-012**: System MUST support force_refresh parameter to bypass cache
- **FR-013**: System MUST record all API requests to api_metrics table with telemetry data
- **FR-014**: System MUST enable X-Ray tracing for all Lambda functions and Step Functions
- **FR-015**: System MUST log structured JSON to CloudWatch with request_id correlation

### Key Entities

- **LearningPath**: Represents a category for educational content (name, description, keywords, 1024-dim embedding, metadata JSONB)
- **ContentCache**: Stores analyzed URL results (url, url_hash, metadata JSONB, embedding, matches JSONB, suggested_new_path JSONB, expiration timestamp, processing time)
- **MatchFeedback**: Captures user feedback for continuous improvement (request_id, url, learning_path, confidence_score, was_helpful boolean, user_rating 1-5)
- **APIMetrics**: Records request telemetry (request_id, endpoint, processing_time_ms, cache_hit boolean, model_tokens_used, error_occurred)

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: P50 response time <5 seconds for cache misses, <500ms for cache hits (measured via CloudWatch metrics)
- **SC-002**: Vector similarity search completes in <100ms using pgvector HNSW indexes (measured via database query logs)
- **SC-003**: Cache hit rate >60% after initial seeding with 1000 URLs (measured via api_metrics table)
- **SC-004**: System costs <$100/month for 10,000 analyses (measured via AWS Cost Explorer)
- **SC-005**: All 159 learning path categories seeded with embeddings during initial deployment (verified via database count)
- **SC-006**: Zero Bedrock API calls for cached requests (verified via X-Ray traces)
- **SC-007**: Demo video showcases end-to-end workflow in <3 minutes (hackathon requirement)
- **SC-008**: README deployment instructions executable by judges without prior AWS expertise (validated via test deployment)
- **SC-009**: 100% of API requests logged with complete telemetry to api_metrics table (verified via database audit)
- **SC-010**: Match reasoning contains specific topics/concepts from content, not generic descriptions (validated via manual review of 10 sample responses)
