# ⚡ RunPod Quick Start (5 Minutes)

## 🎯 Quick Deploy Commands

```bash
# 1. Build Docker image
cd product-research-tool-starter
docker build --platform linux/amd64 -f runpod/Dockerfile -t YOUR_DOCKERHUB_USERNAME/fb-scraper:latest .

# 2. Push to Docker Hub
docker login
docker push YOUR_DOCKERHUB_USERNAME/fb-scraper:latest

# 3. Deploy on RunPod.io
# Go to: https://www.runpod.io/console/pods
# Click "Deploy" → Enter your image → Add env vars → Deploy!
```

---

## 🔑 Environment Variables You Need

Copy these to RunPod pod settings:

```bash
DATABASE_URL=postgresql://YOUR_REPLIT_DB_URL_HERE
FACEBOOK_ACCESS_TOKEN=YOUR_FB_TOKEN
SPYFU_API_KEY=YOUR_SPYFU_KEY
RAPIDAPI_KEY=YOUR_RAPIDAPI_KEY
```

**Get your Replit DB URL:**
```bash
# In Replit shell:
echo $DATABASE_URL
```

---

## 💰 RunPod Cost

| Pod Type | Specs | Cost/Hour | Monthly (24/7) |
|----------|-------|-----------|----------------|
| **CPU Pod** | 8 vCPU, 32GB RAM | $0.14 | ~$100 |
| **RTX 3070** | 8GB VRAM | $0.34 | ~$244 |
| **RTX 4090** | 24GB VRAM | $0.69 | ~$496 |

**Recommendation:** Use **CPU Pod** ($0.14/hr) unless you need GPU for AI analysis.

---

## 🚀 Your Scraper URLs

After deployment, RunPod gives you:

**FastAPI Backend:**
```
https://{POD_ID}-5000.proxy.runpod.net
```

**Test Endpoints:**
```bash
# Health check
curl https://{POD_ID}-5000.proxy.runpod.net/

# Get ads
curl https://{POD_ID}-5000.proxy.runpod.net/ads?limit=10
```

**Update React Frontend:**
```javascript
const API_URL = "https://{POD_ID}-5000.proxy.runpod.net";
```

---

## 🏃 Running Your Scraper

### SSH into RunPod:
```bash
# Get Pod ID from console, then:
ssh root@{POD_ID}.proxy.runpod.net

cd /app

# Run Chromium scraper
python distributed_scraper.py

# Or run API scraper
python distributed_scraper_api.py --keywords "beauty" "skincare"
```

---

## 📊 What You Get on RunPod

✅ **40GB+ RAM** - Handle 100 parallel browsers  
✅ **Fast CPUs** - 10x faster than most cloud VMs  
✅ **Persistent Storage** - Logs and data saved  
✅ **Public API URL** - Access from anywhere  
✅ **Connected to Replit DB** - Same PostgreSQL database  

---

## 🔧 Files Created for You

| File | Purpose |
|------|---------|
| `runpod/Dockerfile` | Docker build configuration |
| `runpod/requirements.txt` | Python dependencies |
| `runpod/.env.example` | Environment variables template |
| `runpod/docker-compose.yml` | Local testing setup |
| `runpod/DEPLOY_TO_RUNPOD.md` | Full deployment guide |

---

## ⚠️ Important Notes

1. **Database**: Your Replit PostgreSQL stays on Replit (RunPod connects remotely)
2. **API Keys**: Store in RunPod environment variables (secure)
3. **Port 5000**: FastAPI runs here, make sure it's exposed
4. **Shared Memory**: Dockerfile includes `shm_size: 2gb` for Chromium stability

---

## 🎉 That's It!

Your entire scraping system will run on RunPod with:
- ✅ Full Chromium scraping (100 parallel browsers)
- ✅ Facebook API scraping (permanent image URLs)
- ✅ FastAPI backend accessible worldwide
- ✅ Connected to your Replit PostgreSQL
- ✅ All cleanup scripts available

**Total deployment time: 5-10 minutes** ⚡

See `DEPLOY_TO_RUNPOD.md` for detailed instructions!
