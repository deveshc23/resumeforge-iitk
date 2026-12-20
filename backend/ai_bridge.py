"""Optional zero-cost AI rewrite bridge (BYOK Gemini/Groq free tier or local Ollama).

Security hardening:
  - Gemini API key is passed via `x-goog-api-key` HTTP header (never in URL query string).
  - Server-side Ollama proxy is strictly restricted to loopback addresses (localhost / 127.0.0.1 / ::1)
    and completely disabled when HOSTED_MODE=true to prevent SSRF on public deployments.
  - Keys are never written to disk or logged.
"""

from __future__ import annotations

import ipaddress
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from typing import Dict

from .models import AIRewriteRequest


HOSTED_MODE = os.environ.get("HOSTED_MODE", "").lower() in ("1", "true", "yes")
_LOOPBACK_HOSTS = {"localhost", "127.0.0.1", "::1"}


def _build_system_prompt(req: AIRewriteRequest) -> str:
    return (
        f"You are an IIT Kanpur SPO resume editor crafting a {req.track.upper()} 1-page resume bullet.\n"
        f"Entry title: {req.context_title}\n"
        f"Current bullet: {req.bullet_text}\n"
        f"Additional student context: {req.user_notes or 'None provided.'}\n\n"
        f"STRICT RULES:\n"
        f"1. Aim for {req.target_min_words}–{req.target_max_words} words, tight and specific with zero filler.\n"
        f"2. Lead with a sharp past-tense verb (Engineered, Architected, Formulated, Reduced, Built, etc.).\n"
        f"3. Wrap ONLY 2–3 high-signal phrases (technique + quantified result) in **double asterisks**.\n"
        f"4. Never fabricate real facts; if a metric is missing and not in student notes, use [X%] or [Y ms].\n"
        f"5. Return ONLY the single rewritten bullet text (no quotes, no bullet symbol, no preamble)."
    )


def _validate_ollama_url(raw_url: str) -> str:
    if HOSTED_MODE:
        raise ValueError("Local Ollama proxy is disabled on the hosted deployment. Use Gemini/Groq BYOK or Copy Prompt.")
    parsed = urllib.parse.urlparse(raw_url.strip())
    if parsed.scheme not in ("http", "https"):
        raise ValueError("Ollama URL must use http:// or https:// on localhost.")
    host = (parsed.hostname or "").lower()
    if host not in _LOOPBACK_HOSTS:
        try:
            ip = ipaddress.ip_address(host)
            if not ip.is_loopback:
                raise ValueError("Ollama URL must point strictly to localhost / 127.0.0.1.")
        except ValueError:
            raise ValueError("Ollama URL must point strictly to localhost / 127.0.0.1.")
    port = parsed.port or 11434
    safe_host = f"[{host}]" if ":" in host else host
    return f"{parsed.scheme}://{safe_host}:{port}/api/generate"


def _post_json(url: str, payload: Dict, headers: Dict[str, str], timeout: int = 25) -> Dict:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json", **headers}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def rewrite_bullet(req: AIRewriteRequest) -> Dict:
    prompt = _build_system_prompt(req)
    try:
        if req.provider == "gemini":
            key = req.api_key.strip()
            if not key:
                return {"ok": False, "error": "Enter your free Google AI Studio (Gemini) API key."}
            model = req.model.strip() or "gemini-2.0-flash"
            if not all(c.isalnum() or c in "-._" for c in model):
                return {"ok": False, "error": "Invalid model name."}
            # API key sent in HTTP header (never query string!) so it won't leak to proxy logs
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            res = _post_json(
                url,
                {
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {"temperature": 0.4, "maxOutputTokens": 180},
                },
                headers={"x-goog-api-key": key},
            )
            text = res["candidates"][0]["content"]["parts"][0]["text"].strip()
            return {"ok": True, "rewritten": text.lstrip("•-* ").strip(), "provider": "gemini", "model": model}

        if req.provider == "groq":
            key = req.api_key.strip()
            if not key:
                return {"ok": False, "error": "Enter your free Groq API key."}
            model = req.model.strip() or "llama-3.3-70b-versatile"
            res = _post_json(
                "https://api.groq.com/openai/v1/chat/completions",
                {
                    "model": model,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.4,
                    "max_tokens": 180,
                },
                headers={"Authorization": f"Bearer {key}"},
            )
            text = res["choices"][0]["message"]["content"].strip()
            return {"ok": True, "rewritten": text.lstrip("•-* ").strip(), "provider": "groq", "model": model}

        if req.provider == "ollama":
            target_url = _validate_ollama_url(req.ollama_url)
            model = req.model.strip() or "qwen2.5:7b"
            res = _post_json(
                target_url,
                {"model": model, "prompt": prompt, "stream": False},
                headers={},
                timeout=45,
            )
            text = res.get("response", "").strip()
            return {"ok": True, "rewritten": text.lstrip("•-* ").strip(), "provider": "ollama", "model": model}

        return {"ok": False, "error": f"Unknown provider: {req.provider}"}
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}
    except urllib.error.HTTPError as exc:
        return {"ok": False, "error": f"Upstream provider returned HTTP {exc.code}. Check your API key and model name."}
    except Exception:
        return {"ok": False, "error": "Could not reach AI provider. Check your network, key, or local Ollama status."}
