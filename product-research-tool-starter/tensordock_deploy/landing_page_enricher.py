#!/usr/bin/env python3
"""
LANDING PAGE ENRICHMENT WORKER (STANDALONE for TensorDock)

Step 2 of the daily pipeline:
  1. Hybrid Crawler  → basic ad metadata (ad ID, URLs, images, CTA, etc.)
  2. THIS SCRIPT     → visits each landing page, extracts deep product metrics
  3. B2 Uploader     → uploads enriched data + media to Backblaze B2

WHAT THIS EXTRACTS:
  - Product name (multi-strategy: meta tags, H1, JSON-LD, Shopify JS, URL fallback)
  - Product price (meta tags, Shopify JS, DOM selectors, currency detection)
  - E-commerce platform (Shopify, WooCommerce, Wix, Squarespace, BigCommerce, etc.)
  - Page type detection (product page → survey/quiz → advertorial → default)
  - Supplier detection (CJ Dropshipping → DSers → Printful → Printify cascade)
  - Root domain extraction for traffic lookups
  - Ad scoring (duplicates 45%, age 35%, visits 20%)

DEPLOY TO TENSORDOCK:
  pip3 install playwright httpx
  playwright install chromium
  playwright install-deps
  python3 landing_page_enricher.py
  python3 landing_page_enricher.py --input out/hybrid_ads_100.json --workers 10
  python3 landing_page_enricher.py --skip-traffic   # skip DataForSEO API calls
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
from concurrent.futures import ThreadPoolExecutor

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

OUTPUT_DIR = Path(__file__).parent / "out"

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

PAGE_TIMEOUT = 20000


# =============================================
# PLATFORM DETECTION (9 platforms)
# =============================================
PLATFORM_PATTERNS = {
    "shopify": [
        r"Shopify\.shop", r"cdn\.shopify\.com", r"shopify-section",
        r"shopifycdn\.com", r"monorail-edge\.shopifysvc\.com",
        r"ShopifyAnalytics", r"shopify-payment-button",
    ],
    "woocommerce": [
        r"wp-content/plugins/woocommerce", r"woocommerce",
        r'class=["\'].*woocommerce.*["\']',
    ],
    "wix": [
        r"_wix", r"static\.wixstatic\.com", r"wix\.com", r"X-Wix-",
    ],
    "squarespace": [
        r"squarespace\.com", r"static1\.squarespace\.com",
        r"Squarespace\.SQUARESPACE_CONTEXT",
    ],
    "bigcommerce": [
        r"bigcommerce\.com", r"cdn[0-9]*\.bigcommerce\.com",
    ],
    "wordpress": [
        r"wp-content", r"wp-includes",
    ],
    "magento": [
        r"Mage\.Cookies", r"/static/frontend/", r"var/magento",
    ],
    "prestashop": [
        r"prestashop",
    ],
    "webflow": [
        r"webflow\.com", r"assets\.website-files\.com",
    ],
}


def detect_platform_from_html(html: str) -> str:
    if not html:
        return "unknown"
    for platform, patterns in PLATFORM_PATTERNS.items():
        for pattern in patterns:
            if re.search(pattern, html, re.IGNORECASE):
                return platform
    return "custom"


# =============================================
# SUPPLIER DETECTION (cascading funnel)
# =============================================
def detect_cj_dropshipping(html: str) -> bool:
    if not html or len(html) < 100:
        return False
    html_lower = html.lower()
    if "cjdropshipping" in html_lower:
        return True
    if re.search(r'["\']sku["\']\s*:\s*["\']CJ[A-Z0-9]+["\']', html, re.IGNORECASE):
        return True
    return False


def detect_dsers(html: str) -> bool:
    if not html or len(html) < 20:
        return False
    return "dsers" in html.lower()


def detect_printful(html: str) -> bool:
    if not html or len(html) < 20:
        return False
    html_lower = html.lower()
    return "printful" in html_lower or "printiful" in html_lower


def detect_printify(html: str) -> bool:
    if not html or len(html) < 20:
        return False
    return "printify" in html.lower()


def detect_suppliers(html: str) -> Dict[str, bool]:
    is_cj = detect_cj_dropshipping(html)
    is_dsers = detect_dsers(html) if not is_cj else False
    is_printful = detect_printful(html) if not is_cj and not is_dsers else False
    is_printify = detect_printify(html) if not is_cj and not is_dsers and not is_printful else False
    return {
        "is_cj_dropshipping": is_cj,
        "is_dsers": is_dsers,
        "is_printful": is_printful,
        "is_printify": is_printify,
    }


# =============================================
# PAGE TYPE DETECTION (4-layer cascade)
# =============================================
SURVEY_PHRASES = [
    "take our quiz", "personalized plan", "start quiz", "calculate your",
    "step 1 of", "next question", "take the quiz", "start assessment", "start the quiz",
]
SURVEY_URL_KEYWORDS = ["quiz", "assessment", "onboarding", "flow", "funnel"]

ADVERTORIAL_DISCLOSURES = [
    "sponsored", "advertorial", "partner content", "paid post",
    "this is an advertisement", "brand story", "presented by",
]

AFFILIATE_PATTERNS = [
    r"awin1\.com", r"impact\.com", r"rakuten", r"shareasale\.com",
    r"clickbank\.net", r"go\.[^/]+/track",
]


def detect_page_type(html: str, url: str) -> str:
    if not html:
        return "product_page"

    html_lower = html.lower()

    visible_text = re.sub(r'<script[^>]*>.*?</script>', '', html, flags=re.DOTALL | re.IGNORECASE)
    visible_text = re.sub(r'<style[^>]*>.*?</style>', '', visible_text, flags=re.DOTALL | re.IGNORECASE)
    visible_text = re.sub(r'<[^>]+>', ' ', visible_text)
    visible_lower = visible_text.lower()

    for phrase in SURVEY_PHRASES:
        if phrase in visible_lower:
            return "survey_page"

    url_lower = url.lower() if url else ""
    for keyword in SURVEY_URL_KEYWORDS:
        if keyword in url_lower:
            return "survey_page"

    has_cart = bool(
        re.search(r'action[^>]*="/cart/add"', html_lower)
        or re.search(r'<button[^>]*name="add"', html_lower)
        or re.search(r'class="single_add_to_cart_button"', html_lower)
        or re.search(r'wc-ajax=add_to_cart', html_lower)
        or re.search(r'data-product-id=', html_lower)
    )

    has_price = bool(re.search(r'([$€£¥]\s*\d+[.,]?\d*|\d+[.,]?\d*\s*[$€£¥])', html))
    purchase_keywords = [
        "add to cart", "buy now", "add to bag", "checkout", "pay now",
        "shop now", "add to basket", "order now", "get it now",
    ]
    has_purchase = any(kw in html_lower for kw in purchase_keywords)

    if has_cart or (has_price and has_purchase):
        return "product_page"

    disclosure_count = sum(1 for d in ADVERTORIAL_DISCLOSURES if d in visible_lower)
    affiliate_count = sum(1 for p in AFFILIATE_PATTERNS if re.search(p, html_lower))
    has_article = bool(re.search(r'<article[^>]*>', html_lower))
    word_count = len(visible_text.split())

    if disclosure_count >= 1 or (affiliate_count >= 2 and has_article):
        return "advertorial"
    if has_article and word_count >= 600 and not has_purchase:
        return "likely_advertorial"

    return "product_page"


# =============================================
# PRODUCT NAME EXTRACTION (from HTML)
# =============================================
NAME_CLEANUP_PATTERNS = [
    (r'\s*[|–—-]\s*Official Site.*$', ''),
    (r'\s*[|–—-]\s*Buy Now.*$', ''),
    (r'\s*[|–—-]\s*Shop.*$', ''),
    (r'\s*[|–—-]\s*Free Shipping.*$', ''),
    (r'\s*[|–—-]\s*\d+%\s*OFF.*$', ''),
    (r'\s*[|–—-]\s*Sale.*$', ''),
    (r'\s*[|–—-]\s*[A-Z][a-z]+\s*$', ''),
    (r'^\s*Buy\s+', ''),
    (r'^\s*Shop\s+', ''),
]

INVALID_PAGE_INDICATORS = [
    "login", "log in", "sign in", "sign up", "error", "404", "403",
    "page not found", "access denied", "unavailable", "suspended",
    "verify", "captcha", "blocked", "restricted",
]


def cleanup_product_name(name: str) -> str:
    if not name:
        return ""
    cleaned = name
    for pattern, replacement in NAME_CLEANUP_PATTERNS:
        cleaned = re.sub(pattern, replacement, cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'\s+', ' ', cleaned).strip()
    cleaned = re.sub(r'[^\w\s\-&\'\".,()]+', '', cleaned)
    return cleaned


def extract_product_name_from_url(url: str) -> Optional[str]:
    if not url:
        return None
    try:
        parsed = urlparse(url)
        path = parsed.path
        product_patterns = [
            r'/products?/([^/?#]+)',
            r'/p/([^/?#]+)',
            r'/items?/([^/?#]+)',
            r'/shop/([^/?#]+)',
            r'/buy/([^/?#]+)',
        ]
        for pattern in product_patterns:
            match = re.search(pattern, path, re.IGNORECASE)
            if match:
                slug = match.group(1)
                name = slug.replace('-', ' ').replace('_', ' ')
                name = re.sub(r'\.(html?|php|aspx?)$', '', name, flags=re.IGNORECASE)
                name = re.sub(r'\s+', ' ', name).strip()
                if len(name) > 3:
                    return name.title()

        domain = parsed.netloc.replace('www.', '')
        brand = domain.split('.')[0].title()
        return f"{brand} Product"
    except:
        return None


# =============================================
# PRICE EXTRACTION (from HTML)
# =============================================
def extract_price_from_html(html: str) -> Optional[str]:
    if not html:
        return None

    og_price = re.search(
        r'<meta[^>]*property=["\']og:price:amount["\'][^>]*content=["\']([^"\']+)["\']',
        html, re.IGNORECASE
    )
    if not og_price:
        og_price = re.search(
            r'<meta[^>]*content=["\']([^"\']+)["\'][^>]*property=["\']og:price:amount["\']',
            html, re.IGNORECASE
        )
    if og_price:
        amount = og_price.group(1)
        currency_meta = re.search(
            r'<meta[^>]*property=["\']og:price:currency["\'][^>]*content=["\']([^"\']+)["\']',
            html, re.IGNORECASE
        )
        symbol = "$"
        if currency_meta:
            currency_map = {"USD": "$", "EUR": "€", "GBP": "£", "CAD": "$", "AUD": "$", "JPY": "¥"}
            symbol = currency_map.get(currency_meta.group(1).upper(), "$")
        return f"{symbol}{amount}"

    jsonld_matches = re.findall(
        r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>',
        html, re.DOTALL | re.IGNORECASE
    )
    for match in jsonld_matches:
        try:
            data = json.loads(match)
            if isinstance(data, dict):
                if data.get('@type') == 'Product':
                    offers = data.get('offers', {})
                    price = offers.get('price') if isinstance(offers, dict) else None
                    if price:
                        return f"${price}"
                if '@graph' in data:
                    for item in data['@graph']:
                        if isinstance(item, dict) and item.get('@type') == 'Product':
                            offers = item.get('offers', {})
                            price = offers.get('price') if isinstance(offers, dict) else None
                            if price:
                                return f"${price}"
        except:
            continue

    shopify_price = re.search(
        r'Shopify\.money_format.*?(\d+\.\d{2})',
        html
    )
    if shopify_price:
        return f"${shopify_price.group(1)}"

    price_patterns = [
        r'data-price=["\'](\d+)["\']',
        r'class=["\'][^"\']*[Pp]rice[^"\']*["\'][^>]*>[\s\S]*?([$€£¥]\s*[\d,.]+)',
    ]
    for pattern in price_patterns:
        match = re.search(pattern, html)
        if match:
            val = match.group(1)
            if val.isdigit() and int(val) > 100:
                return f"${int(val) / 100:.2f}"
            elif '$' in val or '€' in val or '£' in val:
                return val

    return None


# =============================================
# ROOT DOMAIN EXTRACTION
# =============================================
def extract_root_domain(url: str) -> Optional[str]:
    if not url:
        return None
    try:
        parsed = urlparse(url)
        domain = parsed.netloc.lower()
        domain = domain.replace('www.', '')
        return domain.split('/')[0] if domain else None
    except:
        return None


# =============================================
# AD SCORING (same weights as original)
# =============================================
V95 = 10_000_000
AGE_PLATEAU = 120
DUPS_HALF = 5


def visits_score(monthly_visits: int) -> float:
    if not monthly_visits or monthly_visits <= 0:
        return 0.0
    return min(1.0, math.log1p(monthly_visits) / math.log1p(V95))


def age_score(days: int) -> float:
    if not days or days <= 0:
        return 0.0
    a = min(days, AGE_PLATEAU) / AGE_PLATEAU
    bonus = 0.0
    if days > AGE_PLATEAU:
        bonus = min(0.1, math.log1p(max(0, days - AGE_PLATEAU)) / math.log(1 + 365 - AGE_PLATEAU)) * 0.2
    return min(1.0, a + bonus)


def dup_score(dups: int) -> float:
    if not dups or dups < 0:
        return 0.0
    k = math.log(2) / DUPS_HALF
    return 1.0 - math.exp(-k * max(0, dups))


def calculate_ad_score(monthly_visits: int, ad_age_days: int, duplicate_count: int) -> int:
    s = (
        dup_score(duplicate_count) * 0.45
        + age_score(ad_age_days) * 0.35
        + visits_score(monthly_visits) * 0.20
    )
    return round(s * 100)


def stars_from_score(score: int) -> int:
    if score >= 80:
        return 5
    elif score >= 60:
        return 4
    elif score >= 40:
        return 3
    elif score >= 20:
        return 2
    else:
        return 1


def score_ad(ad: Dict[str, Any]) -> Dict[str, Any]:
    monthly_visits = ad.get("monthly_visits") or 0
    days_running = ad.get("days_running") or 0
    creative_variant_count = ad.get("collation_count") or 1
    duplicate_count = max(0, creative_variant_count - 1)
    total_score = calculate_ad_score(monthly_visits, days_running, duplicate_count)
    ad["total_score"] = total_score
    ad["stars"] = stars_from_score(total_score)
    return ad


# =============================================
# DAYS RUNNING CALCULATION
# =============================================
def calculate_days_running(start_date_val) -> int:
    if not start_date_val:
        return 0
    try:
        if isinstance(start_date_val, (int, float)):
            start = datetime.fromtimestamp(start_date_val).date()
        elif isinstance(start_date_val, str):
            start = datetime.fromisoformat(start_date_val).date()
        else:
            return 0
        return max(0, (date.today() - start).days)
    except:
        return 0


# =============================================
# PLAYWRIGHT-BASED ENRICHMENT
# =============================================
async def enrich_single_ad_playwright(context, ad: Dict[str, Any], semaphore, proxy_list: List[str], stats: Dict) -> Dict[str, Any]:
    url = ad.get("link_url")
    ad_id = ad.get("ad_archive_id", "unknown")

    ad["days_running"] = calculate_days_running(ad.get("start_date"))
    ad["root_domain"] = extract_root_domain(url or "")

    if not url or "facebook.com" in (url or ""):
        ad["enrichment_status"] = "skipped_no_url"
        ad = score_ad(ad)
        stats["skipped"] += 1
        return ad

    async with semaphore:
        page = None
        try:
            page = await context.new_page()

            await page.route("**/*", lambda route: (
                route.abort() if route.request.resource_type in ["image", "font", "media", "stylesheet"]
                else route.continue_()
            ))

            await page.goto(url, wait_until="domcontentloaded", timeout=PAGE_TIMEOUT)
            await page.wait_for_timeout(1000)

            html = await page.content()

            product_name = None
            try:
                product_name = await page.evaluate("""() => {
                    const ogTitle = document.querySelector('meta[property="og:title"]');
                    if (ogTitle) return ogTitle.getAttribute('content');
                    const twitterTitle = document.querySelector('meta[property="twitter:title"]');
                    if (twitterTitle) return twitterTitle.getAttribute('content');
                    const h1 = document.querySelector('h1');
                    if (h1 && h1.textContent.trim().length > 2) return h1.textContent.trim();
                    if (window.ShopifyAnalytics?.meta?.product?.title) return window.ShopifyAnalytics.meta.product.title;
                    const jsonLD = document.querySelector('script[type="application/ld+json"]');
                    if (jsonLD) {
                        try {
                            const data = JSON.parse(jsonLD.textContent);
                            if (data.name) return data.name;
                            if (data['@graph']) {
                                const product = data['@graph'].find(item => item['@type'] === 'Product');
                                if (product?.name) return product.name;
                            }
                        } catch(e) {}
                    }
                    return null;
                }""")
            except:
                pass

            if product_name and len(product_name) > 2 and len(product_name) < 200:
                cleaned = cleanup_product_name(product_name)
                name_lower = cleaned.lower()
                is_invalid = any(ind in name_lower for ind in INVALID_PAGE_INDICATORS) and len(cleaned.split()) <= 4
                ad["product_name"] = cleaned if not is_invalid else extract_product_name_from_url(url)
            else:
                ad["product_name"] = extract_product_name_from_url(url)

            price_from_js = None
            try:
                price_from_js = await page.evaluate("""() => {
                    if (window.ShopifyAnalytics?.meta?.product?.price) {
                        const currency = window.Shopify?.currency?.active || 'USD';
                        const symbols = {USD: '$', EUR: '€', GBP: '£', CAD: '$', AUD: '$', JPY: '¥'};
                        const symbol = symbols[currency] || '$';
                        return symbol + (window.ShopifyAnalytics.meta.product.price / 100).toFixed(2);
                    }
                    const jsonLD = document.querySelector('script[type="application/ld+json"]');
                    if (jsonLD) {
                        try {
                            const data = JSON.parse(jsonLD.textContent);
                            if (data.offers?.price) return '$' + data.offers.price;
                            if (data['@graph']) {
                                const product = data['@graph'].find(item => item['@type'] === 'Product');
                                if (product?.offers?.price) return '$' + product.offers.price;
                            }
                        } catch(e) {}
                    }
                    return null;
                }""")
            except:
                pass

            if price_from_js:
                ad["product_price"] = price_from_js
            else:
                html_price = extract_price_from_html(html)
                if html_price:
                    ad["product_price"] = html_price

            ad["platform_type"] = detect_platform_from_html(html)
            ad["page_type"] = detect_page_type(html, url)

            suppliers = detect_suppliers(html)
            ad.update(suppliers)

            ad["enrichment_status"] = "success"
            stats["enriched"] += 1

        except Exception as e:
            ad["product_name"] = ad.get("product_name") or extract_product_name_from_url(url)
            ad["enrichment_status"] = f"error: {str(e)[:80]}"
            stats["errors"] += 1

        finally:
            if page:
                try:
                    await page.close()
                except:
                    pass

    ad = score_ad(ad)

    processed = stats["enriched"] + stats["errors"] + stats["skipped"]
    if processed % 50 == 0 and processed > 0:
        elapsed = time.time() - stats["start_time"]
        rate = processed / elapsed if elapsed > 0 else 0
        logger.info(
            f"Progress: {processed}/{stats['total']} | "
            f"enriched={stats['enriched']} errors={stats['errors']} skipped={stats['skipped']} | "
            f"{rate:.1f} ads/sec"
        )

    return ad


async def run_enrichment(input_file: str, max_workers: int = 10, skip_traffic: bool = True):
    input_path = Path(input_file)
    if not input_path.exists():
        logger.error(f"Input file not found: {input_path}")
        sys.exit(1)

    logger.info(f"Loading {input_path}...")
    with open(input_path, "r") as f:
        data = json.load(f)

    ads = data.get("ads", [])
    logger.info(f"Found {len(ads)} ads to enrich")

    if not ads:
        logger.warning("No ads found in input file")
        return

    proxy_list = EMBEDDED_PROXIES.copy()
    proxy_file = Path(__file__).parent / "proxies.txt"
    if proxy_file.exists():
        with open(proxy_file) as f:
            loaded = [line.strip() for line in f if line.strip()]
            if loaded:
                proxy_list = loaded
                logger.info(f"Loaded {len(proxy_list)} proxies from proxies.txt")

    proxy_config = None
    if proxy_list:
        proxy_url = proxy_list[0]
        proxy_parts = proxy_url.replace("http://", "").split("@")
        if len(proxy_parts) == 2:
            auth, host = proxy_parts
            user, pwd = auth.split(":")
            proxy_config = {
                "server": f"http://{host}",
                "username": user,
                "password": pwd,
            }
            logger.info(f"Using proxy: {host}")

    stats = {
        "enriched": 0,
        "errors": 0,
        "skipped": 0,
        "total": len(ads),
        "start_time": time.time(),
    }

    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        launch_args = {
            "headless": True,
            "args": ["--disable-blink-features=AutomationControlled", "--no-sandbox"],
        }
        if proxy_config:
            launch_args["proxy"] = proxy_config

        browser = await p.chromium.launch(**launch_args)
        context = await browser.new_context(
            viewport={"width": 1920, "height": 1080},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        )

        semaphore = asyncio.Semaphore(max_workers)

        tasks = []
        for ad in ads:
            task = enrich_single_ad_playwright(context, ad, semaphore, proxy_list, stats)
            tasks.append(task)

        enriched_ads = await asyncio.gather(*tasks, return_exceptions=True)

        for i, result in enumerate(enriched_ads):
            if isinstance(result, Exception):
                logger.error(f"Task exception for ad #{i}: {result}")
                ads[i]["enrichment_status"] = f"task_exception: {str(result)[:80]}"
                ads[i] = score_ad(ads[i])
            else:
                ads[i] = result

        await browser.close()

    data["ads"] = ads
    data["enrichment_date"] = datetime.utcnow().isoformat()
    data["enrichment_stats"] = {
        "total": stats["total"],
        "enriched": stats["enriched"],
        "errors": stats["errors"],
        "skipped": stats["skipped"],
        "elapsed_seconds": round(time.time() - stats["start_time"], 1),
    }

    output_path = input_path.parent / input_path.name.replace(".json", "_enriched.json")
    with open(output_path, "w") as f:
        json.dump(data, f, indent=2)

    elapsed = time.time() - stats["start_time"]

    print("\n" + "=" * 60)
    print("  LANDING PAGE ENRICHMENT COMPLETE")
    print("=" * 60)
    print(f"  Total ads:        {stats['total']}")
    print(f"  Enriched:         {stats['enriched']}")
    print(f"  Errors:           {stats['errors']}")
    print(f"  Skipped:          {stats['skipped']}")
    print(f"  Time elapsed:     {elapsed:.0f}s")
    print(f"  Rate:             {stats['total'] / elapsed:.1f} ads/sec")
    print(f"  Output saved to:  {output_path}")
    print("=" * 60)

    platform_counts = {}
    page_type_counts = {}
    supplier_counts = {"cj": 0, "dsers": 0, "printful": 0, "printify": 0}
    prices_found = 0

    for ad in ads:
        pt = ad.get("platform_type", "unknown")
        platform_counts[pt] = platform_counts.get(pt, 0) + 1
        pgt = ad.get("page_type", "unknown")
        page_type_counts[pgt] = page_type_counts.get(pgt, 0) + 1
        if ad.get("product_price"):
            prices_found += 1
        if ad.get("is_cj_dropshipping"):
            supplier_counts["cj"] += 1
        if ad.get("is_dsers"):
            supplier_counts["dsers"] += 1
        if ad.get("is_printful"):
            supplier_counts["printful"] += 1
        if ad.get("is_printify"):
            supplier_counts["printify"] += 1

    print("\n  BREAKDOWN:")
    print(f"  Prices found:     {prices_found}/{stats['total']}")
    print(f"  Platforms:        {dict(sorted(platform_counts.items(), key=lambda x: -x[1]))}")
    print(f"  Page types:       {dict(sorted(page_type_counts.items(), key=lambda x: -x[1]))}")
    print(f"  Suppliers:        {supplier_counts}")
    print("=" * 60 + "\n")

    return str(output_path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Landing Page Enrichment Worker")
    parser.add_argument(
        "--input", "-i",
        default=str(OUTPUT_DIR / "hybrid_ads_100.json"),
        help="Path to the JSON file from the hybrid crawler",
    )
    parser.add_argument(
        "--workers", "-w",
        type=int,
        default=10,
        help="Concurrent browser tabs for enrichment (default: 10)",
    )
    parser.add_argument(
        "--skip-traffic",
        action="store_true",
        default=True,
        help="Skip DataForSEO/SpyFu traffic API calls (default: on)",
    )

    args = parser.parse_args()
    asyncio.run(run_enrichment(args.input, args.workers, args.skip_traffic))
