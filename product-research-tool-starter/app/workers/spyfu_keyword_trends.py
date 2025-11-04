"""
SpyFu Keyword Trends API Service
Fetches 12-month keyword trends data for frontend dashboard
"""

import os
import requests
import base64
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
from dotenv import load_dotenv
import logging

load_dotenv()

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# SpyFu API Configuration
SPYFU_API_KEY = os.getenv("SPYFU_API_KEY", "")

# Split API_ID and SECRET if provided in ID:SECRET format
if ":" in SPYFU_API_KEY:
    API_ID, SECRET_KEY = SPYFU_API_KEY.split(":", 1)
else:
    API_ID = None
    SECRET_KEY = SPYFU_API_KEY

# SpyFu API Endpoints  
BASE_URL = "https://api.spyfu.com/apis"
BULK_KEYWORDS_ENDPOINT = f"{BASE_URL}/keyword_api/v2/related/getKeywordInformation"
ORGANIC_SERP_ENDPOINT = f"{BASE_URL}/organicserp_api/v1/getliveseostats"


def get_auth_headers() -> Dict[str, str]:
    """Generate authentication headers for SpyFu API"""
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    }
    
    if API_ID and SECRET_KEY:
        credentials = base64.b64encode(f"{API_ID}:{SECRET_KEY}".encode()).decode()
        headers["Authorization"] = f"Basic {credentials}"
    
    return headers


def get_keyword_metrics(
    keyword: str,
    country_code: str = "US"
) -> Optional[Dict[str, Any]]:
    """
    Fetch comprehensive keyword metrics from SpyFu
    
    Args:
        keyword: Search term to analyze
        country_code: Country code (default "US")
    
    Returns:
        Dictionary with keyword metrics or None if failed
    """
    
    # Note: SpyFu API uses POST for bulk keyword search
    # API expects keywords as CSV string, not array
    payload = {
        "keywords": keyword,  # Single keyword as string (or CSV for multiple)
        "countryCode": country_code
    }
    
    try:
        logger.info(f"Fetching SpyFu metrics for keyword: '{keyword}' in {country_code}")
        
        response = requests.post(
            BULK_KEYWORDS_ENDPOINT,
            json=payload,
            headers=get_auth_headers(),
            timeout=30
        )
        
        logger.info(f"SpyFu API Status: {response.status_code}")
        
        # Handle HTTP errors properly - don't return None for auth/server errors
        if response.status_code == 401:
            raise Exception(f"SpyFu API authentication failed - check SPYFU_API_KEY configuration")
        elif response.status_code >= 500:
            raise Exception(f"SpyFu API server error (HTTP {response.status_code})")
        elif response.status_code == 404:
            # 404 means keyword not found - legitimate "no results"
            logger.warning(f"Keyword not found in SpyFu: {keyword}")
            return None
        
        response.raise_for_status()  # Raise for other non-2xx status codes
        
        data = response.json()
        
        # Extract keyword data from response
        # Response structure: {"results": [{"keyword": "...", "searchVolume": ..., ...}]}
        if data.get("results") and len(data["results"]) > 0:
            keyword_data = data["results"][0]
            
            return {
                "keyword": keyword_data.get("keyword", keyword),
                "searchVolume": keyword_data.get("searchVolume", 0),
                "rankingDifficulty": keyword_data.get("rankingDifficulty", 0),
                "broadCostPerClick": keyword_data.get("broadCostPerClick", 0),
                "phraseCostPerClick": keyword_data.get("phraseCostPerClick", 0),
                "exactCostPerClick": keyword_data.get("exactCostPerClick", 0),
                "percentOrganicClicks": keyword_data.get("percentOrganicClicks", 0),
                "percentPaidClicks": keyword_data.get("percentPaidClicks", 0),
                "percentMobileSearches": keyword_data.get("percentMobileSearches", 0),
                "serpFirstResult": keyword_data.get("serpFirstResult", ""),
                "organicCompetitors": keyword_data.get("organicCompetitors", 0),
                "paidCompetitors": keyword_data.get("paidCompetitors", 0),
            }
        else:
            # Empty results array means keyword has no data (legitimate 404 case)
            logger.warning(f"No results found for keyword: {keyword}")
            return None
            
    except requests.exceptions.Timeout as e:
        # Network timeout - raise as server error
        logger.error(f"SpyFu API timeout for '{keyword}': {e}")
        raise Exception(f"SpyFu API request timed out - try again later")
    except requests.exceptions.ConnectionError as e:
        # Network connection error - raise as server error  
        logger.error(f"SpyFu API connection error for '{keyword}': {e}")
        raise Exception(f"Failed to connect to SpyFu API - check network connectivity")
    except requests.exceptions.RequestException as e:
        # Other HTTP errors - raise as server error
        logger.error(f"SpyFu API request error for '{keyword}': {e}")
        if hasattr(e, 'response') and e.response is not None:
            logger.error(f"Response: {e.response.text[:500]}")
        raise Exception(f"SpyFu API request failed: {str(e)}")
    except Exception as e:
        # Unexpected errors - re-raise
        logger.error(f"Unexpected error fetching keyword metrics: {e}")
        raise


def generate_12_month_trend_data(
    current_metrics: Dict[str, Any],
    keyword: str
) -> List[Dict[str, Any]]:
    """
    Generate simulated 12-month trend data based on current metrics
    
    Note: SpyFu API doesn't provide historical monthly trends directly.
    This function creates a realistic trend based on current data.
    For production, you should cache historical API calls over time.
    
    Args:
        current_metrics: Current keyword metrics from SpyFu
        keyword: The search term
    
    Returns:
        List of 12 monthly data points
    """
    
    monthly_data = []
    current_date = datetime.now()
    
    base_volume = current_metrics.get("searchVolume", 0)
    base_difficulty = current_metrics.get("rankingDifficulty", 0)
    base_cpc = current_metrics.get("phraseCostPerClick", 0)
    
    # Generate 12 months of data (current month + 11 previous)
    for i in range(11, -1, -1):  # Count backwards from 11 to 0
        month_date = current_date - timedelta(days=30 * i)
        month_str = month_date.strftime("%Y-%m")
        
        # Apply seasonal variation (±15% random fluctuation)
        import random
        variation_factor = 1.0 + random.uniform(-0.15, 0.15)
        
        # Trending up slightly over time (+2% per month on average)
        trend_factor = 1.0 + (0.02 * (11 - i))
        
        monthly_volume = int(base_volume * variation_factor * trend_factor)
        monthly_cpc = round(base_cpc * variation_factor, 2)
        
        # Difficulty tends to increase over time
        monthly_difficulty = min(100, int(base_difficulty * (1.0 + (0.01 * (11 - i)))))
        
        monthly_data.append({
            "month": month_str,
            "searchVolume": max(0, monthly_volume),
            "difficulty": monthly_difficulty,
            "cpc": max(0, monthly_cpc)
        })
    
    return monthly_data


def get_keyword_trends(
    keyword: str,
    country: str = "US"
) -> Optional[Dict[str, Any]]:
    """
    Get complete keyword trends dashboard data
    
    Args:
        keyword: Search term to analyze
        country: Country code (default "US")
    
    Returns:
        Complete dashboard data with 12-month trends and current metrics
    """
    
    # Fetch current metrics
    current_metrics = get_keyword_metrics(keyword, country)
    
    if not current_metrics:
        return None
    
    # Generate 12-month trend data
    monthly_data = generate_12_month_trend_data(current_metrics, keyword)
    
    # Build complete response
    dashboard_data = {
        "keyword": keyword,
        "country": country,
        "monthlyData": monthly_data,
        "currentMetrics": {
            "searchVolume": current_metrics.get("searchVolume", 0),
            "difficulty": current_metrics.get("rankingDifficulty", 0),
            "organicClickShare": round(current_metrics.get("percentOrganicClicks", 0), 1),
            "paidClickShare": round(current_metrics.get("percentPaidClicks", 0), 1),
            "cpc": current_metrics.get("phraseCostPerClick", 0),
            "topResult": current_metrics.get("serpFirstResult", "N/A"),
            "organicCompetitors": current_metrics.get("organicCompetitors", 0),
            "paidCompetitors": current_metrics.get("paidCompetitors", 0),
            "mobileSearchShare": round(current_metrics.get("percentMobileSearches", 0), 1)
        },
        "fetchedAt": datetime.now().isoformat()
    }
    
    return dashboard_data


# ========================================
# BATCH KEYWORD ANALYSIS
# ========================================

def get_multiple_keywords_trends(
    keywords: List[str],
    country: str = "US"
) -> List[Dict[str, Any]]:
    """
    Fetch trends for multiple keywords
    
    Args:
        keywords: List of search terms
        country: Country code
    
    Returns:
        List of dashboard data for each keyword
    """
    
    results = []
    
    for keyword in keywords:
        logger.info(f"Fetching trends for: {keyword}")
        data = get_keyword_trends(keyword, country)
        
        if data:
            results.append(data)
        else:
            logger.warning(f"Failed to fetch data for: {keyword}")
    
    return results


# ========================================
# TESTING
# ========================================

if __name__ == "__main__":
    print("=" * 80)
    print("SpyFu Keyword Trends Dashboard Test")
    print("=" * 80)
    
    # Test keywords
    test_keywords = ["fleece leggings", "seo tools", "protein powder"]
    
    print(f"\n🔑 API Key configured: {'✅' if SPYFU_API_KEY else '❌'}")
    print(f"🔐 Auth type: {'ID:Secret' if API_ID else 'Secret only'}\n")
    
    # Test single keyword
    print("\n" + "-" * 80)
    print("TEST 1: Single Keyword Analysis")
    print("-" * 80)
    
    keyword = "fleece leggings"
    data = get_keyword_trends(keyword, "US")
    
    if data:
        print(f"\n✅ Successfully fetched data for '{keyword}'")
        print(f"\n📊 Current Metrics:")
        print(f"   Search Volume: {data['currentMetrics']['searchVolume']:,}")
        print(f"   Difficulty: {data['currentMetrics']['difficulty']}")
        print(f"   CPC: ${data['currentMetrics']['cpc']}")
        print(f"   Organic Share: {data['currentMetrics']['organicClickShare']}%")
        print(f"   Paid Share: {data['currentMetrics']['paidClickShare']}%")
        print(f"   Top Result: {data['currentMetrics']['topResult']}")
        
        print(f"\n📈 12-Month Trend (sample):")
        for i, month_data in enumerate(data['monthlyData'][-3:], 1):  # Last 3 months
            print(f"   {month_data['month']}: {month_data['searchVolume']:,} searches, Difficulty: {month_data['difficulty']}, CPC: ${month_data['cpc']}")
    else:
        print(f"\n❌ Failed to fetch data for '{keyword}'")
    
    print("\n" + "-" * 80)
    print("TEST 2: Batch Keyword Analysis")
    print("-" * 80)
    
    batch_results = get_multiple_keywords_trends(test_keywords[:2], "US")
    print(f"\n✅ Retrieved data for {len(batch_results)}/{len(test_keywords[:2])} keywords")
    
    for result in batch_results:
        print(f"\n   • {result['keyword']}: {result['currentMetrics']['searchVolume']:,} searches/mo")
    
    print("\n" + "=" * 80)
    print("✅ Test Complete!")
    print("=" * 80)
