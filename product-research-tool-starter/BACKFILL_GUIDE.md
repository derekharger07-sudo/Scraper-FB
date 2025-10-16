# 🔄 Advertiser Ad Portfolio Backfill Guide

## What Is This?

The backfill script extracts **all advertiser page_ids** from your existing 1,300 ads and scrapes their **complete ad portfolios** from Facebook Ad Library.

This is a **one-time operation** to enrich your database with historical data.

---

## 🎯 What It Does

1. **Queries your database** → Finds all 1,300 existing ads
2. **Extracts advertiser URLs** → Gets unique advertisers (e.g., ~100-300 unique brands)
3. **Converts to page_ids** → Extracts Facebook page IDs from URLs
4. **Scrapes Ad Library** → Visits each advertiser's Ad Library page
5. **Extracts all their ads** → Scrapes 5-30 ads per advertiser
6. **Saves to database** → Adds new ads, skips duplicates

**Expected result:** 1,300 ads → 3,000-5,000 ads

---

## 📋 Prerequisites

**Before running:**
1. ✅ Scraper is working (you've tested it successfully)
2. ✅ Database has ~1,300 ads (from previous scrapes)
3. ✅ Python environment is set up (Playwright installed)

---

## 🚀 How to Run

### Step 1: Review Configuration (Optional)

Open `backfill_advertiser_ads.py` and check lines 33-35:

```python
MAX_ADVERTISERS = None  # Set to 50 for testing, None for all
VERBOSE = True          # Set to False to reduce output
```

**For testing:**
- Set `MAX_ADVERTISERS = 50` → Scrapes only 50 advertisers (~250 ads, 5-10 mins)

**For full backfill:**
- Set `MAX_ADVERTISERS = None` → Scrapes all advertisers (~3,000+ ads, 30-60 mins)

---

### Step 2: Run the Backfill Script

**On Windows:**
```bash
python backfill_advertiser_ads.py
```

**On Mac/Linux:**
```bash
python3 backfill_advertiser_ads.py
```

---

## 📊 Expected Output

```
================================================================================
🔄 ADVERTISER AD PORTFOLIO BACKFILL SCRIPT
================================================================================

⚠️  This is a ONE-TIME backfill script
⚠️  It will scrape ALL ads from advertisers in your database

📊 Step 1: Extracting advertiser URLs from database...
   Found 1357 total ads in database
   ✅ Found 187 unique advertisers

🎯 Step 2: Scraping ads from 187 advertisers...
   (This may take 10-30 minutes)

[1/187] 🏢 Dog Friendly Co. (page_id: dogfriendlyco)
🎯 Scraping ALL ads from advertiser: Dog Friendly Co. (page_id: dogfriendlyco)
  ✅ Ads loaded for Dog Friendly Co.
  📥 Found 8 ads (total: 8)
  📥 Found 12 ads (total: 20)
  ✅ Scraped 20 total ads from Dog Friendly Co.
   ✅ Saved 18 new ads (2 duplicates skipped)

[2/187] 🏢 Blissy (page_id: blissy)
...
```

---

## ⏱️ How Long Will It Take?

| Advertisers | Estimated Time | Estimated Ads |
|-------------|----------------|---------------|
| 50 | 5-10 minutes | 250-500 |
| 100 | 10-20 minutes | 500-1,000 |
| 200+ | 30-60 minutes | 2,000-5,000 |

**Note:** Facebook may rate-limit if you scrape too fast. The script includes delays to prevent this.

---

## ✅ After Completion

Check your database:

```python
# Count total ads
SELECT COUNT(*) FROM adcreative;

# Count ads by advertiser
SELECT account_name, COUNT(*) as ad_count
FROM adcreative
GROUP BY account_name
ORDER BY ad_count DESC
LIMIT 20;
```

You should see:
- ✅ 2x-5x more ads than before
- ✅ Multiple ads per advertiser (5-30 each)
- ✅ Complete ad portfolios for each brand

---

## 🔧 Troubleshooting

### Issue: "No advertisers found in database"
**Fix:** Your database is empty or advertiser URLs are missing. Run the main scraper first.

### Issue: "Timeout errors"
**Fix:** Normal if Facebook is slow. Script will continue with next advertiser.

### Issue: "Too slow"
**Fix:** Set `MAX_ADVERTISERS = 50` to test on a smaller subset first.

---

## ⚠️ Important Notes

1. **This is a ONE-TIME script** → Not integrated into main scraper
2. **Duplicates are skipped** → Won't create duplicate ads in database
3. **Can be stopped/restarted** → Just run again, it will skip duplicates
4. **Delete after use** → This is temporary, delete `backfill_advertiser_ads.py` when done

---

## 🗑️ After Completion

**Recommended:** Delete the backfill script to avoid confusion:

```bash
# Windows
del backfill_advertiser_ads.py

# Mac/Linux
rm backfill_advertiser_ads.py
```

The main scraper (`distributed_scraper.py`) already has advertiser scraping built-in, so you won't need this script again.

---

## 📈 Expected Database Growth

**Before backfill:** 1,357 ads  
**After backfill:** 3,000-5,000 ads

**Breakdown:**
- Original ads: 1,357
- New ads from backfill: ~2,000-4,000
- Duplicates skipped: ~500-1,000

---

**Ready to run? Just execute:**
```bash
python backfill_advertiser_ads.py
```

🚀 **Happy backfilling!**
