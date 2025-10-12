import os
import time
import requests
import base64  # For Basic Auth encoding
from typing import Dict, Any, List

# =========================================================
# 🔑 SpyFu API credentials (from Replit Secrets)
# =========================================================
SPYFU_API_KEY = os.getenv("SPYFU_API_KEY", "")

# Parse key: Supports "ID:secret" or just "secret" (ID optional for query param)
if ":" in SPYFU_API_KEY:
    API_ID, SECRET_KEY = SPYFU_API_KEY.split(":", 1)
else:
    API_ID = None  # Optional for query-only
    SECRET_KEY = SPYFU_API_KEY

# SpyFu API endpoint from official docs
BASE_URL = "https://www.spyfu.com/apis/domain_stats_api/all_domain_stats_us"  # Returns monthlyOrganicClicks, monthlyPaidClicks

# Optional adjustment to approximate total visits (PPC influence)
PPC_MULTIPLIER = 1.10

# =========================================================
# 🧠 Core Function
# =========================================================
def get_seo_clicks(domain: str) -> Dict[str, Any]:
    """
    Fetch estimated SEO/PPC clicks using SpyFu’s Domain Stats API.
    Returns organic clicks, paid clicks, ad budget. Falls back gracefully.
    """
    params = {"domain": domain}

    # Method 1: Query param auth (simplest, per docs)
    if SECRET_KEY:
        params["api_key"] = SECRET_KEY

    headers = {}

    # Method 2: Basic Auth (if ID available, Base64 "ID:secret")
    if API_ID and SECRET_KEY:
        credentials = base64.b64encode(f"{API_ID}:{SECRET_KEY}".encode()).decode()
        headers["Authorization"] = f"Basic {credentials}"

    try:
        resp = requests.get(BASE_URL, params=params, headers=headers, timeout=12)
        resp.raise_for_status()  # Raises for 4xx/5xx

        data = resp.json()

        # Extract metrics from SpyFu response (based on official docs)
        # Look for results array and get the most recent data
        results = data.get("results", [])
        if results and len(results) > 0:
            latest = results[0]  # Most recent month
            seo_clicks = latest.get("monthlyOrganicClicks", 0) or 0
            paid_clicks = latest.get("monthlyPaidClicks", 0) or 0
            ad_budget = latest.get("monthlyBudget", 0) or 0
        else:
            # Fallback to direct keys if different format
            seo_clicks = data.get("monthlyOrganicClicks", 0) or 0
            paid_clicks = data.get("monthlyPaidClicks", 0) or 0
            ad_budget = data.get("monthlyBudget", 0) or 0

        est_total = round(seo_clicks * PPC_MULTIPLIER) if seo_clicks else None

        return {
            "domain": domain,
            "seo_clicks": seo_clicks,
            "est_total_visits": est_total,
            "paid_clicks": paid_clicks,
            "ad_budget": ad_budget,
            "status": "ok",
        }

    except requests.exceptions.HTTPError as e:
        # Specific error handling
        print(f"[SpyFu HTTP Error {resp.status_code}] {domain}: {e}")
        print(f"Response Headers: {dict(resp.headers)}")  # Debug: Check for auth issues
        print(f"Response Body: {resp.text[:300]}...")  # First 300 chars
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

# =========================================================
# 🔁 Batch helper (with retry on fail)
# =========================================================
def batch_fetch_seo_clicks(domains: List[str], delay: float = 0.25, max_retries: int = 2) -> List[Dict[str, Any]]:
    """
    Fetch SEO clicks for multiple domains with rate limiting and retries.
    Integrates with SimilarWeb: If SpyFu fails/low, suggest 'unknown'.
    """
    results = []
    for i, domain in enumerate(domains, 1):
        print(f"[{i}/{len(domains)}] Fetching SpyFu data for {domain}...")
        result = get_seo_clicks(domain)

        # Retry logic (e.g., for rate limits or transient errors)
        retries = 0
        while result["status"] == "failed" and retries < max_retries:
            print(f"  Retrying {domain} (attempt {retries + 1})...")
            time.sleep(1)  # Backoff
            result = get_seo_clicks(domain)
            retries += 1

        # Hybrid fallback badge (from your SimilarWeb rec)
        if result["status"] == "failed" or (result["seo_clicks"] and result["seo_clicks"] < 1000):
            result["badge"] = "Unknown visits (fallback to SimilarWeb)"
        else:
            result["badge"] = "Full data"

        results.append(result)
        time.sleep(delay)  # Rate limit
    return results

# =========================================================
# 🧪 Local test runner (Replit-friendly)
# =========================================================
if __name__ == "__main__":
    test_domains = ["gymshark.com", "nike.com", "shecurve.com"]
    print("\n" + "=" * 80)
    print("🧩 SPYFU API TEST (Updated Domain Stats Endpoint)")
    print("💡 Tip: Check Replit Secrets for SPYFU_API_KEY (ID:secret format)")
    print("=" * 80 + "\n")

    if not SPYFU_API_KEY:
        print("❌ No API key found! Add 'SPYFU_API_KEY' in Replit Secrets.")
    else:
        print(f"🔑 Key loaded: {'✅ (ID:secret)' if ':' in SPYFU_API_KEY else '⚠️ (secret only - query auth)'}")

    results = batch_fetch_seo_clicks(test_domains)
    for r in results:
        print(f"\n📊 {r['domain']}: {r['seo_clicks']} SEO clicks | Total est: {r['est_total_visits']} | Status: {r['status']} | Badge: {r.get('badge', 'N/A')}")
        if r.get('error'):
            print(f"   ❌ Error: {r['error']}")

    print("\n" + "=" * 80)
    print("🚀 If still failing: Verify Pro plan + key at spyfu.com/account/api. Or stick with SimilarWeb!")