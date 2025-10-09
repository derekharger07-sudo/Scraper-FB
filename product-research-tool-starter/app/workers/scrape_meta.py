import asyncio
import json
from playwright.async_api import async_playwright

async def scrape_meta():
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            executable_path="/nix/store/qa9cnw4v5xkxyip6mb9kxqfq1z4x2dx1-chromium-138.0.7204.100/bin/chromium"
        )
        page = await browser.new_page()

        # Go to Meta Ad Library (example query – adjust URL for your needs)
        await page.goto("https://www.facebook.com/ads/library/?active_status=all&ad_type=all&country=US&q=leggings")

        # Scroll to load more ads
        for i in range(5):
            await page.mouse.wheel(0, 2000)
            await page.wait_for_timeout(2000)  # wait 2s for ads to load

        # Debug screenshot
        await page.screenshot(path="meta_debug.png", full_page=True)
        print("📸 Saved screenshot of current page to meta_debug.png")

        results = []

        # Grab each ad card by wrapper
        cards = await page.query_selector_all("div.x1plvlek.xryxfnj.x1gzqxud")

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

            # --- Video creative (with poster thumbnail) ---
            video_el = await card.query_selector("video")
            if video_el:
                ad_data["video_url"] = await video_el.get_attribute("src")
                ad_data["poster_url"] = await video_el.get_attribute("poster")

            # --- Landing page URL + CTA ---
            cta_el = await card.query_selector('a[target="_blank"][href^="http"]')
            if cta_el:
                ad_data["landing_url"] = await cta_el.get_attribute("href")
                ad_data["cta_text"] = await cta_el.inner_text()

            results.append(ad_data)

        # Print results as JSON for now
        print(f"✅ Scraped {len(results)} ads")
        print(json.dumps(results, indent=2))

        await browser.close()

if __name__ == "__main__":
    asyncio.run(scrape_meta())
