-- Weather Intelligence System - Database Schema
-- Lakebase Postgres + pgvector

-- Enable pgvector extension
CREATE EXTENSION IF NOT EXISTS vector;

-- weather_documents: Raw weather data from NWS API
CREATE TABLE IF NOT EXISTS weather_documents (
    id TEXT PRIMARY KEY,                      -- SHA256 hash for deduplication
    location TEXT NOT NULL,                   -- "City, State" or lat/lon
    source_type TEXT NOT NULL,                -- 'alert', 'forecast', 'hourly'
    headline TEXT,                            -- "Flash Flood Warning" or "Tonight"
    event TEXT,                               -- Alert event type
    narrative_text TEXT NOT NULL,             -- Main text to embed
    issued_at TIMESTAMP,                      -- When issued
    effective_at TIMESTAMP,                   -- When effective
    payload JSONB,                            -- Raw API response
    synced_at TIMESTAMP DEFAULT NOW(),
    CONSTRAINT source_type_check CHECK (source_type IN ('alert', 'forecast', 'hourly'))
);

-- Indexes for weather_documents
CREATE INDEX IF NOT EXISTS idx_weather_docs_location 
    ON weather_documents(location);

CREATE INDEX IF NOT EXISTS idx_weather_docs_source 
    ON weather_documents(source_type);

CREATE INDEX IF NOT EXISTS idx_weather_docs_issued 
    ON weather_documents(issued_at DESC);

-- weather_embeddings: Vector embeddings for semantic search
CREATE TABLE IF NOT EXISTS weather_embeddings (
    id SERIAL PRIMARY KEY,
    document_id TEXT NOT NULL REFERENCES weather_documents(id) ON DELETE CASCADE,
    chunk_index INTEGER NOT NULL,             -- Position in document (0, 1, 2...)
    chunk_text TEXT NOT NULL,                 -- Chunked text
    embedding vector(384) NOT NULL,           -- 384-dim vector from all-MiniLM-L6-v2
    model_name TEXT NOT NULL DEFAULT 'sentence-transformers/all-MiniLM-L6-v2',
    created_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(document_id, chunk_index)
);

-- Index for JOINs
CREATE INDEX IF NOT EXISTS idx_weather_emb_doc_id 
    ON weather_embeddings(document_id);

-- HNSW index for fast vector similarity search (cosine distance)
CREATE INDEX IF NOT EXISTS idx_weather_embeddings_vector_hnsw
    ON weather_embeddings USING hnsw (embedding vector_cosine_ops);

-- Verify schema
SELECT 
    table_name,
    (SELECT COUNT(*) FROM information_schema.columns WHERE table_name = t.table_name) as column_count
FROM information_schema.tables t
WHERE table_schema = 'public' 
AND table_name IN ('weather_documents', 'weather_embeddings')
ORDER BY table_name;
