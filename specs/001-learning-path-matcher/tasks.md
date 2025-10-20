# Tasks: AI-Powered Learning Path Matcher

**Input**: Design documents from `/specs/001-learning-path-matcher/`
**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/api-endpoints.yaml, quickstart.md

**Tests**: Automated testing requested - includes unit, integration, and contract tests per user story.

**Organization**: Tasks grouped by user story to enable independent implementation and testing.

## Format: `[ID] [P?] [Story] Description`
- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (US1, US2, US3, US4, US5)
- Include exact file paths in descriptions

## Path Conventions
- Single serverless project: `lambdas/`, `shared/`, `database/`, `infrastructure/`, `tests/` at repository root

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Project initialization and basic structure

- [X] T001 Create project directory structure per plan.md (lambdas/, shared/, database/, infrastructure/, tests/, docs/, scripts/)
- [X] T002 Initialize Python project with requirements.txt (boto3==1.34.0, asyncpg==0.29.0, beautifulsoup4==4.12.3, requests==2.31.0)
- [X] T003 [P] Create .gitignore file excluding *.pyc, __pycache__/, .env, cdk.out/, node_modules/, venv/
- [X] T004 [P] Create pytest.ini with test discovery configuration for tests/ directory
- [X] T005 [P] Create README.md with project overview and link to quickstart.md
- [X] T006 [P] Install AWS CDK CLI globally (npm install -g aws-cdk) and verify installation

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core infrastructure that MUST be complete before ANY user story can be implemented

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [X] T007 Create database schema file database/schema.sql with pgvector extension, all 4 tables (learning_paths, content_cache, match_feedback, api_metrics), HNSW indexes, and hybrid_match_learning_paths() function
- [X] T008 Create database migration file database/migrations/001_initial_schema.sql (copy of schema.sql)
- [X] T009 [P] Implement shared database client in shared/services/database_service.py with asyncpg connection pooling (min_size=2, max_size=10)
- [X] T010 [P] Implement shared Bedrock client wrapper in shared/services/bedrock_service.py with retry logic (max_attempts=10, adaptive mode)
- [X] T011 [P] Implement shared logger utility in shared/utils/logging_utils.py for structured JSON logging with request_id correlation
- [X] T012 [P] Implement shared URL validator in shared/utils/validation_utils.py with regex pattern for HTTP/HTTPS validation
- [X] T013 [P] Create shared data models in shared/models/api_models.py and shared/models/internal_models.py (Pydantic models with validation)
- [X] T014 Create CDK app entry point infrastructure/app.py with LearningMatcherStack instantiation
- [X] T015 Create CDK stack infrastructure/stack.py with VPC (2 AZs, 1 NAT), Aurora Serverless v2 (0.5-1 ACU), all 5 Lambda functions, Step Functions Express workflow, API Gateway with API key
- [X] T016 Create cdk.json configuration file in infrastructure/ with app entry point and context settings
- [ ] T017 Build Lambda dependencies layer in layers/dependencies/python/ with all required packages (<20 MB target)
- [ ] T018 Bootstrap AWS CDK in us-east-1 region with wpengine2 profile (cdk bootstrap)

**Checkpoint**: Foundation ready - user story implementation can now begin in parallel

---

## Phase 3: User Story 1 - Content URL Analysis & Matching (Priority: P1) 🎯 MVP

**Goal**: Submit educational URL via API and receive top 3 learning path matches with confidence scores and reasoning within 5 seconds

**Independent Test**: POST to `/match` with Coursera ML URL, verify HTTP 200 with 3 matches (confidence >0.5), metadata (title/author/duration), and `cached: false`, all within 5s

### Tests for User Story 1

**NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [ ] T019 [P] [US1] Create contract test for POST /match endpoint in tests/contract/test_api_gateway.py (validate request/response schemas per OpenAPI spec)
- [ ] T020 [P] [US1] Create integration test for end-to-end workflow in tests/integration/test_end_to_end.py (submit URL → verify matches returned)
- [ ] T021 [P] [US1] Create unit test for content analyzer in tests/unit/test_content_analyzer.py (mock requests.get, verify metadata extraction)
- [ ] T022 [P] [US1] Create unit test for cache checker in tests/unit/test_cache_checker.py (mock asyncpg, verify cache hit/miss logic)

### Implementation for User Story 1

- [X] T023 [P] [US1] Implement API handler Lambda in lambdas/api_handler/handler.py (validate request, start Step Functions sync execution, return formatted response)
- [X] T024 [P] [US1] Create requirements.txt for api_handler in lambdas/api_handler/requirements.txt (boto3)
- [X] T025 [P] [US1] Implement cache checker Lambda in lambdas/cache_checker/handler.py (query content_cache by url_hash, check expiration, return cache_hit boolean + data)
- [X] T026 [P] [US1] Create requirements.txt for cache_checker in lambdas/cache_checker/requirements.txt (asyncpg)
- [X] T027 [US1] Implement content analyzer Lambda in lambdas/content_analyzer/handler.py (fetch URL with requests, parse HTML with BeautifulSoup, call Bedrock Claude for metadata enhancement, calculate extraction_confidence)
- [X] T028 [US1] Create requirements.txt for content_analyzer in lambdas/content_analyzer/requirements.txt (requests, beautifulsoup4, boto3)
- [ ] T029 [US1] Implement response formatter Lambda in lambdas/response_formatter/handler.py (format final API response with matches, metadata, cached flag, processing_time_ms) [SKIPPED - functionality merged into cache_saver]
- [ ] T030 [US1] Create requirements.txt for response_formatter in lambdas/response_formatter/requirements.txt (minimal, uses shared models) [SKIPPED - not needed]
- [X] T031 [US1] Define Step Functions workflow in infrastructure/stack.py (CheckCache → CacheDecision → AnalyzeContent → HybridMatch → SaveToCache, with cached result branch)
- [X] T032 [US1] Add X-Ray tracing to all Lambda functions in CDK stack (tracing=lambda_.Tracing.ACTIVE)
- [X] T033 [US1] Add CloudWatch Logs configuration to Step Functions in CDK stack (log_level=sfn.LogLevel.ALL)
- [X] T034 [US1] Grant necessary IAM permissions (Lambda → Aurora via VPC, Lambda → Bedrock, API Gateway → Step Functions)
- [ ] T035 [US1] Deploy CDK stack to us-east-1 with wpengine2 profile (cdk deploy --profile wpengine2)
- [ ] T036 [US1] Run database schema.sql on deployed Aurora cluster via psql to create all tables and indexes
- [ ] T037 [US1] Verify deployment: test POST /match with sample URL, confirm workflow executes and returns response

**Checkpoint**: At this point, User Story 1 should be fully functional - API accepts URLs and returns matches (though matches may be empty until learning paths seeded)

---

## Phase 4: User Story 4 - Hybrid Matching Algorithm (Priority: P1)

**Goal**: Implement vector similarity + keyword overlap + Claude reasoning for explainable, high-quality matches

**Independent Test**: Submit URL, verify response includes `match_factors` object with semantic_similarity, keyword_overlap, topic_coverage scores, plus detailed reasoning mentioning specific topics

### Tests for User Story 4

- [ ] T038 [P] [US4] Create unit test for hybrid matcher in tests/unit/test_hybrid_matcher.py (mock Bedrock, asyncpg, verify hybrid scoring logic)
- [ ] T039 [P] [US4] Create integration test for vector search in tests/integration/test_step_functions_workflow.py (seed test learning paths, verify HNSW index query <100ms)

### Implementation for User Story 4

- [X] T040 [P] [US4] Implement hybrid matcher Lambda in lambdas/hybrid_matcher/handler.py with: (1) generate_embedding() using Titan V2, (2) vector_search() calling hybrid_match_learning_paths() PostgreSQL function, (3) llm_reasoning() using Claude Sonnet 4.5 for top 3 refinement, (4) suggest_new_path() when all confidence <0.3
- [X] T041 [US4] Create requirements.txt for hybrid_matcher in lambdas/hybrid_matcher/requirements.txt (boto3, asyncpg)
- [X] T042 [US4] Verify hybrid_match_learning_paths() function in database/schema.sql calculates combined_score = 0.7 * vector_similarity + 0.3 * keyword_overlap
- [X] T043 [US4] Create seed script database/seed_data/seed_learning_paths.py to: (1) load 159 categories from ai-learning-categories-150.txt, (2) generate Titan V2 embeddings for each, (3) insert into learning_paths table with keywords array
- [ ] T044 [US4] Run seed script to populate learning_paths table with all 159 categories and embeddings (takes ~5-7 min)
- [ ] T045 [US4] Verify HNSW index creation on learning_paths.embedding column (m=16, ef_construction=256)
- [ ] T046 [US4] Test hybrid matching end-to-end: submit Coursera ML URL, verify top 3 matches with confidence >0.5 and specific reasoning

**Checkpoint**: At this point, User Stories 1 AND 4 work together - API returns intelligent matches with detailed reasoning

---

## Phase 5: User Story 2 - Performance Optimization & Caching (Priority: P2)

**Goal**: Achieve <5s cache miss, <500ms cache hit response times through 30-day PostgreSQL caching

**Independent Test**: Submit 10 unique URLs, measure P50 <5s, resubmit same URLs, measure P50 <500ms with `cached: true`

### Tests for User Story 2

- [ ] T047 [P] [US2] Create performance test in tests/integration/test_performance.py (submit 100 URLs, measure P50 response times for cache miss vs hit)

### Implementation for User Story 2

- [X] T048 [P] [US2] Implement cache saver Lambda in lambdas/cache_saver/handler.py (insert/update content_cache with url_hash, metadata, embedding, matches, suggested_new_path, cache_expires_at = NOW() + 30 days, processing_time_ms)
- [X] T049 [US2] Create requirements.txt for cache_saver in lambdas/cache_saver/requirements.txt (asyncpg)
- [ ] T050 [US2] Add cache_expires_at index to content_cache table (CREATE INDEX idx_cache_expires ON content_cache(cache_expires_at) WHERE cache_expires_at > NOW())
- [ ] T051 [US2] Implement force_refresh parameter handling in api_handler Lambda (bypass cache when force_refresh=true)
- [ ] T052 [US2] Add cache hit/miss logging to CloudWatch in cache_checker Lambda (structured JSON with cache_hit boolean)
- [ ] T053 [US2] Create CloudWatch dashboard monitoring cache hit rate, P50 response times, and Bedrock API call frequency
- [ ] T054 [US2] Test caching: submit URL twice, verify second request returns cached=true and processing_time_ms <500ms

**Checkpoint**: At this point, caching delivers <500ms cache hits and dramatically reduces Bedrock costs

---

## Phase 6: User Story 3 - Observability & Monitoring (Priority: P3)

**Goal**: Comprehensive logging, tracing, and metrics for debugging and cost analysis

**Independent Test**: Execute workflow, verify CloudWatch Logs contain structured JSON for all Lambdas, X-Ray shows complete trace with latency breakdowns, api_metrics table has complete telemetry record

### Tests for User Story 3

- [ ] T055 [P] [US3] Create observability test in tests/integration/test_observability.py (submit request, query CloudWatch Logs API for structured JSON, query X-Ray API for trace, query api_metrics table)

### Implementation for User Story 3

- [ ] T056 [P] [US3] Implement api_metrics logging in api_handler Lambda (insert record with request_id, endpoint, processing_time_ms, cache_hit, model_tokens_used, error_occurred)
- [ ] T057 [P] [US3] Add AWS Powertools Logger to all Lambda functions for automatic structured JSON logging with request_id correlation
- [ ] T058 [P] [US3] Add AWS Powertools Tracer to all Lambda functions for automatic X-Ray subsegment creation (@tracer.capture_method decorators)
- [ ] T059 [P] [US3] Implement CloudWatch custom metrics publishing in cache_checker Lambda (cache hit rate metric)
- [ ] T060 [P] [US3] Implement Bedrock token usage tracking in hybrid_matcher Lambda (parse response, log model_tokens_used)
- [ ] T061 [US3] Create CloudWatch Logs Insights queries in docs/cloudwatch-queries.md for: (1) P50 response times, (2) error rates by Lambda, (3) Bedrock API throttling events
- [ ] T062 [US3] Test observability: submit request, verify all telemetry collected (logs, traces, metrics, database record)

**Checkpoint**: At this point, full observability enables debugging and performance optimization

---

## Phase 7: User Story 5 - Demo & Documentation (Priority: P2)

**Goal**: Comprehensive documentation and demo script for hackathon judges

**Independent Test**: Fresh AWS account user follows README, deploys successfully, runs demo script, all examples work

### Tests for User Story 5

- [ ] T063 [P] [US5] Create demo validation test in tests/integration/test_demo_script.py (run all demo.py examples, verify all return HTTP 200)

### Implementation for User Story 5

- [ ] T064 [P] [US5] Create architecture diagram in docs/architecture.md (Mermaid diagram showing API Gateway → Lambda → Step Functions → Aurora + Bedrock workflow)
- [ ] T065 [P] [US5] Create API documentation in docs/api-documentation.md (OpenAPI spec summary, example requests/responses for /match, /feedback, /health endpoints)
- [ ] T066 [P] [US5] Create demo script walkthrough in docs/demo-script.md (3-minute demo outline: deploy → seed → test cache miss → test cache hit → test low confidence/new path suggestion)
- [X] T067 [US5] Implement demo Python script in scripts/demo.py with 5 example scenarios: (1) cache miss with high confidence, (2) cache hit, (3) force_refresh, (4) low confidence with new path suggestion, (5) invalid URL error handling
- [X] T068 [US5] Create deployment script in scripts/deploy.sh (cdk bootstrap → cdk deploy → run schema.sql → run seed script → output API endpoint and key)
- [X] T069 [US5] Create cleanup script in scripts/cleanup.sh (cdk destroy → delete S3 CDK assets)
- [ ] T070 [US5] Update README.md with: (1) prerequisites, (2) quick start steps, (3) deployment instructions, (4) demo script usage, (5) architecture overview, (6) cost estimates, (7) troubleshooting
- [X] T071 [US5] Create migration script database/seed_data/migrate_urls.py to import 1000 validated URLs from us-west-2 RDS instance
- [ ] T072 [US5] Test deployment from scratch: follow README on clean AWS account, verify all steps succeed

**Checkpoint**: At this point, project is fully documented and demo-ready for hackathon submission

---

## Phase 8: Polish & Cross-Cutting Concerns

**Purpose**: Final improvements affecting multiple user stories

- [ ] T073 [P] Add input validation to all Lambda functions (URL format, parameter types, required fields)
- [ ] T074 [P] Implement error handling in all Lambda functions (try/except blocks, structured error responses)
- [ ] T075 [P] Add retry logic to Bedrock API calls (exponential backoff for throttling)
- [ ] T076 [P] Optimize Lambda memory sizing based on CloudWatch metrics (cache_checker: 512MB, content_analyzer: 1024MB, hybrid_matcher: 2048MB, others: 512MB)
- [ ] T077 [P] Add API Gateway throttling (100 req/s rate limit, 200 burst limit)
- [ ] T078 [P] Create /health endpoint Lambda for API status checks (return {status: "healthy", version: "1.0.0", region: "us-east-1"})
- [ ] T079 [P] Create /feedback endpoint Lambda for match quality feedback (insert into match_feedback table)
- [ ] T080 [P] Run all unit tests (pytest tests/unit/ -v --cov=lambdas --cov=shared)
- [ ] T081 [P] Run all integration tests (pytest tests/integration/ -v)
- [ ] T082 [P] Run all contract tests (pytest tests/contract/ -v)
- [ ] T083 Perform security review: verify IAM least privilege, no hardcoded credentials, encryption at rest/in transit enabled
- [ ] T084 Run cost analysis: verify actual costs <$100/month for 10K requests with 60% cache hit rate
- [ ] T085 Validate quickstart.md by following all steps end-to-end

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies - can start immediately
- **Foundational (Phase 2)**: Depends on Setup completion - BLOCKS all user stories
- **User Stories (Phase 3-7)**: All depend on Foundational phase completion
  - User Story 1 (P1): Can start after Foundational - No dependencies on other stories
  - User Story 4 (P1): Can start after Foundational - Integrates with US1 (hybrid_matcher plugs into Step Functions)
  - User Story 2 (P2): Can start after Foundational - Enhances US1 with caching (cache_saver Lambda)
  - User Story 3 (P3): Can start after Foundational - Adds observability to US1/US4/US2
  - User Story 5 (P2): Can start after US1/US4 complete - Documents working system
- **Polish (Phase 8)**: Depends on all desired user stories being complete

### User Story Dependencies

- **User Story 1 (P1)**: Independent - Delivers basic URL analysis and matching (may return empty matches until US4 seeded)
- **User Story 4 (P1)**: Integrates with US1 - Adds intelligent matching algorithm (hybrid_matcher Lambda called by Step Functions)
- **User Story 2 (P2)**: Enhances US1 - Adds caching for performance (cache_saver Lambda in workflow)
- **User Story 3 (P3)**: Enhances all - Adds observability across US1/US4/US2
- **User Story 5 (P2)**: Documents US1/US4/US2 - Requires working system to demonstrate

### Critical Path (MVP = US1 + US4)

1. Complete Phase 1: Setup (6 tasks)
2. Complete Phase 2: Foundational (12 tasks) - BLOCKS everything
3. Complete Phase 3: User Story 1 (19 tasks) - Basic workflow operational
4. Complete Phase 4: User Story 4 (9 tasks) - Intelligent matching operational
5. **MVP COMPLETE** - System can analyze URLs and return intelligent matches

After MVP, add:
- Phase 5: User Story 2 (7 tasks) - Performance optimization
- Phase 7: User Story 5 (9 tasks) - Demo & documentation
- Phase 6: User Story 3 (7 tasks) - Enhanced observability
- Phase 8: Polish (13 tasks) - Production readiness

### Within Each User Story

- Tests MUST be written and FAIL before implementation (TDD)
- Models and utilities before services
- Services before Lambda functions
- Lambda functions before CDK stack updates
- Deploy and verify after each story

### Parallel Opportunities

- All Setup tasks marked [P] can run in parallel (T003, T004, T005, T006)
- All Foundational tasks marked [P] can run in parallel (T009, T010, T011, T012, T013)
- Once Foundational completes, multiple user stories can be worked in parallel by different team members:
  - Developer A: User Story 1 (API + workflow)
  - Developer B: User Story 4 (Hybrid matching)
  - Developer C: User Story 2 (Caching) - starts after US1 basics in place
- All tests for a user story marked [P] can run in parallel
- All Lambda implementations within a story marked [P] can run in parallel (different files)

---

## Parallel Example: User Story 1

```bash
# Write all tests in parallel:
Task: "Create contract test for POST /match endpoint in tests/contract/test_api_gateway.py"
Task: "Create integration test for end-to-end workflow in tests/integration/test_end_to_end.py"
Task: "Create unit test for content analyzer in tests/unit/test_content_analyzer.py"
Task: "Create unit test for cache checker in tests/unit/test_cache_checker.py"

# Implement all Lambda functions in parallel:
Task: "Implement API handler Lambda in lambdas/api_handler/handler.py"
Task: "Implement cache checker Lambda in lambdas/cache_checker/handler.py"
Task: "Implement response formatter Lambda in lambdas/response_formatter/handler.py"

# Then sequentially: content_analyzer depends on seeing test failures
```

---

## Parallel Example: User Story 4

```bash
# Write tests in parallel:
Task: "Create unit test for hybrid matcher in tests/unit/test_hybrid_matcher.py"
Task: "Create integration test for vector search in tests/integration/test_step_functions_workflow.py"

# Then implement hybrid_matcher (sequential - complex logic)
# Then run seed script (sequential - database operation)
# Then test end-to-end (sequential - verification)
```

---

## Implementation Strategy

### MVP First (User Stories 1 + 4 Only)

1. Complete Phase 1: Setup (6 tasks, ~1 hour)
2. Complete Phase 2: Foundational (12 tasks, ~4-6 hours) - CRITICAL BLOCKER
3. Complete Phase 3: User Story 1 (19 tasks, ~6-8 hours)
4. Complete Phase 4: User Story 4 (9 tasks, ~4-6 hours)
5. **STOP and VALIDATE**: Test MVP end-to-end
6. **MVP READY**: System analyzes URLs and returns intelligent matches

**Estimated MVP Time**: 16-22 hours of focused development

### Incremental Delivery (Recommended)

1. Complete Setup + Foundational → Foundation ready (~5-7 hours)
2. Add User Story 1 → Test independently → Basic API works (~6-8 hours)
3. Add User Story 4 → Test independently → Intelligent matches work (~4-6 hours)
4. **Deploy MVP to production** → Demo to stakeholders
5. Add User Story 2 → Test independently → Performance optimized (~3-4 hours)
6. Add User Story 5 → Test independently → Documentation complete (~4-5 hours)
7. Add User Story 3 → Test independently → Full observability (~3-4 hours)
8. Polish phase → Production ready (~4-5 hours)

**Total Estimated Time**: 30-40 hours for complete system

### Parallel Team Strategy

With 3 developers:

1. **All**: Complete Setup + Foundational together (~5-7 hours)
2. **Once Foundational is done**:
   - **Developer A**: User Story 1 (API workflow)
   - **Developer B**: User Story 4 (Hybrid matching)
   - **Developer C**: User Story 2 (Caching infrastructure)
3. **Merge and integrate**: Combine all three user stories (~2-3 hours)
4. **Developer A**: User Story 5 (Documentation)
5. **Developer B**: User Story 3 (Observability)
6. **Developer C**: Polish phase
7. **All**: Final testing and deployment

**Parallel Team Time**: 20-25 hours to complete system

---

## Notes

- [P] tasks = different files, no dependencies, can run in parallel
- [Story] label maps task to specific user story for traceability
- Each user story should be independently completable and testable
- Tests written BEFORE implementation (TDD approach)
- Commit after each task or logical group
- Stop at any checkpoint to validate story independently
- MVP = US1 + US4 (basic workflow + intelligent matching)
- Full system = All 5 user stories + Polish phase
- Estimated total: **85 tasks** across 8 phases
- Critical path: Setup (6) → Foundational (12) → US1 (19) → US4 (9) = 46 tasks for MVP
- Avoid: vague tasks, same file conflicts, cross-story dependencies that break independence

**Total Task Count**: 85 tasks
- Phase 1 (Setup): 6 tasks
- Phase 2 (Foundational): 12 tasks (CRITICAL - blocks all stories)
- Phase 3 (User Story 1 - P1): 19 tasks
- Phase 4 (User Story 4 - P1): 9 tasks
- Phase 5 (User Story 2 - P2): 7 tasks
- Phase 6 (User Story 3 - P3): 7 tasks
- Phase 7 (User Story 5 - P2): 9 tasks
- Phase 8 (Polish): 13 tasks

**Parallel Opportunities**: 47 tasks marked [P] can run in parallel (within phase constraints)

**MVP Scope**: 46 tasks (Phases 1, 2, 3, 4) = Basic URL analysis with intelligent hybrid matching

**Recommended First Sprint**: Complete MVP (46 tasks) to have working demo for hackathon judges
