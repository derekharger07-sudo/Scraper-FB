# run_test_scraper.py
import asyncio
import random
from datetime import datetime
from app.workers.scrape_meta import (
    accept_cookies_if_present,
    ensure_all_ads_tab,
    extract_ads_from_page,
    click_all_see_more,
    smart_scroll,
)
from app.db.repo import save_ads
from app.scoring.ad_scoring import score_ad
from app.config import CHROMIUM_BIN
from playwright.async_api import async_playwright
from app.db import Session, engine
from app.models.ads import Ad

# ✅ SETTINGS
MAX_TEST_ADS = 50
KEYWORDS = ["fleece leggings", "desk supplement", "shilajit", "dog bed", "acne patch"]
COUNTRIES = ["US", "CA"]

async def run_test_scrape():
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            executable_path=CHROMIUM_BIN,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--disable-features=IsolateOrigins,site-per-process",
                "--disable-site-isolation-trials",
            ],
        )
        context = await browser.new_context(
            viewport={"width": 1366, "height": 850},
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
        )
        page = await context.new_page()

        total_ads = 0
        print(f"🚀 Running test scrape at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} (max {MAX_TEST_ADS})")

        for query in KEYWORDS:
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
                    print("✅ Images loaded, ads visible")
                except:
                    print("⚠️ No images found, continuing...")

                # First batch
                batch = await extract_ads_from_page(page)
                for ad in batch:
                    if total_ads >= MAX_TEST_ADS:
                        break

                    ad["search_query"] = query
                    ad["country"] = country
                    scored = score_ad(ad)
                    save_ads([scored])
                    total_ads += 1
                print(f"📥 First batch captured {len(batch)} ads (total so far: {total_ads})")

                # Continue scrolling until cap reached
                stalled = 0
                while total_ads < MAX_TEST_ADS and stalled < 3:
                    await smart_scroll(page)
                    await page.wait_for_timeout(random.randint(1000, 2000))
                    clicked = await click_all_see_more(page)
                    if clicked:
                        print(f"👉 Clicked {clicked} 'See more ads' button(s)")

                    batch = await extract_ads_from_page(page)
                    new_count = 0
                    for ad in batch:
                        if total_ads >= MAX_TEST_ADS:
                            break

                        ad["search_query"] = query
                        ad["country"] = country
                        scored = score_ad(ad)
                        save_ads([scored])
                        total_ads += 1
                        new_count += 1

                    print(f"📊 Collected +{new_count} ads (total {total_ads})")
                    stalled = stalled + 1 if new_count == 0 else 0

                if total_ads >= MAX_TEST_ADS:
                    break

        await browser.close()
        print(f"\n🎯 Test complete — scraped {total_ads} ads total!")

        # Optional: show DB summary
        with Session(engine) as session:
            count = session.query(Ad).count()
            print(f"📊 Ads now stored in DB: {count}")

if __name__ == "__main__":
    asyncio.run(run_test_scrape())
