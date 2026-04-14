#!/bin/bash
# MagBot Robotics Dashboard - Quick Start Script

echo "🚀 MagBot Setup & Launch"
echo "======================================"

# Navigate to project directory
cd "$(dirname "$0")" || exit

# Check if venv exists
if [ ! -d "venv" ]; then
    echo "📦 Creating Python virtual environment..."
    python3 -m venv venv
fi

# Activate virtual environment
echo "✅ Activating virtual environment..."
source venv/bin/activate

# Install dependencies
echo "📚 Installing required packages..."
pip install -r requirements.txt --quiet

# Run the Flask app
echo ''
echo "🔧 Starting Flask Application..."
echo "🌐 Dashboard will be available at: http://localhost:5000"
echo "⏹  Press Ctrl+C to stop"
echo ''

python app.py
