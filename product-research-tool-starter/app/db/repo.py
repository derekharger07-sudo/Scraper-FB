import os
from sqlmodel import SQLModel, create_engine, Session, select
from app.db.models import AdCreative, OpportunityCard

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///dev.db")
engine = create_engine(DATABASE_URL, echo=False)

def get_session():
    return Session(engine)

def init_db():
    SQLModel.metadata.create_all(engine)
    print("✅ Database initialized")

# ✅ save_ads with deduplication
def save_ads(ad_list: list[dict]) -> int:
    """Save scraped Meta ads into AdCreative using existing columns.
    - Stores search_query, country
    - Stores scoring fields
    - Stashes full dict in `raw`
    - Deduplicates based on platform, landing_url, and video_url
    """
    saved = 0
    with get_session() as s:
        for ad in ad_list:
            platform = "meta"
            landing_url = ad.get("landing_url")
            video_url = ad.get("video_url") or ad.get("image_url") or ad.get("poster_url")

            # Skip if nothing useful
            if not landing_url and not video_url and not ad.get("caption"):
                continue

            # Check if ad already exists (deduplication)
            existing = s.exec(
                select(AdCreative).where(
                    AdCreative.platform == platform,
                    AdCreative.landing_url == landing_url,
                    AdCreative.video_url == video_url
                )
            ).first()
            
            if existing:
                continue  # Skip duplicate

            row = AdCreative(
                platform=platform,
                external_id=None,
                account_name=ad.get("advertiser_name"),
                caption=ad.get("caption"),
                landing_url=landing_url,
                video_url=video_url,
                metrics={"cta_text": ad.get("cta_text")},
                raw=ad,  # stash full original dict
                search_query=ad.get("search_query"),  # ✅ new field
                country=ad.get("country"),            # ✅ new field

                # ✅ scoring fields
                demand_score=ad.get("demand_score"),
                competition_score=ad.get("competition_score"),
                angle_score=ad.get("angle_score"),
                geo_score=ad.get("geo_score"),
                total_score=ad.get("total_score"),
            )
            s.add(row)
            saved += 1
        s.commit()
    return saved

if __name__ == "__main__":
    import sys
    if "--init" in sys.argv:
        init_db()
