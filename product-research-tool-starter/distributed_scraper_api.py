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
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List, Dict, Any
from datetime import datetime
import time

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

from app.workers.facebook_api_scraper import scrape_keyword_with_api
from app.db.repo import db_get_ad_by_hash, db_insert_ad, db_domain_exists, db_insert_domain, make_creative_hash
from app.workers.spyfu_api import get_seo_clicks
from sqlmodel import Session, select
from app.db.repo import engine
from app.db.models import AdCreative
import re

# Configuration
NUM_WORKERS = 10  # 10 workers for aggressive scraping
THREADS_PER_WORKER = 10  # 10 parallel API calls per worker
KEYWORDS_FILE = "keywords_246_full.txt"
LOGS_DIR = "logs"
MAX_RETRIES = 3
RETRY_DELAY = 0.5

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

def process_keyword_api(keyword: str, worker_id: int, logger: logging.Logger) -> Dict[str, Any]:
    """Process a single keyword using Facebook API."""
    try:
        logger.info(f"Processing keyword via API: '{keyword}'")
        
        # Scrape ads via API
        ads = scrape_keyword_with_api(keyword, limit=200)
        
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

def worker_thread(keywords: List[str], worker_id: int) -> List[Dict[str, Any]]:
    """Worker thread that processes multiple keywords in parallel."""
    logger = setup_logging(worker_id)
    logger.info(f"Worker {worker_id} starting with {len(keywords)} keywords")
    
    results = []
    
    with ThreadPoolExecutor(max_workers=THREADS_PER_WORKER) as executor:
        future_to_keyword = {
            executor.submit(process_keyword_api, kw, worker_id, logger): kw
            for kw in keywords
        }
        
        for future in as_completed(future_to_keyword):
            keyword = future_to_keyword[future]
            try:
                result = future.result()
                results.append(result)
            except Exception as e:
                logger.error(f"Thread error for '{keyword}': {e}")
                results.append({'keyword': keyword, 'saved': 0, 'duplicates': 0, 'error': str(e)})
    
    logger.info(f"Worker {worker_id} completed")
    return results

def main():
    parser = argparse.ArgumentParser(description='Facebook API Distributed Scraper')
    parser.add_argument('--keywords', nargs='+', help='Specific keywords to scrape')
    parser.add_argument('--workers', type=int, default=NUM_WORKERS, help='Number of workers')
    parser.add_argument('--threads', type=int, default=THREADS_PER_WORKER, help='Threads per worker')
    args = parser.parse_args()
    
    print("=" * 80)
    print("🚀 FACEBOOK API DISTRIBUTED SCRAPER")
    print("=" * 80)
    print(f"Workers: {args.workers}")
    print(f"Threads per worker: {args.threads}")
    print(f"Total parallel API calls: {args.workers * args.threads}")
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
    
    # Split keywords across workers
    keywords_per_worker = len(keywords) // args.workers
    keyword_chunks = [
        keywords[i:i + keywords_per_worker]
        for i in range(0, len(keywords), keywords_per_worker)
    ]
    
    start_time = time.time()
    
    # Run workers in parallel
    all_results = []
    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        futures = [
            executor.submit(worker_thread, chunk, i)
            for i, chunk in enumerate(keyword_chunks)
        ]
        
        for future in as_completed(futures):
            try:
                results = future.result()
                all_results.extend(results)
            except Exception as e:
                print(f"❌ Worker error: {e}")
    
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
    main()
