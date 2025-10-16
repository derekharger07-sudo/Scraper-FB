#!/usr/bin/env python3
"""
🔄 ONE-TIME BACKFILL SCRIPT - Advertiser Ad Portfolio Scraper

This script extracts all advertiser page_ids from existing ads in the database
and scrapes their complete ad portfolios from Facebook Ad Library.

⚠️ This is a TEMPORARY TOOL for one-time use only.
⚠️ It will NOT be integrated into the main scraper.

Usage:
    python backfill_advertiser_ads.py

What it does:
1. Queries all existing ads from database
2. Extracts unique advertiser URLs
3. Converts URLs to page_ids
4. Scrapes ALL ads from each advertiser's Ad Library
5. Saves new ads to database (skips duplicates)
"""

import asyncio
import sys
from pathlib import Path
from typing import List, Dict, Any, Set
from datetime import datetime

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

from app.db import Session, engine
from app.db.models import AdCreative
from sqlmodel import select
from playwright.async_api import async_playwright
from app.config import CHROMIUM_BIN
from app.workers.run_test_scraper import (
    extract_page_id_from_url,
    scrape_advertiser_all_ads,
    parse_ad_start_date,
    creative_fingerprint,
    extract_ads_from_page,
    accept_cookies_if_present
)
from app.db.repo import save_ads
from app.scoring.ad_scoring import score_ad

# Configuration
MAX_ADVERTISERS = None  # Set to a number (e.g., 50) to limit for testing, None for all
VERBOSE = True  # Set to False to reduce output


async def main():
    """Main backfill process."""
    
    print("=" * 80)
    print("🔄 ADVERTISER AD PORTFOLIO BACKFILL SCRIPT")
    print("=" * 80)
    print()
    print("⚠️  This is a ONE-TIME backfill script")
    print("⚠️  It will scrape ALL ads from advertisers in your database")
    print()
    
    # Step 1: Extract unique advertiser URLs from database
    print("📊 Step 1: Extracting advertiser URLs from database...")
    
    with Session(engine) as session:
        # Query all ads with advertiser URLs in raw JSON
        stmt = select(AdCreative)
        all_ads = session.exec(stmt).all()
        
        print(f"   Found {len(all_ads)} total ads in database")
        
        # Extract unique (page_id, advertiser_name, advertiser_url) tuples
        advertiser_map = {}  # page_id -> (name, url, search_query, country)
        
        for ad in all_ads:
            if ad.raw and isinstance(ad.raw, dict):
                advertiser_url = ad.raw.get("advertiser_url")
                advertiser_name = ad.account_name or ad.raw.get("advertiser_name", "Unknown")
                
                if advertiser_url:
                    page_id = extract_page_id_from_url(advertiser_url)
                    
                    if page_id and page_id not in advertiser_map:
                        advertiser_map[page_id] = {
                            "name": advertiser_name,
                            "url": advertiser_url,
                            "search_query": ad.search_query or "backfill",
                            "country": ad.country or "US"
                        }
        
        print(f"   ✅ Found {len(advertiser_map)} unique advertisers")
        print()
    
    if not advertiser_map:
        print("❌ No advertisers found in database. Exiting.")
        return
    
    # Limit advertisers if configured
    advertisers_to_scrape = list(advertiser_map.items())
    if MAX_ADVERTISERS:
        advertisers_to_scrape = advertisers_to_scrape[:MAX_ADVERTISERS]
        print(f"🔧 Limiting to first {MAX_ADVERTISERS} advertisers for testing")
        print()
    
    # Step 2: Scrape ads from each advertiser
    print(f"🎯 Step 2: Scraping ads from {len(advertisers_to_scrape)} advertisers...")
    print(f"   (This may take 10-30 minutes)")
    print()
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            executable_path=CHROMIUM_BIN if CHROMIUM_BIN else None
        )
        context = await browser.new_context()
        page = await context.new_page()
        
        total_new_ads = 0
        total_duplicate_ads = 0
        processed_count = 0
        
        for page_id, info in advertisers_to_scrape:
            processed_count += 1
            advertiser_name = info["name"]
            
            print(f"\n[{processed_count}/{len(advertisers_to_scrape)}] 🏢 {advertiser_name} (page_id: {page_id})")
            
            # Create original_ad dict for metadata
            original_ad = {
                "search_query": info["search_query"],
                "country": info["country"]
            }
            
            try:
                # Scrape all ads from this advertiser
                advertiser_ads = await scrape_advertiser_all_ads(
                    page, 
                    page_id, 
                    advertiser_name, 
                    original_ad
                )
                
                if not advertiser_ads:
                    print(f"   ⏭️  No ads found, skipping...")
                    continue
                
                # Process and save ads
                new_count = 0
                duplicate_count = 0
                
                for ad in advertiser_ads:
                    # Add date parsing and hash
                    if ad.get("started_running_on"):
                        start_date, days_running = parse_ad_start_date(ad["started_running_on"])
                        ad["started_running_on"] = start_date
                        ad["days_running"] = days_running
                    
                    ad["creative_hash"] = creative_fingerprint(ad)
                    ad["page_id"] = page_id
                    
                    # Score the ad
                    ad_scored = score_ad(ad)
                    
                    # Check if it's a duplicate (already in database)
                    if ad_scored.get("creative_hash"):
                        with Session(engine) as session:
                            existing = session.exec(
                                select(AdCreative).where(
                                    AdCreative.creative_hash == ad_scored["creative_hash"]
                                )
                            ).first()
                            
                            if existing:
                                duplicate_count += 1
                                continue
                    
                    # Save new ad
                    save_ads([ad_scored])
                    new_count += 1
                
                total_new_ads += new_count
                total_duplicate_ads += duplicate_count
                
                print(f"   ✅ Saved {new_count} new ads ({duplicate_count} duplicates skipped)")
                
            except Exception as e:
                print(f"   ❌ Error: {e}")
                continue
        
        await browser.close()
    
    # Final summary
    print()
    print("=" * 80)
    print("✅ BACKFILL COMPLETE")
    print("=" * 80)
    print(f"   Advertisers processed: {processed_count}/{len(advertisers_to_scrape)}")
    print(f"   New ads added: {total_new_ads}")
    print(f"   Duplicates skipped: {total_duplicate_ads}")
    print()
    print("🎉 Your database now contains complete ad portfolios from all advertisers!")
    print()


if __name__ == "__main__":
    asyncio.run(main())
