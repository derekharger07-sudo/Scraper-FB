import asyncio
import random
from playwright.async_api import async_playwright
from app.db.repo import save_ads
from app.scoring.ad_scoring import score_ad

SEARCH_QUERIES = ["leggings", "supplements", "gaming chair"]
COUNTRIES = ["US", "CA", "GB"]

MAX_ADS_PER_QUERY = 500   # cap to prevent infinite loop

async def scrape_meta():
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            executable_path="/nix/store/qa9cnw4v5xkxyip6mb9kxqfq1z4x2dx1-chromium-138.0.7204.100/bin/chromium"
        )
        context = await browser.new_context(
            viewport={"width": 1280, "height": 900},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                       "AppleWebKit/537.36 (KHTML, like Gecko) "
                       "Chrome/120.0.0.0 Safari/537.36"
        )
        page = await context.new_page()

        grand_total = 0

        for query in SEARCH_QUERIES:
            for country in COUNTRIES:
                url = f"https://www.facebook.com/ads/library/?q={query}&country={country}"
                print(f"\n🌍 Scraping {query} ({country}) → {url}")
                await page.goto(url)
                await page.wait_for_timeout(5000)

                seen_ads = set()
                stalled_rounds = 0
                last_count = 0

                while len(seen_ads) < MAX_ADS_PER_QUERY and stalled_rounds < 3:
                    # Scroll like a human
                    await page.mouse.wheel(0, random.randint(600, 1200))
                    await page.wait_for_timeout(random.randint(2000, 4000))

                    # Click "See More Ads" buttons
                    buttons = await page.locator("text=See More Ads").all()
                    for b in buttons:
                        try:
                            await b.click()
                            await page.wait_for_timeout(2000)
                        except:
                            pass

                    # Extract ads
                    ads = await page.locator('div[role="article"]').all()
                    for ad in ads:
                        try:
                            advertiser = await ad.locator("a[role=link]").nth(0).inner_text()
                        except:
                            advertiser = None
                        try:
                            caption = await ad.inner_text()
                        except:
                            caption = None
                        try:
                            image_url = await ad.locator("img").nth(0).get_attribute("src")
                        except:
                            image_url = None
                        try:
                            video_url = await ad.locator("video").nth(0).get_attribute("src")
                        except:
                            video_url = None

                        ad_obj = {
                            "advertiser": advertiser,
                            "caption": caption,
                            "image_url": image_url,
                            "video_url": video_url,
                            "search_query": query,
                            "country": country
                        }

                        ad_id = hash(str(ad_obj))
                        if ad_id not in seen_ads:
                            seen_ads.add(ad_id)
                            ad_obj.update(score_ad(ad_obj))
                            save_ads([ad_obj])

                    print(f"📊 {len(seen_ads)} ads collected so far for {query}/{country}")

                    # Check if stalled
                    if len(seen_ads) == last_count:
                        stalled_rounds += 1
                    else:
                        stalled_rounds = 0
                        last_count = len(seen_ads)

                print(f"✅ Finished {query}/{country} → {len(seen_ads)} ads saved")
                grand_total += len(seen_ads)

        print(f"\n🎉 GRAND TOTAL: {grand_total} ads scraped across all queries/countries")
        await browser.close()

if __name__ == "__main__":
    asyncio.run(scrape_meta())
