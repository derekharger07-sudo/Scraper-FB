# Product Research Tool - Project Documentation

## Overview
A Product Research Tool for discovering ads and analyzing product/SKU intelligence. Built with FastAPI, SQLModel, and Playwright for web scraping TikTok's Creative Center.

## User Preferences
- **MUST use SpyFu API** for traffic data - never switch to SimilarWeb without explicit request
- SpyFu integration is non-negotiable even if API has issues

## Current State
- **Server**: Running successfully on port 5000
- **Database**: PostgreSQL (DATABASE_URL configured)
- **API Endpoints**: 
  - `/health` - Health check endpoint
  - `/opportunities` - Returns product opportunity cards

## Recent Changes (Oct 14, 2025)
1. **Smart Spam & Quality Filters**: Comprehensive filtering system to ensure only real product ads are scraped
   - **Login Page Detection**: Automatically detects and skips login/error pages
     - Filters: "Login • Instagram", "Sign in", "404", "Error", "Access denied", etc.
     - Prevents broken ads with no real product data
   - **Romance/Fantasy Novel Filter**: Blocks spam novel/story ads
     - Advertisers: Dreame, Worth Reading, Novels Lover, Romance Stories, Happyday, Myno, WebNovel, GoodNovel, etc.
     - Keywords: alpha, luna, werewolf, vampire, billionaire, ceo romance, bodyguard, stepmother, etc. (30+ keywords)
     - Caption analysis: Skips ads with 2+ spam keywords in caption
   - **Mobile App Store Filter**: Blocks app download ads
     - Domains: play.google.com, apps.apple.com, app.google.com
   - **Novel Platform Domains**: dreame.com, goodnovel.com, webnovel.com, ficfun.com, bravonovel.com
   - **Cleanup Script**: `cleanup_broken_ads.py` removes existing spam/broken ads from database
   - Logs: `🚫 Spam detected` or `🚫 Detected login/error page` when filtering

## Recent Changes (Oct 13, 2025)
1. **Distributed Facebook Ad Scraper**: High-performance parallel scraping system
   - **Architecture**: 5 workers × 10 threads each (50 total threads)
   - **Deduplication**: Uses `make_creative_hash()` to skip duplicate ads
   - **Thread-Safe**: Retry logic with exponential backoff for SQLite concurrency
   - **SpyFu Integration**: Automatic traffic lookup with domain-level caching
   - **Logging**: Separate log file per worker for debugging
   - **Files**: 
     - `distributed_scraper.py` - Main orchestrator script
     - `DISTRIBUTED_SCRAPER_README.md` - Full usage guide
     - `keywords.txt` - 247 product keywords ready to scrape
   - **Database Helper Functions** (repo.py):
     - `db_get_ad_by_hash()` - Check for duplicate ads
     - `db_insert_ad()` - Insert single ad
     - `db_domain_exists()` - Check domain cache
     - `db_insert_domain()` - Store domain traffic data
   - **Scraper Refactor** (run_test_scraper.py):
     - Now accepts `keyword`, `limit`, `country` parameters
     - Returns list of scraped ads for distributed workers
     - Maintains backwards compatibility
   - **Usage**: `python3 distributed_scraper.py`
   - **Recommendation**: Use PostgreSQL for best performance (SQLite works but may have lock errors)
2. **GPT-5 AI Video Analyzer**: Integrated OpenAI GPT-5 for intelligent ad creative analysis
   - Extracts video frames (1 frame every 2 seconds) from ad videos
   - Performs OCR text extraction using pytesseract
   - Analyzes emotions, scene types, product focus, and creative structure
   - Multimodal analysis: combines text + video frames for comprehensive insights
   - Available via `analyze_video()` function in `app/api/analyze_ad.py`
   - Dependencies: opencv-python, pytesseract, pillow, openai
   - Requires: OPENAI_API_KEY environment variable
   - **Token Fix**: Increased max_completion_tokens from 1000 to 4000 to allow GPT-5 reasoning + output
3. **Removed Page ID Extraction**: Removed automatic page ID extraction feature (user request)
4. **Advertiser Favicon Extraction**: Automatically extracts advertiser profile picture
   - Scrapes the advertiser's profile image/favicon from Facebook ad cards
   - Stored in `advertiser_favicon` field
   - Available via API in `/ads` endpoint
5. **Product Name Required Filter**: Automatically skips ads without extractable product information
   - Skips ads with no landing URL
   - Skips ads where product extraction fails or returns no product name
   - Logs: `⏭️ Skipping ad - no product name found for [url]`
   - Ensures database only contains ads with complete product data
6. **Broken Media Detection**: Automatically skips ads where media failed to load
   - Detects error message: "Sorry, we're having trouble playing this video"
   - Skips broken ads completely (won't scrape or save them)
   - Logs: `⏭️ Skipping ad with failed media`
   - Keeps database clean with only working ads
7. **Two-Layer Ad Inactive Detection System**: Intelligently detects when ads stop running using hybrid approach
   - **Layer 1 (Primary)**: Uses Facebook's own `ad_delivery_status` from Ads Library HTML
     - Extracts "Stopped on [date]" or "Active" status directly from Facebook
     - Instant detection when Facebook provides status
     - Stores exact stop date in `fb_delivery_stop_time`
   - **Layer 2 (Fallback)**: 3-miss disappearance detection
     - Increments `missing_count` for ads not found in daily scrape
     - Marks ads as `is_active=false` after 3 consecutive misses
     - Works even when Facebook doesn't provide delivery status
   - **Hybrid Mode**: Safety override when Facebook says "active" but ad missing 3x
   - **New Fields**: `fb_delivery_status`, `fb_delivery_stop_time`, `detection_method`
   - **API Enhancement**: Added `?is_active=true/false` filter to `/ads` endpoint
   - **Storage**: Both active AND inactive ads stored in database for historical analysis
   - Batch processing for 200k+ ads (20k per batch)
   - See TWO_LAYER_DETECTION_GUIDE.md for full documentation

## Recent Changes (Oct 12, 2025)
1. **Product Price Extraction**: Automatically extracts product prices from landing pages
   - Supports multiple formats: $59, $59.99, $1,099.00, €45, £23.50, 59,99€
   - Detects currency from meta tags or Shopify (USD, EUR, GBP, CAD, AUD, JPY)
   - Handles leading/trailing symbols and EU formats (1.099,00€)
   - Correctly converts cents to dollars for data-price attributes
   - Stored in `product_price` field
   - Logs: `💰 Price: $34.99` during scraping
2. **E-commerce Platform Detection**: Automatically identifies website platform/technology
   - Detects Shopify, Wix, WooCommerce, Squarespace, BigCommerce, WordPress, Magento, PrestaShop, Webflow
   - Analyzes HTML patterns, headers, and meta tags
   - Stored in `platform_type` field (e.g., "shopify", "wix", "custom")
   - **Efficient**: Reuses HTML from product name extraction (no extra HTTP requests)
   - Instagram Spark Ads automatically marked as `platform_type: "instagram"`
   - Logs: `🛒 Platform: Shopify` during scraping
3. **Spark Ad Detection**: Automatically identifies Instagram-based ads (UGC/Spark ads)
   - Detects Instagram URLs in landing_url field
   - Marks as `is_spark_ad: true` in database and API
   - **Skips traffic lookup** for Instagram URLs (saves API calls)
   - Logs: `✨ Spark Ad detected (Instagram) - skipping traffic lookup`
4. **NEW WEIGHTED SCORING FORMULA**: Replaced old rule-based scoring with data-driven formula
   - **Duplicates (45%)**: Creative variant count (shows testing/scaling activity)
   - **Age (35%)**: Days ad has been running (proven longevity)
   - **Traffic (20%)**: Monthly visits (validation metric)
   - Saturating transforms for each metric (diminishing returns)
   - Scores range 0-100, with star ratings (1-5 stars)
   - Automatic rescoring after variant count updates
5. **Product Name Extraction**: Enabled automatic product name extraction
   - Extracts from og:title, page title, and product schema
   - Stored in `product_name` column
   - Logs extraction success/failure during scraping
6. **Integrated SpyFu API**: Replaced SimilarWeb with SpyFu for traffic data collection
   - run_test_scraper.py now uses `app.workers.spyfu_api.get_seo_clicks()`
   - Collects `est_total_visits` (organic + paid clicks estimate)
   - Caches results per domain to avoid duplicate API calls
4. **Fixed main.py errors**: 
   - Removed redis dependency (not installed)
   - Fixed scraper endpoint to use run_test_scraper
   - Fixed syntax errors and type issues

## Previous Changes (Oct 9, 2025)
1. **Fixed Playwright Version**: Updated from 1.47.2 to 1.55.0 in requirements.txt (1.47.2 was not available)
2. **Installed System Dependencies**: 
   - Added Chromium as a system dependency via Nix
   - Installed psycopg2-binary for PostgreSQL support
3. **Configured Playwright**: Updated scrape_tiktok.py to use system Chromium (`/nix/store/.../chromium`) instead of Playwright's downloaded browsers
4. **Server Setup**: Configured workflow to run FastAPI server with uvicorn on port 5000

## Project Architecture

### Tech Stack
- **FastAPI**: Web API framework
- **SQLModel**: ORM for database operations
- **Playwright**: Browser automation for web scraping
- **PostgreSQL**: Primary database (defaults to SQLite if DATABASE_URL not set)
- **Uvicorn**: ASGI server

### Directory Structure
```
app/
  api/main.py                    # FastAPI routes and application
  workers/
    run_test_scraper.py          # Facebook Ads Library scraper (MAIN)
    scrape_tiktok.py             # TikTok scraper (stub)
    scrape_meta.py               # Meta scraper variant
    spyfu_api.py                 # SpyFu API integration
    traffic_estimator.py         # Traffic tier-based estimation
    platform_detector.py         # E-commerce platform detection
  scoring/
    ad_scoring.py                # NEW weighted scoring formula
  models/                        # Business logic models
    angles.py                    # Angle tagging logic
    fingerprint.py               # Product fingerprinting
    scoring.py                   # Opportunity scoring
  db/
    models.py                    # Database models (AdCreative, OpportunityCard)
    repo.py                      # Database session and operations
```

### Key Components
1. **TikTok Scraper** (app/workers/scrape_tiktok.py):
   - Uses Playwright with system Chromium
   - Scrapes TikTok Creative Center for ad data
   - Configured with PLAYWRIGHT_SKIP_VALIDATE_HOST_REQUIREMENTS=true
   - Note: Selectors are placeholders and need updating to match current TikTok DOM

2. **API Server** (app/api/main.py):
   - Serves opportunity cards ranked by score
   - Auto-initializes database and seeds demo data on startup
   - Returns JSON responses with product recommendations

3. **Ad Scoring System** (app/scoring/ad_scoring.py):
   - **Weighted Formula**: Scores ads 0-100 based on three key metrics
     - Duplicate Count (45%): Number of creative variants - indicates active testing/scaling
     - Ad Age (35%): Days running - proves longevity and performance
     - Monthly Visits (20%): Estimated site traffic - validates market demand
   - **Saturating Transforms**: Each metric uses logarithmic/exponential curves for diminishing returns
     - Traffic: saturates at 10M visits (95th percentile)
     - Age: plateau at 120 days, bonus for evergreen ads (>120d)
     - Duplicates: exponential decay with half-life at 5 variants
   - **Star Ratings**: Score converted to 1-5 stars
     - 5 stars: 80-100 (exceptional)
     - 4 stars: 60-79 (strong)
     - 3 stars: 40-59 (decent)
     - 2 stars: 20-39 (weak)
     - 1 star: 0-19 (poor)
   - **Auto-rescoring**: Scores automatically recalculate after variant count updates

4. **Database Models**:
   - `AdCreative`: Stores scraped ad data with platform, caption, video URL, metrics, product_name, product_price, platform_type, is_spark_ad, missing_count
   - `OpportunityCard`: Stores product opportunities with score, price band, recommended geos

5. **Rescan Worker** (app/workers/rescan_ads.py):
   - Daily rescan to detect inactive ads
   - Batch processing (20k ads per batch)
   - Optional delta scan for mid-day refresh
   - Marks ads inactive after 3 consecutive misses

## Environment Variables
- `DATABASE_URL`: PostgreSQL connection string (set by Replit)
- `PLAYWRIGHT_SKIP_VALIDATE_HOST_REQUIREMENTS`: Set to "true" for Nix compatibility
- `SPYFU_API_KEY`: SpyFu API credentials (format: "API_ID:SECRET_KEY" or single key)
- `OPENAI_API_KEY`: OpenAI API key for GPT-5 video analysis (required for AI analyzer)
- `RAPIDAPI_KEY`: RapidAPI key for SimilarWeb (legacy, not currently used)

## Known Issues & Notes
- **LSP Warning**: Type checker shows error on `OpportunityCard.score.desc()` - this is a SQLModel type annotation limitation, code works correctly at runtime
- **TikTok Scraper**: Gets HTTP error when accessing TikTok - expected behavior as TikTok may block automated access. Selectors need updating to match current DOM structure
- **Chromium Path**: Hardcoded to `/nix/store/qa9cnw4v5xkxyip6mb9kxqfq1z4x2dx1-chromium-138.0.7204.100/bin/chromium` - may need updating if Chromium package changes

## Development Workflow
1. Server runs automatically via configured workflow
2. Access API at: http://localhost:5000/health or /opportunities
3. To run scraper manually: `cd product-research-tool-starter && python app/workers/scrape_tiktok.py`

## Future Improvements
- Update TikTok scraper selectors to match current Creative Center DOM
- Add rate limiting and error handling for scraping
- Implement vector embeddings for better product deduplication
- Add ML-based angle tagging to replace rule-based system
