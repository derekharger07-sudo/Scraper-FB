# run_test_scraper.py
import asyncio
import json
import random
import re
from datetime import datetime, date
from typing import Dict, Any, List
from dateutil import parser as date_parser
from playwright.async_api import async_playwright, Page
from app.db.repo import save_ads
from app.scoring.ad_scoring import score_ad
from app.config import CHROMIUM_BIN, SEARCH_QUERIES, COUNTRIES
from app.db import Session, engine
from app.db.models import AdCreative

# ---------- settings ----------
MAX_TEST_ADS = 50

# ---------- date parsing ----------

def parse_ad_start_date(date_str: str) -> tuple[str | None, int]:
    """Parse 'Started running on [date]' and return (ISO date string, days_running)"""
    if not date_str:
        return None, 0
    
    try:
        # Parse various date formats like "October 8, 2024" or "Oct 8, 2024"
        start_date = date_parser.parse(date_str).date()
        days_running = (date.today() - start_date).days
        # Return ISO string instead of date object for JSON serialization
        return start_date.isoformat(), days_running
    except:
        return None, 0

# ---------- helpers ----------

async def click_if_visible(page: Page, selector: str) -> bool:
    try:
        el = page.locator(selector).first
        if await el.is_visible(timeout=1000):
            await el.click()
            return True
    except:
        pass
    return False

async def accept_cookies_if_present(page: Page):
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
    try:
        chip = page.get_by_role("button", name=re.compile(r"\bAll ads\b", re.I))
        if await chip.is_visible(timeout=2000):
            await chip.click()
            await page.wait_for_timeout(1200)
    except:
        pass

async def smart_scroll(page: Page):
    js = """
    () => {
      const main = document.querySelector('div[role="main"]');
      if (main) { main.scrollBy(0, main.clientHeight * 0.9); }
      window.scrollBy(0, Math.floor(window.innerHeight * 0.9));
    }
    """
    await page.evaluate(js)

async def click_all_see_more(page: Page) -> int:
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

# ---------- extraction ----------

async def extract_ads_from_page(page: Page) -> List[Dict[str, Any]]:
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
                const data = {};

                const advertiserLink = adCard.querySelector('a[href*="facebook.com/"]');
                if (advertiserLink) {
                    data.advertiser_name = advertiserLink.textContent?.trim();
                    data.advertiser_url = advertiserLink.getAttribute('href');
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
                
                // Extract "Started running on" date - search in parent container and siblings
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
                        break;
                    }
                    containerToSearch = containerToSearch.parentElement;
                    searchDepth++;
                }
                
                const caption = lines.filter(l => 
                    l !== 'Sponsored' && l !== data.advertiser_name && l.length > 10 && !l.startsWith('Started running on')
                ).join(' ').substring(0, 500);
                if (caption) data.caption = caption;

                const ctaLinks = Array.from(adCard.querySelectorAll('a[href^="http"]')).filter(a => {
                    const href = a.getAttribute('href') || '';
                    return !href.includes('facebook.com');
                });
                if (ctaLinks.length > 0) {
                    data.landing_url = ctaLinks[0].getAttribute('href');
                    data.cta_text = ctaLinks[0].textContent?.trim();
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

async def run_test_scrape():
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
        print(f"🚀 Running TEST scrape (max {MAX_TEST_ADS} ads)")

        for query in SEARCH_QUERIES:
            for country in COUNTRIES:
                if total_ads >= MAX_TEST_ADS:
                    break

                url = f"https://www.facebook.com/ads/library/?active_status=active&ad_type=all&country={country}&q={query}"
                print(f"\n🌍 Scraping {query!r} in {country} → {url}")
                await page.goto(url, wait_until="domcontentloaded")
                await page.wait_for_timeout(2500)

                await accept_cookies_if_present(page)
                await ensure_all_ads_tab(page)

                try:
                    await page.wait_for_selector('img[src*="scontent"]', timeout=15000)
                    print("✅ Images loaded, ads should be visible")
                except:
                    print("⚠️ No images found, continuing...")

                await page.screenshot(path="debug.png", full_page=True)
                print("📸 Saved screenshot of current page to debug.png")

                inspect_js = """
                () => {
                    const images = Array.from(document.querySelectorAll('img[src*="scontent"]'));
                    const adCards = [];
                    const seenCards = new Set();
                    images.forEach(img => {
                        let current = img;
                        let depth = 0;
                        while (current && depth < 10) {
                            const textContent = current.textContent?.trim() || '';
                            const hasText = textContent.length > 20 && textContent.length < 2000;
                            const hasImage = current.querySelector('img[src*="scontent"]');
                            if (hasText && hasImage && !seenCards.has(current)) {
                                adCards.push(current);
                                seenCards.add(current);
                                break;
                            }
                            current = current.parentElement;
                            depth++;
                        }
                    });
                    if (adCards.length > 0) {
                        const sample = adCards[0];
                        return {
                            count: adCards.length,
                            sampleHTML: sample.outerHTML.substring(0, 3000),
                            sampleText: sample.textContent?.substring(0, 200)
                        };
                    }
                    return { count: 0 };
                }
                """
                dom_info = await page.evaluate(inspect_js)
                print(f"🔍 DOM Inspection: {json.dumps(dom_info, indent=2)}")

                results: List[Dict[str, Any]] = []

                first_batch = await extract_ads_from_page(page)
                for ad in first_batch:
                    if total_ads >= MAX_TEST_ADS:
                        break
                    ad["search_query"] = query
                    ad["country"] = country
                    
                    # Parse start date and calculate days_running
                    if ad.get("started_running_on"):
                        start_date, days_running = parse_ad_start_date(ad["started_running_on"])
                        ad["started_running_on"] = start_date
                        ad["days_running"] = days_running
                    
                    ad_scored = score_ad(ad)
                    save_ads([ad_scored])
                    results.append(ad_scored)
                    total_ads += 1
                print(f"📥 Initial load captured {len(first_batch)} ads (total so far: {total_ads})")

                stalled = 0
                while total_ads < MAX_TEST_ADS and stalled < 3:
                    await smart_scroll(page)
                    await page.wait_for_timeout(random.randint(1200, 2200))
                    clicked = await click_all_see_more(page)
                    if clicked:
                        print(f"👉 Clicked {clicked} 'See more ads' button(s)")
                    batch = await extract_ads_from_page(page)
                    new = 0
                    for ad in batch:
                        if total_ads >= MAX_TEST_ADS:
                            break
                        ad["search_query"] = query
                        ad["country"] = country
                        
                        # Parse start date and calculate days_running
                        if ad.get("started_running_on"):
                            start_date, days_running = parse_ad_start_date(ad["started_running_on"])
                            ad["started_running_on"] = start_date
                            ad["days_running"] = days_running
                        
                        ad_scored = score_ad(ad)
                        save_ads([ad_scored])
                        results.append(ad_scored)
                        new += 1
                        total_ads += 1
                    print(f"📊 Collected {len(results)} ads so far (+{new} new)")
                    stalled = stalled + 1 if new == 0 else 0

                print(f"✅ Done {query}/{country}: saved {len(results)} ads")
                if total_ads >= MAX_TEST_ADS:
                    break

        await browser.close()
        print(f"\n🎯 TEST complete — scraped {total_ads} ads total!")

        with Session(engine) as session:
            from sqlmodel import select, func
            count = session.exec(select(func.count()).select_from(AdCreative)).one()
            print(f"📊 Ads now stored in DB: {count}")

if __name__ == "__main__":
    asyncio.run(run_test_scrape())
