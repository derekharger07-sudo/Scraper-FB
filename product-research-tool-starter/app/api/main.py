from fastapi import FastAPI, Query
from pydantic import BaseModel
from typing import List, Optional
from sqlmodel import select
from ..db.repo import get_session, init_db, seed_dummy_opportunities
from ..db.models import OpportunityCard, AdCreative

app = FastAPI(title="Product Research Tool — Thin Slice API")

class OpportunityCardOut(BaseModel):
    product_hash: str
    score: float
    price_band: str | None = None
    recommended_geos: List[str] | None = None
    reasons: List[str] | None = None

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
    seed_dummy_opportunities()

@app.get("/health")
def health():
    return {"ok": True}

@app.get("/opportunities", response_model=List[OpportunityCardOut])
def get_opportunities():
    with get_session() as s:
        rows = s.exec(select(OpportunityCard).order_by(OpportunityCard.score.desc())).all()
        return [to_out(r) for r in rows]


# ✅ New endpoint: fetch ads
@app.get("/ads")
def get_ads(
    search_query: Optional[str] = Query(None, description="Filter by search keyword"),
    country: Optional[str] = Query(None, description="Filter by country"),
    limit: int = 20
):
    with get_session() as s:
        stmt = select(AdCreative)
        if search_query:
            stmt = stmt.where(AdCreative.search_query == search_query)
        if country:
            stmt = stmt.where(AdCreative.country == country)
        stmt = stmt.order_by(AdCreative.id.desc()).limit(limit)  # newest first
        rows = s.exec(stmt).all()
        return rows
