"""ResumeForge IITK — Hardened FastAPI Backend with Load Guards & Quick Importer."""

from __future__ import annotations

import os
import threading
import time
from collections import defaultdict, deque
from pathlib import Path
from typing import Deque, Dict

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .ai_bridge import HOSTED_MODE, rewrite_bullet
from .blank_data import create_blank_document
from .depth_auditor import audit_resume
from .importer import parse_resume_text
from .latex_generator import generate_latex
from .models import AIRewriteRequest, CompileRequest, ResumeDocument
from .pdf_analyzer import BUILD_ROOT, compile_and_analyze
from .sample_data import create_demo_document
from .space_budget import compute_space_budget
from .validators import validate_document


FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"

# Concurrency guard: keep 512MB/0.1-vCPU free containers from OOMing or thrashing
_MAX_CONCURRENT_COMPILES = 1 if HOSTED_MODE else 2
_COMPILE_SEM = threading.BoundedSemaphore(_MAX_CONCURRENT_COMPILES)
_SEMAPHORE_WAIT_SEC = 20.0

# Lightweight in-memory per-IP sliding-window rate limiter (zero external deps)
_RATE_LOCK = threading.Lock()
_RATE_BUCKETS: Dict[str, Deque[float]] = defaultdict(deque)

# Input size caps to prevent accidental/adversarial OOM on free-tier containers
MAX_TOTAL_ENTRIES = 50
MAX_TOTAL_BULLETS = 160
MAX_IMPORT_CHARS = 80_000


class ImportRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=MAX_IMPORT_CHARS)
    is_latex: bool = False


def _client_ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    if fwd:
        return fwd.split(",")[0].strip()
    return request.client.host if request.client else "local"


def _check_rate_limit(request: Request, bucket: str, limit: int, window_sec: int = 60) -> None:
    if os.environ.get("DISABLE_RATE_LIMIT") == "1":
        return
    key = f"{bucket}:{_client_ip(request)}"
    now = time.monotonic()
    with _RATE_LOCK:
        dq = _RATE_BUCKETS[key]
        while dq and now - dq[0] > window_sec:
            dq.popleft()
        if len(dq) >= limit:
            raise HTTPException(
                status_code=429,
                detail=f"Rate limit exceeded ({limit} requests/{window_sec}s). Please wait a moment.",
                headers={"Retry-After": str(window_sec)},
            )
        dq.append(now)


def _check_doc_limits(doc: ResumeDocument) -> None:
    entry_lists = (doc.experience, doc.projects, doc.competitions, doc.pors, doc.extracurriculars)
    total_entries = sum(len(lst) for lst in entry_lists)
    total_bullets = sum(len(e.bullets) for lst in entry_lists for e in lst) + len(doc.achievements)
    if total_entries > MAX_TOTAL_ENTRIES:
        raise HTTPException(status_code=413, detail=f"Too many entries ({total_entries}). Maximum is {MAX_TOTAL_ENTRIES}.")
    if total_bullets > MAX_TOTAL_BULLETS:
        raise HTTPException(status_code=413, detail=f"Too many bullets ({total_bullets}). Maximum is {MAX_TOTAL_BULLETS}.")


def _resolve_profile_id(doc: ResumeDocument, requested: str | None) -> str:
    pid = requested or doc.active_profile_id
    if pid not in doc.profiles:
        raise HTTPException(status_code=404, detail=f"Profile '{pid}' not found.")
    return pid


app = FastAPI(title="ResumeForge IITK", version="2.0.0")
app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


@app.get("/", response_class=HTMLResponse)
def index() -> FileResponse:
    return FileResponse(str(FRONTEND_DIR / "index.html"))


@app.get("/api/health")
def health() -> Dict:
    return {"ok": True, "app": "ResumeForge IITK", "version": "2.0.0", "hosted": HOSTED_MODE}


@app.get("/api/blank")
def get_blank() -> ResumeDocument:
    return create_blank_document()


@app.get("/api/demo")
def get_demo() -> ResumeDocument:
    return create_demo_document()


@app.post("/api/import")
def import_resume(req: ImportRequest, request: Request) -> Dict:
    _check_rate_limit(request, "import", limit=20, window_sec=60)
    return parse_resume_text(req.text, is_latex=req.is_latex)


@app.post("/api/compile")
def compile_resume(req: CompileRequest, request: Request) -> Dict:
    _check_rate_limit(request, "compile", limit=24, window_sec=60)
    _check_doc_limits(req.document)
    pid = _resolve_profile_id(req.document, req.profile_id)

    if not _COMPILE_SEM.acquire(timeout=_SEMAPHORE_WAIT_SEC):
        raise HTTPException(status_code=503, detail="Compiler is busy with another student's PDF. Please retry in a few seconds.")
    try:
        tex, profile, targets = generate_latex(req.document, pid)
        validation = validate_document(req.document, profile)
        result = compile_and_analyze(
            tex_source=tex,
            targets=targets,
            margin_in=profile.layout.margin_in,
            force_single_page=profile.layout.force_single_page,
            include_xray=req.include_xray,
        )
    finally:
        _COMPILE_SEM.release()

    if not result["ok"]:
        return {
            **result,
            "profile_id": pid,
            "tex": tex,
            "audit": audit_resume(req.document, profile, None),
            "validation": validation,
            "space_budget": compute_space_budget(req.document, profile, None),
        }
    audit = audit_resume(req.document, profile, result["analysis"])
    budget = compute_space_budget(req.document, profile, result["analysis"])
    return {
        **result,
        "profile_id": pid,
        "tex": tex,
        "audit": audit,
        "validation": validation,
        "space_budget": budget,
    }


@app.post("/api/autofit")
def autofit_single_page(req: CompileRequest, request: Request) -> Dict:
    """Fast Auto-Fit capped at 3 real pdflatex compiles (never pins the server)."""
    _check_rate_limit(request, "autofit", limit=6, window_sec=60)
    _check_doc_limits(req.document)
    doc = req.document.model_copy(deep=True)
    pid = _resolve_profile_id(doc, req.profile_id)
    profile = doc.profiles[pid]

    # Ordered presets: roomiest (index 0) -> tightest (index 9)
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

    if not _COMPILE_SEM.acquire(timeout=_SEMAPHORE_WAIT_SEC):
        raise HTTPException(status_code=503, detail="Compiler is busy. Please retry Auto-Fit in a few seconds.")

    def _run_preset(idx: int):
        font_pt, margin_in, sec_gap, entry_gap, stretch, bullet_gap = candidates[idx]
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
        return res, tex, prof.layout.model_copy(deep=True)

    try:
        # Pick starting preset nearest to user's current font size
        cur_font = profile.layout.font_size_pt
        start_idx = min(range(len(candidates)), key=lambda i: abs(candidates[i][0] - cur_font))
        best_res, best_tex, best_layout = None, "", None
        compiles_used = 0
        tried = set()

        idx = start_idx
        while compiles_used < 3 and 0 <= idx < len(candidates) and idx not in tried:
            tried.add(idx)
            res, tex, lay = _run_preset(idx)
            compiles_used += 1
            if not res["ok"]:
                break
            pc = res["analysis"]["page_count"]
            fill = res["analysis"]["page_1_fill_pct"]

            if pc == 1:
                if best_res is None or best_res["analysis"]["page_count"] > 1 or abs(fill - 95.0) < abs(best_res["analysis"]["page_1_fill_pct"] - 95.0):
                    best_res, best_tex, best_layout = res, tex, lay
                if 90.0 <= fill <= 98.5:
                    break
                # Under-filled on 1 page -> step roomier proportional to gap!
                step = 3 if fill < 78 else (2 if fill < 86 else 1)
                idx = max(0, idx - step)
            else:
                if best_res is None:
                    best_res, best_tex, best_layout = res, tex, lay
                # Overflowed -> step tighter aggressively to hit 1 page within 3 compiles
                step = 4 if pc >= 3 else 2
                idx = min(len(candidates) - 1, idx + step)
    finally:
        _COMPILE_SEM.release()

    if best_res is None or best_layout is None:
        return {"ok": False, "error": "Auto-Fit could not compile a valid layout. Check LaTeX errors first."}

    profile.layout = best_layout
    audit = audit_resume(doc, profile, best_res["analysis"])
    validation = validate_document(doc, profile)
    budget = compute_space_budget(doc, profile, best_res["analysis"])
    return {
        **best_res,
        "profile_id": pid,
        "layout": best_layout.model_dump(),
        "tex": best_tex,
        "audit": audit,
        "validation": validation,
        "space_budget": budget,
        "compiles_used": compiles_used,
    }


@app.post("/api/ai/rewrite")
def api_ai_rewrite(req: AIRewriteRequest, request: Request) -> Dict:
    _check_rate_limit(request, "ai", limit=15, window_sec=60)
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
