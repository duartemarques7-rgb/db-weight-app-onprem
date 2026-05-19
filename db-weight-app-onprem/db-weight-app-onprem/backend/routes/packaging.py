"""
backend/routes/packaging.py
Packaging endpoints — kept from v2 for reference / backwards compat.
Not used when STORE_BACKEND=onprem_sql (which uses routes/components.py).
"""
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from typing import Optional
from .. import db

router = APIRouter(prefix="/api/v1", tags=["packaging"])


class PackagingEntry(BaseModel):
    product_id: str
    packaging_tier: str
    material_id: str
    weight_grams: float
    units_per_pack: int
    region: str
    captured_by: str
    notes: Optional[str] = None
    ai_suggested: bool = False
    ai_confidence: Optional[float] = None


@router.get("/packaging")
def list_packaging(store=Depends(db.get_store)):
    tbl = store.table("packaging_entries")
    return store.query(f"SELECT * FROM {tbl} ORDER BY captured_at DESC")


@router.post("/packaging")
def upsert_packaging(entry: PackagingEntry, store=Depends(db.get_store)):
    tbl = store.table("packaging_entries")
    store.execute(
        f"""INSERT INTO {tbl}
            (product_id, packaging_tier, material_id, weight_grams, units_per_pack,
             region, captured_by, notes, ai_suggested, ai_confidence)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (entry.product_id, entry.packaging_tier, entry.material_id, entry.weight_grams,
         entry.units_per_pack, entry.region, entry.captured_by, entry.notes,
         entry.ai_suggested, entry.ai_confidence),
    )
    return {"status": "ok"}
