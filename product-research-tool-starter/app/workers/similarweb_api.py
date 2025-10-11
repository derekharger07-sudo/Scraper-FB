import os
import requests

# 🔑 Your RapidAPI credentials
RAPIDAPI_KEY = os.getenv("RAPIDAPI_KEY", "0021f31222mshc787216197e8947p13e89bjsn11276befd073")

BASE_URL = "https://similarweb-data.p.rapidapi.com/v1/website"
HEADERS = {
    "x-rapidapi-key": RAPIDAPI_KEY,
    "x-rapidapi-host": "similarweb-data.p.rapidapi.com",
    "Accept": "application/json"
}


def get_monthly_visits(domain: str) -> dict:
    """
    Fetch ONLY monthly visit data for a given domain from SimilarWeb RapidAPI.
    Returns:
        {"domain": "example.com", "monthly_visits": 1234567}
    """
    url = f"{BASE_URL}/{domain}/total-traffic-and-engagement"
    params = {"country": "world"}

    try:
        res = requests.get(url, headers=HEADERS, params=params, timeout=15)
        res.raise_for_status()
        data = res.json()

        visits = None

        # Some responses nest visits differently — handle both cases
        if "visits" in data:
            visits = data.get("visits", {}).get("value") if isinstance(data.get("visits"), dict) else data.get("visits")
        elif "traffic" in data:
            visits = data["traffic"].get("visits")

        result = {
            "domain": domain,
            "monthly_visits": visits
        }

        print(f"✅ {domain} — Monthly Visits: {visits}")
        return result

    except requests.exceptions.RequestException as e:
        print(f"❌ Error fetching monthly visits for {domain}: {e}")
        return {"domain": domain, "monthly_visits": None}
