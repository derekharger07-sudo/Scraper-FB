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
-   **Smart Page Classification System**: Priority-based multi-signal detection system that classifies landing pages into four types:
    -   **Product Pages (Priority 1)**: Detected first using 4 strong signals - purchase intent (add to cart, buy now), product metadata (og:type=product, JSON-LD schema), single-product heuristics (one H1, 1-3 cart buttons), and product URL/layout patterns. Requires 2+ signals to prevent false positives.
    -   **Advertorial Pages (Priority 2)**: Detects story-driven, long-form promotional pages using 6 signals - word count (>600), storytelling keywords (3+), absence of e-commerce elements, article-style headings, disclosure indicators, and text-heavy layout. Requires 2+ signals. Extracts headline/H1 as product_name. Always saved to database.
    -   **Collection Pages (Priority 3)**: Detects catalog/category pages with **mandatory 5+ product links** plus supporting signals (collection keywords, grid layouts, URL patterns). Extracts meaningful titles from H1/H2/banner text instead of "N/A".
    -   **Quiz/Funnel Pages (Priority 4)**: Uses 4-signal analysis (URL keywords, visible text, script components, structural heuristics) to detect quiz and onboarding funnels. Requires 2+ signals.
    -   All detection functions are non-destructive (preserve HTML/scripts for downstream checks).
-   **Smart Spam & Quality Filters**: Automatically skips login/error pages, Facebook landing pages (lead forms, instant experiences), romance/fantasy novel ads (based on advertiser and keywords), mobile app store ads, and ads without extractable product information or broken media.
-   **Distributed Facebook Ad Scraper**: High-performance parallel scraping architecture with 5 workers, 10 threads each, incorporating deduplication and thread-safe retry logic.
-   **GPT-5 AI Video Analyzer**: Extracts frames and performs OCR from ad videos, then uses GPT-5 for multimodal analysis of emotions, scene types, product focus, and creative structure.
-   **Advertiser Favicon Extraction**: Scrapes and stores the advertiser's profile image.
-   **Two-Layer Ad Inactive Detection System**: Combines Facebook's `ad_delivery_status` with a 3-miss disappearance detection fallback to accurately determine ad activity.
-   **Product Price Extraction**: Automatically extracts product prices in various formats and currencies.
-   **E-commerce Platform Detection**: Identifies platforms like Shopify, Wix, WooCommerce, etc., by analyzing HTML patterns. Instagram Spark Ads are also identified.
-   **Weighted Scoring Formula**: Replaces rule-based scoring with a data-driven approach, combining Duplicate Count (45%), Ad Age (35%), and Monthly Visits (20%) with saturating transforms, producing a 0-100 score and star rating.
-   **Product Name Extraction**: Comprehensive multi-method extraction using 14+ selectors (h1-h4, meta tags, data attributes, itemprop), with generous 20s page load timeout and async content waits (`networkidle` + element wait) for slow-loading SPA/React/Shopify sites. Includes Shopify-specific JavaScript, page title, and URL-based fallback extraction as last resort (e.g., `/products/cool-gadget` → "Cool Gadget"). Smart title filter allows mixed shopping/verification content to prevent false negatives from Cloudflare challenges.
-   **Playwright Configuration**: Uses a system-wide Chromium installation for scraping, ensuring compatibility and stability.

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