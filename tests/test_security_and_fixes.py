"""Regression tests for security hardening, Orphan X-Ray, Quick Import & 3-compile Auto-Fit."""

from __future__ import annotations

import inspect
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient
import backend.ai_bridge as ab
from backend.main import app


def run_all() -> None:
    c = TestClient(app)

    # 1. SSRF check on Ollama proxy
    for bad_url in [
        "http://169.254.169.254/latest/meta-data/",
        "http://evil.example.com:11434",
        "file:///etc/passwd",
    ]:
        r = c.post(
            "/api/ai/rewrite",
            json={"provider": "ollama", "ollama_url": bad_url, "bullet_text": "test"},
        ).json()
        assert not r["ok"], f"SSRF NOT BLOCKED for {bad_url}"
    print("1. SSRF blocked OK")

    # 2. Gemini API key must be in header, NOT query string
    src = inspect.getsource(ab.rewrite_bullet)
    assert "?key=" not in src and "x-goog-api-key" in src
    print("2. Gemini key header OK")

    # 3. Consistent 404 on unknown profile
    demo = c.get("/api/demo").json()
    assert c.post("/api/compile", json={"document": demo, "profile_id": "nonexistent"}).status_code == 404
    assert c.post("/api/autofit", json={"document": demo, "profile_id": "nonexistent"}).status_code == 404
    print("3. Consistent 404 OK")

    # 4. Input size cap (413)
    huge = dict(demo)
    huge["achievements"] = [
        {"id": f"a{i}", "text": "x", "date": "", "enabled_profiles": ["sde"]}
        for i in range(170)
    ]
    assert c.post("/api/compile", json={"document": huge, "profile_id": "sde"}).status_code == 413
    print("4. Size cap 413 OK")

    # 5. Quick Importer (plain text + LaTeX)
    sample_txt = (
        "Priya Verma\npriya24@iitk.ac.in\n240123\n\n"
        "EXPERIENCE\nBackend Intern | Acme | May'26 - Jul'26\n"
        "- Built Redis cache cutting p99 latency by 55%.\n\n"
        "PROJECTS\nSearch Engine | C++ | Jan'26 - Mar'26\n"
        "- Indexed 1M docs with <40ms latency."
    )
    imp = c.post("/api/import", json={"text": sample_txt}).json()
    assert imp["ok"] and imp["summary"]["entries_imported"] == 2
    assert imp["summary"]["detected_email"] == "priya24@iitk.ac.in"
    assert imp["summary"]["detected_roll"] == "240123"
    print("5. Quick Importer OK:", imp["summary"])

    # 6. Orphan X-Ray metric fix + Depth Auditor check
    rc = c.post("/api/compile", json={"document": demo, "profile_id": "sde", "include_xray": True}).json()
    assert rc["ok"], rc
    a = rc["analysis"]
    aud = rc["audit"]
    print(
        f"6. SDE X-Ray OK | fill={a['page_1_fill_pct']}% | "
        f"clean={a['crisp_count']}/{a['total_bullets']} | "
        f"short_tail={a['warn_count']} | orphans={a['ragged_count']} | "
        f"score={aud['overall_score']}"
    )
    assert a["crisp_count"] >= 9, f"Expected normal 2-line wraps to pass as clean, got {a['crisp_count']}"
    assert aud["by_target_id"]["exp_1_b3"]["score"] < 75, "Weak bullet should still be flagged by Depth Auditor!"
    print("   Weak bullet depth score:", aud["by_target_id"]["exp_1_b3"]["score"])
    print("   X-Ray build:", rc["build_id"])

    # 7. Auto-Fit capped at <= 3 compiles
    af = c.post("/api/autofit", json={"document": demo, "profile_id": "sde", "include_xray": True}).json()
    assert af["ok"] and af["compiles_used"] <= 3, af
    print(
        f"7. Auto-Fit OK | used={af['compiles_used']} compiles | "
        f"fill={af['analysis']['page_1_fill_pct']}% | p={af['analysis']['page_count']}"
    )
    print("ALL SECURITY + METRIC + UX TESTS PASSED!")


if __name__ == "__main__":
    run_all()
