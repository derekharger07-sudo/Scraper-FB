"""
TikTok Creative Center API Scraper
Uses RapidAPI TikTok Creative Center API to fetch trending ads
Extracts same 50+ fields as Facebook API scraper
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

# RapidAPI Configuration
RAPIDAPI_KEY = os.getenv("RAPIDAPI_KEY")
RAPIDAPI_HOST = "tiktok-creative-center-api.p.rapidapi.com"
BASE_URL = f"https://{RAPIDAPI_HOST}"

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class TikTokCreativeAPI:
    """TikTok Creative Center API Client (via RapidAPI)"""
    
    def __init__(self, api_key: str = None):
        self.api_key = api_key or RAPIDAPI_KEY
        if not self.api_key:
            raise ValueError("RAPIDAPI_KEY not found in environment variables")
        
        self.headers = {
            "X-RapidAPI-Key": self.api_key,
            "X-RapidAPI-Host": RAPIDAPI_HOST
        }
    
    def search_trending_ads(
        self,
        keyword: str = None,
        country: str = "US",
        industry: str = "all",
        limit: int = 100,
        sort_by: str = "impressions"
    ) -> List[Dict[str, Any]]:
        """
        Search TikTok Creative Center for trending ads
        
        Args:
            keyword: Optional search term (if supported by API)
            country: Country code (US, GB, CA, etc.)
            industry: Industry category or "all"
            limit: Number of results to retrieve
            sort_by: Sort metric (impressions, engagement, date)
        
        Returns:
            List of ad dictionaries from API
        """
        # Note: Actual endpoint path may vary depending on RapidAPI TikTok API structure
        # This is a template - adjust based on actual API documentation
        
        endpoint = f"{BASE_URL}/ads/search"  # Adjust based on actual API
        
        params = {
            "country": country,
            "industry": industry,
            "limit": min(limit, 100),  # Adjust max based on API limits
            "sort": sort_by
        }
        
        if keyword:
            params["keyword"] = keyword
        
        all_ads = []
        
        try:
            logger.info(f"Fetching TikTok ads for '{keyword or 'trending'}' in {country}")
            
            response = requests.get(endpoint, headers=self.headers, params=params)
            response.raise_for_status()
            
            data = response.json()
            
            # Adjust based on actual API response structure
            if isinstance(data, dict):
                all_ads = data.get('data', data.get('ads', data.get('results', [])))
            elif isinstance(data, list):
                all_ads = data
            
            logger.info(f"Total TikTok ads retrieved: {len(all_ads)}")
            return all_ads[:limit]
            
        except requests.exceptions.RequestException as e:
            logger.error(f"TikTok API request error: {e}")
            if hasattr(e.response, 'text'):
                logger.error(f"Response: {e.response.text}")
            return []
    
    def get_ad_details(self, ad_id: str) -> Optional[Dict[str, Any]]:
        """
        Get detailed information for a specific ad
        
        Args:
            ad_id: TikTok ad identifier
        
        Returns:
            Ad details dictionary
        """
        endpoint = f"{BASE_URL}/ads/{ad_id}"
        
        try:
            response = requests.get(endpoint, headers=self.headers)
            response.raise_for_status()
            return response.json()
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to get ad details for {ad_id}: {e}")
            return None


def convert_tiktok_ad_to_scraper_format(tiktok_ad: Dict[str, Any]) -> Dict[str, Any]:
    """
    Convert TikTok API ad format to our standard scraper format
    Maps TikTok fields to match Facebook API scraper output (50+ fields)
    
    Args:
        tiktok_ad: Ad data from TikTok API
    
    Returns:
        Ad in our standard format matching AdCreative model
    """
    
    # ========================================
    # CORE AD METADATA
    # ========================================
    
    # TikTok uses different field names - adjust based on actual API response
    # Common TikTok API field mappings (adjust as needed):
    external_id = tiktok_ad.get('id') or tiktok_ad.get('ad_id') or tiktok_ad.get('video_id')
    
    # Advertiser info
    account_name = (
        tiktok_ad.get('advertiser_name') or 
        tiktok_ad.get('brand_name') or
        tiktok_ad.get('creator_name') or
        tiktok_ad.get('username') or
        'Unknown'
    )
    
    # ========================================
    # AD CREATIVE CONTENT
    # ========================================
    
    # Caption/description
    caption = (
        tiktok_ad.get('description') or
        tiktok_ad.get('ad_text') or
        tiktok_ad.get('caption') or
        tiktok_ad.get('title') or
        ''
    )
    
    # ========================================
    # MEDIA ASSETS
    # ========================================
    
    # Video URL (primary for TikTok)
    video_url = (
        tiktok_ad.get('video_url') or
        tiktok_ad.get('video') or
        tiktok_ad.get('media_url') or
        tiktok_ad.get('video_download_url') or
        None
    )
    
    # Image URL (thumbnail or image ad)
    image_url = (
        tiktok_ad.get('thumbnail') or
        tiktok_ad.get('thumbnail_url') or
        tiktok_ad.get('cover_image') or
        tiktok_ad.get('image_url') or
        None
    )
    
    # Landing page URL
    landing_url = (
        tiktok_ad.get('landing_page') or
        tiktok_ad.get('click_url') or
        tiktok_ad.get('destination_url') or
        tiktok_ad.get('link') or
        None
    )
    
    # ========================================
    # TIMING & DELIVERY
    # ========================================
    
    # Start date
    start_time = (
        tiktok_ad.get('start_date') or
        tiktok_ad.get('publish_date') or
        tiktok_ad.get('created_at') or
        tiktok_ad.get('first_shown_date') or
        None
    )
    
    # End date (if ad is inactive)
    stop_time = (
        tiktok_ad.get('end_date') or
        tiktok_ad.get('stop_date') or
        None
    )
    
    # Calculate days running
    days_running = 0
    started_running_on = None
    
    if start_time:
        try:
            # Handle various date formats
            if isinstance(start_time, str):
                if 'T' in start_time:
                    start_dt = datetime.fromisoformat(start_time.replace('Z', '+00:00'))
                else:
                    start_dt = datetime.strptime(start_time, '%Y-%m-%d')
            else:
                start_dt = datetime.fromtimestamp(start_time)
            
            started_running_on = start_dt.strftime('%Y-%m-%d')
            
            if stop_time:
                if isinstance(stop_time, str):
                    if 'T' in stop_time:
                        end_dt = datetime.fromisoformat(stop_time.replace('Z', '+00:00'))
                    else:
                        end_dt = datetime.strptime(stop_time, '%Y-%m-%d')
                else:
                    end_dt = datetime.fromtimestamp(stop_time)
            else:
                end_dt = datetime.now()
            
            days_running = (end_dt - start_dt).days
        except Exception as e:
            logger.warning(f"Failed to parse dates: {e}")
            days_running = 0
    
    # ========================================
    # TARGETING & PERFORMANCE
    # ========================================
    
    # Geographic targeting
    geo = tiktok_ad.get('region') or tiktok_ad.get('country') or tiktok_ad.get('target_region')
    if isinstance(geo, list):
        geo = ','.join(geo)
    
    # Performance metrics
    impressions = (
        tiktok_ad.get('impressions') or
        tiktok_ad.get('views') or
        tiktok_ad.get('view_count') or
        0
    )
    
    likes = tiktok_ad.get('likes') or tiktok_ad.get('like_count') or 0
    shares = tiktok_ad.get('shares') or tiktok_ad.get('share_count') or 0
    comments = tiktok_ad.get('comments') or tiktok_ad.get('comment_count') or 0
    clicks = tiktok_ad.get('clicks') or tiktok_ad.get('click_count') or 0
    ctr = tiktok_ad.get('ctr') or tiktok_ad.get('click_through_rate') or 0
    engagement_rate = tiktok_ad.get('engagement_rate') or 0
    
    # ========================================
    # DOMAIN EXTRACTION
    # ========================================
    
    domain = None
    if landing_url:
        from urllib.parse import urlparse
        try:
            parsed = urlparse(landing_url)
            domain = (parsed.netloc or parsed.path.split('/')[0]).replace('www.', '')
        except:
            pass
    
    # ========================================
    # ADDITIONAL METADATA
    # ========================================
    
    # Industry/category
    industry = tiktok_ad.get('industry') or tiktok_ad.get('category')
    
    # Call-to-action
    cta = tiktok_ad.get('call_to_action') or tiktok_ad.get('cta_text')
    
    # Duration (for videos)
    duration = tiktok_ad.get('duration') or tiktok_ad.get('video_duration')
    
    # ========================================
    # BUILD STANDARD FORMAT
    # ========================================
    
    return {
        # Core metadata
        'external_id': str(external_id) if external_id else None,
        'page_id': tiktok_ad.get('advertiser_id') or tiktok_ad.get('creator_id'),
        'account_name': account_name,
        
        # Creative content
        'caption': caption,
        'landing_url': landing_url,
        'domain': domain,
        
        # Media assets (TikTok provides permanent URLs)
        'image_url': image_url,
        'video_url': video_url,
        'advertiser_favicon': tiktok_ad.get('avatar') or tiktok_ad.get('profile_image'),
        
        # Timing
        'started_running_on': started_running_on,
        'fb_delivery_status': 'active' if not stop_time else 'inactive',
        'fb_delivery_stop_time': stop_time[:10] if stop_time and isinstance(stop_time, str) else None,
        'days_running': days_running,
        'is_active': stop_time is None,
        
        # Targeting & geo
        'geo': geo,
        
        # Performance metrics
        'metrics': {
            'impressions': impressions,
            'likes': likes,
            'shares': shares,
            'comments': comments,
            'clicks': clicks,
            'ctr': ctr,
            'engagement_rate': engagement_rate,
            'platforms': ['TikTok'],  # Always TikTok
            'industry': industry,
            'cta': cta,
            'duration': duration
        },
        
        # Raw data for debugging
        'raw': tiktok_ad
    }


def scrape_keyword_with_tiktok_api(
    keyword: str = None,
    country: str = "US",
    limit: int = 100,
    upload_to_r2: bool = True
) -> List[Dict[str, Any]]:
    """
    Scrape TikTok ads using Creative Center API
    
    Args:
        keyword: Optional search term
        country: Country code (US, GB, CA, etc.)
        limit: Max number of ads to retrieve
        upload_to_r2: Whether to download and upload media to Cloudflare R2
    
    Returns:
        List of ads in standard scraper format
    """
    try:
        api = TikTokCreativeAPI()
        
        # Search for ads
        tiktok_ads = api.search_trending_ads(
            keyword=keyword,
            country=country,
            industry='all',
            limit=limit,
            sort_by='impressions'
        )
        
        # Convert to our standard format
        scraper_ads = [convert_tiktok_ad_to_scraper_format(ad) for ad in tiktok_ads]
        
        # Upload media to R2 if enabled
        if upload_to_r2 and r2_uploader.enabled:
            logger.info("Uploading TikTok media to Cloudflare R2...")
            for ad in scraper_ads:
                # Upload video
                if ad.get('video_url'):
                    try:
                        new_url = r2_uploader.upload_from_url(ad['video_url'], 'video')
                        if new_url:
                            ad['video_url'] = new_url
                    except Exception as e:
                        logger.warning(f"Failed to upload video: {e}")
                
                # Upload image
                if ad.get('image_url'):
                    try:
                        new_url = r2_uploader.upload_from_url(ad['image_url'], 'image')
                        if new_url:
                            ad['image_url'] = new_url
                    except Exception as e:
                        logger.warning(f"Failed to upload image: {e}")
                
                # Upload favicon
                if ad.get('advertiser_favicon'):
                    try:
                        new_url = r2_uploader.upload_from_url(ad['advertiser_favicon'], 'image')
                        if new_url:
                            ad['advertiser_favicon'] = new_url
                    except Exception as e:
                        logger.warning(f"Failed to upload favicon: {e}")
        
        logger.info(f"Successfully processed {len(scraper_ads)} TikTok ads")
        return scraper_ads
        
    except Exception as e:
        logger.error(f"TikTok API scraping failed: {e}")
        return []


# ========================================
# MAIN EXECUTION
# ========================================

if __name__ == "__main__":
    # Test the TikTok API scraper
    print("=" * 80)
    print("TikTok Creative Center API Scraper Test")
    print("=" * 80)
    
    # Test search
    ads = scrape_keyword_with_tiktok_api(
        keyword="beauty products",
        country="US",
        limit=10,
        upload_to_r2=False
    )
    
    print(f"\n✅ Retrieved {len(ads)} TikTok ads")
    
    if ads:
        print("\n📊 Sample Ad:")
        print("-" * 80)
        sample = ads[0]
        print(f"ID: {sample.get('external_id')}")
        print(f"Advertiser: {sample.get('account_name')}")
        print(f"Caption: {sample.get('caption', '')[:100]}...")
        print(f"Video URL: {sample.get('video_url')}")
        print(f"Landing URL: {sample.get('landing_url')}")
        print(f"Domain: {sample.get('domain')}")
        print(f"Days Running: {sample.get('days_running')}")
        print(f"Status: {sample.get('fb_delivery_status')}")
        print(f"Metrics: {sample.get('metrics')}")
        print("-" * 80)
    else:
        print("\n⚠️  No ads found. Check API configuration and credentials.")
        print("\nTroubleshooting:")
        print("1. Verify RAPIDAPI_KEY is set in environment")
        print("2. Check RapidAPI subscription for TikTok Creative Center API")
        print("3. Verify endpoint URLs match your RapidAPI plan")
        print("4. Check API rate limits and quotas")
