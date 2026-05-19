# Databricks notebook source
# setup/setup_lakebase.py
# Original v2 Lakebase setup notebook.

# COMMAND ----------
# Fill in your Lakebase connection details in the widgets below,
# then Run All to create the schema and seed data.

dbutils.widgets.text("host",     "", "Lakebase Host")
dbutils.widgets.text("port",     "5432", "Port")
dbutils.widgets.text("database", "", "Database")
dbutils.widgets.text("username", "", "Username")
dbutils.widgets.text("password", "", "Password")

import psycopg2

conn = psycopg2.connect(
    host=dbutils.widgets.get("host"),
    port=int(dbutils.widgets.get("port")),
    dbname=dbutils.widgets.get("database"),
    user=dbutils.widgets.get("username"),
    password=dbutils.widgets.get("password"),
)

with conn.cursor() as cur:
    cur.execute("""
    CREATE TABLE IF NOT EXISTS products (
        product_id   TEXT PRIMARY KEY,
        product_name TEXT, brand TEXT, category TEXT,
        sub_category TEXT, sku TEXT, unit_size TEXT,
        created_at   TIMESTAMPTZ DEFAULT now()
    )""")
    cur.execute("""
    CREATE TABLE IF NOT EXISTS materials (
        material_id   TEXT PRIMARY KEY,
        material_name TEXT, material_type TEXT,
        recyclable    BOOLEAN, co2_per_gram DOUBLE PRECISION
    )""")
    cur.execute("""
    CREATE TABLE IF NOT EXISTS packaging_entries (
        entry_id       TEXT PRIMARY KEY,
        product_id     TEXT, packaging_tier TEXT, material_id TEXT,
        weight_grams   DOUBLE PRECISION, units_per_pack INT,
        region TEXT, captured_by TEXT,
        captured_at    TIMESTAMPTZ DEFAULT now(),
        notes TEXT, ai_suggested BOOLEAN DEFAULT false,
        ai_confidence DOUBLE PRECISION
    )""")
    conn.commit()

print("✅  Lakebase schema ready")
conn.close()
