"""Multi-provider LLM adapter for Stage 1 (Decomposition) and Stage 5 (Roadmap).

Provider resolution order when LLM_PROVIDER=auto:
1. Google Gemini (GEMINI_API_KEY)
2. OpenAI (OPENAI_API_KEY)
3. Local Ollama (OLLAMA_BASE_URL reachable)
4. Returns None so callers can invoke a clearly-labeled deterministic NLP fallback.
"""
from __future__ import annotations

import json
import logging
import re
from typing import Any

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


def _extract_json_block(text: str) -> dict[str, Any] | None:
    if not text:
        return None
    text = text.strip()
    # Try direct JSON parse
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass
    # Try fenced code block
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.DOTALL)
    if fence:
        try:
            parsed = json.loads(fence.group(1))
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass
    # Try outer braces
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
    pref = settings.LLM_PROVIDER
    if pref in ("auto", "gemini") and settings.GEMINI_API_KEY:
        return {"provider": "gemini", "model": settings.GEMINI_MODEL, "configured": True}
    if pref in ("auto", "openai") and settings.OPENAI_API_KEY:
        return {"provider": "openai", "model": settings.OPENAI_MODEL, "configured": True}
    if pref == "ollama":
        return {"provider": "ollama", "model": settings.OLLAMA_MODEL, "configured": True}
    return {
        "provider": "nlp_fallback",
        "model": "deterministic-extractive-nlp",
        "configured": False,
        "note": "Set GEMINI_API_KEY or OPENAI_API_KEY in .env (or run Ollama) for LLM-powered Stage 1 & Stage 5.",
    }


_LAST_LLM_ERROR: str = ""


def get_last_llm_error() -> str:
    return _LAST_LLM_ERROR


def _call_gemini(prompt: str, system_instruction: str = "") -> tuple[dict[str, Any] | None, str]:
    global _LAST_LLM_ERROR
    import time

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
                    # Move on to next fallback model
                    break
                if "404" in msg or "NOT_FOUND" in msg:
                    # Skip unavailable model immediately
                    break
                _LAST_LLM_ERROR = f"Gemini ({model_name}) error: {exc}"
                return None, ""

    _LAST_LLM_ERROR = f"Gemini fallback models exhausted: {last_exc}"
    return None, ""


def _call_openai(prompt: str, system_instruction: str = "") -> tuple[dict[str, Any] | None, str]:
    try:
        messages = []
        if system_instruction:
            messages.append({"role": "system", "content": system_instruction})
        messages.append({"role": "user", "content": prompt})
        with httpx.Client(timeout=45.0) as client:
            resp = client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {settings.OPENAI_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": settings.OPENAI_MODEL,
                    "messages": messages,
                    "temperature": 0.2,
                    "response_format": {"type": "json_object"},
                },
            )
            resp.raise_for_status()
            data = resp.json()
            text = data["choices"][0]["message"]["content"]
            return _extract_json_block(text), f"openai:{settings.OPENAI_MODEL}"
    except Exception as exc:
        logger.warning("OpenAI API call failed: %s", exc)
        return None, ""


def _call_ollama(prompt: str, system_instruction: str = "") -> tuple[dict[str, Any] | None, str]:
    try:
        full_prompt = f"{system_instruction}\n\n{prompt}" if system_instruction else prompt
        with httpx.Client(timeout=60.0) as client:
            resp = client.post(
                f"{settings.OLLAMA_BASE_URL}/api/generate",
                json={
                    "model": settings.OLLAMA_MODEL,
                    "prompt": full_prompt,
                    "format": "json",
                    "stream": False,
                    "options": {"temperature": 0.2},
                },
            )
            resp.raise_for_status()
            text = resp.json().get("response", "")
            return _extract_json_block(text), f"ollama:{settings.OLLAMA_MODEL}"
    except Exception as exc:
        logger.debug("Ollama not reachable: %s", exc)
        return None, ""


def generate_json(
    prompt: str, system_instruction: str = ""
) -> tuple[dict[str, Any] | None, str, str]:
    """Return (parsed_json_or_None, provider_name, model_name)."""
    pref = settings.LLM_PROVIDER

    if pref in ("auto", "gemini") and settings.GEMINI_API_KEY:
        data, model_id = _call_gemini(prompt, system_instruction)
        if data:
            return data, "gemini", model_id

    if pref in ("auto", "openai") and settings.OPENAI_API_KEY:
        data, model_id = _call_openai(prompt, system_instruction)
        if data:
            return data, "openai", model_id

    if pref in ("auto", "ollama"):
        # Quick probe only if explicitly requested or auto without API keys
        if pref == "ollama" or (not settings.GEMINI_API_KEY and not settings.OPENAI_API_KEY):
            try:
                with httpx.Client(timeout=1.5) as client:
                    probe = client.get(f"{settings.OLLAMA_BASE_URL}/api/tags")
                    if probe.status_code == 200:
                        data, model_id = _call_ollama(prompt, system_instruction)
                        if data:
                            return data, "ollama", model_id
            except Exception:
                pass

    return None, "nlp_fallback", "deterministic-extractive-nlp"
