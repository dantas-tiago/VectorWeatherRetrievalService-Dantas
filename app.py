"""
Flask REST API for Weather Intelligence System.

Endpoints:
- POST /weather/sync - Harvest and sync weather data from NWS API
- POST /weather/search - Semantic search over weather embeddings
- GET /health - Health check
"""

from flask import Flask, request, jsonify
from flask_cors import CORS
import os
from datetime import datetime
from psycopg2.extras import execute_values, Json
from sentence_transformers import SentenceTransformer

from weather_client import WeatherClient
from lakebase import get_connection

app = Flask(__name__)
CORS(app)

# Load embedding model once at startup (singleton pattern)
print("Loading embedding model...")
EMBEDDING_MODEL_NAME = os.getenv('EMBEDDING_MODEL', 'sentence-transformers/all-MiniLM-L6-v2')
embedding_model = SentenceTransformer(EMBEDDING_MODEL_NAME)
print(f"✓ Loaded {EMBEDDING_MODEL_NAME}")

# Initialize weather client
weather_client = WeatherClient()


@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint."""
    return jsonify({
        'status': 'healthy',
        'service': 'Weather Intelligence API',
        'timestamp': datetime.now().isoformat()
    })


@app.route('/weather/sync', methods=['POST'])
def sync_weather():
    """
    Harvest weather data from NWS API and sync to Lakebase.
    
    Request body:
    {
        "locations": ["Chicago, IL", "Austin, TX"],
        "limit": 50,
        "include_hourly": false,
        "states_for_alerts": ["IL", "TX"]  # Optional: fetch alerts by state
    }
    
    Returns:
    {
        "synced_count": 42,
        "locations_processed": ["Chicago, IL", "Austin, TX"],
        "message": "Successfully synced 42 weather documents"
    }
    """
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({'error': 'Request body required'}), 400
        
        locations = data.get('locations', [])
        limit = data.get('limit', 50)
        include_hourly = data.get('include_hourly', False)
        states_for_alerts = data.get('states_for_alerts', [])
        
        if not locations and not states_for_alerts:
            return jsonify({'error': 'Either locations or states_for_alerts required'}), 400
        
        print(f"\n{'='*60}")
        print(f"Sync Request - Locations: {len(locations)}, Alerts: {len(states_for_alerts)}")
        print(f"{'='*60}")
        
        all_documents = []
        
        # Harvest location-based data (forecasts)
        for location in locations:
            print(f"\nProcessing: {location}")
            docs = weather_client.harvest_location(location, include_hourly=include_hourly)
            all_documents.extend(docs)
        
        # Harvest state-based alerts
        for state in states_for_alerts:
            print(f"\nFetching alerts for {state}...")
            alert_docs = weather_client.fetch_alerts(state=state, limit=limit)
            all_documents.extend(alert_docs)
            print(f"  ✓ {len(alert_docs)} alerts")
        
        if not all_documents:
            return jsonify({
                'synced_count': 0,
                'message': 'No weather documents found'
            })
        
        # Upsert into database
        print(f"\n\nUpserting {len(all_documents)} documents to Lakebase...")
        synced_count = upsert_documents(all_documents)
        
        print(f"✓ Sync complete: {synced_count} documents\n")
        
        return jsonify({
            'synced_count': synced_count,
            'locations_processed': locations,
            'states_processed': states_for_alerts,
            'message': f'Successfully synced {synced_count} weather documents'
        })
    
    except Exception as e:
        print(f"\n❌ Error in /weather/sync: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/weather/search', methods=['POST'])
def search_weather():
    """
    Semantic search over weather embeddings.
    
    Request body:
    {
        "query": "flash flood risk this weekend",
        "top_k": 5,
        "source_type": "alert"  # Optional filter: "alert", "forecast", or "hourly"
    }
    
    Returns:
    {
        "query": "flash flood risk this weekend",
        "results": [
            {
                "document_id": "abc123...",
                "location": "Chicago, IL",
                "source_type": "alert",
                "headline": "Flash Flood Warning",
                "chunk_text": "A Flash Flood Warning means...",
                "similarity": 0.87,
                "issued_at": "2026-08-07T10:30:00Z"
            },
            ...
        ],
        "result_count": 5
    }
    """
    try:
        data = request.get_json()
        
        if not data or 'query' not in data:
            return jsonify({'error': 'query parameter required'}), 400
        
        query = data['query']
        
        # Validate query is not empty string
        if not query or not query.strip():
            return jsonify({'error': 'query cannot be empty'}), 400
        
        top_k = data.get('top_k', 5)
        source_type = data.get('source_type')  # Optional filter
        
        # Validate top_k bounds
        top_k = max(1, min(top_k, 20))
        
        print(f"\nSearch query: '{query}' (top_k={top_k})")
        
        # Embed the query and convert to string for pgvector
        query_embedding = embedding_model.encode(query).tolist()
        query_embedding_str = str(query_embedding)
        
        # Build SQL with optional source_type filter
        sql = """
            SELECT 
                e.document_id,
                d.location,
                d.source_type,
                d.headline,
                d.event,
                d.narrative_text,
                e.chunk_text,
                e.chunk_index,
                d.issued_at,
                1 - (e.embedding <=> %s::vector) AS similarity
            FROM weather_embeddings e
            JOIN weather_documents d ON d.id = e.document_id
        """
        
        params = [query_embedding_str]
        
        if source_type:
            sql += " WHERE d.source_type = %s"
            params.append(source_type)
        
        sql += """
            ORDER BY e.embedding <=> %s::vector
            LIMIT %s
        """
        params.extend([query_embedding_str, top_k])
        
        # Execute search
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, params)
                results = cur.fetchall()
        
        # Format results
        formatted_results = []
        for row in results:
            formatted_results.append({
                'document_id': row['document_id'],
                'location': row['location'],
                'source_type': row['source_type'],
                'headline': row['headline'],
                'event': row['event'],
                'chunk_text': row['chunk_text'],
                'chunk_index': row['chunk_index'],
                'similarity': float(row['similarity']),
                'issued_at': row['issued_at'].isoformat() if row['issued_at'] else None
            })
        
        print(f"✓ Found {len(formatted_results)} results\n")
        
        return jsonify({
            'query': query,
            'top_k': top_k,
            'source_type_filter': source_type,
            'results': formatted_results,
            'result_count': len(formatted_results)
        })
    
    except Exception as e:
        print(f"\n❌ Error in /weather/search: {e}")
        
        # Check if it's an empty embeddings table
        if 'does not exist' in str(e).lower() or 'no such table' in str(e).lower():
            return jsonify({
                'error': 'Weather embeddings table not initialized. Run embedding ingestion first.',
                'hint': 'Execute scripts/ingest_weather_embeddings.py'
            }), 503
        
        return jsonify({'error': str(e)}), 500


def upsert_documents(documents: list) -> int:
    """
    Upsert weather documents into Lakebase.
    Uses INSERT ... ON CONFLICT DO UPDATE for deduplication.
    
    Args:
        documents: List of document dicts with keys:
            id, location, source_type, headline, event, narrative_text,
            issued_at, effective_at, payload
    
    Returns:
        Number of documents upserted
    """
    if not documents:
        return 0
    
    sql = """
        INSERT INTO weather_documents (
            id, location, source_type, headline, event, 
            narrative_text, issued_at, effective_at, payload, synced_at
        )
        VALUES %s
        ON CONFLICT (id) DO UPDATE SET
            location = EXCLUDED.location,
            source_type = EXCLUDED.source_type,
            headline = EXCLUDED.headline,
            event = EXCLUDED.event,
            narrative_text = EXCLUDED.narrative_text,
            issued_at = EXCLUDED.issued_at,
            effective_at = EXCLUDED.effective_at,
            payload = EXCLUDED.payload,
            synced_at = NOW()
    """
    
    values = [
        (
            doc['id'],
            doc['location'],
            doc['source_type'],
            doc.get('headline'),
            doc.get('event'),
            doc['narrative_text'],
            doc.get('issued_at'),
            doc.get('effective_at'),
            Json(doc['payload']),  # Json wrapper for native JSONB storage
            datetime.now()
        )
        for doc in documents
    ]
    
    with get_connection() as conn:
        with conn.cursor() as cur:
            execute_values(cur, sql, values)
            conn.commit()  # Critical: commit to persist the upsert
    
    return len(documents)


if __name__ == '__main__':
    port = int(os.getenv('FLASK_PORT', 5000))
    debug = os.getenv('FLASK_DEBUG', 'True').lower() == 'true'
    
    print("\n" + "="*60)
    print(" Weather Intelligence REST API")
    print("="*60)
    print(f"\n✓ Embedding model loaded: {EMBEDDING_MODEL_NAME}")
    print(f"✓ Starting Flask server on port {port}\n")
    print("Endpoints:")
    print("  POST /weather/sync    - Harvest and sync weather data")
    print("  POST /weather/search  - Semantic search")
    print("  GET  /health          - Health check")
    print("\n" + "="*60 + "\n")
    
    app.run(host='0.0.0.0', port=port, debug=debug)
