import os
import time
import requests
import base64
from typing import Dict, Any, List
from datetime import datetime  # For fallback date param

# =========================================================
# 🔑 SpyFu API credentials (from Replit Secrets)
# =========================================================
SPYFU_API_KEY = os.getenv("SPYFU_API_KEY", "")

if ":" in SPYFU_API_KEY:
    API_ID, SECRET_KEY = SPYFU_API_KEY.split(":", 1)
else:
    API_ID = None
    SECRET_KEY = SPYFU_API_KEY

# Verified endpoints from 2025 public docs (v1/v2 for SEO/domain stats)
ENDPOINTS = [
    "https://www.spyfu.com/api/v1/core",  # Core SEO overview (organic clicks)
    "https://www.spyfu.com/api/v1/domain-overview",  # Domain-specific stats
    "https://www.spyfu.com/api/v2/domain-stats"  # v2 for updated domain metrics
]

PPC_MULTIPLIER = 1.10  # Optional; ignore for SEO-only

# =========================================================
# 🧠 Core Function
# =========================================================
def get_seo_clicks(domain: str) -> Dict[str, Any]:
    """
    Fetch SEO clicks from SpyFu API (v1/v2). Tries multiple endpoints.
    Outputs SEO-only (monthlyOrganicClicks or equivalent).
    """
    params_base = {"domain": domain}
    headers = {}

    # Auth: Query param primary; Basic fallback
    if SECRET_KEY:
        params_base["api_key"] = SECRET_KEY
    if API_ID and SECRET_KEY:
        credentials = base64.b64encode(f"{API_ID}:{SECRET_KEY}".encode()).decode()
        headers["Authorization"] = f"Basic {credentials}"

    for i, base_url in enumerate(ENDPOINTS, 1):
        params = params_base.copy()
        # Add date for v2 if needed (current month)
        if "v2" in base_url:
            params["date"] = datetime.now().strftime("%Y-%m")

        try:
            resp = requests.get(base_url, params=params, headers=headers, timeout=12)
            print(f"[Debug] Tried {base_url}: Status {resp.status_code}")  # Log for test
            resp.raise_for_status()

            data = resp.json()

            # Parse: Look for results array or direct keys (SEO clicks)
            seo_clicks = 0
            results = data.get("results", []) or data.get("data", [])
            if results:
                latest = results[0]  # Most recent
                seo_clicks = latest.get("monthlyOrganicClicks", latest.get("organic_clicks", 0)) or 0
            else:
                seo_clicks = data.get("monthlyOrganicClicks", data.get("organic_clicks", 0)) or 0

            if seo_clicks > 0:
                est_total = round(seo_clicks * PPC_MULTIPLIER)  # Optional
                return {
                    "domain": domain,
                    "seo_clicks": seo_clicks,  # SEO-only output
                    "est_total_visits": est_total,
                    "status": "ok",
                }
            else:
                print(f"[Debug] No SEO data in response from {base_url}: {data.get('error', 'Empty')[:100]}")

        except requests.exceptions.HTTPError as e:
            resp = e.response
            print(f"[SpyFu HTTP {resp.status_code}] {domain} on {base_url}: {e}")
            print(f"Body: {resp.text[:300]}...")  # Full error (e.g., "API disabled")
        except Exception as e:
            print(f"[SpyFu Error] {domain} on {base_url}: {e}")

    return {
        "domain": domain,
        "seo_clicks": None,
        "est_total_visits": None,
        "status": "failed",
        "error": "All endpoints failed—check Pro activation",
    }

# =========================================================
# 🔁 Batch helper
# =========================================================
def batch_fetch_seo_clicks(domains: List[str], delay: float = 0.25, max_retries: int = 2) -> List[Dict[str, Any]]:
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
        result["badge"] = "Unknown visits (fallback to SimilarWeb)" if result["status"] == "failed" or (result["seo_clicks"] and result["seo_clicks"] < 1000) else "Full data (SEO clicks)"
        results.append(result)
        time.sleep(delay)
    return results

# =========================================================
# 🧪 Local test runner
# =========================================================
if __name__ == "__main__":
    test_domains = ["nike.com", "gymshark.com", "shecurve.com"]
    print("\n" + "=" * 80)
    print("🧩 SPYFU API TEST (v1/v2 Endpoints)")
    print("💡 Requires Pro ($79/mo) + active API in dashboard.")
    print("=" * 80 + "\n")

    if not SPYFU_API_KEY:
        print("❌ No key! Add SPYFU_API_KEY in Secrets.")
    else:
        print(f"🔑 Key: {'✅ ID:secret' if ':' in SPYFU_API_KEY else '⚠️ Secret only'}")

    results = batch_fetch_seo_clicks(test_domains)
    for r in results:
        print(f"\n📊 {r['domain']}: {r['seo_clicks']} SEO clicks | Est total: {r['est_total_visits']} | Status: {r['status']} | Badge: {r['badge']}")
        if r.get('error'):
            print(f"   ❌ {r['error']}")

    print("\n" + "=" * 80)
    print("🚀 404? Upgrade/activate Pro at spyfu.com/account/api. Email support@spyfu.com with key/error.")