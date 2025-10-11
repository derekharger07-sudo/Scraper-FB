import sys, os
# ✅ Force project root into sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from fastapi import FastAPI, Query, BackgroundTasks
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import List, Optional
from sqlmodel import select, desc
from sqlalchemy import or_, String   # ✅ added for smarter keyword search
from app.db.repo import get_session, init_db
from app.db.models import OpportunityCard, AdCreative
from fastapi.middleware.cors import CORSMiddleware
from fastapi.encoders import jsonable_encoder
import os

# import your scraper function
from app.workers.scrape_meta import scrape_meta

app = FastAPI(title="Product Research Tool — Thin Slice API")

# ✅ enable CORS so your React frontend can call the backend
app.add_middleware(
    CORSMiddleware,  # ✅ fixed — pass the class, not an instance
    allow_origins=["*"],   # for dev: allow all origins (lock down later if needed)
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------- MODELS ----------

class OpportunityCardOut(BaseModel):
    product_hash: str
    score: float
    price_band: str | None = None
    recommended_geos: List[str] | None = None
    reasons: List[str] | None = None


class AdCreativeOut(BaseModel):
    id: int
    account_name: Optional[str]
    caption: Optional[str]
    landing_url: Optional[str]
    video_url: Optional[str]
    country: Optional[str]
    started_running_on: Optional[str]
    days_running: Optional[int]
    total_score: Optional[int]
    creative_variant_count: Optional[int]
    creative_hash: Optional[str]
    monthly_visits: Optional[int]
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
    """Serve the frontend HTML page"""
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


# ✅ Improved endpoint: fetch ads with filters + sorting + pagination
@app.get("/ads", response_model=List[AdCreativeOut])
def get_ads(
    search_query: Optional[str] = Query(None, description="Filter by keyword or brand name"),
    country: Optional[str] = Query(None, description="Filter by country"),
    min_score: Optional[int] = Query(None, description="Minimum total score"),
    limit: int = 20,
    offset: int = 0
):
    with get_session() as s:
        stmt = select(AdCreative)

        # ✅ Smarter search: partial match across caption, brand, and keywords
        if search_query:
            like_pattern = f"%{search_query}%"
            stmt = stmt.where(
                or_(
                    AdCreative.search_query.ilike(like_pattern),
                    AdCreative.account_name.ilike(like_pattern),
                    AdCreative.caption.ilike(like_pattern),
                    AdCreative.raw.cast(String).ilike(like_pattern),
                )
            )

        if country:
            stmt = stmt.where(AdCreative.country == country)

        if min_score is not None:
            stmt = stmt.where(
                (AdCreative.total_score != None) & (AdCreative.total_score >= min_score)
            )

        stmt = stmt.order_by(desc(AdCreative.total_score)).offset(offset).limit(limit)
        rows = s.exec(stmt).all()

        # ✅ Convert SQLModel -> JSON-safe output
        return jsonable_encoder(rows)


# ✅ New endpoint: trigger scraper in the background
@app.post("/scrape")
async def run_scraper(background_tasks: BackgroundTasks):
    background_tasks.add_task(scrape_meta)
    return {"status": "Scraper started 🚀"}
