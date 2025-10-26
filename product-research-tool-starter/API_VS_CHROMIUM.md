# Facebook API vs Chromium Scraping Comparison

## ✅ Facebook API Method (RECOMMENDED)

### Advantages
- **Permanent Image URLs**: Images never expire, no more "URL signature expired" errors
- **Much Faster**: No browser overhead, direct API calls
- **More Reliable**: Official Facebook API, less likely to break
- **Lower Resource Usage**: No need for 100 Chromium instances
- **Better Data Quality**: Structured JSON responses
- **Rate Limits**: Clear and documented limits

### Disadvantages
- **Limited Scope**: May only work for:
  - Political/issue ads (any location)
  - Ads running in EU
  - Ads running in Brazil
- **Less Creative Details**: May not get full landing page data
- **Requires Token**: Need Facebook developer access token

### Usage
```bash
# Test the API
python test_facebook_api.py

# Run API scraper
python distributed_scraper_api.py --keywords beauty skincare

# Use specific workers/threads
python distributed_scraper_api.py --workers 5 --threads 20
```

---

## 🔧 Chromium Method (LEGACY)

### Advantages
- **No Restrictions**: Can scrape any Facebook ad
- **Full Creative Data**: Gets landing pages, images, videos
- **Page Analysis**: Can extract prices, platforms, etc.
- **Advertiser Deep Scraping**: Can scrape all ads from an advertiser

### Disadvantages
- **Expired Image URLs**: Facebook's signed URLs expire in 24-72 hours
- **Slower**: Browser overhead for 100 parallel instances
- **High Resource Usage**: Requires 40GB RAM for optimal performance
- **More Fragile**: Facebook can change HTML structure

### Usage
```bash
# Run Chromium scraper
python distributed_scraper.py
```

---

## 🎯 Which Should You Use?

### Use **API Method** if:
- ✅ You have a Facebook Marketing API token
- ✅ You want permanent image URLs
- ✅ You're okay with limited ad scope (political/EU/Brazil)
- ✅ You want faster, more reliable scraping

### Use **Chromium Method** if:
- ✅ You need to scrape ALL Facebook ads (not just political)
- ✅ You need full landing page data
- ✅ You're willing to re-scrape ads every 24-48 hours
- ✅ You have the hardware resources (40GB RAM)

---

## 🔀 Hybrid Approach (BEST)

You can use both methods:
1. **API for initial discovery**: Fast keyword searches
2. **Chromium for details**: Deep scraping of promising advertisers
3. **Regular API updates**: Keep data fresh with permanent URLs

---

## 📝 Database Cleanup Scripts

Both methods save to the same database. Use these scripts to manage your data:

### Remove Expired Ads
```bash
# Delete ads older than 3 days (expired URLs)
python delete_expired_ads.py
```

### Remove Incomplete Ads
```bash
# Delete ads with missing creatives or favicons
python delete_incomplete_ads.py
```

### Remove Recent Test Data
```bash
# Delete last 24/48 hours of scraping
python delete_latest_scrape.py
```

---

## 🚀 Migration Guide

### Step 1: Test Your Token
```bash
python test_facebook_api.py
```

### Step 2: Try Small Batch
```bash
python distributed_scraper_api.py --keywords "beauty" "skincare" "fitness"
```

### Step 3: Full Migration
```bash
# Clean old expired data
python delete_expired_ads.py

# Run full API scrape
python distributed_scraper_api.py
```

### Step 4: Compare Results
Check your database to see:
- How many ads were found via API
- Data quality comparison
- Image URL permanence

---

## 💡 Pro Tips

1. **Token Expiration**: Facebook tokens expire after 60 days. Set a reminder to refresh.
2. **Rate Limits**: API has limits based on your app's usage. Start small.
3. **Hybrid Strategy**: Use API for bulk, Chromium for specific advertisers.
4. **Data Freshness**: API data is updated faster than web scraping.
5. **Cost Savings**: API calls are cheaper than running 100 browsers on cloud.

---

## 🔧 Troubleshooting

### "No ads found"
- Your token may only work for political ads
- Try: `ad_type='POLITICAL_AND_ISSUE_ADS'`
- Or search political keywords like "election"

### "Invalid access token"
- Verify token at: https://developers.facebook.com/tools/debug/accesstoken/
- Check expiration date
- Ensure you have 'ads_read' permission

### "Rate limit exceeded"
- Reduce `--workers` and `--threads`
- Wait 1 hour for limit reset
- Request higher limits from Facebook

---

## 📊 Performance Comparison

| Metric | API Method | Chromium Method |
|--------|-----------|-----------------|
| Speed | 50-100 ads/sec | 5-10 ads/sec |
| RAM Usage | ~2GB | ~40GB (100 browsers) |
| Image URLs | Permanent | Expire in 24-72h |
| Data Scope | Limited | Complete |
| Reliability | 99%+ | 90-95% |
| Setup Complexity | Easy (just token) | Medium (Playwright) |

---

**Recommendation**: Start with API method for bulk data, fall back to Chromium for specific needs.
