"""
backend/llm.py
Model Serving client — sends a chat prompt and parses JSON back.
Used by /api/v1/suggest/weight when llm.enabled = true in config.
"""
from __future__ import annotations
import json
import logging
import os
import re
import httpx

logger = logging.getLogger(__name__)

_endpoint: str = ""
_enabled: bool = False


def init_llm(cfg: dict) -> None:
    global _endpoint, _enabled
    _enabled = cfg.get("enabled", False)
    _endpoint = cfg.get("endpoint", "")
    if _enabled:
        logger.info("LLM enabled, endpoint: %s", _endpoint)
    else:
        logger.info("LLM disabled")


async def suggest_weight(description: str) -> dict:
    """Ask the LLM to estimate a weight in grams. Returns {weight_grams, confidence}."""
    if not _enabled or not _endpoint:
        return {"weight_grams": None, "confidence": None, "error": "LLM not configured"}

    host = os.environ.get("DATABRICKS_HOST", "").rstrip("/")
    token = os.environ.get("DATABRICKS_TOKEN", "")

    prompt = (
        f"Estimate the weight in grams of this packaging component: {description}. "
        "Respond ONLY with valid JSON: {\"weight_grams\": <number>, \"confidence\": <0-1>}"
    )

    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(
            f"{host}{_endpoint}",
            headers={"Authorization": f"Bearer {token}"},
            json={"messages": [{"role": "user", "content": prompt}], "max_tokens": 100},
        )
        resp.raise_for_status()
        text = resp.json()["choices"][0]["message"]["content"]
        match = re.search(r'\{.*\}', text, re.DOTALL)
        if match:
            return json.loads(match.group())
        return {"weight_grams": None, "confidence": None, "error": "Could not parse LLM response"}
