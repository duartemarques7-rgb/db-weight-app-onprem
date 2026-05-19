# Databricks notebook source
# setup/setup_uc_delta.py
# Original v2 UC Delta setup notebook — creates schema, tables, synthetic data.

# COMMAND ----------
dbutils.widgets.text("catalog", "main", "Catalog")
dbutils.widgets.text("schema", "jnj_packaging", "Schema")

catalog = dbutils.widgets.get("catalog")
schema  = dbutils.widgets.get("schema")

spark.sql(f"CREATE CATALOG IF NOT EXISTS {catalog}")
spark.sql(f"CREATE SCHEMA IF NOT EXISTS {catalog}.{schema}")
print(f"✅  Created {catalog}.{schema}")

# COMMAND ----------
spark.sql(f"""
CREATE TABLE IF NOT EXISTS {catalog}.{schema}.products (
  product_id   STRING NOT NULL,
  product_name STRING,
  brand        STRING,
  category     STRING,
  sub_category STRING,
  sku          STRING,
  unit_size    STRING,
  created_at   TIMESTAMP DEFAULT current_timestamp()
) USING DELTA
""")

spark.sql(f"""
CREATE TABLE IF NOT EXISTS {catalog}.{schema}.materials (
  material_id   STRING NOT NULL,
  material_name STRING,
  material_type STRING,
  recyclable    BOOLEAN,
  co2_per_gram  DOUBLE
) USING DELTA
""")

spark.sql(f"""
CREATE TABLE IF NOT EXISTS {catalog}.{schema}.packaging_entries (
  entry_id       STRING NOT NULL,
  product_id     STRING,
  packaging_tier STRING,
  material_id    STRING,
  weight_grams   DOUBLE,
  units_per_pack INT,
  region         STRING,
  captured_by    STRING,
  captured_at    TIMESTAMP DEFAULT current_timestamp(),
  notes          STRING,
  ai_suggested   BOOLEAN DEFAULT false,
  ai_confidence  DOUBLE
) USING DELTA
""")
print("✅  Tables created")
