# Quick Start Guide

**Get the Weather Intelligence System running in 5 minutes using UV!**

## Prerequisites

* Python 3.8+
* Lakebase Postgres instance with pgvector enabled
* Your Lakebase connection string

---

## Option 1: Automated Setup (Recommended)

### 1. Configure Environment

```bash
# Copy environment template
cp .env.example .env

# Edit .env and set your connection string
nano .env  # or use your preferred editor
```

Add your Lakebase connection string:
```
LAKEBASE_CONNECTION_STRING=postgresql://user:password@host:5432/database
```

### 2. Run Setup Script

```bash
chmod +x setup.sh
./setup.sh
```

This script will:
* ✅ Install UV if not present
* ✅ Install all dependencies with `uv pip install`
* ✅ Initialize database tables and indexes

### 3. Start the API

```bash
python app.py
```

### 4. Sync Weather Data

```bash
curl -X POST http://localhost:5000/weather/sync \
  -H "Content-Type: application/json" \
  -d '{"locations": ["Chicago, IL", "Austin, TX"]}'
```

### 5. Generate Embeddings

```bash
python scripts/ingest_weather_embeddings.py
```

### 6. Search!

```bash
curl -X POST http://localhost:5000/weather/search \
  -H "Content-Type: application/json" \
  -d '{"query": "flash flood risk", "top_k": 5}'
```

---

## Option 2: Manual Setup

### 1. Install UV

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

### 2. Configure Environment

```bash
cp .env.example .env
# Edit .env with your Lakebase connection string
```

### 3. Install Dependencies

```bash
uv pip install -r requirements.txt
```

**Why UV?**
* ⚡ **10-100x faster** than pip
* 🔒 Built in Rust for performance and reliability
* 🎯 Drop-in replacement: `uv pip install` works exactly like `pip install`

### 4. Initialize Database

```bash
python lakebase.py
```

### 5. Follow Steps 3-6 from Option 1 above

---

## Testing Commands

```bash
# Health check
curl http://localhost:5000/health

# Sync with state alerts
curl -X POST http://localhost:5000/weather/sync \
  -H "Content-Type: application/json" \
  -d '{
    "locations": ["Chicago, IL", "Miami, FL"],
    "states_for_alerts": ["IL", "FL"],
    "limit": 50
  }'

# Search with source type filter
curl -X POST http://localhost:5000/weather/search \
  -H "Content-Type: application/json" \
  -d '{
    "query": "severe thunderstorm warning",
    "top_k": 3,
    "source_type": "alert"
  }'
```

---

## Troubleshooting

### "Module not found" errors
```bash
# Reinstall dependencies
uv pip install -r requirements.txt --force-reinstall
```

### "Connection refused" to Lakebase
* Check your `.env` file has the correct `LAKEBASE_CONNECTION_STRING`
* Verify the Lakebase instance is running
* Test connection: `psql $LAKEBASE_CONNECTION_STRING -c "SELECT 1;"`

### "pgvector extension not available"
* Contact your Lakebase admin to enable pgvector extension
* Or run: `psql $LAKEBASE_CONNECTION_STRING -c "CREATE EXTENSION IF NOT EXISTS vector;"`

### Embedding model download slow
* First run downloads ~90MB model from HuggingFace
* Subsequent runs use cached model
* Progress appears in console during download

---

## What's Next?

* 📖 Read [README_WEATHER.md](README_WEATHER.md) for architecture details
* 🔧 Customize chunking parameters in `.env`
* 🌐 Add more cities to `weather_client.py`'s `CITY_COORDS` dict
* 🚀 Deploy to production with proper authentication
* 📊 Build a frontend dashboard for weather search

---

## Quick Reference

| Component | File | Purpose |
|-----------|------|----------|
| API Server | `app.py` | Flask REST endpoints |
| Data Harvester | `weather_client.py` | Fetch from NWS API |
| Database | `lakebase.py` | Schema & connections |
| Embeddings | `scripts/ingest_weather_embeddings.py` | Vectorization |
| Setup | `setup.sh` | Automated installation |

**API Endpoints:**
* `POST /weather/sync` - Harvest weather data
* `POST /weather/search` - Semantic search
* `GET /health` - Health check

---

🎉 **Happy weather searching!**
