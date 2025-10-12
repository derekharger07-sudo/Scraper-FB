import os
import time
import requests
from typing import Dict, Any, List
from requests.auth import HTTPBasicAuth

# 🔑 Pull credentials from Replit secrets
# Format: "API_ID:SECRET_KEY" or just "API_ID" if stored separately
SPYFU_API_KEY = os.getenv("SPYFU_API_KEY", "")

# Parse API credentials (SpyFu uses API_ID:SECRET_KEY format)
if ":" in SPYFU_API_KEY:
    API_ID, SECRET_KEY = SPYFU_API_KEY.split(":", 1)
else:
    API_ID = SPYFU_API_KEY
    SECRET_KEY = ""

BASE_URL = "https://api.spyfu.com/apis/DomainStatsApi/GetAllDomainStats"

def get_seo_clicks(domain: str, country_code: str = "US") -> Dict[str, Any]:
    """
    Fetch monthly SEO clicks and PPC clicks for a domain using SpyFu API.
    Returns the most recent month's data.
    """
    params = {"domain": domain, "countryCode": country_code}
    
    try:
        resp = requests.get(
            BASE_URL, 
            params=params, 
            auth=HTTPBasicAuth(API_ID, SECRET_KEY),
            timeout=10
        )
        resp.raise_for_status()
        data = resp.json()

        # Get the most recent month's data
        results = data.get("results", [])
        if not results:
            return {
                "domain": domain,
                "monthly_organic_clicks": 0,
                "monthly_paid_clicks": 0,
                "total_monthly_visits": 0,
            }
        
        # Sort by year and month to get the most recent
        latest = max(results, key=lambda x: (x.get("searchYear", 0), x.get("searchMonth", 0)))
        
        organic_clicks = latest.get("monthlyOrganicClicks", 0) or 0
        paid_clicks = latest.get("monthlyPaidClicks", 0) or 0
        total_visits = organic_clicks + paid_clicks

        return {
            "domain": domain,
            "monthly_organic_clicks": int(organic_clicks),
            "monthly_paid_clicks": int(paid_clicks),
            "total_monthly_visits": int(total_visits),
        }

    except Exception as e:
        print(f"[SpyFu Error] {domain}: {e}")
        return {
            "domain": domain, 
            "monthly_organic_clicks": None, 
            "monthly_paid_clicks": None,
            "total_monthly_visits": None, 
            "error": str(e)
        }

def batch_fetch_seo_clicks(domains: List[str], delay: float = 0.2) -> List[Dict[str, Any]]:
    """
    Fetch SEO clicks for a batch of domains with rate limiting.
    """
    results = []
    for i, domain in enumerate(domains, 1):
        print(f"[{i}/{len(domains)}] Fetching {domain}...")
        results.append(get_seo_clicks(domain))
        time.sleep(delay)
    return results
