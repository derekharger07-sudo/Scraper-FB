"""
DataForSEO Traffic Estimator - Replaces SpyFu for domain traffic estimation.

Uses DataForSEO's Domain Analytics API to get organic traffic estimates,
then converts to monthly visits using the same tier-based algorithm as SpyFu.
"""

import os
import logging
import requests
import base64
from typing import Dict, Any, List, Optional

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

DATAFORSEO_LOGIN = os.getenv("DATAFORSEO_LOGIN")
DATAFORSEO_PASSWORD = os.getenv("DATAFORSEO_PASSWORD")

DOMAIN_ANALYTICS_URL = "https://api.dataforseo.com/v3/dataforseo_labs/google/domain_metrics_by_categories/live"
DOMAIN_OVERVIEW_URL = "https://api.dataforseo.com/v3/domain_analytics/whois/overview/live"
RANKED_KEYWORDS_URL = "https://api.dataforseo.com/v3/dataforseo_labs/google/ranked_keywords/live"

TIER_MULTIPLIERS = {
    "high": 66,
    "mid": 47,
    "low": 85
}

PPC_MULTIPLIER = 1.10


def _get_auth_headers() -> Dict[str, str]:
    """Create authorization headers for DataForSEO API."""
    if not DATAFORSEO_LOGIN or not DATAFORSEO_PASSWORD:
        raise ValueError("DataForSEO credentials not configured")
    
    credentials = f"{DATAFORSEO_LOGIN}:{DATAFORSEO_PASSWORD}"
    encoded = base64.b64encode(credentials.encode()).decode()
    
    return {
        "Authorization": f"Basic {encoded}",
        "Content-Type": "application/json"
    }


def get_domain_traffic(domain: str, country_code: str = "US") -> Dict[str, Any]:
    """
    Fetch domain traffic using DataForSEO's Ranked Keywords API.
    Returns organic traffic estimate similar to SpyFu's SEO clicks.
    
    Args:
        domain: Domain to analyze (e.g., "gymshark.com")
        country_code: Country code (default: US)
    
    Returns:
        Dictionary with organic_traffic, est_total_visits, and status
    """
    if not DATAFORSEO_LOGIN or not DATAFORSEO_PASSWORD:
        logger.error("DataForSEO credentials not found")
        return {
            "domain": domain,
            "organic_traffic": None,
            "status": "failed",
            "error": "DataForSEO credentials not configured"
        }
    
    try:
        logger.info(f"Fetching domain traffic for: {domain}")
        
        headers = _get_auth_headers()
        
        payload = [{
            "target": domain,
            "location_name": "United States" if country_code == "US" else country_code,
            "language_name": "English",
            "limit": 1
        }]
        
        response = requests.post(
            RANKED_KEYWORDS_URL,
            json=payload,
            headers=headers,
            timeout=30
        )
        
        logger.info(f"DataForSEO Status: {response.status_code} for {domain}")
        response.raise_for_status()
        
        data = response.json()
        
        if data.get("status_code") != 20000:
            error_msg = data.get("status_message", "Unknown error")
            logger.error(f"DataForSEO error: {error_msg}")
            return {
                "domain": domain,
                "organic_traffic": None,
                "status": "failed",
                "error": error_msg
            }
        
        tasks = data.get("tasks", [])
        if not tasks or not tasks[0].get("result"):
            return {
                "domain": domain,
                "organic_traffic": None,
                "status": "failed",
                "error": "No data returned"
            }
        
        result = tasks[0]["result"][0]
        metrics = result.get("metrics", {}).get("organic", {})
        
        etv = metrics.get("etv", 0)
        count = metrics.get("count", 0)
        pos_1 = metrics.get("pos_1", 0)
        pos_2_3 = metrics.get("pos_2_3", 0)
        
        organic_traffic = int(etv) if etv else 0
        
        est_total = estimate_monthly_visits_from_dataforseo(organic_traffic)
        
        return {
            "domain": domain,
            "organic_traffic": organic_traffic,
            "seo_clicks": organic_traffic,
            "est_total_visits": est_total,
            "ranked_keywords": count,
            "pos_1_keywords": pos_1,
            "pos_2_3_keywords": pos_2_3,
            "status": "ok"
        }
        
    except requests.exceptions.HTTPError as e:
        logger.error(f"DataForSEO HTTP error for {domain}: {e}")
        return {
            "domain": domain,
            "organic_traffic": None,
            "status": "failed",
            "error": str(e)
        }
    except Exception as e:
        logger.error(f"DataForSEO error for {domain}: {e}")
        return {
            "domain": domain,
            "organic_traffic": None,
            "status": "failed",
            "error": str(e)
        }


def estimate_monthly_visits_from_dataforseo(organic_traffic: int, tier: Optional[str] = None) -> int:
    """
    Converts DataForSEO's estimated organic traffic into total monthly visits.
    Uses the SAME tier-based algorithm as SpyFu for consistency.
    
    Args:
        organic_traffic: Monthly organic traffic estimate from DataForSEO (ETV)
        tier: Optional tier ("high", "mid", "low"). Auto-detected if None.
    
    Returns:
        Estimated total monthly visits
    """
    if organic_traffic is None or organic_traffic == 0:
        return 0
    
    if tier is None:
        if organic_traffic >= 1_500_000:
            tier = "high"
        elif organic_traffic >= 20_000:
            tier = "mid"
        else:
            tier = "low"
    
    multiplier = TIER_MULTIPLIERS.get(tier, 47)
    
    estimated_visits = organic_traffic * multiplier
    
    return int(estimated_visits)


def get_tier_from_traffic(organic_traffic: int) -> str:
    """Helper to determine tier based on organic traffic."""
    if organic_traffic is None or organic_traffic == 0:
        return "unknown"
    
    if organic_traffic >= 1_500_000:
        return "high"
    elif organic_traffic >= 20_000:
        return "mid"
    else:
        return "low"


def batch_fetch_domain_traffic(
    domains: List[str],
    country_code: str = "US",
    delay: float = 0.5,
    max_retries: int = 2
) -> List[Dict[str, Any]]:
    """
    Fetch traffic data for multiple domains.
    
    Args:
        domains: List of domains to analyze
        country_code: Country code
        delay: Delay between requests in seconds
        max_retries: Max retry attempts per domain
    
    Returns:
        List of traffic data dictionaries
    """
    import time
    
    results = []
    for i, domain in enumerate(domains, 1):
        logger.info(f"[{i}/{len(domains)}] Fetching DataForSEO traffic for {domain}...")
        
        result = get_domain_traffic(domain, country_code)
        retries = 0
        
        while result["status"] == "failed" and retries < max_retries:
            logger.info(f"  Retrying {domain} (attempt {retries + 1})...")
            time.sleep(2.0)
            result = get_domain_traffic(domain, country_code)
            retries += 1
        
        results.append(result)
        time.sleep(delay)
    
    return results


if __name__ == "__main__":
    test_domains = ["gymshark.com", "nike.com", "shopify.com"]
    print("\n" + "=" * 80)
    print("DataForSEO TRAFFIC ESTIMATOR TEST")
    print("Replacement for SpyFu - Same tier-based algorithm")
    print("=" * 80 + "\n")
    
    if not DATAFORSEO_LOGIN or not DATAFORSEO_PASSWORD:
        print("DataForSEO credentials not configured. Set DATAFORSEO_LOGIN and DATAFORSEO_PASSWORD.")
    else:
        results = batch_fetch_domain_traffic(test_domains)
        for r in results:
            tier = get_tier_from_traffic(r.get("organic_traffic", 0))
            print(f"\n{r['domain']}:")
            print(f"  Organic Traffic: {r.get('organic_traffic', 0):,}")
            print(f"  Est Total Visits: {r.get('est_total_visits', 0):,}")
            print(f"  Tier: {tier}")
            print(f"  Ranked Keywords: {r.get('ranked_keywords', 0):,}")
            print(f"  Status: {r['status']}")
            if r.get("error"):
                print(f"  Error: {r['error']}")
    
    print("\n" + "=" * 80)
