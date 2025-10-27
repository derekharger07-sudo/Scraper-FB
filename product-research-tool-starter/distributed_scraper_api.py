#!/usr/bin/env python3
"""
🚀 DISTRIBUTED FACEBOOK AD SCRAPER - API VERSION
Uses Facebook Marketing API instead of Chromium
✅ Permanent image URLs (no expiration!)
✅ Much faster (no browser overhead)
✅ More reliable data
✅ Same parallel architecture (10 workers × 10 threads)
"""

import os
import sys
import logging
import argparse
import asyncio
from pathlib import Path
from typing import List, Dict, Any
from datetime import datetime
import time

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

from app.workers.facebook_api_enhanced_scraper import scrape_keyword_enhanced
from app.db.repo import db_get_ad_by_hash, db_insert_ad, db_domain_exists, db_insert_domain, make_creative_hash
from app.workers.spyfu_api import get_seo_clicks
from sqlmodel import Session, select
from app.db.repo import engine
from app.db.models import AdCreative
import re

# Configuration
NUM_WORKERS = 5  # Number of parallel workers (reduced to avoid resource exhaustion)
MAX_CONCURRENT_KEYWORDS = 3  # Max keywords processing simultaneously per worker (avoid browser exhaustion)
KEYWORDS_FILE = "keywords_246_full.txt"
LOGS_DIR = "logs"
MAX_RETRIES = 3
RETRY_DELAY = 0.5

# Enhanced Scraper Features (ALL Chromium features!)
ENABLE_DEEP_SCRAPING = True  # Scrape all ads from each advertiser
ENABLE_PAGE_SCRAPING = True  # Scrape landing pages for product info
ENABLE_R2_UPLOAD = True  # Upload media to Cloudflare R2

# Post-processing
ENABLE_AUTO_CLASSIFICATION = True
ENABLE_AUTO_TRAFFIC_SHARING = True
ENABLE_AUTO_PRICE_SHARING = True

def retry_on_db_locked(func, *args, max_retries=MAX_RETRIES, delay=RETRY_DELAY, **kwargs):
    """Retry a database operation if it fails due to database lock."""
    import sqlite3
    from sqlalchemy.exc import OperationalError
    
    for attempt in range(max_retries):
        try:
            return func(*args, **kwargs)
        except (OperationalError, sqlite3.OperationalError) as e:
            if "database is locked" in str(e) and attempt < max_retries - 1:
                time.sleep(delay * (2 ** attempt))
                continue
            raise
    return None

def setup_logging(worker_id: int) -> logging.Logger:
    """Setup logging for a worker."""
    os.makedirs(LOGS_DIR, exist_ok=True)
    
    logger = logging.getLogger(f"api_worker_{worker_id}")
    logger.setLevel(logging.INFO)
    
    log_file = os.path.join(LOGS_DIR, f"api_worker_{worker_id}.log")
    fh = logging.FileHandler(log_file, mode='w', encoding='utf-8')
    fh.setLevel(logging.INFO)
    
    ch = logging.StreamHandler()
    ch.setLevel(logging.INFO)
    
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    fh.setFormatter(formatter)
    ch.setFormatter(formatter)
    
    logger.addHandler(fh)
    logger.addHandler(ch)
    
    return logger

def extract_root_domain(url: str) -> str:
    """Extract root domain from URL for SpyFu lookup."""
    if not url:
        return ""
    
    from urllib.parse import urlparse
    parsed = urlparse(url)
    domain = parsed.netloc or parsed.path.split('/')[0]
    domain = domain.replace('www.', '')
    return domain

async def process_keyword_api(keyword: str, worker_id: int, logger: logging.Logger) -> Dict[str, Any]:
    """Process a single keyword using enhanced Facebook API scraper."""
    try:
        logger.info(f"Processing keyword via enhanced API: '{keyword}'")
        
        # Scrape ads via enhanced API (with all Chromium features!)
        # Run in thread pool to avoid blocking event loop
        ads = await asyncio.to_thread(
            scrape_keyword_enhanced,
            keyword,
            limit=200,
            enable_deep_scraping=ENABLE_DEEP_SCRAPING,
            enable_page_scraping=ENABLE_PAGE_SCRAPING,
            upload_to_r2=ENABLE_R2_UPLOAD
        )
        
        saved_count = 0
        skipped_duplicates = 0
        
        for ad in ads:
            # Generate ad hash for deduplication
            ad_hash = make_creative_hash(ad)
            
            if not ad_hash:
                logger.warning(f"Skipping ad - no hash could be generated for '{keyword}'")
                continue
            
            # Skip duplicate ads
            existing_ad = retry_on_db_locked(db_get_ad_by_hash, ad_hash)
            if existing_ad:
                skipped_duplicates += 1
                continue
            
            # Extract landing URL from ad snapshot if available
            landing_url = ad.get('landing_url')
            domain = extract_root_domain(landing_url) if landing_url else None
            
            # Handle SpyFu lookup with deduplication
            monthly_visits = None
            if domain:
                domain_data = retry_on_db_locked(db_domain_exists, domain)
                if domain_data:
                    monthly_visits = domain_data.get("monthly_visits")
                    logger.debug(f"Using cached traffic for {domain}: {monthly_visits}")
                else:
                    monthly_visits = get_seo_clicks(domain)
                    if monthly_visits is not None:
                        retry_on_db_locked(
                            db_insert_domain,
                            domain=domain,
                            monthly_visits=monthly_visits
                        )
                        logger.info(f"Fetched traffic for {domain}: {monthly_visits}")
            
            # Add search context
            ad['search_query'] = keyword
            ad['country'] = 'US'
            ad['monthly_visits'] = monthly_visits
            
            # Save to database
            retry_on_db_locked(db_insert_ad, ad)
            saved_count += 1
            logger.info(f"Saved ad from '{ad.get('account_name', 'Unknown')}' for '{keyword}'")
        
        logger.info(f"Keyword '{keyword}' complete: {saved_count} saved, {skipped_duplicates} duplicates")
        
        return {
            'keyword': keyword,
            'saved': saved_count,
            'duplicates': skipped_duplicates
        }
        
    except Exception as e:
        logger.error(f"Error processing keyword '{keyword}': {e}", exc_info=True)
        return {
            'keyword': keyword,
            'saved': 0,
            'duplicates': 0,
            'error': str(e)
        }

async def worker_thread(keywords: List[str], worker_id: int) -> List[Dict[str, Any]]:
    """Worker thread that processes multiple keywords with bounded concurrency."""
    logger = setup_logging(worker_id)
    logger.info(f"Worker {worker_id} starting with {len(keywords)} keywords")
    
    results = []
    
    # Create semaphore to limit concurrent browsers (avoid resource exhaustion)
    semaphore = asyncio.Semaphore(MAX_CONCURRENT_KEYWORDS)
    
    async def process_with_semaphore(kw: str) -> Dict[str, Any]:
        """Process keyword with semaphore to limit concurrency."""
        async with semaphore:
            return await process_keyword_api(kw, worker_id, logger)
    
    # Process keywords with bounded concurrency
    tasks = [process_with_semaphore(kw) for kw in keywords]
    
    # Run tasks with limited concurrency
    keyword_results = await asyncio.gather(*tasks, return_exceptions=True)
    
    # Handle results and errors
    for i, result in enumerate(keyword_results):
        if isinstance(result, Exception):
            logger.error(f"Error for '{keywords[i]}': {result}")
            results.append({'keyword': keywords[i], 'saved': 0, 'duplicates': 0, 'error': str(result)})
        else:
            results.append(result)
    
    logger.info(f"Worker {worker_id} completed")
    return results

async def main():
    parser = argparse.ArgumentParser(description='Enhanced Facebook API Distributed Scraper')
    parser.add_argument('--keywords', nargs='+', help='Specific keywords to scrape')
    parser.add_argument('--workers', type=int, default=NUM_WORKERS, help='Number of parallel workers')
    parser.add_argument('--concurrency', type=int, default=MAX_CONCURRENT_KEYWORDS, help='Max concurrent keywords per worker')
    parser.add_argument('--no-deep', action='store_true', help='Disable deep advertiser scraping')
    parser.add_argument('--no-page', action='store_true', help='Disable landing page scraping')
    parser.add_argument('--no-r2', action='store_true', help='Disable R2 media upload')
    args = parser.parse_args()
    
    # Override concurrency setting with validation
    global MAX_CONCURRENT_KEYWORDS
    if args.concurrency <= 0:
        print(f"❌ Error: --concurrency must be > 0 (got {args.concurrency})")
        return
    MAX_CONCURRENT_KEYWORDS = args.concurrency
    
    # Override config with CLI args
    global ENABLE_DEEP_SCRAPING, ENABLE_PAGE_SCRAPING, ENABLE_R2_UPLOAD
    if args.no_deep:
        ENABLE_DEEP_SCRAPING = False
    if args.no_page:
        ENABLE_PAGE_SCRAPING = False
    if args.no_r2:
        ENABLE_R2_UPLOAD = False
    
    print("=" * 80)
    print("🚀 ENHANCED FACEBOOK API SCRAPER (ALL CHROMIUM FEATURES!)")
    print("=" * 80)
    print(f"Workers: {args.workers}")
    print(f"Concurrency per worker: {MAX_CONCURRENT_KEYWORDS} keywords")
    print(f"Max total concurrent: {args.workers * MAX_CONCURRENT_KEYWORDS} keywords")
    print(f"Deep Scraping: {'✅ ON' if ENABLE_DEEP_SCRAPING else '❌ OFF'}")
    print(f"Page Scraping: {'✅ ON' if ENABLE_PAGE_SCRAPING else '❌ OFF'}")
    print(f"R2 Upload: {'✅ ON' if ENABLE_R2_UPLOAD else '❌ OFF'}")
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
    
    # Handle empty keyword case
    if not keywords:
        print("❌ No keywords to process!")
        return
    
    # Split keywords across workers (handle edge cases)
    num_workers = min(args.workers, len(keywords))  # Don't use more workers than keywords
    keywords_per_worker = max(1, len(keywords) // num_workers)  # At least 1 keyword per worker
    keyword_chunks = []
    for i in range(0, len(keywords), keywords_per_worker):
        chunk = keywords[i:i + keywords_per_worker]
        if chunk:  # Only add non-empty chunks
            keyword_chunks.append(chunk)
    
    print(f"📊 Distributing {len(keywords)} keywords across {len(keyword_chunks)} workers ({keywords_per_worker} keywords/worker)")
    
    start_time = time.time()
    
    # Run workers in parallel with asyncio.gather
    print(f"\n🚀 Starting {len(keyword_chunks)} workers in parallel...")
    worker_tasks = [
        worker_thread(chunk, i)
        for i, chunk in enumerate(keyword_chunks)
    ]
    
    # Execute all workers concurrently
    all_results_nested = await asyncio.gather(*worker_tasks, return_exceptions=True)
    
    # Flatten results and handle errors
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
    total_errors = sum(1 for r in all_results if 'error' in r)
    
    print("\n" + "=" * 80)
    print("📊 SCRAPING COMPLETE")
    print("=" * 80)
    print(f"✅ New ads saved: {total_saved}")
    print(f"⏭️  Duplicates skipped: {total_duplicates}")
    print(f"❌ Errors: {total_errors}")
    print(f"⏱️  Time elapsed: {elapsed:.1f}s")
    print(f"⚡ Speed: {total_saved / elapsed:.1f} ads/second")
    print("=" * 80)
    
    # Post-processing
    if ENABLE_AUTO_CLASSIFICATION or ENABLE_AUTO_TRAFFIC_SHARING or ENABLE_AUTO_PRICE_SHARING:
        print("\n🔄 Running post-processing...")
        
        if ENABLE_AUTO_CLASSIFICATION:
            print("  📁 Classifying ads into categories...")
            os.system("python product-research-tool-starter/app/workers/classify_ads.py")
        
        if ENABLE_AUTO_TRAFFIC_SHARING:
            print("  🌐 Sharing traffic data across domains...")
            os.system("python product-research-tool-starter/app/workers/share_traffic.py")
        
        if ENABLE_AUTO_PRICE_SHARING:
            print("  💰 Sharing prices across same URLs...")
            os.system("python product-research-tool-starter/app/workers/share_prices.py")

if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
