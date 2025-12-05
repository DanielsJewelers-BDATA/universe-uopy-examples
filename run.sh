#!/bin/bash
# Quick start script for Universe Database Examples

echo "=========================================="
echo "Universe Database Examples"
echo "=========================================="
echo ""
echo "Select an application to run:"
echo ""
echo "  1) SLSP Manager (Simple Example - Port 5001)"
echo "  2) MA030 Employee Manager (Complex Example - Port 5002)"
echo "  3) Run Both Applications"
echo ""
read -p "Enter your choice (1-3): " choice
echo ""

case $choice in
    1)
        echo "Starting SLSP Manager..."
        echo ""
        uv run python slsp_manager.py
        ;;
    2)
        echo "Starting MA030 Employee Manager..."
        echo ""
        cd examples/02-complex-application
        uv run python MA030.py
        ;;
    3)
        echo "Starting both applications..."
        echo ""
        echo "SLSP Manager will run on http://localhost:5001"
        echo "MA030 Employee Manager will run on http://localhost:5002"
        echo ""
        echo "Press Ctrl+C to stop both applications"
        echo ""
        # Start SLSP Manager in background
        uv run python slsp_manager.py &
        SLSP_PID=$!
        # Start MA030 in background
        (cd examples/02-complex-application && uv run python MA030.py) &
        MA030_PID=$!
        # Wait for both processes
        wait $SLSP_PID $MA030_PID
        ;;
    *)
        echo "Invalid choice. Please run the script again and select 1, 2, or 3."
        exit 1
        ;;
esac
