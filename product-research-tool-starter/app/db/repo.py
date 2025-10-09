import os
import argparse
from contextlib import contextmanager
from sqlmodel import Session, SQLModel, create_engine, select
from .models import AdCreative, OpportunityCard

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./dev.db")
engine = create_engine(DATABASE_URL, echo=False)

def init_db():
    SQLModel.metadata.create_all(engine)

@contextmanager
def get_session():
    with Session(engine) as session:
        yield session

def seed_dummy_opportunities():
    with get_session() as s:
        cards = [
            OpportunityCard(
                product_hash="ABCD1234-shop.example",
                score=67.5,
                price_band="$39-$49",
                recommended_geos="SE,NO,DK",
                reasons="Low ad penetration in Nordics\nCold-front in 7d forecast\nUGC testimonial angle trending",
            ),
            OpportunityCard(
                product_hash="WARM5678-cozy.store",
                score=72.0,
                price_band="$29-$39",
                recommended_geos="CA,UK",
                reasons="Strong Reddit mentions\nAmazon BSR rising\nPain-angle performs in 35+ female",
            ),
        ]
        for c in cards:
            existing = s.get(OpportunityCard, c.product_hash)
            if not existing:
                s.add(c)
        s.commit()

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--init", action="store_true")
    parser.add_argument("--seed", action="store_true")
    args = parser.parse_args()
    if args.init:
        init_db()
        print("DB initialized")
    if args.seed:
        seed_dummy_opportunities()
        print("Seeded demo opportunities")

def save_ads(ad_list):
    from .models import AdCreative
    with get_session() as s:
        for ad in ad_list:
            obj = AdCreative(
                platform=ad.get("platform"),
                external_id=None,
                first_seen_ts=ad.get("first_seen_ts"),
                account_name=ad.get("account_name"),
                caption=ad.get("caption"),
                landing_url=ad.get("landing_url"),
                video_url=ad.get("video_url") or ad.get("image_url"),
                metrics={},
                product_hash=None,
                angle_tags=None,
                raw=ad.get("raw")
            )
            s.add(obj)
        s.commit()
