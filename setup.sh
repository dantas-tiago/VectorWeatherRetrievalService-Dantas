#!/bin/bash

# Weather Intelligence System - Quick Setup Script
# Uses UV for fast package installation

set -e  # Exit on error

echo "====================================================="
echo " Weather Intelligence System - Setup"
echo "====================================================="
echo ""

# Check if uv is installed
if ! command -v uv &> /dev/null; then
    echo "⚠️  UV package installer not found."
    echo "📦 Installing UV..."
    curl -LsSf https://astral.sh/uv/install.sh | sh
    
    # Add uv to current shell path
    export PATH="$HOME/.cargo/bin:$PATH"
    
    if ! command -v uv &> /dev/null; then
        echo "❌ UV installation failed. Please install manually:"
        echo "   curl -LsSf https://astral.sh/uv/install.sh | sh"
        exit 1
    fi
    echo "✓ UV installed successfully"
    echo ""
else
    echo "✓ UV already installed"
    echo ""
fi

# Check for .env file
if [ ! -f ".env" ]; then
    echo "⚠️  .env file not found"
    echo "📝 Creating .env from .env.example..."
    
    if [ -f ".env.example" ]; then
        cp .env.example .env
        echo "✓ Created .env file"
        echo ""
        echo "⚠️  IMPORTANT: Edit .env and set your LAKEBASE_CONNECTION_STRING"
        echo "   Example: postgresql://user:password@host:5432/database"
        echo ""
        read -p "Press Enter when you've configured .env (or Ctrl+C to exit)..."
    else
        echo "❌ .env.example not found"
        exit 1
    fi
else
    echo "✓ .env file found"
    echo ""
fi

# Install dependencies with uv
echo "📦 Installing Python dependencies with UV..."
echo ""
uv pip install -r requirements.txt
echo ""
echo "✓ Dependencies installed"
echo ""

# Initialize database
echo "🗄️  Initializing Lakebase database..."
echo ""
python lakebase.py
echo ""
echo "✓ Database initialized"
echo ""

echo "====================================================="
echo "✅ Setup complete!"
echo "====================================================="
echo ""
echo "Next steps:"
echo ""
echo "1. Start the Flask API:"
echo "   python app.py"
echo ""
echo "2. Sync weather data:"
echo "   curl -X POST http://localhost:5000/weather/sync \\"
echo "     -H \"Content-Type: application/json\" \\"
echo "     -d '{\"locations\": [\"Chicago, IL\", \"Austin, TX\"]}'"
echo ""
echo "3. Generate embeddings:"
echo "   python scripts/ingest_weather_embeddings.py"
echo ""
echo "4. Test semantic search:"
echo "   curl -X POST http://localhost:5000/weather/search \\"
echo "     -H \"Content-Type: application/json\" \\"
echo "     -d '{\"query\": \"flash flood risk\", \"top_k\": 5}'"
echo ""
echo "====================================================="
