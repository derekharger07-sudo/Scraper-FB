import asyncio
import json
import random
import re
import hashlib
from datetime import datetime, date
from typing import Dict, Any, List, Optional
from dateutil import parser as date_parser
from urllib.parse import urlparse  # 🆕 for domain extraction
from playwright.async_api import async_playwright, Page
from app.db.repo import save_ads
from app.scoring.ad_scoring import score_ad
from app.config import CHROMIUM_BIN, SEARCH_QUERIES, COUNTRIES
from app.db import Session, engine
from app.db.models import AdCreative
from sqlmodel import select, func
from app.workers.spyfu_api import get_seo_clicks  # SpyFu for traffic estimation
from app.workers.traffic_estimator import estimate_monthly_visits, get_tier_from_visits
from app.workers.platform_detector import detect_platform_from_html_only
import requests

# ---------- settings ----------
MAX_TEST_ADS = 10000  # High limit - scrape until no more ads found

# ---------- redirect resolver ----------
def resolve_final_domain(url: str, timeout: int = 5) -> str:
    """
    Follow redirects to get the final destination domain.
    Returns the final domain without 'www.' prefix.
    Falls back to original domain if redirect fails.
    """
    try:
        # Extract original domain as fallback
        from urllib.parse import urlparse
        original_domain = urlparse(url).netloc.replace("www.", "")
        
        # Follow redirects with HEAD request (faster than GET)
        response = requests.head(url, allow_redirects=True, timeout=timeout)
        final_url = response.url
        final_domain = urlparse(final_url).netloc.replace("www.", "")
        
        return final_domain if final_domain else original_domain
    except Exception as e:
        # If redirect fails, return original domain
        from urllib.parse import urlparse
        return urlparse(url).netloc.replace("www.", "")

# ---------- creative hash ----------
def normalize_media_url(url: str) -> str:
    """Normalize video/image URLs by removing tracking parameters."""
    if not url:
        return ""
    base = url.split('?')[0] if '?' in url else url
    return base

def creative_fingerprint(ad: Dict[str, Any]) -> Optional[str]:
    """Generate a stable hash for a creative using its video/image/caption content."""
    video_url = normalize_media_url(ad.get("video_url") or "")
    image_url = normalize_media_url(ad.get("image_url") or "")
    key = (
        video_url +
        image_url +
        (ad.get("caption") or "")
    ).strip()
    if not key:
        return None
    return hashlib.md5(key.encode("utf-8")).hexdigest()

# ---------- date parsing ----------
def parse_ad_start_date(date_str: str) -> tuple[Optional[date], int]:
    """Parse 'Started running on [date]' and return (date object, days_running)."""
    if not date_str:
        return None, 0
    try:
        start_date = date_parser.parse(date_str).date()
        days_running = (date.today() - start_date).days
        return start_date, days_running  # Return date object, not ISO string
    except:
        return None, 0

# ---------- helpers ----------
async def click_if_visible(page: Page, selector: str) -> bool:
    """Click an element if it is visible."""
    try:
        el = page.locator(selector).first
        if await el.is_visible(timeout=1000):
            await el.click()
            return True
    except:
        pass
    return False

async def accept_cookies_if_present(page: Page):
    """Accept cookies if a cookie consent button is present."""
    texts = [
        "Allow all cookies", "Accept all", "Accept All",
        "Only Allow Essential", "Allow essential and optional cookies"
    ]
    for t in texts:
        try:
            btn = page.get_by_role("button", name=re.compile(t, re.I))
            if await btn.is_visible(timeout=1000):
                await btn.click()
                await page.wait_for_timeout(1200)
                break
        except:
            pass

async def ensure_all_ads_tab(page: Page):
    """Ensure the 'All ads' tab is selected."""
    try:
        chip = page.get_by_role("button", name=re.compile(r"\bAll ads\b", re.I))
        if await chip.is_visible(timeout=2000):
            await chip.click()
            await page.wait_for_timeout(1200)
    except:
        pass

async def smart_scroll(page: Page):
    """Scroll the page to load more content."""
    js = """
    () => {
      const main = document.querySelector('div[role="main"]');
      if (main) { main.scrollBy(0, main.clientHeight * 0.9); }
      window.scrollBy(0, Math.floor(window.innerHeight * 0.9));
    }
    """
    await page.evaluate(js)

async def click_all_see_more(page: Page) -> int:
    """Click all 'See More Ads' or 'See more' buttons and return the count of clicks."""
    clicked = 0
    try:
        buttons = page.locator("div[role='button']:has-text('See More Ads')")
        count = await buttons.count()
        for i in range(count):
            try:
                btn = buttons.nth(i)
                if await btn.is_visible():
                    await btn.click()
                    clicked += 1
                    await page.wait_for_timeout(1200)
            except:
                pass

        more = page.locator("div[role='button']:has-text('See more')")
        mcount = await more.count()
        for i in range(mcount):
            try:
                btn = more.nth(i)
                if await btn.is_visible():
                    await btn.click()
                    clicked += 1
                    await page.wait_for_timeout(1200)
            except:
                pass
    except:
        pass
    return clicked

# ---------- product name and price extraction ----------
async def extract_product_name_from_url(page: Page, url: str) -> tuple[Optional[str], Optional[str], Optional[str], Optional[str]]:
    """Extract product name, HTML, price, and page type from a given URL.
    
    Returns:
        Tuple of (product_name, html_content, product_price, page_type)
    """
    if not url or "facebook.com" in url:
        return None, None, None, None

    new_page = None
    try:
        new_page = await page.context.new_page()
        
        # Block heavy resources to speed up loading
        async def block_resources(route):
            if route.request.resource_type in ["image", "font", "media", "stylesheet"]:
                await route.abort()
            else:
                await route.continue_()
        
        await new_page.route("**/*", block_resources)
        
        # Get timeout from environment or default to 20s
        import os
        page_timeout = int(os.getenv("PAGE_TIMEOUT", "20000"))
        
        # Retry logic: 2 attempts with 1s delay
        last_error = None
        for attempt in range(2):
            try:
                await new_page.goto(url, wait_until="domcontentloaded", timeout=page_timeout)
                break  # Success, exit retry loop
            except Exception as e:
                last_error = e
                if attempt == 0:  # First attempt failed, retry
                    print(f"⚠️ Attempt {attempt + 1} failed, retrying in 1s...")
                    await new_page.wait_for_timeout(1000)
                else:  # Second attempt failed
                    raise last_error
        
        # Get HTML content for platform detection
        html_content = await new_page.content()

        # Systematic product name extraction with confidence scoring
        candidates = []
        
        # Priority 1: H1 tag (highest confidence)
        try:
            h1 = await new_page.query_selector("h1")
            if h1:
                text = (await h1.text_content() or "").strip()
                if text and 3 < len(text) < 150:
                    candidates.append(("h1", text, 100))
        except:
            pass
        
        # Priority 2: Meta og:title (high confidence)
        try:
            og_title = await new_page.query_selector("meta[property='og:title']")
            if og_title:
                content = await og_title.get_attribute("content")
                if content and 3 < len(content) < 150:
                    candidates.append(("og:title", content.strip(), 90))
        except:
            pass
        
        # Priority 3: Meta name title
        try:
            meta_title = await new_page.query_selector("meta[name='title']")
            if meta_title:
                content = await meta_title.get_attribute("content")
                if content and 3 < len(content) < 150:
                    candidates.append(("meta_title", content.strip(), 85))
        except:
            pass
        
        # Priority 4: Twitter title
        try:
            twitter = await new_page.query_selector("meta[name='twitter:title']")
            if twitter:
                content = await twitter.get_attribute("content")
                if content and 3 < len(content) < 150:
                    candidates.append(("twitter:title", content.strip(), 85))
        except:
            pass
        
        # Priority 5: Itemprop name
        try:
            itemprop = await new_page.query_selector("[itemprop='name']")
            if itemprop:
                text = (await itemprop.text_content() or "").strip()
                if text and 3 < len(text) < 150:
                    candidates.append(("itemprop", text, 80))
        except:
            pass
        
        # Priority 6: Page title tag (medium confidence)
        try:
            title_el = await new_page.query_selector("title")
            if title_el:
                text = (await title_el.text_content() or "").strip()
                if text and 3 < len(text) < 150:
                    candidates.append(("title", text, 70))
        except:
            pass
        
        # Priority 7: Attribute-based selectors
        attr_selectors = [
            "[data-product-title]",
            "[data-product-name]", 
            ".product-title",
            ".product__title",
            ".product-name",
            ".productHeading"
        ]
        for sel in attr_selectors:
            try:
                el = await new_page.query_selector(sel)
                if el:
                    if "data-" in sel:
                        text = await el.get_attribute(sel.split("[")[1].split("]")[0])
                        if not text:
                            text = (await el.text_content() or "").strip()
                    else:
                        text = (await el.text_content() or "").strip()
                    if text and 3 < len(text) < 150:
                        candidates.append((sel, text.strip(), 60))
                        break
            except:
                continue
        
        # Priority 8: Backup headings (h2, h3)
        for heading in ["h2", "h3"]:
            try:
                el = await new_page.query_selector(heading)
                if el:
                    text = (await el.text_content() or "").strip()
                    if text and 3 < len(text) < 150:
                        candidates.append((heading, text, 50))
                        break
            except:
                continue
        
        # Select highest confidence candidate
        product_name = None
        if candidates:
            candidates.sort(key=lambda x: x[2], reverse=True)
            product_name = candidates[0][1]
        
        # Cleanup: Remove branding and extra characters
        if product_name:
            import re
            # Remove common branding suffixes
            branding_patterns = [
                r'\s*[|–-]\s*Official Site.*$',
                r'\s*[|–-]\s*Buy Now.*$',
                r'\s*[|–-]\s*Shop.*$',
                r'\s*[|–-]\s*[A-Z][a-zA-Z\s]+$',  # Brand name at end
            ]
            for pattern in branding_patterns:
                product_name = re.sub(pattern, '', product_name, flags=re.IGNORECASE)
            
            # Clean whitespace and special chars
            product_name = re.sub(r'\s+', ' ', product_name).strip()
            product_name = product_name[:100]  # Max 100 chars

        # Filter out login/error pages (Instagram login, Facebook login, error pages, etc.)
        if product_name:
            invalid_indicators = [
                "login", "log in", "sign in", "sign up", "error", "404", "403", 
                "page not found", "access denied", "unavailable", "suspended",
                "blocked", "restricted", "authentication required"
            ]
            
            # Shopping/product keywords that indicate valid product pages
            shopping_keywords = [
                "buy", "shop", "product", "price", "sale", "cart", "checkout",
                "store", "order", "shipping", "discount", "deals"
            ]
            
            product_lower = product_name.lower()
            
            # If it contains shopping keywords, keep it even if it has "verify" or "captcha"
            has_shopping_keywords = any(kw in product_lower for kw in shopping_keywords)
            
            # If product name is ONLY a login/error message (short and no shopping context), skip it
            if any(indicator in product_lower for indicator in invalid_indicators):
                if len(product_name.split()) <= 4 and not has_shopping_keywords:
                    print(f"🚫 Detected login/error page: '{product_name}' - returning None")
                    product_name = None

        # Extract product price
        import re
        
        # First, try to detect currency from page
        detected_currency = "USD"
        currency_symbol = "$"
        try:
            # Check meta tags
            currency_meta = await new_page.query_selector("meta[property='og:price:currency'], meta[property='product:price:currency']")
            if currency_meta:
                detected_currency = await currency_meta.get_attribute("content")
            else:
                # Check Shopify
                detected_currency = await new_page.evaluate("() => window.Shopify?.currency?.active || 'USD'")
        except:
            pass
        
        # Map currency to symbol
        currency_symbols = {"USD": "$", "EUR": "€", "GBP": "£", "CAD": "$", "AUD": "$", "JPY": "¥", "CHF": "CHF"}
        currency_symbol = currency_symbols.get(detected_currency, "$")
        
        price_selectors = [
            ".product-price",
            ".price",
            "[class*='price']",
            "[data-price]",
            "meta[property='og:price:amount']",
            "meta[property='product:price:amount']",
            "span[class*='Price']",
            "div[class*='price']",
        ]
        
        product_price = None
        
        # Try meta tags first (most reliable)
        for meta_sel in ["meta[property='og:price:amount']", "meta[property='product:price:amount']"]:
            try:
                el = await new_page.query_selector(meta_sel)
                if el:
                    amount = await el.get_attribute("content")
                    if amount:
                        product_price = f"{currency_symbol}{amount}"
                        break
            except:
                continue
        
        # Try Shopify-specific JavaScript
        if not product_price:
            try:
                product_price = await new_page.evaluate(
                    """() => {
                        const price = window.ShopifyAnalytics?.meta?.product?.price;
                        const currency = window.Shopify?.currency?.active || 'USD';
                        const symbols = {USD: '$', EUR: '€', GBP: '£', CAD: '$', AUD: '$', JPY: '¥'};
                        const symbol = symbols[currency] || '$';
                        return price ? `${symbol}${(price / 100).toFixed(2)}` : null;
                    }"""
                )
            except:
                pass
        
        # Try DOM selectors
        if not product_price:
            for sel in price_selectors:
                try:
                    el = await new_page.query_selector(sel)
                    if el:
                        if "data-price" in sel:
                            price_data = await el.get_attribute("data-price")
                            # Assume cents for integer values (Shopify standard)
                            if price_data and re.match(r'^\d+$', price_data):
                                price_cents = int(price_data)
                                product_price = f"{currency_symbol}{price_cents / 100:.2f}"
                                break
                        else:
                            text = (await el.text_content() or "").strip()
                            # Look for price with currency symbol (leading or trailing)
                            # Matches: $59, $59.99, $1,099.00, €45, £23.50, 59,99€
                            price_match = re.search(r'([$€£¥]\s*[\d,.]+|\d[\d,.]+\s*[$€£¥])', text)
                            if price_match:
                                product_price = price_match.group(1).strip()
                                break
                            # Try without currency symbol (fallback with detected currency)
                            price_match = re.search(r'(\d{1,3}(?:[,.\s]\d{3})*(?:[.,]\d{2})?)', text)
                            if price_match and len(text) < 50:
                                product_price = f"{currency_symbol}{price_match.group(1)}"
                                break
                except:
                    continue

        # FINAL FALLBACK: Ensure we NEVER return None
        page_type = "product_page"  # default
        
        if not product_name:
            # Try URL-based extraction
            from urllib.parse import urlparse
            parsed = urlparse(url)
            path_parts = [p for p in parsed.path.split('/') if p]
            
            # Common patterns: /products/name, /p/name, /item/name
            if len(path_parts) >= 2 and path_parts[0] in ['products', 'product', 'p', 'item', 'items']:
                product_slug = path_parts[-1].split('?')[0]  # Remove query params
                product_name = product_slug.replace('-', ' ').replace('_', ' ').title()
                print(f"🔄 URL Fallback: '{product_name}'")
            elif len(path_parts) >= 1:
                # Use last path segment as name
                product_slug = path_parts[-1].split('?')[0]
                if product_slug and len(product_slug) > 2:
                    product_name = product_slug.replace('-', ' ').replace('_', ' ').title()
                    print(f"🔄 Path Fallback: '{product_name}'")
        
        # Absolute last resort: use domain name
        if not product_name:
            from urllib.parse import urlparse
            parsed = urlparse(url)
            domain = parsed.netloc.replace('www.', '').split('.')[0].title()
            product_name = f"{domain} Product"
            print(f"🔄 Domain Fallback: '{product_name}'")
        
        await new_page.close()
        return product_name, html_content, product_price, page_type

    except Exception as e:
        # Log with attempt info
        error_msg = str(e)[:100]
        if "Timeout" in str(e):
            print(f"⚠️ Extraction error (timeout after 2 attempts) for {url}: {error_msg}")
        else:
            print(f"⚠️ Extraction error for {url}: {error_msg}")
        
        if new_page:
            try:
                await new_page.close()
            except:
                pass
        
        # FALLBACK: Extract product name from URL even if page fails to load
        product_name = None
        from urllib.parse import urlparse
        import re
        
        try:
            parsed = urlparse(url)
            path_parts = [p for p in parsed.path.split('/') if p]
            
            # Try common URL patterns
            if len(path_parts) >= 2 and path_parts[0] in ['products', 'product', 'p', 'item', 'items']:
                product_slug = path_parts[-1].split('?')[0].split('&')[0]
                product_name = product_slug.replace('-', ' ').replace('_', ' ').title()
                print(f"🔄 URL Fallback (after timeout): '{product_name}'")
            elif len(path_parts) >= 1:
                product_slug = path_parts[-1].split('?')[0].split('&')[0]
                if product_slug and len(product_slug) > 2:
                    product_name = product_slug.replace('-', ' ').replace('_', ' ').title()
                    print(f"🔄 Path Fallback (after timeout): '{product_name}'")
            
            # Last resort: domain name
            if not product_name:
                domain = parsed.netloc.replace('www.', '').split('.')[0].title()
                product_name = f"{domain} Product"
                print(f"🔄 Domain Fallback (after timeout): '{product_name}'")
        except:
            product_name = "Unknown Product"
        
        return product_name, None, None, "product_page"

# ---------- extraction ----------
async def extract_ads_from_page(page: Page) -> List[Dict[str, Any]]:
    """Extract ad data from the current page."""
    extract_js = """
    () => {
        const images = Array.from(document.querySelectorAll('img[src*="scontent"]'));
        const ads = [];
        const seenAds = new Set();

        images.forEach(img => {
            let current = img;
            let depth = 0;
            let adCard = null;

            while (current && depth < 15) {
                const text = current.textContent?.trim() || '';
                if (text.includes('Sponsored') && text.length > 50) {
                    adCard = current;
                    break;
                }
                current = current.parentElement;
                depth++;
            }

            if (adCard && !seenAds.has(adCard)) {
                seenAds.add(adCard);
                
                // Skip ads where media failed to load
                const adText = adCard.textContent || '';
                if (adText.includes("Sorry, we're having trouble playing this video") || 
                    adText.includes("having trouble playing this video")) {
                    console.log('⏭️ Skipping ad with failed media');
                    return; // Skip this ad
                }
                
                const data = {};

                const advertiserLink = adCard.querySelector('a[href*="facebook.com/"]');
                if (advertiserLink) {
                    data.advertiser_name = advertiserLink.textContent?.trim();
                    data.advertiser_url = adCard.querySelector('a[href*="facebook.com/"]').getAttribute('href');
                    
                    // Extract advertiser profile picture (favicon)
                    // Look for profile image near the advertiser link
                    let profileImg = advertiserLink.querySelector('img');
                    if (!profileImg) {
                        // Try looking in parent containers
                        const container = advertiserLink.closest('div');
                        if (container) {
                            profileImg = container.querySelector('img[src*="scontent"]');
                        }
                    }
                    if (profileImg) {
                        data.advertiser_favicon = profileImg.getAttribute('src');
                    }
                }

                const allImages = Array.from(adCard.querySelectorAll('img[src*="scontent"]'));
                const adImages = allImages.filter(img => {
                    const width = img.naturalWidth || parseInt(img.getAttribute('width')) || 0;
                    return width > 100;
                });
                if (adImages.length > 0) data.image_url = adImages[0].getAttribute('src');

                const video = adCard.querySelector('video');
                if (video) {
                    data.video_url = video.getAttribute('src') || video.querySelector('source')?.getAttribute('src');
                    data.poster_url = video.getAttribute('poster');
                }

                const fullText = adCard.textContent || '';
                const lines = fullText.split('\\n').map(l => l.trim()).filter(l => l);

                let containerToSearch = adCard.parentElement;
                let searchDepth = 0;
                while (containerToSearch && searchDepth < 5) {
                    const containerText = containerToSearch.textContent || '';
                    const startedMatch = containerText.match(/Started running on\\s+([A-Za-z]+\\s+\\d{1,2},\\s+\\d{4})/i);
                    if (startedMatch) {
                        data.started_running_on = startedMatch[1].trim();
                        const fullMatch = containerText.match(/Started running on[^\\n·]+(·[^\\n]+)?/i);
                        if (fullMatch) {
                            data.raw_runtime_text = fullMatch[0].trim();
                        }
                        
                        // 🔄 Two-Layer Detection: Extract Facebook's delivery status
                        const stoppedMatch = containerText.match(/(Stopped|Ended)\\s+running\\s+on\\s+([A-Za-z]+\\s+\\d{1,2},\\s+\\d{4})/i);
                        if (stoppedMatch) {
                            data.fb_delivery_stop_time = stoppedMatch[2].trim();
                            data.fb_delivery_status = 'INACTIVE';
                        } else if (containerText.match(/\\bActive\\b|\\bCurrently\\s+running\\b/i)) {
                            data.fb_delivery_status = 'ACTIVE';
                        }
                        
                        break;
                    }
                    containerToSearch = containerToSearch.parentElement;
                    searchDepth++;
                }

                const caption = lines.filter(l => 
                    l !== 'Sponsored' && l !== data.advertiser_name && l.length > 10 && !l.startsWith('Started running on')
                ).join(' ').substring(0, 500);
                if (caption) data.caption = caption;

                let ctaElement = adCard.querySelector('div[role="button"], a[role="button"], button');
                if (ctaElement) {
                    const ctaText = ctaElement.textContent?.trim() || "";
                    if (ctaText && ctaText.length < 50 && /shop|learn|get|buy|download|sign|subscribe|watch|apply|book/i.test(ctaText)) {
                        data.cta_text = ctaText;
                    }
                }

                const ctaLinks = Array.from(adCard.querySelectorAll('a[href^="http"]')).filter(a => {
                    const href = a.getAttribute('href') || '';
                    if (href.includes('.facebook.com/') && href.includes('.php?u=')) {
                        return true;
                    }
                    return !href.includes('facebook.com/ads/library') &&
                           !href.includes('facebook.com/profile') &&
                           !href.includes('facebook.com/pages/') &&
                           !href.includes('facebook.com/');
                });
                if (ctaLinks.length > 0) {
                    let rawUrl = ctaLinks[0].getAttribute('href') || '';
                    if (rawUrl.includes('.facebook.com/') && rawUrl.includes('.php?u=')) {
                        const match = rawUrl.match(/u=([^&]+)/);
                        if (match && match[1]) {
                            rawUrl = decodeURIComponent(match[1]);
                        }
                    }
                    rawUrl = rawUrl.replace(/(\?|&)fbclid=[^&]+/g, '').replace(/(\?|&)utm_[^&]+/g, '');
                    data.landing_url = rawUrl;
                    if (!data.cta_text && ctaLinks[0].textContent) {
                        const linkText = ctaLinks[0].textContent.trim();
                        if (linkText && linkText.length < 50) data.cta_text = linkText;
                    }
                }

                if (data.caption || data.image_url || data.video_url || data.landing_url) {
                    ads.push(data);
                }
            }
        });
        return ads;
    }
    """
    ads = await page.evaluate(extract_js)
    return ads

# ---------- main test runner ----------
async def run_test_scrape(keyword: Optional[str] = None, limit: Optional[int] = None, country: str = "US"):
    """
    Run the test scrape for ads.
    
    Args:
        keyword: Single keyword to search (if None, uses SEARCH_QUERIES from config)
        limit: Max ads to scrape (if None, uses MAX_TEST_ADS)
        country: Country code (default: US)
    
    Returns:
        List of scraped ads
    """
    # Determine queries and max ads
    queries = [keyword] if keyword else SEARCH_QUERIES
    countries = [country] if keyword else COUNTRIES
    max_ads = limit if limit is not None else MAX_TEST_ADS
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            executable_path=CHROMIUM_BIN,
            args=[
                '--disable-blink-features=AutomationControlled',
                '--disable-features=IsolateOrigins,site-per-process',
                '--disable-site-isolation-trials'
            ]
        )
        context = await browser.new_context(
            viewport={"width": 1366, "height": 850},
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            )
        )
        page = await context.new_page()

        total_ads = 0
        domain_cache = {}  # Cache for SpyFu API calls
        all_results = []  # Collect all ads to return
        print(f"🚀 Running TEST scrape (max {max_ads} ads)")

        for query in queries:
            for ctry in countries:
                if total_ads >= max_ads:
                    break

                url = f"https://www.facebook.com/ads/library/?active_status=active&ad_type=all&country={ctry}&q={query}"
                print(f"\n🌍 Scraping {query!r} in {ctry} → {url}")
                await page.goto(url, wait_until="domcontentloaded")
                await page.wait_for_timeout(2500)

                await accept_cookies_if_present(page)
                await ensure_all_ads_tab(page)

                try:
                    await page.wait_for_selector('img[src*="scontent"]', timeout=15000)
                    print("✅ Images loaded, ads should be visible")
                except:
                    print("⚠️ No images found, continuing...")

                results: List[Dict[str, Any]] = []
                scroll_attempts = 0
                max_scrolls = 500  # Increased to allow more scrolling
                new_count = 0

                while total_ads < max_ads and scroll_attempts < max_scrolls:
                    batch = await extract_ads_from_page(page)

                    if scroll_attempts > 0 and len(batch) == 0:
                        print(f"⏭️ No new ads found, moving to next query")
                        break

                    for ad in batch:
                        if total_ads >= max_ads:
                            break

                        ad["search_query"] = query
                        ad["country"] = ctry

                        if ad.get("started_running_on"):
                            start_date, days_running = parse_ad_start_date(ad["started_running_on"])
                            ad["started_running_on"] = start_date
                            ad["days_running"] = days_running

                        ad["creative_hash"] = creative_fingerprint(ad)

                        # Extract product name, price, platform, and page type from landing page
                        ad["product_name"] = None
                        ad["product_price"] = None
                        ad["platform_type"] = None
                        ad["page_type"] = "product_page"  # default
                        landing_html = None
                        
                        if ad.get("landing_url"):
                            # ========== SKIP FACEBOOK LANDING PAGES ==========
                            landing_url_lower = ad["landing_url"].lower()
                            if "facebook.com" in landing_url_lower or "fb.com" in landing_url_lower or "fb.me" in landing_url_lower:
                                print(f"⏭️ Skipping ad - Facebook landing page: {ad['landing_url']}")
                                continue
                            
                            try:
                                product_name, landing_html, product_price, page_type = await extract_product_name_from_url(page, ad["landing_url"])
                                ad["product_name"] = product_name
                                ad["product_price"] = product_price
                                ad["page_type"] = page_type or "product_page"
                                
                                # Log page type detection
                                if page_type == "quiz_page":
                                    print(f"📋 Quiz/Funnel Page Detected: {ad.get('landing_url')}")
                                elif page_type == "collection_page":
                                    print(f"📦 Collection Page Detected: '{product_name}' - {ad.get('landing_url')}")
                                
                                # Skip ad if no product name could be extracted (except collection pages which always have titles)
                                if not product_name:
                                    print(f"⏭️ Skipping ad - no product name found for {ad.get('landing_url')}")
                                    continue
                                    
                                print(f"🏷️ Product: {product_name}")
                                if product_price:
                                    print(f"💰 Price: {product_price}")
                            except Exception as e:
                                print(f"⏭️ Skipping ad - product extraction error: {e}")
                                continue
                        else:
                            # Skip ads without landing URLs
                            print(f"⏭️ Skipping ad - no landing URL")
                            continue

                        # ========== SPAM FILTER: Skip romance/fantasy novel ads ==========
                        spam_advertisers = [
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
                            "dynasty romance", "empress of love", "dark prince romance",
                            "crown & alpha", "royal guardian",
                            # Vampire/paranormal themed
                            "vampire romance", "shifter romance", "paranormal royals",
                            "immortal love", "stepmother diaries", "revenge fantasy"
                        ]
                        spam_keywords = [
                            "alpha", "luna", "werewolf", "daddy", "breed", "betrayal", 
                            "revenge", "stepmother", "heartbreak", "prescription",
                            "fighter", "survivor", "stolen", "forbidden", "mate",
                            "pack", "omega", "shifter", "billionaire romance", "mafia",
                            "vampire", "alpha male", "stepdad", "stepson", "billionaire",
                            "ceo romance", "bodyguard", "rejected", "romance novel",
                            "story", "chapter", "book one", "episode", "novel app",
                            "wolf", "fantasy", "novel", "dreame", "goodnovel", "webnovel",
                            "royals", "heir", "crown", "throne", "prophecy", "curse",
                            "immortal", "fated", "soulbound", "dark romance", "paranormal"
                        ]
                        spam_domains = [
                            "dreame.com", "goodnovel.com", "webnovel.com", "ficfun.com",
                            "moboreader.com", "bravonovel.com", "anystories.com",
                            "play.google.com", "apps.apple.com", "app.google.com"
                        ]
                        
                        # Check advertiser name - check both advertiser list AND keywords
                        advertiser_lower = ad.get("advertiser_name", "").lower()
                        if any(spam in advertiser_lower for spam in spam_advertisers):
                            print(f"🚫 Spam detected (advertiser: {ad.get('advertiser_name')}) - skipping")
                            continue
                        # Also check if advertiser name contains spam keywords
                        if any(keyword in advertiser_lower for keyword in spam_keywords):
                            print(f"🚫 Spam keyword in advertiser name: {ad.get('advertiser_name')} - skipping")
                            continue
                        
                        # Check product name
                        product_lower = ad.get("product_name", "").lower()
                        if any(keyword in product_lower for keyword in spam_keywords):
                            print(f"🚫 Spam detected (product: {ad.get('product_name')}) - skipping")
                            continue
                        
                        # Check caption content - now checks for ANY spam keyword or advertiser name
                        caption_lower = ad.get("caption", "").lower()
                        
                        # Check for spam keywords in caption
                        caption_spam_keywords = [kw for kw in spam_keywords if kw in caption_lower]
                        if caption_spam_keywords:
                            print(f"🚫 Spam detected in caption (found: {', '.join(caption_spam_keywords[:3])}) - skipping")
                            continue
                        
                        # Also check if caption contains any spam advertiser names
                        caption_spam_advertisers = [adv for adv in spam_advertisers if adv in caption_lower]
                        if caption_spam_advertisers:
                            print(f"🚫 Spam detected in caption (advertiser name: {caption_spam_advertisers[0]}) - skipping")
                            continue
                        
                        # Check landing URL domain
                        landing_domain = ad.get("landing_url", "").lower()
                        if any(domain in landing_domain for domain in spam_domains):
                            print(f"🚫 Spam detected (domain: novel/story platform) - skipping")
                            continue
                        # ========== END SPAM FILTER ==========

                        # Detect Spark Ads (Instagram URLs) and skip traffic lookup + platform detection
                        landing_url = ad.get("landing_url", "").lower()
                        ad["is_spark_ad"] = "instagram.com" in landing_url
                        ad["monthly_visits"] = None
                        
                        # Detect platform type (skip for Instagram Spark Ads)
                        if ad["is_spark_ad"]:
                            ad["platform_type"] = "instagram"
                        elif ad.get("landing_url"):
                            try:
                                # Try with HTML first if available, otherwise just URL
                                if landing_html:
                                    platform = detect_platform_from_html_only(landing_html)
                                else:
                                    # Fallback: detect platform from URL only (no HTTP request)
                                    from app.workers.platform_detector import detect_platform_from_url_only
                                    platform = detect_platform_from_url_only(ad["landing_url"])
                                
                                ad["platform_type"] = platform
                                if platform and platform != "custom":
                                    print(f"🛒 Platform: {platform.title()}")
                            except Exception as e:
                                print(f"⚠️ Platform detection failed: {e}")
                        
                        if ad["is_spark_ad"]:
                            print(f"✨ Spark Ad detected (Instagram) - skipping traffic lookup")
                        elif ad.get("landing_url"):
                            try:
                                # Resolve redirects to get final destination domain
                                final_domain = await asyncio.to_thread(resolve_final_domain, ad["landing_url"])
                                
                                if final_domain:
                                    if final_domain in domain_cache:
                                        ad["monthly_visits"] = domain_cache[final_domain]
                                    else:
                                        # Run SpyFu API in thread pool to avoid blocking
                                        spyfu_data = await asyncio.to_thread(get_seo_clicks, final_domain)
                                        if spyfu_data.get("status") == "ok" and spyfu_data.get("seo_clicks"):
                                            seo_clicks = spyfu_data["seo_clicks"]
                                            tier = get_tier_from_visits(seo_clicks)
                                            # Convert SEO clicks to estimated total visits
                                            estimated_visits = estimate_monthly_visits(seo_clicks, tier)
                                            ad["monthly_visits"] = int(estimated_visits)
                                            domain_cache[final_domain] = ad["monthly_visits"]
                                            original_domain = urlparse(ad["landing_url"]).netloc.replace("www.", "")
                                            redirect_info = f" (redirect: {original_domain} → {final_domain})" if original_domain != final_domain else ""
                                            print(f"📊 SpyFu: {final_domain}{redirect_info} → {seo_clicks:,} SEO clicks ({tier} tier) → {ad['monthly_visits']:,} est. visits")
                                        else:
                                            domain_cache[final_domain] = None
                                            print(f"⚠️ SpyFu: No SEO data for {final_domain}")
                            except Exception as e:
                                print(f"❌ SpyFu error for {ad.get('landing_url')}: {e}")

                        ad_scored = score_ad(ad)
                        save_ads([ad_scored])
                        results.append(ad_scored)
                        all_results.append(ad_scored)  # Collect for return
                        total_ads += 1
                        new_count += 1

                        await asyncio.sleep(random.uniform(0.1, 0.3))

                    if total_ads < max_ads:
                        await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                        await page.wait_for_timeout(2000)
                        scroll_attempts += 1
                        if scroll_attempts % 5 == 0:
                            print(f"📜 Scrolled {scroll_attempts} times (total ads: {total_ads})")

                print(f"📥 Scraping complete for this query — saved {new_count} ads (total {total_ads})")

        await browser.close()
        print(f"\n🎯 TEST complete — scraped {total_ads} ads total!")

        with Session(engine) as session:
            count = session.exec(select(func.count()).select_from(AdCreative)).one()
            print(f"📊 Ads now stored in DB: {count}")
        
        return all_results

# Synchronous wrapper for distributed scraper
def main(keyword: Optional[str] = None, limit: Optional[int] = None, country: str = "US") -> List[Dict[str, Any]]:
    """
    Synchronous wrapper for run_test_scrape.
    Used by distributed scraper workers.
    
    Args:
        keyword: Single keyword to search
        limit: Max ads to scrape
        country: Country code (default: US)
    
    Returns:
        List of scraped ads
    """
    return asyncio.run(run_test_scrape(keyword=keyword, limit=limit, country=country))

if __name__ == "__main__":
    asyncio.run(run_test_scrape())