import os
import time
import requests
import base64
from typing import Dict, Any, List
from datetime import datetime

SPYFU_API_KEY = os.getenv("SPYFU_API_KEY", "")

if ":" in SPYFU_API_KEY:
    API_ID, SECRET_KEY = SPYFU_API_KEY.split(":", 1)
else:
    API_ID = None
    SECRET_KEY = SPYFU_API_KEY

ENDPOINTS = [
    "https://www.spyfu.com/api/v1/core",
    "https://www.spyfu.com/api/v1/domain-overview",
    "https://www.spyfu.com/api/v2/domain-stats"
]

PPC_MULTIPLIER = 1.10

def get_seo_clicks(domain: str) -> Dict[str, Any]:
    params_base = {"domain": domain}
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"  # Mimic browser to avoid blocks
    }

    if SECRET_KEY:
        params_base["api_key"] = SECRET_KEY
    if API_ID and SECRET_KEY:
        credentials = base64.b64encode(f"{API_ID}:{SECRET_KEY}".encode()).decode()
        headers["Authorization"] = f"Basic {credentials}"

    current_date = datetime.now().strftime("%Y-%m")  # Dynamic YYYY-MM

    for i, base_url in enumerate(ENDPOINTS, 1):
        params = params_base.copy()
        if "v2" in base_url:
            params["date"] = current_date

        try:
            resp = requests.get(base_url, params=params, headers=headers, timeout=12)
            print(f"[Debug] Tried {base_url}: Status {resp.status_code}")

            if resp.status_code == 404:
                print(f"Body: {resp.text[:300]}...")  # 404 details
                continue
            resp.raise_for_status()

            data = resp.json()

            # Enhanced error check in JSON
            if data.get("error"):
                print(f"[SpyFu JSON Error] {data['error']}")
                continue

            seo_clicks = 0
            results = data.get("results", []) or data.get("data", [])
            if results:
                latest = results[0]
                seo_clicks = latest.get("monthlyOrganicClicks", latest.get("organic_clicks", 0)) or 0
            else:
                seo_clicks = data.get("monthlyOrganicClicks", data.get("organic_clicks", 0)) or 0

            if seo_clicks > 0:
                est_total = round(seo_clicks * PPC_MULTIPLIER)
                return {
                    "domain": domain,
                    "seo_clicks": seo_clicks,
                    "est_total_visits": est_total,
                    "status": "ok",
                }
            else:
                print(f"[Debug] No SEO data: {data}")

        except requests.exceptions.HTTPError as e:
            resp = e.response
            print(f"[SpyFu HTTP {resp.status_code}] {domain} on {base_url}: {e}")
            print(f"Body: {resp.text[:300]}...")
        except Exception as e:
            print(f"[SpyFu Error] {domain} on {base_url}: {e}")

    return {
        "domain": domain,
        "seo_clicks": None,
        "est_total_visits": None,
        "status": "failed",
        "error": "All endpoints failed—check Pro activation",
    }

# Batch and test runner unchanged (excellent as-is)
# ... (rest of your code)