# 🌩️ Cloudflare R2 Setup Guide

Complete guide to set up Cloudflare R2 for permanent ad media storage.

---

## 🎯 Why Cloudflare R2?

**Problem:** Facebook ad image/video URLs expire in 24-72 hours  
**Solution:** Download and store media permanently in Cloudflare R2

**Benefits:**
- ✅ Permanent URLs that never expire
- ✅ Fast global CDN delivery
- ✅ $0 egress fees (unlike AWS S3)
- ✅ S3-compatible API
- ✅ ~$10-20/month for 100GB storage

---

## 📦 Step 1: Create Cloudflare R2 Bucket

### 1.1 Sign Up for Cloudflare
1. Go to https://dash.cloudflare.com
2. Create account or log in
3. Navigate to **R2** in the left sidebar

### 1.2 Create Bucket
1. Click **"Create bucket"**
2. **Bucket name**: `fb-ad-media` (or your choice)
3. **Location**: Auto (or choose region)
4. Click **"Create bucket"**

---

## 🔑 Step 2: Generate API Credentials

### 2.1 Create API Token
1. In R2 dashboard, click **"Manage R2 API Tokens"**
2. Click **"Create API Token"**
3. **Token name**: `fb-scraper-token`
4. **Permissions**: 
   - ✅ Object Read & Write
   - ✅ Admin Read & Write (optional, for bucket management)
5. **TTL**: Never expire (or your preference)
6. Click **"Create API Token"**

### 2.2 Save Credentials
You'll see these values **once** - save them:

```
Access Key ID: xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
Secret Access Key: yyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyy
```

### 2.3 Get Account ID
1. Go to R2 dashboard
2. Look at the URL: `https://dash.cloudflare.com/{ACCOUNT_ID}/r2/overview`
3. Copy your **Account ID** (8-character hex string)

---

## 🌍 Step 3: Configure Public Access (Optional but Recommended)

To serve images publicly via CDN:

### 3.1 Connect Custom Domain
1. In your bucket settings, click **"Settings"**
2. Click **"Connect Domain"**
3. Enter your domain (e.g., `cdn.yourdomain.com`)
4. Follow DNS configuration instructions

### 3.2 Or Use R2.dev Subdomain
1. In bucket settings, enable **"Public Access"**
2. Click **"Allow Access"** on R2.dev subdomain
3. Your public URL: `https://pub-xxxxx.r2.dev`

**Recommended:** Use custom domain for professional URLs!

---

## ⚙️ Step 4: Configure RunPod Environment Variables

Add these to your **RunPod Pod** environment variables:

```bash
# Get these from Step 2
R2_ACCOUNT_ID=your_8_char_account_id
R2_ACCESS_KEY_ID=your_access_key_id_here
R2_SECRET_ACCESS_KEY=your_secret_access_key_here

# Bucket name from Step 1
R2_BUCKET_NAME=fb-ad-media

# Public URL from Step 3 (if configured)
R2_PUBLIC_URL=https://cdn.yourdomain.com
# OR if using R2.dev:
# R2_PUBLIC_URL=https://pub-xxxxx.r2.dev
```

**In RunPod Console:**
1. Go to your pod
2. Click **"Edit"** → **"Environment Variables"**
3. Add each variable above
4. Save and restart pod

---

## 🧪 Step 5: Test Your Setup

### 5.1 Test from RunPod

SSH into your RunPod pod:

```bash
ssh root@{POD_ID}.proxy.runpod.net
cd /app
```

Test R2 connection:

```python
python3 << EOF
import os
import boto3

s3 = boto3.client(
    's3',
    endpoint_url=f"https://{os.getenv('R2_ACCOUNT_ID')}.r2.cloudflarestorage.com",
    aws_access_key_id=os.getenv('R2_ACCESS_KEY_ID'),
    aws_secret_access_key=os.getenv('R2_SECRET_ACCESS_KEY')
)

# List buckets
response = s3.list_buckets()
print("✅ Connected! Buckets:", [b['Name'] for b in response['Buckets']])
EOF
```

### 5.2 Run Scraper with R2

```bash
# Run Facebook API scraper (automatically uploads to R2)
python distributed_scraper_api.py --keywords "skincare"

# Check logs for R2 uploads
tail -f logs/api_worker_0.log | grep "R2"
```

You should see:
```
📤 Uploading media to Cloudflare R2...
✓ Replaced Facebook URL with R2: ads/123456/image_0.jpg
✅ Media upload complete for 100 ads
```

---

## 📊 How It Works

### Automatic Media Processing

When scraper runs:

1. **Download**: Fetches image/video from Facebook URL
2. **Upload**: Stores file in R2 bucket at `ads/{ad_id}/{media_type}_{index}.{ext}`
3. **Replace**: Swaps Facebook URL with permanent R2 URL
4. **Save**: Database stores R2 URL (never expires!)

### File Structure in R2

```
fb-ad-media/
├── ads/
│   ├── 123456789/
│   │   ├── image_0.jpg
│   │   ├── video_0.mp4
│   │   └── favicon_0.png
│   ├── 987654321/
│   │   ├── image_0.webp
│   │   └── favicon_0.png
│   └── ...
```

### URL Format

**Before (Facebook - expires):**
```
https://scontent.fbcdn.net/v/t39.35841-6/123456_789012_abc.jpg?_nc_cat=123&...
```

**After (R2 - permanent):**
```
https://cdn.yourdomain.com/ads/123456789/image_0.jpg
```

---

## 💰 Pricing

### Cloudflare R2 Costs

| Item | Price | Your Usage (est.) |
|------|-------|-------------------|
| **Storage** | $0.015/GB/month | 100GB = $1.50/month |
| **Class A ops** (upload) | $4.50/million | 100k uploads = $0.45 |
| **Class B ops** (download) | $0.36/million | Included |
| **Egress** | **$0** | FREE (S3 charges $90/TB!) |

**Total:** ~$10-20/month for 100GB + 100k uploads

Compare to AWS S3: ~$100+/month with egress fees!

---

## 🔒 Security Best Practices

1. **Never commit credentials** to git
2. **Use environment variables** only
3. **Rotate tokens** every 6-12 months
4. **Enable bucket versioning** (optional)
5. **Set lifecycle policies** to auto-delete old files

---

## 🚨 Troubleshooting

### Error: "Access Denied"
- Check `R2_ACCESS_KEY_ID` and `R2_SECRET_ACCESS_KEY` are correct
- Verify token has "Object Read & Write" permissions

### Error: "Bucket not found"
- Check `R2_BUCKET_NAME` matches exactly (case-sensitive)
- Ensure bucket exists in your R2 dashboard

### Error: "Connection timeout"
- Verify `R2_ACCOUNT_ID` is correct
- Check RunPod has internet access (should be default)

### Media not uploading
- Check logs: `tail -f logs/api_worker_0.log`
- Verify all 5 R2 environment variables are set
- Test connection with Step 5.1

---

## 🎉 You're Done!

Your scraper now:
- ✅ Downloads all ad images/videos during scraping
- ✅ Uploads to Cloudflare R2 automatically
- ✅ Replaces Facebook URLs with permanent R2 URLs
- ✅ Never loses media when Facebook URLs expire

**Next Steps:**
1. Run your scraper on RunPod
2. Check R2 bucket to see uploaded media
3. Verify database has R2 URLs
4. Connect React frontend to display permanent images

---

## 📚 Resources

- **Cloudflare R2 Docs**: https://developers.cloudflare.com/r2/
- **boto3 Documentation**: https://boto3.amazonaws.com/v1/documentation/api/latest/index.html
- **This Project**: See `app/utils/r2_uploader.py`

**Questions?** Check Cloudflare R2 docs or contact support!
