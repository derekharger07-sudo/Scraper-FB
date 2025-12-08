# Proxy Setup Guide

## Step 1: Prepare Your Proxy List

Your proxies should be in this format:
```
http://username:password@proxy-ip-1:port1
http://username:password@proxy-ip-2:port2
http://username:password@proxy-ip-3:port3
```

For SOCKS5:
```
socks5://username:password@proxy-ip:port
```

## Step 2: Store as Environment Secret

In Replit, go to **Secrets** and add:

**Key:** `PROXIES_LIST`

**Value:** (comma-separated list of all 50 proxies)
```
http://user1:pass1@1.2.3.4:8080,http://user2:pass2@5.6.7.8:8080,http://user3:pass3@9.10.11.12:8080,...
```

## Step 3: Use in Your Scraper

### Option A: Quick Integration (Facebook API Scraper)

```python
from config.proxy_manager import init_proxy_manager

# Initialize proxy manager at startup
proxy_manager = init_proxy_manager(
    rotate_every_n_ads=50,      # Rotate after 50 ads
    rotate_every_n_minutes=5,    # Or after 5 minutes
    rotate_on_error=True         # Rotate on error
)

# In your scraping loop:
api = FacebookAdAPI()
response = requests.get(
    url,
    params=params,
    proxies=proxy_manager.get_proxy_dict()  # Use current proxy
)

# After scraping each ad:
proxy_manager.record_ad()

# On error:
try:
    # scraping logic
except Exception as e:
    proxy_manager.record_error(str(e))
```

### Option B: Manual Rotation

```python
from config.proxy_manager import get_proxy_manager

manager = get_proxy_manager()

# Get current proxy
current = manager.get_current_proxy()

# Check if should rotate
if manager.should_rotate()[0]:
    new_proxy = manager.rotate("Time threshold reached")

# Get stats
stats = manager.stats()
print(f"Using proxy {stats['current_proxy_index']}/{stats['total_proxies']}")
```

## Rotation Thresholds

Choose based on your scraping intensity:

| Use Case | ADS/Proxy | Time/Proxy |
|----------|-----------|-----------|
| Light (API only) | 500-1000 | 10 min |
| Medium (+ enrichment) | 50-100 | 3-5 min |
| Heavy (+ full analysis) | 10-20 | 2-3 min |

## Testing

```bash
# Test proxy loading
python -c "from config.proxy_manager import get_proxy_manager; m = get_proxy_manager(); print(f'Loaded {len(m.proxies)} proxies')"
```

## Environment Variable Format

All on ONE line (comma-separated):
```
PROXIES_LIST=http://user1:pass1@ip1:port1,http://user2:pass2@ip2:port2,http://user3:pass3@ip3:port3,...
```

Don't use line breaks or quotes around individual proxies.
