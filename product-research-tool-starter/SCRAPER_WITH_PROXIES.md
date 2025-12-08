# Using Proxies with Facebook Scraper

## Quick Start - Add Proxy Rotation to Your Scraper

### Option 1: Update Facebook API Scraper (Recommended)

```python
# In app/workers/facebook_api_scraper.py

from config.proxy_manager import init_proxy_manager

# At the top of scrape_keyword_with_api() function:
proxy_manager = init_proxy_manager(
    rotate_every_n_ads=50,      # Rotate after 50 ads
    rotate_every_n_minutes=5,   # Or every 5 minutes
    rotate_on_error=True        # Rotate on error
)

# Inside the API request loop:
api_ads = api.search_ads(
    search_terms=keyword,
    ad_reached_countries='US',
    ad_active_status='ALL',
    ad_type='ALL',
    media_type='ALL',
    limit=limit
)

# After each ad is processed:
for ad in api_ads:
    # ... process ad ...
    proxy_manager.record_ad()  # Track usage
    
    # Check if should rotate
    if proxy_manager.should_rotate()[0]:
        proxy_manager.rotate("Threshold reached")
```

### Option 2: Manual Proxy Usage

```python
from config.proxy_manager import get_proxy_manager
import requests

manager = get_proxy_manager()

# Get proxy for current request
response = requests.get(
    url,
    params=params,
    proxies=manager.get_proxy_dict()  # Auto-includes current proxy
)

# After successful ad scrape:
manager.record_ad()

# On error:
if response.status_code >= 400:
    manager.record_error(f"HTTP {response.status_code}")
```

## Configuration

**Default Settings (optimal for medium scraping):**
- Rotate every 50 ads
- Rotate every 5 minutes
- Auto-rotate on errors

**For Light Scraping (API only):**
```python
proxy_manager = init_proxy_manager(
    rotate_every_n_ads=500,     # Less frequent rotation
    rotate_every_n_minutes=10,
    rotate_on_error=True
)
```

**For Heavy Scraping (with enrichment):**
```python
proxy_manager = init_proxy_manager(
    rotate_every_n_ads=25,      # More frequent rotation
    rotate_every_n_minutes=2,
    rotate_on_error=True
)
```

## Monitoring

```python
from config.proxy_manager import get_proxy_manager

manager = get_proxy_manager()

# Get stats
stats = manager.stats()
print(f"Proxy: {stats['current_proxy_index']}/{stats['total_proxies']}")
print(f"Ads scraped: {stats['ads_scraped_with_current']}")
print(f"Time since rotation: {stats['time_since_rotation']:.1f} minutes")
print(f"Should rotate: {stats['should_rotate']}")
```

## Files Setup

- `config/proxies.txt` - 50 proxies (one per line)
- `config/proxy_manager.py` - Rotation manager
- `config/proxies_template.py` - Config loader utility

All proxies are ready to use!
