# Product Research Tool - Project Documentation

## Overview
This project is a Product Research Tool designed to discover and analyze product/SKU intelligence by scraping ad data from platforms like TikTok's Creative Center and Facebook. It aims to identify promising product opportunities by applying intelligent filters and scoring ads based on various metrics, providing actionable insights for businesses to identify trending products and market gaps. The tool focuses on delivering clear, actionable product opportunity cards with intelligent scoring and filtering.

## User Preferences
- MUST use SpyFu API for traffic data - never switch to SimilarWeb without explicit request
- SpyFu integration is non-negotiable even if API has issues
- Google Trends interface should focus on timeseries graph visualization showing search volume over time

## System Architecture
The application is built with FastAPI for the web API, SQLModel as the ORM, and Playwright for web scraping. PostgreSQL is used as the primary database.

### UI/UX Decisions
The system focuses on providing clear, actionable product opportunity cards. Ads are scored and categorized with star ratings (1-5 stars) based on a weighted formula. Filters are implemented to ensure only high-quality, relevant product ads are displayed. 

**Google Trends Dashboard** (Updated Nov 28, 2025):
- Clean Google Trends-style interface for keyword search volume tracking
- Shows 12-month historical data with timeseries graph visualization
- Category-based trending support: Arts & Entertainment, Business, Computers & Electronics, Finance, Food & Drink, Gaming, Health & Fitness, and more
- Filters for country (US, GB, CA, AU, DE, FR), time range (1-day to 12-month), and trending categories
- Focus on visual interest-over-time graph showing search volume trends
- Default keyword set to "winter" for easy demonstration
- Supports both keyword-based and category-based trend searches

### Technical Implementations
-   **Facebook Marketing API Scraper**: Integrates with Facebook Graph API v21.0 for scraping ads with permanent image URLs, using a parallel architecture.
-   **TikTok Creative Center API Scraper**: Uses RapidAPI for scraping TikTok trending ads, extracting comprehensive metadata and media assets.
-   **Smart Spam & Quality Filters**: Automatically filters out irrelevant ads (e.g., login pages, romance novels, mobile app stores, ads without product info) using keyword and structural analysis.
-   **Advertiser Deep Scraping (Optional)**: Can scrape all ads from an advertiser's Facebook Ad Library profile using their numeric `page_id`.
-   **Product-First Page Type Detection (V2)**: A 4-layer cascading system to detect product, survey, or advertorial pages, prioritizing structural product detection.
-   **Ad Creative Image Detection**: Extracts real ad images, excluding favicons and logos, using URL patterns and CSS classes.
-   **Advertiser Favicon Extraction**: Multi-strategy extraction of advertiser profile pictures.
-   **Two-Layer Ad Inactive Detection System**: Combines Facebook's status with a disappearance detection fallback.
-   **Product Price & E-commerce Platform Detection**: Automatically extracts prices and identifies platforms like Shopify, Wix, WooCommerce.
-   **Weighted Scoring Formula**: Data-driven scoring (0-100) and star rating based on Duplicate Count, Ad Age, and Monthly Visits.
-   **URL-Based Product Name Extraction**: Extracts product names directly from URL patterns, cleaning slugs and filtering garbage parameters.
-   **Optimized Page Loading**: Configurable timeouts, resource blocking for faster loads, and retry logic.
-   **Root Domain Extraction**: Extracts root domains from URLs for external API calls.
-   **Trustpilot Integration**: Extracts Trustpilot ratings and review counts using ScrapingBee API.
-   **Cascading Supplier Detection Funnel**: Identifies suppliers like CJ Dropshipping, DSers, Printful, and Printify by scanning HTML.
-   **Google Trends Integration (SearchAPI)**: Provides real-time category and keyword trend tracking with 12-month historical data and interest-over-time visualization. Now supports category-based trending for market insights without keyword queries.

### Feature Specifications
-   API endpoints for health checks and product opportunity cards.
-   Automatic detection and filtering of irrelevant or low-quality ads.
-   Comprehensive ad creative analysis.
-   Accurate tracking of ad activity status.
-   Detailed product information extraction (name, price, platform).
-   Dynamic scoring and ranking of product opportunities.
-   Real-time keyword intelligence dashboard with Google Trends-style graph visualization.
-   Category-based trend analysis for market research and insights.

### System Design Choices
-   **Modular Architecture**: Organized into `api`, `workers`, `scoring`, `models`, and `db` directories.
-   **Database Models**: `AdCreative` for raw data, `OpportunityCard` for processed data.
-   **Rescan Worker**: Daily worker for detecting inactive ads.
-   **Database Schema Compatibility**: NOT NULL columns have database-level defaults for backward compatibility.
-   **API Timeout Optimization**: 60-second timeout for SearchAPI calls to accommodate longer response times on complex queries.
-   **Flexible Trend Search**: Supports both keyword-based searches (when keyword provided) and category-based trends (when using category ID).

## Recent Changes (Dec 2, 2025)
### Frontend Switched to PyTrends (FREE)
- **Main Keyword Intelligence Graph**: Now powered by PyTrends API (completely free)
  - Removed SearchAPI/DataForSEO dependency for main graph
  - Green trend line indicates free PyTrends data
  - Simplified filters: Country + Timeframe (removed category filter)
  - Displays 52 weekly data points for selected timeframe

### DataForSEO & PyTrends Integration
- **DataForSEO API**: Added 3 new endpoints for Google Trends data with historical depth
  - `/api/dataforseo/google-trends/hourly-7days` - ~52 hourly data points (last 7 days) - real-time tracking
  - `/api/dataforseo/google-trends/5year` - 262 weekly data points (5-year historical)
  - `/api/dataforseo/google-trends/custom` - custom date range with up to 262 weekly points
- **PyTrends Integration**: FREE Google Trends API with 3 endpoints
  - `/api/pytrends/interest-over-time` - ~52 weekly points (12-month history) - now used on main graph
  - `/api/pytrends/interest-by-region` - regional interest breakdown (countries/US states)
  - `/api/pytrends/related-queries` - top 25 + rising 10 related search queries

### API Comparison
| Endpoint | Data Points | Time Range | Cost | Granularity |
|----------|-----------|-----------|------|-------------|
| DataForSEO Hourly | ~52 | Last 7 days | Paid | Hourly |
| DataForSEO 5-Year | 262 | Full 5 years | Paid | Weekly |
| DataForSEO Custom | 262 | Any range | Paid | Weekly |
| PyTrends (Free) | 52 | 12 months | FREE | Weekly |
| SearchAPI | 53 | 12 months | Paid | Weekly |

### Previous Updates (Nov 28, 2025)
- Updated SearchAPI integration to support category-based trending
- Modified `/api/google-trends/timeseries` to use category parameter
- Increased SearchAPI timeout from 30s → 60s
- Redesigned Keyword Intelligence tab with Google Trends interface
- Added category filter controls with 15+ trending categories

## External Dependencies
-   **PostgreSQL**: Primary database.
-   **Facebook Marketing API**: For Facebook ad data.
-   **RapidAPI (TikTok Creative Center API)**: For TikTok ad data.
-   **Playwright**: For web scraping and browser automation.
-   **SpyFu API**: For website traffic and SEO data.
-   **OpenAI API (GPT-5)**: For AI-powered video and creative analysis.
-   **Pytesseract, OpenCV-Python, Pillow**: For OCR and image/video processing.
-   **Uvicorn**: ASGI server.
-   **ScrapingBee API**: For Trustpilot integration.
-   **SearchAPI**: For Google Trends data - now supports category-based trending for market research.
-   **Chart.js**: For Google Trends-style graph visualization in frontend.
