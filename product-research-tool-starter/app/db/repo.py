import os
import hashlib
from sqlmodel import SQLModel, create_engine, Session, select
from sqlalchemy import text  # ✅ NEW: Import for SQL query
from app.db.models import AdCreative, OpportunityCard

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///dev.db")
engine = create_engine(DATABASE_URL, echo=False)

def get_session():
    return Session(engine)

def init_db():
    SQLModel.metadata.create_all(engine)
    print("✅ Database initialized")

def normalize_media_url(url: str) -> str:
    """Normalize video/image URLs by removing tracking parameters."""
    if not url:
        return ""
    # Remove common tracking params: _nc_gid, _nc_zt, oh, oe, ccb, efg
    import re
    # Keep only the base URL up to the first ? and essential params
    base = url.split('?')[0] if '?' in url else url
    return base

def make_creative_hash(ad: dict) -> str:
    """Generate a stable hash for a creative using its video/image/caption content."""
    # Normalize URLs to remove tracking parameters
    video_url = normalize_media_url(ad.get("video_url") or "")
    image_url = normalize_media_url(ad.get("image_url") or "")
    
    key = (
        video_url +
        image_url +
        (ad.get("caption") or "")
    ).strip()
    if not key:
        return ""
    return hashlib.md5(key.encode("utf-8")).hexdigest()

# ✅ save_ads with deduplication and lifetime tracking
def save_ads(ad_list: list[dict]) -> int:
    """Save scraped Meta ads into AdCreative using existing columns.
    - Stores search_query, country
    - Stores scoring fields
    - Stores lifetime tracking: started_running_on, days_running
    - Stashes full dict in `raw`
    - Deduplicates based on platform, landing_url, and video_url
    - Updates last_seen_ts for existing ads
    """
    from datetime import datetime
    saved = 0
    with get_session() as s:
        for ad in ad_list:
            platform = "meta"
            landing_url = ad.get("landing_url")
            video_url = ad.get("video_url") or ad.get("image_url") or ad.get("poster_url")

            # Skip if nothing useful
            if not landing_url and not video_url and not ad.get("caption"):
                continue

            # Calculate creative hash for variant detection (with normalized URLs)
            creative_hash = make_creative_hash(ad)
            
            # Normalize video URL for deduplication (remove tracking params)
            normalized_video_url = normalize_media_url(video_url) if video_url else ""

            # Check if ad already exists (deduplication)
            # True duplicate = same platform + landing_url + normalized video
            if normalized_video_url:
                existing = s.exec(
                    select(AdCreative).where(
                        AdCreative.platform == platform,
                        AdCreative.landing_url == landing_url,
                        AdCreative.video_url.like(f"{normalized_video_url}%")
                    )
                ).first()
            else:
                existing = None

            if existing:
                # Update last_seen_ts for existing ad to track when it was last active
                existing.last_seen_ts = datetime.utcnow()
                existing.is_active = True
                existing.missing_count = 0  # Reset missing count when ad is seen again
                
                # 🔄 Update Two-Layer Detection fields from latest scrape
                if ad.get("fb_delivery_status"):
                    existing.fb_delivery_status = ad["fb_delivery_status"]
                    existing.detection_method = "facebook_status"
                    
                    if ad.get("fb_delivery_stop_time"):
                        try:
                            existing.fb_delivery_stop_time = datetime.strptime(ad["fb_delivery_stop_time"], '%B %d, %Y').date()
                        except:
                            pass
                
                s.add(existing)
                print(f"🔄 Duplicate ad found → updating last_seen for '{existing.account_name}'")
                continue
            
            # Parse fb_delivery_stop_time if provided
            fb_stop_time = None
            if ad.get("fb_delivery_stop_time"):
                try:
                    fb_stop_time = datetime.strptime(ad["fb_delivery_stop_time"], '%B %d, %Y').date()
                except:
                    pass
            
            row = AdCreative(
                platform=platform,
                external_id=None,
                account_name=ad.get("advertiser_name"),
                caption=ad.get("caption"),
                landing_url=landing_url,
                video_url=video_url,
                metrics={"cta_text": ad.get("cta_text")},
                raw=ad,  # stash full original dict
                search_query=ad.get("search_query"),
                country=ad.get("country"),
                page_id=ad.get("page_id"),  # 📍 Facebook page ID

                # 🕓 Lifetime tracking fields
                started_running_on=ad.get("started_running_on"),
                days_running=ad.get("days_running", 0),
                
                # 🔄 Two-layer detection fields
                fb_delivery_status=ad.get("fb_delivery_status"),
                fb_delivery_stop_time=fb_stop_time,
                detection_method=ad.get("detection_method", "3_miss_detection"),

                # 🎨 Creative tracking
                creative_hash=creative_hash,

                # 🏷️ Product data
                product_name=ad.get("product_name"),
                product_price=ad.get("product_price"),

                # 📊 Traffic data
                monthly_visits=ad.get("monthly_visits"),
                is_spark_ad=ad.get("is_spark_ad", False),
                platform_type=ad.get("platform_type"),

                # ✅ scoring fields
                demand_score=ad.get("demand_score"),
                competition_score=ad.get("competition_score"),
                angle_score=ad.get("angle_score"),
                geo_score=ad.get("geo_score"),
                total_score=ad.get("total_score"),
                stars=ad.get("stars"),
            )
            s.add(row)
            saved += 1
        s.commit()

        # ✅ Update creative_variant_count after saving all ads
        s.execute(text("""
            UPDATE adcreative
            SET creative_variant_count = (
                SELECT COUNT(*)
                FROM adcreative AS a2
                WHERE a2.creative_hash = adcreative.creative_hash
            )
            WHERE creative_hash IS NOT NULL;
        """))
        s.commit()
        
        # 🎯 Rescore ads with updated variant counts using SQL for efficiency
        from app.scoring.ad_scoring import calculate_ad_score
        
        # Get all unique creative hashes from this batch
        batch_hashes = set()
        for ad in ad_list:
            creative_hash = make_creative_hash(ad)
            if creative_hash:
                batch_hashes.add(creative_hash)
        
        # Rescore all ads that share these creative hashes
        if batch_hashes:
            ads_to_rescore = s.exec(
                select(AdCreative).where(AdCreative.creative_hash.in_(batch_hashes))
            ).all()
            
            for ad_row in ads_to_rescore:
                monthly_visits = ad_row.monthly_visits or 0
                days_running = ad_row.days_running or 0
                duplicate_count = max(0, (ad_row.creative_variant_count or 1) - 1)
                
                new_score = calculate_ad_score(monthly_visits, days_running, duplicate_count)
                ad_row.total_score = new_score
                
                # Also update stars field
                from app.scoring.ad_scoring import stars_from_score
                ad_row.stars = stars_from_score(new_score)
            
            s.commit()

    return saved

if __name__ == "__main__":
    import sys
    if "--init" in sys.argv:
        init_db()