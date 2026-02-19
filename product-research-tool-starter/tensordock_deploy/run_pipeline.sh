#!/bin/bash

# Configuration
KEYWORDS="hiking,yoga,fitness,jewelry,camping"
TARGET=500
SCRAPER_WORKERS=10
UPLOADER_WORKERS=50

echo "🚀 Starting Parallel Ad Intelligence Pipeline (Screen Mode)..."
echo "--------------------------------------------------------"
echo "This script uses 'screen' to run processes in the background."
echo "No log files will be created on disk."
echo "--------------------------------------------------------"

# Check if screen is installed
if ! command -v screen &> /dev/null
then
    echo "❌ 'screen' is not installed. Installing it now..."
    sudo apt-get update && sudo apt-get install -y screen
fi

# 1. Start Scraper in a screen session named 'scraper'
# Added 'cd' to the current directory of the script
# Added 'which python3' to confirm path
# Added 'ls' to confirm files are present
screen -dmS scraper bash -c "cd \"$(dirname \"$0\")\"; echo \"Current Dir: \$(pwd)\"; ls -l test_hybrid_crawler.py; which python3; python3 test_hybrid_crawler.py --keywords '$KEYWORDS' --target $TARGET --workers $SCRAPER_WORKERS; echo '---'; echo 'SCRAPER STOPPED'; exec bash"
echo "✅ Scraper started in screen 'scraper'"

# 2. Start Uploader in a screen session named 'uploader' (with 30s delay)
screen -dmS uploader bash -c "sleep 30; cd \"$(dirname \"$0\")\"; python3 b2_uploader.py --workers $UPLOADER_WORKERS; echo '---'; echo 'UPLOADER STOPPED'; exec bash"
echo "✅ Uploader started in screen 'uploader'"

echo "--------------------------------------------------------"
echo "To SEE your scraper logs (like before): screen -r scraper"
echo "To SEE your uploader logs:             screen -r uploader"
echo "To EXIT the view (keep it running):    Press Ctrl+A then D"
echo "--------------------------------------------------------"
