import json
import asyncio
import os
import sys
import time
from pathlib import Path

# Add project root to sys.path
project_root = Path(__file__).parent.parent
sys.path.append(str(project_root))

from tensordock_deploy.landing_page_enricher import (
    enrich_ad, 
    calculate_score
)
from playwright.async_api import async_playwright

async def process_pipeline(input_file: str, workers: int = 10):
    if not Path(input_file).exists():
        print(f"❌ Input file {input_file} not found!")
        return

    print(f"🔄 Loading raw ads from {input_file}...")
    with open(input_file, 'r') as f:
        data = json.load(f)
    
    ads = data.get("ads", [])
    if not ads:
        print("❌ No ads found in input file.")
        return

    stats = {"enriched": 0, "errors": 0, "skipped": 0, "total": len(ads)}
    print(f"🚀 Enriching {len(ads)} ads with {workers} workers...")
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36")
        semaphore = asyncio.Semaphore(workers)
        
        tasks = [enrich_ad(context, ad, semaphore, stats) for ad in ads]
        enriched_ads = await asyncio.gather(*tasks)
        await browser.close()

    # Update data with enriched ads
    data["ads"] = enriched_ads
    
    output_file = input_file.replace(".json", "_enriched.json")
    with open(output_file, 'w') as f:
        json.dump(data, f, indent=2)
    
    print(f"✅ Enrichment complete! Saved to {output_file}")
    print(f"📊 Stats: Enriched: {stats['enriched']}, Errors: {stats['errors']}, Skipped: {stats['skipped']}")

if __name__ == "__main__":
    # Example usage for testing or manual trigger
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--workers", type=int, default=10)
    args = parser.parse_args()
    
    asyncio.run(process_pipeline(args.input, args.workers))
