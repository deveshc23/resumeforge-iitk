"""End-to-end compilation & X-Ray verification across all 6 IITK profiles."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.depth_auditor import audit_resume
from backend.latex_generator import generate_latex
from backend.pdf_analyzer import compile_and_analyze
from backend.sample_data import create_demo_document


def test_all_profiles() -> None:
    doc = create_demo_document()
    for pid in ["sde", "quant", "consult", "ml_ds", "core", "master"]:
        tex, prof, targets = generate_latex(doc, pid)
        res = compile_and_analyze(
            tex,
            targets,
            prof.layout.margin_in,
            prof.layout.force_single_page,
            include_xray=True,
        )
        assert res["ok"], f"{pid} failed: {res.get('latex_errors') or res.get('error')}"
        a = res["analysis"]
        aud = audit_resume(doc, prof, a)
        print(
            f"[{pid:7s}] OK {res['compile_ms']:4d}ms | p={a['page_count']} "
            f"fill={a['page_1_fill_pct']:5.1f}% | "
            f"bullets={a['total_bullets']:2d} (crisp={a['crisp_count']}, warn={a['warn_count']}, ragged={a['ragged_count']}) | "
            f"score={aud['overall_score']}/100 | tex_warns={len(a['latex_warnings'])} | build={res['build_id']}"
        )
        if a["latex_warnings"]:
            for w in a["latex_warnings"][:3]:
                print("    WARN:", w)
        for b in a["bullets"]:
            if b["status"] in ("ragged", "orphan", "warn"):
                print(f"    -> {b['target_id']:10s} {b['fill_pct']:5.1f}% ({b['line_count']}L, {b['status']}) {b['action_hint']}")
        assert a["total_bullets"] > 0, f"No bullets detected in {pid}"


if __name__ == "__main__":
    test_all_profiles()
