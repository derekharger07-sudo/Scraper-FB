import asyncio
import json
import random
from playwright.async_api import async_playwright
from app.db.repo import save_ads   # DB save helper
from app.scoring.ad_scoring import score_ad   # ✅ scoring function


async def scrape_meta():
    queries = ["leggings", "supplements", "gaming chair"]   # ✅ add your keywords here
    countries = ["US"]  # expand to ["US", "CA", "UK"]

    async with async_playwright() as p:
        # 🚀 launch with visible browser + spoofed UA
        browser = await p.chromium.launch(headless=False, slow_mo=50)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            viewport={"width": 1366, "height": 768},
            locale="en-US",
            timezone_id="America/New_York"
        )
        page = await context.new_page()

        all_results = []

        for query in queries:
            for country in countries:
                url = f"https://www.facebook.com/ads/library/?active_status=all&ad_type=all&country={country}&q={query}"
                print(f"\n🌍 Scraping {query!r} ads in {country} → {url}")
                await page.goto(url)

                # wait until first ads appear
                await page.wait_for_selector("div[role='article']", timeout=15000)

                ads_seen = set()
                results = []
                last_height = 0
                stalled_rounds = 0
                max_ads = 500

                # 🔄 scroll until stall
                while len(results) < max_ads and stalled_rounds < 3:
                    # 🖱️ simulate human scroll
                    await page.mouse.wheel(0, random.randint(400, 800))
                    await page.wait_for_timeout(random.randint(3000, 8000))

                    # 👆 click "See More Ads" buttons if present
                    buttons = await page.query_selector_all("div[role='button']")
                    for btn in buttons:
                        try:
                            txt = await btn.inner_text()
                            if "See More" in txt:
                                await btn.click()
                                print("👉 Clicked 'See More Ads'")
                                await page.wait_for_timeout(random.randint(3000, 6000))
                        except:
                            pass

                    # grab all ads so far (broader selector)
                    cards = await page.query_selector_all("div[role='article'], div.x1lliihq")
                    print(f"🔎 Found {len(cards)} ad cards currently visible")

                    new_count = 0
                    for card in cards:
                        ad_data = {}

                        advertiser_el = await card.query_selector('a[href*="facebook.com/"]')
                        if advertiser_el:
                            ad_data["advertiser_name"] = await advertiser_el.inner_text()
                            ad_data["advertiser_url"] = await advertiser_el.get_attribute("href")

                        caption_el = await card.query_selector('div[style*="white-space: pre-wrap"]')
                        ad_data["caption"] = await caption_el.inner_text() if caption_el else None

                        img_el = await card.query_selector("img")
                        if img_el:
                            ad_data["image_url"] = await img_el.get_attribute("src")

                        video_el = await card.query_selector("video")
                        if video_el:
                            ad_data["video_url"] = await video_el.get_attribute("src")
                            ad_data["poster_url"] = await video_el.get_attribute("poster")

                        cta_el = await card.query_selector('a[target="_blank"][href^="http"]')
                        if cta_el:
                            ad_data["landing_url"] = await cta_el.get_attribute("href")
                            ad_data["cta_text"] = await cta_el.inner_text()

                        ad_data["search_query"] = query
                        ad_data["country"] = country

                        ad_data = score_ad(ad_data)

                        unique_key = (ad_data.get("caption"), ad_data.get("advertiser_url"))
                        if unique_key not in ads_seen:
                            ads_seen.add(unique_key)
                            results.append(ad_data)
                            new_count += 1

                    print(f"📊 {len(results)} unique ads collected so far for {query} ({country})")

                    # stop if no new ads
                    new_height = await page.evaluate("document.body.scrollHeight")
                    if new_height == last_height or new_count == 0:
                        stalled_rounds += 1
                        print(f"⏹️ No new ads this round (stall {stalled_rounds}/3)")
                    else:
                        stalled_rounds = 0
                    last_height = new_height

                saved = save_ads(results)
                print(f"✅ Finished scraping {query} ({country}) → {saved} ads saved\n")
                all_results.extend(results)

        print(f"\n🎉 Finished all queries → {len(all_results)} ads total")
        if all_results:
            print("📌 Example ads:", json.dumps(all_results[:3], indent=2))

        await browser.close()


if __name__ == "__main__":
    asyncio.run(scrape_meta())
