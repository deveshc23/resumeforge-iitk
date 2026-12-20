"""ResumeForge IITK — Hardened FastAPI Backend with Load Guards & Quick Importer."""

from __future__ import annotations

import os
import threading
import time
from collections import defaultdict, deque
from pathlib import Path
from typing import Deque, Dict, Optional

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .ai_bridge import HOSTED_MODE, rewrite_bullet
from .auth_store import (
    SESSION_TTL_SEC,
    authenticate_user,
    consume_password_reset,
    create_password_reset,
    create_user,
    delete_session,
    get_user_by_session,
    load_user_resume,
    save_user_resume,
)
from .blank_data import create_blank_document
from .depth_auditor import audit_resume
from .importer import parse_resume_text
from .latex_generator import generate_latex
from .mailer import is_smtp_configured, send_password_reset_email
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


class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=120)
    password: str = Field(..., min_length=8, max_length=128)
    name: str = Field(default="", max_length=80)
    initial_document: Optional[ResumeDocument] = None


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=120)
    password: str = Field(..., min_length=1, max_length=128)


class ForgotPasswordRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=120)


class ResetPasswordRequest(BaseModel):
    token: str = Field(..., min_length=10, max_length=200)
    new_password: str = Field(..., min_length=8, max_length=128)


class SaveResumeRequest(BaseModel):
    document: ResumeDocument


SESSION_COOKIE_NAME = "rf_iitk_session"


def _set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        max_age=SESSION_TTL_SEC,
        httponly=True,
        samesite="lax",
        secure=HOSTED_MODE,
        path="/",
    )


def _clear_session_cookie(response: Response) -> None:
    response.delete_cookie(key=SESSION_COOKIE_NAME, path="/", samesite="lax")


def _require_user(request: Request) -> Dict:
    token = request.cookies.get(SESSION_COOKIE_NAME)
    user = get_user_by_session(token)
    if not user:
        raise HTTPException(status_code=401, detail="Please sign in to access your saved resume.")
    return user


def _public_base_url(request: Request) -> str:
    env_url = os.environ.get("APP_BASE_URL", "").strip().rstrip("/")
    if env_url:
        return env_url
    return str(request.base_url).rstrip("/")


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
    return {
        "ok": True,
        "app": "ResumeForge IITK",
        "version": "2.1.0",
        "hosted": HOSTED_MODE,
        "smtp_configured": is_smtp_configured(),
    }


# ==================== AUTH & CLOUD RESUME SYNC ====================

@app.get("/api/auth/me")
def auth_me(request: Request) -> Dict:
    user = get_user_by_session(request.cookies.get(SESSION_COOKIE_NAME))
    return {"ok": True, "authenticated": user is not None, "user": user, "smtp_configured": is_smtp_configured()}


@app.post("/api/auth/register")
def auth_register(req: RegisterRequest, request: Request, response: Response) -> Dict:
    _check_rate_limit(request, "auth_register", limit=8, window_sec=60)
    init_doc = None
    if req.initial_document is not None:
        _check_doc_limits(req.initial_document)
        init_doc = req.initial_document.model_dump()
    res = create_user(req.email, req.password, name=req.name, initial_doc=init_doc)
    if not res["ok"]:
        raise HTTPException(status_code=res.get("status", 400), detail=res["error"])
    _set_session_cookie(response, res["token"])
    return {"ok": True, "user": res["user"]}


@app.post("/api/auth/login")
def auth_login(req: LoginRequest, request: Request, response: Response) -> Dict:
    _check_rate_limit(request, "auth_login", limit=12, window_sec=60)
    res = authenticate_user(req.email, req.password)
    if not res["ok"]:
        raise HTTPException(status_code=res.get("status", 401), detail=res["error"])
    _set_session_cookie(response, res["token"])
    saved = load_user_resume(int(res["user"]["id"]))
    return {"ok": True, "user": res["user"], "has_saved_resume": saved is not None}


@app.post("/api/auth/logout")
def auth_logout(request: Request, response: Response) -> Dict:
    delete_session(request.cookies.get(SESSION_COOKIE_NAME))
    _clear_session_cookie(response)
    return {"ok": True}


@app.post("/api/auth/forgot-password")
def auth_forgot_password(req: ForgotPasswordRequest, request: Request) -> Dict:
    _check_rate_limit(request, "auth_forgot", limit=5, window_sec=60)
    generic_msg = "If an account exists for that @iitk.ac.in email, a password reset link has been sent (valid for 30 minutes)."

    # Require SMTP in hosted mode so we never leak reset tokens or pretend an email was sent
    if HOSTED_MODE and not is_smtp_configured():
        raise HTTPException(
            status_code=503,
            detail="Email service is not configured on this server yet. Please set SMTP_HOST, SMTP_USER, and SMTP_PASSWORD.",
        )

    created = create_password_reset(req.email)
    if not created:
        return {"ok": True, "message": generic_msg}

    raw_token, user = created
    reset_url = f"{_public_base_url(request)}/?reset_token={raw_token}"

    if is_smtp_configured():
        mail_res = send_password_reset_email(user["email"], reset_url, user.get("name", ""))
        if not mail_res.get("sent"):
            raise HTTPException(status_code=502, detail="Could not send reset email right now. Please try again shortly.")
        return {"ok": True, "message": generic_msg}

    # Local dev mode only (HOSTED_MODE=false and SMTP not configured): return clickable link for testing
    return {
        "ok": True,
        "message": "SMTP is not configured locally — use the dev reset link below to test resetting your password.",
        "dev_reset_link": reset_url,
    }


@app.post("/api/auth/reset-password")
def auth_reset_password(req: ResetPasswordRequest, request: Request, response: Response) -> Dict:
    _check_rate_limit(request, "auth_reset", limit=8, window_sec=60)
    res = consume_password_reset(req.token, req.new_password)
    if not res["ok"]:
        raise HTTPException(status_code=res.get("status", 400), detail=res["error"])
    _set_session_cookie(response, res["token"])
    return {"ok": True, "user": res["user"]}


@app.get("/api/resume")
def get_saved_resume(request: Request) -> Dict:
    user = _require_user(request)
    saved = load_user_resume(int(user["id"]))
    if not saved:
        return {"ok": True, "exists": False, "document": None, "updated_at": None}
    return {"ok": True, "exists": True, **saved}


@app.put("/api/resume")
def put_saved_resume(req: SaveResumeRequest, request: Request) -> Dict:
    _check_rate_limit(request, "resume_save", limit=40, window_sec=60)
    user = _require_user(request)
    _check_doc_limits(req.document)
    ts = save_user_resume(int(user["id"]), req.document.model_dump())
    return {"ok": True, "updated_at": ts}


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
