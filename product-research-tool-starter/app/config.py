import os

# Browser configuration
CHROMIUM_BIN = os.getenv(
    "CHROMIUM_BIN",
    "/nix/store/qa9cnw4v5xkxyip6mb9kxqfq1z4x2dx1-chromium-138.0.7204.100/bin/chromium"
)

# Database configuration
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///dev.db")

# Scraping configuration
SEARCH_QUERIES = ["leggings", "supplements", "gaming chair"]
COUNTRIES = ["US"]
MAX_ADS_PER_QUERY = 100
