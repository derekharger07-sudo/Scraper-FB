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

## Recent Changes (Oct 12, 2025)
1. **Integrated SpyFu API**: Replaced SimilarWeb with SpyFu for traffic data collection
   - run_test_scraper.py now uses `app.workers.spyfu_api.get_seo_clicks()`
   - Collects `est_total_visits` (organic + paid clicks estimate)
   - Caches results per domain to avoid duplicate API calls
2. **Fixed main.py errors**: 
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
  api/main.py              # FastAPI routes and application
  workers/scrape_tiktok.py # Playwright scraper for TikTok (stub with placeholder selectors)
  models/                  # Business logic models
    angles.py              # Angle tagging logic
    fingerprint.py         # Product fingerprinting
    scoring.py             # Opportunity scoring
  db/
    models.py              # Database models (AdCreative, OpportunityCard)
    repo.py                # Database session and operations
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

3. **Database Models**:
   - `AdCreative`: Stores scraped ad data with platform, caption, video URL, metrics
   - `OpportunityCard`: Stores product opportunities with score, price band, recommended geos

## Environment Variables
- `DATABASE_URL`: PostgreSQL connection string (set by Replit)
- `PLAYWRIGHT_SKIP_VALIDATE_HOST_REQUIREMENTS`: Set to "true" for Nix compatibility
- `SPYFU_API_KEY`: SpyFu API credentials (format: "API_ID:SECRET_KEY" or single key)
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
