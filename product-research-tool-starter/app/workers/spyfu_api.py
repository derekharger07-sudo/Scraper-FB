import os
import time
import requests
from typing import Dict, Any, List
from requests.auth import HTTPBasicAuth

# =========================================================
# 🔑 SpyFu API credentials
# =========================================================
SPYFU_API_KEY = os.getenv("SPYFU_API_KEY", "")

if ":" in SPYFU_API_KEY:
    API_ID, SECRET_KEY = SPYFU_API_KEY.split(":", 1)
else:
    API_ID, SECRET_KEY = SPYFU_API_KEY, ""

# SpyFu US endpoint for domain metrics
BASE_URL_US = "https://www.spyfu.com/apis/core_api/get_domain_metrics_us"

# Optional adjustment to approximate PPC influence
PPC_MULTIPLIER = 1.10


# =========================================================
# 🧠 Core Function
# =========================================================
def get_seo_clicks(domain: str) -> Dict[str, Any]:
    """
    Fetch estimated SEO clicks using SpyFu’s Domain Metrics API (US region).
    Returns organic clicks, paid clicks, and ad budget.
    """
    params = {"domain": domain, "api_key": SECRET_KEY or API_ID}

    try:
        resp = requests.get(BASE_URL_US, params=params, timeout=12)
        resp.raise_for_status()

        data = resp.json()
        seo_clicks = data.get("organic_clicks_per_month", 0) or 0

        return {
            "domain": domain,
            "seo_clicks": seo_clicks,
            "est_total_visits": round(seo_clicks * PPC_MULTIPLIER),
            "paid_clicks": data.get("paid_clicks_per_month", 0),
            "ad_budget": data.get("monthly_adwords_budget", 0),
            "status": "ok",
        }

    except Exception as e:
        err_text = ""
        try:
            err_text = resp.text[:200]  # capture first 200 chars of response body
        except Exception:
            pass

        print(f"[SpyFu Error] {domain}: {e}\nResponse: {err_text}")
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
# 🔁 Batch helper
# =========================================================
def batch_fetch_seo_clicks(domains: List[str], delay: float = 0.25) -> List[Dict[str, Any]]:
    """
    Fetch SEO clicks for multiple domains with rate limiting.
    """
    results = []
    for i, domain in enumerate(domains, 1):
        print(f"[{i}/{len(domains)}] Fetching SpyFu data for {domain}...")
        results.append(get_seo_clicks(domain))
        time.sleep(delay)
    return results


# =========================================================
# 🧪 Local test runner
# =========================================================
if __name__ == "__main__":
    test_domains = ["gymshark.com", "nike.com", "shecurve.com"]
    print("\n" + "=" * 80)
    print("🧩 SPYFU API TEST (Domain Metrics Endpoint)")
    print("=" * 80 + "\n")

    results = batch_fetch_seo_clicks(test_domains)
    for r in results:
        print(r)
    print("\n" + "=" * 80)
