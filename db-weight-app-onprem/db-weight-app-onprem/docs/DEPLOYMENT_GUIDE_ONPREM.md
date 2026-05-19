# Deployment Guide — On-Premise SQL Backend (UC Workspace)

This guide walks you through deploying the SAP Sustainability App from a
**Unity Catalog-enabled Databricks workspace** — no local IDE or CLI required.

---

## Overview of changes from v2

| Area | Before (v2) | After (v3) |
|------|-------------|------------|
| Storage | Lakebase or UC Delta tables | On-premise SQL Server |
| Credential handling | Hardcoded in config | UC Secret Scope (no plaintext) |
| Tables | `materials`, `products`, `packaging_entries` | `SAP_PAD_SUSTAINABILITY_component_DEV` (single table in `GLOBAL` db) |
| Deployment | Local CLI only | **Also deployable from inside the workspace** |

---

## Step 1 — Push the new files to GitHub

The following files are new or changed and must be committed to your repo:

```
config/config.onprem_sql.yaml       ← new: connection config (no secrets)
backend/store/onprem_sql.py         ← new: on-prem SQL store
backend/db.py                       ← updated: adds onprem_sql selection
backend/routes/components.py        ← new: replaces materials/products/packaging
backend/main.py                     ← updated: registers components router
setup/setup_onprem_sql.py           ← new: secret scope setup notebook
deploy.py                           ← updated: supports notebook-mode deploy
requirements.txt                    ← updated: adds pyodbc + databricks-sdk
```

Commit and push these to the `main` branch of `db-weight-app`.

---

## Step 2 — Link the repo to your Databricks workspace (Repos)

1. In the Databricks workspace sidebar, go to **Workspace → Repos**.
2. Click **Add repo** → paste your GitHub repo URL:
   `https://github.com/duartemarques7-rgb/db-weight-app`
3. Click **Create Repo**. Databricks clones it into your workspace.
4. From now on, you can pull updates from GitHub directly in the workspace UI
   without touching a terminal.

> **Tip:** Enable **Git folder (Repos) auto-sync** in workspace settings if you
> want pushes to `main` to reflect automatically.

---

## Step 3 — Set up the UC Secret Scope

1. In the workspace, open **Workspace → your repo → setup/setup_onprem_sql.py**.
2. Attach to a **serverless** cluster (or any UC-enabled cluster).
3. Fill in the widgets at the top of the notebook:
   - **scope_name**: `onprem-sql-secrets` (must match `config.onprem_sql.yaml`)
   - **sql_host**: your SQL Server hostname or IP
   - **sql_port**: `1433` (default)
   - **sql_database**: `GLOBAL`
   - **sql_username** / **sql_password**: your SQL login
   - **app_sp_name**: the service principal name the Databricks App runs as
     (find it under **Settings → Service Principals**)
4. Click **Run All**.

The notebook will:
- Create the secret scope
- Store `sql-username` and `sql-password` as secrets
- Grant READ on the scope to your app's service principal
- Print a verification summary

---

## Step 4 — Fill in `config/config.onprem_sql.yaml`

Open the file in the workspace editor and fill in the non-secret values:

```yaml
store_backend: onprem_sql

onprem_sql:
  host: "sqlserver.corp.example.com"   # ← your actual host
  port: 1433
  database: "GLOBAL"
  driver: "ODBC Driver 18 for SQL Server"
  table: "SAP_PAD_SUSTAINABILITY_component_DEV"
  secret_scope: "onprem-sql-secrets"
  username_key: "sql-username"
  password_key: "sql-password"

databricks:
  app_name: "sap-sustainability-app"
  workspace_path: "/Workspace/Apps/sap-sustainability-app"
```

Commit and push this file. **Do not put passwords here** — they live in the
secret scope created in Step 3.

---

## Step 5 — Create the Databricks App

1. In the workspace, go to **Apps** (left sidebar).
2. Click **Create App**.
3. Give it the name from your config: `sap-sustainability-app`.
4. Under **Source code path**, enter the workspace path from your config:
   `/Workspace/Apps/sap-sustainability-app`
   *(this is where `deploy.py` will upload the source)*
5. Save — the app is created but not yet deployed.

---

## Step 6 — Deploy from the workspace (no CLI)

### Option A: Run `deploy.py` as a Databricks notebook

1. Open **deploy.py** in your repo (it's a valid Python notebook).
2. Add two widgets (the notebook auto-creates them on first run):
   - `WORKSPACE_DEPLOY` = `true`
   - `CONFIG_CONTENT` = *(paste the full contents of `config.onprem_sql.yaml`)*
3. Click **Run All**.

`deploy.py` will:
- Upload the config YAML and source tree to the workspace path
- Render `app.yaml` with the correct env vars
- Call the Databricks SDK to trigger deployment

### Option B: Use the Databricks CLI (from any terminal)

```bash
python3 deploy.py config/config.onprem_sql.yaml --profile DEFAULT
```

---

## Step 7 — Verify

1. In **Apps**, find `sap-sustainability-app` and click its URL.
2. The health endpoint should return `{"status": "ok"}`:
   `https://<app-url>/health`
3. The diagnostic endpoint shows the backend:
   `https://<app-url>/api/v1/_diag`
   Expected response:
   ```json
   {"backend": "onprem_sql", "status": "ok", "host": "...", "database": "GLOBAL", "table": "SAP_PAD_SUSTAINABILITY_component_DEV"}
   ```
4. List components:
   `https://<app-url>/api/v1/components?limit=10`

---

## Updating the app after code changes

1. Edit files directly in the workspace repo (or push from GitHub).
2. Re-run `deploy.py` as a notebook (Step 6, Option A).
   - You do **not** need to touch the config again — just re-run the deploy.

---

## Troubleshooting

| Symptom | Likely cause | Fix |
|---------|-------------|-----|
| `pyodbc.Error: Data source name not found` | ODBC driver not installed on cluster | Use a runtime with ODBC 17/18 pre-installed, or add an init script |
| `Cannot retrieve secret: DATABRICKS_HOST not set` | App not running as a service principal | Check App identity settings |
| `OperationalError: Login failed` | Wrong credentials in secret scope | Re-run setup notebook with correct values |
| `404 on /api/v1/components` | Old router registered | Confirm `backend/main.py` includes `components_router` |
| Column not found in WHERE clause | Schema mismatch | Edit the WHERE clause in `routes/components.py` to match actual columns |

---

## SQL column note

The routes in `backend/routes/components.py` assume column names like
`component_id`, `component_name`, `material_type`, `region`, `weight_grams`,
`co2_per_gram`. If your actual `SAP_PAD_SUSTAINABILITY_component_DEV` schema
differs, adjust the SQL in `components.py` accordingly — it's clearly
commented for easy modification.
