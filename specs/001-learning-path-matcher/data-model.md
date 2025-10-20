# Data Model: AI-Powered Learning Path Matcher

**Feature**: 001-learning-path-matcher
**Date**: 2025-10-15
**Database**: Aurora PostgreSQL 16.4 Serverless v2 with pgvector extension

## Overview

This document defines the database schema for the Learning Path Matcher system. The data model supports vector similarity search, intelligent caching, telemetry tracking, and continuous improvement through user feedback.

---

## Entity Definitions

### 1. LearningPath

Represents a category for educational content with semantic embeddings for hybrid matching.

**Purpose**: Store 159 predefined learning path categories with pre-generated embeddings for fast vector similarity search.

**Fields**:

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| `id` | UUID | PRIMARY KEY, DEFAULT uuid_generate_v4() | Unique identifier |
| `name` | VARCHAR(255) | UNIQUE, NOT NULL | Learning path name (e.g., "Python Programming for Machine Learning") |
| `description` | TEXT | NULLABLE | Detailed description of the learning path |
| `keywords` | TEXT[] | NOT NULL, DEFAULT '{}' | Array of keywords for keyword overlap matching |
| `embedding` | vector(1024) | NULLABLE | Titan Embeddings V2 1024-dimensional vector |
| `metadata` | JSONB | DEFAULT '{}' | Additional metadata (difficulty, prerequisites, etc.) |
| `created_at` | TIMESTAMP WITH TIME ZONE | DEFAULT NOW() | Record creation timestamp |
| `updated_at` | TIMESTAMP WITH TIME ZONE | DEFAULT NOW() | Last update timestamp |

**Indexes**:
- `idx_learning_paths_embedding`: HNSW index on `embedding` using `vector_cosine_ops` for <100ms queries
- `idx_learning_paths_keywords`: GIN index on `keywords` for fast array matching
- `idx_learning_paths_name`: B-tree index on `name` for unique constraint enforcement

**Sample Data**:
```sql
INSERT INTO learning_paths (name, description, keywords) VALUES
('Python Programming for Machine Learning',
 'Learn Python fundamentals with focus on NumPy, Pandas, and scikit-learn for ML applications',
 ARRAY['python', 'machine learning', 'numpy', 'pandas', 'scikit-learn', 'programming']),

('Neural Network Architecture Design',
 'Deep dive into designing neural network architectures for various tasks',
 ARRAY['neural networks', 'deep learning', 'architecture', 'tensorflow', 'pytorch']);
```

**State Transitions**: None (static reference data)

**Validation Rules**:
- `name` must be unique across all learning paths
- `keywords` array must contain at least 1 keyword
- `embedding` must be 1024 dimensions when present
- `embedding` should be normalized (magnitude = 1.0) for cosine similarity

---

### 2. ContentCache

Stores analyzed URL results with embeddings and match results for 30-day caching.

**Purpose**: Eliminate redundant Bedrock API calls by caching analysis results for 30 days. Provides <500ms response times for cache hits.

**Fields**:

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| `id` | UUID | PRIMARY KEY, DEFAULT uuid_generate_v4() | Unique identifier |
| `url` | TEXT | UNIQUE, NOT NULL | Full URL of analyzed educational content |
| `url_hash` | VARCHAR(64) | GENERATED ALWAYS AS (encode(sha256(url::bytea), 'hex')) STORED | SHA-256 hash for fast lookups |
| `content_type` | VARCHAR(50) | NULLABLE | Content type (course, video, article, tutorial) |
| `metadata` | JSONB | NOT NULL | Extracted metadata (title, author, duration, topics, etc.) |
| `embedding` | vector(1024) | NULLABLE | Titan Embeddings V2 vector for content |
| `matches` | JSONB | NOT NULL | Top 3 learning path matches with confidence scores and reasoning |
| `suggested_new_path` | JSONB | NULLABLE | Suggested new learning path if no good matches (confidence <0.3) |
| `extraction_timestamp` | TIMESTAMP WITH TIME ZONE | NOT NULL | When content was analyzed |
| `cache_expires_at` | TIMESTAMP WITH TIME ZONE | NOT NULL | Expiration timestamp (extraction_timestamp + 30 days) |
| `processing_time_ms` | INTEGER | NULLABLE | Total processing time in milliseconds |
| `extraction_confidence` | DECIMAL(3,2) | NULLABLE | Confidence score for metadata extraction (0.0-1.0) |
| `created_at` | TIMESTAMP WITH TIME ZONE | DEFAULT NOW() | Record creation timestamp |
| `updated_at` | TIMESTAMP WITH TIME ZONE | DEFAULT NOW() | Last update timestamp |

**Indexes**:
- `idx_cache_url_hash`: B-tree index on `url_hash` for fast cache lookups
- `idx_cache_expires`: B-tree index on `cache_expires_at WHERE cache_expires_at > NOW()` (partial index for active cache only)
- `idx_cache_created`: B-tree index on `created_at` for cleanup queries

**Sample Data**:
```sql
INSERT INTO content_cache (url, content_type, metadata, matches, extraction_timestamp, cache_expires_at, processing_time_ms, extraction_confidence)
VALUES (
    'https://www.coursera.org/learn/machine-learning',
    'course',
    '{"title": "Machine Learning Specialization", "author": "Andrew Ng", "duration": "3 months", "topics": ["supervised learning", "neural networks", "ML algorithms"]}'::jsonb,
    '[
        {"learning_path": "Mathematical Foundations for AI", "confidence": 0.87, "reasoning": "Course covers linear algebra and optimization heavily used in ML", "match_factors": {"semantic_similarity": 0.89, "keyword_overlap": 0.75, "topic_coverage": 0.92}},
        {"learning_path": "Supervised Learning Foundations", "confidence": 0.82, "reasoning": "Primary focus on supervised learning algorithms", "match_factors": {"semantic_similarity": 0.85, "keyword_overlap": 0.80, "topic_coverage": 0.88}}
    ]'::jsonb,
    NOW(),
    NOW() + INTERVAL '30 days',
    4327,
    0.92
);
```

**State Transitions**:
1. **New URL** → Cache Miss → Analysis → **Cached** (cache_expires_at = NOW() + 30 days)
2. **Cached** (cache_expires_at > NOW()) → Cache Hit → Return cached result
3. **Cached** (cache_expires_at < NOW()) → **Expired** → Treated as cache miss
4. **Cached** + `force_refresh=true` → **Invalidated** → Re-analysis → **Cached** (new expiration)

**Validation Rules**:
- `url` must be valid HTTP/HTTPS URL
- `cache_expires_at` must be > `extraction_timestamp`
- `matches` must be valid JSON array with 0-3 elements
- Each match must have: `learning_path`, `confidence` (0-1), `reasoning`, `match_factors`
- `extraction_confidence` must be between 0.0 and 1.0
- `processing_time_ms` should be > 0 when present

---

### 3. MatchFeedback

Captures user feedback on match quality for continuous improvement and model fine-tuning.

**Purpose**: Enable data-driven improvements to matching algorithm. Track which matches were helpful and gather user ratings for future model refinement.

**Fields**:

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| `id` | UUID | PRIMARY KEY, DEFAULT uuid_generate_v4() | Unique identifier |
| `request_id` | VARCHAR(255) | NOT NULL | Request ID from api_metrics for correlation |
| `url` | TEXT | NOT NULL | URL that was analyzed |
| `learning_path` | VARCHAR(255) | NOT NULL | Matched learning path name |
| `confidence_score` | DECIMAL(3,2) | NULLABLE | Original confidence score from match (0.0-1.0) |
| `was_helpful` | BOOLEAN | NULLABLE | User feedback: was this match helpful? |
| `actual_engagement` | VARCHAR(50) | NULLABLE | Actual user action (enrolled, bookmarked, dismissed, etc.) |
| `user_rating` | INTEGER | CHECK (user_rating >= 1 AND user_rating <= 5) | Optional 1-5 star rating |
| `created_at` | TIMESTAMP WITH TIME ZONE | DEFAULT NOW() | Feedback submission timestamp |

**Indexes**:
- `idx_feedback_created`: B-tree index on `created_at` for time-series analysis
- `idx_feedback_learning_path`: B-tree index on `learning_path` for per-category analysis

**Sample Data**:
```sql
INSERT INTO match_feedback (request_id, url, learning_path, confidence_score, was_helpful, actual_engagement, user_rating)
VALUES (
    'req_a3f8b2c1d4e5',
    'https://www.coursera.org/learn/machine-learning',
    'Mathematical Foundations for AI',
    0.87,
    true,
    'enrolled',
    5
);
```

**State Transitions**: None (append-only log)

**Validation Rules**:
- `request_id` should exist in `api_metrics` table (foreign key relationship)
- `learning_path` should exist in `learning_paths` table (reference data)
- `confidence_score` must be between 0.0 and 1.0
- `user_rating` must be between 1 and 5 (inclusive)
- At least one feedback field (`was_helpful`, `actual_engagement`, `user_rating`) should be non-null

---

### 4. APIMetrics

Records all API requests with detailed telemetry for performance monitoring and cost analysis.

**Purpose**: Comprehensive observability for debugging, performance optimization, and cost tracking. Every API request generates exactly one metrics record.

**Fields**:

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| `id` | UUID | PRIMARY KEY, DEFAULT uuid_generate_v4() | Unique identifier |
| `request_id` | VARCHAR(255) | UNIQUE, NOT NULL | Unique request identifier (e.g., "req_a3f8b2c1d4e5") |
| `endpoint` | VARCHAR(100) | NULLABLE | API endpoint path (e.g., "/match") |
| `processing_time_ms` | INTEGER | NULLABLE | Total processing time in milliseconds |
| `cache_hit` | BOOLEAN | DEFAULT FALSE | Was this request served from cache? |
| `model_tokens_used` | INTEGER | NULLABLE | Total Bedrock tokens consumed (input + output) |
| `error_occurred` | BOOLEAN | DEFAULT FALSE | Did an error occur during processing? |
| `error_message` | TEXT | NULLABLE | Error message if error_occurred=true |
| `created_at` | TIMESTAMP WITH TIME ZONE | DEFAULT NOW() | Request timestamp |

**Indexes**:
- `idx_metrics_created`: B-tree index on `created_at` for time-series queries
- `idx_metrics_request_id`: B-tree index on `request_id` (unique constraint)

**Sample Data**:
```sql
INSERT INTO api_metrics (request_id, endpoint, processing_time_ms, cache_hit, model_tokens_used, error_occurred)
VALUES (
    'req_a3f8b2c1d4e5',
    '/match',
    4327,
    false,
    2847,
    false
);
```

**State Transitions**: None (append-only log)

**Validation Rules**:
- `request_id` must be unique across all requests
- `processing_time_ms` should be > 0 when present
- `model_tokens_used` should be 0 when `cache_hit=true` (no Bedrock calls for cache hits)
- `error_message` should be non-null when `error_occurred=true`

---

## Relationships

```
LearningPath (159 records)
    ↓ (referenced in matches)
ContentCache
    ↓ (request_id FK)
APIMetrics ← MatchFeedback
```

**No formal foreign keys** (PostgreSQL Serverless v2 performance optimization):
- Relationships enforced at application layer
- Reduces lock contention on high-traffic tables
- Simplifies cache cleanup (no cascade deletes)

---

## Database Functions

### hybrid_match_learning_paths()

Optimized PostgreSQL function for hybrid vector similarity + keyword overlap matching.

**Signature**:
```sql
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
```

**Logic**:
1. Calculate cosine similarity: `1 - (embedding <=> query_embedding)`
2. Calculate keyword overlap: `INTERSECT(keywords, query_keywords) / LENGTH(keywords)`
3. Combine scores: `0.7 * vector_similarity + 0.3 * keyword_overlap`
4. Return top N by combined_score

**Performance**: <100ms with HNSW index on 159 learning paths

**Full Implementation**: See `database/schema.sql`

---

## Schema Migration Strategy

### Initial Setup (deployment):
```sql
-- 1. Create extensions
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- 2. Create tables (learning_paths, content_cache, match_feedback, api_metrics)
-- 3. Create indexes (HNSW, GIN, B-tree)
-- 4. Create functions (hybrid_match_learning_paths)
-- 5. Seed learning_paths with 159 categories
-- 6. Generate embeddings for all learning paths (Titan V2)
```

### Future Migrations:
- Use numbered migration files: `001_initial_schema.sql`, `002_add_feature.sql`
- Track applied migrations in `schema_migrations` table
- Never modify existing migrations (append-only)

---

## Cleanup & Archival

**Expired Cache Cleanup** (monthly cron job):
```sql
-- Archive expired entries to S3 before deletion (optional)
-- DELETE entries where cache_expires_at < NOW() - INTERVAL '7 days'
DELETE FROM content_cache
WHERE cache_expires_at < NOW() - INTERVAL '7 days';

-- Vacuum to reclaim space
VACUUM ANALYZE content_cache;
```

**Metrics Retention** (quarterly cleanup):
```sql
-- Keep last 90 days of metrics
DELETE FROM api_metrics
WHERE created_at < NOW() - INTERVAL '90 days';

DELETE FROM match_feedback
WHERE created_at < NOW() - INTERVAL '90 days';

VACUUM ANALYZE api_metrics;
VACUUM ANALYZE match_feedback;
```

---

## Performance Tuning

### pgvector HNSW Configuration:
```sql
-- Optimal for 159 learning paths with 1024 dimensions
CREATE INDEX idx_learning_paths_embedding
ON learning_paths
USING hnsw (embedding vector_cosine_ops)
WITH (
    m = 16,                -- Connections per layer (balance accuracy/speed)
    ef_construction = 256  -- Build-time search depth (30x faster parallel builds)
);

-- Query-time optimization (set per-session or in postgresql.conf)
SET hnsw.ef_search = 40;  -- Runtime search depth (default 40 optimal for top-10)
```

### Connection Pooling (RDS Proxy):
- Min connections: 2 per Lambda instance
- Max connections: 10 per Lambda instance
- Total Aurora capacity: 0.5 ACU = ~90 connections, 1 ACU = ~180 connections
- With 100 concurrent Lambdas: Need ~1 ACU minimum

### Query Performance Targets:
- Vector similarity search: <100ms (HNSW index)
- Cache lookup by URL hash: <10ms (B-tree index)
- Metrics insert: <5ms (append-only)
- Seed data load (159 embeddings): <30 seconds

---

## Next Steps

After data model is finalized:
1. Generate SQL schema file: `database/schema.sql`
2. Create seed script: `database/seed_data/seed_learning_paths.py`
3. Create migration script: `database/seed_data/migrate_urls.py` (import 1000 URLs from us-west-2 RDS)
4. Define API contracts: `contracts/api-endpoints.yaml` (OpenAPI 3.0 spec)
5. Create deployment guide: `quickstart.md`
