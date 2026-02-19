#!/bin/bash

# Configuration
KEYWORDS="hiking,yoga,fitness,jewelry,camping"
TARGET=100
SCRAPER_WORKERS=5
UPLOADER_WORKERS=50

# Create a logs directory if it doesn't exist
mkdir -p logs

echo "🚀 Starting Parallel Ad Intelligence Pipeline..."
echo "📂 Scraper logs: tail -f logs/scraper.log"
echo "📂 Uploader logs: tail -f logs/uploader.log"

# 1. Start the Scraper in the background
nohup python3 test_hybrid_crawler.py --keywords "$KEYWORDS" --target "$TARGET" --workers "$SCRAPER_WORKERS" > logs/scraper.log 2>&1 &
SCRAPER_PID=$!
echo "✅ Scraper started (PID: $SCRAPER_PID)"

# 2. Wait 30 seconds for the first batch of data
echo "⏳ Waiting 30s for initial data..."
sleep 30

# 3. Start the Uploader in the background
nohup python3 b2_uploader.py --workers "$UPLOADER_WORKERS" > logs/uploader.log 2>&1 &
UPLOADER_PID=$!
echo "✅ Uploader started (PID: $UPLOADER_PID)"

echo "--------------------------------------------------------"
echo "To watch the Scraper logs, run: tail -f logs/scraper.log"
echo "To watch the Uploader logs, run: tail -f logs/uploader.log"
echo "--------------------------------------------------------"

# Wait for scraper to finish
wait $SCRAPER_PID
echo "🏁 Scraper finished. Running final upload catch-up..."

# Final uploader run to ensure everything is synced
python3 b2_uploader.py --workers "$UPLOADER_WORKERS" >> logs/uploader.log 2>&1

echo "✨ All tasks complete!"
