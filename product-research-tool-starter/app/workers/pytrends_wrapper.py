"""
PyTrends - Free Google Trends API Wrapper
Fetches Google Trends data without authentication.
"""

import logging
from typing import Dict, Any, List
from pytrends.request import TrendReq
from datetime import datetime

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Mapping of supported locations to PyTrends geo codes
GEO_MAP = {
    "US": "US",
    "United States": "US",
    "GB": "GB",
    "United Kingdom": "GB",
    "CA": "CA",
    "Canada": "CA",
    "AU": "AU",
    "Australia": "AU",
    "DE": "DE",
    "Germany": "DE",
    "FR": "FR",
    "France": "FR",
    "IN": "IN",
    "India": "IN",
    "JP": "JP",
    "Japan": "JP",
}


def get_pytrends_interest_over_time(
    keyword: str,
    timeframe: str = "today 12-m",
    location: str = "US",
) -> Dict[str, Any]:
    """
    Fetch interest over time data using PyTrends.
    
    Args:
        keyword: The keyword to analyze
        timeframe: Time frame string (e.g., "today 12-m", "today 3-m", "now 7-d")
        location: Geographic location code (default: "US")
    
    Returns:
        Dictionary with interest over time data
    """
    try:
        logger.info(f"Fetching PyTrends interest over time for: {keyword} ({timeframe})")
        
        # Normalize location
        geo = GEO_MAP.get(location, "US")
        
        # Initialize PyTrends
        pytrends = TrendReq(hl='en-US', tz=360)
        
        # Build payload
        pytrends.build_payload(kw_list=[keyword], timeframe=timeframe, geo=geo)
        
        # Get interest over time
        interest_df = pytrends.interest_over_time()
        
        if interest_df.empty:
            return {"status": "error", "error": "No data returned"}
        
        # Convert to list format
        trend_data = []
        for date_index, row in interest_df.iterrows():
            if row.get('isPartial') is not False:  # Skip partial data
                continue
            
            trend_data.append({
                "date": date_index.strftime("%Y-%m-%d"),
                "timestamp": int(date_index.timestamp()),
                "value": int(row[keyword])  # Interest value (0-100)
            })
        
        result_data = {
            "status": "success",
            "keyword": keyword,
            "location": location,
            "timeframe": timeframe,
            "total_points": len(trend_data),
            "data": trend_data,
            "metadata": {
                "data_source": "PyTrends",
                "granularity": "weekly",
                "free": True,
                "note": "Unofficial Google Trends API - use responsibly"
            }
        }
        
        logger.info(f"✅ PyTrends data for '{keyword}': {len(trend_data)} points")
        return result_data
        
    except Exception as e:
        logger.error(f"PyTrends error: {e}")
        return {"status": "error", "error": str(e)}


def get_pytrends_interest_by_region(
    keyword: str,
    resolution: str = "COUNTRY",
    location: str = "US",
) -> Dict[str, Any]:
    """
    Fetch interest by geographic region.
    
    Args:
        keyword: The keyword to analyze
        resolution: "COUNTRY" for countries, "REGION" for US states
        location: Geographic location code
    
    Returns:
        Dictionary with regional interest data
    """
    try:
        logger.info(f"Fetching PyTrends regional data for: {keyword}")
        
        # Initialize PyTrends
        pytrends = TrendReq(hl='en-US', tz=360)
        
        # Build payload
        pytrends.build_payload(kw_list=[keyword], geo=location)
        
        # Get interest by region
        region_df = pytrends.interest_by_region(resolution=resolution, inc_low_vol=True)
        
        if region_df.empty:
            return {"status": "error", "error": "No regional data"}
        
        # Convert to list
        region_data = []
        for region, row in region_df.iterrows():
            region_data.append({
                "region": str(region),
                "interest": int(row[keyword])
            })
        
        # Sort by interest descending
        region_data.sort(key=lambda x: x["interest"], reverse=True)
        
        result_data = {
            "status": "success",
            "keyword": keyword,
            "total_regions": len(region_data),
            "data": region_data,
            "metadata": {
                "data_source": "PyTrends",
                "resolution": resolution
            }
        }
        
        logger.info(f"✅ PyTrends regional data: {len(region_data)} regions")
        return result_data
        
    except Exception as e:
        logger.error(f"PyTrends regional error: {e}")
        return {"status": "error", "error": str(e)}


def get_pytrends_related_queries(
    keyword: str,
    location: str = "US",
) -> Dict[str, Any]:
    """
    Fetch related queries (top and rising).
    
    Args:
        keyword: The keyword to analyze
        location: Geographic location code
    
    Returns:
        Dictionary with top and rising related queries
    """
    try:
        logger.info(f"Fetching PyTrends related queries for: {keyword}")
        
        # Initialize PyTrends
        pytrends = TrendReq(hl='en-US', tz=360)
        
        # Build payload
        pytrends.build_payload(kw_list=[keyword], geo=location)
        
        # Get related queries
        related = pytrends.related_queries()
        
        if not related or keyword not in related:
            return {"status": "error", "error": "No related queries found"}
        
        keyword_related = related[keyword]
        
        top_queries = []
        if keyword_related.get('top') is not None:
            for _, row in keyword_related['top'].iterrows():
                top_queries.append({
                    "query": row['query'],
                    "value": int(row['value'])
                })
        
        rising_queries = []
        if keyword_related.get('rising') is not None:
            for _, row in keyword_related['rising'].iterrows():
                rising_queries.append({
                    "query": row['query'],
                    "value": int(row['value'])
                })
        
        result_data = {
            "status": "success",
            "keyword": keyword,
            "top_queries": top_queries,
            "rising_queries": rising_queries,
            "metadata": {
                "data_source": "PyTrends",
                "top_count": len(top_queries),
                "rising_count": len(rising_queries)
            }
        }
        
        logger.info(f"✅ PyTrends related queries: {len(top_queries)} top, {len(rising_queries)} rising")
        return result_data
        
    except Exception as e:
        logger.error(f"PyTrends related queries error: {e}")
        return {"status": "error", "error": str(e)}


if __name__ == "__main__":
    """Test PyTrends wrapper"""
    
    print("=" * 70)
    print("PyTrends Wrapper Test")
    print("=" * 70)
    
    # Test 1: Interest over time
    print("\n🔹 Test 1: Interest Over Time")
    result = get_pytrends_interest_over_time("dog", "today 12-m", "US")
    print(f"   Status: {result.get('status')}")
    print(f"   Data points: {result.get('total_points')}")
    
    # Test 2: Regional data
    print("\n🔹 Test 2: Interest by Region")
    result = get_pytrends_interest_by_region("dog", "COUNTRY", "US")
    print(f"   Status: {result.get('status')}")
    print(f"   Regions: {result.get('total_regions')}")
    
    # Test 3: Related queries
    print("\n🔹 Test 3: Related Queries")
    result = get_pytrends_related_queries("dog", "US")
    print(f"   Status: {result.get('status')}")
    print(f"   Top queries: {result.get('metadata', {}).get('top_count')}")
    
    print("\n✅ PyTrends wrapper ready!")
