# Databricks notebook source
# setup/setup_onprem_sql.py
#
# PURPOSE
# -------
# Creates a Databricks UC Secret Scope and stores the on-premise SQL Server
# credentials so the app can retrieve them at runtime without any plaintext
# passwords in config files or environment variables.
#
# PREREQUISITES
# -------------
#  - Run on a UC-enabled cluster (or serverless compute) attached to the
#    workspace where the app will be deployed.
#  - Your user (or the service principal running this notebook) must have the
#    "MANAGE" privilege on secret scopes, OR you can ask a workspace admin to
#    run the scope-creation cell for you.
#
# HOW TO RUN
# ----------
#  1. Import this file into your Databricks workspace:
#        Workspace → Import → select this .py file
#  2. Attach to any cluster (or use serverless).
#  3. Fill in the widget values in the first cell.
#  4. Run All.

# COMMAND ----------

# ── 0. Widgets (fill these in before running) ─────────────────────────────────

dbutils.widgets.text("scope_name",    "onprem-sql-secrets",   "Secret Scope Name")
dbutils.widgets.text("sql_host",      "",                      "SQL Server Host")
dbutils.widgets.text("sql_port",      "1433",                  "SQL Server Port")
dbutils.widgets.text("sql_database",  "GLOBAL",                "Database Name")
dbutils.widgets.text("sql_username",  "",                      "SQL Username")
dbutils.widgets.text("sql_password",  "",                      "SQL Password (will be stored as secret)")
dbutils.widgets.text("app_sp_name",   "",                      "App Service Principal name (for READ grant, optional)")

scope     = dbutils.widgets.get("scope_name")
sql_host  = dbutils.widgets.get("sql_host")
sql_port  = dbutils.widgets.get("sql_port")
sql_db    = dbutils.widgets.get("sql_database")
username  = dbutils.widgets.get("sql_username")
password  = dbutils.widgets.get("sql_password")
app_sp    = dbutils.widgets.get("app_sp_name")

print(f"Scope:    {scope}")
print(f"Host:     {sql_host}:{sql_port}")
print(f"Database: {sql_db}")
print(f"Username: {username}")
print(f"Password: {'*' * len(password)}")

# COMMAND ----------

# ── 1. Create the secret scope (skip if it already exists) ────────────────────

existing_scopes = [s.name for s in dbutils.secrets.listScopes()]

if scope in existing_scopes:
    print(f"ℹ️  Scope '{scope}' already exists — skipping creation.")
else:
    # AKV-backed scope (recommended for production):
    #   Use the Databricks CLI or REST API — dbutils cannot create AKV scopes.
    #   For a Databricks-managed scope (fine for dev):
    try:
        # This uses the Databricks REST API via the SDK
        from databricks.sdk import WorkspaceClient
        w = WorkspaceClient()
        w.secrets.create_scope(scope=scope)
        print(f"✅  Created secret scope '{scope}'.")
    except Exception as e:
        print(f"❌  Could not create scope via SDK: {e}")
        print("    Ask a workspace admin to run:")
        print(f"      databricks secrets create-scope {scope}")
        raise

# COMMAND ----------

# ── 2. Store the credentials ──────────────────────────────────────────────────

from databricks.sdk import WorkspaceClient
w = WorkspaceClient()

secrets_to_set = {
    "sql-username": username,
    "sql-password": password,
    # Store the host and db as secrets too (optional — they're also in the YAML)
    # "sql-host":     sql_host,
    # "sql-database": sql_db,
}

for key, value in secrets_to_set.items():
    if not value:
        print(f"⚠️  Skipping '{key}' — value is empty.")
        continue
    w.secrets.put_secret(scope=scope, key=key, string_value=value)
    print(f"✅  Stored secret: {scope}/{key}")

# COMMAND ----------

# ── 3. Grant READ to the app's service principal (if provided) ────────────────

if app_sp:
    try:
        w.secrets.put_acl(scope=scope, principal=app_sp, permission="READ")
        print(f"✅  Granted READ on scope '{scope}' to '{app_sp}'.")
    except Exception as e:
        print(f"⚠️  Could not grant ACL: {e}")
        print("    You may need to do this manually or ask an admin.")
else:
    print("ℹ️  No app service principal provided — skipping ACL grant.")
    print("    Remember to grant READ on the scope to the identity the app runs as.")

# COMMAND ----------

# ── 4. Verify ─────────────────────────────────────────────────────────────────

print("\n── Secrets in scope ──────────────────────────────────────────────────────")
for s in w.secrets.list_secrets(scope=scope):
    print(f"  {s.key}")

print("\n── ACLs on scope ─────────────────────────────────────────────────────────")
for acl in w.secrets.list_acls(scope=scope):
    print(f"  {acl.principal}  →  {acl.permission}")

print("\n✅  Setup complete.")
print(f"\nAdd this to your config/config.onprem_sql.yaml:")
print(f"  onprem_sql:")
print(f"    host: \"{sql_host}\"")
print(f"    port: {sql_port}")
print(f"    database: \"{sql_db}\"")
print(f"    secret_scope: \"{scope}\"")
print(f"    username_key: \"sql-username\"")
print(f"    password_key: \"sql-password\"")
