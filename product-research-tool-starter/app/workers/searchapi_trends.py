import os
import requests
from datetime import datetime
from typing import Dict, Any, List, Optional


SEARCHAPI_BASE_URL = "https://www.searchapi.io/api/v1/search"


def get_google_trends_timeseries(
    keyword: str,
    geo: str = "US",
    time_range: str = "today 12-m",
    category: int = 0
) -> Dict[str, Any]:
    """
    Get historical trend data for keyword(s) over time.
    
    Args:
        keyword: Single keyword or comma-separated keywords (e.g., "keyword1,keyword2,keyword3")
        geo: Country code (default: US)
        time_range: Time period (default: "today 12-m" = 12 months)
        category: Category ID (default: 0 = all categories)
    
    Returns:
        Dictionary with timeseries data points, timestamps, and metadata
    """
    try:
        api_key = os.getenv("SEARCHAPI_KEY")
        if not api_key:
            raise ValueError("SEARCHAPI_KEY environment variable not set")
        
        params = {
            "engine": "google_trends",
            "api_key": api_key,
            "data_type": "TIMESERIES",
            "q": keyword,
            "geo": geo,
            "time": time_range,
            "cat": category
        }
        
        response = requests.get(SEARCHAPI_BASE_URL, params=params, timeout=30)
        response.raise_for_status()
        
        data = response.json()
        
        return {
            "status": "success",
            "data_type": "TIMESERIES",
            "keyword": keyword,
            "geo": geo,
            "time_range": time_range,
            "timeseries": data.get("timeseries", []),
            "metadata": {
                "total_data_points": len(data.get("timeseries", [])),
                "date_range": {
                    "start": data.get("timeseries", [{}])[0].get("date", "N/A") if data.get("timeseries") else "N/A",
                    "end": data.get("timeseries", [{}])[-1].get("date", "N/A") if data.get("timeseries") else "N/A"
                }
            }
        }
    except Exception as e:
        return {
            "status": "error",
            "error": str(e)
        }


def get_google_trends_geo_map(
    keyword: str,
    geo: str = "US",
    region: Optional[str] = None
) -> Dict[str, Any]:
    """
    Get interest by region/geography for a keyword.
    
    Args:
        keyword: Keyword to analyze
        geo: Country code (default: US)
        region: Specific region to drill down (optional)
    
    Returns:
        Dictionary with regional breakdown of interest
    """
    try:
        api_key = os.getenv("SEARCHAPI_KEY")
        if not api_key:
            raise ValueError("SEARCHAPI_KEY environment variable not set")
        
        params = {
            "engine": "google_trends",
            "api_key": api_key,
            "data_type": "GEO_MAP",
            "q": keyword,
            "geo": geo
        }
        
        if region:
            params["region"] = region
        
        response = requests.get(SEARCHAPI_BASE_URL, params=params, timeout=30)
        response.raise_for_status()
        
        data = response.json()
        
        return {
            "status": "success",
            "data_type": "GEO_MAP",
            "keyword": keyword,
            "geo": geo,
            "region": region or "all",
            "geo_map": data.get("geo_map", []),
            "metadata": {
                "total_regions": len(data.get("geo_map", [])),
                "top_region": data.get("geo_map", [{}])[0] if data.get("geo_map") else None
            }
        }
    except Exception as e:
        return {
            "status": "error",
            "error": str(e)
        }


def get_google_trends_related_queries(
    keyword: str,
    geo: str = "US"
) -> Dict[str, Any]:
    """
    Get related search queries for a keyword.
    
    Args:
        keyword: Keyword to analyze
        geo: Country code (default: US)
    
    Returns:
        Dictionary with related queries (rising and top)
    """
    try:
        api_key = os.getenv("SEARCHAPI_KEY")
        if not api_key:
            raise ValueError("SEARCHAPI_KEY environment variable not set")
        
        params = {
            "engine": "google_trends",
            "api_key": api_key,
            "data_type": "RELATED_QUERIES",
            "q": keyword,
            "geo": geo
        }
        
        response = requests.get(SEARCHAPI_BASE_URL, params=params, timeout=30)
        response.raise_for_status()
        
        data = response.json()
        
        return {
            "status": "success",
            "data_type": "RELATED_QUERIES",
            "keyword": keyword,
            "geo": geo,
            "related_queries": data.get("related_queries", {}),
            "metadata": {
                "top_queries_count": len(data.get("related_queries", {}).get("top", [])),
                "rising_queries_count": len(data.get("related_queries", {}).get("rising", []))
            }
        }
    except Exception as e:
        return {
            "status": "error",
            "error": str(e)
        }


def get_google_trends_related_topics(
    keyword: str,
    geo: str = "US"
) -> Dict[str, Any]:
    """
    Get related topics for a keyword.
    
    Args:
        keyword: Keyword to analyze
        geo: Country code (default: US)
    
    Returns:
        Dictionary with related topics (rising and top)
    """
    try:
        api_key = os.getenv("SEARCHAPI_KEY")
        if not api_key:
            raise ValueError("SEARCHAPI_KEY environment variable not set")
        
        params = {
            "engine": "google_trends",
            "api_key": api_key,
            "data_type": "RELATED_TOPICS",
            "q": keyword,
            "geo": geo
        }
        
        response = requests.get(SEARCHAPI_BASE_URL, params=params, timeout=30)
        response.raise_for_status()
        
        data = response.json()
        
        return {
            "status": "success",
            "data_type": "RELATED_TOPICS",
            "keyword": keyword,
            "geo": geo,
            "related_topics": data.get("related_topics", {}),
            "metadata": {
                "top_topics_count": len(data.get("related_topics", {}).get("top", [])),
                "rising_topics_count": len(data.get("related_topics", {}).get("rising", []))
            }
        }
    except Exception as e:
        return {
            "status": "error",
            "error": str(e)
        }
