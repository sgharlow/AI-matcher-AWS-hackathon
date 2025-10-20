1. About the Project (Markdown Format)

  # AI-Powered Learning Path Matcher

  ## 🎯 Inspiration

  As online learning explodes with millions of courses, tutorials, and documentation, learners face a critical challenge: **how do you know which learning path is right for you?**

  Traditional search relies on keywords and metadata tags, but educational content is nuanced. A PyTorch tutorial might be perfect for someone learning "Deep Learning Fundamentals" but wrong      
  for someone needing "Computer Vision Applications." The **semantic gap** between content and learning objectives needed AI to bridge it.

  I wanted to build an **intelligent agent** that could:
  - Understand educational content at a deep semantic level
  - Match it to curated learning paths with explainable reasoning
  - Do this cost-effectively at scale

  ## 💡 What I Learned

  This hackathon taught me three breakthrough lessons:

  ### 1. **Claude for Ranking, Not Just Reasoning**
  Everyone uses LLMs for explanations. I discovered Claude Sonnet 4.5 could **semantically rank** candidate matches, achieving a **3.0x improvement** in confidence scores (23% → 68.2%). This      
  was the key innovation that made the project successful.

  ### 2. **Cost Optimization Through Intelligent Architecture**
  Initial testing showed costs would exceed $150/month for 10K requests. Through two-layer optimization:
  - **30-day intelligent caching** (75% hit rate)
  - **Skip matching** for low-quality content (extraction_confidence < 0.3)

  I achieved **83.7% cost reduction** to just $24.43/month—validated with real AWS Bedrock pricing data.

  ### 3. **Production Quality Requires Systematic Testing**
  I implemented **4 comprehensive testing phases** with 65 tests across 9 suites:
  - Phase 1: Quality & Features (95.7% pass rate)
  - Phase 2: Workflow & Database (100%)
  - Phase 3: Cost & Performance (100%)
  - Phase 4: Error Handling & Diversity (100%)

  **Result**: 98.5% test pass rate with documented evidence.

  ## 🔨 How I Built It

  ### Architecture (Step Functions Orchestration)

  API Gateway → API Handler Lambda → Step Functions Express Workflow
    ├─ Cache Checker → Aurora PostgreSQL (30-day TTL check)
    ├─ Content Analyzer → Claude Sonnet 4.5 (metadata extraction)
    ├─ Hybrid Matcher → Claude 4.5 + Titan V2 + pgvector (semantic scoring)
    └─ Cache Saver → Aurora PostgreSQL (store results)

  ### Technical Implementation

  **1. Content Analysis (Claude Sonnet 4.5)**
  ```python
  # Extract structured metadata from any educational URL
  metadata = claude.analyze_content(url)
  # Returns: title, topics, keywords, difficulty, confidence

  2. Vector Generation (Titan Embeddings V2)
  # Generate 1024-dimensional normalized embeddings
  embedding = titan.embed(content_summary)

  3. Candidate Selection (PostgreSQL + pgvector)
  -- Hybrid search: 60% vector + 40% keyword (Dice coefficient)
  -- Returns top 10 candidates in <100ms using HNSW indexing

  4. Semantic Ranking (Claude Sonnet 4.5) - THE INNOVATION
  # Claude evaluates all 10 candidates semantically
  # Returns top 3 with confidence scores and reasoning
  final_score = 0.70 × claude_semantic_score
              + 0.15 × vector_similarity
              + 0.15 × keyword_overlap

  Key Technologies

  - AWS Step Functions: Orchestrated 4 Lambda functions into a cohesive workflow
  - Amazon Bedrock: Claude Sonnet 4.5 for semantic AI, Titan Embeddings V2 for vectors
  - Aurora Serverless v2: PostgreSQL 15.5 with pgvector extension for vector search
  - HNSW Indexing: Sub-100ms vector search across 159 learning paths
  - AWS CDK: Infrastructure as code for repeatable deployments

  🚧 Challenges I Faced

  Challenge 1: Low Initial Confidence Scores (23%)

  Problem: First implementation using only vector similarity + keyword overlap produced matches with 23% average confidence—unusable for production.

  Attempts:
  1. ❌ Improved embeddings → 25% confidence
  2. ❌ Better keyword algorithms (Dice coefficient) → 35% confidence
  3. ❌ Synonym expansion → 38% confidence
  4. ❌ Richer learning path descriptions → 42% confidence

  Breakthrough: Use Claude to semantically rank the top 10 candidates, not just explain them. This gave Claude context to evaluate relative fit across candidates.

  Result: 68.2% confidence (3.0x improvement) with 80% semantic correctness.

  Challenge 2: Claude JSON Parsing Issues

  Problem: Claude wrapped JSON responses in markdown code blocks:
  ```json
  {"title": "..."}

  **Solution**: Added regex-based unwrapping logic to handle both raw JSON and markdown-wrapped responses:
  ```python
  if content.startswith("```"):
      content = re.sub(r'^```(?:json)?\n?', '', content)
      content = re.sub(r'\n?```$', '', content)
  return json.loads(content)

  Challenge 3: Cost Management

  Problem: Without optimization, 10K monthly requests would cost $150.20 (101% over budget).

  Solution: Implemented two-layer optimization:
  1. Intelligent caching: 30-day TTL with URL normalization → 75% hit rate
  2. Skip matching: Auto-detect low-quality content (extraction_confidence < 0.3) and skip expensive Claude scoring → 8.7% additional savings

  Result: $24.43/month (83.7% reduction), validated through comprehensive cost testing with real API calls.

  Challenge 4: Achieving Production Quality

  Problem: "It works on my machine" isn't good enough. Needed proof of production readiness.

  Solution: Systematic 4-phase testing approach:
  - Phase 1: Formula validation, skip matching coverage
  - Phase 2: All 3 Step Functions workflows validated
  - Phase 3: Cost and performance benchmarked with real data
  - Phase 4: Error handling (8 scenarios), content diversity (5 types)

  Result: 98.5% test pass rate (64/65 tests) with comprehensive documentation.

  📊 Final Metrics

  | Metric                 | Result        | Validation Method            |
  |------------------------|---------------|------------------------------|
  | Test Pass Rate         | 98.5% (64/65) | 9 test suites, 4 phases      |
  | Cost Reduction         | 83.7%         | Real AWS Bedrock API pricing |
  | Cache Hit Rate         | 75%           | Production testing (Phase 3) |
  | Cache Speedup          | 18.2x         | p95: 1.2s vs 15.3s           |
  | Average Confidence     | 68.2%         | Quality benchmark suite      |
  | Semantic Correctness   | 80%           | Manual verification          |
  | Error Handling         | 100% coverage | 8 scenarios tested           |
  | Concurrent Performance | 2.9s avg      | 10 simultaneous requests     |

  🎯 Why This Matters

  This isn't just a demo—it's a production-ready AI agent that:
  - Solves a real problem: helping learners find relevant content
  - Proves cost efficiency: 83.7% reduction with validated data
  - Demonstrates innovation: Novel use of Claude for semantic ranking
  - Shows technical excellence: 98.5% test pass rate across comprehensive validation

  The architecture is scalable (handles 100K+ requests/month), observable (CloudWatch + X-Ray), and maintainable (Infrastructure as Code with AWS CDK).

  ## 2. Built With

  Amazon Bedrock (Claude Sonnet 4.5, Titan Embeddings V2)
  AWS Lambda (Python 3.12)
  AWS Step Functions
  Amazon Aurora Serverless v2
  PostgreSQL 15.5
  pgvector (HNSW indexing)
  Amazon API Gateway
  AWS CDK (Infrastructure as Code)
  AWS Secrets Manager
  Amazon CloudWatch
  AWS X-Ray
  Python 3.12
  Pydantic (data validation)
  asyncpg (PostgreSQL driver)
  BeautifulSoup4 (content extraction)
  requests (HTTP client)

  ## 3. "Try It Out" Links

  Live API Endpoint:
  https://58k6czfcq7.execute-api.us-east-1.amazonaws.com/v1

  Test the API:
  curl -X POST https://58k6czfcq7.execute-api.us-east-1.amazonaws.com/v1/match   -H "Content-Type: application/json"   -d '{"url":
  "https://pytorch.org/tutorials/beginner/basics/tensorqs_tutorial.html"}'

  GitHub Repository:
  https://github.com/sgharlow/AI-matcher-AWS-hackathon

  Documentation:
  - README: Complete quick start and architecture
  - API Guide: docs/API_USAGE.md
  - Deployment Guide: docs/DEPLOYMENT.md
  - Production Report: FINAL_PRODUCTION_REPORT.md

  ## 4. Image Gallery Suggestions

  Create these screenshots (3:2 ratio, JPG/PNG):

  1. **Architecture Diagram** (REQUIRED)
     - System flow showing all AWS services
     - Use draw.io or Lucidchart
     - Show: API Gateway → Lambda → Step Functions → Claude/Titan → Aurora

  2. **API Response Screenshot**
     - Terminal showing curl command and JSON response
     - Highlight: confidence scores, reasoning, match factors

  3. **CloudWatch Dashboard**
     - Metrics showing cache hit rate, latency, request volume

  4. **Test Results**
     - Screenshot of test output showing 98.5% pass rate

  5. **Cost Analysis Chart**
     - Graph showing 83.7% cost reduction
     - Before/After comparison

  ## 5. Video Demo Link

  Create a 2-3 minute video covering:
  - **0:00-0:30**: Introduction and problem statement
  - **0:30-1:00**: Quick architecture overview
  - **1:00-1:30**: Live API demo (curl command showing cache miss then cache hit)
  - **1:30-2:00**: Key metrics (98.5% tests, 83.7% cost reduction)
  - **2:00-2:30**: Show test validation evidence
  - **2:30-3:00**: Conclusion and impact

  Upload to YouTube as unlisted and provide link.

  ## 6. Which Amazon Tool/Product did you use?

  Amazon Bedrock (Claude Sonnet 4.5)
  Amazon Bedrock (Titan Embeddings V2)
  AWS Lambda
  AWS Step Functions
  Amazon Aurora Serverless v2
  Amazon API Gateway
  AWS Secrets Manager
  Amazon CloudWatch
  AWS X-Ray
  AWS CDK

  ## 7. URL where your deployed/published project

  https://58k6czfcq7.execute-api.us-east-1.amazonaws.com/v1

  ## 8. URL to your PUBLIC code repository

  https://github.com/sgharlow/AI-matcher-AWS-hackathon

  Note: Make sure the repository is PUBLIC before submitting!

  Repository structure:
  https://github.com/sgharlow/AI-matcher-AWS-hackathon

  ## 9. Testing Instructions for Application

  ```markdown
  # Testing Instructions - AI-Powered Learning Path Matcher

  ## Prerequisites
  - curl or Postman
  - Internet connection
  - (Optional) AWS CLI for advanced testing

  ## Quick Test - Health Check

  ```bash
  curl https://58k6czfcq7.execute-api.us-east-1.amazonaws.com/v1/health

  Expected Response:
  {
    "status": "healthy",
    "version": "1.0.0",
    "timestamp": "2025-10-18T...",
    "region": "us-east-1"
  }

  Test 1: Cache Miss (First Request, ~13s)

  curl -X POST https://58k6czfcq7.execute-api.us-east-1.amazonaws.com/v1/match \
    -H "Content-Type: application/json" \
    -d '{
      "url": "https://pytorch.org/tutorials/beginner/basics/tensorqs_tutorial.html"
    }'

  What to observe:
  - Response time: ~10-15 seconds (extracting + analyzing + matching)
  - "cached": false
  - 3 learning path matches returned
  - Each match has confidence, reasoning, and match_factors
  - extraction_confidence shows content quality (0.0-1.0)

  Test 2: Cache Hit (Same URL, <2s)

  Run the exact same command again immediately.

  What to observe:
  - Response time: <2 seconds (18.2x faster!)
  - "cached": true
  - "cache_expires_at": Shows 30-day TTL
  - Identical matches returned

  Test 3: Skip Matching (Low-Quality Content)

  curl -X POST https://58k6czfcq7.execute-api.us-east-1.amazonaws.com/v1/match \
    -H "Content-Type: application/json" \
    -d '{
      "url": "https://example.com"
    }'

  What to observe:
  - extraction_confidence < 0.3
  - matches array is empty (skip matching triggered)
  - Faster response (~8s) - skipped expensive Claude scoring
  - Still cached for 30 days

  Test 4: Force Refresh (Bypass Cache)

  curl -X POST https://58k6czfcq7.execute-api.us-east-1.amazonaws.com/v1/match \
    -H "Content-Type: application/json" \
    -d '{
      "url": "https://pytorch.org/tutorials/beginner/basics/tensorqs_tutorial.html",
      "force_refresh": true
    }'

  What to observe:
  - Takes ~10-15s even if previously cached
  - Fresh analysis performed
  - Cache updated with new results

  Test 5: Error Handling - Invalid URL

  curl -X POST https://58k6czfcq7.execute-api.us-east-1.amazonaws.com/v1/match \
    -H "Content-Type: application/json" \
    -d '{
      "url": "not-a-valid-url"
    }'

  Expected Response: HTTP 400
  {
    "error": "InvalidURL",
    "message": "URL must be a valid HTTP/HTTPS URL",
    "request_id": "req_xyz789"
  }

  Test 6: Different Educational Content Types

  Try these URLs to see diverse content handling:

  Machine Learning Tutorial:
  curl -X POST https://58k6czfcq7.execute-api.us-east-1.amazonaws.com/v1/match \
    -H "Content-Type: application/json" \
    -d '{"url": "https://scikit-learn.org/stable/tutorial/statistical_inference/supervised_learning.html"}'

  GitHub Repository:
  curl -X POST https://58k6czfcq7.execute-api.us-east-1.amazonaws.com/v1/match \
    -H "Content-Type: application/json" \
    -d '{"url": "https://github.com/huggingface/transformers"}'

  Validation Checklist

  - Health check returns "healthy"
  - First request takes 10-15s (cache miss)
  - Second request <2s (cache hit)
  - Response includes 3 matches with reasoning
  - Invalid URL returns HTTP 400 error
  - extraction_confidence field present (0.0-1.0)
  - Low-quality content triggers skip matching (empty matches array)

  Expected Performance

  | Scenario      | Expected Latency   | Cache Status    |
  |---------------|--------------------|-----------------|
  | Cache Hit     | <2s (p95=1.2s)     | "cached": true  |
  | Cache Miss    | 10-15s (p95=15.3s) | "cached": false |
  | Skip Matching | 5-10s              | "cached": false |
  | Error         | <1s                | N/A             |

  Advanced Testing (Optional)

  Run Full Test Suite

  git clone https://github.com/sgharlow/AI-matcher-AWS-hackathon.git
  cd AI-matcher-AWS-hackathon
  pip install -r requirements.txt

  # Run all 65 tests (requires deployed API)
  pytest tests/ -v

  # Expected: 64/65 PASSED (98.5%)

  View Metrics (Requires AWS Access)

  # Check CloudWatch logs
  aws logs tail /aws/lambda/learning-matcher-api-handler --follow

  # View Step Functions executions
  aws stepfunctions list-executions \
    --state-machine-arn [your-workflow-arn]

  Troubleshooting

  Slow Response (>30s):
  - Check if URL is reachable
  - Complex pages may take longer to extract
  - API Gateway has 30s timeout

  Empty Matches:
  - Check extraction_confidence < 0.3 (skip matching)
  - Try simpler educational content URLs

  Error 500:
  - Check CloudWatch logs for details
  - Verify Bedrock model access enabled
  - Check database connectivity

  Support

  For issues or questions:
  - GitHub Issues: https://github.com/sgharlow/AI-matcher-AWS-hackathon/issues
  - Documentation: See README.md and docs/

  ## 10. Architecture Diagram (REQUIRED)

  I'll create a text description for you to visualize. You should create this diagram using draw.io, Lucidchart, or similar:

  ┌─────────────────────────────────────────────────────────────────┐
  │                        AWS CLOUD                                 │
  │                                                                  │
  │  ┌────────────────┐                                             │
  │  │  API Gateway   │  POST /match, /feedback, GET /health        │
  │  │   (REST API)   │                                             │
  │  └───────┬────────┘                                             │
  │          │                                                       │
  │          ▼                                                       │
  │  ┌────────────────────────────────────────────────────────┐    │
  │  │           API Handler Lambda (Python 3.12)             │    │
  │  │           - URL validation                              │    │
  │  │           - Request ID generation                       │    │
  │  │           - Metrics recording                           │    │
  │  └───────┬────────────────────────────────────────────────┘    │
  │          │                                                       │
  │          ▼                                                       │
  │  ┌────────────────────────────────────────────────────────┐    │
  │  │      Step Functions Express Workflow (Orchestrator)    │    │
  │  │                                                         │    │
  │  │   ┌──────────────────────────────────────────────┐    │    │
  │  │   │  1. Cache Checker Lambda                     │    │    │
  │  │   │     ↓ Query                                  │    │    │
  │  │   │  ┌─────────────────────────────────┐        │    │    │
  │  │   │  │  Aurora Serverless v2          │        │    │    │
  │  │   │  │  PostgreSQL 15.5 + pgvector    │        │    │    │
  │  │   │  │  - content_cache (30-day TTL)  │        │    │    │
  │  │   │  │  - learning_paths (159 paths)  │        │    │    │
  │  │   │  │  - HNSW vector index           │        │    │    │
  │  │   │  └─────────────────────────────────┘        │    │    │
  │  │   │     ↓                                       │    │    │
  │  │   │  If cache_hit=true → Return cached result  │    │    │
  │  │   │  If cache_hit=false → Continue workflow    │    │    │
  │  │   └──────────────────────────────────────────────┘    │    │
  │  │                                                         │    │
  │  │   ┌──────────────────────────────────────────────┐    │    │
  │  │   │  2. Content Analyzer Lambda                  │    │    │
  │  │   │     ↓ Call                                   │    │    │
  │  │   │  ┌─────────────────────────────────┐        │    │    │
  │  │   │  │  Amazon Bedrock                │        │    │    │
  │  │   │  │  Claude Sonnet 4.5             │        │    │    │
  │  │   │  │  (Metadata Extraction)         │        │    │    │
  │  │   │  └─────────────────────────────────┘        │    │    │
  │  │   │     ↓                                       │    │    │
  │  │   │  Returns: title, topics, keywords,          │    │    │
  │  │   │           extraction_confidence             │    │    │
  │  │   │     ↓                                       │    │    │
  │  │   │  If extraction_confidence < 0.3             │    │    │
  │  │   │     → Skip matching, save uncategorized     │    │    │
  │  │   │  Else → Continue to step 3                  │    │    │
  │  │   └──────────────────────────────────────────────┘    │    │
  │  │                                                         │    │
  │  │   ┌──────────────────────────────────────────────┐    │    │
  │  │   │  3. Hybrid Matcher Lambda                    │    │    │
  │  │   │     ↓ Generate Embedding                     │    │    │
  │  │   │  ┌─────────────────────────────────┐        │    │    │
  │  │   │  │  Amazon Bedrock                │        │    │    │
  │  │   │  │  Titan Embeddings V2           │        │    │    │
  │  │   │  │  (1024-dim vectors)            │        │    │    │
  │  │   │  └─────────────────────────────────┘        │    │    │
  │  │   │     ↓                                       │    │    │
  │  │   │  ┌─────────────────────────────────┐        │    │    │
  │  │   │  │  Aurora PostgreSQL              │        │    │    │
  │  │   │  │  hybrid_match() function        │        │    │    │
  │  │   │  │  60% vector + 40% keyword       │        │    │    │
  │  │   │  └─────────────────────────────────┘        │    │    │
  │  │   │     ↓                                       │    │    │
  │  │   │  Returns: Top 10 candidates                 │    │    │
  │  │   │     ↓ Semantic Ranking                      │    │    │
  │  │   │  ┌─────────────────────────────────┐        │    │    │
  │  │   │  │  Amazon Bedrock                │        │    │    │
  │  │   │  │  Claude Sonnet 4.5             │        │    │    │
  │  │   │  │  (Semantic Scoring)            │        │    │    │
  │  │   │  └─────────────────────────────────┘        │    │    │
  │  │   │     ↓                                       │    │    │
  │  │   │  Returns: Top 3 matches with reasoning      │    │    │
  │  │   │  Final Score = 70% Claude + 15% Vector     │    │    │
  │  │   │               + 15% Keyword                 │    │    │
  │  │   └──────────────────────────────────────────────┘    │    │
  │  │                                                         │    │
  │  │   ┌──────────────────────────────────────────────┐    │    │
  │  │   │  4. Cache Saver Lambda                       │    │    │
  │  │   │     ↓ Store                                  │    │    │
  │  │   │  ┌─────────────────────────────────┐        │    │    │
  │  │   │  │  Aurora PostgreSQL              │        │    │    │
  │  │   │  │  content_cache table            │        │    │    │
  │  │   │  │  (30-day TTL)                   │        │    │    │
  │  │   │  └─────────────────────────────────┘        │    │    │
  │  │   └──────────────────────────────────────────────┘    │    │
  │  │                                                         │    │
  │  └────────┬────────────────────────────────────────────────┘    │
  │           │                                                     │
  │           ▼                                                     │
  │  ┌────────────────┐                                            │
  │  │   Return JSON  │  Top 3 matches + metadata + reasoning     │
  │  └────────────────┘                                            │
  │                                                                 │
  │  ┌────────────────────────────────────────────────────────┐   │
  │  │            Supporting Services                          │   │
  │  │  - AWS Secrets Manager (DB credentials)               │   │
  │  │  - Amazon CloudWatch (Logs, Metrics, Dashboards)      │   │
  │  │  - AWS X-Ray (Distributed Tracing)                    │   │
  │  └────────────────────────────────────────────────────────┘   │
  │                                                                 │
  └─────────────────────────────────────────────────────────────────┘

  Key Technologies:
  • Amazon Bedrock (Claude Sonnet 4.5, Titan Embeddings V2)
  • AWS Step Functions (Express Workflows)
  • AWS Lambda (Python 3.12)
  • Amazon Aurora Serverless v2 (PostgreSQL 15.5)
  • pgvector (HNSW indexing)
  • Amazon API Gateway
  • CloudWatch, X-Ray, Secrets Manager

  **Create this diagram visually using**:
  - draw.io (https://app.diagrams.net/)
  - Lucidchart
  - CloudCraft (AWS-specific)
  - Or any diagram tool

  **Export as**:
  - PNG or JPG
  - 3:2 aspect ratio
  - High resolution (at least 1800x1200px)
