# Ad Scraper Deployment Files

To run the full pipeline on your VM, you need these files in one folder:

### 1. The Core Scripts (Move these)
- `test_hybrid_crawler.py` (The Scraper)
- `b2_uploader.py` (The Uploader)
- `run_pipeline.sh` (The "Manager" that runs both)

### 2. Configuration Files (Move these)
- `proxies.txt` (Your list of proxies)
- `requirements.txt` (To install the libraries)

### 3. Instructions for the VM
Once you move the files, run these 3 commands on your VM:

```bash
# 1. Install dependencies
pip install -r requirements.txt
playwright install chromium

# 2. Make the manager script runnable
chmod +x run_pipeline.sh

# 3. Start the whole operation
# IMPORTANT: Use ./ to run from current directory
./run_pipeline.sh
```

### Important: Update the Keywords
Before you run it, you might want to change the keywords in `run_pipeline.sh`. 
Open it on your VM with `nano run_pipeline.sh` and edit line 4:
`KEYWORDS="hiking,yoga,fitness,jewelry,camping"`

**That's it! You don't need to move `run_pipeline.py` (the Python version) because the `.sh` version is better for your storage and log requirements.**
