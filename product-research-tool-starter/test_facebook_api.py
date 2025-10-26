#!/usr/bin/env python3
"""
Test Facebook Marketing API Scraper
Verifies your access token works and shows sample data
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

from app.workers.facebook_api_scraper import FacebookAdAPI, scrape_keyword_with_api
import json

print("=" * 80)
print("🧪 TESTING FACEBOOK MARKETING API")
print("=" * 80)

try:
    # Test 1: Initialize API
    print("\n1️⃣ Testing API initialization...")
    api = FacebookAdAPI()
    print("   ✅ API initialized successfully")
    
    # Test 2: Search for ads
    print("\n2️⃣ Searching for ads with keyword 'skincare'...")
    ads = api.search_ads("skincare", limit=5)
    print(f"   ✅ Found {len(ads)} ads")
    
    if ads:
        # Test 3: Show first ad
        print("\n3️⃣ Sample ad data:")
        print("-" * 80)
        first_ad = ads[0]
        print(f"   Page Name: {first_ad.get('page_name')}")
        print(f"   Page ID: {first_ad.get('page_id')}")
        print(f"   Ad ID: {first_ad.get('id')}")
        print(f"   Caption: {first_ad.get('ad_creative_body', 'N/A')[:100]}...")
        print(f"   Started: {first_ad.get('ad_delivery_start_time', 'N/A')}")
        print(f"   Stopped: {first_ad.get('ad_delivery_stop_time', 'N/A')}")
        print(f"   Snapshot URL: {first_ad.get('ad_snapshot_url', 'N/A')[:80]}...")
        
        # Test 4: Convert to scraper format
        print("\n4️⃣ Testing format conversion...")
        from app.workers.facebook_api_scraper import convert_api_ad_to_scraper_format
        converted = convert_api_ad_to_scraper_format(first_ad)
        print("   ✅ Successfully converted to scraper format")
        print(f"   Account Name: {converted.get('account_name')}")
        print(f"   Days Running: {converted.get('days_running')}")
        print(f"   Is Active: {converted.get('is_active')}")
        
        # Test 5: Full scrape function
        print("\n5️⃣ Testing full scrape function...")
        scraper_ads = scrape_keyword_with_api("beauty", limit=3)
        print(f"   ✅ Scraped {len(scraper_ads)} ads in scraper format")
        
        print("\n" + "=" * 80)
        print("✅ ALL TESTS PASSED!")
        print("=" * 80)
        print("\n💡 Your Facebook API token is working correctly!")
        print("💡 You can now switch from Chromium scraping to API scraping.")
        print("\n📝 Next steps:")
        print("   1. Run: python distributed_scraper_api.py --keywords beauty skincare")
        print("   2. Enjoy permanent image URLs (no more expiration!)")
        print("   3. Much faster scraping with no browser overhead")
        
    else:
        print("\n⚠️  No ads found. This could mean:")
        print("   - Your access token has limited permissions")
        print("   - The keyword 'skincare' has no ads in the Ad Library")
        print("   - You may need to use ad_type='POLITICAL_AND_ISSUE_ADS'")
        
        print("\n💡 Try testing with a political term:")
        political_ads = api.search_ads(
            "election",
            ad_type="POLITICAL_AND_ISSUE_ADS",
            limit=5
        )
        if political_ads:
            print(f"   ✅ Found {len(political_ads)} political ads!")
            print("   Note: Your token may only work for political ads")
        else:
            print("   ❌ No political ads found either")
            print("   Check your access token permissions")

except Exception as e:
    print(f"\n❌ ERROR: {e}")
    print("\n🔧 Troubleshooting:")
    print("   1. Check your FACEBOOK_ACCESS_TOKEN in Replit Secrets")
    print("   2. Verify token at: https://developers.facebook.com/tools/debug/accesstoken/")
    print("   3. Make sure your token has 'ads_read' permission")
    print("   4. Check if you need to complete Facebook's verification process")
    sys.exit(1)
