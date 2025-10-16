#!/usr/bin/env python3
"""
Test advertiser scraping on first ad from 'leggings' search.
Run this on your local Windows PC where Chromium is installed.

This will:
1. Search for "leggings"
2. Get the first ad
3. Extract the advertiser's page_id
4. Scrape ALL ads from that advertiser's page
5. Show results
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from playwright.async_api import async_playwright
from app.config import CHROMIUM_BIN
from app.workers.run_test_scraper import (
    extract_ads_from_page, 
    extract_page_id_from_url, 
    scrape_advertiser_all_ads
)

async def test_first_advertiser():
    """Test scraping all ads from the first advertiser found for 'leggings'"""
    
    print("🧪 Testing Advertiser Scraping Feature")
    print("=" * 60)
    
    async with async_playwright() as p:
        # Use system Chromium
        browser = await p.chromium.launch(
            headless=False,  # Show browser so you can see what's happening
            executable_path=CHROMIUM_BIN
        )
        
        page = await browser.new_page()
        
        # Search for "leggings"
        search_url = "https://www.facebook.com/ads/library/?active_status=active&ad_type=all&country=US&media_type=all&q=leggings"
        print(f"\n1️⃣ Searching for 'leggings'...")
        await page.goto(search_url, wait_until='domcontentloaded', timeout=30000)
        await page.wait_for_timeout(5000)  # Wait for ads to load
        
        # Extract first batch of ads
        print("\n2️⃣ Extracting first ad...")
        ads = await extract_ads_from_page(page)
        
        if not ads:
            print("❌ No ads found!")
            await browser.close()
            return
        
        first_ad = ads[0]
        advertiser_name = first_ad.get("advertiser_name", "Unknown")
        advertiser_url = first_ad.get("advertiser_url", "")
        
        print(f"\n✅ Found first ad:")
        print(f"   Advertiser: {advertiser_name}")
        print(f"   URL: {advertiser_url}")
        print(f"   Caption: {first_ad.get('caption', 'N/A')[:80]}...")
        
        # Extract page_id
        page_id = extract_page_id_from_url(advertiser_url)
        
        if not page_id:
            print(f"\n❌ Could not extract page_id from {advertiser_url}")
            await browser.close()
            return
        
        print(f"\n3️⃣ Extracted page_id: {page_id}")
        
        # Scrape all ads from this advertiser
        print(f"\n4️⃣ Scraping ALL ads from {advertiser_name}...")
        print("-" * 60)
        
        advertiser_ads = await scrape_advertiser_all_ads(page, page_id, advertiser_name, first_ad)
        
        # Results
        print("\n" + "=" * 60)
        print("📊 RESULTS:")
        print("=" * 60)
        print(f"✅ Advertiser: {advertiser_name}")
        print(f"✅ Page ID: {page_id}")
        print(f"✅ Total ads scraped: {len(advertiser_ads)}")
        
        if advertiser_ads:
            print(f"\n📋 Sample ads from {advertiser_name}:")
            for i, ad in enumerate(advertiser_ads[:5], 1):
                caption = ad.get('caption', 'No caption')[:60]
                landing = ad.get('landing_url', 'No URL')[:50]
                print(f"   {i}. {caption}... → {landing}...")
            
            if len(advertiser_ads) > 5:
                print(f"   ... and {len(advertiser_ads) - 5} more ads")
        
        print("\n✅ Test completed successfully!")
        input("\nPress Enter to close browser...")
        await browser.close()

if __name__ == "__main__":
    asyncio.run(test_first_advertiser())
