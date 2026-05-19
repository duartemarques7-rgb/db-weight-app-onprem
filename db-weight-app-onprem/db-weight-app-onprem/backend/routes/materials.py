"""
backend/routes/materials.py
Materials endpoints — kept from v2 for reference / backwards compat.
Not used when STORE_BACKEND=onprem_sql (which uses routes/components.py).
"""
from fastapi import APIRouter, Depends
from .. import db

router = APIRouter(prefix="/api/v1", tags=["materials"])


@router.get("/materials")
def list_materials(store=Depends(db.get_store)):
    return store.query(f"SELECT * FROM {store.table('materials')} ORDER BY material_name")
