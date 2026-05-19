"""
backend/store/lakebase.py
Lakebase (Postgres) store — psycopg2 + OAuth token refresh.
Unchanged from v2.
"""
from __future__ import annotations
import logging
import os
import time
from typing import Any

import psycopg2
import psycopg2.extras
import requests

from .base import Store
from ._sql import to_psycopg2

logger = logging.getLogger(__name__)


class LakebaseStore(Store):
    def __init__(self, cfg: dict) -> None:
        self._cfg = cfg
        self._conn = None
        self._token_expiry = 0.0

    def _get_token(self) -> str:
        now = time.time()
        if now < self._token_expiry - 30:
            return self._token
        resp = requests.post(
            self._cfg["token_url"],
            data={
                "grant_type": "client_credentials",
                "client_id": self._cfg["client_id"],
                "client_secret": self._cfg["client_secret"],
                "scope": self._cfg.get("scope", ""),
            },
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()
        self._token = data["access_token"]
        self._token_expiry = now + data.get("expires_in", 3600)
        return self._token

    def _conn_fresh(self):
        token = self._get_token()
        if self._conn is None or self._conn.closed:
            self._conn = psycopg2.connect(
                host=self._cfg["host"],
                port=self._cfg.get("port", 5432),
                dbname=self._cfg["database"],
                user=self._cfg["username"],
                password=token,
                connect_timeout=15,
            )
        return self._conn

    @staticmethod
    def _to_dicts(cursor) -> list[dict[str, Any]]:
        cols = [d.name for d in cursor.description]
        return [dict(zip(cols, row)) for row in cursor.fetchall()]

    def query(self, sql: str, params: tuple = ()) -> list[dict[str, Any]]:
        conn = self._conn_fresh()
        with conn.cursor() as cur:
            cur.execute(to_psycopg2(sql), params)
            return self._to_dicts(cur)

    def execute(self, sql: str, params: tuple = ()) -> None:
        conn = self._conn_fresh()
        with conn.cursor() as cur:
            cur.execute(to_psycopg2(sql), params)
        conn.commit()

    def table(self, name: str) -> str:
        schema = self._cfg.get("schema", "public")
        return f"{schema}.{name}"

    def health(self) -> dict[str, Any]:
        try:
            self.query("SELECT 1")
            return {"backend": "lakebase", "status": "ok", "host": self._cfg.get("host")}
        except Exception as e:
            return {"backend": "lakebase", "status": "error", "detail": str(e)}
