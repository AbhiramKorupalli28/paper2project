"""Gemini-only LLM adapter for Stage 1 (Decomposition) and Stage 5 (Roadmap).

Uses Google Gemini (GEMINI_API_KEY) with automatic retry and fallback across
compatible Gemini models on transient 503/429 spikes. Returns None when no key
is configured or all Gemini models fail, so callers can invoke the clearly-labeled
deterministic NLP fallback.
"""
from __future__ import annotations

import json
import logging
import re
import time
from typing import Any

from app.core.config import settings

logger = logging.getLogger(__name__)

_LAST_LLM_ERROR: str = ""


def get_last_llm_error() -> str:
    return _LAST_LLM_ERROR


def _extract_json_block(text: str) -> dict[str, Any] | None:
    if not text:
        return None
    text = text.strip()
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.DOTALL)
    if fence:
        try:
            parsed = json.loads(fence.group(1))
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end > start:
        try:
            parsed = json.loads(text[start : end + 1])
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass
    return None


def get_active_llm_status() -> dict[str, Any]:
    if settings.GEMINI_API_KEY:
        return {"provider": "gemini", "model": settings.GEMINI_MODEL, "configured": True}
    return {
        "provider": "nlp_fallback",
        "model": "deterministic-extractive-nlp",
        "configured": False,
        "note": "Set GEMINI_API_KEY in environment variables for Gemini-powered Stage 1 & Stage 5.",
    }


def _call_gemini(prompt: str, system_instruction: str = "") -> tuple[dict[str, Any] | None, str]:
    global _LAST_LLM_ERROR
    try:
        from google import genai
        from google.genai import types
    except Exception as exc:
        _LAST_LLM_ERROR = f"google-genai import error: {exc}"
        return None, ""

    candidate_models = list(
        dict.fromkeys(
            [
                settings.GEMINI_MODEL,
                "gemini-3.5-flash-lite",
                "gemini-3.5-flash",
                "gemini-2.5-flash-lite",
            ]
        )
    )
    client = genai.Client(api_key=settings.GEMINI_API_KEY)
    cfg = types.GenerateContentConfig(
        temperature=0.2,
        response_mime_type="application/json",
        system_instruction=system_instruction or None,
    )

    last_exc: Exception | None = None
    for model_name in candidate_models:
        for attempt in range(2):
            try:
                resp = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=cfg,
                )
                text = getattr(resp, "text", "") or ""
                parsed = _extract_json_block(text)
                if not parsed:
                    _LAST_LLM_ERROR = f"Gemini ({model_name}) returned non-JSON text."
                    break
                _LAST_LLM_ERROR = ""
                return parsed, f"gemini:{model_name}"
            except Exception as exc:
                last_exc = exc
                msg = str(exc)
                logger.warning("Gemini API call failed (%s, attempt %d): %s", model_name, attempt + 1, exc)
                if any(tok in msg for tok in ("503", "UNAVAILABLE", "429", "RESOURCE_EXHAUSTED")):
                    if attempt == 0:
                        time.sleep(1.5)
                        continue
                    break
                if "404" in msg or "NOT_FOUND" in msg:
                    break
                _LAST_LLM_ERROR = f"Gemini ({model_name}) error: {exc}"
                return None, ""

    _LAST_LLM_ERROR = f"Gemini fallback models exhausted: {last_exc}"
    return None, ""


def generate_json(
    prompt: str, system_instruction: str = ""
) -> tuple[dict[str, Any] | None, str, str]:
    """Return (parsed_json_or_None, provider_name, model_name) using Gemini API only."""
    if settings.GEMINI_API_KEY:
        data, model_id = _call_gemini(prompt, system_instruction)
        if data:
            return data, "gemini", model_id
    return None, "nlp_fallback", "deterministic-extractive-nlp"
