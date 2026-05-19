"""
backend/routes/components.py

Single-table routes for SAP_PAD_SUSTAINABILITY_component_DEV.

Replaces the original three-router layout (materials / products / packaging)
with a unified /api/v1/components endpoint that reads directly from the SAP
sustainability component table in the GLOBAL database.

The table name is resolved at runtime via db.table("component") so that
OnPremSQLStore (and any future store) can qualify it as needed.

Column assumptions (adapt if your schema differs):
  All columns in SAP_PAD_SUSTAINABILITY_component_DEV are queried with SELECT *.
  Filter/search parameters are applied on the most likely key columns.
"""

from __future__ import annotations

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from .. import db

router = APIRouter(prefix="/api/v1", tags=["components"])


# ── Models ────────────────────────────────────────────────────────────────────

class ComponentRow(BaseModel):
    """
    Generic row model — Pydantic will accept any extra fields returned by the
    query, so you don't need to enumerate every SAP column here.
    """
    model_config = {"extra": "allow"}


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.get("/components", summary="List / search components")
def list_components(
    search: Optional[str] = Query(None, description="Free-text filter (applied to all VARCHAR columns)"),
    limit: int = Query(500, ge=1, le=5000),
    offset: int = Query(0, ge=0),
    store=Depends(db.get_store),
):
    """
    Return rows from SAP_PAD_SUSTAINABILITY_component_DEV.

    Use ?search=<term> for a simple LIKE filter across the most common text
    columns. Adjust the column list to match your actual schema.
    """
    tbl = store.table("component")

    if search:
        pattern = f"%{search}%"
        sql = f"""
            SELECT TOP (?) *
            FROM {tbl}
            WHERE CAST(component_id   AS NVARCHAR(MAX)) LIKE ?
               OR component_name  LIKE ?
               OR material_type   LIKE ?
               OR region          LIKE ?
            ORDER BY (SELECT NULL)
            OFFSET ? ROWS
        """
        # Columns listed in WHERE must exist in your table — adjust as needed.
        rows = store.query(sql, (limit, pattern, pattern, pattern, pattern, offset))
    else:
        sql = f"""
            SELECT TOP (?) *
            FROM {tbl}
            ORDER BY (SELECT NULL)
            OFFSET ? ROWS
        """
        rows = store.query(sql, (limit, offset))

    return {"items": rows, "count": len(rows), "offset": offset}


@router.get("/components/{component_id}", summary="Get single component")
def get_component(component_id: str, store=Depends(db.get_store)):
    tbl = store.table("component")
    # Assumes a primary-key-like column named component_id; adjust if needed.
    rows = store.query(
        f"SELECT * FROM {tbl} WHERE component_id = ?",
        (component_id,),
    )
    if not rows:
        raise HTTPException(status_code=404, detail="Component not found")
    return rows[0]


@router.get("/stats/summary", summary="Top-line metrics from component table")
def stats_summary(store=Depends(db.get_store)):
    tbl = store.table("component")
    rows = store.query(
        f"""
        SELECT
            COUNT(*)                                AS total_components,
            COUNT(DISTINCT material_type)           AS distinct_material_types,
            COUNT(DISTINCT region)                  AS distinct_regions,
            AVG(CAST(weight_grams AS FLOAT))        AS avg_weight_grams,
            SUM(CAST(co2_per_gram AS FLOAT)
                * CAST(weight_grams AS FLOAT))      AS total_co2_estimate
        FROM {tbl}
        """,
    )
    return rows[0] if rows else {}


@router.get("/stats/by-material-type", summary="Aggregates by material type")
def stats_by_material_type(store=Depends(db.get_store)):
    tbl = store.table("component")
    return store.query(
        f"""
        SELECT
            material_type,
            COUNT(*)                                    AS component_count,
            AVG(CAST(weight_grams AS FLOAT))            AS avg_weight_grams,
            SUM(CAST(co2_per_gram AS FLOAT)
                * CAST(weight_grams AS FLOAT))          AS total_co2_estimate
        FROM {tbl}
        GROUP BY material_type
        ORDER BY component_count DESC
        """,
    )


@router.get("/stats/by-region", summary="Aggregates by region")
def stats_by_region(store=Depends(db.get_store)):
    tbl = store.table("component")
    return store.query(
        f"""
        SELECT
            region,
            COUNT(*)                        AS component_count,
            SUM(CAST(weight_grams AS FLOAT)) AS total_weight_grams
        FROM {tbl}
        GROUP BY region
        ORDER BY component_count DESC
        """,
    )


@router.get("/_diag", summary="Backend identity")
def diag(store=Depends(db.get_store)):
    return store.health()
