#!/usr/bin/env python3
"""
LANDING PAGE ENRICHMENT WORKER (STANDALONE for TensorDock)

Step 2 of the daily pipeline:
  1. Hybrid Crawler  → basic ad metadata (ad ID, URLs, images, CTA, etc.)
  2. THIS SCRIPT     → visits each landing page, extracts deep product metrics
  3. B2 Uploader     → uploads enriched data + media to Backblaze B2

DEPLOY TO TENSORDOCK:
  pip3 install playwright httpx boto3 botocore
  playwright install chromium
  playwright install-deps
  python3 landing_page_enricher.py
"""

import os
import sys
import json
import re
import math
import time
import asyncio
import logging
import argparse
from pathlib import Path
from datetime import datetime, date
from typing import Optional, Dict, Any, List, Tuple
from urllib.parse import urlparse

import httpx
from playwright.async_api import async_playwright

try:
    from ad_schema import normalize_ad, normalize_ads_batch
except ImportError:
    import importlib.util
    _spec = importlib.util.spec_from_file_location("ad_schema", Path(__file__).parent / "ad_schema.py")
    _mod = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(_mod)
    normalize_ad = _mod.normalize_ad
    normalize_ads_batch = _mod.normalize_ads_batch

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

OUTPUT_DIR = Path(__file__).parent / "out"
PAGE_TIMEOUT = 25000

# =========================================================
# 🛡️ PLATFORM DETECTION (Matches app/workers/platform_detector.py)
# =========================================================
PLATFORM_PATTERNS = {
    "shopify": [
        r"Shopify\.shop", r"cdn\.shopify\.com", r"shopify-section",
        r"shopifycdn\.com", r"monorail-edge\.shopifysvc\.com",
        r"ShopifyAnalytics", r"shopify-payment-button", r"shopify-digital-wallet"
    ],
    "wix": [
        r"_wix", r"static\.wixstatic\.com", r"wix\.com", r"X-Wix-",
        r"x-wix-request-id", r"x-wix-renderer-server"
    ],
    "woocommerce": [
        r"wp-content/plugins/woocommerce", r"woocommerce",
        r"class=[\"'].*woocommerce.*[\"']"
    ],
    "squarespace": [
        r"squarespace\.com", r"static1\.squarespace\.com",
        r"Squarespace\.SQUARESPACE_CONTEXT"
    ],
    "bigcommerce": [
        r"bigcommerce\.com", r"cdn[0-9]*\.bigcommerce\.com", r"x-bc-storefront-origin"
    ],
    "wordpress": [
        r"wp-content", r"wp-includes", r"wordpress"
    ],
    "magento": [
        r"Mage\.Cookies", r"/static/frontend/", r"var/magento", r"x-magento-cache-id"
    ],
    "prestashop": [
        r"prestashop", r"content_only=1"
    ],
    "webflow": [
        r"webflow\.com", r"assets\.website-files\.com"
    ],
}

def detect_platform(html: str) -> str:
    if not html: return "unknown"
    for platform, patterns in PLATFORM_PATTERNS.items():
        for pattern in patterns:
            if re.search(pattern, html, re.IGNORECASE):
                return platform
        # Check meta tags (Matches platform_detector.py)
        meta_patterns = {
            "shopify": ["shopify-digital-wallet"],
            "woocommerce": ["generator.*woocommerce"],
            "wordpress": ["generator.*wordpress"],
            "prestashop": ["generator.*prestashop"]
        }
        if platform in meta_patterns:
            for mp in meta_patterns[platform]:
                if re.search(f'<meta.*{mp}', html, re.IGNORECASE):
                    return platform
    return "custom"

# =========================================================
# 📦 SUPPLIER DETECTION (Matches app/workers/*_detector.py)
# =========================================================
def detect_suppliers(html: str) -> Dict[str, bool]:
    h_lower = html.lower() if html else ""
    is_cj = "cjdropshipping" in h_lower or bool(re.search(r'["\']sku["\']\s*:\s*["\']CJ[A-Z0-9]+["\']', html or "", re.IGNORECASE))
    is_dsers = "dsers" in h_lower if not is_cj else False
    is_printful = ("printful" in h_lower or "printiful" in h_lower) if not (is_cj or is_dsers) else False
    is_printify = "printify" in h_lower if not (is_cj or is_dsers or is_printful) else False
    return {
        "is_cj_dropshipping": is_cj,
        "is_dsers": is_dsers,
        "is_printful": is_printful,
        "is_printify": is_printify
    }

# =========================================================
# 🎯 PAGE TYPE DETECTION (Matches ProductPageDetectorV2 + AdvertorialDetector)
# =========================================================
SURVEY_PHRASES = [
    "take our quiz", "personalized plan", "start quiz", "calculate your",
    "step 1 of", "next question", "take the quiz", "start assessment", "start the quiz"
]
SURVEY_URL_KEYWORDS = ["quiz", "assessment", "onboarding", "flow", "funnel"]
EDITORIAL_DISCLOSURES = [
    "sponsored", "advertorial", "partner content", "paid post",
    "this is an advertisement", "brand story", "presented by"
]
AFFILIATE_PATTERNS = [
    r"awin1\.com", r"impact\.com", r"rakuten", r"shareasale\.com",
    r"clickbank\.net", r"go\.[^/]+/track"
]

def detect_page_type(html: str, url: str) -> str:
    if not html: return "product_page"
    html_lower = html.lower()
    url_lower = url.lower() if url else ""
    
    # 1. Survey Check (Pre-Guards)
    vis = re.sub(r'<script[^>]*>.*?</script>|<style[^>]*>.*?</style>|<[^>]+>', ' ', html, flags=re.DOTALL|re.IGNORECASE)
    vis_lower = vis.lower()
    if any(p in vis_lower for p in SURVEY_PHRASES) or any(k in url_lower for k in SURVEY_URL_KEYWORDS):
        return "survey_page"
    
    # 2. Structural Product Check (Matches ProductPageDetectorV2)
    # P1: Cart form patterns
    has_p1 = bool(re.search(r'action[^>]*="/cart/add"|<button[^>]*name="add"|class="single_add_to_cart_button"|wc-ajax=add_to_cart|data-product-id=', html_lower))
    # P4: Price-Cart proximity
    has_price = bool(re.search(r'([$€£¥]\s*\d+[.,]?\d*|\d+[.,]?\d*\s*[$€£¥])', html))
    has_cart_kw = any(kw in html_lower for kw in ["add to cart", "add to bag", "buy now", "purchase", "checkout"])
    has_p4 = has_price and has_cart_kw
    
    if has_p1 and has_p4:
        return "product_page"

    # 3. Advertorial Check (Matches AdvertorialDetector)
    # Check for disclosures
    has_disclosure = any(d in vis_lower for d in EDITORIAL_DISCLOSURES)
    # Check for article shell
    has_article = bool(re.search(r'<article[^>]*>', html_lower))
    word_count = len(vis.split())
    
    if has_disclosure or (has_article and word_count >= 600):
        return "advertorial"
        
    return "product_page"

# =========================================================
# 🏷️ PRODUCT NAME & PRICE (Enhanced Extraction)
# =========================================================
def extract_product_name(url: str, html: str) -> str:
    # 1. Try URL-based extraction (Matches url_product_extractor.py)
    try:
        parsed = urlparse(url)
        path = parsed.path
        product_patterns = [
            r'/products?/([^/?#]+)', r'/p/([^/?#]+)', r'/items?/([^/?#]+)',
            r'/shop/([^/?#]+)', r'/buy/([^/?#]+)'
        ]
        for pattern in product_patterns:
            match = re.search(pattern, path, re.IGNORECASE)
            if match:
                slug = match.group(1).replace('-', ' ').replace('_', ' ').title()
                if len(slug) > 3: return slug
    except: pass

    # 2. Fallback to Meta/Title (Matches landing_page_enricher logic)
    try:
        match = re.search(r'<meta[^>]*property="og:title"[^>]*content="([^"]+)"', html, re.IGNORECASE)
        if match: return match.group(1).strip()
        match = re.search(r'<title>(.*?)</title>', html, re.IGNORECASE)
        if match: return match.group(1).strip()
    except: pass
    
    return "Unknown Product"

# =========================================================
# 🧮 SCORING (Matches app/scoring/ad_scoring.py)
# =========================================================
def calculate_score(ad: Dict) -> Dict:
    visits = ad.get("monthly_visits", 0) or 0
    days = max(0, (date.today() - datetime.fromtimestamp(ad.get("start_date", time.time())).date()).days) if ad.get("start_date") else 0
    dups = max(0, (ad.get("collation_count", 1) or 1) - 1)
    
    s_visits = min(1.0, math.log1p(visits) / math.log1p(10_000_000))
    s_age = min(1.0, (min(days, 120) / 120) + (min(0.1, math.log1p(max(0, days - 120)) / math.log(246)) * 0.2 if days > 120 else 0))
    s_dups = 1.0 - math.exp(-(math.log(2)/5) * dups)
    
    total = round((s_dups * 0.45 + s_age * 0.35 + s_visits * 0.20) * 100)
    ad.update({"total_score": total, "stars": (5 if total >= 80 else 4 if total >= 60 else 3 if total >= 40 else 2 if total >= 20 else 1), "days_running": days})
    return ad

# =========================================================
# 🚀 ENRICHMENT LOGIC
# =========================================================
async def enrich_ad(context, ad: Dict, semaphore, stats: Dict):
    ad = normalize_ad(ad)
    url = ad.get("link_url")
    ad_id = ad.get("ad_archive_id", "Unknown")
    if not url or "facebook.com" in url:
        stats["skipped"] += 1
        logger.info(f"⏩ Skipping ad {ad_id}: No valid landing page URL")
        return calculate_score(ad)

    async with semaphore:
        page = None
        try:
            logger.info(f"🔍 [AD {ad_id}] Processing: {url}")
            page = await context.new_page()
            await page.route("**/*", lambda r: r.abort() if r.request.resource_type in ["image", "font", "media"] else r.continue_())
            
            start_time = time.time()
            await page.goto(url, wait_until="domcontentloaded", timeout=PAGE_TIMEOUT)
            load_time = time.time() - start_time
            
            await asyncio.sleep(1)
            
            html = await page.content()
            ad["product_name"] = extract_product_name(url, html)
            
            ad["product_price"] = await page.evaluate("""() => {
                const s = window.ShopifyAnalytics?.meta?.product;
                if (s && s.price) return (window.Shopify?.currency?.active || '$') + (s.price/100).toFixed(2);
                const m = document.querySelector('meta[property="og:price:amount"]');
                if (m && m.content && !isNaN(parseFloat(m.content))) return '$' + m.content;
                
                // Fallback: search for price in text
                const bodyText = document.body.innerText;
                const priceMatch = bodyText.match(/([$€£¥]\s*\d+[.,]?\d*|\d+[.,]?\d*\s*[$€£¥])/);
                return priceMatch ? priceMatch[0] : null;
            }""")
            
            ad["platform_type"] = detect_platform(html)
            ad["page_type"] = detect_page_type(html, url)
            ad.update(detect_suppliers(html))
            
            ad["enriched_at"] = datetime.utcnow().isoformat()
            stats["enriched"] += 1
            logger.info(f"✅ [AD {ad_id}] Success | Platform: {ad['platform_type']} | Page: {ad['page_type']} | Price: {ad['product_price']} | Time: {load_time:.2f}s")
            
        except Exception as e:
            stats["errors"] += 1
            error_msg = str(e)[:100]
            ad["enrichment_error"] = error_msg
            logger.error(f"❌ [AD {ad_id}] Error: {error_msg}")
        finally:
            if page: await page.close()
            
    return calculate_score(ad)

async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default=str(OUTPUT_DIR / "hybrid_ads_100.json"))
    parser.add_argument("--workers", type=int, default=10)
    args = parser.parse_args()

    input_path = Path(args.input)
    if not input_path.exists():
        return logger.error("Input not found")
    with open(input_path) as f:
        data = json.load(f)
    ads = data.get("ads", [])

    stats = {"enriched": 0, "errors": 0, "skipped": 0, "total": len(ads), "start": time.time()}
    logger.info(f"🚀 Starting enrichment for {len(ads)} ads using {args.workers} workers...")

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True, args=["--no-sandbox"])
        context = await browser.new_context(user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36")
        sem = asyncio.Semaphore(args.workers)
        enrichment_tasks = [enrich_ad(context, ad, sem, stats) for ad in ads]
        data["ads"] = await asyncio.gather(*enrichment_tasks)
        await browser.close()

    data["enrichment_date"] = datetime.utcnow().isoformat()
    data["enrichment_stats"] = {
        "enriched": stats["enriched"],
        "errors": stats["errors"],
        "skipped": stats["skipped"],
        "total": stats["total"],
        "elapsed_seconds": round(time.time() - stats["start"], 1),
    }

    with open(input_path, "w") as f:
        json.dump(data, f, indent=2)
    logger.info(f"Done! Enriched {stats['enriched']}/{stats['total']} ads. Overwrote {input_path}")
    logger.info(f"  Errors: {stats['errors']} | Skipped: {stats['skipped']} | Time: {time.time() - stats['start']:.1f}s")

if __name__ == "__main__":
    asyncio.run(main())
