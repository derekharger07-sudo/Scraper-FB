#!/usr/bin/env python3
import subprocess
import sys
import time
import os

def run_command(cmd):
    print(f"🚀 Running: {' '.join(cmd)}")
    return subprocess.Popen(cmd)

def main():
    # Configuration
    keywords = "hiking,yoga,fitness,jewelry,camping"
    target = 100
    workers_scraper = 10
    workers_uploader = 50
    
    # 1. Start the Scraper
    scraper_cmd = [
        "python3", "test_hybrid_crawler.py",
        "--keywords", keywords,
        "--target", str(target),
        "--workers", str(workers_scraper)
    ]
    
    scraper_proc = run_command(scraper_cmd)
    
    print("⏳ Waiting for scraper to start and generate some data...")
    time.sleep(30) # Wait 30s for the first batch of JSON
    
    # 2. Start the Uploader (Running in parallel)
    uploader_cmd = [
        "python3", "b2_uploader.py",
        "--workers", str(workers_uploader)
    ]
    
    uploader_proc = run_command(uploader_cmd)
    
    print("✅ Both processes are now running in parallel!")
    
    # Wait for both to finish
    scraper_proc.wait()
    print("🏁 Scraper finished. Giving uploader time to catch up...")
    
    # Run uploader one last time to catch the final batch
    final_uploader = subprocess.run(uploader_cmd)
    
    print("✨ All tasks complete!")

if __name__ == "__main__":
    main()
