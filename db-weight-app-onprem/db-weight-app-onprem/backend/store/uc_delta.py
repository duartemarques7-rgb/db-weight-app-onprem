"""
backend/store/uc_delta.py
Unity Catalog Delta store — databricks-sql-connector + SP OAuth (M2M).
Unchanged from v2.
"""
from __future__ import annotations
import logging
import os
from typing import Any

from databricks import sql as dbsql

from .base import Store

logger = logging.getLogger(__name__)


class UCDeltaStore(Store):
    def __init__(self, cfg: dict) -> None:
        self._cfg = cfg
        self._conn = None

    def _conn_fresh(self):
        if self._conn is None:
            self._conn = dbsql.connect(
                server_hostname=self._cfg["host"],
                http_path=self._cfg["http_path"],
                access_token=self._cfg.get("token") or os.environ.get("DATABRICKS_TOKEN"),
            )
        return self._conn

    @staticmethod
    def _to_dicts(cursor) -> list[dict[str, Any]]:
        cols = [d[0] for d in cursor.description]
        return [dict(zip(cols, row)) for row in cursor.fetchall()]

    def query(self, sql: str, params: tuple = ()) -> list[dict[str, Any]]:
        conn = self._conn_fresh()
        with conn.cursor() as cur:
            cur.execute(sql, params or None)
            return self._to_dicts(cur)

    def execute(self, sql: str, params: tuple = ()) -> None:
        conn = self._conn_fresh()
        with conn.cursor() as cur:
            cur.execute(sql, params or None)

    def table(self, name: str) -> str:
        catalog = self._cfg.get("catalog", "main")
        schema = self._cfg.get("schema", "default")
        return f"`{catalog}`.`{schema}`.`{name}`"

    def health(self) -> dict[str, Any]:
        try:
            self.query("SELECT 1")
            return {"backend": "uc_delta", "status": "ok", "host": self._cfg.get("host")}
        except Exception as e:
            return {"backend": "uc_delta", "status": "error", "detail": str(e)}
