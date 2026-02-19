#!/bin/bash
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"
echo "Starting scraper from: $(pwd)"
echo "---"
python3 test_hybrid_crawler.py --keywords "hiking,yoga,fitness,jewelry,camping" --target 500 --workers 10
echo "---"
echo "SCRAPER FINISHED OR CRASHED. Check output above."
echo "Press Enter to close this window."
read
