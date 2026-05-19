# SAP Sustainability App — v3 (On-Premise SQL + UC Secret Scope)

A Databricks App that tracks packaging sustainability data from an on-premise
SQL Server database, deployed and managed entirely from a UC-enabled Databricks
workspace — no local IDE or CLI required.

Built on top of the v2 pluggable storage architecture. v3 adds a third backend:
**`onprem_sql`** — connects to an on-premise SQL Server using credentials stored
in a **Databricks UC Secret Scope** (no plaintext passwords anywhere).

## What's new in v3

| Area | v2 | v3 |
|------|----|----|
| New backend | — | `onprem_sql` via pyodbc + UC Secret Scope |
| Tables | `materials`, `products`, `packaging_entries` | Single table: `SAP_PAD_SUSTAINABILITY_component_DEV` (GLOBAL db) |
| Deployment | CLI only | **CLI or from inside the Databricks workspace** |
| Credentials | In config YAML | In UC Secret Scope (zero plaintext) |

## Architecture

```
backend/
├── main.py                   FastAPI app + static SPA mount
├── llm.py                    Model Serving client (optional AI weight suggest)
├── db.py                     Store factory (lakebase | uc_delta | onprem_sql)
├── store/
│   ├── base.py               Store interface
│   ├── lakebase.py           psycopg2 + OAuth token refresh (v2, unchanged)
│   ├── uc_delta.py           databricks-sql-connector (v2, unchanged)
│   ├── onprem_sql.py         pyodbc + UC Secret Scope (NEW in v3)
│   └── _sql.py               ? → %s rewrite for psycopg2
└── routes/
    ├── components.py          NEW — single-table router for SAP table
    ├── materials.py           v2 (kept for reference)
    ├── products.py            v2 (kept for reference)
    └── packaging.py           v2 (kept for reference)

config/
├── config.onprem_sql.yaml    NEW — on-prem SQL config (no secrets)
├── config.lakebase.yaml      v2 Lakebase config
└── config.uc_delta.yaml      v2 UC Delta config

setup/
├── setup_onprem_sql.py       NEW — creates UC secret scope + stores credentials
├── setup_uc_delta.py         v2 UC Delta setup notebook
└── setup_lakebase.py         v2 Lakebase setup notebook
```

`STORE_BACKEND=lakebase|uc_delta|onprem_sql` (set via `app.yaml`) selects the
implementation at startup.

## Quickstart (v3 — on-prem SQL, deploy from workspace)

```
# 1. Link this repo in Databricks: Workspace → Repos → Add Repo
# 2. Run setup/setup_onprem_sql.py as a notebook (fill in the widgets)
# 3. Edit config/config.onprem_sql.yaml with your host/port
# 4. Run deploy.py as a notebook with WORKSPACE_DEPLOY=true
```

See `docs/DEPLOYMENT_GUIDE_ONPREM.md` for the full step-by-step guide.

## Quickstart (v2 — Lakebase or UC Delta, CLI deploy)

```bash
# Run the appropriate setup notebook in the workspace, then:
python3 deploy.py config/config.lakebase.yaml --profile DEFAULT
# or
python3 deploy.py config/config.uc_delta.yaml --profile DEFAULT
```

## API (v3 — onprem_sql backend)

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/v1/components` | List / search SAP components |
| GET | `/api/v1/components/{id}` | Single component detail |
| GET | `/api/v1/stats/summary` | Top-line metrics |
| GET | `/api/v1/stats/by-material-type` | Aggregates by material type |
| GET | `/api/v1/stats/by-region` | Aggregates by region |
| GET | `/api/v1/_diag` | Backend identity + connection state |
| GET | `/health` | Liveness probe |

## Target table (v3)

```
GLOBAL.dbo.SAP_PAD_SUSTAINABILITY_component_DEV
```

Credentials (username + password) are stored in a UC Secret Scope and never
appear in config files or environment variables.
