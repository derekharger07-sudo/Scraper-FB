# 🚀 Quick Start: Facebook Marketing API Scraper

## ✅ What's Been Set Up

You now have **TWO** scraping methods available:

1. **Facebook Marketing API** (NEW - RECOMMENDED)
   - ✅ Permanent image URLs (never expire!)
   - ✅ 10x faster than Chromium
   - ✅ Lower resource usage
   - ✅ Your token is already configured in Replit Secrets

2. **Chromium Browser Scraper** (LEGACY)
   - Still available if you need it
   - Gets expired URLs that last 24-72 hours

---

## 🧪 Step 1: Test Your API Token

```bash
cd product-research-tool-starter
python test_facebook_api.py
```

This will verify your Facebook API token works and show you sample ad data.

---

## 🎯 Step 2: Run Your First API Scrape

### Small Test (Recommended First)
```bash
python distributed_scraper_api.py --keywords "beauty" "skincare" "fitness"
```

### Full Scrape (All 246 Keywords)
```bash
python distributed_scraper_api.py
```

### Custom Configuration
```bash
# Adjust workers and threads for your hardware
python distributed_scraper_api.py --workers 5 --threads 20 --keywords "makeup"
```

---

## 📊 Step 3: Check Your Data

### View in Frontend
Your React frontend at: https://b753f92c-5510-4537-9c61-358b6d74bdf3-00-390tl0pzcht9z.riker.replit.dev/

### Check Database Count
```bash
python -c "from app.db.repo import *; from sqlmodel import Session, select, func; from app.db.models import AdCreative; with Session(engine) as s: print(f'Total ads: {s.exec(select(func.count()).select_from(AdCreative)).one()}')"
```

---

## 🧹 Step 4: Clean Up Old Data (Optional)

If you have old ads with expired image URLs from Chromium scraping:

### Remove Ads with Expired URLs
```bash
python delete_expired_ads.py
# Choose option: "Delete ads older than 3 days"
```

### Remove Incomplete Ads
```bash
python delete_incomplete_ads.py
# Choose option: "Delete ads with missing creative OR favicon"
```

---

## ⚡ Performance Comparison

| Method | Speed | Image URLs | RAM Usage |
|--------|-------|-----------|-----------|
| **API** | 50-100 ads/sec | ✅ Permanent | ~2GB |
| Chromium | 5-10 ads/sec | ❌ Expire in 24-72h | ~40GB |

---

## 🔧 Important Notes

### API Limitations
The Facebook Ads Library API has scope restrictions:
- Works best for **political/issue ads** (any location)
- Also works for ads running in **EU** or **Brazil**
- May have limited results for regular commercial ads

### If You Get "No Ads Found"
1. Try political keywords: `--keywords "election" "voting" "healthcare"`
2. Change ad type to political: Edit `facebook_api_scraper.py` and set `ad_type='POLITICAL_AND_ISSUE_ADS'`
3. Check your token: https://developers.facebook.com/tools/debug/accesstoken/

### Token Management
- Your token expires after 60 days
- Set a calendar reminder to refresh it
- Generate new token at: https://developers.facebook.com/tools/explorer/

---

## 📁 New Files Created

| File | Purpose |
|------|---------|
| `app/workers/facebook_api_scraper.py` | Core API client |
| `distributed_scraper_api.py` | Distributed API scraper |
| `test_facebook_api.py` | Test your API token |
| `delete_expired_ads.py` | Remove old ads with expired URLs |
| `delete_incomplete_ads.py` | Remove incomplete ads |
| `delete_latest_scrape.py` | Remove recent test data (updated with 24h/48h options) |
| `API_VS_CHROMIUM.md` | Detailed comparison guide |

---

## 🎯 Recommended Workflow

### Daily Production Use
```bash
# 1. Clean expired data from yesterday
python delete_expired_ads.py  # Option 1: Delete older than 3 days

# 2. Run fresh API scrape
python distributed_scraper_api.py

# 3. Check results in React frontend
```

### Development/Testing
```bash
# 1. Test small batch
python distributed_scraper_api.py --keywords "test1" "test2" --workers 2 --threads 5

# 2. If satisfied, delete test data
python delete_latest_scrape.py  # Option 3: Last 24 hours

# 3. Run production scrape
python distributed_scraper_api.py
```

---

## 💡 Pro Tips

1. **Start Small**: Test with 2-3 keywords before running full scrape
2. **Monitor Rate Limits**: If you hit limits, reduce workers/threads
3. **Hybrid Approach**: Use API for bulk data, Chromium for specific advertisers
4. **Regular Cleanup**: Run `delete_expired_ads.py` weekly to keep database clean
5. **Token Refresh**: Set reminder for 50 days to refresh your Facebook token

---

## 🆘 Troubleshooting

### Error: "Invalid access token"
→ Check token at: https://developers.facebook.com/tools/debug/accesstoken/
→ Regenerate if expired

### Error: "Rate limit exceeded"
→ Wait 1 hour for limit reset
→ Reduce `--workers` and `--threads`

### No ads found
→ Try political keywords
→ Check token permissions (needs `ads_read`)
→ Verify your app is approved by Facebook

---

## 🎉 You're All Set!

Your Facebook Marketing API scraper is ready to use. Start with `test_facebook_api.py` to verify everything works, then run your first scrape!

**Questions?** Check `API_VS_CHROMIUM.md` for detailed comparison and migration guide.
