import os
import requests
from datetime import datetime
from typing import Dict, Any, List, Optional


SEARCHAPI_BASE_URL = "https://www.searchapi.io/api/v1/search"


def get_google_trends_timeseries(
    keyword: str = "",
    geo: str = "US",
    time_range: str = "today 5-y",
    category: int = 12
) -> Dict[str, Any]:
    """
    Get historical trend data using category-based approach.
    Uses cat parameter for Interest Over Time - Overall Category Trend.
    When keyword is provided, uses keyword-based search.
    
    Returns 5 years of data from SearchAPI with interest_over_time breakdown
    """
    try:
        api_key = os.getenv("SEARCHAPI_KEY")
        if not api_key:
            raise ValueError("SEARCHAPI_KEY environment variable not set")
        
        params = {
            "engine": "google_trends",
            "api_key": api_key,
            "data_type": "TIMESERIES",
            "geo": geo,
            "cat": category,
            "time_range": time_range
        }
        
        # Add keyword if provided (keyword search), otherwise use category trend
        if keyword and keyword.strip():
            params["q"] = keyword
        
        response = requests.get(SEARCHAPI_BASE_URL, params=params, timeout=60)
        response.raise_for_status()
        
        data = response.json()
        
        # Extract interest_over_time data from SearchAPI response
        interest_over_time = data.get("interest_over_time", {})
        timeline = interest_over_time.get("timeline_data", []) if isinstance(interest_over_time, dict) else []
        
        return {
            "status": "success",
            "data_type": "TIMESERIES",
            "keyword": keyword or f"Category {category}",
            "geo": geo,
            "time_range": time_range,
            "timeseries": timeline,
            "metadata": {
                "total_data_points": len(timeline),
                "date_range": {
                    "start": timeline[0].get("date", "N/A") if timeline else "N/A",
                    "end": timeline[-1].get("date", "N/A") if timeline else "N/A"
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
        
        response = requests.get(SEARCHAPI_BASE_URL, params=params, timeout=60)
        response.raise_for_status()
        
        data = response.json()
        
        # Extract interest_by_region from SearchAPI response
        interest_by_region = data.get("interest_by_region", [])
        
        return {
            "status": "success",
            "data_type": "GEO_MAP",
            "keyword": keyword,
            "geo": geo,
            "region": region or "all",
            "geo_map": interest_by_region,
            "metadata": {
                "total_regions": len(interest_by_region),
                "top_region": interest_by_region[0] if interest_by_region else None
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
        
        response = requests.get(SEARCHAPI_BASE_URL, params=params, timeout=60)
        response.raise_for_status()
        
        data = response.json()
        
        # Extract related_queries from SearchAPI response
        related_queries = data.get("related_queries", {})
        
        return {
            "status": "success",
            "data_type": "RELATED_QUERIES",
            "keyword": keyword,
            "geo": geo,
            "related_queries": related_queries,
            "metadata": {
                "top_queries_count": len(related_queries.get("top", [])) if isinstance(related_queries, dict) else 0,
                "rising_queries_count": len(related_queries.get("rising", [])) if isinstance(related_queries, dict) else 0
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
        
        response = requests.get(SEARCHAPI_BASE_URL, params=params, timeout=60)
        response.raise_for_status()
        
        data = response.json()
        
        # Extract related_topics from SearchAPI response
        related_topics = data.get("related_topics", {})
        
        return {
            "status": "success",
            "data_type": "RELATED_TOPICS",
            "keyword": keyword,
            "geo": geo,
            "related_topics": related_topics,
            "metadata": {
                "top_topics_count": len(related_topics.get("top", [])) if isinstance(related_topics, dict) else 0,
                "rising_topics_count": len(related_topics.get("rising", [])) if isinstance(related_topics, dict) else 0
            }
        }
    except Exception as e:
        return {
            "status": "error",
            "error": str(e)
        }
