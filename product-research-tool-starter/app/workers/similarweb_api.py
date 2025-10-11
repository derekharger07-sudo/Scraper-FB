import os
import requests

RAPIDAPI_KEY = os.getenv("RAPIDAPI_KEY", "0021f31222mshc787216197e8947p13e89bjsn11276befd073")
BASE_URL = "https://similarweb-data.p.rapidapi.com"

HEADERS = {
    "x-rapidapi-key": RAPIDAPI_KEY,
    "x-rapidapi-host": "similarweb-data.p.rapidapi.com"
}

def get_monthly_visits(domain: str) -> dict:
    """
    Fetch monthly visit data for a given domain from SimilarWeb RapidAPI.
    """
    url = f"{BASE_URL}/v1/website/{domain}/total-traffic-and-engagement"
    params = {"country": "world"}

    try:
        res = requests.get(url, headers=HEADERS, params=params, timeout=10)
        res.raise_for_status()
        data = res.json()
        result = {
            "domain": domain,
            "visits": data.get("visits", {}).get("value"),
            "avg_visit_duration": data.get("engagement", {}).get("averageVisitDuration"),
            "pages_per_visit": data.get("engagement", {}).get("pagesPerVisit"),
            "bounce_rate": data.get("engagement", {}).get("bounceRate"),
        }
        return result
    except Exception as e:
        print(f"❌ Error fetching SimilarWeb data for {domain}: {e}")
        return {"domain": domain, "visits": None}
