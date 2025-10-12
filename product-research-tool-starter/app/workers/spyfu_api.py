import os
import time
import requests
from typing import Dict, Any, List

# 🔑 Pull key from Replit secrets (set under SPYFU_API_KEY)
SPYFU_API_KEY = os.getenv("SPYFU_API_KEY")
BASE_URL = "https://www.spyfu.com/apis/overview_api"

# 🔧 Adjust if you want to account for PPC traffic indirectly
PPC_MULTIPLIER = 1.10

def get_seo_clicks(domain: str) -> Dict[str, Any]:
    """
    Fetch only the estimated monthly SEO clicks for a single domain.
    Adds PPC multiplier to estimate total visits (optional).
    """
    params = {"query": domain, "api_key": SPYFU_API_KEY}
    try:
        resp = requests.get(BASE_URL, params=params, timeout=8)
        resp.raise_for_status()
        data = resp.json()

        seo_clicks = data.get("est_monthly_seo_clicks", 0) or 0

        return {
            "domain": domain,
            "seo_clicks": seo_clicks,
            "est_total_visits": round(seo_clicks * PPC_MULTIPLIER),
        }

    except Exception as e:
        print(f"[SpyFu Error] {domain}: {e}")
        return {"domain": domain, "seo_clicks": None, "est_total_visits": None, "error": str(e)}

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
