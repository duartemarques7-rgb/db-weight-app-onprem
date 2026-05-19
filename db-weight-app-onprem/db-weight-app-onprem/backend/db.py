"""
backend/db.py  — store factory (drop-in replacement for the original)

Adds a third backend option:  onprem_sql
  STORE_BACKEND=lakebase    → store/lakebase.py   (unchanged)
  STORE_BACKEND=uc_delta    → store/uc_delta.py   (unchanged)
  STORE_BACKEND=onprem_sql  → store/onprem_sql.py (new — on-prem SQL Server
                                                    via UC Secret Scope)
"""

from __future__ import annotations

import os
import yaml
import logging

from .store.base import Store

logger = logging.getLogger(__name__)

_store: Store | None = None


def _load_config() -> dict:
    """
    Load the YAML config whose path is passed via the CONFIG_PATH env var.
    Falls back to an empty dict so the app can still start and report the error
    via /health rather than crashing at import time.
    """
    path = os.environ.get("CONFIG_PATH", "")
    if not path:
        logger.warning("CONFIG_PATH not set; using empty config")
        return {}
    with open(path) as f:
        return yaml.safe_load(f) or {}


def init_store() -> Store:
    """
    Create and cache the store singleton.  Called once at application startup
    (from main.py lifespan or equivalent).
    """
    global _store
    if _store is not None:
        return _store

    cfg = _load_config()
    backend = (
        os.environ.get("STORE_BACKEND")
        or cfg.get("store_backend", "uc_delta")
    ).lower()

    logger.info("Initialising store backend: %s", backend)

    if backend == "lakebase":
        from .store.lakebase import LakebaseStore
        _store = LakebaseStore(cfg.get("lakebase", {}))

    elif backend == "uc_delta":
        from .store.uc_delta import UCDeltaStore
        _store = UCDeltaStore(cfg.get("uc_delta", {}))

    elif backend == "onprem_sql":
        from .store.onprem_sql import OnPremSQLStore
        _store = OnPremSQLStore(cfg.get("onprem_sql", {}))

    else:
        raise ValueError(
            f"Unknown STORE_BACKEND '{backend}'. "
            "Valid values: lakebase | uc_delta | onprem_sql"
        )

    return _store


def get_store() -> Store:
    """FastAPI dependency — returns the initialised store."""
    if _store is None:
        return init_store()
    return _store


# ── Convenience pass-throughs used by legacy route code ──────────────────────

def query(sql: str, params: tuple = ()) -> list[dict]:
    return get_store().query(sql, params)


def execute(sql: str, params: tuple = ()) -> None:
    return get_store().execute(sql, params)


def table(name: str) -> str:
    return get_store().table(name)
