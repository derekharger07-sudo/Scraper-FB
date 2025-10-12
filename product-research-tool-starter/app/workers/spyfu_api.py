import os
import time
import requests
import base64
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

# SpyFu API endpoint from official 2025 docs (v1 for all historical domain stats)
BASE_URL = "https://www.spyfu.com/v1/domainstatsapi_getalldomainstats_get"
# Fallback endpoint for exact/current month snapshot
FALLBACK_URL = "https://www.spyfu.com/v1/domainstatsapi_getdomainstatsforexactdate_get"

# Optional adjustment to approximate total visits (PPC influence; optional since SEO-only focus)
PPC_MULTIPLIER = 1.10

# =========================================================
# 🧠 Core Function
# =========================================================
def get_seo_clicks(domain: str) -> Dict[str, Any]:
    """
    Fetch estimated SEO/PPC clicks using SpyFu’s Domain Stats API (v1).
    Focuses on monthlyOrganicClicks (SEO-only). Falls back gracefully.
    """
    params = {"domain": domain}
    headers = {}

    # Method 1: Query param auth (preferred per docs)
    if SECRET_KEY:
        params["api_key"] = SECRET_KEY

    # Method 2: Basic Auth fallback (if ID available)
    if API_ID and SECRET_KEY:
        credentials = base64.b64encode(f"{API_ID}:{SECRET_KEY}".encode()).decode()
        headers["Authorization"] = f"Basic {credentials}"

    # Try primary endpoint first
    urls_to_try = [BASE_URL, FALLBACK_URL]
    for url in urls_to_try:
        try:
            # For fallback, add date param (current month; adjust if needed)
            if url == FALLBACK_URL:
                params_copy = params.copy()
                params_copy["month"] = "10"  # October 2025; use datetime.now().month dynamically
                params_copy["year"] = "2025"
                resp = requests.get(url, params=params_copy, headers=headers, timeout=12)
            else:
                resp = requests.get(url, params=params, headers=headers, timeout=12)

            resp.raise_for_status()  # Raises for 4xx/5xx

            data = resp.json()

            # Extract metrics: Handle "results" array (time-series) or direct keys
            seo_clicks = 0
            paid_clicks = 0
            ad_budget = 0
            results = data.get("results", [])
            if results and len(results) > 0:
                # Get most recent (first in array, per docs)
                latest = results[0]
                seo_clicks = latest.get("monthlyOrganicClicks", 0) or 0
                paid_clicks = latest.get("monthlyPaidClicks", 0) or 0
                ad_budget = latest.get("monthlyBudget", 0) or 0
            else:
                # Fallback to direct root keys (if no array)
                seo_clicks = data.get("monthlyOrganicClicks", 0) or 0
                paid_clicks = data.get("monthlyPaidClicks", 0) or 0
                ad_budget = data.get("monthlyBudget", 0) or 0

            est_total = round(seo_clicks * PPC_MULTIPLIER) if seo_clicks else None  # Optional; comment out for SEO-only

            return {
                "domain": domain,
                "seo_clicks": seo_clicks,  # Primary output: SEO organic clicks
                "est_total_visits": est_total,  # Optional blended
                "paid_clicks": paid_clicks,
                "ad_budget": ad_budget,
                "status": "ok",
            }

        except requests.exceptions.HTTPError as e:
            status_code = getattr(e.response, 'status_code', 'Unknown')
            print(f"[SpyFu HTTP Error {status_code}] {domain} on {url}: {e}")
            print(f"Response Headers: {dict(resp.headers) if 'resp' in locals() else 'N/A'}")  # Debug auth/rate limits
            print(f"Response Body: {getattr(e.response, 'text', '')[:300]}...")  # Error details (e.g., "Invalid API key")
            continue  # Try next URL
        except Exception as e:
            print(f"[SpyFu General Error] {domain} on {url}: {e}")
            continue

    # All endpoints failed
    return {
        "domain": domain,
        "seo_clicks": None,
        "est_total_visits": None,
        "paid_clicks": None,
        "ad_budget": None,
        "error": "All endpoints failed (check Pro plan/API access)",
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
            result["badge"] = "Full data (SEO clicks)"

        results.append(result)
        time.sleep(delay)  # Rate limit
    return results

# =========================================================
# 🧪 Local test runner (Replit-friendly)
# =========================================================
if __name__ == "__main__":
    test_domains = ["gymshark.com", "nike.com", "shecurve.com"]
    print("\n" + "=" * 80)
    print("🧩 SPYFU API TEST (Fixed v1 Domain Stats Endpoints)")
    print("💡 Tip: Check Replit Secrets for SPYFU_API_KEY (ID:secret format). Requires Pro plan ($79/mo).")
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
    print("🚀 If 404/403: Contact support@spyfu.com to activate API on Pro plan. Or switch to SEMrush Guru ($230/mo, no issues).")