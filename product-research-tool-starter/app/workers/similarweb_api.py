import os
import requests

# ✅ Your RapidAPI credentials
RAPIDAPI_KEY = os.getenv("RAPIDAPI_KEY", "0021f31222mshc787216197e8947p13e89bjsn11276befd073")
BASE_URL = "https://similarweb12.p.rapidapi.com/v2/website-analytics/"
HEADERS = {
    "x-rapidapi-key": RAPIDAPI_KEY,
    "x-rapidapi-host": "similarweb12.p.rapidapi.com",
    "Accept": "application/json"
}

def get_monthly_visits(domain: str) -> dict:
    """
    Fetch monthly visit data for a given domain from SimilarWeb12 API.
    """
    params = {"domain": domain}

    try:
        res = requests.get(BASE_URL, headers=HEADERS, params=params, timeout=15)
        res.raise_for_status()
        data = res.json()

        # Extract total visits count if present
        visits = None
        if data.get("status") == "success":
            visits = data.get("visitsTotalCount")

        result = {"domain": domain, "monthly_visits": visits}
        print(f"✅ {domain} — Monthly Visits: {visits}")
        return result

    except requests.exceptions.HTTPError as e:
        print(f"❌ HTTP error for {domain}: {e} — {res.text if res is not None else ''}")
        return {"domain": domain, "monthly_visits": None}

    except Exception as e:
        print(f"❌ General error fetching data for {domain}: {e}")
        return {"domain": domain, "monthly_visits": None}
