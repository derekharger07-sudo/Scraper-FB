#!/usr/bin/env python3
"""
🕷️ FACEBOOK AD LIBRARY CRAWLER (No Browser)
Uses direct HTTP requests instead of Playwright/Puppeteer
- Bootstrap: Extract fb_dtsg, lsd tokens from HTML
- GraphQL: POST to /api/graphql/ for ad data
- Pagination: Loop until 50 ads collected
"""

import os
import sys
import json
import re
import time
import httpx
from pathlib import Path
from typing import Optional, Dict, Any, List
from urllib.parse import urlencode
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Configuration
TARGET_ADS = 50
ADS_PER_PAGE = 30
MAX_RETRIES = 3
RETRY_DELAY = 2  # seconds
RATE_LIMIT_DELAY = 1.5  # seconds between requests (conservative)
OUTPUT_DIR = Path(__file__).parent.parent.parent / "out"

# GraphQL endpoint
GRAPHQL_URL = "https://www.facebook.com/api/graphql/"
DOC_ID = "25464068859919530"

# Headers to mimic browser
BASE_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "*/*",
    "Accept-Language": "en-US,en;q=0.9",
    "Accept-Encoding": "gzip, deflate, br",
    "Origin": "https://www.facebook.com",
    "Referer": "https://www.facebook.com/ads/library/",
    "Sec-Fetch-Dest": "empty",
    "Sec-Fetch-Mode": "cors",
    "Sec-Fetch-Site": "same-origin",
    "Sec-Ch-Ua": '"Not_A Brand";v="8", "Chromium";v="120", "Google Chrome";v="120"',
    "Sec-Ch-Ua-Mobile": "?0",
    "Sec-Ch-Ua-Platform": '"Windows"',
}


class FacebookAdLibraryCrawler:
    """HTTP-based crawler for Facebook Ad Library (no browser required)"""
    
    def __init__(self, proxy: Optional[str] = None):
        self.proxy = proxy
        self.cookies = {}
        self.fb_dtsg = None
        self.lsd = None
        self.jazoest = None
        self.client = None
        
    def _create_client(self) -> httpx.Client:
        """Create HTTP client with optional proxy"""
        transport = None
        if self.proxy:
            transport = httpx.HTTPTransport(proxy=self.proxy)
            
        return httpx.Client(
            headers=BASE_HEADERS,
            timeout=30.0,
            follow_redirects=True,
            transport=transport
        )
    
    def _extract_token(self, html: str, pattern: str) -> Optional[str]:
        """Extract a token from HTML using regex"""
        match = re.search(pattern, html)
        if match:
            return match.group(1)
        return None
    
    def bootstrap(self, keyword: str) -> bool:
        """
        Bootstrap step: GET the Ad Library page to extract tokens and cookies
        Returns True if successful
        """
        url = f"https://www.facebook.com/ads/library/?active_status=active&ad_type=all&country=US&media_type=all&q={keyword}&search_type=keyword_unordered"
        
        logger.info(f"🔄 Bootstrap: Fetching tokens for keyword '{keyword}'")
        
        try:
            self.client = self._create_client()
            response = self.client.get(url)
            
            if response.status_code != 200:
                logger.error(f"Bootstrap failed: HTTP {response.status_code}")
                return False
            
            html = response.text
            
            # Extract cookies from response
            self.cookies = dict(response.cookies)
            logger.info(f"📦 Got {len(self.cookies)} cookies")
            
            # Extract fb_dtsg token (multiple possible patterns)
            self.fb_dtsg = (
                self._extract_token(html, r'"DTSGInitialData".*?"token":"([^"]+)"') or
                self._extract_token(html, r'{"name":"fb_dtsg","value":"([^"]+)"}') or
                self._extract_token(html, r'"dtsg":{"token":"([^"]+)"') or
                self._extract_token(html, r'name="fb_dtsg" value="([^"]+)"')
            )
            
            # Extract lsd token
            self.lsd = (
                self._extract_token(html, r'"LSD".*?"token":"([^"]+)"') or
                self._extract_token(html, r'{"name":"lsd","value":"([^"]+)"}') or
                self._extract_token(html, r'name="lsd" value="([^"]+)"')
            )
            
            # Extract jazoest token
            self.jazoest = (
                self._extract_token(html, r'"jazoest".*?value["\s:]+(\d+)') or
                self._extract_token(html, r'name="jazoest" value="(\d+)"') or
                self._extract_token(html, r'"jazoest":"(\d+)"')
            )
            
            if self.fb_dtsg and self.lsd:
                logger.info(f"✅ Tokens extracted: fb_dtsg={self.fb_dtsg[:20]}..., lsd={self.lsd[:10]}...")
                return True
            else:
                logger.warning(f"⚠️ Missing tokens: fb_dtsg={bool(self.fb_dtsg)}, lsd={bool(self.lsd)}")
                # Try to find any token patterns in the HTML for debugging
                if not self.fb_dtsg:
                    logger.debug("Searching for fb_dtsg patterns...")
                    dtsg_patterns = re.findall(r'dtsg[^}]*}', html[:5000], re.IGNORECASE)
                    logger.debug(f"Found dtsg patterns: {dtsg_patterns[:3]}")
                return False
                
        except Exception as e:
            logger.error(f"Bootstrap error: {e}")
            return False
    
    def fetch_ads_page(self, keyword: str, cursor: Optional[str] = None) -> Dict[str, Any]:
        """
        Fetch a page of ads using GraphQL
        Returns dict with 'ads' list and 'next_cursor'
        """
        if not self.client or not self.fb_dtsg:
            return {"ads": [], "next_cursor": None, "error": "Not bootstrapped"}
        
        # Build variables JSON
        variables = {
            "queryString": keyword,
            "country": "US",
            "activeStatus": "ACTIVE",
            "adType": "ALL",
            "mediaType": "ALL",
            "first": ADS_PER_PAGE,
            "cursor": cursor
        }
        
        # Build form data
        form_data = {
            "fb_dtsg": self.fb_dtsg,
            "lsd": self.lsd,
            "fb_api_req_friendly_name": "AdLibrarySearchPaginationQuery",
            "doc_id": DOC_ID,
            "variables": json.dumps(variables)
        }
        
        if self.jazoest:
            form_data["jazoest"] = self.jazoest
        
        headers = {
            **BASE_HEADERS,
            "Content-Type": "application/x-www-form-urlencoded",
            "X-FB-Friendly-Name": "AdLibrarySearchPaginationQuery",
            "X-FB-LSD": self.lsd or "",
        }
        
        for attempt in range(MAX_RETRIES):
            try:
                time.sleep(RATE_LIMIT_DELAY)  # Rate limiting
                
                response = self.client.post(
                    GRAPHQL_URL,
                    data=form_data,
                    headers=headers,
                    cookies=self.cookies
                )
                
                if response.status_code == 429:
                    wait_time = RETRY_DELAY * (2 ** attempt)
                    logger.warning(f"⏳ Rate limited (429), waiting {wait_time}s...")
                    time.sleep(wait_time)
                    continue
                    
                if response.status_code >= 500:
                    wait_time = RETRY_DELAY * (2 ** attempt)
                    logger.warning(f"⏳ Server error ({response.status_code}), waiting {wait_time}s...")
                    time.sleep(wait_time)
                    continue
                
                if response.status_code != 200:
                    logger.error(f"GraphQL request failed: HTTP {response.status_code}")
                    return {"ads": [], "next_cursor": None, "error": f"HTTP {response.status_code}"}
                
                # Parse JSON response
                data = response.json()
                
                # Navigate to ads data
                # Path: data.ad_library_main.search_results_connection.edges[].node.collated_results[]
                try:
                    search_results = data.get("data", {}).get("ad_library_main", {}).get("search_results_connection", {})
                    edges = search_results.get("edges", [])
                    page_info = search_results.get("page_info", {})
                    
                    ads = []
                    for edge in edges:
                        node = edge.get("node", {})
                        collated_results = node.get("collated_results", [])
                        
                        for ad in collated_results:
                            ads.append({
                                "ad_archive_id": ad.get("ad_archive_id"),
                                "page_name": ad.get("page_name"),
                                "page_id": ad.get("page_id"),
                                "start_date": ad.get("start_date"),
                                "end_date": ad.get("end_date"),
                                "is_active": ad.get("is_active"),
                                "snapshot": ad  # Raw data
                            })
                    
                    next_cursor = page_info.get("end_cursor")
                    has_next = page_info.get("has_next_page", False)
                    
                    logger.info(f"📄 Got {len(ads)} ads, has_next={has_next}")
                    
                    return {
                        "ads": ads,
                        "next_cursor": next_cursor if has_next else None,
                        "error": None
                    }
                    
                except Exception as e:
                    logger.error(f"Failed to parse response: {e}")
                    # Save raw response for debugging
                    debug_file = OUTPUT_DIR / "debug_response.json"
                    OUTPUT_DIR.mkdir(exist_ok=True)
                    with open(debug_file, "w") as f:
                        json.dump(data, f, indent=2)
                    logger.info(f"💾 Saved debug response to {debug_file}")
                    return {"ads": [], "next_cursor": None, "error": str(e)}
                    
            except httpx.TimeoutException:
                logger.warning(f"⏳ Request timeout, attempt {attempt + 1}/{MAX_RETRIES}")
                time.sleep(RETRY_DELAY)
            except Exception as e:
                logger.error(f"Request error: {e}")
                return {"ads": [], "next_cursor": None, "error": str(e)}
        
        return {"ads": [], "next_cursor": None, "error": "Max retries exceeded"}
    
    def scrape(self, keyword: str, target_count: int = TARGET_ADS) -> List[Dict]:
        """
        Main scrape function: Bootstrap + paginate until target_count ads
        """
        logger.info(f"🚀 Starting crawler for keyword: '{keyword}' (target: {target_count} ads)")
        
        # Bootstrap to get tokens
        if not self.bootstrap(keyword):
            logger.error("❌ Bootstrap failed, cannot continue")
            return []
        
        all_ads = []
        cursor = None
        page = 0
        
        while len(all_ads) < target_count:
            page += 1
            logger.info(f"📖 Fetching page {page}...")
            
            result = self.fetch_ads_page(keyword, cursor)
            
            if result.get("error"):
                logger.error(f"❌ Error on page {page}: {result['error']}")
                break
            
            ads = result.get("ads", [])
            if not ads:
                logger.info("📭 No more ads available")
                break
            
            all_ads.extend(ads)
            logger.info(f"📊 Total ads collected: {len(all_ads)}")
            
            cursor = result.get("next_cursor")
            if not cursor:
                logger.info("🏁 Reached end of results")
                break
        
        # Trim to target count
        all_ads = all_ads[:target_count]
        
        logger.info(f"✅ Scrape complete: {len(all_ads)} ads collected")
        return all_ads
    
    def close(self):
        """Close the HTTP client"""
        if self.client:
            self.client.close()


def run_test(keyword: str = "dropshipping", target: int = TARGET_ADS, proxy: Optional[str] = None):
    """Run a test crawl and save results"""
    OUTPUT_DIR.mkdir(exist_ok=True)
    
    crawler = FacebookAdLibraryCrawler(proxy=proxy)
    
    try:
        start_time = time.time()
        ads = crawler.scrape(keyword, target)
        elapsed = time.time() - start_time
        
        # Save results
        output_file = OUTPUT_DIR / f"ads_{len(ads)}.json"
        with open(output_file, "w") as f:
            json.dump({
                "keyword": keyword,
                "count": len(ads),
                "elapsed_seconds": round(elapsed, 2),
                "ads_per_second": round(len(ads) / elapsed, 2) if elapsed > 0 else 0,
                "ads": ads
            }, f, indent=2)
        
        logger.info(f"💾 Saved {len(ads)} ads to {output_file}")
        logger.info(f"⏱️ Time: {elapsed:.2f}s ({len(ads)/elapsed:.2f} ads/sec)")
        
        return ads
        
    finally:
        crawler.close()


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Facebook Ad Library Crawler Test")
    parser.add_argument("--keyword", "-k", default="dropshipping", help="Keyword to search")
    parser.add_argument("--target", "-t", type=int, default=50, help="Target number of ads")
    parser.add_argument("--proxy", "-p", help="Proxy URL (optional)")
    
    args = parser.parse_args()
    
    print(f"""
╔═══════════════════════════════════════════════════════════╗
║  🕷️ FACEBOOK AD LIBRARY CRAWLER TEST (No Browser)        ║
║  Keyword: {args.keyword:<45} ║
║  Target: {args.target} ads                                       ║
║  Proxy: {str(args.proxy)[:45]:<45} ║
╚═══════════════════════════════════════════════════════════╝
""")
    
    ads = run_test(args.keyword, args.target, args.proxy)
    
    if ads:
        print(f"\n✅ SUCCESS: Collected {len(ads)} ads")
        print("\nSample ad:")
        sample = ads[0]
        print(f"  - ad_archive_id: {sample.get('ad_archive_id')}")
        print(f"  - page_name: {sample.get('page_name')}")
        print(f"  - start_date: {sample.get('start_date')}")
        print(f"  - is_active: {sample.get('is_active')}")
    else:
        print("\n❌ FAILED: No ads collected")
