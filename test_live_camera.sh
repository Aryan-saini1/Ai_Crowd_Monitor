#!/bin/bash
# Test script for Live Camera functionality

echo "================================"
echo "Live Camera Feature Test Script"
echo "================================"
echo ""

# Check if virtual environment exists
if [ -d "venv" ]; then
    echo "✓ Virtual environment found"
    source venv/bin/activate
else
    echo "✗ Virtual environment not found"
    echo "Please create one with: python -m venv venv"
    exit 1
fi

# Check required files
echo ""
echo "Checking required files..."

FILES=(
    "app.py"
    "templates/index.html"
    "static/script.js"
    "static/style.css"
    "YOLOv4-tiny/yolov4-tiny.weights"
    "YOLOv4-tiny/yolov4-tiny.cfg"
    "model_data/mars-small128.pb"
)

for file in "${FILES[@]}"; do
    if [ -f "$file" ]; then
        echo "✓ $file"
    else
        echo "✗ $file (MISSING)"
    fi
done

# Check required Python packages
echo ""
echo "Checking required packages..."

PACKAGES=(
    "flask"
    "opencv-python"
    "numpy"
    "werkzeug"
)

for package in "${PACKAGES[@]}"; do
    if python -c "import ${package//-/_}" 2>/dev/null; then
        echo "✓ $package"
    else
        echo "✗ $package (NOT INSTALLED)"
    fi
done

echo ""
echo "================================"
echo "Test Complete!"
echo "================================"
echo ""
echo "To start the application:"
echo "  source venv/bin/activate"
echo "  python app.py"
echo ""
echo "Then visit: http://localhost:3000"
echo ""
echo "Features Available:"
echo "  1. Upload Video (original feature)"
echo "  2. Live Camera (NEW!)"
echo "     - Real-time detection"
echo "     - Live alerts"
echo "     - Real-time statistics"
echo "     - Session reports"
echo ""
