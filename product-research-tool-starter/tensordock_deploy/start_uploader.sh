#!/bin/bash
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"
echo "Waiting 30 seconds for scraper to generate data..."
sleep 30
echo "Starting uploader from: $(pwd)"
echo "---"
python3 b2_uploader.py --workers 50
echo "---"
echo "UPLOADER FINISHED OR CRASHED. Check output above."
echo "Press Enter to close this window."
read
