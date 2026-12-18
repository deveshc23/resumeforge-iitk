"""ResumeForge IITK — FastAPI Backend serving the Studio UI & LaTeX/X-Ray Engine."""

from __future__ import annotations

from pathlib import Path
from typing import Dict

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from .ai_bridge import rewrite_bullet
from .blank_data import create_blank_document
from .depth_auditor import audit_resume
from .latex_generator import generate_latex
from .models import AIRewriteRequest, CompileRequest, ResumeDocument
from .pdf_analyzer import BUILD_ROOT, compile_and_analyze
from .sample_data import create_demo_document
from .space_budget import compute_space_budget
from .validators import validate_document


FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"

app = FastAPI(title="ResumeForge IITK", version="1.0.0")
app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


@app.get("/", response_class=HTMLResponse)
def index() -> FileResponse:
    return FileResponse(str(FRONTEND_DIR / "index.html"))


@app.get("/api/health")
def health() -> Dict:
    return {"ok": True, "app": "ResumeForge IITK", "version": "1.0.0"}


@app.get("/api/blank")
def get_blank() -> ResumeDocument:
    return create_blank_document()


@app.get("/api/demo")
def get_demo() -> ResumeDocument:
    return create_demo_document()


@app.post("/api/compile")
def compile_resume(req: CompileRequest) -> Dict:
    tex, profile, targets = generate_latex(req.document, req.profile_id)
    validation = validate_document(req.document, profile)
    result = compile_and_analyze(
        tex_source=tex,
        targets=targets,
        margin_in=profile.layout.margin_in,
        force_single_page=profile.layout.force_single_page,
        include_xray=req.include_xray,
    )
    if not result["ok"]:
        return {
            **result,
            "tex": tex,
            "audit": audit_resume(req.document, profile, None),
            "validation": validation,
            "space_budget": compute_space_budget(req.document, profile, None),
        }
    audit = audit_resume(req.document, profile, result["analysis"])
    budget = compute_space_budget(req.document, profile, result["analysis"])
    return {
        **result,
        "profile_id": profile.id,
        "tex": tex,
        "audit": audit,
        "validation": validation,
        "space_budget": budget,
    }


@app.post("/api/autofit")
def autofit_single_page(req: CompileRequest) -> Dict:
    """Iteratively tune font size, margins, and vertical spacing to hit 91-98% of 1 crisp page."""
    doc = req.document.model_copy(deep=True)
    pid = req.profile_id or doc.active_profile_id
    profile = doc.profiles.get(pid)
    if profile is None:
        raise HTTPException(status_code=404, detail="Profile not found")

    # Ordered presets from roomiest to tightest
    candidates = [
        (10.0, 0.25, 6.0, 4.2, 1.12, 2.0),
        (9.8, 0.24, 5.2, 3.6, 1.08, 1.6),
        (9.6, 0.22, 4.8, 3.2, 1.06, 1.4),
        (9.4, 0.20, 4.4, 2.8, 1.04, 1.2),
        (9.2, 0.19, 3.9, 2.4, 1.02, 0.9),
        (9.0, 0.18, 3.5, 2.1, 1.00, 0.7),
        (8.8, 0.175, 3.0, 1.8, 0.98, 0.5),
        (8.6, 0.17, 2.6, 1.6, 0.96, 0.4),
        (8.4, 0.165, 2.3, 1.4, 0.95, 0.2),
        (8.2, 0.16, 2.0, 1.2, 0.94, 0.1),
    ]

    best_layout = None
    best_result = None
    best_tex = ""
    best_diff = 999.0

    # Sweep roomiest -> tightest with smart early-exit (typically 1-3 compiles!)
    for idx, (font_pt, margin_in, sec_gap, entry_gap, stretch, bullet_gap) in enumerate(candidates):
        profile.layout.font_size_pt = font_pt
        profile.layout.margin_in = margin_in
        profile.layout.section_gap_pt = sec_gap
        profile.layout.entry_gap_pt = entry_gap
        profile.layout.line_stretch = stretch
        profile.layout.bullet_gap_pt = bullet_gap
        profile.layout.force_single_page = True

        tex, prof, targets = generate_latex(doc, pid)
        res = compile_and_analyze(
            tex_source=tex,
            targets=targets,
            margin_in=prof.layout.margin_in,
            force_single_page=True,
            include_xray=req.include_xray,
        )
        if not res["ok"]:
            continue
        pc = res["analysis"]["page_count"]
        fill = res["analysis"]["page_1_fill_pct"]

        if pc == 1:
            diff = abs(fill - 96.0)
            if diff < best_diff:
                best_diff = diff
                best_layout = prof.layout.model_copy(deep=True)
                best_result = res
                best_tex = tex
            # Early-exit: either we came down from 2 pages (tightest sweet spot!),
            # hit the golden fill range, OR even the roomiest preset fits with spare room.
            if idx == 0 or fill <= 96.0 or (92.0 <= fill <= 98.8):
                break
        elif best_result is None:
            best_layout = prof.layout.model_copy(deep=True)
            best_result = res
            best_tex = tex

    if best_result is None or best_layout is None:
        return {"ok": False, "error": "Auto-fit failed to compile any candidate layout."}

    profile.layout = best_layout
    audit = audit_resume(doc, profile, best_result["analysis"])
    validation = validate_document(doc, profile)
    budget = compute_space_budget(doc, profile, best_result["analysis"])
    return {
        **best_result,
        "profile_id": pid,
        "layout": best_layout.model_dump(),
        "tex": best_tex,
        "audit": audit,
        "validation": validation,
        "space_budget": budget,
    }


@app.post("/api/ai/rewrite")
def api_ai_rewrite(req: AIRewriteRequest) -> Dict:
    return rewrite_bullet(req)


@app.get("/api/build/{build_id}/resume.pdf")
def get_pdf(build_id: str) -> FileResponse:
    p = _safe_build_path(build_id, "resume.pdf")
    return FileResponse(str(p), media_type="application/pdf", filename="IITK_Resume.pdf")


@app.get("/api/build/{build_id}/resume.tex", response_class=PlainTextResponse)
def get_tex(build_id: str) -> FileResponse:
    p = _safe_build_path(build_id, "resume.tex")
    return FileResponse(str(p), media_type="text/plain", filename="IITK_Resume.tex")


@app.get("/api/build/{build_id}/page/{page_num}.png")
def get_page_png(build_id: str, page_num: int) -> FileResponse:
    p = _safe_build_path(build_id, f"page_{page_num}.png")
    return FileResponse(str(p), media_type="image/png")


@app.get("/api/build/{build_id}/xray/{page_num}.png")
def get_xray_png(build_id: str, page_num: int) -> FileResponse:
    p = _safe_build_path(build_id, f"xray_{page_num}.png")
    return FileResponse(str(p), media_type="image/png")


def _safe_build_path(build_id: str, filename: str) -> Path:
    if not build_id.isalnum() or len(build_id) > 24:
        raise HTTPException(status_code=400, detail="Invalid build id")
    target = (BUILD_ROOT / build_id / filename).resolve()
    if BUILD_ROOT.resolve() not in target.parents or not target.exists():
        raise HTTPException(status_code=404, detail="Artifact not found")
    return target
