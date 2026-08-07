#!/usr/bin/env python3
"""
Database Initialization Script for Weather Intelligence System
Runs the schema creation commands from lakebase.py
"""

import os
import sys
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

conn_str = os.getenv('LAKEBASE_CONNECTION_STRING')
if not conn_str:
    print("❌ Error: LAKEBASE_CONNECTION_STRING not found in .env")
    sys.exit(1)

print("🗄️  Initializing Lakebase Database Schema...")
print("=" * 60)
print(f"\n🔗 Connection: {conn_str.split('@')[1].split('?')[0]}")

try:
    import psycopg2
    from psycopg2.extras import RealDictCursor
    
    conn = psycopg2.connect(conn_str)
    conn.autocommit = True
    cursor = conn.cursor()
    
    # Test connection
    print("\n✓ Connection successful!")
    
    # Enable pgvector
    print("\n📦 Enabling pgvector extension...")
    cursor.execute("CREATE EXTENSION IF NOT EXISTS vector;")
    print("   ✓ Done")
    
    # Create weather_documents table
    print("\n📋 Creating weather_documents table...")
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS weather_documents (
            id TEXT PRIMARY KEY,
            location TEXT NOT NULL,
            source_type TEXT NOT NULL CHECK (source_type IN ('alert', 'forecast', 'hourly')),
            headline TEXT,
            event TEXT,
            narrative_text TEXT NOT NULL,
            issued_at TIMESTAMP,
            effective_at TIMESTAMP,
            payload JSONB,
            synced_at TIMESTAMP DEFAULT NOW()
        );
    """)
    print("   ✓ Done")
    
    # Create indexes
    print("\n🔍 Creating indexes...")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_weather_docs_location ON weather_documents(location);")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_weather_docs_source ON weather_documents(source_type);")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_weather_docs_issued ON weather_documents(issued_at DESC);")
    print("   ✓ Done")
    
    # Create weather_embeddings table
    print("\n🔢 Creating weather_embeddings table...")
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS weather_embeddings (
            id SERIAL PRIMARY KEY,
            document_id TEXT NOT NULL REFERENCES weather_documents(id) ON DELETE CASCADE,
            chunk_index INTEGER NOT NULL,
            chunk_text TEXT NOT NULL,
            embedding vector(384) NOT NULL,
            model_name TEXT NOT NULL DEFAULT 'sentence-transformers/all-MiniLM-L6-v2',
            created_at TIMESTAMP DEFAULT NOW(),
            UNIQUE(document_id, chunk_index)
        );
    """)
    print("   ✓ Done")
    
    # Create embedding indexes
    print("\n🔗 Creating embedding indexes...")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_weather_emb_doc_id ON weather_embeddings(document_id);")
    print("   ✓ Document ID index created")
    
    print("\n🎯 Creating HNSW vector index (this may take a moment)...")
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_weather_embeddings_vector_hnsw
        ON weather_embeddings USING hnsw (embedding vector_cosine_ops);
    """)
    print("   ✓ HNSW index created")
    
    # Verify
    print("\n📊 Verifying schema...")
    cursor.execute("""
        SELECT table_name 
        FROM information_schema.tables 
        WHERE table_schema = 'public' 
        AND table_name IN ('weather_documents', 'weather_embeddings')
        ORDER BY table_name;
    """)
    tables = cursor.fetchall()
    for table in tables:
        print(f"   ✓ {table[0]}")
    
    cursor.close()
    conn.close()
    
    print("\n" + "=" * 60)
    print("✅ Database initialization complete!")
    print("\n📊 Schema Summary:")
    print("   • weather_documents: Raw weather data")
    print("   • weather_embeddings: 384-dim vectors")
    print("   • pgvector: Enabled")
    print("   • HNSW index: Cosine similarity search")
    print("=" * 60)
    
except Exception as e:
    print(f"\n❌ Error: {e}")
    sys.exit(1)
