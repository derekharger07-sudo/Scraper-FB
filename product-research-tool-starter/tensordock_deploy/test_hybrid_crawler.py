#!/usr/bin/env python3
"""
HYBRID FACEBOOK AD LIBRARY CRAWLER (STANDALONE for TensorDock)
- Playwright for bootstrap (bypass anti-bot + capture real GraphQL request)
- HTTP for fast pagination (low resource usage)
- Intercepts the REAL doc_id and variables from the browser

DEPLOY TO TENSORDOCK:
  pip3 install httpx playwright
  playwright install chromium
  playwright install-deps
  python3 test_hybrid_crawler.py --keyword "dropshipping" --target 10 --proxy "http://user:pass@ip:port"
"""

import os
import sys
import json
import re
import time
import asyncio
import httpx
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any, List
from urllib.parse import parse_qs, unquote
from playwright.async_api import async_playwright

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

import random

TARGET_ADS = 50
ADS_PER_PAGE = 30
MAX_RETRIES = 5
RETRY_DELAY = 10
RATE_LIMIT_DELAY = 3.0
POST_BOOTSTRAP_DELAY = 5
OUTPUT_DIR = Path(__file__).parent / "out"

GRAPHQL_URL = "https://www.facebook.com/api/graphql/"

BASE_HEADERS = {
    "Accept": "*/*",
    "Accept-Language": "en-US,en;q=0.9",
    "Accept-Encoding": "identity",
    "Origin": "https://www.facebook.com",
    "Referer": "https://www.facebook.com/ads/library/",
    "Sec-Fetch-Dest": "empty",
    "Sec-Fetch-Mode": "cors",
    "Sec-Fetch-Site": "same-origin",
}

EMBEDDED_PROXIES = [
    "http://guqsjgis:6jf4za96znf8@82.23.103.107:7834",
    "http://guqsjgis:6jf4za96znf8@46.203.29.90:6577",
    "http://guqsjgis:6jf4za96znf8@192.53.67.97:5646",
    "http://guqsjgis:6jf4za96znf8@72.1.155.124:7515",
    "http://guqsjgis:6jf4za96znf8@82.29.47.113:7837",
    "http://guqsjgis:6jf4za96znf8@9.142.215.253:6418",
    "http://guqsjgis:6jf4za96znf8@192.46.190.35:6628",
    "http://guqsjgis:6jf4za96znf8@46.203.21.105:7092",
    "http://guqsjgis:6jf4za96znf8@46.203.43.71:6058",
    "http://guqsjgis:6jf4za96znf8@82.26.114.229:6931",
]

PROXY_FILE_OVERRIDE = None

def load_proxies() -> List[str]:
    search_paths = []
    
    if PROXY_FILE_OVERRIDE:
        search_paths.append(Path(PROXY_FILE_OVERRIDE))
    
    script_dir = Path(__file__).parent.absolute()
    cwd = Path.cwd().absolute()
    
    search_paths.extend([
        script_dir / "proxies.txt",
        cwd / "proxies.txt",
        cwd / "tensordock_deploy" / "proxies.txt",
        cwd / "product-research-tool-starter" / "tensordock_deploy" / "proxies.txt",
        cwd / "config" / "proxies.txt",
        Path.home() / "proxies.txt",
    ])
    
    for proxy_file in search_paths:
        if proxy_file.exists():
            with open(proxy_file, "r") as f:
                proxies = [line.strip() for line in f if line.strip()]
                if proxies:
                    logger.info(f"✅ Loaded {len(proxies)} proxies from {proxy_file}")
                    return proxies
    
    if EMBEDDED_PROXIES:
        logger.info(f"✅ Using {len(EMBEDDED_PROXIES)} embedded proxies (no proxies.txt needed)")
        return EMBEDDED_PROXIES.copy()
    
    logger.warning(f"⚠️ No proxies available - running without proxy protection!")
    return []

_proxy_assignment_index = 0
_proxy_assignment_lock = None

def get_next_proxy(proxies: List[str]) -> Optional[str]:
    global _proxy_assignment_index
    if not proxies:
        return None
    proxy = proxies[_proxy_assignment_index % len(proxies)]
    _proxy_assignment_index += 1
    return proxy

class HybridFacebookCrawler:
    def __init__(self, proxy: Optional[str] = None):
        self.all_proxies = load_proxies()
        if not proxy and self.all_proxies:
            proxy = get_next_proxy(self.all_proxies)
        
        self.proxy = proxy
        self.cookies = {}
        self.cookie_header = ""
        self.fb_dtsg = None
        self.lsd = None
        self.jazoest = None
        self.user_agent = None
        self.http_client = None
        self.captured_doc_id = None
        self.captured_variables_template = None
        self.captured_form_fields = {}
        self.captured_raw_post_data = None
        if self.proxy:
            logger.info(f"🛰️ Worker assigned proxy: {self.proxy}")

    async def playwright_bootstrap(self, keyword: str) -> bool:
        logger.info(f"🌐 Playwright Bootstrap: '{keyword}'")

        url = f"https://www.facebook.com/ads/library/?active_status=active&ad_type=all&country=US&media_type=all&q={keyword}&search_type=keyword_unordered"

        captured_requests = []

        async def intercept_graphql(route):
            request = route.request
            if "api/graphql" in request.url and request.method == "POST":
                try:
                    post_data = request.post_data or ""
                    parsed = parse_qs(post_data)

                    doc_id = parsed.get("doc_id", [""])[0]
                    variables_str = parsed.get("variables", [""])[0]
                    fb_friendly = parsed.get("fb_api_req_friendly_name", [""])[0]

                    if doc_id and variables_str:
                        try:
                            variables = json.loads(variables_str)
                        except:
                            variables = {}

                        full_form = {k: v[0] if len(v) == 1 else v for k, v in parsed.items()}

                        captured_requests.append({
                            "friendly_name": fb_friendly,
                            "doc_id": doc_id,
                            "variables": variables,
                            "variables_raw": variables_str,
                            "full_form_body": full_form,
                            "raw_post_data": post_data,
                        })
                        logger.info(f"🛰️ CAPTURED GraphQL: {fb_friendly} doc_id={doc_id}")
                        logger.info(f"  Variables keys: {list(variables.keys())}")
                        logger.info(f"  Form field count: {len(full_form)}")
                except Exception as e:
                    logger.debug(f"Failed to parse GraphQL request: {e}")

            await route.continue_()

        try:
            async with async_playwright() as p:
                launch_args = {
                    "headless": True,
                    "args": ["--disable-blink-features=AutomationControlled"],
                }

                if self.proxy:
                    proxy_parts = self.proxy.replace("http://", "").split("@")
                    if len(proxy_parts) == 2:
                        auth, host = proxy_parts
                        user, pwd = auth.split(":")
                        launch_args["proxy"] = {
                            "server": f"http://{host}",
                            "username": user,
                            "password": pwd,
                        }

                browser = await p.chromium.launch(**launch_args)
                context = await browser.new_context(
                    viewport={"width": 1920, "height": 1080},
                    user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                )

                page = await context.new_page()

                await page.route("**/*", intercept_graphql)

                logger.info("Loading Ad Library page...")
                try:
                    await page.goto(url, wait_until="networkidle", timeout=90000)
                except Exception as nav_err:
                    logger.warning(f"⚠️ Page load slow, continuing anyway: {nav_err}")

                await asyncio.sleep(3)

                logger.info("📜 Scrolling page to trigger GraphQL requests...")
                await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                await asyncio.sleep(3)

                cookies = await context.cookies()
                self.cookies = {c["name"]: c["value"] for c in cookies}
                self.cookie_header = "; ".join(
                    [f"{c['name']}={c['value']}" for c in cookies]
                )
                logger.info(f"🍪 Got {len(cookies)} cookies")

                html = await page.content()

                self.fb_dtsg = (
                    self._extract_token(
                        html, r'"DTSGInitialData".*?"token":"([^"]+)"'
                    )
                    or self._extract_token(html, r'"dtsg":\{"token":"([^"]+)"')
                    or self._extract_token(
                        html, r'\{"name":"fb_dtsg","value":"([^"]+)"\}'
                    )
                )

                self.lsd = self._extract_token(
                    html, r'"LSD".*?"token":"([^"]+)"'
                ) or self._extract_token(
                    html, r'\{"name":"lsd","value":"([^"]+)"\}'
                )

                self.jazoest = self._extract_token(html, r'"jazoest":"(\d+)"')

                self.user_agent = await page.evaluate("navigator.userAgent")

                await browser.close()

                if captured_requests:
                    best = None
                    for req in captured_requests:
                        name = req["friendly_name"].lower()
                        if "adlibrary" in name and ("search" in name or "pagination" in name):
                            best = req
                            break
                    if not best:
                        for req in captured_requests:
                            if "adlibrary" in req["friendly_name"].lower():
                                best = req
                                break
                    if not best:
                        best = captured_requests[-1]

                    self.captured_doc_id = best["doc_id"]
                    self.captured_variables_template = best["variables"]
                    self.captured_form_fields = best["full_form_body"]
                    self.captured_raw_post_data = best["raw_post_data"]
                    logger.info(f"Using captured doc_id: {self.captured_doc_id}")
                    logger.info(f"Captured variable keys: {list(self.captured_variables_template.keys())}")
                    logger.info(f"Captured form fields: {list(self.captured_form_fields.keys())}")

                    OUTPUT_DIR.mkdir(exist_ok=True)
                    with open(OUTPUT_DIR / "captured_request.json", "w") as f:
                        json.dump({"doc_id": best["doc_id"], "variables": best["variables"], "form_fields": list(best["full_form_body"].keys()), "all_captured": [{"friendly_name": r["friendly_name"], "doc_id": r["doc_id"], "var_keys": list(r["variables"].keys())} for r in captured_requests]}, f, indent=2)
                    logger.info(f"Saved captured request details to out/captured_request.json")
                else:
                    logger.warning("No GraphQL requests captured! Will try with known doc_id.")

                if self.fb_dtsg and self.lsd:
                    logger.info(
                        f"✅ Bootstrap success! fb_dtsg={self.fb_dtsg[:20]}..., lsd={self.lsd[:10]}..."
                    )
                    logger.info(
                        f"⏳ Waiting {POST_BOOTSTRAP_DELAY}s before API calls..."
                    )
                    await asyncio.sleep(POST_BOOTSTRAP_DELAY)
                    return True
                else:
                    logger.warning(
                        f"Missing tokens: fb_dtsg={bool(self.fb_dtsg)}, lsd={bool(self.lsd)}"
                    )
                    debug_file = OUTPUT_DIR / "debug_bootstrap.html"
                    OUTPUT_DIR.mkdir(exist_ok=True)
                    with open(debug_file, "w") as f:
                        f.write(html[:50000])
                    logger.info(f"Saved bootstrap HTML to {debug_file}")
                    return False

        except Exception as e:
            logger.error(f"Playwright bootstrap error: {e}")
            return False

    def _extract_token(self, html: str, pattern: str) -> Optional[str]:
        match = re.search(pattern, html)
        return match.group(1) if match else None

    def _create_http_client(self) -> httpx.Client:
        headers = {
            **BASE_HEADERS,
            "User-Agent": self.user_agent
            or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Cookie": self.cookie_header,
        }

        proxy = self.proxy if self.proxy else None

        return httpx.Client(
            headers=headers,
            proxy=proxy,
            timeout=30.0,
            follow_redirects=True,
        )

    def _build_variables(self, keyword: str, cursor: Optional[str] = None, page_id: Optional[str] = None) -> Dict[str, Any]:
        variables = json.loads(json.dumps(self.captured_variables_template))
        
        if "cursor" in variables:
            variables["cursor"] = cursor if cursor else None
        if "forwardCursor" in variables:
            variables["forwardCursor"] = cursor if cursor else None
        if "backwardCursor" in variables:
            variables["backwardCursor"] = None
        if "first" in variables:
            variables["first"] = ADS_PER_PAGE
        if "queryString" in variables:
            variables["queryString"] = keyword if not page_id else ""
        if "excludedIDs" in variables:
            variables["excludedIDs"] = []
        
        if page_id:
            if "pageIDs" in variables:
                variables["pageIDs"] = [page_id]
            if "viewAllPageID" in variables:
                variables["viewAllPageID"] = page_id
            if "searchType" in variables:
                variables["searchType"] = "PAGE"
            if "queryString" in variables:
                variables["queryString"] = ""
        
        return variables

    def _build_form_data(self, variables: Dict[str, Any]) -> Dict[str, str]:
        if self.captured_raw_post_data:
            parsed = parse_qs(self.captured_raw_post_data, keep_blank_values=True)
            form_data = {}
            for k, v_list in parsed.items():
                form_data[k] = v_list[0] if len(v_list) == 1 else v_list[0]
            
            form_data["variables"] = json.dumps(variables)
            form_data["doc_id"] = self.captured_doc_id or form_data.get("doc_id", "25464068859919530")
            
            # Use original values for critical session/security fields if not provided
            if self.fb_dtsg:
                form_data["fb_dtsg"] = self.fb_dtsg
            if self.lsd:
                form_data["lsd"] = self.lsd
            if self.jazoest:
                form_data["jazoest"] = self.jazoest
            
            # Critical: doc_id must be exactly what we're sending variables for
            form_data["doc_id"] = self.captured_doc_id
            
            return form_data
        elif self.captured_form_fields:
            form_data = dict(self.captured_form_fields)
            form_data["fb_dtsg"] = self.fb_dtsg
            form_data["lsd"] = self.lsd
            form_data["doc_id"] = self.captured_doc_id or "25464068859919530"
            form_data["variables"] = json.dumps(variables)
            if self.jazoest:
                form_data["jazoest"] = self.jazoest
            return form_data
        else:
            form_data = {
                "fb_dtsg": self.fb_dtsg,
                "lsd": self.lsd,
                "fb_api_req_friendly_name": "AdLibrarySearchPaginationQuery",
                "doc_id": self.captured_doc_id or "25464068859919530",
                "variables": json.dumps(variables),
            }
            if self.jazoest:
                form_data["jazoest"] = self.jazoest
            return form_data

    def fetch_ads_page(
        self, keyword: str, cursor: Optional[str] = None, page_id: Optional[str] = None
    ) -> Dict[str, Any]:
        if not self.http_client:
            self.http_client = self._create_http_client()

        if self.captured_variables_template:
            variables = self._build_variables(keyword, cursor, page_id)
        else:
            variables = {
                "queryString": "" if page_id else keyword,
                "country": "US",
                "activeStatus": "ACTIVE",
                "adType": "ALL",
                "media_type": "ALL",
                "first": ADS_PER_PAGE,
                "forwardCursor": cursor or "",
            }
            if page_id:
                variables["viewAllPageID"] = page_id

        form_data = self._build_form_data(variables)

        headers = {
            "Content-Type": "application/x-www-form-urlencoded",
            "X-FB-Friendly-Name": form_data.get("fb_api_req_friendly_name", "AdLibrarySearchPaginationQuery"),
            "X-FB-LSD": self.lsd or "",
        }

        for attempt in range(MAX_RETRIES):
            try:
                time.sleep(RATE_LIMIT_DELAY)

                response = self.http_client.post(
                    GRAPHQL_URL, data=form_data, headers=headers
                )

                if response.status_code == 429:
                    wait = RETRY_DELAY * (2**attempt)
                    logger.warning(f"Rate limited, waiting {wait}s...")
                    time.sleep(wait)
                    continue

                if response.status_code >= 500:
                    wait = RETRY_DELAY * (2**attempt)
                    logger.warning(
                        f"Server error {response.status_code}, waiting {wait}s..."
                    )
                    time.sleep(wait)
                    continue

                if response.status_code == 403:
                    logger.warning(
                        "Got 403 - tokens may have expired, need re-bootstrap"
                    )
                    return {
                        "ads": [],
                        "next_cursor": None,
                        "error": "token_expired",
                    }

                if response.status_code != 200:
                    return {
                        "ads": [],
                        "next_cursor": None,
                        "error": f"HTTP {response.status_code}",
                    }

                try:
                    data = response.json()
                except Exception:
                    import gzip
                    import zlib

                    try:
                        content = gzip.decompress(response.content)
                        data = json.loads(content.decode("utf-8"))
                    except:
                        try:
                            content = zlib.decompress(
                                response.content, 16 + zlib.MAX_WBITS
                            )
                            data = json.loads(content.decode("utf-8"))
                        except:
                            data = json.loads(
                                response.content.decode("utf-8", errors="ignore")
                            )

                if "errors" in data:
                    errors = data["errors"]
                    is_rate_limit = any(
                        e.get("code") == 1675004 for e in errors
                    )
                    if is_rate_limit:
                        wait = RETRY_DELAY * (2**attempt)
                        logger.warning(
                            f"Rate limited (GraphQL), waiting {wait}s before retry..."
                        )
                        time.sleep(wait)
                        continue

                    logger.error(f"GraphQL errors: {json.dumps(errors[:2], indent=2)}")

                    if data.get("data"):
                        logger.info("Response has data despite errors, trying to parse...")
                    else:
                        OUTPUT_DIR.mkdir(exist_ok=True)
                        debug_file = OUTPUT_DIR / f"debug_graphql_error_{attempt}.json"
                        sent_form_keys = {k: (v[:80] + "..." if isinstance(v, str) and len(v) > 80 else v) for k, v in form_data.items() if k != "variables"}
                        with open(debug_file, "w") as f:
                            json.dump({"sent_variables": variables, "sent_form_fields_preview": sent_form_keys, "response": data}, f, indent=2)
                        logger.error(f"📋 Sent variable types: { {k: type(v).__name__ for k, v in variables.items()} }")
                        logger.info(f"Saved error debug to {debug_file}")
                        return {
                            "ads": [],
                            "next_cursor": None,
                            "error": "graphql_error",
                        }

                search_results = (
                    data.get("data", {})
                    .get("ad_library_main", {})
                    .get("search_results_connection", {})
                )

                if not search_results:
                    possible_paths = [
                        data.get("data", {}).get("ad_library_main", {}),
                        data.get("data", {}),
                    ]
                    for path_data in possible_paths:
                        if isinstance(path_data, dict):
                            for key, val in path_data.items():
                                if isinstance(val, dict) and "edges" in val:
                                    search_results = val
                                    logger.info(f"Found results at alternate path: {key}")
                                    break
                        if search_results:
                            break

                edges = search_results.get("edges", [])
                page_info = search_results.get("page_info", {})

                ads = []
                for edge in edges:
                    node = edge.get("node", {})
                    collated_results = node.get("collated_results", [])

                    if not collated_results:
                        ads.append(
                            {
                                "ad_archive_id": node.get("ad_archive_id"),
                                "page_name": node.get("page_name"),
                                "page_id": node.get("page_id"),
                                "start_date": node.get("start_date"),
                                "end_date": node.get("end_date"),
                                "is_active": node.get("is_active"),
                                "snapshot": node,
                            }
                        )
                    else:
                        for ad in collated_results:
                            ads.append(
                                {
                                    "ad_archive_id": ad.get("ad_archive_id"),
                                    "page_name": ad.get("page_name"),
                                    "page_id": ad.get("page_id"),
                                    "start_date": ad.get("start_date"),
                                    "end_date": ad.get("end_date"),
                                    "is_active": ad.get("is_active"),
                                    "snapshot": ad,
                                }
                            )

                next_cursor = page_info.get("end_cursor")
                has_next = page_info.get("has_next_page", False)

                logger.info(
                    f"📄 HTTP fetch: {len(ads)} ads, has_next={has_next}"
                )

                return {
                    "ads": ads,
                    "next_cursor": next_cursor if has_next else None,
                    "error": None,
                }

            except Exception as e:
                logger.error(f"HTTP fetch error: {e}")
                if attempt < MAX_RETRIES - 1:
                    time.sleep(RETRY_DELAY)
                    continue
                return {"ads": [], "next_cursor": None, "error": str(e)}

        return {"ads": [], "next_cursor": None, "error": "max_retries"}

    def _parse_ad_snapshot(self, ad: Dict[str, Any]) -> Dict[str, Any]:
        """Extracts key metrics from the messy snapshot into a clean format."""
        snapshot = ad.get("snapshot", {})
        # Sometimes the structure is double-nested
        if "snapshot" in snapshot and isinstance(snapshot["snapshot"], dict):
            inner = snapshot["snapshot"]
        else:
            inner = snapshot

        body_raw = inner.get("body")
        body_text = body_raw.get("text", "") if isinstance(body_raw, dict) else (body_raw if isinstance(body_raw, str) else "")
        
        images = []
        for img in (inner.get("images") or []):
            if not isinstance(img, dict):
                continue
            url = img.get("resized_image_url") or img.get("original_image_url")
            if url:
                images.append(url)
        
        videos = []
        for vid in (inner.get("videos") or []):
            if not isinstance(vid, dict):
                continue
            url = vid.get("video_hd_url") or vid.get("video_sd_url")
            if url:
                videos.append(url)

        link_desc = inner.get("link_description") or ""
        title = inner.get("title") or ""
        price_text = f"{link_desc} {title} {body_text}"
        price_match = re.search(r'([$€£¥]|Rs\.?|USD|EUR)\s?(\d+([.,]\d{1,2})?)', price_text)
        price = price_match.group(0) if price_match else None

        # Extract duplicate count (collation_count)
        collation_count = snapshot.get("collation_count", 1)

        # Helper to convert timestamp to readable date
        def _format_date(ts):
            if not ts: return None
            try:
                return datetime.fromtimestamp(ts).strftime('%Y-%m-%d')
            except:
                return str(ts)

        return {
            "ad_archive_id": ad.get("ad_archive_id"),
            "advertiser_name": ad.get("page_name"),
            "page_id": ad.get("page_id"),
            "start_date": _format_date(ad.get("start_date")),
            "is_active": ad.get("is_active"),
            "collation_count": collation_count,
            "cta_text": inner.get("cta_text"),
            "landing_page_url": inner.get("link_url"),
            "product_name": inner.get("title"),
            "description": inner.get("link_description"),
            "body_text": body_text,
            "image_urls": images,
            "video_urls": videos,
            "price": price,
            "page_like_count": inner.get("page_like_count"),
            "page_profile_picture_url": inner.get("page_profile_picture_url"),
            "publisher_platforms": snapshot.get("publisher_platform", []),
        }

    async def scrape(
        self, keyword: str, target_count: int = TARGET_ADS
    ) -> List[Dict]:
        logger.info(f"🚀 Hybrid scrape: '{keyword}' (target: {target_count})")

        if not await self.playwright_bootstrap(keyword):
            logger.error("❌ Bootstrap failed")
            return []

        all_ads = []
        self._partial_ads = all_ads
        seen_ad_ids = set()
        seen_page_ids = set()
        cursor = None
        page = 0
        scrape_start = time.time()
        MAX_SCRAPE_TIME = 1800

        while len(all_ads) < target_count:
            if time.time() - scrape_start > MAX_SCRAPE_TIME:
                logger.warning(f"⏰ [{keyword}] Hit 30min time limit with {len(all_ads)} ads")
                break

            page += 1
            logger.info(f"📖 [{keyword}] Keyword search page {page}...")

            result = await asyncio.to_thread(self.fetch_ads_page, keyword, cursor)

            if result.get("error") == "token_expired":
                logger.warning(f"🔄 [{keyword}] Re-bootstrapping...")
                if await self.playwright_bootstrap(keyword):
                    continue
                else:
                    break

            if result.get("error"):
                logger.error(f"❌ [{keyword}] Error: {result['error']}")
                break

            ads = result.get("ads", [])
            if not ads:
                logger.info(f"📭 [{keyword}] No more keyword results")
                break

            for ad in ads:
                ad_id = ad.get("ad_archive_id")
                if ad_id and ad_id not in seen_ad_ids:
                    try:
                        clean_ad = self._parse_ad_snapshot(ad)
                        all_ads.append(clean_ad)
                        seen_ad_ids.add(ad_id)
                    except Exception as e:
                        logger.warning(f"⚠️ [{keyword}] Failed to parse ad {ad_id}: {e}")
                        continue
                    
                    p_id = ad.get("page_id")
                    if p_id and str(p_id) != "0" and p_id not in seen_page_ids:
                        seen_page_ids.add(p_id)
                        
                        logger.info(f"🕵️ [{keyword}] Deep scraping advertiser {p_id}...")
                        deep_cursor = None
                        deep_page = 0
                        deep_new_total = 0
                        while deep_page < 3:
                            deep_page += 1
                            try:
                                deep_result = await asyncio.to_thread(
                                    self.fetch_ads_page, "", deep_cursor, p_id
                                )
                            except Exception as e:
                                logger.warning(f"⚠️ [{keyword}] Deep scrape error for {p_id}: {e}")
                                break
                            if deep_result.get("error"):
                                break
                            
                            deep_ads = deep_result.get("ads", [])
                            if not deep_ads:
                                break
                            
                            new_count = 0
                            for d_ad in deep_ads:
                                d_id = d_ad.get("ad_archive_id")
                                if d_id and d_id not in seen_ad_ids:
                                    try:
                                        all_ads.append(self._parse_ad_snapshot(d_ad))
                                        seen_ad_ids.add(d_id)
                                        new_count += 1
                                    except Exception as e:
                                        logger.warning(f"⚠️ [{keyword}] Failed to parse deep ad {d_id}: {e}")
                                        continue
                            
                            deep_new_total += new_count
                            deep_cursor = deep_result.get("next_cursor")
                            if not deep_cursor or len(all_ads) >= target_count:
                                break
                        
                        if deep_new_total > 0:
                            logger.info(f"  ✨ [{keyword}] +{deep_new_total} ads from advertiser {p_id}")

                if len(all_ads) >= target_count:
                    break

            elapsed = time.time() - scrape_start
            rate = len(all_ads) / elapsed if elapsed > 0 else 0
            logger.info(f"📊 [{keyword}] Total: {len(all_ads)} ads | {elapsed:.0f}s | {rate:.1f} ads/sec")
            
            cursor = result.get("next_cursor")
            if not cursor or len(all_ads) >= target_count:
                break

        elapsed = time.time() - scrape_start
        logger.info(f"🏁 [{keyword}] DONE! {len(all_ads)} ads in {elapsed:.0f}s")
        return all_ads[:target_count]

    def close(self):
        if self.http_client:
            self.http_client.close()


def _count_unique_advertisers(ads: list) -> int:
    page_ids = set()
    for ad in ads:
        pid = ad.get("page_id")
        if pid and str(pid) != "0":
            page_ids.add(str(pid))
    return len(page_ids)

async def run_test(
    keyword: str = "dropshipping",
    target: int = TARGET_ADS,
    proxy: Optional[str] = None,
):
    crawler = HybridFacebookCrawler(proxy=proxy)
    logger.info(f"🛰️ [{keyword}] Using proxy: {crawler.proxy}")

    start = time.time()
    try:
        ads = await crawler.scrape(keyword, target)
        elapsed = time.time() - start
        rate = len(ads) / elapsed if elapsed > 0 else 0
        logger.info(f"⏱️ [{keyword}] Done: {len(ads)} ads in {elapsed:.2f}s ({rate:.2f} ads/sec)")
        return ads

    except Exception as e:
        elapsed = time.time() - start
        logger.error(f"❌ [{keyword}] Worker crashed after {elapsed:.0f}s: {e}")
        partial = getattr(crawler, '_partial_ads', [])
        if partial:
            logger.info(f"🔄 [{keyword}] Recovered {len(partial)} partial ads before crash")
        return partial or []

    finally:
        crawler.close()

async def run_parallel_tasks(keywords: List[str], target_per_keyword: int, max_concurrent: int = 5):
    """
    Runs each keyword in its own worker with staggered launches.
    Each worker picks a fresh proxy from the list upon initialization.
    Workers launch 3 seconds apart to avoid all hitting Facebook simultaneously.
    """
    concurrency = min(len(keywords), max_concurrent)
    semaphore = asyncio.Semaphore(concurrency)
    
    logger.info(f"🚀 Launching {concurrency} workers for {len(keywords)} keywords (staggered 3s apart)")
    
    async def worker_task(kw, delay):
        if delay > 0:
            logger.info(f"⏳ Worker '{kw}' waiting {delay}s before launch...")
            await asyncio.sleep(delay)
        async with semaphore:
            logger.info(f"👷 Worker started for keyword: '{kw}'")
            return await run_test(keyword=kw, target=target_per_keyword)
    
    tasks = [worker_task(kw, i * 3) for i, kw in enumerate(keywords)]
    
    # Global map to store results from each worker for crash/interrupt recovery
    all_results_map = {kw: [] for kw in keywords}
    
    # Wrap worker to update the map
    async def worker_with_tracking(kw, delay):
        res = await worker_task(kw, delay)
        if isinstance(res, list):
            all_results_map[kw] = res
        return res

    tracking_tasks = [worker_with_tracking(kw, i * 3) for i, kw in enumerate(keywords)]
    
    try:
        results = await asyncio.gather(*tracking_tasks, return_exceptions=True)
    except (KeyboardInterrupt, asyncio.CancelledError):
        logger.warning("🛑 System interrupt! Finalizing captured data...")
    finally:
        total_ads = 0
        total_advertisers = 0
        all_ads_combined = []
        keyword_summaries = []
        
        for kw in keywords:
            # Check map first (for interrupts), then results if available
            result = all_results_map.get(kw, [])
            
            if result:
                advertisers = _count_unique_advertisers(result)
                total_ads += len(result)
                total_advertisers += advertisers
                all_ads_combined.extend(result)
                keyword_summaries.append({"keyword": kw, "status": "saved", "count": len(result), "unique_advertisers": advertisers})
            else:
                keyword_summaries.append({"keyword": kw, "status": "empty", "count": 0, "unique_advertisers": 0})

        OUTPUT_DIR.mkdir(exist_ok=True)
        output_file = OUTPUT_DIR / "hybrid_ads_100.json"
        with open(output_file, "w") as f:
            json.dump(
                {
                    "total_ads": total_ads,
                    "total_unique_advertisers": total_advertisers,
                    "keywords": keyword_summaries,
                    "ads": all_ads_combined,
                },
                f,
                indent=2,
            )

        print("\n" + "=" * 60)
        print("  FINAL RESULTS SUMMARY (CONSOLIDATED)")
        print("=" * 60)
        print(f"  {'Keyword':<20} {'Ads':>8} {'Advertisers':>14}")
        print("  " + "-" * 44)
        for s in keyword_summaries:
            print(f"  {s['keyword']:<20} {s['count']:>8} {s['unique_advertisers']:>14}")
        print("  " + "-" * 44)
        print(f"  {'TOTAL':<20} {total_ads:>8} {total_advertisers:>14}")
        print(f"\n  💾 Saved to: {output_file}")
        print("=" * 60 + "\n")
    
    return []

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Hybrid Facebook Crawler Test"
    )
    parser.add_argument(
        "--keywords", "-k", help="Comma-separated keywords (e.g. 'dropshipping,fitness')"
    )
    parser.add_argument(
        "--keyword", help="Single keyword (legacy support)"
    )
    parser.add_argument(
        "--target", "-t", type=int, default=50, help="Target ads per keyword"
    )
    parser.add_argument("--proxy", "-p", help="Manual proxy URL (overrides rotation)")
    parser.add_argument("--proxies", help="Path to proxies.txt file")
    parser.add_argument("--workers", "-w", type=int, default=5, help="Concurrent workers")

    args = parser.parse_args()
    
    # Set the global variable BEFORE any logic that uses it
    if args.proxies:
        PROXY_FILE_OVERRIDE = args.proxies
    
    keyword_list = []
    if args.keywords:
        keyword_list = [k.strip() for k in args.keywords.split(",")]
    elif args.keyword:
        keyword_list = [args.keyword]
    else:
        keyword_list = ["dropshipping"]

    print(
        f"""
=====================================================
  HYBRID FACEBOOK CRAWLER - MULTI-WORKER
  Keywords: {keyword_list}
  Workers: {args.workers}
  Target: {args.target} ads per keyword
=====================================================
"""
    )

    asyncio.run(run_parallel_tasks(keyword_list, args.target, args.workers))
