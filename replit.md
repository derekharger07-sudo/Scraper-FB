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
-   **Smart Spam & Quality Filters**: Automatically skips login/error pages, Facebook landing pages (lead forms, instant experiences), romance/fantasy novel ads (based on advertiser and keywords), mobile app store ads, and ads without extractable product information or broken media.
-   **Distributed Facebook Ad Scraper**: High-performance parallel scraping architecture with 5 workers, 10 threads each, incorporating deduplication and thread-safe retry logic.
-   **GPT-5 AI Video Analyzer**: Extracts frames and performs OCR from ad videos, then uses GPT-5 for multimodal analysis of emotions, scene types, product focus, and creative structure.
-   **Advertiser Favicon Extraction**: Scrapes and stores the advertiser's profile image.
-   **Two-Layer Ad Inactive Detection System**: Combines Facebook's `ad_delivery_status` with a 3-miss disappearance detection fallback to accurately determine ad activity.
-   **Product Price Extraction**: Automatically extracts product prices in various formats and currencies.
-   **E-commerce Platform Detection**: Identifies platforms like Shopify, Wix, WooCommerce, etc. Uses 2-tier detection:
    1. **HTML-based detection** (most accurate) - analyzes HTML patterns, headers, meta tags when page loads successfully
    2. **URL-only fallback** (fast, no HTTP request) - detects platforms from URL patterns (myshopify.com, wixsite.com, etc.) when pages timeout
    3. Instagram Spark Ads are also identified
-   **Weighted Scoring Formula**: Replaces rule-based scoring with a data-driven approach, combining Duplicate Count (45%), Ad Age (35%), and Monthly Visits (20%) with saturating transforms, producing a 0-100 score and star rating.
-   **Product Name Extraction**: Confidence-scored extraction system that **never skips ads** - always extracts a product name. Uses 8-priority detection chain:
    1. **H1 tag** (100% confidence - most accurate)
    2. **Meta og:title** (90% confidence)
    3. **Meta name=title** (85% confidence)
    4. **Twitter title** (85% confidence)
    5. **Itemprop name** (80% confidence)
    6. **Page title tag** (70% confidence)
    7. **Attribute selectors** (60% confidence - data-product-title, .product-name, etc.)
    8. **Backup headings** (50% confidence - h2, h3)
    
    Automatic cleanup removes branding suffixes ("| Official Site", "– Shop", brand names). Multi-level fallback ensures extraction: URL path → path segment → domain name. Never returns None - guarantees product name for every ad.
-   **Playwright Configuration**: Uses a system-wide Chromium installation for scraping, ensuring compatibility and stability. Implements performance optimizations:
    - **20-second timeout** (configurable via PAGE_TIMEOUT env var)
    - **Automatic retry logic** (2 attempts with 1s delay between retries)
    - **Resource blocking** (blocks images, fonts, media, stylesheets to speed up loading)
    - **DOMContentLoaded wait mode** (scrapes as soon as HTML is ready, without waiting for ads/trackers)
    - **URL-based fallback extraction** (extracts product names from URL even if page fails to load)

### Feature Specifications
-   API endpoints for health checks and product opportunity cards.
-   Automatic detection and filtering of irrelevant or low-quality ads.
-   Comprehensive ad creative analysis, including video content.
-   Accurate tracking of ad activity status.
-   Detailed product information extraction (name, price, platform).
-   Dynamic scoring and ranking of product opportunities.

### System Design Choices
-   **Modular Architecture**: Organized into `api`, `workers`, `scoring`, `models`, and `db` directories for clear separation of concerns.
-   **Database Models**: `AdCreative` for raw ad data and `OpportunityCard` for processed, scored product opportunities.
-   **Rescan Worker**: A daily worker (`rescan_ads.py`) for detecting inactive ads and maintaining data freshness.

## External Dependencies
-   **PostgreSQL**: Primary database for data storage.
-   **Playwright**: For browser automation and web scraping (e.g., TikTok Creative Center, Facebook Ads Library).
-   **SpyFu API**: For retrieving estimated website traffic and SEO data.
-   **OpenAI API (GPT-5)**: For advanced AI-powered video and creative analysis.
-   **Pytesseract, OpenCV-Python, Pillow**: For OCR and image/video processing within the AI video analyzer.
-   **Uvicorn**: ASGI server to run FastAPI.