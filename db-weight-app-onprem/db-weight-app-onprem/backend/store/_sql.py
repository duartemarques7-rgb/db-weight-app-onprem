"""
backend/store/_sql.py
Utility: rewrite ? placeholders to %s for psycopg2 (Lakebase).
"""
import re

def to_psycopg2(sql: str) -> str:
    """Replace ? placeholders with %s for psycopg2 compatibility."""
    return re.sub(r'\?', '%s', sql)
