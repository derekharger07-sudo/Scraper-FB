import os
import requests

# 🔑 Your RapidAPI credentials
RAPIDAPI_KEY = os.getenv("RAPIDAPI_KEY", "0021f31222mshc787216197e8947p13e89bjsn11276befd073")
BASE_URL = "https://similarweb12.p.rapidapi.com"

HEADERS = {
    "x-rapidapi-key": RAPIDAPI_KEY,
    "x-rapidapi-host": "similarweb12.p.rapidapi.com",
    "Accept": "application/json"
}

def get_monthly_visits(domain: str) -> dict:
    """
    Fetch monthly visit data for a given domain from SimilarWeb RapidAPI (v2 endpoint).
    """
    url = f"{BASE_URL}/v2/total-traffic-and-engagement"
    params = {"domain": domain, "country": "world"}

    try:
        res = requests.get(url, headers=HEADERS, params=params, timeout=15)
        res.raise_for_status()
        data = res.json()

        result = {
            "domain": domain,
            "visits": data.get("visits"),
            "avg_visit_duration": data.get("averageVisitDuration"),
            "pages_per_visit": data.get("pagesPerVisit"),
            "bounce_rate": data.get("bounceRate"),
        }

        print(f"✅ Fetched SimilarWeb data for {domain}: {result}")
        return result

    except requests.exceptions.HTTPError as e:
        if res.status_code == 403:
            print(f"❌ Forbidden (403): API key lacks access to SimilarWeb v2 endpoint for {domain}")
        elif res.status_code == 429:
            print(f"⚠️ Rate limit hit for {domain} — try again later or upgrade your plan.")
        else:
            print(f"❌ HTTP error fetching data for {domain}: {e}")
        return {"domain": domain, "visits": None}

    except Exception as e:
        print(f"❌ General error fetching data for {domain}: {e}")
        return {"domain": domain, "visits": None}
