# Proxy Rotation Integration Guide

## ✅ Setup Complete

**What's done:**
- ✅ 50 proxies loaded from `config/proxies.txt`
- ✅ 25 agents allocated with 2 proxies each
- ✅ Per-keyword rotation system ready

---

## 📝 How to Use in Your Workers

### Step 1: Initialize in Your Worker

```python
from config.proxy_manager import init_proxy_manager, get_proxy_manager

# At worker startup (once)
proxy_manager = init_proxy_manager()

# Or later calls
proxy_manager = get_proxy_manager()
```

### Step 2: Get Proxy for Agent

```python
agent_id = 0  # Your agent number (0-24)

# Get current proxy for agent
current_proxy = proxy_manager.get_proxy_for_agent(agent_id)

# Use in requests
proxies = {
    'http': current_proxy,
    'https': current_proxy
}
response = requests.get(url, proxies=proxies)
```

### Step 3: Rotate After Keyword Finishes

```python
# When all 10 hands finish extracting data for a keyword
keyword = "winter"  # Just finished
new_proxy = proxy_manager.rotate_proxy_for_agent(agent_id, keyword)

# Next keyword now uses the new proxy
```

### Step 4: Monitor Stats

```python
# Get stats for one agent
stats = proxy_manager.get_agent_stats(agent_id)
print(f"Agent {agent_id} keywords completed: {stats['keywords_completed']}")

# Get all stats
all_stats = proxy_manager.get_all_stats()
```

---

## 🎯 Integration Points

Update these files to use proxy manager:

1. **`app/workers/scrape_meta.py`** - Facebook scraper
2. **`app/workers/scrape_tiktok.py`** - TikTok scraper
3. **`app/workers/facebook_api_scraper.py`** - Facebook API scraper

In each, add:
```python
from config.proxy_manager import get_proxy_manager

proxy_mgr = get_proxy_manager()
agent_id = 0  # Pass from your task queue

# Get proxy
proxy = proxy_mgr.get_proxy_for_agent(agent_id)

# Use it...

# After keyword done
proxy_mgr.rotate_proxy_for_agent(agent_id, keyword)
```

---

## 🔄 How It Works

```
Agent 0: Proxy_0 ↔ Proxy_1
Agent 1: Proxy_2 ↔ Proxy_3
...
Agent 24: Proxy_48 ↔ Proxy_49

Timeline:
Keyword 1 → Agent 0 uses Proxy_0 → Finishes → Rotates to Proxy_1
Keyword 2 → Agent 0 uses Proxy_1 → Finishes → Rotates back to Proxy_0
Keyword 3 → Agent 0 uses Proxy_0 again...
```

Each agent independently rotates their 2 proxies when their keyword finishes. No conflicts, no chaos.

---

## 📊 Rotation Pattern

- Agent 0: Keywords on Proxy_0, Proxy_1, Proxy_0, Proxy_1...
- Agent 1: Keywords on Proxy_2, Proxy_3, Proxy_2, Proxy_3...
- All 50 proxies used evenly
- Each keyword gets fresh proxy
- No mid-scrape interruptions

---

## ✅ What You Need to Do

1. **Identify which worker** initiates keyword scraping
2. **Import proxy_manager** at the top
3. **Call `get_proxy_for_agent(agent_id)`** before scraping
4. **Call `rotate_proxy_for_agent(agent_id, keyword)`** when keyword finishes
5. **Test with 1 agent** first, then scale to 25

That's it! The system is ready.
