from fastapi import FastAPI
from pydantic import BaseModel
from typing import List
from sqlmodel import select
from ..db.repo import get_session, init_db, seed_dummy_opportunities
from ..db.models import OpportunityCard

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
