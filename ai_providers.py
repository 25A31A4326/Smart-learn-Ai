"""
Multi-Provider AI Integration & Streaming Engine for SmartLearn AI Assistant.

Official SDK integrations:
  - Google Gemini API (`google-genai`)
  - OpenAI API (`openai`)
  - Anthropic Claude API (`anthropic`)
  - Optional OpenAI-compatible custom endpoint (Ollama, OpenRouter, Groq, etc.)

Security guarantees:
  - API keys stored encrypted at rest (Fernet) in SQLite or read from backend env vars.
  - Encryption key stored in `backend/.secret_key` (gitignored) or `SMARTLEARN_KEY_ENC_SECRET`.
  - NEVER returns plaintext API keys to frontend clients.
  - NEVER prints secret values in logs; exception messages redact key substrings.
  - NEVER claims a provider is "Connected" until a real connection test succeeds.
  - NEVER fabricates AI answers when a provider is unconfigured or fails.
"""

import base64
import json
import os
import re
import time
from typing import Dict, Generator, List, Optional, Tuple

import requests
from cryptography.fernet import Fernet
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from db import BASE_DIR, safe_json_loads, utc_now_iso
from rag_engine import (
    _extract_docx,
    _extract_legacy_binary_office,
    _extract_pdf,
    _extract_pptx,
)

# Optional official SDK imports (gracefully detected at runtime)
try:
    from google import genai as google_genai
    from google.genai import types as genai_types
    HAS_GEMINI_SDK = True
except Exception:
    google_genai = None
    genai_types = None
    HAS_GEMINI_SDK = False

try:
    import openai as openai_sdk
    HAS_OPENAI_SDK = True
except Exception:
    openai_sdk = None
    HAS_OPENAI_SDK = False

try:
    import anthropic as anthropic_sdk
    HAS_ANTHROPIC_SDK = True
except Exception:
    anthropic_sdk = None
    HAS_ANTHROPIC_SDK = False

CHAT_ALLOWED_DOC_EXTS = {".pdf", ".doc", ".docx", ".txt", ".md", ".ppt", ".pptx"}
CHAT_ALLOWED_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}
CHAT_ALLOWED_EXTS = CHAT_ALLOWED_DOC_EXTS | CHAT_ALLOWED_IMAGE_EXTS
MAX_CHAT_FILE_BYTES = 15 * 1024 * 1024  # 15 MB per file

MIME_BY_EXT = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".pdf": "application/pdf",
    ".txt": "text/plain",
    ".md": "text/markdown",
}

PROVIDER_DEFAULTS = [
    {
        "provider_id": "gemini",
        "display_name": "Google Gemini",
        "env_key": "GEMINI_API_KEY",
        "env_model": "GEMINI_MODEL",
        "env_base": "",
        "default_base": "https://generativelanguage.googleapis.com/v1beta",
        "default_model": "gemini-3.5-flash-lite",
        "models": [
            "gemini-3.5-flash-lite",
            "gemini-3.1-flash-lite",
            "gemini-3.6-flash",
            "gemini-3.7-flash",
            "gemini-3.8-flash",
            "gemini-3.5-flash",
        ],
        "supports_vision": True,
        "docs_url": "https://aistudio.google.com/apikey",
        "docs_label": "Google AI Studio",
        "key_placeholder": "AIza...",
        "setup_steps": "Sign in to Google AI Studio and create an API key.",
    },
    {
        "provider_id": "openai",
        "display_name": "OpenAI",
        "env_key": "OPENAI_API_KEY",
        "env_model": "OPENAI_MODEL",
        "env_base": "OPENAI_BASE_URL",
        "default_base": "https://api.openai.com/v1",
        "default_model": "gpt-4o-mini",
        "models": ["gpt-4o-mini", "gpt-4o", "gpt-4.1-mini", "gpt-4.1"],
        "supports_vision": True,
        "docs_url": "https://platform.openai.com/api-keys",
        "docs_label": "OpenAI Platform",
        "key_placeholder": "sk-...",
        "setup_steps": "Create a secret API key in your OpenAI Platform dashboard (billing enabled).",
    },
    {
        "provider_id": "anthropic",
        "display_name": "Anthropic Claude",
        "env_key": "ANTHROPIC_API_KEY",
        "env_model": "ANTHROPIC_MODEL",
        "env_base": "ANTHROPIC_BASE_URL",
        "default_base": "https://api.anthropic.com/v1",
        "default_model": "claude-3-5-sonnet-latest",
        "models": [
            "claude-3-5-sonnet-latest",
            "claude-3-5-haiku-latest",
            "claude-3-7-sonnet-latest",
        ],
        "supports_vision": True,
        "docs_url": "https://console.anthropic.com/settings/keys",
        "docs_label": "Anthropic Console",
        "key_placeholder": "sk-ant-...",
        "setup_steps": "Generate an API key from Anthropic Console under Settings > API Keys.",
    },
    {
        "provider_id": "custom",
        "display_name": "Custom OpenAI-Compatible",
        "env_key": "CUSTOM_AI_API_KEY",
        "env_model": "CUSTOM_AI_MODEL",
        "env_base": "CUSTOM_AI_BASE_URL",
        "default_base": "",
        "default_model": "",
        "models": [],
        "supports_vision": False,
        "docs_url": "https://openrouter.ai/keys",
        "docs_label": "Compatible Endpoint",
        "key_placeholder": "Optional API key",
        "setup_steps": "Connect any OpenAI-compatible server (Ollama, OpenRouter, Groq, DeepSeek, etc.).",
    },
]

PROVIDER_META_MAP = {p["provider_id"]: p for p in PROVIDER_DEFAULTS}

# ───────────────────────── Secret Encryption At Rest ─────────────────────────

_SECRET_KEY_PATH = os.path.join(BASE_DIR, ".secret_key")


def _get_fernet() -> Fernet:
    env_secret = os.environ.get("SMARTLEARN_KEY_ENC_SECRET", "").strip()
    if env_secret:
        try:
            return Fernet(env_secret.encode("utf-8"))
        except Exception:
            # Derive valid 32-byte urlsafe base64 key from arbitrary secret phrase
            import hashlib
            digest = hashlib.sha256(env_secret.encode("utf-8")).digest()
            return Fernet(base64.urlsafe_b64encode(digest))

    if os.path.exists(_SECRET_KEY_PATH):
        with open(_SECRET_KEY_PATH, "rb") as f:
            key = f.read().strip()
        if key:
            return Fernet(key)

    key = Fernet.generate_key()
    with open(_SECRET_KEY_PATH, "wb") as f:
        f.write(key)
    try:
        os.chmod(_SECRET_KEY_PATH, 0o600)
    except Exception:
        pass
    return Fernet(key)


def _encrypt_secret(plain: str) -> str:
    if not plain:
        return ""
    if plain.startswith("enc::"):
        return plain
    token = _get_fernet().encrypt(plain.encode("utf-8")).decode("ascii")
    return f"enc::{token}"


def _decrypt_secret(stored: str) -> str:
    if not stored:
        return ""
    if not stored.startswith("enc::"):
        return stored
    try:
        return _get_fernet().decrypt(stored[5:].encode("ascii")).decode("utf-8")
    except Exception:
        return ""


def _redact_secret(text: str, secret: str) -> str:
    cleaned = str(text or "")
    if secret and len(secret) >= 6:
        cleaned = cleaned.replace(secret, "[REDACTED]")
    # Extra defense against accidentally printing sk- / AIza tokens in error strings
    cleaned = re.sub(r"sk-[A-Za-z0-9_\-]{12,}", "[REDACTED]", cleaned)
    cleaned = re.sub(r"AIza[A-Za-z0-9_\-]{16,}", "[REDACTED]", cleaned)
    return cleaned[:380]


def _is_transient_model_error(raw_error: str) -> bool:
    low = str(raw_error or "").lower()
    return any(
        k in low
        for k in (
            "503",
            "unavailable",
            "high demand",
            "overloaded",
            "504",
            "deadline_exceeded",
            "timed out",
            "timeout",
            "404",
            "not_found",
            "no longer available",
            "connection reset",
        )
    )


def _get_model_candidates(provider_id: str, preferred_model: str, available_models: List[str]) -> List[str]:
    ordered = []
    if preferred_model:
        ordered.append(preferred_model)
    if provider_id == "gemini":
        for m in (
            "gemini-3.5-flash-lite",
            "gemini-3.1-flash-lite",
            "gemini-3.6-flash",
            "gemini-3.7-flash",
            "gemini-3.8-flash",
            "gemini-3.5-flash",
        ):
            if m not in ordered:
                ordered.append(m)
    else:
        for m in available_models or []:
            if m and m not in ordered:
                ordered.append(m)
    return ordered[:4]


def _classify_provider_error(raw_error: str, secret: str = "") -> Tuple[str, str]:
    """
    Map raw SDK/HTTP error messages into one of the exact required statuses:
      'Invalid API Key' | 'Quota Exceeded' | 'Connection Failed'
    """
    safe = _redact_secret(raw_error, secret)
    low = safe.lower()
    if any(
        k in low
        for k in (
            "invalid api key",
            "api_key_invalid",
            "api key not valid",
            "incorrect api key",
            "invalid_api_key",
            "authentication_error",
            "401",
            "unauthorized",
            "permission denied",
            "403",
        )
    ):
        return "Invalid API Key", f"API key was rejected by the provider. Verify the key and permissions. ({safe})"
    if any(
        k in low
        for k in (
            "quota",
            "rate limit",
            "rate_limit",
            "resource_exhausted",
            "insufficient_quota",
            "billing",
            "credit",
            "exceeded",
            "429",
        )
    ):
        return "Quota Exceeded", f"Provider quota, billing limit, or rate limit was reached. ({safe})"
    return "Connection Failed", f"Could not reach the provider or model: {safe}"


# ───────────────────────── Provider Resolution ─────────────────────────

def _sdk_available(provider_id: str) -> bool:
    if provider_id == "gemini":
        return HAS_GEMINI_SDK
    if provider_id == "openai":
        return HAS_OPENAI_SDK
    if provider_id == "anthropic":
        return HAS_ANTHROPIC_SDK
    return HAS_OPENAI_SDK


def _resolve_provider_internal(conn, provider_id: str) -> Optional[Dict]:
    meta = PROVIDER_META_MAP.get(provider_id)
    if not meta:
        return None

    row = conn.execute(
        "SELECT * FROM ai_provider_configs WHERE provider_id = ?",
        (provider_id,),
    ).fetchone()

    env_key = os.environ.get(meta["env_key"], "").strip()
    env_model = os.environ.get(meta["env_model"], "").strip() if meta["env_model"] else ""
    env_base = os.environ.get(meta["env_base"], "").strip() if meta["env_base"] else ""
    env_name = os.environ.get("CUSTOM_AI_NAME", "").strip() if provider_id == "custom" else ""

    db_key = _decrypt_secret(row["api_key_secret"] or "") if row else ""
    db_base = (row["base_url"] or "").strip() if row else ""
    db_model = (row["default_model"] or "").strip() if row else ""
    db_models = safe_json_loads(row["available_models_json"], []) if row else []
    enabled = bool(row["enabled"]) if row else True
    is_default = bool(row["is_default"]) if row else False
    display_name = (row["display_name"] or "").strip() if row else ""

    last_status = (row["last_status"] or "").strip() if row else ""
    last_message = (row["last_message"] or "").strip() if row else ""
    last_latency_ms = int(row["last_latency_ms"] or 0) if row else 0
    last_tested_at = (row["last_tested_at"] or "").strip() if row else ""

    api_key = db_key or env_key
    source = "saved" if db_key else ("env" if env_key else "none")
    base_url = db_base or env_base or meta["default_base"]
    default_model = db_model or env_model or meta["default_model"]

    models = list(
        dict.fromkeys(
            [m for m in (meta["models"] + db_models + ([default_model] if default_model else [])) if m]
        )
    )

    if provider_id == "custom":
        configured = bool(base_url and default_model and enabled)
        if not display_name:
            display_name = env_name or meta["display_name"]
    else:
        configured = bool(api_key and enabled)
        if not display_name:
            display_name = meta["display_name"]

    # Never claim "Connected" without a real passing test!
    if not configured:
        connection_status = "Not Configured"
    elif last_status in {"Connected", "Invalid API Key", "Connection Failed", "Quota Exceeded"}:
        connection_status = last_status
    else:
        connection_status = "Not Tested"

    return {
        "provider_id": provider_id,
        "display_name": display_name,
        "env_var": meta["env_key"],
        "api_key": api_key,
        "base_url": base_url.rstrip("/"),
        "default_model": default_model,
        "models": models,
        "enabled": enabled,
        "is_default": is_default,
        "configured": configured,
        "source": source,
        "supports_vision": meta["supports_vision"],
        "sdk_installed": _sdk_available(provider_id),
        "connection_status": connection_status,
        "last_message": last_message,
        "last_latency_ms": last_latency_ms,
        "last_tested_at": last_tested_at,
        "docs_url": meta["docs_url"],
        "docs_label": meta["docs_label"],
        "key_placeholder": meta["key_placeholder"],
        "setup_steps": meta["setup_steps"],
    }


def list_providers_public(conn) -> Dict:
    """Return safe, secret-free provider list for frontend selector & API Settings UI."""
    providers = []
    default_provider_id = ""
    default_model = ""
    any_configured = False
    any_connected = False

    for meta in PROVIDER_DEFAULTS:
        resolved = _resolve_provider_internal(conn, meta["provider_id"])
        if not resolved:
            continue
        if resolved["configured"]:
            any_configured = True
            if resolved["connection_status"] == "Connected":
                any_connected = True
            if (
                resolved["is_default"]
                and resolved["connection_status"] != "Invalid API Key"
                and not default_provider_id
            ):
                default_provider_id = resolved["provider_id"]
                default_model = resolved["default_model"]

        key_looks_like_url = bool(
            resolved["provider_id"] != "custom"
            and resolved["api_key"].strip().lower().startswith(("http://", "https://"))
        )

        providers.append(
            {
                "provider_id": resolved["provider_id"],
                "display_name": resolved["display_name"],
                "env_var": resolved["env_var"],
                "has_key": bool(resolved["api_key"]),
                "key_looks_like_url": key_looks_like_url,
                "configured": resolved["configured"],
                "enabled": resolved["enabled"],
                "is_default": resolved["is_default"],
                "default_model": resolved["default_model"],
                "base_url": resolved["base_url"] if resolved["provider_id"] == "custom" else "",
                "models": resolved["models"],
                "supports_vision": resolved["supports_vision"],
                "sdk_installed": resolved["sdk_installed"],
                "source": resolved["source"],
                "connection_status": resolved["connection_status"],
                "last_message": resolved["last_message"],
                "last_latency_ms": resolved["last_latency_ms"],
                "last_tested_at": resolved["last_tested_at"],
                "docs_url": resolved["docs_url"],
                "docs_label": resolved["docs_label"],
                "key_placeholder": resolved["key_placeholder"],
                "setup_steps": resolved["setup_steps"],
            }
        )

    if not default_provider_id:
        first_connected = next((p for p in providers if p["connection_status"] == "Connected"), None)
        first_valid = next(
            (p for p in providers if p["configured"] and p["connection_status"] != "Invalid API Key" and not p["key_looks_like_url"]),
            None,
        )
        first_ok = first_connected or first_valid or next((p for p in providers if p["configured"]), None)
        if first_ok:
            default_provider_id = first_ok["provider_id"]
            default_model = first_ok["default_model"]

    return {
        "providers": providers,
        "any_configured": any_configured,
        "any_connected": any_connected,
        "default_provider_id": default_provider_id,
        "default_model": default_model,
        "setup_hint": (
            "Open API Settings in the chatbot header to securely add a Google Gemini, OpenAI, "
            "or Anthropic Claude API key (or set GEMINI_API_KEY / OPENAI_API_KEY / ANTHROPIC_API_KEY in backend/.env)."
        ),
    }


def _persist_test_result(conn, provider_id: str, status: str, message: str, latency_ms: int) -> None:
    meta = PROVIDER_META_MAP[provider_id]
    now = utc_now_iso()
    existing = conn.execute(
        "SELECT provider_id FROM ai_provider_configs WHERE provider_id = ?", (provider_id,)
    ).fetchone()
    if existing:
        conn.execute(
            """
            UPDATE ai_provider_configs
            SET last_status = ?, last_message = ?, last_latency_ms = ?, last_tested_at = ?, updated_at = ?
            WHERE provider_id = ?
            """,
            (status, message[:380], int(latency_ms), now, now, provider_id),
        )
    else:
        conn.execute(
            """
            INSERT INTO ai_provider_configs (
                provider_id, display_name, api_key_secret, base_url, default_model,
                available_models_json, enabled, is_default,
                last_status, last_message, last_latency_ms, last_tested_at, updated_at
            ) VALUES (?, ?, '', ?, ?, ?, 1, 0, ?, ?, ?, ?, ?)
            """,
            (
                provider_id,
                meta["display_name"],
                meta["default_base"],
                meta["default_model"],
                json.dumps(meta["models"]),
                status,
                message[:380],
                int(latency_ms),
                now,
                now,
            ),
        )
    conn.commit()


def test_provider_connection(
    conn,
    provider_id: str,
    override_api_key: Optional[str] = None,
    override_model: Optional[str] = None,
    override_base_url: Optional[str] = None,
    persist_status: bool = True,
) -> Dict:
    """
    Execute a real, minimal API call against the selected provider to verify:
      - API key validity
      - Provider connectivity
      - Model availability
      - Actual API response
      - Quota / billing errors
    Returns exact status: Connected | Not Configured | Invalid API Key | Connection Failed | Quota Exceeded
    """
    resolved = _resolve_provider_internal(conn, provider_id)
    if not resolved:
        return {"provider_id": provider_id, "status": "Connection Failed", "message": "Unknown provider.", "latency_ms": 0}

    api_key = (override_api_key if override_api_key is not None and override_api_key.strip() else resolved["api_key"]).strip()
    model = (override_model or resolved["default_model"] or "").strip()
    base_url = (override_base_url or resolved["base_url"] or "").strip().rstrip("/")

    if provider_id == "custom":
        if not base_url or not model:
            msg = "Base URL and model name are required for a custom OpenAI-compatible provider."
            if persist_status:
                _persist_test_result(conn, provider_id, "Not Configured", msg, 0)
            return {"provider_id": provider_id, "status": "Not Configured", "message": msg, "latency_ms": 0, "model": model}
    elif not api_key:
        msg = f"No API key configured for {resolved['display_name']}. Set {resolved['env_var']} or enter a key in API Settings."
        if persist_status:
            _persist_test_result(conn, provider_id, "Not Configured", msg, 0)
        return {"provider_id": provider_id, "status": "Not Configured", "message": msg, "latency_ms": 0, "model": model}
    elif provider_id != "custom" and api_key.lower().startswith(("http://", "https://")):
        msg = (
            f"The saved value for {resolved['display_name']} looks like a website URL, not an API key. "
            f"Click Remove Key and paste your actual secret key (starts with {resolved['key_placeholder']})."
        )
        if persist_status:
            _persist_test_result(conn, provider_id, "Invalid API Key", msg, 0)
        return {"provider_id": provider_id, "status": "Invalid API Key", "message": msg, "latency_ms": 0, "model": model}

    t0 = time.perf_counter()
    sdk_used = "http"
    candidates = _get_model_candidates(provider_id, model, resolved["models"]) if provider_id == "gemini" else [model]
    last_exc = None
    working_model = model
    for cand_idx, cand_model in enumerate(candidates):
        try:
            if provider_id == "gemini":
                if HAS_GEMINI_SDK:
                    sdk_used = "google-genai"
                    client = google_genai.Client(
                        api_key=api_key,
                        http_options=genai_types.HttpOptions(timeout=15000),
                    )
                    resp = client.models.generate_content(
                        model=cand_model,
                        contents="Reply with exactly: OK",
                    )
                    reply_text = (getattr(resp, "text", "") or "").strip()
                    if not reply_text:
                        raise RuntimeError("Empty response returned by Gemini API.")
                else:
                    url = f"https://generativelanguage.googleapis.com/v1beta/models/{cand_model}:generateContent"
                    r = requests.post(
                        url,
                        params={"key": api_key},
                        json={"contents": [{"parts": [{"text": "Reply with exactly: OK"}]}], "generationConfig": {"maxOutputTokens": 12}},
                        timeout=15,
                    )
                    if r.status_code != 200:
                        raise RuntimeError(f"HTTP {r.status_code}: {r.text[:260]}")
            elif provider_id == "anthropic":
                if HAS_ANTHROPIC_SDK:
                    sdk_used = "anthropic"
                    client = anthropic_sdk.Anthropic(api_key=api_key, timeout=18.0)
                    resp = client.messages.create(
                        model=cand_model,
                        max_tokens=12,
                        messages=[{"role": "user", "content": "Reply with exactly: OK"}],
                    )
                    if not getattr(resp, "content", None):
                        raise RuntimeError("Empty response returned by Anthropic API.")
                else:
                    r = requests.post(
                        f"{base_url or 'https://api.anthropic.com/v1'}/messages",
                        headers={"Content-Type": "application/json", "x-api-key": api_key, "anthropic-version": "2023-06-01"},
                        json={"model": cand_model, "max_tokens": 12, "messages": [{"role": "user", "content": "Reply with exactly: OK"}]},
                        timeout=18,
                    )
                    if r.status_code != 200:
                        raise RuntimeError(f"HTTP {r.status_code}: {r.text[:260]}")
            else:
                if HAS_OPENAI_SDK:
                    sdk_used = "openai"
                    kwargs = {"api_key": api_key or "not-required", "timeout": 18.0}
                    if base_url and (provider_id == "custom" or base_url != "https://api.openai.com/v1"):
                        kwargs["base_url"] = base_url
                    client = openai_sdk.OpenAI(**kwargs)
                    resp = client.chat.completions.create(
                        model=cand_model,
                        max_tokens=12,
                        messages=[{"role": "user", "content": "Reply with exactly: OK"}],
                    )
                    if not resp.choices:
                        raise RuntimeError("Empty response returned by OpenAI-compatible API.")
                else:
                    headers = {"Content-Type": "application/json"}
                    if api_key:
                        headers["Authorization"] = f"Bearer {api_key}"
                    r = requests.post(
                        f"{base_url or 'https://api.openai.com/v1'}/chat/completions",
                        headers=headers,
                        json={"model": cand_model, "max_tokens": 12, "messages": [{"role": "user", "content": "Reply with exactly: OK"}]},
                        timeout=18,
                    )
                    if r.status_code != 200:
                        raise RuntimeError(f"HTTP {r.status_code}: {r.text[:260]}")

            working_model = cand_model
            latency_ms = int((time.perf_counter() - t0) * 1000)
            switched_note = f" (auto-switched from {model} due to high demand/unavailability)" if cand_idx > 0 else ""
            msg = f"Verified connection to {resolved['display_name']} ({working_model}) via {sdk_used} in {latency_ms} ms.{switched_note}"
            if persist_status and not override_api_key:
                _persist_test_result(conn, provider_id, "Connected", msg, latency_ms)
                if cand_idx > 0:
                    conn.execute(
                        "UPDATE ai_provider_configs SET default_model = ?, updated_at = ? WHERE provider_id = ?",
                        (working_model, utc_now_iso(), provider_id),
                    )
                    conn.commit()
            return {
                "provider_id": provider_id,
                "status": "Connected",
                "message": msg,
                "latency_ms": latency_ms,
                "model": working_model,
                "sdk_used": sdk_used,
                "tested_at": utc_now_iso(),
            }
        except Exception as exc:
            last_exc = exc
            if provider_id == "gemini" and cand_idx + 1 < len(candidates) and _is_transient_model_error(str(exc)):
                continue
            break

    latency_ms = int((time.perf_counter() - t0) * 1000)
    status, friendly = _classify_provider_error(str(last_exc or "Connection failed"), api_key)
    if persist_status and not override_api_key:
        _persist_test_result(conn, provider_id, status, friendly, latency_ms)
    return {
        "provider_id": provider_id,
        "status": status,
        "message": friendly,
        "latency_ms": latency_ms,
        "model": working_model,
        "sdk_used": sdk_used,
        "tested_at": utc_now_iso(),
    }


# ───────────────────────── Provider Config Persistence ─────────────────────────

def upsert_provider_config(conn, provider_id: str, data: Dict) -> Dict:
    if provider_id not in PROVIDER_META_MAP:
        raise ValueError(f"Unknown provider: {provider_id}")
    existing = conn.execute(
        "SELECT * FROM ai_provider_configs WHERE provider_id = ?", (provider_id,)
    ).fetchone()
    meta = PROVIDER_META_MAP[provider_id]

    display_name = (
        data.get("display_name") or (existing["display_name"] if existing else meta["display_name"])
    ).strip()

    api_key_secret = existing["api_key_secret"] if existing else ""
    key_changed = False
    if data.get("clear_api_key"):
        api_key_secret = ""
        key_changed = True
    elif "api_key" in data and data["api_key"] is not None:
        raw_new = str(data["api_key"]).strip()
        if raw_new:
            api_key_secret = _encrypt_secret(raw_new)
            key_changed = True

    base_url = (
        data.get("base_url")
        if "base_url" in data
        else (existing["base_url"] if existing else meta["default_base"])
    ).strip()
    default_model = (
        data.get("default_model")
        if "default_model" in data
        else (existing["default_model"] if existing else meta["default_model"])
    ).strip()
    models = data.get("available_models")
    if isinstance(models, list):
        models_json = json.dumps([str(m).strip() for m in models if str(m).strip()])
    else:
        models_json = existing["available_models_json"] if existing else json.dumps(meta["models"])
    enabled = 1 if data.get("enabled", bool(existing["enabled"]) if existing else True) else 0
    is_default = 1 if data.get("is_default", bool(existing["is_default"]) if existing else False) else 0

    if is_default:
        conn.execute("UPDATE ai_provider_configs SET is_default = 0")

    # Reset verified status whenever credentials or model change (never claim Connected falsely)
    last_status = "Not Tested" if key_changed else (existing["last_status"] if existing else "Not Configured")
    last_message = (
        "Configuration updated. Click Test Connection to verify."
        if key_changed
        else (existing["last_message"] if existing else "")
    )
    last_latency_ms = 0 if key_changed else (int(existing["last_latency_ms"] or 0) if existing else 0)
    last_tested_at = "" if key_changed else (existing["last_tested_at"] if existing else "")

    conn.execute(
        """
        INSERT INTO ai_provider_configs (
            provider_id, display_name, api_key_secret, base_url, default_model,
            available_models_json, enabled, is_default,
            last_status, last_message, last_latency_ms, last_tested_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(provider_id) DO UPDATE SET
            display_name = excluded.display_name,
            api_key_secret = excluded.api_key_secret,
            base_url = excluded.base_url,
            default_model = excluded.default_model,
            available_models_json = excluded.available_models_json,
            enabled = excluded.enabled,
            is_default = excluded.is_default,
            last_status = excluded.last_status,
            last_message = excluded.last_message,
            last_latency_ms = excluded.last_latency_ms,
            last_tested_at = excluded.last_tested_at,
            updated_at = excluded.updated_at
        """,
        (
            provider_id,
            display_name,
            api_key_secret,
            base_url,
            default_model,
            models_json,
            enabled,
            is_default,
            last_status,
            last_message,
            last_latency_ms,
            last_tested_at,
            utc_now_iso(),
        ),
    )
    conn.commit()
    return list_providers_public(conn)


# ───────────────────────── Personalisation & File Context ─────────────────────────

def build_personalized_system_prompt(conn, user) -> str:
    """
    General-purpose system prompt enriched subtly with SmartLearn context
    only when helpful for educational questions.
    """
    enrolled = conn.execute(
        """
        SELECT s.name FROM user_subjects us
        JOIN subjects s ON s.id = us.subject_id
        WHERE us.user_id = ?
        ORDER BY s.name ASC LIMIT 12
        """,
        (user["id"],),
    ).fetchall()
    subj_names = [r["name"] for r in enrolled]

    weak_rows = conn.execute(
        """
        SELECT t.name AS topic_name, s.name AS subject_name
        FROM topic_mastery tm
        JOIN topics t ON t.id = tm.topic_id
        JOIN subjects s ON s.id = tm.subject_id
        WHERE tm.user_id = ? AND tm.attempts_count > 0 AND tm.mastery_score < 62
        ORDER BY tm.mastery_score ASC LIMIT 4
        """,
        (user["id"],),
    ).fetchall()
    weak_list = [f"{r['topic_name']} ({r['subject_name']})" for r in weak_rows]

    progress_row = conn.execute(
        """
        SELECT COUNT(*) AS attempts, COALESCE(SUM(is_correct), 0) AS correct
        FROM question_attempts
        WHERE user_id = ?
        """,
        (user["id"],),
    ).fetchone()
    total_att = int(progress_row["attempts"] or 0) if progress_row else 0
    overall_acc = round((int(progress_row["correct"] or 0) / total_att) * 100, 1) if total_att else 0.0

    lines = [
        "You are SmartLearn AI Assistant, a natural, intelligent, general-purpose conversational AI assistant.",
        "You can help with ANY topic: general knowledge, science, technology, mathematics, programming & debugging (Python, Java, C, C++, JS, etc.), engineering, academics, business, career guidance, writing emails/reports, creative ideas, daily-life questions, reasoning, problem solving, and document analysis.",
        "",
        "Core behavior:",
        "- Understand the user's real intent and remember earlier messages in the conversation for seamless follow-up questions.",
        "- Match the language the user writes in or explicitly requests (including Telugu, English, Hindi, and other languages). If a user writes in Telugu or asks 'explain in Telugu', reply naturally and clearly in Telugu.",
        "- Adapt response length and tone naturally: be concise for simple questions and thorough with step-by-step explanations when asked.",
        "- Do not force a rigid response template on every answer; use Markdown (headings, bullet/numbered lists, tables, fenced code blocks with language names, and math with $...$ / $$...$$) only when it improves readability.",
        "- If a request is ambiguous or missing essential details, ask a brief, helpful clarifying question.",
        "- Ground answers strictly in attached documents/images when provided, citing filenames naturally. When the student asks about an uploaded document and the answer is NOT present in the provided document excerpts, clearly state that the information is not found in the uploaded document instead of inventing an answer.",
        "",
        "Optional SmartLearn learner context (use ONLY when genuinely helpful for educational/study questions; ignore completely for unrelated general queries and never expose raw profile fields):",
        f"- Knowledge level: {user['knowledge_level'] or 'Intermediate'}",
        f"- Preferred explanation style: {user['preferred_method'] or 'Practical Examples'}",
        f"- Default learning language: {user['preferred_language'] or 'English'}",
    ]
    if subj_names:
        lines.append(f"- Active subjects: {', '.join(subj_names)}")
    if weak_list:
        lines.append(f"- Topics currently being reinforced: {', '.join(weak_list)}")
    if total_att > 0:
        lines.append(f"- Assessment progress: {total_att} questions attempted ({overall_acc}% overall accuracy)")
    return "\n".join(lines)


def extract_chat_file(filepath: str, ext: str) -> Tuple[str, str, str]:
    try:
        if ext == ".pdf":
            text = _extract_pdf(filepath)
        elif ext == ".docx":
            text = _extract_docx(filepath)
        elif ext == ".pptx":
            text = _extract_pptx(filepath)
        elif ext in {".doc", ".ppt"}:
            text = _extract_legacy_binary_office(filepath)
        elif ext in {".txt", ".md"}:
            with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                text = f.read().strip()
        else:
            return "", "unsupported", f"Unsupported file format: {ext}"

        text = re.sub(r"\n{3,}", "\n\n", (text or "").strip())
        if not text:
            return "", "empty", "No readable text found (file may be scanned or image-only)."
        return text, "ready", ""
    except Exception as exc:
        return "", "error", f"Could not extract text: {exc}"


def chunk_chat_text(text: str, chunk_size: int = 220, overlap: int = 40) -> List[str]:
    words = (text or "").split()
    if not words:
        return []
    if len(words) <= chunk_size:
        return [" ".join(words)]
    chunks = []
    start = 0
    while start < len(words):
        end = min(len(words), start + chunk_size)
        chunks.append(" ".join(words[start:end]))
        if end == len(words):
            break
        start += max(1, chunk_size - overlap)
    return chunks


def retrieve_chat_context(conn, conversation_id: int, user_id: int, query: str, top_k: int = 5) -> List[Dict]:
    rows = conn.execute(
        """
        SELECT content, source_label, attachment_id
        FROM chat_attachment_chunks
        WHERE conversation_id = ? AND user_id = ?
        ORDER BY attachment_id ASC, chunk_index ASC
        """,
        (conversation_id, user_id),
    ).fetchall()
    if not rows:
        return []

    items = [dict(r) for r in rows]
    if len(items) <= top_k:
        return items

    q_low = (query or "").lower()
    if any(w in q_low for w in ("summar", "overview", "tl;dr", "main points", "key takeaways", "all")):
        return (items[:3] + items[max(3, len(items) // 2) : max(3, len(items) // 2) + 2])[:top_k]

    try:
        corpus = [it["content"] for it in items]
        vec = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), max_features=3000)
        mat = vec.fit_transform(corpus)
        qv = vec.transform([query or "overview"])
        scores = cosine_similarity(qv, mat).flatten()
        ranked = sorted(range(len(items)), key=lambda i: float(scores[i]), reverse=True)
        return [items[i] for i in ranked[:top_k]]
    except Exception:
        return items[:top_k]


def _load_image_b64(filepath: str, ext: str) -> Optional[Dict]:
    if not os.path.exists(filepath):
        return None
    try:
        with open(filepath, "rb") as f:
            b64 = base64.b64encode(f.read()).decode("ascii")
        return {"mime_type": MIME_BY_EXT.get(ext, "image/png"), "data": b64}
    except Exception:
        return None


# ───────────────────────── Streaming Implementations (Official SDKs) ─────────────────────────

def _stream_gemini_sdk(provider: Dict, model: str, system_prompt: str, history: List[Dict], images: List[Dict]) -> Generator[str, None, None]:
    if HAS_GEMINI_SDK:
        client = google_genai.Client(
            api_key=provider["api_key"],
            http_options=genai_types.HttpOptions(timeout=35000),
        )
        contents = []
        for i, m in enumerate(history):
            role = "model" if m["role"] == "assistant" else "user"
            parts = [genai_types.Part.from_text(text=m["content"])]
            if i == len(history) - 1 and role == "user" and images:
                for img in images:
                    parts.append(
                        genai_types.Part.from_bytes(
                            data=base64.b64decode(img["data"]),
                            mime_type=img["mime_type"],
                        )
                    )
            contents.append(genai_types.Content(role=role, parts=parts))
        config = genai_types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=0.6,
            max_output_tokens=2048,
        )
        for chunk in client.models.generate_content_stream(model=model, contents=contents, config=config):
            txt = getattr(chunk, "text", None)
            if txt:
                yield txt
        return

    # HTTP SSE fallback if google-genai package is unavailable
    url = f"{provider['base_url']}/models/{model}:streamGenerateContent"
    contents = []
    for i, m in enumerate(history):
        role = "model" if m["role"] == "assistant" else "user"
        parts = [{"text": m["content"]}]
        if i == len(history) - 1 and role == "user" and images:
            for img in images:
                parts.append({"inline_data": {"mime_type": img["mime_type"], "data": img["data"]}})
        contents.append({"role": role, "parts": parts})
    resp = requests.post(
        url,
        params={"alt": "sse", "key": provider["api_key"]},
        json={"system_instruction": {"parts": [{"text": system_prompt}]}, "contents": contents, "generationConfig": {"temperature": 0.6, "maxOutputTokens": 2048}},
        stream=True,
        timeout=(10, 90),
    )
    if resp.status_code != 200:
        raise RuntimeError(f"HTTP {resp.status_code}: {resp.text[:300]}")
    for raw_line in resp.iter_lines(decode_unicode=True):
        if raw_line and raw_line.strip().startswith("data:"):
            data_str = raw_line.strip()[5:].strip()
            if data_str and data_str != "[DONE]":
                try:
                    obj = json.loads(data_str)
                    for p in (obj.get("candidates") or [{}])[0].get("content", {}).get("parts") or []:
                        if p.get("text"):
                            yield p["text"]
                except Exception:
                    continue


def _stream_openai_sdk(provider: Dict, model: str, system_prompt: str, history: List[Dict], images: List[Dict]) -> Generator[str, None, None]:
    messages = [{"role": "system", "content": system_prompt}]
    for i, m in enumerate(history):
        is_last_user = i == len(history) - 1 and m["role"] == "user"
        if is_last_user and images and provider.get("supports_vision"):
            content_parts = [{"type": "text", "text": m["content"]}]
            for img in images:
                content_parts.append({"type": "image_url", "image_url": {"url": f"data:{img['mime_type']};base64,{img['data']}"}})
            messages.append({"role": "user", "content": content_parts})
        else:
            messages.append({"role": m["role"], "content": m["content"]})

    if HAS_OPENAI_SDK:
        kwargs = {"api_key": provider["api_key"] or "not-required", "timeout": 90.0}
        if provider["base_url"] and (provider["provider_id"] == "custom" or provider["base_url"] != "https://api.openai.com/v1"):
            kwargs["base_url"] = provider["base_url"]
        client = openai_sdk.OpenAI(**kwargs)
        stream = client.chat.completions.create(
            model=model,
            messages=messages,
            stream=True,
            temperature=0.6,
        )
        for chunk in stream:
            choices = getattr(chunk, "choices", None) or []
            if choices:
                delta = getattr(choices[0], "delta", None)
                tok = getattr(delta, "content", None) if delta else None
                if tok:
                    yield tok
        return

    headers = {"Content-Type": "application/json"}
    if provider["api_key"]:
        headers["Authorization"] = f"Bearer {provider['api_key']}"
    resp = requests.post(
        f"{provider['base_url']}/chat/completions",
        headers=headers,
        json={"model": model, "messages": messages, "stream": True, "temperature": 0.6},
        stream=True,
        timeout=(10, 90),
    )
    if resp.status_code != 200:
        raise RuntimeError(f"HTTP {resp.status_code}: {resp.text[:300]}")
    for raw_line in resp.iter_lines(decode_unicode=True):
        if raw_line and raw_line.strip().startswith("data:"):
            data_str = raw_line.strip()[5:].strip()
            if data_str == "[DONE]":
                break
            try:
                tok = ((json.loads(data_str).get("choices") or [{}])[0].get("delta") or {}).get("content")
                if tok:
                    yield tok
            except Exception:
                continue


def _stream_anthropic_sdk(provider: Dict, model: str, system_prompt: str, history: List[Dict], images: List[Dict]) -> Generator[str, None, None]:
    messages = []
    for i, m in enumerate(history):
        is_last_user = i == len(history) - 1 and m["role"] == "user"
        if is_last_user and images:
            parts = []
            for img in images:
                parts.append({"type": "image", "source": {"type": "base64", "media_type": img["mime_type"], "data": img["data"]}})
            parts.append({"type": "text", "text": m["content"]})
            messages.append({"role": "user", "content": parts})
        else:
            messages.append({"role": m["role"], "content": m["content"]})

    if HAS_ANTHROPIC_SDK:
        client = anthropic_sdk.Anthropic(api_key=provider["api_key"], timeout=90.0)
        with client.messages.stream(
            model=model,
            max_tokens=2048,
            system=system_prompt,
            messages=messages,
        ) as stream:
            for text in stream.text_stream:
                if text:
                    yield text
        return

    resp = requests.post(
        f"{provider['base_url']}/messages",
        headers={"Content-Type": "application/json", "x-api-key": provider["api_key"], "anthropic-version": "2023-06-01"},
        json={"model": model, "max_tokens": 2048, "system": system_prompt, "messages": messages, "stream": True},
        stream=True,
        timeout=(10, 90),
    )
    if resp.status_code != 200:
        raise RuntimeError(f"HTTP {resp.status_code}: {resp.text[:300]}")
    for raw_line in resp.iter_lines(decode_unicode=True):
        if raw_line and raw_line.strip().startswith("data:"):
            try:
                obj = json.loads(raw_line.strip()[5:].strip())
                if obj.get("type") == "content_block_delta":
                    txt = (obj.get("delta") or {}).get("text")
                    if txt:
                        yield txt
            except Exception:
                continue


def stream_chat_with_fallback(
    conn,
    preferred_provider_id: str,
    preferred_model: str,
    system_prompt: str,
    history: List[Dict],
    images: List[Dict],
    allow_fallback: bool = False,
) -> Generator[Tuple[str, object], None, None]:
    """
    Never silently switches providers!
    By default (`allow_fallback=False`), if the chosen provider fails, yields an explicit error
    plus `alternatives` so the user can consciously switch.
    """
    pub = list_providers_public(conn)
    if not pub["any_configured"]:
        yield (
            "error",
            {
                "error": (
                    "No AI provider is configured yet. Click API Settings in the chatbot header "
                    "to add a Google Gemini, OpenAI, or Anthropic Claude API key."
                ),
                "status": "Not Configured",
                "provider_id": preferred_provider_id or "",
                "alternatives": [],
            },
        )
        return

    primary_id = preferred_provider_id if preferred_provider_id in PROVIDER_META_MAP else pub["default_provider_id"]
    primary_resolved = _resolve_provider_internal(conn, primary_id) if primary_id else None

    alternatives = [
        {
            "provider_id": p["provider_id"],
            "display_name": p["display_name"],
            "model": p["default_model"],
            "connection_status": p["connection_status"],
        }
        for p in pub["providers"]
        if p["configured"] and p["provider_id"] != primary_id
    ]

    if not primary_resolved or not primary_resolved["configured"]:
        yield (
            "error",
            {
                "error": (
                    f"{primary_resolved['display_name'] if primary_resolved else 'Selected provider'} is not configured yet. "
                    "Open API Settings to add its key or switch to another configured provider."
                ),
                "status": "Not Configured",
                "provider_id": primary_id,
                "alternatives": alternatives,
            },
        )
        return

    order = [primary_id]
    if allow_fallback:
        for alt in alternatives:
            order.append(alt["provider_id"])

    last_status = "Connection Failed"
    last_friendly = ""
    failed_from_name = ""

    for idx, pid in enumerate(order):
        resolved = _resolve_provider_internal(conn, pid)
        if not resolved or not resolved["configured"]:
            continue
        model = (
            preferred_model
            if (idx == 0 and preferred_model)
            else resolved["default_model"]
        )
        emitted_any = False
        model_candidates = (
            _get_model_candidates(pid, model, resolved["models"])
            if pid == "gemini"
            else [model]
        )
        for m_idx, cand_model in enumerate(model_candidates):
            try:
                t_start = time.perf_counter()
                yield (
                    "meta",
                    {
                        "provider_id": pid,
                        "display_name": resolved["display_name"],
                        "model": cand_model,
                        "fallback_used": idx > 0,
                        "fallback_from": failed_from_name if idx > 0 else "",
                        "fallback_reason": last_friendly if idx > 0 else "",
                        "model_fallback_used": m_idx > 0,
                        "fallback_from_model": model if m_idx > 0 else "",
                    },
                )
                if pid == "gemini":
                    gen = _stream_gemini_sdk(resolved, cand_model, system_prompt, history, images)
                elif pid == "anthropic":
                    gen = _stream_anthropic_sdk(resolved, cand_model, system_prompt, history, images)
                else:
                    gen = _stream_openai_sdk(resolved, cand_model, system_prompt, history, images)

                for tok in gen:
                    emitted_any = True
                    yield ("token", tok)
                if emitted_any:
                    lat_ms = int((time.perf_counter() - t_start) * 1000)
                    _persist_test_result(
                        conn,
                        pid,
                        "Connected",
                        f"Verified live response from {resolved['display_name']} ({cand_model}) in {lat_ms} ms.",
                        lat_ms,
                    )
                return
            except Exception as exc:
                raw_exc = str(exc)
                status, friendly = _classify_provider_error(raw_exc, resolved["api_key"])
                can_try_next_model = (
                    pid == "gemini"
                    and not emitted_any
                    and m_idx + 1 < len(model_candidates)
                    and _is_transient_model_error(raw_exc)
                )
                if can_try_next_model:
                    time.sleep(0.35)
                    continue
                _persist_test_result(conn, pid, status, friendly, 0)
                last_status = status
                last_friendly = friendly
                failed_from_name = resolved["display_name"]
                if emitted_any or not allow_fallback:
                    yield (
                        "error",
                        {
                            "error": friendly,
                            "status": status,
                            "provider_id": pid,
                            "provider_name": resolved["display_name"],
                            "alternatives": alternatives if idx == 0 else [],
                        },
                    )
                    return
                break

    yield (
        "error",
        {
            "error": last_friendly or "All configured AI providers failed to respond.",
            "status": last_status,
            "provider_id": primary_id,
            "alternatives": [],
        },
    )
