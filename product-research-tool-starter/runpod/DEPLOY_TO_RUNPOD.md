# 🚀 Deploy Facebook Ad Scraper to RunPod

Complete guide to deploy your entire scraping system to RunPod.

---

## 📋 Prerequisites

1. **RunPod Account**: Sign up at [runpod.io](https://www.runpod.io)
2. **Docker Hub Account**: For storing your image
3. **Replit PostgreSQL URL**: Your database connection string
4. **API Keys**: Facebook, SpyFu, RapidAPI tokens

---

## 🔧 Step 1: Prepare Your Environment

### Get Your Replit Database URL

Your current database is hosted on Replit. Get the connection string:

```bash
# From Replit Shell
echo $DATABASE_URL
```

Copy this - you'll need it for RunPod!

**Example format:**
```
postgresql://username:password@db.us-east-1.replit.com:5432/database_name
```

---

## 📦 Step 2: Build Docker Image

### Option A: Build Locally (Recommended)

```bash
# Navigate to project root
cd product-research-tool-starter

# Build image for AMD64 (RunPod uses x86)
docker build --platform linux/amd64 -f runpod/Dockerfile -t yourusername/fb-scraper:latest .

# Test locally (optional)
docker run --env-file runpod/.env -p 5000:5000 yourusername/fb-scraper:latest

# Push to Docker Hub
docker login
docker push yourusername/fb-scraper:latest
```

### Option B: Use GitHub Actions (Advanced)

Create `.github/workflows/build-docker.yml` to auto-build on push.

---

## 🌐 Step 3: Deploy to RunPod

### **Method 1: RunPod Pod (Persistent - Recommended)**

**Best for:** 24/7 scraping, API server

1. **Go to RunPod Console**  
   → https://www.runpod.io/console/pods

2. **Click "Deploy"** → **"Custom Template"**

3. **Configure Pod:**
   - **Container Image**: `yourusername/fb-scraper:latest`
   - **Container Disk**: 20 GB
   - **Volume**: 50 GB (optional, for logs)
   - **Expose HTTP Ports**: `5000, 8000`
   
4. **Add Environment Variables:**
   ```
   DATABASE_URL=postgresql://your_replit_db_url
   FACEBOOK_ACCESS_TOKEN=your_token
   SPYFU_API_KEY=your_key
   RAPIDAPI_KEY=your_key
   R2_ACCOUNT_ID=your_cloudflare_account_id
   R2_ACCESS_KEY_ID=your_r2_access_key
   R2_SECRET_ACCESS_KEY=your_r2_secret_key
   R2_BUCKET_NAME=fb-ad-media
   R2_PUBLIC_URL=https://cdn.yourdomain.com
   ```
   
   **Note:** R2 variables are optional. If not set, scraper will use Facebook URLs (which expire in 24-72 hours). See `CLOUDFLARE_R2_SETUP.md` for setup guide.

5. **Select GPU/CPU:**
   - **CPU Pod**: $0.14-$0.30/hour (sufficient for scraping)
   - **GPU Pod**: Only if using AI video analysis

6. **Click "Deploy On-Demand"**

7. **Access Your API:**
   ```
   https://{POD_ID}-5000.proxy.runpod.net
   ```

---

### **Method 2: RunPod Serverless (On-Demand)**

**Best for:** Triggered scraping, cost optimization

1. **Create Handler** (`runpod/serverless_handler.py`):
   ```python
   import runpod
   import sys
   sys.path.insert(0, '/app')
   
   from app.workers.facebook_api_scraper import scrape_keyword_with_api
   from app.db.repo import db_insert_ad
   
   def handler(event):
       keyword = event['input'].get('keyword', 'skincare')
       limit = event['input'].get('limit', 100)
       
       ads = scrape_keyword_with_api(keyword, limit)
       
       for ad in ads:
           db_insert_ad(ad)
       
       return {
           'success': True,
           'ads_scraped': len(ads),
           'keyword': keyword
       }
   
   runpod.serverless.start({'handler': handler})
   ```

2. **Update Dockerfile CMD:**
   ```dockerfile
   CMD ["python", "runpod/serverless_handler.py"]
   ```

3. **Deploy via RunPod Serverless UI**

---

## 🏃 Step 4: Run Your Scraper on RunPod

### **SSH into Pod (if using persistent pod)**

```bash
# Get Pod ID from RunPod console
runpod ssh {POD_ID}

# Navigate to app
cd /app

# Run distributed scraper
python distributed_scraper.py

# Or run API scraper
python distributed_scraper_api.py --keywords "beauty" "skincare"
```

### **Access FastAPI Backend**

Your API will be available at:
```
https://{POD_ID}-5000.proxy.runpod.net
```

Test it:
```bash
curl https://{POD_ID}-5000.proxy.runpod.net/
curl https://{POD_ID}-5000.proxy.runpod.net/ads?limit=10
```

---

## 🔗 Step 5: Connect React Frontend

Update your React frontend to use RunPod API:

```javascript
// In your React app
const API_URL = "https://{POD_ID}-5000.proxy.runpod.net";

fetch(`${API_URL}/ads?limit=100`)
  .then(r => r.json())
  .then(data => console.log(data));
```

---

## 💰 Cost Estimate

### **CPU Pod (24/7)**
- **RTX 3070 Pod**: $0.34/hour = ~$244/month
- **CPU Only**: $0.14/hour = ~$100/month

### **Serverless**
- Pay per execution
- $0.0001/second + compute time
- Best for occasional scraping

### **Storage**
- Network Volume: $0.10/GB/month
- Container Disk: Included

---

## 🎯 Recommended RunPod Configuration

**For 40GB RAM, i7 scraping:**

```
GPU/CPU: RTX 3070 or CPU Pod (8 vCPU, 32GB RAM)
Container Disk: 20 GB
Network Volume: 50 GB (for logs)
Ports: 5000, 8000
Environment: All API keys configured
```

**Cost:** ~$0.34/hour = $244/month for 24/7 operation

---

## 🧪 Testing Your Deployment

```bash
# Test API health
curl https://{POD_ID}-5000.proxy.runpod.net/

# Test ads endpoint
curl https://{POD_ID}-5000.proxy.runpod.net/ads?limit=5

# SSH and run scraper manually
runpod ssh {POD_ID}
cd /app
python test_facebook_api.py
python distributed_scraper_api.py --keywords "test"
```

---

## 📊 Monitor Your Scraper

1. **RunPod Dashboard**: View logs, metrics, usage
2. **SSH into Pod**: Real-time monitoring
   ```bash
   tail -f logs/worker_0.log
   ```
3. **Database Check**: Query your Replit PostgreSQL
   ```sql
   SELECT COUNT(*) FROM adcreative;
   ```

---

## 🔄 Update Your Deployment

When you update code:

```bash
# Rebuild image
docker build --platform linux/amd64 -f runpod/Dockerfile -t yourusername/fb-scraper:latest .
docker push yourusername/fb-scraper:latest

# In RunPod: Stop pod → Start pod (pulls latest image)
```

---

## ⚡ Performance Tips

1. **Use CPU Pods** for scraping (GPUs only if AI analysis)
2. **Increase shared memory**: `shm_size: '2gb'` in docker-compose
3. **Playwright args**: Include `--disable-dev-shm-usage`
4. **Workers**: Adjust `--workers` and `--threads` based on pod size
5. **Database connection pooling**: Enable in `app/db/repo.py`

---

## 🆘 Troubleshooting

| Issue | Solution |
|-------|----------|
| **Port not accessible** | Ensure port 5000 is exposed in RunPod config |
| **Database connection fails** | Check Replit DB allows external connections |
| **Playwright crashes** | Add `--disable-dev-shm-usage` to browser args |
| **Out of memory** | Upgrade to larger pod or reduce parallel workers |
| **Slow scraping** | Use CPU pod with more vCPUs |

---

## 🎉 You're Live!

Your scraper is now running on RunPod with:
- ✅ Persistent storage
- ✅ Fast CPUs/GPUs
- ✅ Connected to Replit PostgreSQL
- ✅ FastAPI accessible via public URL
- ✅ React frontend can connect

**Next Steps:**
1. Set up automated scraping schedule (cron jobs in pod)
2. Configure log rotation
3. Monitor database growth
4. Optimize worker/thread counts for your pod size

---

## 📚 Resources

- **RunPod Docs**: https://docs.runpod.io
- **Docker Hub**: https://hub.docker.com
- **Playwright Docker**: https://playwright.dev/python/docs/docker
- **This Project's Docs**: See `API_VS_CHROMIUM.md`

**Questions?** Check RunPod Discord or their support docs!
