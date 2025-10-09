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

        # ✅ Updated: Grab each ad card by the real wrapper div
        cards = await page.query_selector_all(
            "div.x1plvlek.xryxfnj.x1gzqxud.x178xt8z.x1lun4ml.xs00311.xpilrb4.xb9moi8."
            "xe76qn7.x21b0me.x142aazg.x1i5p2am.x1whfx0g.xr2y4jy.x1ihp6rs.x1kmqopl."
            "x13fuv20.x18b5jzi.x1q0q8m5.x1t7ytsu.x9f619"
        )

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
            ad_data["image_url"] = await img_el.get_attribute("src") if img_el else None

            # --- Video creative ---
            video_el = await card.query_selector("video source")
            ad_data["video_url"] = await video_el.get_attribute("src") if video_el else None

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
