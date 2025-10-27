#!/usr/bin/env python3
"""
🌐 CHROMIUM ENHANCER (Phase 2)

Reads ads from database that were scraped with API-only method.
Opens Chromium for each ad's landing page to scrape:
✅ Product name
✅ Product price  
✅ E-commerce platform (Shopify, WooCommerce, etc)
✅ Page type (product vs survey)
✅ Advertiser favicon

Updates existing ads in database with product details.
"""

import os
import sys
import logging
import argparse
import asyncio
from pathlib import Path
from typing import List, Dict, Any, Optional
from datetime import datetime
from playwright.async_api import async_playwright, Page
from sqlmodel import Session, select
from app.db.repo import engine
from app.db.models import AdCreative

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

from app.workers.product_extractor import ProductExtractor
from app.utils.r2_uploader import r2_uploader

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Configuration
MAX_CONCURRENT_BROWSERS = 5  # Number of parallel Chromium instances
PAGE_TIMEOUT = 20000  # 20 seconds
BATCH_SIZE = 100  # Process ads in batches


async def scrape_landing_page(page: Page, url: str) -> Dict[str, Optional[str]]:
    """
    Scrape product details from landing page.
    Returns dict with product_name, product_price, platform_type, page_type, favicon.
    """
    try:
        await page.goto(url, wait_until='domcontentloaded', timeout=PAGE_TIMEOUT)
        await asyncio.sleep(1)  # Wait for JS to render
        
        # Extract product info using ProductExtractor
        extractor = ProductExtractor(page)
        
        product_name = await extractor.extract_product_name()
        product_price = await extractor.extract_product_price()
        platform_type = await extractor.detect_platform()
        page_type = await extractor.detect_page_type()
        favicon = await extractor.extract_favicon()
        
        return {
            "product_name": product_name,
            "product_price": product_price,
            "platform_type": platform_type,
            "page_type": page_type,
            "advertiser_favicon": favicon
        }
        
    except Exception as e:
        logger.error(f"Failed to scrape {url}: {e}")
        return {
            "product_name": None,
            "product_price": None,
            "platform_type": None,
            "page_type": None,
            "advertiser_favicon": None
        }


async def enhance_ad(ad: AdCreative, page: Page, upload_to_r2: bool = False) -> bool:
    """
    Enhance a single ad with Chromium scraping.
    Returns True if successful.
    """
    try:
        landing_url = ad.landing_url
        if not landing_url:
            logger.warning(f"Ad {ad.external_id} has no landing URL")
            return False
        
        logger.info(f"Enhancing ad {ad.external_id}: {landing_url[:60]}...")
        
        # Scrape landing page
        product_data = await scrape_landing_page(page, landing_url)
        
        # Update ad in database
        with Session(engine) as session:
            db_ad = session.get(AdCreative, ad.id)
            if db_ad:
                db_ad.product_name = product_data["product_name"]
                db_ad.product_price = product_data["product_price"]
                db_ad.platform_type = product_data["platform_type"]
                db_ad.page_type = product_data["page_type"]
                db_ad.advertiser_favicon = product_data["advertiser_favicon"]
                
                # Optional: Upload media to R2
                if upload_to_r2 and r2_uploader.enabled:
                    ad_dict = {
                        "external_id": db_ad.external_id,
                        "image_url": db_ad.image_url,
                        "video_url": db_ad.video_url,
                        "advertiser_favicon": db_ad.advertiser_favicon
                    }
                    enhanced_ad = r2_uploader.process_ad_media(ad_dict)
                    db_ad.image_url = enhanced_ad.get("image_url")
                    db_ad.video_url = enhanced_ad.get("video_url")
                    db_ad.advertiser_favicon = enhanced_ad.get("advertiser_favicon")
                
                session.commit()
                logger.info(f"✅ Enhanced: {product_data.get('product_name', 'Unknown')} - {product_data.get('product_price', 'N/A')}")
                return True
        
        return False
        
    except Exception as e:
        logger.error(f"Error enhancing ad {ad.external_id}: {e}")
        return False


async def enhance_batch(ads: List[AdCreative], upload_to_r2: bool = False):
    """Enhance a batch of ads with concurrent Chromium browsers."""
    semaphore = asyncio.Semaphore(MAX_CONCURRENT_BROWSERS)
    
    async def enhance_with_browser(ad: AdCreative):
        async with semaphore:
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=True)
                try:
                    context = await browser.new_context()
                    page = await context.new_page()
                    success = await enhance_ad(ad, page, upload_to_r2)
                    await browser.close()
                    return success
                except Exception as e:
                    logger.error(f"Browser error for ad {ad.external_id}: {e}")
                    try:
                        await browser.close()
                    except:
                        pass
                    return False
    
    # Run all ads in this batch concurrently (up to MAX_CONCURRENT_BROWSERS)
    tasks = [enhance_with_browser(ad) for ad in ads]
    results = await asyncio.gather(*tasks)
    
    return sum(1 for r in results if r)


async def main():
    parser = argparse.ArgumentParser(description='Chromium Enhancer (Phase 2)')
    parser.add_argument('--limit', type=int, help='Max ads to enhance (for testing)')
    parser.add_argument('--browsers', type=int, default=MAX_CONCURRENT_BROWSERS, help='Concurrent browsers')
    parser.add_argument('--batch-size', type=int, default=BATCH_SIZE, help='Ads per batch')
    parser.add_argument('--enable-r2', action='store_true', help='Upload media to R2')
    parser.add_argument('--missing-only', action='store_true', help='Only enhance ads with missing product info')
    args = parser.parse_args()
    
    global MAX_CONCURRENT_BROWSERS, BATCH_SIZE
    MAX_CONCURRENT_BROWSERS = args.browsers
    BATCH_SIZE = args.batch_size
    
    print("=" * 80)
    print("🌐 PHASE 2: CHROMIUM ENHANCER")
    print("=" * 80)
    print(f"Concurrent browsers: {MAX_CONCURRENT_BROWSERS}")
    print(f"Batch size: {BATCH_SIZE}")
    print(f"R2 Upload: {'✅ ON' if args.enable_r2 else '❌ OFF'}")
    print(f"Filter: {'Missing product info only' if args.missing_only else 'All ads'}")
    print("=" * 80)
    
    # Query ads from database
    with Session(engine) as session:
        query = select(AdCreative)
        
        # Filter: only ads missing product info
        if args.missing_only:
            query = query.where(AdCreative.product_name == None)
        
        # Limit for testing
        if args.limit:
            query = query.limit(args.limit)
        
        ads = session.exec(query).all()
        total_ads = len(ads)
    
    if not ads:
        print("❌ No ads found to enhance!")
        return
    
    print(f"📊 Found {total_ads} ads to enhance\n")
    
    # Process in batches
    enhanced_count = 0
    for i in range(0, total_ads, BATCH_SIZE):
        batch = ads[i:i + BATCH_SIZE]
        batch_num = (i // BATCH_SIZE) + 1
        total_batches = (total_ads + BATCH_SIZE - 1) // BATCH_SIZE
        
        print(f"\n📦 Processing batch {batch_num}/{total_batches} ({len(batch)} ads)...")
        
        batch_enhanced = await enhance_batch(batch, upload_to_r2=args.enable_r2)
        enhanced_count += batch_enhanced
        
        print(f"✅ Batch {batch_num} complete: {batch_enhanced}/{len(batch)} enhanced")
    
    print("\n" + "=" * 80)
    print("✅ PHASE 2 COMPLETE!")
    print("=" * 80)
    print(f"Total ads enhanced: {enhanced_count}/{total_ads}")
    print(f"Success rate: {(enhanced_count/total_ads)*100:.1f}%")
    print("=" * 80)


if __name__ == "__main__":
    asyncio.run(main())
