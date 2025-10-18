"""
Backfill Script: Update monthly_visits for existing ads with missing traffic data
Extracts root domain from landing_url and fetches SpyFu data
"""

import os
import sys
from urllib.parse import urlparse
from sqlmodel import Session, select
from app.db.models import AdCreative
from app.db.repo import engine
from app.workers.spyfu_api import get_seo_clicks
from app.workers.traffic_estimator import estimate_monthly_visits
import time

def get_tier_from_visits(seo_clicks: int) -> str:
    """Determine traffic tier based on SEO clicks."""
    if seo_clicks >= 1_500_000:
        return "high"
    elif seo_clicks >= 20_000:
        return "mid"
    else:
        return "low"

def extract_root_domain(url: str) -> str:
    """Extract root domain from URL (e.g., https://mutha.com/pages/product -> mutha.com)"""
    try:
        parsed = urlparse(url)
        domain = parsed.netloc.replace("www.", "")
        return domain if domain else None
    except:
        return None

def backfill_traffic_data(limit: int = None, delay: float = 1.0):
    """
    Backfill monthly_visits for ads with missing traffic data.
    
    Args:
        limit: Max number of ads to process (None = all)
        delay: Delay between SpyFu API calls in seconds
    """
    
    print("=" * 80)
    print("🚀 TRAFFIC DATA BACKFILL - Starting")
    print("=" * 80)
    
    with Session(engine) as session:
        # Find ads with missing traffic data AND landing URLs
        stmt = select(AdCreative).where(
            (AdCreative.monthly_visits == None) | (AdCreative.monthly_visits == 0)
        ).where(
            AdCreative.landing_url != None
        )
        
        if limit:
            stmt = stmt.limit(limit)
        
        ads = session.exec(stmt).all()
        
        if not ads:
            print("✅ No ads need traffic backfill!")
            return
        
        print(f"📊 Found {len(ads)} ads with missing traffic data")
        print(f"⏱️  API delay: {delay}s between requests")
        print()
        
        # Track stats
        domain_cache = {}  # Cache to avoid duplicate API calls
        updated_count = 0
        skipped_count = 0
        failed_count = 0
        
        for i, ad in enumerate(ads, 1):
            # Extract domain
            domain = extract_root_domain(ad.landing_url)
            
            if not domain:
                print(f"[{i}/{len(ads)}] ⚠️  No domain extractable from: {ad.landing_url[:50]}...")
                skipped_count += 1
                continue
            
            # Check cache first
            if domain in domain_cache:
                if domain_cache[domain] is not None:
                    ad.monthly_visits = domain_cache[domain]
                    session.add(ad)
                    updated_count += 1
                    print(f"[{i}/{len(ads)}] 💾 {domain} → {ad.monthly_visits:,} visits (cached)")
                else:
                    skipped_count += 1
                    print(f"[{i}/{len(ads)}] ⏭️  {domain} → No data (cached)")
                continue
            
            # Fetch from SpyFu API
            try:
                print(f"[{i}/{len(ads)}] 🔍 Fetching: {domain}...", end=" ")
                spyfu_data = get_seo_clicks(domain)
                
                if spyfu_data.get("status") == "ok" and spyfu_data.get("seo_clicks"):
                    seo_clicks = spyfu_data["seo_clicks"]
                    tier = get_tier_from_visits(seo_clicks)
                    estimated_visits = estimate_monthly_visits(seo_clicks, tier)
                    
                    ad.monthly_visits = int(estimated_visits)
                    session.add(ad)
                    domain_cache[domain] = ad.monthly_visits
                    updated_count += 1
                    
                    print(f"✅ {seo_clicks:,} SEO clicks ({tier}) → {ad.monthly_visits:,} visits")
                else:
                    domain_cache[domain] = None
                    skipped_count += 1
                    print(f"⚠️  No SpyFu data")
                
                # Delay to avoid rate limits
                time.sleep(delay)
                
            except Exception as e:
                print(f"❌ Error: {e}")
                domain_cache[domain] = None
                failed_count += 1
        
        # Commit all changes
        print("\n💾 Saving changes to database...")
        session.commit()
        
        print("\n" + "=" * 80)
        print("🎯 BACKFILL COMPLETE")
        print("=" * 80)
        print(f"✅ Updated: {updated_count} ads")
        print(f"⏭️  Skipped: {skipped_count} ads (no data)")
        print(f"❌ Failed: {failed_count} ads (errors)")
        print(f"📊 Unique domains processed: {len(domain_cache)}")
        print("=" * 80)

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Backfill traffic data for existing ads")
    parser.add_argument("--limit", type=int, default=None, help="Max ads to process (default: all)")
    parser.add_argument("--delay", type=float, default=1.0, help="Delay between API calls in seconds")
    
    args = parser.parse_args()
    
    backfill_traffic_data(limit=args.limit, delay=args.delay)
