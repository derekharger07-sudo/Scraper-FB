import os
import time
import requests
import base64
from typing import Dict, Any, List

# Load .env file if running locally (for connecting local scraper to Replit database)
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass  # dotenv not required in Replit

# =========================================================
# 🔑 SpyFu API credentials (from Replit Secrets or .env file)
# =========================================================
SPYFU_API_KEY = os.getenv("SPYFU_API_KEY", "")

if ":" in SPYFU_API_KEY:
    API_ID, SECRET_KEY = SPYFU_API_KEY.split(":", 1)
else:
    API_ID = None
    SECRET_KEY = SPYFU_API_KEY

# ✅ Exact endpoint from official SpyFu docs:
BASE_URL = "https://api.spyfu.com/apis/serp_api/v2/seo/getLiveSeoStats"

PPC_MULTIPLIER = 1.10  # Optional total visits adjustment


# =========================================================
# 🧠 Core Function
# =========================================================
def get_seo_clicks(domain: str, country_code: str = "US") -> Dict[str, Any]:
    """
    Fetch live SEO clicks using official SpyFu v2 endpoint.
    Returns monthlyOrganicClicks and related SEO metrics.
    """
    params = {
        "query": domain,
        "countryCode": country_code,
    }
    headers = {
        "accept": "application/json",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    }

    # Auth: Basic Auth primary (SpyFu requires username:password)
    if API_ID and SECRET_KEY:
        credentials = base64.b64encode(f"{API_ID}:{SECRET_KEY}".encode()).decode()
        headers["Authorization"] = f"Basic {credentials}"
    elif SECRET_KEY:
        params["api_key"] = SECRET_KEY  # fallback if API only key works

    try:
        resp = requests.get(BASE_URL, params=params, headers=headers, timeout=15)
        # 🔒 Security: Don't log full URL with API key
        print(f"[Debug] SpyFu API for {domain}: Status {resp.status_code}")
        resp.raise_for_status()

        data = resp.json()

        # Parse result per docs example
        if data.get("resultCount", 0) > 0:
            seo_clicks = int(data.get("monthlyOrganicClicks", 0))
            click_value = data.get("monthlyOrganicClickValue", 0)
            total_volume = data.get("totalSearchVolume", 0)

            est_total = round(seo_clicks * PPC_MULTIPLIER)
            return {
                "domain": domain,
                "seo_clicks": seo_clicks,
                "est_total_visits": est_total,
                "click_value": click_value,
                "total_volume": total_volume,
                "status": "ok",
            }
        else:
            print(f"[Debug] No results: {data}")
            return {
                "domain": domain,
                "seo_clicks": None,
                "status": "failed",
                "error": "No resultCount",
            }

    except requests.exceptions.HTTPError as e:
        resp = e.response
        # 🔒 Security: Don't log the full URL (contains API key)
        print(f"[SpyFu HTTP {resp.status_code}] {domain}: Server error")
        print(f"Body: {resp.text[:300]}...")
        return {
            "domain": domain,
            "seo_clicks": None,
            "status": "failed",
            "error": f"HTTP {resp.status_code}",
        }
    except Exception as e:
        print(f"[SpyFu Error] {domain}: {e}")
        return {
            "domain": domain,
            "seo_clicks": None,
            "status": "failed",
            "error": str(e),
        }


# =========================================================
# 🔁 Batch Helper
# =========================================================
def batch_fetch_seo_clicks(
    domains: List[str], country_code: str = "US", delay: float = 0.3, max_retries: int = 2
) -> List[Dict[str, Any]]:
    results = []
    for i, domain in enumerate(domains, 1):
        print(f"[{i}/{len(domains)}] Fetching SpyFu SEO stats for {domain}...")
        result = get_seo_clicks(domain, country_code)
        retries = 0
        while result["status"] == "failed" and retries < max_retries:
            print(f"  Retrying {domain} (attempt {retries + 1})...")
            time.sleep(1.5)
            result = get_seo_clicks(domain, country_code)
            retries += 1
        results.append(result)
        time.sleep(delay)
    return results


# =========================================================
# 🧪 Local test runner
# =========================================================
if __name__ == "__main__":
    test_domains = ["nike.com", "gymshark.com", "shein.com"]
    print("\n" + "=" * 80)
    print("🧩 SPYFU API TEST (v2 Live SEO Stats)")
    print("💡 Endpoint: /apis/serp_api/v2/seo/getLiveSeoStats")
    print("=" * 80 + "\n")

    if not SPYFU_API_KEY:
        print("❌ No key! Add SPYFU_API_KEY in Secrets.")
    else:
        print(f"🔑 Key: {'✅ ID:secret' if ':' in SPYFU_API_KEY else '⚠️ Secret only'}")

    results = batch_fetch_seo_clicks(test_domains)
    for r in results:
        print(
            f"\n📊 {r['domain']}: {r['seo_clicks']} SEO clicks | Est total: {r.get('est_total_visits')} | Status: {r['status']}"
        )
        if r.get("error"):
            print(f"   ❌ {r['error']}")

    print("\n" + "=" * 80)
    print(
        "🚀 If you get 401 (Unauthorized), double-check that your API_ID:SECRET_KEY is correct in SPYFU_API_KEY."
    )
