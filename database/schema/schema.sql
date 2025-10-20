-- AI-Powered Learning Path Matcher - Database Schema
-- PostgreSQL 16.4 with pgvector extension
-- Created: 2025-10-15

-- ============================================================================
-- Extensions
-- ============================================================================

CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- ============================================================================
-- Table: learning_paths
-- Purpose: Store 159 predefined learning path categories with embeddings
-- ============================================================================

CREATE TABLE IF NOT EXISTS learning_paths (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR(255) UNIQUE NOT NULL,
    description TEXT,
    keywords TEXT[] NOT NULL DEFAULT '{}',
    embedding vector(1024),
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),

    -- Validation constraints
    CONSTRAINT keywords_not_empty CHECK (array_length(keywords, 1) >= 1)
);

-- Indexes for learning_paths
CREATE INDEX IF NOT EXISTS idx_learning_paths_embedding
    ON learning_paths
    USING hnsw (embedding vector_cosine_ops)
    WITH (m = 16, ef_construction = 256);

CREATE INDEX IF NOT EXISTS idx_learning_paths_keywords
    ON learning_paths
    USING GIN (keywords);

CREATE INDEX IF NOT EXISTS idx_learning_paths_name
    ON learning_paths (name);

-- ============================================================================
-- Table: content_cache
-- Purpose: Cache analyzed URL results with embeddings for 30 days
-- ============================================================================

CREATE TABLE IF NOT EXISTS content_cache (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    url TEXT UNIQUE NOT NULL,
    url_hash VARCHAR(64) GENERATED ALWAYS AS (encode(sha256(url::bytea), 'hex')) STORED,
    content_type VARCHAR(50),
    metadata JSONB NOT NULL,
    embedding vector(1024),
    matches JSONB NOT NULL,
    suggested_new_path JSONB,
    extraction_timestamp TIMESTAMP WITH TIME ZONE NOT NULL,
    cache_expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
    processing_time_ms INTEGER,
    extraction_confidence DECIMAL(3,2),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),

    -- Validation constraints
    CONSTRAINT cache_expiry_valid CHECK (cache_expires_at > extraction_timestamp),
    CONSTRAINT extraction_confidence_range CHECK (extraction_confidence >= 0.0 AND extraction_confidence <= 1.0),
    CONSTRAINT processing_time_positive CHECK (processing_time_ms IS NULL OR processing_time_ms > 0)
);

-- Indexes for content_cache
CREATE INDEX IF NOT EXISTS idx_cache_url_hash
    ON content_cache (url_hash);

CREATE INDEX IF NOT EXISTS idx_cache_expires
    ON content_cache (cache_expires_at)
    WHERE cache_expires_at > NOW();

CREATE INDEX IF NOT EXISTS idx_cache_created
    ON content_cache (created_at);

-- ============================================================================
-- Table: match_feedback
-- Purpose: Capture user feedback for continuous improvement
-- ============================================================================

CREATE TABLE IF NOT EXISTS match_feedback (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    request_id VARCHAR(255) NOT NULL,
    url TEXT NOT NULL,
    learning_path VARCHAR(255) NOT NULL,
    confidence_score DECIMAL(3,2),
    was_helpful BOOLEAN,
    actual_engagement VARCHAR(50),
    user_rating INTEGER,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),

    -- Validation constraints
    CONSTRAINT confidence_score_range CHECK (confidence_score IS NULL OR (confidence_score >= 0.0 AND confidence_score <= 1.0)),
    CONSTRAINT user_rating_range CHECK (user_rating IS NULL OR (user_rating >= 1 AND user_rating <= 5)),
    CONSTRAINT feedback_not_empty CHECK (
        was_helpful IS NOT NULL OR
        actual_engagement IS NOT NULL OR
        user_rating IS NOT NULL
    )
);

-- Indexes for match_feedback
CREATE INDEX IF NOT EXISTS idx_feedback_created
    ON match_feedback (created_at);

CREATE INDEX IF NOT EXISTS idx_feedback_learning_path
    ON match_feedback (learning_path);

CREATE INDEX IF NOT EXISTS idx_feedback_request_id
    ON match_feedback (request_id);

-- ============================================================================
-- Table: api_metrics
-- Purpose: Record all API requests for observability and cost tracking
-- ============================================================================

CREATE TABLE IF NOT EXISTS api_metrics (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    request_id VARCHAR(255) UNIQUE NOT NULL,
    endpoint VARCHAR(100),
    processing_time_ms INTEGER,
    cache_hit BOOLEAN DEFAULT FALSE,
    model_tokens_used INTEGER,
    error_occurred BOOLEAN DEFAULT FALSE,
    error_message TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),

    -- Validation constraints
    CONSTRAINT processing_time_positive CHECK (processing_time_ms IS NULL OR processing_time_ms > 0),
    CONSTRAINT error_message_required CHECK (
        (error_occurred = FALSE AND error_message IS NULL) OR
        (error_occurred = TRUE AND error_message IS NOT NULL)
    )
);

-- Indexes for api_metrics
CREATE INDEX IF NOT EXISTS idx_metrics_created
    ON api_metrics (created_at);

CREATE INDEX IF NOT EXISTS idx_metrics_request_id
    ON api_metrics (request_id);

-- ============================================================================
-- Function: hybrid_match_learning_paths
-- Purpose: Optimized hybrid vector similarity + keyword overlap matching
-- ============================================================================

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

-- ============================================================================
-- Function: update_updated_at_column
-- Purpose: Trigger function to auto-update updated_at timestamps
-- ============================================================================

CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- ============================================================================
-- Triggers: Auto-update updated_at on UPDATE
-- ============================================================================

CREATE TRIGGER update_learning_paths_updated_at
    BEFORE UPDATE ON learning_paths
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_content_cache_updated_at
    BEFORE UPDATE ON content_cache
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- ============================================================================
-- Comments for documentation
-- ============================================================================

COMMENT ON TABLE learning_paths IS 'Predefined learning path categories with semantic embeddings';
COMMENT ON TABLE content_cache IS 'Cached URL analysis results with 30-day expiration';
COMMENT ON TABLE match_feedback IS 'User feedback on match quality for continuous improvement';
COMMENT ON TABLE api_metrics IS 'API request telemetry for observability and cost tracking';
COMMENT ON FUNCTION hybrid_match_learning_paths IS 'Hybrid vector + keyword matching (70/30 weighted)';

-- ============================================================================
-- Performance configuration (set these in postgresql.conf or per-session)
-- ============================================================================

-- hnsw.ef_search = 40  -- Runtime search depth for HNSW index
-- max_parallel_workers_per_gather = 4  -- Parallel query execution
-- shared_buffers = 256MB  -- For Aurora 0.5 ACU
-- work_mem = 64MB  -- For sorting and hash operations

-- ============================================================================
-- Sample queries for verification
-- ============================================================================

-- Verify extensions
-- SELECT * FROM pg_extension WHERE extname IN ('vector', 'pg_trgm', 'uuid-ossp');

-- Verify tables
-- \dt

-- Verify indexes
-- \di

-- Verify functions
-- \df hybrid_match_learning_paths

-- Test vector search performance
-- EXPLAIN ANALYZE
-- SELECT * FROM hybrid_match_learning_paths(
--     (SELECT embedding FROM content_cache LIMIT 1),
--     ARRAY['python', 'machine learning'],
--     10
-- );
