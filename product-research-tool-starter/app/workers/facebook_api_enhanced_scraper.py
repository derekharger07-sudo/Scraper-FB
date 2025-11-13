#!/usr/bin/env python3
"""
🚀 ENHANCED FACEBOOK API SCRAPER
- Uses Facebook Marketing API (10x faster than Chromium)
- ALL features from Chromium scraper:
  ✅ Deep advertiser scraping (all ads per advertiser via page_id)
  ✅ Spam filters (romance novels, app stores, Facebook pages)
  ✅ Product extraction via Playwright (name, price, platform)
  ✅ Survey/quiz page detection
  ✅ E-commerce platform detection
  ✅ Advertiser favicon extraction
  ✅ R2 media upload
"""

import os
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime
import re
from urllib.parse import urlparse
import asyncio
import time
from playwright.async_api import async_playwright, Page

from app.workers.facebook_api_scraper import FacebookAdAPI, convert_api_ad_to_scraper_format
from app.workers.product_name_extractor import ProductNameExtractor
from app.utils.r2_uploader import r2_uploader
from app.workers.scraping_bee_trustpilot import get_trustpilot_data
from app.workers.cj_dropshipping_detector import detect_cj_dropshipping
from app.workers.dsers_detector import detect_dsers
from app.workers.printful_detector import detect_printful
from app.workers.printify_detector import detect_printify

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Global rate limiter for Facebook API calls
_last_api_call = 0
_api_call_lock = None  # Lazy initialization to avoid "no running event loop" error
MIN_API_CALL_INTERVAL = 0.1  # 100ms between API calls (max 10 calls/sec)

def get_api_lock():
    """Lazy initialization of asyncio.Lock to avoid import-time event loop error."""
    global _api_call_lock
    if _api_call_lock is None:
        _api_call_lock = asyncio.Lock()
    return _api_call_lock

# ========== CONFIGURATION ==========
ENABLE_DEEP_SCRAPING = True  # Scrape all ads from each advertiser
MAX_ADVERTISER_ADS = 200  # Max ads per advertiser
ENABLE_PAGE_SCRAPING = True  # Scrape landing pages for product info
PAGE_TIMEOUT = 20000  # Page load timeout (ms)

# ========== SPAM FILTERS (from Chromium scraper) ==========

# FILTER 2: Romance/Fantasy Novel Advertisers
ROMANCE_ADVERTISERS = [
    # Major novel platforms
    "dreame", "worth reading", "novels lover", "romance stories", 
    "happyday", "myno", "novelread", "webnovel", "goodnovel",
    "readink", "ficfun", "anystories", "moboreader", "bravonovel",
    "inkitt", "wattpad", "sofanovel", "novelstar", "star novel",
    "novelmania", "royalnovel", "webfiction", "novelday", "forfun-100",
    # Generic story apps
    "dreamy stories", "my passion", "fiction lover", "storydreams",
    "storylover", "storyjoy", "readstories", "storyheart",
    "novelsweet", "dreamnovel", "fantasy lover", "romanceworld",
    "storytale", "lovenovel",
    # Alpha/werewolf themed
    "alpha romance", "luna tales", "wolfmate stories", "alpha's mate",
    "werewolf queen", "mate of the alpha", "the alpha's secret",
    "dark alpha series", "eternal alpha", "fated mates", "twin alphas",
    "alpha protector", "alpha's obsession", "alpha's claim",
    "soulbound alpha", "queen's alpha", "the alpha prophecy",
    "alpha's gambit", "alpha dynasty", "alpha's favor", "alpha's heir",
    "alpha's bond", "alpha's curse", "alpha's revenge", "alpha's betrayal",
    # Royal/billionaire themed
    "forbidden romance", "billionaire romance", "mafia romance",
    "dark romance realm", "royal romance tales", "broken royals",
    "secret heir romance", "forbidden king", "hidden identity stories",
    "royal blood romance", "enchanted kingdom", "cursed bloodlines",
    "mystic romance", "twisted love", "witches & royals", "dark royals",
    "lost heirs", "heir to the throne", "shattered promises",
    "forbidden heirs", "hidden legacy", "shadow romance", "phantom love",
    "royal seduction", "immortal royals", "vampire royals",
    "royals & wolves", "fated royals", "phantom heir",
    "forbidden royalty", "royal curse", "eclipse romance",
]

# FILTER 2: Romance/Fantasy Novel Keywords
ROMANCE_KEYWORDS = [
    "novel", "chapter", "reader", "webnovel", "story app",
    "read now", "free chapters", "love story", "romance novel",
    "alpha", "luna", "werewolf", "vampire", "fated mate",
    "billionaire", "mafia", "royal", "forbidden love",
]

# FILTER 3: App Store & Spam Domains
SPAM_DOMAINS = [
    "play.google.com", "apps.apple.com", "app.google.com",
    "itunes.apple.com",  # Apple App Store (legacy URLs)
    "walmart.com", "temu.com",  # Large marketplace filters
    "app.adjust.com",  # Tracking/spam redirect URLs
    "apple.com/us/app/",  # Apple App Store URL patterns
    "/id15", "/id16",  # Apple app store IDs (e.g., /id1564066347)
    "mt=8",  # iTunes App Store parameter
]


def should_skip_ad(ad: Dict[str, Any]) -> tuple[bool, str]:
    """
    Apply all spam filters to determine if ad should be skipped.
    Returns (should_skip, reason)
    """
    landing_url = ad.get("landing_url", "").lower()
    account_name = ad.get("account_name", "").lower()
    caption = ad.get("caption", "").lower()
    product_name = ad.get("product_name", "").lower()
    
    # FILTER 1: Skip Facebook landing pages
    if "facebook.com" in landing_url or "fb.me" in landing_url:
        return (True, "Facebook landing page")
    
    # FILTER 2: Skip romance/novel ads
    for advertiser in ROMANCE_ADVERTISERS:
        if advertiser in account_name:
            return (True, f"Romance advertiser: {advertiser}")
    
    for keyword in ROMANCE_KEYWORDS:
        if keyword in account_name or keyword in caption or keyword in product_name or keyword in landing_url:
            return (True, f"Romance keyword: {keyword}")
    
    # FILTER 3: Skip app store links
    for domain in SPAM_DOMAINS:
        if domain in landing_url:
            return (True, f"App store/spam domain: {domain}")
    
    return (False, "")


async def scrape_landing_page(page: Page, url: str, ad: Dict[str, Any]) -> Dict[str, Any]:
    """
    Scrape landing page for product info (name, price, platform, favicon, Trustpilot).
    This mimics the Chromium scraper's page scraping logic.
    """
    try:
        # Navigate to landing page
        await page.goto(url, wait_until='domcontentloaded', timeout=PAGE_TIMEOUT)
        await page.wait_for_timeout(1000)  # Wait for JS to render
        
        # Extract product name
        product_name = await ProductNameExtractor.extract(page, url, debug=False)
        if product_name:
            ad["product_name"] = product_name
        else:
            # Fallback: extract from URL
            ad["product_name"] = extract_product_name_from_url(url)
        
        # Extract product price
        price = await extract_price_from_page(page)
        if price:
            ad["product_price"] = price
        
        # Detect e-commerce platform
        platform = await detect_platform(page)
        ad["platform_type"] = platform
        
        # Detect page type: product V2 → survey → advertorial → default
        html_content = await page.content()
        
        # Try Product V2 detection FIRST (structural signals)
        is_product_v2 = ProductNameExtractor.detect_product_page_v2(html_content, url)
        if is_product_v2:
            ad["page_type"] = "product_page"
        else:
            # If deferred, check survey
            is_survey = ProductNameExtractor.detect_survey_page(html_content, url)
            if is_survey:
                ad["page_type"] = "survey_page"
            else:
                # If both deferred, check advertorial
                advertorial_label = ProductNameExtractor.detect_advertorial_page(html_content, url)
                ad["page_type"] = advertorial_label if advertorial_label else "product_page"
        
        # 📦 NEW: Cascading Supplier Detection Funnel (4 steps)
        # Step 1: Check CJ Dropshipping
        ad["is_cj_dropshipping"] = detect_cj_dropshipping(html_content)
        
        # Step 2: Check DSers (only if CJ not detected)
        if not ad["is_cj_dropshipping"]:
            ad["is_dsers"] = detect_dsers(html_content)
        else:
            ad["is_dsers"] = False
        
        # Step 3: Check Printful (only if BOTH CJ and DSers not detected)
        if not ad["is_cj_dropshipping"] and not ad["is_dsers"]:
            ad["is_printful"] = detect_printful(html_content)
        else:
            ad["is_printful"] = False
        
        # Step 4: Check Printify (only if CJ, DSers, and Printful all not detected)
        if not ad["is_cj_dropshipping"] and not ad["is_dsers"] and not ad["is_printful"]:
            ad["is_printify"] = detect_printify(html_content)
        else:
            ad["is_printify"] = False
        
        # Extract advertiser favicon (if not already set)
        if not ad.get("advertiser_favicon"):
            favicon = await extract_favicon(page)
            if favicon:
                ad["advertiser_favicon"] = favicon
        
        # ⭐ NEW: Fetch Trustpilot data (non-blocking)
        await fetch_trustpilot_data_for_ad(ad, url)
        
        logger.debug(f"✅ Scraped: {product_name} (${price}) on {platform}")
        
    except Exception as e:
        logger.warning(f"Error scraping landing page {url}: {e}")
        # Fallback to URL-based extraction
        ad["product_name"] = extract_product_name_from_url(url)
        ad["platform_type"] = None
        ad["page_type"] = "product_page"
    
    return ad


def extract_product_name_from_url(url: str) -> str:
    """Extract product name from URL (fast, no page load)."""
    if not url:
        return "Unknown Product"
    
    # Parse URL
    parsed = urlparse(url)
    path = parsed.path
    
    # Extract from product URL patterns
    patterns = [
        r'/products?/([^/?]+)',
        r'/p/([^/?]+)',
        r'/items?/([^/?]+)',
        r'/shop/([^/?]+)',
        r'/buy/([^/?]+)',
    ]
    
    for pattern in patterns:
        match = re.search(pattern, path, re.IGNORECASE)
        if match:
            slug = match.group(1)
            # Clean slug: replace hyphens/underscores with spaces, title case
            name = slug.replace('-', ' ').replace('_', ' ').title()
            
            # Filter out garbage (tracking codes, session IDs)
            if len(name) < 100 and not re.search(r'[A-Z]{10,}|[0-9]{10,}', name):
                return name
    
    # Fallback: extract brand from domain
    domain = parsed.netloc.replace('www.', '')
    brand = domain.split('.')[0].title()
    return f"{brand} Product"


async def extract_price_from_page(page: Page) -> Optional[str]:
    """Extract product price from page."""
    try:
        # Try multiple price selectors
        selectors = [
            '[class*="price"]',
            '[data-price]',
            '[itemprop="price"]',
            '.product-price',
            '#product-price',
        ]
        
        for selector in selectors:
            element = await page.query_selector(selector)
            if element:
                text = await element.text_content()
                # Extract price pattern ($XX.XX, €XX,XX, etc.)
                price_match = re.search(r'[$€£¥]\s*[\d,]+\.?\d*', text)
                if price_match:
                    return price_match.group(0)
        
        # JavaScript-based extraction
        price = await page.evaluate("""
            () => {
                // Try Shopify
                if (window.ShopifyAnalytics?.meta?.product?.price) {
                    return '$' + (window.ShopifyAnalytics.meta.product.price / 100).toFixed(2);
                }
                // Try JSON-LD
                const jsonLD = document.querySelector('script[type="application/ld+json"]');
                if (jsonLD) {
                    try {
                        const data = JSON.parse(jsonLD.textContent);
                        if (data.offers?.price) return '$' + data.offers.price;
                        if (data['@graph']) {
                            const product = data['@graph'].find(item => item['@type'] === 'Product');
                            if (product?.offers?.price) return '$' + product.offers.price;
                        }
                    } catch (e) {}
                }
                return null;
            }
        """)
        
        return price
        
    except Exception as e:
        logger.debug(f"Price extraction failed: {e}")
        return None


async def detect_platform(page: Page) -> Optional[str]:
    """Detect e-commerce platform (Shopify, WooCommerce, etc.)."""
    try:
        platform = await page.evaluate("""
            () => {
                // Shopify
                if (window.Shopify || window.ShopifyAnalytics || document.querySelector('[data-shopify]')) {
                    return 'Shopify';
                }
                // WooCommerce
                if (window.wc_product_data || document.body.classList.contains('woocommerce')) {
                    return 'WooCommerce';
                }
                // Wix
                if (window.wixBiSession || document.querySelector('[data-wix-site]')) {
                    return 'Wix';
                }
                // Squarespace
                if (window.Squarespace || document.body.id.includes('squarespace')) {
                    return 'Squarespace';
                }
                // BigCommerce
                if (window.BCData || document.querySelector('[data-bigcommerce]')) {
                    return 'BigCommerce';
                }
                return null;
            }
        """)
        
        return platform
        
    except Exception as e:
        logger.debug(f"Platform detection failed: {e}")
        return None


async def extract_favicon(page: Page) -> Optional[str]:
    """Extract advertiser favicon/logo."""
    try:
        # Try multiple favicon selectors
        selectors = [
            'link[rel="icon"]',
            'link[rel="shortcut icon"]',
            'link[rel="apple-touch-icon"]',
        ]
        
        for selector in selectors:
            element = await page.query_selector(selector)
            if element:
                href = await element.get_attribute('href')
                if href:
                    # Make absolute URL
                    if href.startswith('//'):
                        return 'https:' + href
                    elif href.startswith('/'):
                        url = page.url
                        parsed = urlparse(url)
                        return f"{parsed.scheme}://{parsed.netloc}{href}"
                    else:
                        return href
        
        return None
        
    except Exception as e:
        logger.debug(f"Favicon extraction failed: {e}")
        return None


async def fetch_trustpilot_data_for_ad(ad: Dict[str, Any], url: str) -> None:
    """
    Fetch Trustpilot rating and review count for the ad's domain.
    Updates ad dict in-place with trustpilot_* fields.
    Non-blocking - errors are logged but don't stop scraping.
    """
    try:
        # Extract domain from URL
        parsed = urlparse(url)
        domain = parsed.netloc
        
        # Fetch Trustpilot data (runs in thread pool to avoid blocking)
        trustpilot_data = await asyncio.to_thread(get_trustpilot_data, domain)
        
        # Update ad with Trustpilot fields
        ad["trustpilot_rating"] = trustpilot_data.get("trustpilot_rating")
        ad["trustpilot_review_count"] = trustpilot_data.get("trustpilot_review_count")
        ad["trustpilot_url"] = trustpilot_data.get("trustpilot_url")
        
        if trustpilot_data.get("trustpilot_rating"):
            logger.info(f"✅ Trustpilot: {domain} → {trustpilot_data['trustpilot_rating']}⭐ ({trustpilot_data['trustpilot_review_count']} reviews)")
        
    except Exception as e:
        logger.debug(f"Trustpilot fetch failed for {url}: {e}")
        # Set defaults on error
        ad["trustpilot_rating"] = None
        ad["trustpilot_review_count"] = None
        ad["trustpilot_url"] = None


async def rate_limited_api_call_with_retry(func, *args, retries=3, **kwargs):
    """
    Make a rate-limited API call with exponential backoff retry logic.
    Wraps blocking calls in asyncio.to_thread to avoid blocking event loop.
    """
    global _last_api_call
    
    for attempt in range(retries):
        try:
            # Rate limiting (use lazy lock)
            async with get_api_lock():
                now = time.time()
                time_since_last = now - _last_api_call
                if time_since_last < MIN_API_CALL_INTERVAL:
                    await asyncio.sleep(MIN_API_CALL_INTERVAL - time_since_last)
                
                # Make the blocking call in a thread pool
                result = await asyncio.to_thread(func, *args, **kwargs)
                _last_api_call = time.time()
                return result
                
        except Exception as e:
            wait_time = (2 ** attempt) * 0.5  # Exponential backoff: 0.5s, 1s, 2s
            logger.warning(f"⚠️ API call failed (attempt {attempt+1}/{retries}): {e}")
            
            if attempt < retries - 1:
                logger.info(f"⏳ Retrying in {wait_time}s...")
                await asyncio.sleep(wait_time)
            else:
                raise  # Re-raise on final attempt
    
    return None


async def deep_scrape_advertiser(api: FacebookAdAPI, page_id: str, advertiser_name: str, limit: int = MAX_ADVERTISER_ADS) -> List[Dict[str, Any]]:
    """
    Scrape ALL ads from a specific advertiser using their page_id.
    Uses Facebook Marketing API with rate limiting and retry logic.
    """
    logger.info(f"🎯 Deep scraping advertiser: {advertiser_name} (page_id: {page_id})")
    
    try:
        # Query Facebook API for all ads from this page
        url = f"https://graph.facebook.com/v21.0/ads_archive"
        params = {
            'access_token': api.access_token,
            'ad_reached_countries': 'US',
            'ad_active_status': 'ALL',
            'search_page_ids': page_id,
            'limit': min(limit, 500),
            'fields': ','.join([
                'id', 'page_id', 'page_name', 'ad_creative_body',
                'ad_creative_link_caption', 'ad_creative_link_description',
                'ad_creative_link_title', 'ad_delivery_start_time',
                'ad_delivery_stop_time', 'ad_snapshot_url', 'languages',
                'ad_creative_link_urls', 'ad_creative_link_images', 'ad_creative_link_videos'
            ])
        }
        
        # Make rate-limited API call with retry
        import requests
        def make_request():
            response = requests.get(url, params=params)
            response.raise_for_status()
            return response.json()
        
        data = await rate_limited_api_call_with_retry(make_request)
        api_ads = data.get('data', [])
        
        # Convert to scraper format
        ads = [convert_api_ad_to_scraper_format(ad) for ad in api_ads]
        
        logger.info(f"✅ Found {len(ads)} ads from {advertiser_name}")
        return ads
        
    except Exception as e:
        logger.error(f"❌ Error deep scraping advertiser {advertiser_name}: {e}")
        return []


async def scrape_keyword_enhanced(
    keyword: str,
    limit: int = 100,
    enable_deep_scraping: bool = ENABLE_DEEP_SCRAPING,
    enable_page_scraping: bool = ENABLE_PAGE_SCRAPING,
    upload_to_r2: bool = True
) -> List[Dict[str, Any]]:
    """
    Enhanced API scraper with ALL Chromium features.
    
    Args:
        keyword: Search term
        limit: Max ads to retrieve per keyword
        enable_deep_scraping: Scrape all ads from each advertiser
        enable_page_scraping: Scrape landing pages for product info
        upload_to_r2: Upload media to Cloudflare R2
    
    Returns:
        List of fully enriched ads
    """
    logger.info(f"🔍 Scraping keyword: '{keyword}' (deep={enable_deep_scraping}, page={enable_page_scraping})")
    
    api = FacebookAdAPI()
    all_ads = []
    scraped_advertisers = set()
    
    # Step 1: Get initial ads via API (rate-limited)
    try:
        api_ads = await rate_limited_api_call_with_retry(
            api.search_ads,
            search_terms=keyword,
            ad_reached_countries='US',
            ad_active_status='ALL',
            limit=limit
        )
        initial_ads = [convert_api_ad_to_scraper_format(ad) for ad in api_ads]
        logger.info(f"📥 Retrieved {len(initial_ads)} initial ads")
    except Exception as e:
        logger.error(f"❌ Failed to retrieve initial ads for '{keyword}': {e}")
        return []  # Return empty list on failure
    
    # Step 2: Deep scrape advertisers (if enabled)
    if enable_deep_scraping:
        for ad in initial_ads:
            page_id = ad.get('page_id')
            account_name = ad.get('account_name', 'Unknown')
            
            if page_id and page_id not in scraped_advertisers:
                logger.info(f"🔎 Deep scraping: {account_name}")
                advertiser_ads = await deep_scrape_advertiser(api, page_id, account_name)
                all_ads.extend(advertiser_ads)
                scraped_advertisers.add(page_id)
        
        # Add initial ads (avoiding duplicates)
        for ad in initial_ads:
            if ad.get('page_id') not in scraped_advertisers:
                all_ads.append(ad)
    else:
        all_ads = initial_ads
    
    logger.info(f"📊 Total ads before filtering: {len(all_ads)}")
    
    # Step 3: Apply spam filters
    filtered_ads = []
    for ad in all_ads:
        should_skip, reason = should_skip_ad(ad)
        if should_skip:
            logger.debug(f"🚫 Skipped: {reason}")
            continue
        filtered_ads.append(ad)
    
    logger.info(f"✅ After filtering: {len(filtered_ads)} ads (removed {len(all_ads) - len(filtered_ads)})")
    
    # Step 4: Scrape landing pages (if enabled)
    if enable_page_scraping and filtered_ads:
        browser = None
        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=True)
                context = await browser.new_context()
                page = await context.new_page()
                
                for i, ad in enumerate(filtered_ads):
                    landing_url = ad.get('landing_url')
                    if landing_url:
                        try:
                            logger.info(f"[{i+1}/{len(filtered_ads)}] Scraping page: {landing_url[:60]}...")
                            filtered_ads[i] = await scrape_landing_page(page, landing_url, ad)
                        except Exception as e:
                            logger.error(f"❌ Page scraping failed for {landing_url}: {e}")
                            # Set defaults on error
                            ad["product_name"] = "Unknown Product"
                            ad["platform_type"] = None
                            ad["page_type"] = "unknown"
                    else:
                        # No landing URL - set defaults
                        ad["product_name"] = "Unknown Product"
                        ad["platform_type"] = None
                        ad["page_type"] = "unknown"
                
                await browser.close()
                
        except Exception as e:
            logger.error(f"❌ Playwright initialization failed: {e}")
            if browser:
                try:
                    await browser.close()
                except:
                    pass
    
    # Step 5: Upload media to R2 (if enabled) - Run in thread to avoid blocking
    if upload_to_r2 and r2_uploader.enabled:
        logger.info(f"📤 Uploading media to Cloudflare R2...")
        try:
            for i, ad in enumerate(filtered_ads):
                # Run blocking R2 upload in thread pool
                filtered_ads[i] = await asyncio.to_thread(r2_uploader.process_ad_media, ad)
            logger.info(f"✅ R2 upload complete")
        except Exception as e:
            logger.error(f"❌ R2 upload failed: {e}")
    
    logger.info(f"🎉 Scraping complete: {len(filtered_ads)} fully enriched ads")
    return filtered_ads


if __name__ == "__main__":
    # Test the enhanced scraper
    import asyncio
    
    async def test():
        ads = await scrape_keyword_enhanced("skincare", limit=10)
        print(f"\n✅ Retrieved {len(ads)} ads")
        
        if ads:
            print(f"\n📦 Sample ad:")
            ad = ads[0]
            print(f"  Account: {ad.get('account_name')}")
            print(f"  Product: {ad.get('product_name')}")
            print(f"  Price: {ad.get('product_price')}")
            print(f"  Platform: {ad.get('platform_type')}")
            print(f"  Page Type: {ad.get('page_type')}")
            print(f"  Landing URL: {ad.get('landing_url')}")
    
    asyncio.run(test())
