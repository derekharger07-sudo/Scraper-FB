#!/bin/bash

echo "Starting Parallel Ad Intelligence Pipeline..."
echo "--------------------------------------------------------"

# Check if screen is installed
if ! command -v screen &> /dev/null; then
    echo "Installing screen..."
    sudo apt-get update && sudo apt-get install -y screen
fi

# Kill any old sessions with the same names
screen -S scraper -X quit 2>/dev/null
screen -S uploader -X quit 2>/dev/null

# Get the directory where this script lives
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

# Start scraper and uploader as separate screen sessions
screen -dmS scraper "$SCRIPT_DIR/start_scraper.sh"
screen -dmS uploader "$SCRIPT_DIR/start_uploader.sh"

# Verify they actually started
sleep 1
echo ""
echo "Active screens:"
screen -ls
echo ""
echo "--------------------------------------------------------"
echo "To watch SCRAPER:  screen -r scraper"
echo "To watch UPLOADER: screen -r uploader"
echo "To exit a view without stopping: Ctrl+A then D"
echo "--------------------------------------------------------"
