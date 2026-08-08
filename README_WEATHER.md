# Weather Intelligence System

**Unstructured Weather Data → Lakebase Vector Search → REST API**

![NWS API](https://img.shields.io/badge/data_source-NWS_API-blue.svg)
![Vector Embeddings](https://img.shields.io/badge/embeddings-MiniLM--L6--v2-green.svg)
![pgvector](https://img.shields.io/badge/search-pgvector_HNSW-orange.svg)

## Overview

This project implements an end-to-end Weather Intelligence system that:

1. **Harvests** unstructured weather narratives from the National Weather Service API
2. **Vectorizes** text using sentence transformers and stores embeddings in Lakebase (Postgres + pgvector)
3. **Retrieves** semantically relevant weather documents via a Flask REST API

Users can perform semantic search queries like `"flash flood risk this weekend"` and get back the most relevant weather alerts and forecasts, ranked by vector similarity.

---

## Data Source: National Weather Service (NWS) API

### Why NWS API?

* **Free & Open**: No API key required, generous rate limits
* **Rich Unstructured Text**: Active alerts, detailed forecasts, and hourly narratives perfect for embedding
* **Structured Geographic Data**: Resolves locations to grid points for forecast retrieval
* **Real-time Weather Intelligence**: Active alerts provide time-sensitive safety information

### Data Harvested

* **Active Alerts** (`GET /alerts/active?area={state}`): Weather warnings, watches, and advisories with free-text descriptions and instructions
* **Detailed Forecasts** (`GET /gridpoints/{office}/{x},{y}/forecast`): Multi-day narrative forecasts (e.g., "Sunny, with a high near 78. Northwest wind around 6 mph.")
* **Hourly Forecasts** (`GET /gridpoints/{office}/{x},{y}/forecast/hourly`): Hourly narrative summaries (optional, can be verbose)

---

## Architecture

```
NWS API → weather_client.py → weather_documents (Lakebase)
                                        ↓
                          ingest_weather_embeddings.py
                                        ↓
                          weather_embeddings (pgvector)
                                        ↓
                                   app.py (Flask)
                                        ↓
                          POST /weather/search → Results
```

---

## Schema Design

### `weather_documents` Table

Stores raw weather documents harvested from NWS API.

```sql
CREATE TABLE weather_documents (
    id TEXT PRIMARY KEY,                  -- SHA256 hash for deduplication
    location TEXT NOT NULL,               -- City, State or lat/lon
    source_type TEXT NOT NULL,            -- 'alert', 'forecast', or 'hourly'
    headline TEXT,                        -- "Flash Flood Warning" or "Tonight"
    event TEXT,                           -- Alert event type (e.g., "Flash Flood Warning")
    narrative_text TEXT NOT NULL,         -- Main text to embed
    issued_at TIMESTAMP,                  -- When document was issued
    effective_at TIMESTAMP,               -- When it takes effect
    payload JSONB,                        -- Raw JSON from API
    synced_at TIMESTAMP DEFAULT NOW(),
    CONSTRAINT source_type_check CHECK (source_type IN ('alert', 'forecast', 'hourly'))
);
```

**Indexes:**
* `location`, `source_type`, `issued_at DESC`

### `weather_embeddings` Table

Stores chunked text and embeddings for semantic search.

```sql
CREATE TABLE weather_embeddings (
    id SERIAL PRIMARY KEY,
    document_id TEXT NOT NULL REFERENCES weather_documents(id) ON DELETE CASCADE,
    chunk_index INTEGER NOT NULL,         -- Position in document (0, 1, 2...)
    chunk_text TEXT NOT NULL,             -- Chunked narrative text
    embedding vector(384) NOT NULL,       -- pgvector column, 384-dim
    model_name TEXT NOT NULL DEFAULT 'sentence-transformers/all-MiniLM-L6-v2',
    created_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(document_id, chunk_index)
);
```

**Indexes:**
* `document_id` (for JOIN performance)
* **HNSW vector index** on `embedding` column for fast cosine similarity search:
  ```sql
  CREATE INDEX idx_weather_embeddings_vector_hnsw
  ON weather_embeddings USING hnsw (embedding vector_cosine_ops);
  ```

---

## Embedding Strategy

### Model: `sentence-transformers/all-MiniLM-L6-v2`

* **Dimensionality**: 384
* **Why this model?**
  * Fast inference (perfect for batch jobs and real-time API)
  * Strong semantic understanding of English text
  * Matches existing project conventions (ticker_news_embeddings)
  * Small model size (~90MB) for easy deployment

### Chunking Parameters

* **CHUNK_SIZE**: 800 characters
* **CHUNK_OVERLAP**: 100 characters
* **Strategy**: Sliding window with overlap to preserve context at chunk boundaries

**Why these values?**
* Most NWS alerts and forecasts are < 800 chars (no chunking needed)
* For longer text (e.g., combined alert description + instructions), chunks maintain semantic coherence
* 100-char overlap ensures no information loss at boundaries

---

## End-to-End Pipeline

### Prerequisites

1. **Lakebase Postgres Instance** with pgvector extension enabled
2. **Python 3.8+**
3. **Environment Variables**: Copy `.env.example` to `.env` and configure:

```bash
LAKEBASE_CONNECTION_STRING=postgresql://user:password@host:5432/database
```

### Step 1: Install Dependencies

```bash
cd VectorWeatherRetrievalService-Dantas
pip install -r requirements.txt
```

### Step 2: Initialize Database

```bash
python init_db.py
```

This creates:
* `weather_documents` and `weather_embeddings` tables
* Enables pgvector extension
* Creates HNSW index for vector search

### Step 3: Start Flask API

```bash
python app.py
```

Default: http://localhost:5000

### Step 4: Sync Weather Data

```bash
curl -X POST http://localhost:5000/weather/sync \
  -H "Content-Type: application/json" \
  -d '{
    "locations": ["Chicago, IL", "Austin, TX"],
    "states_for_alerts": ["IL", "TX"],
    "limit": 50
  }'
```

**Response:**
```json
{
  "synced_count": 42,
  "locations_processed": ["Chicago, IL", "Austin, TX"],
  "message": "Successfully synced 42 weather documents"
}
```

### Step 5: Generate Embeddings

```bash
python scripts/ingest_weather_embeddings.py
```

**Output:**
```
============================================================
 Weather Embeddings Ingestion
============================================================

Configuration:
  Model: sentence-transformers/all-MiniLM-L6-v2
  Chunk Size: 800 chars
  Chunk Overlap: 100 chars

✓ Model loaded in 2.34s
✓ Found 42 documents to embed

[1/42] Chicago, IL                             | 1 chunks
[2/42] Austin, TX                              | 1 chunks
...

✓ Ingestion Complete!
   Documents processed: 42
   Total chunks embedded: 48
============================================================
```

### Step 6: Search!

```bash
curl -X POST http://localhost:5000/weather/search \
  -H "Content-Type: application/json" \
  -d '{
    "query": "flash flood risk this weekend",
    "top_k": 5
  }'
```

**Response:**
```json
{
  "query": "flash flood risk this weekend",
  "top_k": 5,
  "results": [
    {
      "document_id": "a3f9c8e1...",
      "location": "Chicago, IL",
      "source_type": "alert",
      "headline": "Flash Flood Warning",
      "event": "Flash Flood Warning",
      "chunk_text": "A Flash Flood Warning means that flooding is imminent or occurring...",
      "similarity": 0.87,
      "issued_at": "2026-08-07T10:30:00Z"
    },
    ...
  ],
  "result_count": 5
}
```

---

## API Reference

### `POST /weather/sync`

Harvest and sync weather data from NWS API.

**Request:**
```json
{
  "locations": ["City, ST", ...],           // Required (unless states_for_alerts)
  "states_for_alerts": ["ST", ...],         // Optional: fetch alerts by state
  "limit": 50,                               // Optional: max documents per source
  "include_hourly": false                    // Optional: include hourly forecasts
}
```

**Response:**
```json
{
  "synced_count": 42,
  "locations_processed": [...],
  "states_processed": [...],
  "message": "Successfully synced 42 weather documents"
}
```

### `POST /weather/search`

Semantic search over weather embeddings.

**Request:**
```json
{
  "query": "severe thunderstorm warning",   // Required
  "top_k": 5,                                // Optional (1-20, default 5)
  "source_type": "alert"                     // Optional filter: "alert", "forecast", "hourly"
}
```

**Response:**
```json
{
  "query": "...",
  "results": [
    {
      "document_id": "...",
      "location": "...",
      "source_type": "alert",
      "headline": "...",
      "chunk_text": "...",
      "similarity": 0.85,
      "issued_at": "..."
    }
  ],
  "result_count": 5
}
```

### `GET /health`

Health check endpoint.

---

## Known Limitations & Future Improvements

### Current Limitations

1. **Location Resolution**: Limited to known cities in `CITY_COORDS` dict. Could integrate geocoding API (e.g., Nominatim) for arbitrary addresses.

2. **Staleness**: Weather data becomes stale quickly. No automatic re-sync mechanism.

3. **NWS API Rate Limits**: No explicit rate limiting implemented. Could add exponential backoff and caching.

4. **Embedding Cold Start**: Loading sentence-transformers model takes ~2s on first API request. Could pre-warm or use model server.

5. **No Authentication**: Flask API is open. Production would need API keys or OAuth.

6. **Single Location Context**: Queries don't consider user's location. Could add location-aware ranking.

7. **No Deduplication on Re-Embedding**: Re-running ingestion script re-embeds already-embedded documents. Should track embedding status.

### Planned Improvements

* **Scheduled Re-Sync**: Databricks Job to re-sync alerts every 15 minutes
* **LLM Summary Endpoint**: `GET /weather/search?query=...&summarize=true` for RAG-generated natural language summaries
* **Multi-Source**: Combine NWS with OpenWeatherMap or NOAA Climate Prediction Center discussions
* **Temporal Filtering**: Filter results by `issued_at` or `effective_at` (e.g., "next 48 hours")
* **Location-Based Ranking**: Boost results geographically close to user's location
* **Hybrid Search**: Combine vector similarity with keyword BM25 for better recall

---

## Testing Recommendations

### Part 1: Harvest & Sync

```bash
# Test sync with multiple locations
curl -X POST http://localhost:5000/weather/sync \
  -H "Content-Type: application/json" \
  -d '{"locations": ["Chicago, IL", "Miami, FL", "Seattle, WA"]}'

# Verify data in DB
psql $LAKEBASE_CONNECTION_STRING -c "SELECT COUNT(*), source_type FROM weather_documents GROUP BY source_type;"
```

### Part 2: Vectorization

```bash
# Run embedding ingestion
python scripts/ingest_weather_embeddings.py

# Verify embeddings
psql $LAKEBASE_CONNECTION_STRING -c "SELECT COUNT(*), AVG(array_length(embedding::float[], 1)) FROM weather_embeddings;"
# Expected: count > 0, avg dimension = 384
```

### Part 3: Retrieval

```bash
# Test various queries
curl -X POST http://localhost:5000/weather/search \
  -d '{"query": "flash flood risk", "top_k": 3}'

curl -X POST http://localhost:5000/weather/search \
  -d '{"query": "sunny weather forecast", "source_type": "forecast"}'

curl -X POST http://localhost:5000/weather/search \
  -d '{"query": "severe thunderstorm warning", "source_type": "alert"}'

# Test edge cases
curl -X POST http://localhost:5000/weather/search -d '{"query": ""}'
# Expected: 400 error

curl -X POST http://localhost:5000/weather/search -d '{"query": "test", "top_k": 1000}'
# Expected: Clamped to max 20
```

---

## Project Structure

```
VectorWeatherRetrievalService-Dantas/
├── app.py                                # Flask REST API
├── lakebase.py                           # Database connection helper
├── init_db.py                            # Database initialization & DDL
├── weather_client.py                     # NWS API harvester
├── requirements.txt                      # Python dependencies
├── .env.example                          # Environment template
├── README_WEATHER.md                     # This file
└── scripts/
    └── ingest_weather_embeddings.py      # Embedding ingestion
```

---

## Credits

* **Data Source**: [National Weather Service API](https://www.weather.gov/documentation/services-web-api)
* **Embedding Model**: [sentence-transformers/all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2)
* **Vector Database**: Lakebase Postgres + [pgvector](https://github.com/pgvector/pgvector)

---

## License

Educational project. NWS API data is public domain.
