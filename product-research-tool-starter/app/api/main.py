import sys, os
from fastapi import FastAPI, Query, BackgroundTasks
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import List, Optional
from sqlmodel import select, desc
from sqlalchemy import or_, String, cast
from app.db.repo import get_session, init_db
from app.db.models import OpportunityCard, AdCreative
from fastapi.middleware.cors import CORSMiddleware
from fastapi.encoders import jsonable_encoder

# Add project root to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

app = FastAPI(title="Product Research Tool — Thin Slice API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Scraper endpoint
@app.post("/scrape")
async def run_scraper(background_tasks: BackgroundTasks):
    def run_scrape():
        from run_test_scraper import main as run_test_scraper
        run_test_scraper()
    background_tasks.add_task(run_scrape)
    return {"status": "Scraper started 🚀"}
class OpportunityCardOut(BaseModel):
    product_hash: str
    score: float
    price_band: str | None = None
    recommended_geos: List[str] | None = None
    reasons: List[str] | None = None

class AdCreativeOut(BaseModel):
    id: int
    account_name: Optional[str]
    advertiser_favicon: Optional[str]  # Advertiser profile picture URL
    caption: Optional[str]
    landing_url: Optional[str]
    video_url: Optional[str]
    country: Optional[str]
    started_running_on: Optional[str]
    days_running: Optional[int]
    total_score: Optional[int]
    stars: Optional[int]  # Star rating (1-5)
    creative_variant_count: Optional[int]
    creative_hash: Optional[str]
    monthly_visits: Optional[int]  # This will be populated by hybrid
    is_spark_ad: Optional[bool]  # True if Instagram Spark Ad
    platform_type: Optional[str]  # E-commerce platform: shopify, wix, etc.
    product_name: Optional[str]  # Product name extracted from landing page
    product_price: Optional[str]  # Product price (e.g., "$29.99")
    is_active: Optional[bool]  # Whether ad is currently active
    fb_delivery_status: Optional[str]  # Facebook's delivery status: ACTIVE/INACTIVE
    detection_method: Optional[str]  # How status was detected: facebook_status/3_miss_detection/hybrid
    page_id: Optional[str]  # Facebook page ID extracted from advertiser URL
    raw: Optional[dict]

def to_out(card: OpportunityCard) -> OpportunityCardOut:
    return OpportunityCardOut(
        product_hash=card.product_hash,
        score=card.score,
        price_band=card.price_band,
        recommended_geos=card.recommended_geos.split(",") if card.recommended_geos else None,
        reasons=card.reasons.split("\n") if card.reasons else None,
    )

@app.on_event("startup")
def _startup():
    init_db()

@app.get("/")
def serve_frontend():
    frontend_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "frontend.html")
    return FileResponse(frontend_path)

@app.get("/health")
def health():
    return {"ok": True}

@app.get("/opportunities", response_model=List[OpportunityCardOut])
def get_opportunities():
    with get_session() as s:
        rows = s.exec(select(OpportunityCard).order_by(desc(OpportunityCard.score))).all()
        return [to_out(r) for r in rows]

@app.get("/ads", response_model=List[AdCreativeOut])
def get_ads(
    search_query: Optional[str] = Query(None),
    country: Optional[str] = Query(None),
    min_score: Optional[int] = Query(None),
    is_active: Optional[bool] = Query(None, description="Filter by active status (true/false). If not provided, returns both active and inactive ads."),
    limit: int = 20,
    offset: int = 0
):
    with get_session() as s:
        stmt = select(AdCreative)
        if search_query:
            like_pattern = f"%{search_query}%"
            stmt = stmt.where(
                or_(
                    AdCreative.search_query.ilike(like_pattern),
                    AdCreative.account_name.ilike(like_pattern),
                    AdCreative.caption.ilike(like_pattern),
                    cast(AdCreative.raw, String).ilike(like_pattern)
                )
            )
        if country:
            stmt = stmt.where(AdCreative.country == country)
        if min_score is not None:
            stmt = stmt.where((AdCreative.total_score != None) & (AdCreative.total_score >= min_score))
        if is_active is not None:
            stmt = stmt.where(AdCreative.is_active == is_active)
        stmt = stmt.order_by(desc(AdCreative.total_score)).offset(offset).limit(limit)
        rows = s.exec(stmt).all()
        return jsonable_encoder(rows)