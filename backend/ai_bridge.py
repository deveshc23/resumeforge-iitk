"""Optional zero-cost AI rewrite bridge (BYOK Gemini/Groq free tier or local Ollama).

Keys are passed per request from the browser and NEVER written to disk or logged.
The studio works 100% without any AI key via the deterministic auditor & copyable prompts.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Dict

from .models import AIRewriteRequest


def _build_system_prompt(req: AIRewriteRequest) -> str:
    return (
        f"You are an IIT Kanpur SPO resume editor crafting a {req.track.upper()} 1-page resume bullet.\n"
        f"Entry title: {req.context_title}\n"
        f"Current bullet: {req.bullet_text}\n"
        f"Additional student context: {req.user_notes or 'None provided.'}\n\n"
        f"STRICT RULES:\n"
        f"1. Output strictly between {req.target_min_words} and {req.target_max_words} words so it fills 92-98% of its rendered PDF line with zero untidy trailing whitespace.\n"
        f"2. Lead with a sharp past-tense verb (Engineered, Architected, Formulated, Reduced, Built, etc.).\n"
        f"3. Wrap ONLY 2-3 high-signal phrases (technique + quantified result) in **double asterisks**.\n"
        f"4. Never fabricate real facts; if a metric is missing and not in student notes, use [X%] or [Y ms] placeholder.\n"
        f"5. Return ONLY the single rewritten bullet text (no quotes, no bullet symbol, no preamble)."
    )


def _post_json(url: str, payload: Dict, headers: Dict[str, str], timeout: int = 25) -> Dict:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json", **headers}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def rewrite_bullet(req: AIRewriteRequest) -> Dict:
    prompt = _build_system_prompt(req)
    try:
        if req.provider == "gemini":
            if not req.api_key.strip():
                return {"ok": False, "error": "Enter your free Google AI Studio (Gemini) API key."}
            model = req.model.strip() or "gemini-2.0-flash"
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={req.api_key.strip()}"
            res = _post_json(
                url,
                {
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {"temperature": 0.45, "maxOutputTokens": 180},
                },
                headers={},
            )
            text = res["candidates"][0]["content"]["parts"][0]["text"].strip()
            return {"ok": True, "rewritten": text.lstrip("•-* ").strip(), "provider": "gemini", "model": model}

        if req.provider == "groq":
            if not req.api_key.strip():
                return {"ok": False, "error": "Enter your free Groq API key."}
            model = req.model.strip() or "llama-3.3-70b-versatile"
            res = _post_json(
                "https://api.groq.com/openai/v1/chat/completions",
                {
                    "model": model,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.45,
                    "max_tokens": 180,
                },
                headers={"Authorization": f"Bearer {req.api_key.strip()}"},
            )
            text = res["choices"][0]["message"]["content"].strip()
            return {"ok": True, "rewritten": text.lstrip("•-* ").strip(), "provider": "groq", "model": model}

        if req.provider == "ollama":
            model = req.model.strip() or "qwen2.5:7b"
            base = req.ollama_url.rstrip("/")
            res = _post_json(
                f"{base}/api/generate",
                {"model": model, "prompt": prompt, "stream": False},
                headers={},
                timeout=45,
            )
            text = res.get("response", "").strip()
            return {"ok": True, "rewritten": text.lstrip("•-* ").strip(), "provider": "ollama", "model": model}

        return {"ok": False, "error": f"Unknown provider: {req.provider}"}
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="ignore")[:300]
        return {"ok": False, "error": f"HTTP {exc.code}: {body}"}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
