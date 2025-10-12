# workers/spyfu_api.py
import os
import time
import requests
import base64
from typing import Dict, Any, List

# SpyFu API credentials (set in Replit Secrets)
SPYFU_API_KEY = os.getenv("SPYFU_API_KEY", "")
if ":" in SPYFU_API_KEY:
    API_ID, SECRET_KEY = SPYFU_API_KEY.split(":", 1)
else:
    API_ID = None
    SECRET_KEY = SPYFU_API_KEY

# SpyFu endpoint (2025 docs: developer.spyfu.com)
BASE_URL = "https://www.spyfu.com/api/v1/domain-stats"
PPC_MULTIPLIER = 1.10  # Adjust for total visits estimate

def get_seo_clicks(domain: str) -> Dict[str, Any]:
    """
    Fetch SEO/PPC clicks from SpyFu API. Returns traffic data or error.
    """
    params = {"domain": domain}
    headers = {}

    # Auth: Query param (default) or Basic Auth (if ID provided)
    if SECRET_KEY:
        params["api_key"] = SECRET_KEY
    if API_ID and SECRET_KEY:
        credentials = base64.b64encode(f"{API_ID}:{SECRET_KEY}".encode()).decode()
        headers["Authorization"] = f"Basic {credentials}"

    try:
        resp = requests.get(BASE_URL, params=params, headers=headers, timeout=12)
        resp.raise_for_status()
        data = resp.json()

        seo_clicks = data.get("organic_clicks_per_month", 0) or data.get("seo_clicks", 0)
        paid_clicks = data.get("paid_clicks_per_month", 0) or data.get("ppc_clicks", 0)
        ad_budget = data.get("monthly_adwords_budget", 0) or data.get("ad_budget", 0)

        return {
            "domain": domain,
            "seo_clicks": seo_clicks,
            "est_total_visits": round(seo_clicks * PPC_MULTIPLIER) if seo_clicks else None,
            "paid_clicks": paid_clicks,
            "ad_budget": ad_budget,
            "status": "ok",
        }
    except requests.exceptions.HTTPError as e:
        print(f"[SpyFu HTTP Error {resp.status_code}] {domain}: {e}")
        print(f"Response: {resp.text[:300]}...")
        return {
            "domain": domain,
            "seo_clicks": None,
            "est_total_visits": None,
            "paid_clicks": None,
            "ad_budget": None,
            "error": f"HTTP {resp.status_code}: {str(e)}",
            "status": "failed",
        }
    except Exception as e:
        print(f"[SpyFu Error] {domain}: {e}")
        return {
            "domain": domain,
            "seo_clicks": None,
            "est_total_visits": None,
            "paid_clicks": None,
            "ad_budget": None,
            "error": str(e),
            "status": "failed",
        }

def batch_fetch_seo_clicks(domains: List[str], delay: float = 0.25, max_retries: int = 2) -> List[Dict[str, Any]]:
    """
    Batch fetch SEO clicks with retries. Adds 'Unknown visits' badge for low data.
    """
    results = []
    for i, domain in enumerate(domains, 1):
        print(f"[{i}/{len(domains)}] Fetching SpyFu for {domain}...")
        result = get_seo_clicks(domain)
        retries = 0
        while result["status"] == "failed" and retries < max_retries:
            print(f"  Retrying {domain} (attempt {retries + 1})...")
            time.sleep(1)
            result = get_seo_clicks(domain)
            retries += 1
        # Hybrid badge for SimilarWeb integration
        result["badge"] = "Unknown visits (fallback to SimilarWeb)" if result["status"] == "failed" or (result["seo_clicks"] and result["seo_clicks"] < 1000) else "Full data"
        results.append(result)
        time.sleep(delay)
    return results