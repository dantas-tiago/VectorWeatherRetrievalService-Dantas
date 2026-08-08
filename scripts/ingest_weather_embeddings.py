#!/usr/bin/env python3
"""
Weather Embeddings Ingestion Script

Reads weather_documents, chunks narrative text, generates embeddings using
sentence-transformers/all-MiniLM-L6-v2 (384-dim), and writes to weather_embeddings
table in Lakebase via psycopg2.

Usage:
    python scripts/ingest_weather_embeddings.py

Environment:
    Requires LAKEBASE_CONNECTION_STRING in .env
"""

import sys
import os

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sentence_transformers import SentenceTransformer
from psycopg2.extras import execute_values
from lakebase import get_connection
from dotenv import load_dotenv
from typing import List, Dict
import time

# Load environment
load_dotenv()

# Chunking parameters
CHUNK_SIZE = int(os.getenv('CHUNK_SIZE', 800))
CHUNK_OVERLAP = int(os.getenv('CHUNK_OVERLAP', 100))
EMBEDDING_MODEL = os.getenv('EMBEDDING_MODEL', 'sentence-transformers/all-MiniLM-L6-v2')
BATCH_SIZE = 100  # Batch size for embedding generation
DB_BATCH_SIZE = 500  # Batch size for database inserts


def chunk_text(text: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> List[str]:
    """
    Split text into overlapping chunks using sliding window.
    
    Args:
        text: Text to chunk
        chunk_size: Maximum characters per chunk
        overlap: Number of overlapping characters between chunks
        
    Returns:
        List of text chunks
    """
    if len(text) <= chunk_size:
        return [text]
    
    chunks = []
    start = 0
    
    while start < len(text):
        end = start + chunk_size
        chunk = text[start:end]
        chunks.append(chunk)
        
        # Move start forward by (chunk_size - overlap)
        start += (chunk_size - overlap)
        
        # Stop if we're at the end
        if end >= len(text):
            break
    
    return chunks


def fetch_unembedded_documents() -> List[Dict]:
    """
    Fetch weather documents that don't have embeddings yet.
    
    Returns:
        List of document dicts with id and narrative_text
    """
    sql = """
        SELECT d.id, d.narrative_text, d.location, d.source_type
        FROM weather_documents d
        LEFT JOIN weather_embeddings e ON e.document_id = d.id
        WHERE e.document_id IS NULL
        ORDER BY d.synced_at DESC
    """
    
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
            return cur.fetchall()


def generate_embeddings_batch(texts: List[str], model: SentenceTransformer) -> List[List[float]]:
    """
    Generate embeddings for a batch of texts.
    
    Args:
        texts: List of text strings
        model: Loaded SentenceTransformer model
        
    Returns:
        List of embedding vectors (each is a list of floats)
    """
    embeddings = model.encode(texts, show_progress_bar=False)
    return embeddings.tolist()


def insert_embeddings_batch(embeddings_data: List[tuple]):
    """
    Batch insert embeddings into weather_embeddings table.
    
    Args:
        embeddings_data: List of tuples (document_id, chunk_index, chunk_text, embedding, model_name)
    """
    if not embeddings_data:
        return
    
    sql = """
        INSERT INTO weather_embeddings (
            document_id, chunk_index, chunk_text, embedding, model_name
        )
        VALUES %s
        ON CONFLICT (document_id, chunk_index) DO UPDATE SET
            chunk_text = EXCLUDED.chunk_text,
            embedding = EXCLUDED.embedding,
            model_name = EXCLUDED.model_name,
            created_at = NOW()
    """
    
    # Format embeddings as strings for pgvector
    formatted_data = [
        (
            doc_id,
            chunk_idx,
            chunk_text,
            str(embedding),  # Convert list to string representation
            model_name
        )
        for doc_id, chunk_idx, chunk_text, embedding, model_name in embeddings_data
    ]
    
    with get_connection() as conn:
        with conn.cursor() as cur:
            execute_values(
                cur, 
                sql, 
                formatted_data,
                template='(%s, %s, %s, %s::vector, %s)'
            )
            conn.commit()  # Critical: commit to persist embeddings


def main():
    print("\n" + "="*60)
    print(" Weather Embeddings Ingestion")
    print("="*60)
    print(f"\nConfiguration:")
    print(f"  Model: {EMBEDDING_MODEL}")
    print(f"  Chunk Size: {CHUNK_SIZE} chars")
    print(f"  Chunk Overlap: {CHUNK_OVERLAP} chars")
    print(f"  Embedding Batch Size: {BATCH_SIZE}")
    print(f"  DB Batch Size: {DB_BATCH_SIZE}")
    print("\n" + "="*60 + "\n")
    
    # Load embedding model
    print("Loading embedding model...")
    start_time = time.time()
    model = SentenceTransformer(EMBEDDING_MODEL)
    print(f"✓ Model loaded in {time.time() - start_time:.2f}s\n")
    
    # Fetch unembedded documents
    print("Fetching unembedded documents...")
    documents = fetch_unembedded_documents()
    
    if not documents:
        print("✓ No new documents to embed. All caught up!")
        return
    
    print(f"✓ Found {len(documents)} documents to embed\n")
    
    # Process documents
    total_chunks = 0
    embeddings_buffer = []
    
    for idx, doc in enumerate(documents, 1):
        doc_id = doc['id']
        narrative = doc['narrative_text']
        location = doc['location']
        
        # Chunk the narrative text
        chunks = chunk_text(narrative)
        total_chunks += len(chunks)
        
        print(f"[{idx}/{len(documents)}] {location[:40]:<40} | {len(chunks)} chunks")
        
        # Generate embeddings for all chunks
        embeddings = generate_embeddings_batch(chunks, model)
        
        # Prepare data for batch insert
        for chunk_idx, (chunk_text, embedding) in enumerate(zip(chunks, embeddings)):
            embeddings_buffer.append((
                doc_id,
                chunk_idx,
                chunk_text,
                embedding,
                EMBEDDING_MODEL
            ))
        
        # Flush buffer when it reaches DB_BATCH_SIZE
        if len(embeddings_buffer) >= DB_BATCH_SIZE:
            insert_embeddings_batch(embeddings_buffer)
            embeddings_buffer = []
    
    # Flush remaining embeddings
    if embeddings_buffer:
        insert_embeddings_batch(embeddings_buffer)
    
    print("\n" + "="*60)
    print(f"✅ Ingestion Complete!")
    print(f"   Documents processed: {len(documents)}")
    print(f"   Total chunks embedded: {total_chunks}")
    print(f"   Embedding dimension: 384")
    print("="*60 + "\n")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n⚠️  Ingestion interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
