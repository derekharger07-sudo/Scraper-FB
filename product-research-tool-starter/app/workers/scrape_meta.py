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
    # Try a few common consent button texts
    texts = ["Allow all cookies", "Accept all", "Accept All", "Only Allow Essential", "Allow essential and optional cookies"]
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
    # If the tab chips exist, force "All ads"
    try:
        chip = page.get_by_role("button", name=re.compile(r"\bAll ads\b", re.I))
        if await chip.is_visible(timeout=2000):
            await chip.click()
            await page.wait_for_timeout(1200)
    except:
        pass

async def smart_scroll(page: Page):
    # Scroll inner container AND window. Ad Library often uses an inner scroller.
    js = """
    () => {
      const main = document.querySelector('div[role="main"]');
      if (main) { main.scrollBy(0, main.clientHeight * 0.9); }
      window.scrollBy(0, Math.floor(window.innerHeight * 0.9));
    }
    """
    await page.evaluate(js)

async def click_all_see_more(page: Page) -> int:
    # Click all "See more ads" buttons visible in this moment
    clicked = 0
    try:
        # 1) match by text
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

        # 2) fallback: any button that literally contains "See more"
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

def make_key(ad: Dict[str, Any]) -> Tuple:
    # durable uniqueness: advertiser + caption + landing or creative
    return (
        (ad.get("advertiser_name") or "").strip(),
        (ad.get("caption") or "").strip(),
        (ad.get("landing_url") or ad.get("video_url") or ad.get("image_url") or "").strip()
    )

# ---------- extraction ----------

async def extract_ads_from_page(page: Page) -> List[Dict[str, Any]]:
    ads: List[Dict[str, Any]] = []

    # Updated selectors for current Meta Ad Library DOM
    # Try multiple selector strategies
    cards = page.locator('[data-ad-preview-id], div[role="article"], div.x1plvlek.xryxfnj.x1gzqxud')
    count = await cards.count()
    for i in range(count):
        card = cards.nth(i)
        ad_data: Dict[str, Any] = {}

        # Advertiser
        try:
            advertiser_el = card.locator('a[href*="facebook.com/"]').first
            if await advertiser_el.count() > 0:
                ad_data["advertiser_name"] = (await advertiser_el.inner_text()).strip()
                ad_data["advertiser_url"] = await advertiser_el.get_attribute("href")
        except:
            pass

        # Caption
        try:
            # many captions live in divs with pre-wrap
            cap = card.locator('div[style*="white-space: pre-wrap"]').first
            if await cap.count() > 0:
                ad_data["caption"] = (await cap.inner_text()).strip()
            else:
                # fallback: grab a smaller chunk of the card text
                txt = (await card.inner_text()).strip()
                ad_data["caption"] = txt[:500] if txt else None
        except:
            pass

        # Creative
        try:
            video = card.locator("video").first
            if await video.count() > 0:
                ad_data["video_url"] = await video.get_attribute("src")
                ad_data["poster_url"] = await video.get_attribute("poster")
        except:
            pass
        try:
            if not ad_data.get("video_url"):
                img = card.locator("img").first
                if await img.count() > 0:
                    ad_data["image_url"] = await img.get_attribute("src")
        except:
            pass

        # Landing + CTA (often a link to l.facebook.com redirector)
        try:
            cta = card.locator('a[target="_blank"][href^="http"]').first
            if await cta.count() > 0:
                ad_data["landing_url"] = await cta.get_attribute("href")
                ad_data["cta_text"] = (await cta.inner_text()).strip()
        except:
            pass

        # only add if we have something meaningful
        if any(ad_data.get(k) for k in ("caption", "image_url", "video_url", "landing_url")):
            ads.append(ad_data)

    return ads

# ---------- main ----------

async def scrape_meta():
    async with async_playwright() as p:
        # Use config for Chromium path + add stealth settings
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
                url = f"https://www.facebook.com/ads/library/?active_status=all&ad_type=all&country={country}&q={query}"
                print(f"\n🌍 Scraping {query!r} in {country} → {url}")
                await page.goto(url, wait_until="domcontentloaded")
                await page.wait_for_timeout(2500)

                # handle overlays
                await accept_cookies_if_present(page)
                await ensure_all_ads_tab(page)

                # wait for first batch of cards or timeout (try multiple selectors)
                try:
                    await page.wait_for_selector('[data-pagelet*="AdLibrary"], [data-ad-preview-id], div[role="article"]', timeout=15000)
                except:
                    print("⚠️ No cards found yet; continuing anyway…")

                seen: set = set()
                results: List[Dict[str, Any]] = []
                stalled = 0

                while len(results) < MAX_ADS_PER_QUERY and stalled < 3:
                    # Scroll & expand more ads
                    await smart_scroll(page)
                    await page.wait_for_timeout(random.randint(1200, 2200))
                    clicked = await click_all_see_more(page)
                    if clicked:
                        print(f"👉 Clicked {clicked} 'See more ads' button(s)")

                    # Extract
                    batch = await extract_ads_from_page(page)
                    new = 0
                    for ad in batch:
                        key = make_key(ad)
                        if key in seen:
                            continue
                        seen.add(key)

                        # attach context & score
                        ad["search_query"] = query
                        ad["country"] = country
                        ad_scored = score_ad(ad)

                        # save one-by-one (so we don't lose progress if blocked)
                        save_ads([ad_scored])
                        results.append(ad_scored)
                        new += 1

                    print(f"📊 Collected {len(results)} ads so far for {query}/{country} (+{new} new)")

                    # end condition: no growth
                    stalled = stalled + 1 if new == 0 else 0

                print(f"✅ Done {query}/{country}: saved {len(results)}")
                grand_total += len(results)

        print(f"\n🎉 GRAND TOTAL scraped: {grand_total}")
        await browser.close()

if __name__ == "__main__":
    asyncio.run(scrape_meta())
