"""
ScrapingBee + Trustpilot Integration
Extracts Trustpilot ratings and review counts for domains using ScrapingBee API
"""

import os
import logging
import requests
from urllib.parse import quote_plus
from typing import Optional, Dict, Any
import re

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

SCRAPINGBEE_API_KEY = os.getenv("SCRAPINGBEE_API_KEY")
SCRAPINGBEE_BASE_URL = "https://app.scrapingbee.com/api/v1/"


def get_trustpilot_data(domain: str) -> Dict[str, Any]:
    """
    Fetch Trustpilot rating and review count for a given domain.
    
    Args:
        domain: The domain to look up (e.g., "example.com")
        
    Returns:
        Dictionary with:
        - trustpilot_rating: Average rating (1.0-5.0) or None
        - trustpilot_review_count: Total number of reviews or None
        - trustpilot_url: URL to the Trustpilot page or None
    """
    if not SCRAPINGBEE_API_KEY:
        logger.error("SCRAPINGBEE_API_KEY not found in environment variables")
        return {
            "trustpilot_rating": None,
            "trustpilot_review_count": None,
            "trustpilot_url": None
        }
    
    # Clean domain (remove www, http, https, trailing slashes, paths)
    domain = domain.lower()
    domain = re.sub(r'^https?://', '', domain)
    domain = re.sub(r'^www\.', '', domain)
    domain = domain.split('/')[0]  # Remove paths
    
    # Construct Trustpilot review URL
    trustpilot_url = f"https://www.trustpilot.com/review/{domain}"
    
    try:
        logger.info(f"Fetching Trustpilot data for domain: {domain}")
        
        # ScrapingBee API parameters
        params = {
            'api_key': SCRAPINGBEE_API_KEY,
            'url': trustpilot_url,
            'render_js': 'false',  # Trustpilot works without JS rendering (faster)
            'premium_proxy': 'false',  # Use standard proxy
            'country_code': 'us'
        }
        
        response = requests.get(
            SCRAPINGBEE_BASE_URL,
            params=params,
            timeout=30
        )
        
        logger.info(f"ScrapingBee Status: {response.status_code} for {domain}")
        
        if response.status_code == 404:
            logger.info(f"No Trustpilot page found for {domain}")
            return {
                "trustpilot_rating": None,
                "trustpilot_review_count": None,
                "trustpilot_url": None
            }
        
        response.raise_for_status()
        html_content = response.text
        
        # Extract rating and review count from HTML
        rating = extract_trustpilot_rating(html_content)
        review_count = extract_trustpilot_review_count(html_content)
        
        result = {
            "trustpilot_rating": rating,
            "trustpilot_review_count": review_count,
            "trustpilot_url": trustpilot_url if (rating or review_count) else None
        }
        
        if rating or review_count:
            logger.info(f"✅ {domain}: {rating}⭐ ({review_count:,} reviews)")
        else:
            logger.info(f"No Trustpilot data extracted for {domain}")
        
        return result
        
    except requests.exceptions.Timeout:
        logger.error(f"ScrapingBee timeout for {domain}")
        return {
            "trustpilot_rating": None,
            "trustpilot_review_count": None,
            "trustpilot_url": None
        }
    except requests.exceptions.RequestException as e:
        logger.error(f"ScrapingBee error for {domain}: {e}")
        return {
            "trustpilot_rating": None,
            "trustpilot_review_count": None,
            "trustpilot_url": None
        }
    except Exception as e:
        logger.error(f"Unexpected error fetching Trustpilot data for {domain}: {e}")
        return {
            "trustpilot_rating": None,
            "trustpilot_review_count": None,
            "trustpilot_url": None
        }


def extract_trustpilot_rating(html: str) -> Optional[float]:
    """
    Extract average rating from Trustpilot HTML.
    
    Looks for patterns like:
    - <p class="typography_body-l__KUYFJ typography_appearance-default__AAY17">TrustScore <span class="typography_body-l__KUYFJ typography_appearance-default__AAY17 typography_color-black__5LYEn">4.5</span>
    - data-rating-typography="true">4.5</p>
    - "ratingValue": "4.5"
    """
    try:
        # Pattern 1: JSON-LD schema markup (most reliable)
        json_pattern = r'"ratingValue"\s*:\s*"?(\d+\.?\d*)"?'
        match = re.search(json_pattern, html)
        if match:
            rating = float(match.group(1))
            return round(rating, 1)
        
        # Pattern 2: TrustScore display
        trustscore_pattern = r'TrustScore\s*<span[^>]*>(\d+\.?\d*)</span>'
        match = re.search(trustscore_pattern, html)
        if match:
            rating = float(match.group(1))
            return round(rating, 1)
        
        # Pattern 3: data-rating attribute
        data_rating_pattern = r'data-rating[^>]*>(\d+\.?\d*)<'
        match = re.search(data_rating_pattern, html)
        if match:
            rating = float(match.group(1))
            return round(rating, 1)
        
        # Pattern 4: General rating number near "stars" or "rating"
        general_pattern = r'(?:rating|stars)[^>]*>(\d+\.?\d*)<'
        match = re.search(general_pattern, html, re.IGNORECASE)
        if match:
            rating = float(match.group(1))
            return round(rating, 1)
        
        return None
        
    except (ValueError, AttributeError) as e:
        logger.error(f"Error extracting rating: {e}")
        return None


def extract_trustpilot_review_count(html: str) -> Optional[int]:
    """
    Extract total review count from Trustpilot HTML.
    
    Looks for patterns like:
    - "reviewCount": "1,234"
    - <span>1,234 reviews</span>
    - Based on 1,234 reviews
    """
    try:
        # Pattern 1: JSON-LD schema markup
        json_pattern = r'"reviewCount"\s*:\s*"?([\d,]+)"?'
        match = re.search(json_pattern, html)
        if match:
            count_str = match.group(1).replace(',', '')
            return int(count_str)
        
        # Pattern 2: "X reviews" text
        reviews_pattern = r'([\d,]+)\s+reviews?'
        match = re.search(reviews_pattern, html, re.IGNORECASE)
        if match:
            count_str = match.group(1).replace(',', '')
            return int(count_str)
        
        # Pattern 3: "Based on X reviews"
        based_on_pattern = r'Based on\s+([\d,]+)\s+reviews?'
        match = re.search(based_on_pattern, html, re.IGNORECASE)
        if match:
            count_str = match.group(1).replace(',', '')
            return int(count_str)
        
        return None
        
    except (ValueError, AttributeError) as e:
        logger.error(f"Error extracting review count: {e}")
        return None


if __name__ == "__main__":
    """Test ScrapingBee + Trustpilot integration"""
    
    print("=" * 80)
    print("ScrapingBee + Trustpilot Integration Test")
    print("=" * 80)
    print()
    
    if not SCRAPINGBEE_API_KEY:
        print("❌ SCRAPINGBEE_API_KEY not configured")
        exit(1)
    
    print(f"🔑 API Key configured: ✅")
    print()
    
    # Test domains
    test_domains = [
        "amazon.com",
        "shopify.com",
        "etsy.com"
    ]
    
    for domain in test_domains:
        print(f"Testing: {domain}")
        print("-" * 80)
        
        data = get_trustpilot_data(domain)
        
        if data["trustpilot_rating"] or data["trustpilot_review_count"]:
            print(f"✅ Found Trustpilot data:")
            print(f"   Rating: {data['trustpilot_rating']}⭐")
            print(f"   Reviews: {data['trustpilot_review_count']:,}")
            print(f"   URL: {data['trustpilot_url']}")
        else:
            print(f"ℹ️  No Trustpilot data found")
        
        print()
