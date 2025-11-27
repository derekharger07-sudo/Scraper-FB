# Product Research Tool - Project Documentation

## Overview
This project is a Product Research Tool designed to discover ads and analyze product/SKU intelligence. Its primary purpose is to identify promising product opportunities by scraping ad data from platforms like TikTok's Creative Center, applying intelligent filters, and scoring ads based on various metrics. The tool aims to provide actionable insights for businesses looking to identify trending products and market gaps.

## User Preferences
- **MUST use SpyFu API** for traffic data - never switch to SimilarWeb without explicit request
- SpyFu integration is non-negotiable even if API has issues

## System Architecture
The application is built with FastAPI for the web API, SQLModel as the ORM, and Playwright for web scraping. PostgreSQL is used as the primary database.

### UI/UX Decisions
The system focuses on providing clear, actionable product opportunity cards. Ads are scored and categorized with star ratings (1-5 stars) based on a weighted formula. Filters are implemented to ensure only high-quality, relevant product ads are displayed.

### Technical Implementations
-   **Facebook Marketing API Scraper**: Official Facebook Graph API integration for scraping ads with permanent, non-expiring image URLs. Uses API v21.0 with parallel architecture (10 workers × 10 threads). Eliminates "URL signature expired" errors. Token stored in `FACEBOOK_ACCESS_TOKEN` secret. Main files: `facebook_api_scraper.py`, `distributed_scraper_api.py`, `test_facebook_api.py`. See `API_VS_CHROMIUM.md` for comparison.
-   **TikTok Creative Center API Scraper (NEW)**: Official RapidAPI integration for scraping TikTok trending ads with same 50+ field extraction as Facebook scraper. Uses permanent media URLs (non-expiring). Extracts: ad metadata, creative content, media assets (video/image/favicon), timing/delivery, targeting/geo, performance metrics (impressions, likes, shares, comments, clicks, CTR, engagement rate), and raw data. Token stored in `RAPIDAPI_KEY` secret. Main files: `tiktok_api_scraper.py`, `run_test_tiktok_api.py`. Platform identifier: `platform="tiktok"` in AdCreative model. Fully compatible with existing enrichment pipeline (product extraction, page type detection, traffic data, scoring).
-   **Smart Spam & Quality Filters**: Automatically skips login/error pages, Facebook landing pages (`facebook.com`, `fb.me` for local services, fitness studios, yoga classes), romance/fantasy novel ads (100+ advertisers and 40+ keywords including "love stories", "chapter", "novel", "reader" checked in advertiser name, caption, product name, and URL), mobile app store ads (Apple App Store: `apps.apple.com`, `itunes.apple.com`, `/id15`, `/id16`, `mt=8`; Google Play: `play.google.com`, `app.google.com`), and ads without extractable product information or broken media. Novel reader apps (LeReader, MoboReader) are filtered via "reader" keyword.
-   **Advertiser Deep Scraping (Optional)**: Can scrape ALL ads from each advertiser by extracting the NUMERIC page_id from the advertiser's Facebook page HTML (searches for `"associated_page_id"` in the source code) and navigating to their Ad Library profile. Controlled by `SCRAPE_ADVERTISER_ADS` flag in run_test_scraper.py and `ENABLE_ADVERTISER_SCRAPING` in distributed_scraper.py. When enabled, finds complete ad portfolios beyond keyword search results. Uses proper numeric page IDs (e.g., 112282648352877) instead of usernames.
-   **Product-First Page Type Detection (V2)**: Cascading 4-layer detection system that runs structural product detection FIRST, then defers to survey/advertorial detectors when uncertain. **Layer 1 (Product V2 - Structural)**: Only returns True on HIGH confidence e-commerce structure: cart forms (Shopify `/cart/add`, WooCommerce `.single_add_to_cart_button`), Product JSON-LD with offers, variant selectors, price-cart proximity. Includes pre-guards to avoid false positives on survey/advertorial pages. Defers (returns False) when structure is absent. **Layer 2 (Survey)**: Scans for quiz/funnel indicators in visible text ("take our quiz", "personalized plan", "step 1 of") and URL keywords ("quiz", "assessment", "onboarding"). **Layer 3 (Advertorial)**: Advanced heuristic scoring (only runs when both product and survey defer) analyzing 10+ signals: sponsored disclosures (multilingual), affiliate links, CTA density, brand/domain mismatch, coupon keywords, listicle patterns, merchant concentration. Scores 0-100 with thresholds: 9+ = advertorial, 6-8 = likely_advertorial. **Layer 4 (Default)**: Falls back to "product_page" if all detectors defer (backward compatible). Implementation: `product_page_detector_v2.py`, `advertorial_detector.py`, `product_name_extractor.py`.
-   **Distributed Facebook Ad Scraper (Chromium)**: High-performance parallel scraping architecture with 5 workers, 10 threads each, incorporating deduplication and thread-safe retry logic. Legacy method with expiring image URLs.
-   **Facebook Ad Creative Image Detection**: Direct extraction of real ad images using URL patterns (`fbcdn.net`, `/v/t39.`, image extensions `.jpg/.png/.webp`) and Facebook-specific CSS classes (starting with `x` or containing `x15mokao`). Excludes favicons, logos, profile pictures, and icons via keyword filtering and spatial separation (advertiser header exclusion). Images under 100x100px are filtered out. Advertiser profile pictures (favicons) are extracted separately and stored in `advertiser_favicon` field.
-   **GPT-5 AI Video Analyzer**: Extracts frames and performs OCR from ad videos, then uses GPT-5 for multimodal analysis of emotions, scene types, product focus, and creative structure.
-   **Advertiser Favicon Extraction**: Multi-strategy extraction of advertiser profile pictures: (1) searches within advertiser link, (2) checks parent containers, (3) identifies small images (≤100px) with Facebook CDN URLs (scontent). Extracts from src, data-src, or currentSrc attributes with debug logging.
-   **Two-Layer Ad Inactive Detection System**: Combines Facebook's `ad_delivery_status` with a 3-miss disappearance detection fallback to accurately determine ad activity.
-   **Product Price Extraction**: Automatically extracts product prices in various formats and currencies.
-   **E-commerce Platform Detection**: Identifies platforms like Shopify, Wix, WooCommerce, etc., by analyzing HTML patterns. Instagram Spark Ads are also identified.
-   **Weighted Scoring Formula**: Replaces rule-based scoring with a data-driven approach, combining Duplicate Count (45%), Ad Age (35%), and Monthly Visits (20%) with saturating transforms, producing a 0-100 score and star rating.
-   **URL-Based Product Name Extraction**: Fast and reliable product name extraction directly from URL patterns without page loading. Extracts from `/products/`, `/p/`, `/items/`, `/shop/` paths and cleans slugs (e.g., `/products/elevora-100-unrefined-batana-oil` → "Elevora 100 Unrefined Batana Oil"). For domain-only URLs (e.g., `stores.ashleyfurniture.com`), extracts brand name. Smart filtering rejects tracking codes, session IDs, base64 strings, and garbage parameters (blocks "Eedtmx4gsrgshldlm55cpjaw", "_u", "Ym Lms" etc.). Page scraping is still used for price extraction, platform detection, and survey classification.
-   **Optimized Page Loading**: Configurable 20s timeout (PAGE_TIMEOUT env var), resource blocking (images, fonts, media, stylesheets) for 3-5x faster loads, automatic retry logic (2 attempts), DOMContentLoaded wait mode, and detailed logging with elapsed time and retry count.
-   **Root Domain Extraction for SpyFu**: Automatically extracts root domains from full URLs before sending to SpyFu API. Handles all TLDs (.com, .co, .shop, .io, etc.) and strips www prefix. Examples: `https://mutha.com/pages/product` → `mutha.com`, `https://www.healthcentral.com/article?params` → `healthcentral.com`. Uses `urlparse().netloc` for reliable domain extraction and follows redirects to get final destination domains.
-   **Playwright Configuration**: Uses a system-wide Chromium installation for scraping, ensuring compatibility and stability.
-   **Trustpilot Integration (NEW)**: Automatic Trustpilot rating and review count extraction for all scraped domains using ScrapingBee API. Scans Trustpilot pages to extract average rating (1.0-5.0 stars), total review count, and Trustpilot URL. Runs in parallel with product enrichment without blocking scraper. API key stored in `SCRAPINGBEE_API_KEY` secret. Main file: `scraping_bee_trustpilot.py`. Database fields: `trustpilot_rating`, `trustpilot_review_count`, `trustpilot_url`.
-   **Cascading Supplier Detection Funnel (NEW)**: Four-step supplier identification pipeline. **Step 1 - CJ Dropshipping**: Scans HTML for "cjdropshipping" text (case-insensitive) or SKU patterns like `"sku":"CJ..."` (e.g., `CJYD254124101AZ`). **Step 2 - DSers (fallback)**: Only runs if CJ detection returns False; scans HTML for "dsers" text (case-insensitive). **Step 3 - Printful (fallback)**: Only runs if BOTH CJ and DSers return False; scans HTML for "printful" or "printiful" text (case-insensitive). **Step 4 - Printify (fallback)**: Only runs if CJ, DSers, and Printful all return False; scans HTML for "printify" text (case-insensitive). Sets `is_cj_dropshipping`, `is_dsers`, `is_printful`, and `is_printify` boolean flags in database. Fully isolated implementation that doesn't affect other scraping logic. Main files: `cj_dropshipping_detector.py`, `dsers_detector.py`, `printful_detector.py`, `printify_detector.py`.
-   **DataForSEO Google Trends Integration (NEW)**: Real-time Google Trends data fetching using DataForSEO API. Retrieves 12-month search interest trends for any keyword with daily/weekly data points. Returns average interest, peak interest, peak date, and complete time-series data for visualization. Uses Live API endpoint for instant results (no task polling). Credentials stored in `DATAFORSEO_LOGIN` and `DATAFORSEO_PASSWORD` secrets. Main file: `dataforseo_trends.py`. Test script: `test_dataforseo_trends.py`.

### Feature Specifications
-   API endpoints for health checks and product opportunity cards.
-   **Keyword Trends Dashboard (NEW)**: GET `/api/keyword-trends` endpoint provides 12-month SEO & PPC trend data for any keyword, including search volume, difficulty, CPC trends, organic vs paid click share, and top-ranking domains. Uses SpyFu API for real-time keyword intelligence. Returns monthly time-series data for frontend charting.
-   Automatic detection and filtering of irrelevant or low-quality ads.
-   Comprehensive ad creative analysis, including video content.
-   Accurate tracking of ad activity status.
-   Detailed product information extraction (name, price, platform).
-   Dynamic scoring and ranking of product opportunities.

### System Design Choices
-   **Modular Architecture**: Organized into `api`, `workers`, `scoring`, `models`, and `db` directories for clear separation of concerns.
-   **Database Models**: `AdCreative` for raw ad data and `OpportunityCard` for processed, scored product opportunities.
-   **Rescan Worker**: A daily worker (`rescan_ads.py`) for detecting inactive ads and maintaining data freshness.
-   **Database Schema Compatibility**: All NOT NULL columns have database-level defaults to ensure backward compatibility with old scraper versions. This allows historical ZIP file versions to insert records without providing newer fields like `page_type`, `is_spark_ad`, etc.

## External Dependencies
-   **PostgreSQL**: Primary database for data storage.
-   **Facebook Marketing API**: Official Graph API v21.0 for scraping ads with permanent image URLs. Requires `FACEBOOK_ACCESS_TOKEN` (stored in Replit Secrets).
-   **RapidAPI (TikTok Creative Center API)**: For scraping TikTok trending ads with permanent media URLs. Requires `RAPIDAPI_KEY` (stored in Replit Secrets).
-   **Playwright**: For browser automation and web scraping (e.g., TikTok Creative Center, Facebook Ads Library). Used in legacy Chromium scraper and page enrichment.
-   **SpyFu API**: For retrieving estimated website traffic and SEO data. Requires `SPYFU_API_KEY` (stored in Replit Secrets).
-   **OpenAI API (GPT-5)**: For advanced AI-powered video and creative analysis.
-   **Pytesseract, OpenCV-Python, Pillow**: For OCR and image/video processing within the AI video analyzer.
-   **Uvicorn**: ASGI server to run FastAPI.

## Data Management Scripts
-   **delete_expired_ads.py**: Removes ads older than 1-3 days (expired image URLs from Chromium scraping)
-   **delete_incomplete_ads.py**: Removes ads with missing creatives or favicons
-   **delete_latest_scrape.py**: Removes ads from last 30 min / 1 hour / 24 hours / 48 hours / today

## Recent Updates (Nov 27, 2025)
- **SearchAPI Google Trends Integration**: Replaced DataForSEO with SearchAPI for real-time keyword intelligence. Returns related queries, related topics, timeseries data (53 weeks), and geo maps. All 6 endpoints implemented and tested.
- **Frontend - Keyword Intelligence**: Added tabbed interface with /api/google-trends endpoints. Frontend uses relative paths (API_URL = window.location.origin) and is now served from FastAPI root route (GET /).
- **Fixed Timeseries Parser**: Changed from timeline → timeline_data to match SearchAPI response structure. Now returns all 53 weeks of historical data with dates and values.
- **Cleaned up**: Removed debug_page.html (2.3MB), kept only frontend.html (18KB).
- **RESOLVED - Duplicate Workflows Issue**: Fixed by force-killing all processes and creating single clean workflow. API now returns 200 OK consistently for all endpoints.
- **Google Trends-Style Graph**: Added Chart.js visualization to display 12-month keyword interest trends as an interactive line graph. Graph shows search interest (0-100 scale) over time, matching Google Trends UI/UX. Renders automatically when searching for keywords.
- **Status**: ✅ FULLY FUNCTIONAL - All endpoints working, frontend responsive, SearchAPI integration complete, graph visualization live.