"""
backend/store/onprem_sql.py

On-premise SQL Server store — reads credentials from a Databricks UC Secret
Scope so that no plaintext passwords are embedded in config files or app.yaml.

Secret retrieval path (in order of priority):
  1. databricks.sdk (available when running inside a UC-enabled Databricks App)
  2. requests against the Databricks REST API using the Databricks token that
     the Apps runtime injects as DATABRICKS_TOKEN / DATABRICKS_HOST env vars.

Connection is made via pyodbc (ODBC Driver 17/18 for SQL Server).
"""

from __future__ import annotations

import logging
import os
import time
from typing import Any

import pyodbc

from .base import Store

logger = logging.getLogger(__name__)

# ── Secret retrieval ──────────────────────────────────────────────────────────

def _get_secret(scope: str, key: str) -> str:
    """
    Retrieve a secret from a Databricks UC Secret Scope.
    Works both from inside a Databricks App (SDK available) and from a plain
    Python process that has DATABRICKS_HOST + DATABRICKS_TOKEN set.
    """
    # Preferred: databricks-sdk (bundled with Databricks Apps runtime)
    try:
        from databricks.sdk import WorkspaceClient  # type: ignore
        w = WorkspaceClient()
        return w.secrets.get_secret(scope=scope, key=key).value
    except Exception as sdk_err:
        logger.debug("SDK secret retrieval failed (%s); falling back to REST", sdk_err)

    # Fallback: direct REST call
    import requests

    host = os.environ.get("DATABRICKS_HOST", "").rstrip("/")
    token = os.environ.get("DATABRICKS_TOKEN", "")
    if not host or not token:
        raise RuntimeError(
            "Cannot retrieve secret: DATABRICKS_HOST and DATABRICKS_TOKEN must be set "
            "when the Databricks SDK is not available."
        )
    url = f"{host}/api/2.0/secrets/get"
    resp = requests.get(
        url,
        headers={"Authorization": f"Bearer {token}"},
        params={"scope": scope, "key": key},
        timeout=10,
    )
    resp.raise_for_status()
    import base64
    data = resp.json()
    # Databricks returns the value as base64-encoded bytes
    return base64.b64decode(data["value"]).decode()


# ── Store implementation ──────────────────────────────────────────────────────

class OnPremSQLStore(Store):
    """
    Store backed by an on-premise SQL Server database.
    All credentials come from a Databricks UC Secret Scope.
    """

    def __init__(self, cfg: dict) -> None:
        """
        cfg keys (all from config.onprem_sql.yaml → onprem_sql section):
          host, port, database, driver, table,
          secret_scope, username_key, password_key
        """
        self._cfg = cfg
        self._table = cfg["table"]          # SAP_PAD_SUSTAINABILITY_component_DEV
        self._database = cfg["database"]    # GLOBAL
        self._conn: pyodbc.Connection | None = None
        self._connected_at: float = 0.0
        self._MAX_CONN_AGE = 3600           # re-connect after 1 h

    # ── Internal helpers ──────────────────────────────────────────────────────

    def _build_conn_string(self) -> str:
        scope = self._cfg["secret_scope"]
        username = _get_secret(scope, self._cfg["username_key"])
        password = _get_secret(scope, self._cfg["password_key"])

        return (
            f"DRIVER={{{self._cfg['driver']}}};"
            f"SERVER={self._cfg['host']},{self._cfg['port']};"
            f"DATABASE={self._database};"
            f"UID={username};"
            f"PWD={password};"
            "Encrypt=yes;"
            "TrustServerCertificate=no;"
            "Connection Timeout=30;"
        )

    def _conn_fresh(self) -> pyodbc.Connection:
        """Return a live connection, (re-)creating if necessary."""
        age = time.time() - self._connected_at
        if self._conn is None or age > self._MAX_CONN_AGE:
            if self._conn:
                try:
                    self._conn.close()
                except Exception:
                    pass
            logger.info("Opening new SQL Server connection to %s/%s", self._cfg["host"], self._database)
            self._conn = pyodbc.connect(self._build_conn_string(), autocommit=False)
            self._connected_at = time.time()
        return self._conn

    @staticmethod
    def _to_dicts(cursor: pyodbc.Cursor) -> list[dict[str, Any]]:
        cols = [d[0] for d in cursor.description]
        return [dict(zip(cols, row)) for row in cursor.fetchall()]

    # ── Store interface ───────────────────────────────────────────────────────

    def query(self, sql: str, params: tuple = ()) -> list[dict[str, Any]]:
        """Execute a SELECT and return rows as a list of dicts."""
        # Replace ? placeholders — pyodbc uses ? natively, so this is a no-op
        # but kept for parity with the base Store contract.
        conn = self._conn_fresh()
        cursor = conn.cursor()
        try:
            cursor.execute(sql, params)
            return self._to_dicts(cursor)
        except Exception as exc:
            logger.error("query failed: %s | sql=%s", exc, sql)
            raise
        finally:
            cursor.close()

    def execute(self, sql: str, params: tuple = ()) -> None:
        """Execute a DML statement (INSERT / UPDATE / DELETE)."""
        conn = self._conn_fresh()
        cursor = conn.cursor()
        try:
            cursor.execute(sql, params)
            conn.commit()
        except Exception as exc:
            conn.rollback()
            logger.error("execute failed: %s | sql=%s", exc, sql)
            raise
        finally:
            cursor.close()

    def table(self, name: str) -> str:
        """
        Return the fully-qualified table reference for use in SQL.
        With on-prem SQL Server the table lives directly in the GLOBAL database,
        so we just return the table name (optionally schema-qualified).
        """
        # If the caller asks for the canonical table name, return it.
        # Other names are passed through for forward-compat.
        if name in ("component", "components", self._table):
            return f"[{self._table}]"
        return f"[{name}]"

    def health(self) -> dict[str, Any]:
        try:
            rows = self.query("SELECT 1 AS ok")
            return {
                "backend": "onprem_sql",
                "status": "ok" if rows else "empty",
                "host": self._cfg["host"],
                "database": self._database,
                "table": self._table,
            }
        except Exception as exc:
            return {"backend": "onprem_sql", "status": "error", "detail": str(exc)}
