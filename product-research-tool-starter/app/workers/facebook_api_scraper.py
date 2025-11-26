"""
Facebook Marketing API Scraper
Uses official Facebook Graph API to fetch ads with permanent image URLs
No expired URLs, no Chromium needed!
"""

import os
import requests
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
from dotenv import load_dotenv
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from utils.r2_uploader import r2_uploader

load_dotenv()

# Facebook API Configuration
# Try new token first, fall back to old token for backward compatibility
FACEBOOK_ACCESS_TOKEN = os.getenv("FACEBOOK_ACCESS_TOKEN_NEW") or os.getenv("FACEBOOK_ACCESS_TOKEN")
API_VERSION = "v21.0"  # Latest version as of 2025
BASE_URL = f"https://graph.facebook.com/{API_VERSION}/ads_archive"

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class FacebookAdAPI:
    """Facebook Ad Library API Client"""
    
    def __init__(self, access_token: str = None):
        self.access_token = access_token or FACEBOOK_ACCESS_TOKEN
        if not self.access_token:
            raise ValueError("FACEBOOK_ACCESS_TOKEN not found in environment variables")
    
    def search_ads(
        self,
        search_terms: str,
        ad_reached_countries: str = "US",
        ad_active_status: str = "ALL",
        ad_type: str = "ALL",
        limit: int = 100,
        media_type: str = "ALL"
    ) -> List[Dict[str, Any]]:
        """
        Search Facebook Ad Library
        
        Args:
            search_terms: Keywords to search for
            ad_reached_countries: Country code (US, GB, CA, etc.)
            ad_active_status: ALL, ACTIVE, or INACTIVE
            ad_type: ALL or POLITICAL_AND_ISSUE_ADS
            limit: Number of results per page (max 500)
            media_type: ALL, IMAGE, VIDEO, MEME, or NONE
        
        Returns:
            List of ad dictionaries
        """
        params = {
            'access_token': self.access_token,
            'ad_reached_countries': ad_reached_countries,
            'ad_active_status': ad_active_status,
            'ad_type': ad_type,
            'search_terms': search_terms,
            'media_type': media_type,
            'limit': min(limit, 500),  # API max is 500
            'fields': ','.join([
                'id',
                'page_id',
                'page_name',
                'ad_creative_body',
                'ad_creative_link_caption',
                'ad_creative_link_description',
                'ad_creative_link_title',
                'ad_delivery_start_time',
                'ad_delivery_stop_time',
                'ad_snapshot_url',
                'currency',
                'demographic_distribution',
                'impressions',
                'languages',
                'publisher_platforms',
                'ad_creative_bodies',
                'ad_creative_link_captions',
                'ad_creative_link_descriptions',
                'ad_creative_link_titles',
                'ad_creative_link_urls',
                'ad_creative_link_images',
                'ad_creative_link_videos'
            ])
        }
        
        all_ads = []
        url = BASE_URL
        
        try:
            while url:
                logger.info(f"Fetching ads for '{search_terms}' (page {len(all_ads) // limit + 1})")
                
                response = requests.get(url, params=params)
                response.raise_for_status()
                
                data = response.json()
                
                if 'error' in data:
                    logger.error(f"API Error: {data['error']}")
                    break
                
                if 'data' in data:
                    all_ads.extend(data['data'])
                    logger.info(f"Retrieved {len(all_ads)} ads so far")
                
                # Get next page
                url = data.get('paging', {}).get('next')
                params = None  # Next URL already includes params
                
                # Stop if we've reached the limit
                if len(all_ads) >= limit:
                    all_ads = all_ads[:limit]
                    break
            
            logger.info(f"Total ads retrieved: {len(all_ads)}")
            return all_ads
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Request error: {e}")
            return []
    
    def search_by_page_ids(
        self,
        page_ids: List[str],
        ad_reached_countries: str = "US",
        ad_active_status: str = "ALL",
        limit: int = 200
    ) -> List[Dict[str, Any]]:
        """
        Search ads by specific Facebook page IDs
        
        Args:
            page_ids: List of Facebook page IDs
            ad_reached_countries: Country code
            ad_active_status: ALL, ACTIVE, or INACTIVE
            limit: Max results
        
        Returns:
            List of ad dictionaries
        """
        params = {
            'access_token': self.access_token,
            'ad_reached_countries': ad_reached_countries,
            'ad_active_status': ad_active_status,
            'ad_type': 'ALL',
            'search_page_ids': ','.join(page_ids),
            'limit': min(limit, 500),
            'fields': ','.join([
                'id',
                'page_id',
                'page_name',
                'ad_creative_body',
                'ad_delivery_start_time',
                'ad_delivery_stop_time',
                'ad_snapshot_url',
                'impressions'
            ])
        }
        
        try:
            response = requests.get(BASE_URL, params=params)
            response.raise_for_status()
            data = response.json()
            
            if 'error' in data:
                logger.error(f"API Error: {data['error']}")
                return []
            
            ads = data.get('data', [])
            logger.info(f"Retrieved {len(ads)} ads from page IDs")
            return ads
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Request error: {e}")
            return []
    
    def get_ad_snapshot(self, ad_snapshot_url: str) -> Optional[str]:
        """
        Get permanent ad snapshot URL with embedded images
        
        Args:
            ad_snapshot_url: The ad_snapshot_url from API response
        
        Returns:
            Full snapshot URL with access token
        """
        if not ad_snapshot_url:
            return None
        
        # Add access token if not present
        if 'access_token' not in ad_snapshot_url:
            separator = '&' if '?' in ad_snapshot_url else '?'
            return f"{ad_snapshot_url}{separator}access_token={self.access_token}"
        
        return ad_snapshot_url


def convert_api_ad_to_scraper_format(api_ad: Dict[str, Any]) -> Dict[str, Any]:
    """
    Convert Facebook API ad format to our scraper format
    
    Args:
        api_ad: Ad data from Facebook API
    
    Returns:
        Ad in our standard format
    """
    # Extract creative body (caption)
    caption = (
        api_ad.get('ad_creative_body') or 
        (api_ad.get('ad_creative_bodies', [''])[0] if api_ad.get('ad_creative_bodies') else '')
    )
    
    # Extract link info
    link_title = (
        api_ad.get('ad_creative_link_title') or
        (api_ad.get('ad_creative_link_titles', [''])[0] if api_ad.get('ad_creative_link_titles') else '')
    )
    
    link_description = (
        api_ad.get('ad_creative_link_description') or
        (api_ad.get('ad_creative_link_descriptions', [''])[0] if api_ad.get('ad_creative_link_descriptions') else '')
    )
    
    # Extract landing URL (NEW!)
    landing_url = None
    if api_ad.get('ad_creative_link_urls'):
        urls = api_ad['ad_creative_link_urls']
        landing_url = urls[0] if isinstance(urls, list) and urls else urls
    
    # Extract image URL (NEW!)
    image_url = None
    if api_ad.get('ad_creative_link_images'):
        images = api_ad['ad_creative_link_images']
        image_url = images[0] if isinstance(images, list) and images else images
    
    # Extract video URL (NEW!)
    video_url = None
    if api_ad.get('ad_creative_link_videos'):
        videos = api_ad['ad_creative_link_videos']
        video_url = videos[0] if isinstance(videos, list) and videos else videos
    
    # Calculate days running
    start_time = api_ad.get('ad_delivery_start_time')
    stop_time = api_ad.get('ad_delivery_stop_time')
    days_running = 0
    
    if start_time:
        try:
            start_dt = datetime.fromisoformat(start_time.replace('Z', '+00:00'))
            end_dt = datetime.fromisoformat(stop_time.replace('Z', '+00:00')) if stop_time else datetime.now()
            days_running = (end_dt - start_dt).days
        except:
            days_running = 0
    
    # Extract domain from landing URL
    domain = None
    if landing_url:
        from urllib.parse import urlparse
        parsed = urlparse(landing_url)
        domain = (parsed.netloc or parsed.path.split('/')[0]).replace('www.', '')
    
    return {
        'external_id': api_ad.get('id'),
        'page_id': api_ad.get('page_id'),
        'account_name': api_ad.get('page_name', 'Unknown'),
        'caption': caption,
        'landing_url': landing_url,
        'domain': domain,
        'image_url': image_url,
        'video_url': video_url,
        'advertiser_favicon': None,
        'started_running_on': start_time[:10] if start_time else None,
        'fb_delivery_status': 'active' if not stop_time else 'inactive',
        'fb_delivery_stop_time': stop_time[:10] if stop_time else None,
        'days_running': days_running,
        'is_active': stop_time is None,
        'geo': ','.join(api_ad.get('languages', [])),
        'metrics': {
            'impressions': api_ad.get('impressions', {}).get('lower_bound'),
            'platforms': api_ad.get('publisher_platforms', []),
            'demographics': api_ad.get('demographic_distribution')
        },
        'raw': api_ad
    }


def scrape_keyword_with_api(keyword: str, limit: int = 100, upload_to_r2: bool = True) -> List[Dict[str, Any]]:
    """
    Scrape ads for a keyword using Facebook API
    
    Args:
        keyword: Search term
        limit: Max number of ads to retrieve
        upload_to_r2: Whether to download and upload media to Cloudflare R2
    
    Returns:
        List of ads in scraper format
    """
    try:
        api = FacebookAdAPI()
        
        # Search for ads
        api_ads = api.search_ads(
            search_terms=keyword,
            ad_reached_countries='US',
            ad_active_status='ALL',
            ad_type='ALL',
            media_type='ALL',
            limit=limit
        )
        
        # Convert to our format
        scraper_ads = [convert_api_ad_to_scraper_format(ad) for ad in api_ads]
        
        # Upload media to R2 if enabled
        if upload_to_r2 and r2_uploader.enabled:
            logger.info(f"📤 Uploading media to Cloudflare R2...")
            for i, ad in enumerate(scraper_ads):
                logger.info(f"Processing ad {i+1}/{len(scraper_ads)}: {ad.get('external_id')}")
                scraper_ads[i] = r2_uploader.process_ad_media(ad)
            logger.info(f"✅ Media upload complete for {len(scraper_ads)} ads")
        elif not r2_uploader.enabled:
            logger.info("⚠️  R2 not configured - keeping Facebook URLs")
        
        logger.info(f"Converted {len(scraper_ads)} API ads to scraper format")
        return scraper_ads
        
    except Exception as e:
        logger.error(f"Error scraping keyword '{keyword}': {e}")
        return []


if __name__ == "__main__":
    # Test the API
    import json
    
    api = FacebookAdAPI()
    
    # Test search
    print("🔍 Testing Facebook Ad Library API...")
    ads = api.search_ads("skincare", limit=5)
    
    print(f"\n✅ Found {len(ads)} ads")
    
    if ads:
        print("\n📊 First ad sample:")
        print(json.dumps(ads[0], indent=2))
        
        print("\n🔄 Converted to scraper format:")
        converted = convert_api_ad_to_scraper_format(ads[0])
        print(json.dumps(converted, indent=2, default=str))
