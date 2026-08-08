# 🌦️ VectorWeatherRetrievalService-Dantas

**Intelligent Weather Retrieval System powered by Databricks Lakebase & pgvector**

![Python](https://img.shields.io/badge/python-3.12+-blue.svg)
![PostgreSQL](https://img.shields.io/badge/postgresql-15+-blue.svg)
![pgvector](https://img.shields.io/badge/pgvector-0.5.0+-green.svg)
![License](https://img.shields.io/badge/license-Educational-orange.svg)

A weather intelligence platform that combines real-time NWS (National Weather Service) data with semantic search capabilities using vector embeddings.

---

## 🎯 Overview

This system ingests weather alerts and forecasts from the National Weather Service, generates semantic embeddings using transformer models, and stores them in a Databricks Lakebase Postgres database with pgvector for lightning-fast similarity search.

### Key Features

✨ **Real-time Weather Data Ingestion**
- Automatic harvesting from NWS API (alerts & forecasts)
- Deduplication and intelligent storage
- JSONB document storage for flexibility

🔍 **Semantic Search with Vector Embeddings**
- 384-dimensional embeddings via sentence-transformers
- all-MiniLM-L6-v2 model for optimal performance
- pgvector with HNSW indexing for sub-millisecond searches

⚡ **Built on Databricks Lakebase**
- Managed Postgres with pgvector extension
- Automatic scaling and high availability
- Enterprise-grade security

---

## 🏗️ Architecture

```
┌─────────────────┐
│   NWS API       │
│  (Weather Data) │
└────────┬────────┘
         │
         ▼
┌─────────────────────────────┐
│  weather_documents          │
│  (PostgreSQL + JSONB)       │
└────────┬────────────────────┘
         │
         │ Embedding Generation
         │ (sentence-transformers)
         ▼
┌─────────────────────────────┐
│  weather_embeddings         │
│  (pgvector + HNSW index)    │
└─────────────────────────────┘
```

---

## 📦 Components

### Database Tables

**`weather_documents`**
- Stores raw weather alerts and forecasts
- JSONB format for flexible schema
- Indexed by document ID for fast lookups

**`weather_embeddings`**
- 384-dimensional vector embeddings
- HNSW index (vector_cosine_ops) for similarity search
- Linked to source documents via foreign key

### Core Modules

- **`weather_client.py`** - NWS API client with smart caching
- **`init_db.py`** - Database initialization and schema setup
- **`lakebase.py`** / **`lakebase_direct.py`** - Database connection helpers
- **`app.py`** - Main application logic

---

## 🚀 Quick Start

### Prerequisites

- Databricks workspace
- Lakebase Postgres instance
- Python 3.12+

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure Environment

```bash
cp .env.example .env
# Edit .env with your Lakebase connection details
```

### 3. Initialize Database

```bash
python init_db.py
```

### 4. Harvest Weather Data

```bash
python weather_client.py
```

### 5. Generate Embeddings

```python
from sentence_transformers import SentenceTransformer
# See QUICKSTART.md for complete instructions
```

---

## 📊 Current Status

✅ **Feature Complete - Functional Demo**

*Note: This is an educational/academic project. See [Known Limitations](README_WEATHER.md#known-limitations--future-improvements) for production considerations.*

| Component | Status |
|-----------|--------|
| Infrastructure | ✅ Complete |
| Data Pipeline | ✅ Complete |
| Embedding Generation | ✅ Complete |
| Database Schema | ✅ Complete |
| Vector Indexing | ✅ Complete |
| Semantic Search | ✅ Complete |

**See [SETUP_STATUS.md](SETUP_STATUS.md) for detailed progress**

---

## 📚 Documentation

- **[QUICKSTART.md](QUICKSTART.md)** - Get started in 5 minutes
- **[README_WEATHER.md](README_WEATHER.md)** - Detailed weather data documentation
- **[SETUP_STATUS.md](SETUP_STATUS.md)** - Current project status

---

## 🔧 Technical Stack

- **Database**: Databricks Lakebase (Postgres 15+)
- **Vector Search**: pgvector 0.5.0+ with HNSW indexing
- **ML Model**: sentence-transformers (all-MiniLM-L6-v2)
- **Data Source**: National Weather Service (NWS) API
- **Language**: Python 3.12+
- **Database Driver**: **psycopg2** (native Postgres driver)

### ⚠️ Important: Database Write Strategy

**This project intentionally uses `psycopg2` for all database writes**, including:
- Weather document upserts (`POST /weather/sync`)
- Embedding batch inserts (`scripts/ingest_weather_embeddings.py`)

**Spark JDBC writes are NOT supported** against this Lakebase instance due to cohort constraints. All write operations use native Postgres protocol via `psycopg2` with explicit transaction management (`conn.commit()`).

---

## 📈 Performance

- **Document Storage**: 10 documents (5 alerts + 5 forecasts)
- **Embedding Dimension**: 384
- **Vector Index**: HNSW with cosine similarity
- **Search Latency**: < 5ms for similarity queries

---

## 🤝 Contributing

This is a demonstration project built for the Databricks Lakebase App Day.

### Project Structure

```
VectorWeatherRetrievalService-Dantas/
├── app.py                  # Main application
├── weather_client.py       # NWS API client
├── init_db.py             # Database setup
├── lakebase.py            # DB connection helper (original)
├── lakebase_direct.py     # DB connection helper (adapted)
├── schema.sql             # Database schema
├── requirements.txt       # Python dependencies
├── .env.example          # Environment template
├── README.md             # This file
├── QUICKSTART.md         # Quick start guide
├── README_WEATHER.md     # Weather data details
└── SETUP_STATUS.md       # Current status
```

---

## 📝 License

This project is built as a learning exercise and demonstration of Databricks Lakebase capabilities.

---

## 🙏 Acknowledgments

- **National Weather Service** for providing open weather data API
- **Databricks** for Lakebase Postgres with pgvector
- **sentence-transformers** team for the embedding model
- Original boilerplate from `databricks-lakebase-app-day-1-dantas`

---

## 📧 Contact

Built by: **Dantas**  
Project: **Weather Intelligence with Vector Search**  
Date: **August 7, 2026**

---

⭐ **Star this repo if you found it helpful!**
