"""
DataForSEO Google Trends API Integration
Fetches Google Trends data for keywords with support for:
- Current year data (53 weekly points)
- 5-year historical data (262 weekly points)
- Custom date ranges
"""

import os
import logging
import requests
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
import base64

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

DATAFORSEO_LOGIN = os.getenv("DATAFORSEO_LOGIN")
DATAFORSEO_PASSWORD = os.getenv("DATAFORSEO_PASSWORD")
DATAFORSEO_API_URL = "https://api.dataforseo.com/v3/keywords_data/google_trends/explore/live"


def get_dataforseo_trends_5year(keyword: str, location_name: str = "United States", data_type: str = "web") -> Dict[str, Any]:
    """
    Fetch 5 years of Google Trends data for a keyword using DataForSEO API.
    Returns 262 weekly data points covering the full 5-year span.
    
    Args:
        keyword: The keyword to analyze
        location_name: Location name (e.g., "United States")
        data_type: Type of data (web, news, images, youtube, froogle)
        
    Returns:
        Dictionary with 262 weekly data points for 5 years
    """
    if not DATAFORSEO_LOGIN or not DATAFORSEO_PASSWORD:
        logger.error("DataForSEO credentials not found")
        return {"status": "error", "error": "DataForSEO credentials not configured"}
    
    try:
        logger.info(f"Fetching 5-year Google Trends data for: {keyword}")
        
        # Calculate 5-year date range
        end_date = datetime.now()
        start_date = end_date - timedelta(days=365*5)
        
        date_from = start_date.strftime("%Y-%m-%d")
        date_to = end_date.strftime("%Y-%m-%d")
        
        # Create auth
        credentials = f"{DATAFORSEO_LOGIN}:{DATAFORSEO_PASSWORD}"
        encoded_credentials = base64.b64encode(credentials.encode()).decode()
        
        payload = [{
            "keywords": [keyword],
            "location_name": location_name,
            "date_from": date_from,
            "date_to": date_to,
            "type": data_type
        }]
        
        headers = {
            "Authorization": f"Basic {encoded_credentials}",
            "Content-Type": "application/json"
        }
        
        response = requests.post(DATAFORSEO_API_URL, json=payload, headers=headers, timeout=60)
        response.raise_for_status()
        
        data = response.json()
        
        if data.get("status_code") != 20000:
            error_msg = data.get("status_message", "Unknown error")
            logger.error(f"DataForSEO error: {error_msg}")
            return {"status": "error", "error": error_msg}
        
        # Extract trend data
        tasks = data.get("tasks", [])
        if not tasks or not tasks[0].get("result"):
            return {"status": "error", "error": "No trend data returned"}
        
        result = tasks[0]["result"][0]
        items = result.get("items", [])
        
        # Extract graph data
        trend_data = []
        for item in items:
            if item.get("type") == "google_trends_graph":
                for point in item.get("data", []):
                    if not point.get("missing_data", False) and point.get("values"):
                        trend_data.append({
                            "date": point.get("date_from"),
                            "date_from": point.get("date_from"),
                            "date_to": point.get("date_to"),
                            "value": point["values"][0],
                            "timestamp": point.get("timestamp")
                        })
        
        trend_data.sort(key=lambda x: x["date"])
        
        result_data = {
            "status": "success",
            "keyword": keyword,
            "location": location_name,
            "date_range": {
                "from": date_from,
                "to": date_to,
                "label": f"Past 5 years ({date_from} to {date_to})"
            },
            "total_points": len(trend_data),
            "data": trend_data,
            "metadata": {
                "data_source": "DataForSEO",
                "granularity": "weekly",
                "first_date": trend_data[0].get("date") if trend_data else "N/A",
                "last_date": trend_data[-1].get("date") if trend_data else "N/A"
            }
        }
        
        logger.info(f"✅ 5-year data for '{keyword}': {len(trend_data)} points")
        return result_data
        
    except Exception as e:
        logger.error(f"Error fetching 5-year trends for {keyword}: {e}")
        return {"status": "error", "error": str(e)}


def get_dataforseo_trends_hourly(keyword: str, location_name: str = "United States", data_type: str = "web") -> Dict[str, Any]:
    """
    Fetch hourly Google Trends data for the last 7 days.
    Returns approximately 53-56 hourly data points (real-time data).
    
    Args:
        keyword: The keyword to analyze
        location_name: Location name (e.g., "United States")
        data_type: Type of data (web, news, images, youtube, froogle)
        
    Returns:
        Dictionary with ~53 hourly data points for the last 7 days
    """
    if not DATAFORSEO_LOGIN or not DATAFORSEO_PASSWORD:
        logger.error("DataForSEO credentials not found")
        return {"status": "error", "error": "DataForSEO credentials not configured"}
    
    try:
        logger.info(f"Fetching hourly Google Trends data for: {keyword}")
        
        # Create auth
        credentials = f"{DATAFORSEO_LOGIN}:{DATAFORSEO_PASSWORD}"
        encoded_credentials = base64.b64encode(credentials.encode()).decode()
        
        # For hourly data, omit date parameters to get real-time hourly data
        payload = [{
            "keywords": [keyword],
            "location_name": location_name,
            "granularity": "hourly",
            "type": data_type
        }]
        
        headers = {
            "Authorization": f"Basic {encoded_credentials}",
            "Content-Type": "application/json"
        }
        
        response = requests.post(DATAFORSEO_API_URL, json=payload, headers=headers, timeout=60)
        response.raise_for_status()
        
        data = response.json()
        
        if data.get("status_code") != 20000:
            error_msg = data.get("status_message", "Unknown error")
            logger.error(f"DataForSEO error: {error_msg}")
            return {"status": "error", "error": error_msg}
        
        # Extract trend data
        tasks = data.get("tasks", [])
        if not tasks or not tasks[0].get("result"):
            return {"status": "error", "error": "No trend data returned"}
        
        result = tasks[0]["result"][0]
        items = result.get("items", [])
        
        # Extract graph data
        trend_data = []
        for item in items:
            if item.get("type") == "google_trends_graph":
                for point in item.get("data", []):
                    if not point.get("missing_data", False) and point.get("values"):
                        trend_data.append({
                            "date": point.get("date_from"),
                            "date_from": point.get("date_from"),
                            "date_to": point.get("date_to"),
                            "value": point["values"][0],
                            "timestamp": point.get("timestamp")
                        })
        
        trend_data.sort(key=lambda x: x["date"])
        
        # Get date range from data
        first_date = trend_data[0].get("date") if trend_data else "N/A"
        last_date = trend_data[-1].get("date") if trend_data else "N/A"
        
        result_data = {
            "status": "success",
            "keyword": keyword,
            "location": location_name,
            "date_range": {
                "from": first_date,
                "to": last_date,
                "label": f"Last 7 days (hourly data)"
            },
            "total_points": len(trend_data),
            "data": trend_data,
            "metadata": {
                "data_source": "DataForSEO",
                "granularity": "hourly",
                "first_date": first_date,
                "last_date": last_date
            }
        }
        
        logger.info(f"✅ Hourly data for '{keyword}': {len(trend_data)} points")
        return result_data
        
    except Exception as e:
        logger.error(f"Error fetching hourly trends for {keyword}: {e}")
        return {"status": "error", "error": str(e)}


def get_dataforseo_trends_custom(keyword: str, date_from: str, date_to: str, location_name: str = "United States", data_type: str = "web") -> Dict[str, Any]:
    """
    Fetch custom date range Google Trends data.
    
    Args:
        keyword: The keyword to analyze
        date_from: Start date (YYYY-MM-DD format)
        date_to: End date (YYYY-MM-DD format)
        location_name: Location name
        data_type: Type of data
        
    Returns:
        Dictionary with trend data for the specified date range
    """
    if not DATAFORSEO_LOGIN or not DATAFORSEO_PASSWORD:
        logger.error("DataForSEO credentials not found")
        return {"status": "error", "error": "DataForSEO credentials not configured"}
    
    try:
        logger.info(f"Fetching custom range trends for: {keyword} ({date_from} to {date_to})")
        
        # Create auth
        credentials = f"{DATAFORSEO_LOGIN}:{DATAFORSEO_PASSWORD}"
        encoded_credentials = base64.b64encode(credentials.encode()).decode()
        
        payload = [{
            "keywords": [keyword],
            "location_name": location_name,
            "date_from": date_from,
            "date_to": date_to,
            "type": data_type
        }]
        
        headers = {
            "Authorization": f"Basic {encoded_credentials}",
            "Content-Type": "application/json"
        }
        
        response = requests.post(DATAFORSEO_API_URL, json=payload, headers=headers, timeout=60)
        response.raise_for_status()
        
        data = response.json()
        
        if data.get("status_code") != 20000:
            error_msg = data.get("status_message", "Unknown error")
            return {"status": "error", "error": error_msg}
        
        # Extract trend data
        tasks = data.get("tasks", [])
        if not tasks or not tasks[0].get("result"):
            return {"status": "error", "error": "No trend data returned"}
        
        result = tasks[0]["result"][0]
        items = result.get("items", [])
        
        # Extract graph data
        trend_data = []
        for item in items:
            if item.get("type") == "google_trends_graph":
                for point in item.get("data", []):
                    if not point.get("missing_data", False) and point.get("values"):
                        trend_data.append({
                            "date": point.get("date_from"),
                            "date_from": point.get("date_from"),
                            "date_to": point.get("date_to"),
                            "value": point["values"][0],
                            "timestamp": point.get("timestamp")
                        })
        
        trend_data.sort(key=lambda x: x["date"])
        
        result_data = {
            "status": "success",
            "keyword": keyword,
            "location": location_name,
            "date_range": {
                "from": date_from,
                "to": date_to,
                "label": f"Custom range ({date_from} to {date_to})"
            },
            "total_points": len(trend_data),
            "data": trend_data,
            "metadata": {
                "data_source": "DataForSEO",
                "granularity": "weekly",
                "first_date": trend_data[0].get("date") if trend_data else "N/A",
                "last_date": trend_data[-1].get("date") if trend_data else "N/A"
            }
        }
        
        logger.info(f"✅ Custom range data for '{keyword}': {len(trend_data)} points")
        return result_data
        
    except Exception as e:
        logger.error(f"Error fetching custom range trends: {e}")
        return {"status": "error", "error": str(e)}


def get_google_trends(keyword: str, location_code: int = 2840) -> Dict[str, Any]:
    """
    Fetch Google Trends data for a keyword using DataForSEO API.
    
    Args:
        keyword: The keyword to analyze (e.g., "skincare")
        location_code: Location code (2840 = United States)
        
    Returns:
        Dictionary with:
        - keyword: The searched keyword
        - location: Location name
        - trend_data: List of monthly data points with date and search interest
        - average_interest: Average search interest over the period
        - peak_interest: Highest search interest value
        - peak_date: Date of peak interest
        - status: "success" or "error"
        - error_message: Error details if status is "error"
    """
    if not DATAFORSEO_LOGIN or not DATAFORSEO_PASSWORD:
        logger.error("DataForSEO credentials not found in environment variables")
        return {
            "keyword": keyword,
            "status": "error",
            "error_message": "DataForSEO credentials not configured"
        }
    
    try:
        logger.info(f"Fetching Google Trends data for keyword: {keyword}")
        
        # Create Basic Auth credentials
        credentials = f"{DATAFORSEO_LOGIN}:{DATAFORSEO_PASSWORD}"
        encoded_credentials = base64.b64encode(credentials.encode()).decode()
        
        # Request payload (DataForSEO uses date_start and date_end, or no date params for recent data)
        payload = [{
            "keywords": [keyword],
            "location_code": location_code,
            "language_code": "en",
            "type": "web"
        }]
        
        # Make API request
        headers = {
            "Authorization": f"Basic {encoded_credentials}",
            "Content-Type": "application/json"
        }
        
        response = requests.post(
            DATAFORSEO_API_URL,
            json=payload,
            headers=headers,
            timeout=30
        )
        
        logger.info(f"DataForSEO Status: {response.status_code} for {keyword}")
        
        if response.status_code != 200:
            logger.error(f"API error: {response.status_code} - {response.text}")
            return {
                "keyword": keyword,
                "status": "error",
                "error_message": f"API returned status {response.status_code}"
            }
        
        response.raise_for_status()
        data = response.json()
        
        # Parse response
        if data.get("status_code") != 20000:
            error_msg = data.get("status_message", "Unknown error")
            logger.error(f"DataForSEO error: {error_msg}")
            return {
                "keyword": keyword,
                "status": "error",
                "error_message": error_msg
            }
        
        # Extract trend data
        tasks = data.get("tasks", [])
        if not tasks:
            logger.warning(f"No tasks returned for {keyword}")
            return {
                "keyword": keyword,
                "status": "error",
                "error_message": "No tasks returned"
            }
        
        task = tasks[0]
        # Check task status
        if task.get("status_code") != 20000:
            error_msg = task.get("status_message", "Unknown task error")
            logger.error(f"DataForSEO task error: {error_msg}")
            return {
                "keyword": keyword,
                "status": "error",
                "error_message": error_msg
            }
        
        if not task.get("result"):
            logger.warning(f"No trend data found for {keyword}")
            return {
                "keyword": keyword,
                "status": "error",
                "error_message": "No trend data available"
            }
        
        result = task["result"][0] if isinstance(task["result"], list) else task["result"]
        items = result.get("items", [])
        
        if not items:
            return {
                "keyword": keyword,
                "status": "error",
                "error_message": "No trend items found"
            }
        
        # Extract Google Trends graph data
        trend_data = []
        for item in items:
            if item.get("type") == "google_trends_graph":
                data_points = item.get("data", [])
                for point in data_points:
                    if not point.get("missing_data", False) and point.get("values"):
                        trend_data.append({
                            "date_from": point.get("date_from"),
                            "date_to": point.get("date_to"),
                            "timestamp": point.get("timestamp"),
                            "interest": point["values"][0]  # First keyword's interest value
                        })
        
        # Sort by date
        trend_data.sort(key=lambda x: x["date_from"])
        
        # Calculate statistics
        if trend_data:
            interests = [point["interest"] for point in trend_data]
            average_interest = sum(interests) / len(interests)
            peak_interest = max(interests)
            peak_index = interests.index(peak_interest)
            peak_date = trend_data[peak_index]["date_from"]
        else:
            average_interest = 0
            peak_interest = 0
            peak_date = None
        
        result_data = {
            "keyword": keyword,
            "location": result.get("location_name", "United States"),
            "location_code": location_code,
            "trend_data": trend_data,
            "average_interest": round(average_interest, 2),
            "peak_interest": peak_interest,
            "peak_date": peak_date,
            "total_data_points": len(trend_data),
            "status": "success"
        }
        
        logger.info(f"✅ {keyword}: {len(trend_data)} data points, avg interest: {average_interest:.1f}, peak: {peak_interest}")
        
        return result_data
        
    except requests.exceptions.Timeout:
        logger.error(f"DataForSEO timeout for {keyword}")
        return {
            "keyword": keyword,
            "status": "error",
            "error_message": "Request timeout"
        }
    except requests.exceptions.RequestException as e:
        logger.error(f"DataForSEO request error for {keyword}: {e}")
        return {
            "keyword": keyword,
            "status": "error",
            "error_message": str(e)
        }
    except Exception as e:
        logger.error(f"Unexpected error fetching Google Trends for {keyword}: {e}")
        return {
            "keyword": keyword,
            "status": "error",
            "error_message": str(e)
        }


if __name__ == "__main__":
    """Test DataForSEO Google Trends API"""
    
    print("=" * 80)
    print("DataForSEO Google Trends API Test")
    print("=" * 80)
    print()
    
    if not DATAFORSEO_LOGIN or not DATAFORSEO_PASSWORD:
        print("❌ DATAFORSEO credentials not configured")
        exit(1)
    
    print(f"🔑 Credentials configured: ✅")
    print()
    
    # Test keyword
    test_keyword = "skincare"
    
    print(f"Testing keyword: {test_keyword}")
    print("-" * 80)
    
    data = get_google_trends(test_keyword)
    
    if data["status"] == "success":
        print(f"✅ Success!")
        print(f"   Location: {data['location']}")
        print(f"   Data Points: {data['total_data_points']}")
        print(f"   Average Interest: {data['average_interest']}")
        print(f"   Peak Interest: {data['peak_interest']} (on {data['peak_date']})")
        print()
        print("📊 Sample Trend Data (first 5 points):")
        for point in data['trend_data'][:5]:
            print(f"   {point['date']}: {point['interest']}")
    else:
        print(f"❌ Error: {data['error_message']}")
    
    print()
