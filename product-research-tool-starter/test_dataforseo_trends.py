#!/usr/bin/env python3
"""
Test DataForSEO Google Trends API Integration
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

from app.workers.dataforseo_trends import get_google_trends
import json

print("=" * 80)
print("🔍 DATAFORSEO GOOGLE TRENDS API - TEST SCRIPT")
print("=" * 80)
print()

# Test keyword
test_keyword = input("Enter a keyword to test (or press Enter for 'skincare'): ").strip()
if not test_keyword:
    test_keyword = "skincare"

print()
print(f"🔎 Testing keyword: {test_keyword}")
print("⏳ Fetching Google Trends data from DataForSEO...")
print()

# Fetch trends
result = get_google_trends(test_keyword)

print("=" * 80)
print("GOOGLE TRENDS DATA")
print("=" * 80)

if result["status"] == "success":
    print(f"✅ Status: SUCCESS")
    print()
    print(f"📊 Keyword: {result['keyword']}")
    print(f"🌍 Location: {result['location']}")
    print(f"📈 Total Data Points: {result['total_data_points']}")
    print(f"📊 Average Interest: {result['average_interest']}")
    print(f"🔥 Peak Interest: {result['peak_interest']}")
    print(f"📅 Peak Date: {result['peak_date']}")
    print()
    
    # Show trend chart
    if result['trend_data']:
        print("=" * 80)
        print("12-MONTH TREND CHART")
        print("=" * 80)
        
        max_interest = max(point['interest'] for point in result['trend_data'])
        
        for point in result['trend_data']:
            date_range = f"{point['date_from']} to {point['date_to']}"
            interest = point['interest']
            
            # Create ASCII bar chart
            bar_length = int((interest / max_interest) * 50) if max_interest > 0 else 0
            bar = "█" * bar_length
            
            print(f"{date_range}: {bar} {interest}")
        
        print()
    
    print("=" * 80)
    print("RAW JSON RESPONSE")
    print("=" * 80)
    print(json.dumps(result, indent=2))
    
else:
    print(f"❌ Status: ERROR")
    print(f"❌ Error Message: {result.get('error_message', 'Unknown error')}")
    print()
    print("🔧 Troubleshooting:")
    print("   1. Check DATAFORSEO_LOGIN and DATAFORSEO_PASSWORD in Replit Secrets")
    print("   2. Verify credentials at: https://app.dataforseo.com/")
    print("   3. Check your API quota and account status")

print()
print("=" * 80)
