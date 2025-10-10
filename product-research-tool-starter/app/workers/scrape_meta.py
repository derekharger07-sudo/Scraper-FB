import asyncio
import json
import random
import re
from typing import Dict, Any, List, Tuple, Optional
from playwright.async_api import async_playwright, Page, Locator
from app.db.repo import save_ads
from app.scoring.ad_scoring import score_ad
from app.config import CHROMIUM_BIN, SEARCH_QUERIES, COUNTRIES, MAX_ADS_PER_QUERY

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
    ads: List[Dict[str, Any]] = []

    # Extract ad data directly using JavaScript (Meta uses obfuscated/changing classes)
    # Strategy: find divs with images + FB links, then extract data from each
    raw_ads = await page.evaluate('''() => {
        const allDivs = Array.from(document.querySelectorAll('div'));
        const adDivs = allDivs.filter(div => {
            const hasImg = div.querySelector('img') !== null;
            const hasFbLink = div.querySelector('a[href*="facebook.com"]') !== null;
            const hasText = (div.textContent || '').length > 50;
            return hasImg && hasFbLink && hasText;
        });
        
        return adDivs.map(div => {
            const ad = {};
            
            // Advertiser
            const fbLink = div.querySelector('a[href*="facebook.com/"]');
            if (fbLink) {
                ad.advertiser_name = fbLink.textContent.trim();
                ad.advertiser_url = fbLink.href;
            }
            
            // Caption (look for pre-wrap style divs)
            const captionDiv = div.querySelector('div[style*="white-space: pre-wrap"]');
            ad.caption = captionDiv ? captionDiv.textContent.trim() : div.textContent.substring(0, 500).trim();
            
            // Video
            const video = div.querySelector('video');
            if (video) {
                ad.video_url = video.src;
                ad.poster_url = video.poster;
            } else {
                // Image fallback
                const img = div.querySelector('img');
                if (img) ad.image_url = img.src;
            }
            
            // Landing URL / CTA
            const ctaLink = div.querySelector('a[target="_blank"][href^="http"]');
            if (ctaLink) {
                ad.landing_url = ctaLink.href;
                ad.cta_text = ctaLink.textContent.trim();
            }
            
            return ad;
        });
    }''')
    
    # JavaScript already extracted all data - just filter and add to list
    for ad_data in raw_ads:
        if any(ad_data.get(k) for k in ("caption", "image_url", "video_url", "landing_url")):
            ads.append(ad_data)

    return ads

# ---------- main ----------

async def scrape_meta():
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

        grand_total = 0

        for query in SEARCH_QUERIES:
            for country in COUNTRIES:
                url = f"https://www.facebook.com/ads/library/?active_status=active&ad_type=all&country={country}&q={query}"
                print(f"\n🌍 Scraping {query!r} in {country} → {url}")
                await page.goto(url, wait_until="domcontentloaded")
                await page.wait_for_timeout(2500)

                await accept_cookies_if_present(page)
                await ensure_all_ads_tab(page)

                # 📸 Take a debug screenshot of the current page
                await page.screenshot(path="debug.png", full_page=True)
                print("📸 Saved screenshot of current page to debug.png")

                try:
                    await page.wait_for_selector('img', timeout=15000)
                except:
                    print("⚠️ No images loaded yet; continuing anyway…")

                results: List[Dict[str, Any]] = []

                # ✅ NEW: grab first batch immediately
                first_batch = await extract_ads_from_page(page)
                for ad in first_batch:
                    ad["search_query"] = query
                    ad["country"] = country
                    ad_scored = score_ad(ad)
                    save_ads([ad_scored])
                    results.append(ad_scored)
                print(f"📥 Initial load captured {len(first_batch)} ads for {query}/{country}")

                stalled = 0
                while len(results) < MAX_ADS_PER_QUERY and stalled < 3:
                    await smart_scroll(page)
                    await page.wait_for_timeout(random.randint(1200, 2200))
                    clicked = await click_all_see_more(page)
                    if clicked:
                        print(f"👉 Clicked {clicked} 'See more ads' button(s)")

                    batch = await extract_ads_from_page(page)
                    new = 0
                    for ad in batch:
                        ad["search_query"] = query
                        ad["country"] = country
                        ad_scored = score_ad(ad)
                        save_ads([ad_scored])
                        results.append(ad_scored)
                        new += 1

                    print(f"📊 Collected {len(results)} ads so far for {query}/{country} (+{new} new)")
                    stalled = stalled + 1 if new == 0 else 0

                print(f"✅ Done {query}/{country}: saved {len(results)}")
                grand_total += len(results)

        print(f"\n🎉 GRAND TOTAL scraped: {grand_total}")
        await browser.close()

if __name__ == "__main__":
    asyncio.run(scrape_meta())
