"""LLM provider adapters (Google Gemini, OpenAI-compatible/Ollama, Built-in Engine)."""

from __future__ import annotations

import json
import os
import re
from typing import Any, Dict, List, Optional, Tuple

import requests

from story_engine.builtin_engine import generate_builtin_chapter
from story_engine.prompts import build_llm_messages


def _extract_json_object(raw_text: str) -> Dict[str, Any]:
    """Extract and parse a JSON object from raw LLM text output."""
    text = raw_text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    match = re.search(r"\{[\s\S]*\}", text)
    if match:
        parsed = json.loads(match.group(0))
        if isinstance(parsed, dict):
            return parsed
    raise ValueError("LLM response did not contain a valid JSON object.")


def _call_gemini(
    *,
    api_key: str,
    model: str,
    system_prompt: str,
    user_prompt: str,
    timeout: int = 45,
) -> Dict[str, Any]:
    clean_model = (model or "gemini-2.5-flash").strip()
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{clean_model}:generateContent"
    payload = {
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
        "generationConfig": {
            "temperature": 0.85,
            "responseMimeType": "application/json",
        },
    }
    resp = requests.post(
        url,
        params={"key": api_key},
        json=payload,
        timeout=timeout,
    )
    if resp.status_code >= 400:
        raise RuntimeError(f"Gemini API error ({resp.status_code}): {resp.text[:300]}")
    data = resp.json()
    candidates = data.get("candidates") or []
    if not candidates:
        raise RuntimeError("Gemini API returned no candidates.")
    parts = candidates[0].get("content", {}).get("parts", [])
    text = "".join(p.get("text", "") for p in parts)
    return _extract_json_object(text)


def _call_openai_compatible(
    *,
    api_key: str,
    base_url: str,
    model: str,
    system_prompt: str,
    user_prompt: str,
    timeout: int = 45,
) -> Dict[str, Any]:
    clean_base = (base_url or "https://api.openai.com/v1").rstrip("/")
    url = f"{clean_base}/chat/completions"
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    payload: Dict[str, Any] = {
        "model": (model or "gpt-4o-mini").strip(),
        "temperature": 0.85,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    if "openai.com" in clean_base or "groq.com" in clean_base:
        payload["response_format"] = {"type": "json_object"}

    resp = requests.post(url, headers=headers, json=payload, timeout=timeout)
    if resp.status_code >= 400:
        raise RuntimeError(f"OpenAI-compatible API error ({resp.status_code}): {resp.text[:300]}")
    data = resp.json()
    choices = data.get("choices") or []
    if not choices:
        raise RuntimeError("OpenAI-compatible API returned no choices.")
    content = choices[0].get("message", {}).get("content", "")
    return _extract_json_object(content)


def resolve_effective_provider(
    requested_provider: Optional[str],
    runtime_config: Optional[Dict[str, Any]] = None,
) -> Tuple[str, Dict[str, str]]:
    """Determine which provider and credentials to use for a generation request."""
    cfg = runtime_config or {}
    gemini_key = (cfg.get("gemini_api_key") or os.getenv("GEMINI_API_KEY", "")).strip()
    gemini_model = (cfg.get("gemini_model") or os.getenv("GEMINI_MODEL", "gemini-2.5-flash")).strip()
    openai_key = (cfg.get("openai_api_key") or os.getenv("OPENAI_API_KEY", "")).strip()
    openai_base = (cfg.get("openai_base_url") or os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")).strip()
    openai_model = (cfg.get("openai_model") or os.getenv("OPENAI_MODEL", "gpt-4o-mini")).strip()

    pref = (requested_provider or os.getenv("STORY_PROVIDER", "auto")).strip().lower()
    creds = {
        "gemini_api_key": gemini_key,
        "gemini_model": gemini_model,
        "openai_api_key": openai_key,
        "openai_base_url": openai_base,
        "openai_model": openai_model,
    }

    if pref == "builtin":
        return "builtin", creds
    if pref == "gemini":
        return ("gemini" if gemini_key else "builtin"), creds
    if pref == "openai":
        is_local = "localhost" in openai_base or "127.0.0.1" in openai_base
        return ("openai" if (openai_key or is_local) else "builtin"), creds

    # auto mode
    if gemini_key:
        return "gemini", creds
    if openai_key:
        return "openai", creds
    return "builtin", creds


def generate_story_turn(
    *,
    story: Dict[str, Any],
    characters: List[Dict[str, Any]],
    events: List[Dict[str, Any]],
    recent_segments: List[Dict[str, Any]],
    user_decision: str,
    next_chapter_num: int,
    requested_provider: Optional[str] = None,
    runtime_config: Optional[Dict[str, Any]] = None,
) -> Tuple[Dict[str, Any], str, Optional[str]]:
    """
    Generate the next story segment using the configured provider.
    Returns (structured_payload, provider_used, fallback_warning_or_none).
    """
    effective, creds = resolve_effective_provider(requested_provider, runtime_config)

    if effective == "builtin":
        payload = generate_builtin_chapter(
            story=story,
            characters=characters,
            events=events,
            user_decision=user_decision,
            next_chapter_num=next_chapter_num,
        )
        return payload, "builtin", None

    prompts = build_llm_messages(
        story=story,
        characters=characters,
        events=events,
        recent_segments=recent_segments,
        user_decision=user_decision,
        next_chapter_num=next_chapter_num,
    )

    try:
        if effective == "gemini":
            payload = _call_gemini(
                api_key=creds["gemini_api_key"],
                model=creds["gemini_model"],
                system_prompt=prompts["system"],
                user_prompt=prompts["user"],
            )
            return payload, f"gemini ({creds['gemini_model']})", None

        if effective == "openai":
            payload = _call_openai_compatible(
                api_key=creds["openai_api_key"],
                base_url=creds["openai_base_url"],
                model=creds["openai_model"],
                system_prompt=prompts["system"],
                user_prompt=prompts["user"],
            )
            return payload, f"openai ({creds['openai_model']})", None
    except Exception as exc:
        fallback_payload = generate_builtin_chapter(
            story=story,
            characters=characters,
            events=events,
            user_decision=user_decision,
            next_chapter_num=next_chapter_num,
        )
        return (
            fallback_payload,
            "builtin (fallback)",
            f"External provider '{effective}' failed ({exc}); seamlessly continued with Built-in Autonomous Engine.",
        )

    payload = generate_builtin_chapter(
        story=story,
        characters=characters,
        events=events,
        user_decision=user_decision,
        next_chapter_num=next_chapter_num,
    )
    return payload, "builtin", None


def test_provider_connection(
    provider: str,
    runtime_config: Dict[str, Any],
) -> Dict[str, Any]:
    """Verify connectivity to Gemini or an OpenAI-compatible endpoint."""
    prov = (provider or "builtin").strip().lower()
    if prov == "builtin":
        return {"ok": True, "provider": "builtin", "message": "Built-in Autonomous Indian Story Engine is ready offline."}

    _, creds = resolve_effective_provider(prov, runtime_config)
    test_sys = 'Return ONLY valid JSON: {"status": "ok", "greeting": "Namaste"}'
    test_usr = "Confirm connection."

    try:
        if prov == "gemini":
            if not creds["gemini_api_key"]:
                return {"ok": False, "provider": "gemini", "message": "Gemini API key is empty."}
            res = _call_gemini(
                api_key=creds["gemini_api_key"],
                model=creds["gemini_model"],
                system_prompt=test_sys,
                user_prompt=test_usr,
                timeout=15,
            )
            return {"ok": True, "provider": "gemini", "message": f"Connected to {creds['gemini_model']}: {res.get('greeting', 'OK')}"}

        if prov == "openai":
            res = _call_openai_compatible(
                api_key=creds["openai_api_key"],
                base_url=creds["openai_base_url"],
                model=creds["openai_model"],
                system_prompt=test_sys,
                user_prompt=test_usr,
                timeout=15,
            )
            return {"ok": True, "provider": "openai", "message": f"Connected to {creds['openai_model']}: {res.get('greeting', 'OK')}"}
    except Exception as exc:
        return {"ok": False, "provider": prov, "message": str(exc)}

    return {"ok": False, "provider": prov, "message": f"Unknown provider '{prov}'."}
