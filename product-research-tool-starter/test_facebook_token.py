import os
import requests
import json
from datetime import datetime

token = os.getenv("FACEBOOK_ACCESS_TOKEN_NEW")

if not token:
    print("❌ FACEBOOK_ACCESS_TOKEN_NEW not found in environment")
    exit(1)

print(f"🔍 Testing Facebook Marketing API Token\n")
print(f"Token length: {len(token)} characters")
print(f"Token preview: {token[:20]}...{token[-10:]}\n")

# Test 1: Get Ad Account Info (Basic Validation)
print("=" * 60)
print("TEST 1: Token Validation - Get Ad Accounts")
print("=" * 60)

try:
    url = "https://graph.facebook.com/v21.0/me/adaccounts"
    params = {"access_token": token, "limit": 1}
    
    response = requests.get(url, params=params, timeout=10)
    print(f"Status: {response.status_code}")
    
    if response.status_code == 200:
        data = response.json()
        print("✅ Token is VALID - Successfully retrieved ad accounts")
        if "data" in data and len(data["data"]) > 0:
            print(f"   Found {len(data['data'])} ad account(s)")
            for acc in data["data"][:1]:
                print(f"   Account ID: {acc.get('id')}")
        else:
            print("   (No ad accounts found, but token is valid)")
    else:
        print(f"❌ Error: {response.status_code}")
        print(f"   Response: {response.text[:200]}")
except Exception as e:
    print(f"❌ Exception: {str(e)}")

# Test 2: Check Token Permissions
print("\n" + "=" * 60)
print("TEST 2: Check Token Permissions")
print("=" * 60)

try:
    url = f"https://graph.facebook.com/v21.0/me/permissions"
    params = {"access_token": token}
    
    response = requests.get(url, params=params, timeout=10)
    
    if response.status_code == 200:
        data = response.json()
        perms = data.get("data", [])
        granted = [p["permission"] for p in perms if p["status"] == "granted"]
        print(f"✅ Token Permissions ({len(granted)} granted):")
        for perm in granted:
            print(f"   ✓ {perm}")
        
        # Check for required permissions
        required = ["ads_read", "ads_management", "read_insights"]
        for req in required:
            status = "✓" if req in granted else "✗"
            print(f"\n   {status} {req}: {'GRANTED' if req in granted else 'NOT GRANTED'}")
    else:
        print(f"❌ Error: {response.status_code}")
except Exception as e:
    print(f"❌ Exception: {str(e)}")

# Test 3: Search Ad Library (Creative Center)
print("\n" + "=" * 60)
print("TEST 3: Search Facebook Ad Library - Sample Query")
print("=" * 60)

try:
    # Search for sample ads with keyword "dog"
    url = "https://graph.facebook.com/v21.0/ads_archive"
    params = {
        "access_token": token,
        "search_type": "CREATIVE",
        "fields": "ad_creative_id,display_format,media_type,creation_time,ad_snapshot_url",
        "q": "dog",
        "ad_type": "POLITICAL_AND_ISSUE_ADS",
        "limit": 5
    }
    
    response = requests.get(url, params=params, timeout=15)
    print(f"Status: {response.status_code}")
    
    if response.status_code == 200:
        data = response.json()
        ads = data.get("data", [])
        print(f"✅ Successfully queried Ad Library!")
        print(f"   Found {len(ads)} ads in response")
        if ads:
            print(f"\n   Sample Ad:")
            print(f"   - ID: {ads[0].get('ad_creative_id')}")
            print(f"   - Format: {ads[0].get('display_format')}")
            print(f"   - Created: {ads[0].get('creation_time')}")
    else:
        print(f"⚠️  Status: {response.status_code}")
        error_msg = response.json().get("error", {}).get("message", response.text[:200])
        print(f"   Message: {error_msg}")
except Exception as e:
    print(f"❌ Exception: {str(e)}")

print("\n" + "=" * 60)
print("✅ Token Test Complete")
print("=" * 60)
