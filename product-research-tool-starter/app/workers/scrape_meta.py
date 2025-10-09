import asyncio
import json
from playwright.async_api import async_playwright
from app.db.repo import save_ads   # DB save helper
from app.scoring.ad_scoring import score_ad   # ✅ scoring function

async def scrape_meta():
    queries = ["leggings", "supplements", "gaming chair"]   # ✅ add your keywords here
    countries = ["US"]  # you can expand to ["US", "CA", "UK"]

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            executable_path="/nix/store/qa9cnw4v5xkxyip6mb9kxqfq1z4x2dx1-chromium-138.0.7204.100/bin/chromium"
        )
        page = await browser.new_page()

        all_results = []

        for query in queries:
            for country in countries:
                url = f"https://www.facebook.com/ads/library/?active_status=all&ad_type=all&country={country}&q={query}"
                print(f"🌍 Scraping {query!r} ads in {country} → {url}")
                await page.goto(url)

                # Scroll to load more ads
                for i in range(5):
                    await page.mouse.wheel(0, 2000)
                    await page.wait_for_timeout(2000)

                # Grab each ad card
                cards = await page.query_selector_all("div.x1plvlek.xryxfnj.x1gzqxud")
                results = []

                for card in cards:
                    ad_data = {}

                    # --- Advertiser name + URL ---
                    advertiser_el = await card.query_selector('a[href*="facebook.com/"]')
                    if advertiser_el:
                        ad_data["advertiser_name"] = await advertiser_el.inner_text()
                        ad_data["advertiser_url"] = await advertiser_el.get_attribute("href")

                    # --- Caption / ad copy ---
                    caption_el = await card.query_selector('div[style*="white-space: pre-wrap"]')
                    ad_data["caption"] = await caption_el.inner_text() if caption_el else None

                    # --- Image creative ---
                    img_el = await card.query_selector("img")
                    if img_el:
                        ad_data["image_url"] = await img_el.get_attribute("src")

                    # --- Video creative ---
                    video_el = await card.query_selector("video")
                    if video_el:
                        ad_data["video_url"] = await video_el.get_attribute("src")
                        ad_data["poster_url"] = await video_el.get_attribute("poster")

                    # --- Landing page URL + CTA ---
                    cta_el = await card.query_selector('a[target="_blank"][href^="http"]')
                    if cta_el:
                        ad_data["landing_url"] = await cta_el.get_attribute("href")
                        ad_data["cta_text"] = await cta_el.inner_text()

                    # Store query + country context
                    ad_data["search_query"] = query
                    ad_data["country"] = country

                    # ✅ Score the ad before saving
                    ad_data = score_ad(ad_data)

                    results.append(ad_data)

                # Save results from this query into DB
                saved = save_ads(results)
                print(f"✅ Saved {saved} ads for query={query}, country={country}")
                all_results.extend(results)

        # Print a preview of what was scraped
        print(f"🎉 Finished multi-query scrape → {len(all_results)} ads total")
        print(json.dumps(all_results[:5], indent=2))

        await browser.close()

if __name__ == "__main__":
    asyncio.run(scrape_meta())
