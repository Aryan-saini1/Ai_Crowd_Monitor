#!/bin/bash
# Quick start script for Crowd Analysis Web Interface

echo "🚀 Starting Crowd Analysis System..."
echo ""

# Check if virtual environment exists
if [ ! -d "venv" ]; then
    echo "❌ Virtual environment not found!"
    echo "Please run the setup first."
    exit 1
fi

# Activate virtual environment
source venv/bin/activate

# Check if Flask is installed
if ! python -c "import flask" 2>/dev/null; then
    echo "📦 Installing Flask..."
    pip install flask
fi

# Kill any existing server on port 3000
echo "🔍 Checking for existing server..."
lsof -ti:3000 | xargs kill -9 2>/dev/null

# Start server
echo "✅ Starting server on http://localhost:3000"
echo ""
echo "📊 Dashboard features:"
echo "   - Upload video files (drag & drop)"
echo "   - Real-time processing with progress tracking"
echo "   - View heatmaps and movement analysis"
echo "   - Export complete results as ZIP"
echo ""
echo "🌐 Opening browser..."
echo "   (If browser doesn't open, visit: http://localhost:3000)"
echo ""
echo "⚠️  Press Ctrl+C to stop the server"
echo ""

# Open browser after 2 seconds
(sleep 2 && open http://localhost:3000) &

# Start Flask server
python app.py
