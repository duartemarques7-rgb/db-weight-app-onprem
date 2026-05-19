"""
backend/routes/products.py
Products endpoints — kept from v2 for reference / backwards compat.
Not used when STORE_BACKEND=onprem_sql (which uses routes/components.py).
"""
from typing import Optional
from fastapi import APIRouter, Depends, Query
from .. import db

router = APIRouter(prefix="/api/v1", tags=["products"])


@router.get("/products")
def list_products(
    search: Optional[str] = Query(None),
    store=Depends(db.get_store),
):
    tbl = store.table("products")
    if search:
        return store.query(
            f"SELECT * FROM {tbl} WHERE product_name LIKE ? OR brand LIKE ? OR category LIKE ?",
            (f"%{search}%", f"%{search}%", f"%{search}%"),
        )
    return store.query(f"SELECT * FROM {tbl} ORDER BY product_name")


@router.get("/products/categories")
def list_categories(store=Depends(db.get_store)):
    return store.query(f"SELECT DISTINCT category FROM {store.table('products')} ORDER BY category")


@router.get("/products/{product_id}")
def get_product(product_id: str, store=Depends(db.get_store)):
    rows = store.query(f"SELECT * FROM {store.table('products')} WHERE product_id = ?", (product_id,))
    if not rows:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Product not found")
    return rows[0]
