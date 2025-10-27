#!/usr/bin/env python3
"""
🚀 FAST API-ONLY SCRAPER (Phase 1)

Gets ads from Facebook Marketing API with:
✅ Deep advertiser scraping
✅ Spam filters
✅ Permanent image/video URLs
❌ NO Chromium (no product details)

Run Phase 2 (chromium_enhancer.py) afterwards to add product details.
"""

import os
import sys
import logging
import argparse
import asyncio
from pathlib import Path
from typing import List, Dict, Any, Tuple
from datetime import datetime
import time

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

from app.workers.facebook_api_scraper import FacebookAdAPI, convert_api_ad_to_scraper_format
from app.db.repo import db_get_ad_by_hash, db_insert_ad, make_creative_hash
from sqlmodel import Session
from app.db.repo import engine
from app.db.models import AdCreative
import re

# Configuration
NUM_WORKERS = 5
MAX_CONCURRENT_KEYWORDS = 3
KEYWORDS_FILE = "keywords_246_full.txt"
LOGS_DIR = "logs"
MAX_RETRIES = 3
RETRY_DELAY = 0.5

# Features
ENABLE_DEEP_SCRAPING = True
ENABLE_R2_UPLOAD = False  # Optional - uploads media to R2

# Spam filters
ROMANCE_ADVERTISERS = [
    "dreame", "worth reading", "novels lover", "romance stories", 
    "happyday", "myno", "novelread", "webnovel", "goodnovel",
    "readink", "ficfun", "anystories", "moboreader", "bravonovel",
]

ROMANCE_KEYWORDS = [
    "novel", "chapter", "reader", "webnovel", "story app",
    "read now", "free chapters", "love story", "romance novel",
    "alpha", "luna", "werewolf", "vampire", "fated mate",
]

SPAM_DOMAINS = [
    "play.google.com", "apps.apple.com", "app.google.com",
    "itunes.apple.com", "walmart.com", "temu.com",
    "app.adjust.com", "/id15", "/id16", "mt=8",
]


def setup_logging(worker_id: int) -> logging.Logger:
    """Setup logging for worker."""
    os.makedirs(LOGS_DIR, exist_ok=True)
    
    logger = logging.getLogger(f'worker_{worker_id}')
    logger.setLevel(logging.INFO)
    
    fh = logging.FileHandler(f'{LOGS_DIR}/worker_{worker_id}.log')
    fh.setLevel(logging.INFO)
    
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    fh.setFormatter(formatter)
    logger.addHandler(fh)
    
    return logger


def should_skip_ad(ad: Dict[str, Any]) -> Tuple[bool, str]:
    """Apply spam filters."""
    landing_url = ad.get("landing_url", "").lower()
    account_name = ad.get("account_name", "").lower()
    caption = ad.get("caption", "").lower()
    
    # Filter 1: Facebook pages
    if "facebook.com" in landing_url or "fb.me" in landing_url:
        return (True, "Facebook landing page")
    
    # Filter 2: Romance novels
    for advertiser in ROMANCE_ADVERTISERS:
        if advertiser in account_name:
            return (True, f"Romance advertiser: {advertiser}")
    
    for keyword in ROMANCE_KEYWORDS:
        if keyword in account_name or keyword in caption or keyword in landing_url:
            return (True, f"Romance keyword: {keyword}")
    
    # Filter 3: App stores
    for domain in SPAM_DOMAINS:
        if domain in landing_url:
            return (True, f"App store/spam: {domain}")
    
    return (False, "")


async def process_keyword(keyword: str, worker_id: int, logger: logging.Logger) -> Dict[str, Any]:
    """Process a single keyword - API only, no Chromium."""
    try:
        logger.info(f"Processing keyword (API-only): '{keyword}'")
        
        api = FacebookAdAPI()
        all_ads = []
        scraped_advertisers = set()
        
        # Step 1: Get initial ads
        api_ads = api.search_ads(
            search_terms=keyword,
            ad_reached_countries='US',
            ad_active_status='ALL',
            limit=200
        )
        initial_ads = [convert_api_ad_to_scraper_format(ad) for ad in api_ads]
        logger.info(f"Retrieved {len(initial_ads)} initial ads")
        
        # Step 2: Deep scrape (if enabled)
        if ENABLE_DEEP_SCRAPING:
            for ad in initial_ads:
                page_id = ad.get('page_id')
                account_name = ad.get('account_name', 'Unknown')
                
                if page_id and page_id not in scraped_advertisers:
                    logger.info(f"Deep scraping: {account_name}")
                    
                    # Query all ads from this advertiser
                    advertiser_ads = api.search_ads(
                        search_page_ids=page_id,
                        ad_reached_countries='US',
                        ad_active_status='ALL',
                        limit=200
                    )
                    converted = [convert_api_ad_to_scraper_format(ad) for ad in advertiser_ads]
                    all_ads.extend(converted)
                    scraped_advertisers.add(page_id)
                    logger.info(f"Found {len(converted)} ads from {account_name}")
            
            # Add initial ads
            for ad in initial_ads:
                if ad.get('page_id') not in scraped_advertisers:
                    all_ads.append(ad)
        else:
            all_ads = initial_ads
        
        # Step 3: Apply spam filters
        filtered_ads = []
        for ad in all_ads:
            should_skip, reason = should_skip_ad(ad)
            if should_skip:
                logger.debug(f"Skipped: {reason}")
                continue
            filtered_ads.append(ad)
        
        logger.info(f"After filtering: {len(filtered_ads)} ads (removed {len(all_ads) - len(filtered_ads)})")
        
        # Step 4: Save to database (NO Chromium scraping!)
        saved_count = 0
        skipped_duplicates = 0
        
        for ad in filtered_ads:
            # Set placeholder product info (Chromium will fill this later)
            ad["product_name"] = None
            ad["product_price"] = None
            ad["platform_type"] = None
            ad["page_type"] = None
            ad["advertiser_favicon"] = None
            
            # Generate hash
            ad_hash = make_creative_hash(ad)
            if not ad_hash:
                continue
            
            # Check for duplicates
            with Session(engine) as session:
                existing = db_get_ad_by_hash(session, ad_hash)
                if existing:
                    skipped_duplicates += 1
                    continue
                
                # Insert new ad
                db_insert_ad(session, ad)
                saved_count += 1
                logger.info(f"Saved ad from '{ad.get('account_name')}' for '{keyword}'")
        
        logger.info(f"Keyword '{keyword}' complete: {saved_count} saved, {skipped_duplicates} duplicates")
        
        return {
            'keyword': keyword,
            'saved': saved_count,
            'duplicates': skipped_duplicates
        }
        
    except Exception as e:
        logger.error(f"Error processing '{keyword}': {e}")
        return {
            'keyword': keyword,
            'saved': 0,
            'duplicates': 0,
            'error': str(e)
        }


async def worker_thread(keywords: List[str], worker_id: int) -> List[Dict[str, Any]]:
    """Worker that processes keywords with bounded concurrency."""
    logger = setup_logging(worker_id)
    logger.info(f"Worker {worker_id} starting with {len(keywords)} keywords")
    
    results = []
    semaphore = asyncio.Semaphore(MAX_CONCURRENT_KEYWORDS)
    
    async def process_with_semaphore(kw: str) -> Dict[str, Any]:
        async with semaphore:
            return await process_keyword(kw, worker_id, logger)
    
    tasks = [process_with_semaphore(kw) for kw in keywords]
    keyword_results = await asyncio.gather(*tasks, return_exceptions=True)
    
    for i, result in enumerate(keyword_results):
        if isinstance(result, Exception):
            logger.error(f"Error for '{keywords[i]}': {result}")
            results.append({'keyword': keywords[i], 'saved': 0, 'duplicates': 0, 'error': str(result)})
        else:
            results.append(result)
    
    logger.info(f"Worker {worker_id} completed")
    return results


async def main():
    global MAX_CONCURRENT_KEYWORDS, ENABLE_DEEP_SCRAPING, ENABLE_R2_UPLOAD
    
    parser = argparse.ArgumentParser(description='Fast API-Only Scraper (Phase 1)')
    parser.add_argument('--keywords', nargs='+', help='Specific keywords to scrape')
    parser.add_argument('--workers', type=int, default=NUM_WORKERS, help='Number of workers')
    parser.add_argument('--concurrency', type=int, default=MAX_CONCURRENT_KEYWORDS, help='Keywords per worker')
    parser.add_argument('--no-deep', action='store_true', help='Disable deep scraping')
    parser.add_argument('--enable-r2', action='store_true', help='Enable R2 media upload')
    args = parser.parse_args()
    
    # Validation
    if args.concurrency <= 0:
        print(f"❌ Error: --concurrency must be > 0 (got {args.concurrency})")
        return
    
    MAX_CONCURRENT_KEYWORDS = args.concurrency
    if args.no_deep:
        ENABLE_DEEP_SCRAPING = False
    if args.enable_r2:
        ENABLE_R2_UPLOAD = True
    
    print("=" * 80)
    print("🚀 PHASE 1: FAST API-ONLY SCRAPER (No Chromium)")
    print("=" * 80)
    print(f"Workers: {args.workers}")
    print(f"Concurrency per worker: {MAX_CONCURRENT_KEYWORDS}")
    print(f"Deep Scraping: {'✅ ON' if ENABLE_DEEP_SCRAPING else '❌ OFF'}")
    print(f"R2 Upload: {'✅ ON' if ENABLE_R2_UPLOAD else '❌ OFF'}")
    print(f"Chromium Scraping: ❌ OFF (use chromium_enhancer.py afterwards)")
    print("=" * 80)
    
    # Load keywords
    if args.keywords:
        keywords = args.keywords
        print(f"📝 Using {len(keywords)} custom keywords")
    else:
        keywords_file = Path(KEYWORDS_FILE)
        if not keywords_file.exists():
            print(f"❌ Keywords file not found: {KEYWORDS_FILE}")
            return
        keywords = [line.strip() for line in keywords_file.read_text().splitlines() if line.strip()]
        print(f"📝 Loaded {len(keywords)} keywords from {KEYWORDS_FILE}")
    
    if not keywords:
        print("❌ No keywords to process!")
        return
    
    # Split keywords
    num_workers = min(args.workers, len(keywords))
    keywords_per_worker = max(1, len(keywords) // num_workers)
    keyword_chunks = []
    for i in range(0, len(keywords), keywords_per_worker):
        chunk = keywords[i:i + keywords_per_worker]
        if chunk:
            keyword_chunks.append(chunk)
    
    print(f"📊 Distributing {len(keywords)} keywords across {len(keyword_chunks)} workers\n")
    
    start_time = time.time()
    
    # Run workers in parallel
    worker_tasks = [worker_thread(chunk, i) for i, chunk in enumerate(keyword_chunks)]
    all_results_nested = await asyncio.gather(*worker_tasks, return_exceptions=True)
    
    all_results = []
    for i, result in enumerate(all_results_nested):
        if isinstance(result, Exception):
            print(f"❌ Worker {i} error: {result}")
        elif result:
            all_results.extend(result)
    
    elapsed = time.time() - start_time
    
    # Summary
    total_saved = sum(r['saved'] for r in all_results)
    total_duplicates = sum(r['duplicates'] for r in all_results)
    
    print("\n" + "=" * 80)
    print("✅ PHASE 1 COMPLETE!")
    print("=" * 80)
    print(f"Total ads saved: {total_saved}")
    print(f"Duplicates skipped: {total_duplicates}")
    print(f"Time elapsed: {elapsed:.1f}s")
    print(f"Speed: {total_saved / elapsed:.1f} ads/second")
    print("=" * 80)
    print("\n📝 Next Step: Run Phase 2 to add product details:")
    print("   python chromium_enhancer.py")
    print("=" * 80)


if __name__ == "__main__":
    asyncio.run(main())
