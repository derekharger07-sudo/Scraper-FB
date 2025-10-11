# run_test_scraper.py
import asyncio
from app.workers.scrape_meta import scrape_meta
from app.db.repo import get_session
from app.db.models import AdCreative
from sqlmodel import select

# ✅ SETTINGS
MAX_TEST_ADS = 50  # limit for quick tests
KEYWORDS = ["fleece leggings", "desk supplement", "shilajit", "dog bed", "acne patch"]  # example sample keywords
COUNTRIES = ["US", "CA"]

async def run_test_scrape():
    print(f"🚀 Running test scrape (max {MAX_TEST_ADS} ads)...")
    print("⚠️  Note: The full scraper will run on all keywords. This is a basic test.")
    
    # The scrape_meta function scrapes all keywords, so we just call it
    await scrape_meta()
    
    print("🧹 Checking database...")
    
    # Show current DB count after test
    with get_session() as session:
        count = session.exec(select(AdCreative)).all()
        print(f"📊 Ads now stored in DB: {len(count)}")

if __name__ == "__main__":
    asyncio.run(run_test_scrape())
