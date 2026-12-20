/* ==========================================================================
   ResumeForge IITK — FlowCV × Resume Worded Studio Client (Zero Fake Data)
   ========================================================================== */

const STORAGE_KEY = "resumeforge_iitk_doc_v2";
const AI_PREFS_KEY = "resumeforge_iitk_ai_prefs_v2";

const SECTION_LABELS = {
  academics: "Academic Qualifications",
  achievements: "Achievements",
  experience: "Work Experience",
  projects: "Key Projects",
  competitions: "Key Competitions",
  skills: "Technical Skills",
  courses: "Relevant Courses",
  pors: "Positions of Responsibility",
  extracurriculars: "Extra-Curriculars",
};

const DENSITY_PRESETS = {
  ultra_tight: { font_size_pt: 8.7, margin_in: 0.17, section_gap_pt: 2.8, entry_gap_pt: 1.7, line_stretch: 0.96, bullet_gap_pt: 0.4 },
  iitk_standard: { font_size_pt: 9.2, margin_in: 0.185, section_gap_pt: 3.6, entry_gap_pt: 2.2, line_stretch: 1.01, bullet_gap_pt: 0.8 },
  balanced: { font_size_pt: 9.6, margin_in: 0.23, section_gap_pt: 5.0, entry_gap_pt: 3.2, line_stretch: 1.06, bullet_gap_pt: 1.4 },
};

const THEME_META = [
  { id: "iitk_gray", name: "IITK Gray", swatch: "#cbd5e1" },
  { id: "slate_navy", name: "Slate Navy", swatch: "#1c3e73" },
  { id: "deep_teal", name: "Deep Teal", swatch: "#105e66" },
  { id: "burgundy_exec", name: "Burgundy", swatch: "#731c30" },
  { id: "charcoal_ink", name: "Charcoal", swatch: "#344152" },
];

const state = {
  doc: null,
  activeRail: "content", // content | design | audit | budget | checks | settings
  focusedView: null, // null (overview) | { kind: "header" | "academics" | "achievements" | "skills" | "courses" | "entry", section?, index? }
  auditFilter: "all", // all | line_fill | depth
  viewMode: "xray", // xray | clean | tex
  currentPage: 1,
  zoomPct: 0, // 0 = fit
  compileResult: null,
  compiling: false,
  compileAbort: null,
  dirtyPreview: false,
  backupReminderShown: false,
  compileTimer: null,
  syncTimer: null,
  user: null,
  resetToken: "",
  coachContext: null,
  aiPrefs: {
    provider: "gemini",
    api_key: "",
    ollama_url: "http://localhost:11434",
    model: "",
  },
};

const uid = (p) => `${p}_${Math.random().toString(36).slice(2, 8)}`;
const esc = (s) =>
  String(s ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");

function toast(msg, kind = "info") {
  const stack = document.getElementById("toastContainer");
  const el = document.createElement("div");
  el.className = `toast ${kind}`;
  el.textContent = msg;
  stack.appendChild(el);
  setTimeout(() => el.remove(), 3400);
}

function activeProfile() {
  return state.doc.profiles[state.doc.active_profile_id];
}

function isEnabled(list, pid = state.doc.active_profile_id) {
  if (pid === "master") return list.length > 0;
  return list.includes(pid);
}

function toggleInProfile(list, checked, pid = state.doc.active_profile_id) {
  const set = new Set(list);
  if (pid === "master") {
    if (checked) Object.keys(state.doc.profiles).forEach((k) => set.add(k));
    else set.clear();
  } else {
    if (checked) set.add(pid);
    else set.delete(pid);
  }
  return Array.from(set);
}

function isDocEmpty() {
  const d = state.doc;
  return (
    !d.header.name.trim() &&
    d.education.length === 0 &&
    d.experience.length === 0 &&
    d.projects.length === 0 &&
    d.achievements.length === 0 &&
    d.pors.length === 0
  );
}

function persistLocal() {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(state.doc));
    const ss = document.getElementById("saveState");
    if (ss) ss.textContent = state.user ? "Saving to account…" : "Saved locally";
  } catch (_) {}
  if (state.user) {
    clearTimeout(state.syncTimer);
    state.syncTimer = setTimeout(() => syncResumeToAccount(true), 1200);
  }
}

function scheduleCompile() {
  // Never spam the LaTeX server on every keystroke!
  // Persist immediately to localStorage and mark preview as outdated until user presses Compile / Ctrl+Enter.
  state.dirtyPreview = true;
  persistLocal();
  const ss = document.getElementById("saveState");
  if (ss) ss.textContent = "Preview outdated · Ctrl+Enter";
  const btn = document.getElementById("btnCompile");
  if (btn) {
    btn.classList.remove("btn-secondary");
    btn.classList.add("btn-primary");
  }
  const sp = document.getElementById("statusPill");
  if (sp && state.compileResult?.ok) {
    sp.textContent = "Edited — press Compile (Ctrl+Enter)";
  }
}

function loadAiPrefs() {
  try {
    const raw = localStorage.getItem(AI_PREFS_KEY);
    if (raw) Object.assign(state.aiPrefs, JSON.parse(raw));
  } catch (_) {}
}

/* ==================== Live Client-Side Format Validators ==================== */
function checkRoll(val) {
  const v = (val || "").trim();
  if (!v) return { cls: "", msg: "Optional · 6–8 digits (e.g., 240123)" };
  if (/^(19|2[0-6])\d{4,6}$/.test(v)) return { cls: "ok", inp: "valid", msg: `✓ Valid IITK Roll No. (Y${v.slice(0, 2)} batch)` };
  return { cls: "err", inp: "invalid", msg: "✕ Use 6–8 digits starting with batch year (21–26)" };
}

function checkEmail(val) {
  const v = (val || "").trim();
  if (!v) return { cls: "", msg: "Official @iitk.ac.in email recommended" };
  if (/^[a-zA-Z0-9._%+-]+@iitk\.ac\.in$/.test(v)) return { cls: "ok", inp: "valid", msg: "✓ Verified IITK campus email" };
  if (/^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$/.test(v)) return { cls: "warn", inp: "", msg: "⚠ Personal email — SPO prefers @iitk.ac.in" };
  return { cls: "err", inp: "invalid", msg: "✕ Invalid email format" };
}

function checkPhone(val) {
  const v = (val || "").replace(/[\s-]/g, "");
  if (!v) return { cls: "", msg: "Optional · 10-digit Indian mobile" };
  if (/^(\+91)?[6-9]\d{9}$/.test(v)) return { cls: "ok", inp: "valid", msg: "✓ Valid mobile number" };
  return { cls: "err", inp: "invalid", msg: "✕ Enter valid 10-digit Indian number (+91 optional)" };
}

function checkDateRange(val) {
  const v = (val || "").trim();
  if (!v) return { cls: "", msg: "Format: Mon'YY - Mon'YY or Present" };
  const m = "(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)'\\d{2}";
  if (new RegExp(`^${m}(\\s*-\\s*(?:${m}|Present|Ongoing))?$`, "i").test(v)) {
    return { cls: "ok", inp: "valid", msg: "✓ Standard IITK date format" };
  }
  return { cls: "warn", inp: "", msg: "⚠ Use Mon'YY - Mon'YY (e.g., May'26 - Jul'26)" };
}

function checkScore(val) {
  const v = (val || "").trim();
  if (!v) return { cls: "", msg: "e.g., 8.6 / 10.0 or 95.4%" };
  if (/^\d+(?:\.\d+)?\s*\/\s*10(?:\.0+)?$/.test(v)) {
    const n = parseFloat(v);
    return n >= 0 && n <= 10
      ? { cls: "ok", inp: "valid", msg: "✓ Valid 10-point CPI" }
      : { cls: "err", inp: "invalid", msg: "✕ CPI must be 0–10" };
  }
  if (/^\d+(?:\.\d+)?\s*%$/.test(v)) {
    const n = parseFloat(v);
    return n >= 0 && n <= 100
      ? { cls: "ok", inp: "valid", msg: "✓ Valid percentage" }
      : { cls: "err", inp: "invalid", msg: "✕ % must be 0–100" };
  }
  return { cls: "warn", inp: "", msg: "⚠ Include '/ 10.0' or '%'" };
}

/* ==================== Bootstrap ==================== */
async function init() {
  loadAiPrefs();
  const saved = localStorage.getItem(STORAGE_KEY);
  if (saved) {
    try {
      state.doc = JSON.parse(saved);
    } catch (_) {
      state.doc = null;
    }
  }
  if (!state.doc) {
    const resp = await fetch("/api/blank");
    state.doc = await resp.json();
    persistLocal();
  }
  wireGlobalEvents();
  await checkAuthSession();
  renderAll();
  compileNow();

  // Auto-open Set New Password modal when landing from a reset email link (?reset_token=...)
  const params = new URLSearchParams(window.location.search);
  const rt = params.get("reset_token");
  if (rt) {
    state.resetToken = rt;
    window.history.replaceState({}, document.title, window.location.pathname);
    openAuthModal("reset");
  }
}

function wireGlobalEvents() {
  // Profile dropdown
  const pBtn = document.getElementById("btnProfileMenu");
  const pMenu = document.getElementById("profileMenu");
  pBtn.addEventListener("click", (e) => {
    e.stopPropagation();
    document.getElementById("exportMenu").classList.add("hidden");
    pMenu.classList.toggle("hidden");
  });

  // Export dropdown
  const eBtn = document.getElementById("btnDownloadPrimary");
  const eMenu = document.getElementById("exportMenu");
  eBtn.addEventListener("click", (e) => {
    e.stopPropagation();
    pMenu.classList.add("hidden");
    eMenu.classList.toggle("hidden");
  });

  document.addEventListener("click", () => {
    pMenu.classList.add("hidden");
    eMenu.classList.add("hidden");
    document.getElementById("accountMenu")?.classList.add("hidden");
  });

  // Account & Auth Modal events
  document.getElementById("btnOpenAuth")?.addEventListener("click", () => openAuthModal("login"));
  document.getElementById("btnCloseAuth")?.addEventListener("click", closeAuthModal);
  document.getElementById("authModal")?.addEventListener("click", (e) => {
    if (e.target.id === "authModal") closeAuthModal();
  });
  document.getElementById("btnAccountMenu")?.addEventListener("click", (e) => {
    e.stopPropagation();
    pMenu.classList.add("hidden");
    eMenu.classList.add("hidden");
    document.getElementById("accountMenu")?.classList.toggle("hidden");
  });
  document.getElementById("actSyncNow")?.addEventListener("click", () => syncResumeToAccount(false));
  document.getElementById("actLogout")?.addEventListener("click", handleLogout);
  document.querySelectorAll("[data-auth-mode]").forEach((b) =>
    b.addEventListener("click", () => setAuthMode(b.dataset.authMode))
  );
  document.getElementById("btnShowForgot")?.addEventListener("click", () => setAuthMode("forgot"));
  document.getElementById("btnBackToLogin")?.addEventListener("click", () => setAuthMode("login"));
  document.getElementById("regEmail")?.addEventListener("input", (e) => {
    const res = checkEmail(e.target.value);
    applyFieldCheck(e.target, "regEmailMsg", res);
  });
  document.getElementById("formLogin")?.addEventListener("submit", handleLoginSubmit);
  document.getElementById("formRegister")?.addEventListener("submit", handleRegisterSubmit);
  document.getElementById("formForgot")?.addEventListener("submit", handleForgotSubmit);
  document.getElementById("formReset")?.addEventListener("submit", handleResetSubmit);

  document.getElementById("actDownloadPdf").addEventListener("click", () => {
    if (!state.compileResult?.pdf_url) return toast("Compile first to download PDF", "error");
    window.open(state.compileResult.pdf_url, "_blank");
  });
  document.getElementById("actDownloadTex").addEventListener("click", () => {
    if (!state.compileResult?.tex_url) return toast("Compile first to download .tex", "error");
    window.open(state.compileResult.tex_url, "_blank");
  });
  document.getElementById("actExportJson").addEventListener("click", exportJson);
  document.getElementById("actImportJson").addEventListener("click", () => document.getElementById("jsonFileInput").click());
  document.getElementById("jsonFileInput").addEventListener("change", importJson);

  // Topbar actions
  document.getElementById("btnCompile").addEventListener("click", () => compileNow());
  document.getElementById("btnAutofit").addEventListener("click", () => autofitNow());
  document.getElementById("btnJumpAudit").addEventListener("click", () => switchRail("audit"));

  // Left rail navigation
  document.querySelectorAll(".rail-btn").forEach((btn) => {
    btn.addEventListener("click", () => switchRail(btn.dataset.rail));
  });

  // Floating bar view mode
  document.querySelectorAll("#viewModeGroup .seg").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.viewMode = btn.dataset.mode;
      document.querySelectorAll("#viewModeGroup .seg").forEach((b) => b.classList.toggle("active", b === btn));
      updateViewer();
    });
  });

  document.getElementById("btnPrevPage").addEventListener("click", () => {
    if (state.currentPage > 1) { state.currentPage--; updateViewer(); }
  });
  document.getElementById("btnNextPage").addEventListener("click", () => {
    const max = state.compileResult?.analysis?.page_count || 1;
    if (state.currentPage < max) { state.currentPage++; updateViewer(); }
  });
  document.getElementById("btnZoomIn").addEventListener("click", () => {
    state.zoomPct = state.zoomPct === 0 ? 115 : Math.min(180, state.zoomPct + 15);
    applyZoom();
  });
  document.getElementById("btnZoomOut").addEventListener("click", () => {
    state.zoomPct = state.zoomPct <= 85 ? 0 : state.zoomPct - 15;
    applyZoom();
  });
  document.getElementById("btnCopyTex").addEventListener("click", () => {
    navigator.clipboard.writeText(state.compileResult?.tex || "");
    toast("Copied LaTeX source — ready for Overleaf!", "success");
  });

  // Coach modal
  document.getElementById("btnCloseCoach").addEventListener("click", closeCoach);
  document.getElementById("coachModal").addEventListener("click", (e) => {
    if (e.target.id === "coachModal") closeCoach();
  });
  document.getElementById("btnSaveCoach").addEventListener("click", saveCoach);
  document.getElementById("btnCopyPrompt").addEventListener("click", copyCoachPrompt);
  document.getElementById("btnRunAiRewrite").addEventListener("click", runAiRewrite);
  document.getElementById("btnApplyAiRewrite").addEventListener("click", () => {
    const v = document.getElementById("coachAiText").textContent.trim();
    if (v) {
      document.getElementById("coachTextarea").value = v;
      updateCoachWordCounter();
      toast("Applied rewrite — click Save & Update PDF!", "success");
    }
  });
  document.getElementById("coachTextarea").addEventListener("input", updateCoachWordCounter);

  // Import modal events
  document.getElementById("btnCloseImport")?.addEventListener("click", closeImportModal);
  document.getElementById("btnCancelImport")?.addEventListener("click", closeImportModal);
  document.getElementById("importModal")?.addEventListener("click", (e) => {
    if (e.target.id === "importModal") closeImportModal();
  });
  document.getElementById("btnUploadTexFile")?.addEventListener("click", () => document.getElementById("texFileInput").click());
  document.getElementById("texFileInput")?.addEventListener("change", (e) => {
    const f = e.target.files[0];
    if (!f) return;
    const r = new FileReader();
    r.onload = () => { document.getElementById("importTextarea").value = r.result || ""; };
    r.readAsText(f);
    e.target.value = "";
  });
  document.getElementById("btnRunImport")?.addEventListener("click", runQuickImport);

  document.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
      e.preventDefault();
      compileNow();
    }
  });
}

function switchRail(rail) {
  state.activeRail = rail;
  document.querySelectorAll(".rail-btn").forEach((b) => b.classList.toggle("active", b.dataset.rail === rail));
  ["content", "design", "audit", "budget", "checks", "settings"].forEach((id) => {
    const el = document.getElementById(`panel${id[0].toUpperCase() + id.slice(1)}`);
    el.classList.toggle("hidden", id !== rail);
  });
  renderActivePanel();
}

function renderProfileMenu() {
  const prof = activeProfile();
  document.getElementById("activeProfileName").textContent = prof.name;
  const menu = document.getElementById("profileMenu");
  menu.innerHTML = Object.values(state.doc.profiles)
    .map(
      (p) => `
      <button class="menu-item ${p.id === prof.id ? "active" : ""}" data-pid="${esc(p.id)}">
        <strong>${esc(p.name)} ${p.id === prof.id ? `<span class="badge badge-indigo">Active</span>` : ""}</strong>
        <span>${esc(p.description)}</span>
      </button>`
    )
    .join("");
  menu.querySelectorAll("[data-pid]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.doc.active_profile_id = btn.dataset.pid;
      state.currentPage = 1;
      menu.classList.add("hidden");
      persistLocal();
      renderAll();
      compileNow();
    });
  });
}

function renderAll() {
  renderProfileMenu();
  renderActivePanel();
  updateScoreChrome();
}

function renderActivePanel() {
  if (state.activeRail === "content") renderContentPanel();
  else if (state.activeRail === "design") renderDesignPanel();
  else if (state.activeRail === "audit") renderAuditPanel();
  else if (state.activeRail === "budget") renderBudgetPanel();
  else if (state.activeRail === "checks") renderChecksPanel();
  else if (state.activeRail === "settings") renderSettingsPanel();
}

function updateScoreChrome() {
  const audit = state.compileResult?.audit;
  const val = state.compileResult?.validation;
  const valEl = document.getElementById("miniScoreVal");
  const fg = document.getElementById("miniRingFg");
  const aDot = document.getElementById("auditRailBadge");
  const cDot = document.getElementById("checksRailBadge");

  if (!audit || isDocEmpty()) {
    valEl.textContent = "Draft";
    fg.style.stroke = "#cbd5e1";
    fg.setAttribute("stroke-dasharray", "0, 100");
    aDot.classList.add("hidden");
    cDot.classList.add("hidden");
    return;
  }
  const sc = audit.overall_score;
  valEl.textContent = sc;
  const col = sc >= 82 ? "#059669" : sc >= 62 ? "#d97706" : "#e11d48";
  fg.style.stroke = col;
  fg.setAttribute("stroke-dasharray", `${sc}, 100`);

  const pCount = audit.priorities.length;
  aDot.textContent = pCount;
  aDot.classList.toggle("hidden", pCount === 0);

  const issueChecks = (val?.errors || 0) + (val?.warnings || 0);
  cDot.textContent = issueChecks;
  cDot.classList.toggle("hidden", issueChecks === 0);
}

/* ==================== API Calls ==================== */
async function compileNow() {
  // Cancel any stale in-flight compile request cleanly
  if (state.compileAbort) {
    try { state.compileAbort.abort(); } catch (_) {}
  }
  const controller = new AbortController();
  state.compileAbort = controller;
  state.compiling = true;
  state.dirtyPreview = false;

  const compileBtn = document.getElementById("btnCompile");
  compileBtn?.classList.remove("btn-primary");
  compileBtn?.classList.add("btn-secondary");
  document.getElementById("compileSpinner").classList.remove("hidden");
  document.getElementById("compileIcon").classList.add("hidden");
  const lbl = document.getElementById("compileBtnLabel");
  if (lbl) lbl.textContent = "Compiling";
  try {
    const resp = await fetch("/api/compile", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      signal: controller.signal,
      body: JSON.stringify({
        document: state.doc,
        profile_id: state.doc.active_profile_id,
        include_xray: true,
      }),
    });
    if (!resp.ok) {
      const errJson = await resp.json().catch(() => ({}));
      toast(errJson.detail || `Server returned HTTP ${resp.status}`, "error");
      return;
    }
    const data = await resp.json();
    state.compileResult = data;
    const total = data.analysis?.page_count || 1;
    if (state.currentPage > total) state.currentPage = total;
    const ss = document.getElementById("saveState");
    if (ss) ss.textContent = "Saved locally";
    updateViewer();
    updateScoreChrome();
    if (state.activeRail === "audit") renderAuditPanel();
    else if (state.activeRail === "budget") renderBudgetPanel();
    else if (state.activeRail === "checks") renderChecksPanel();
    else if (state.activeRail === "content" && state.focusedView?.kind === "entry") refreshFocusedBadges();
    else if (state.activeRail === "content" && !state.focusedView) renderContentPanel();
  } catch (err) {
    if (err.name !== "AbortError") toast(`Compile failed: ${err.message}`, "error");
  } finally {
    if (state.compileAbort === controller) {
      state.compiling = false;
      state.compileAbort = null;
      document.getElementById("compileSpinner").classList.add("hidden");
      document.getElementById("compileIcon").classList.remove("hidden");
      if (lbl) lbl.textContent = "Compile";
    }
  }
}

async function autofitNow() {
  const btn = document.getElementById("btnAutofit");
  btn.disabled = true;
  try {
    const resp = await fetch("/api/autofit", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        document: state.doc,
        profile_id: state.doc.active_profile_id,
        include_xray: true,
      }),
    });
    if (!resp.ok) {
      const errJson = await resp.json().catch(() => ({}));
      return toast(errJson.detail || `Auto-Fit returned HTTP ${resp.status}`, "error");
    }
    const data = await resp.json();
    if (!data.ok) return toast(data.error || "Auto-Fit failed", "error");
    activeProfile().layout = data.layout;
    state.compileResult = data;
    state.currentPage = 1;
    state.dirtyPreview = false;
    persistLocal();
    updateViewer();
    updateScoreChrome();
    renderActivePanel();
    toast(`Balanced to ${data.analysis.page_1_fill_pct}% on ${data.analysis.page_count}p (${data.compiles_used || 1} compile${data.compiles_used === 1 ? "" : "s"})`, "success");
  } catch (err) {
    toast(`Auto-Fit error: ${err.message}`, "error");
  } finally {
    btn.disabled = false;
  }
}

/* ==================== Viewer ==================== */
function applyZoom() {
  const img = document.getElementById("pdfImage");
  const lbl = document.getElementById("zoomLabel");
  if (state.zoomPct === 0) {
    img.style.width = "100%";
    img.style.maxWidth = "720px";
    lbl.textContent = "Fit";
  } else {
    img.style.maxWidth = "none";
    img.style.width = `${state.zoomPct}%`;
    lbl.textContent = `${state.zoomPct}%`;
  }
}

function updateViewer() {
  const res = state.compileResult;
  const err = document.getElementById("errorBanner");
  const pdfStage = document.getElementById("pdfStage");
  const texStage = document.getElementById("texStage");
  const img = document.getElementById("pdfImage");
  const statusPill = document.getElementById("statusPill");
  const pageNav = document.getElementById("pageNav");
  const pageSep = document.getElementById("pageSep");
  const legend = document.getElementById("xrayLegend");

  if (!res) return;
  document.getElementById("texCode").textContent = res.tex || "";

  if (!res.ok) {
    err.classList.remove("hidden");
    err.textContent = `LaTeX Error:\n${(res.latex_errors || [res.error]).join("\n")}`;
    statusPill.textContent = "Compile error";
  } else {
    err.classList.add("hidden");
    const a = res.analysis;
    statusPill.textContent = a.overflow
      ? `Overflow · ${a.page_count}p`
      : a.total_bullets === 0
      ? `Blank draft · ${(res.compile_ms / 1000).toFixed(1)}s`
      : `${a.page_1_fill_pct}% full · ${a.ragged_count === 0 ? "0 orphans" : `${a.ragged_count} orphan${a.ragged_count > 1 ? "s" : ""}`}`;
    const multi = a.page_count > 1;
    pageNav.classList.toggle("hidden", !multi);
    pageSep.classList.toggle("hidden", !multi);
    document.getElementById("pageLabel").textContent = `${state.currentPage} / ${a.page_count}`;
  }

  if (state.viewMode === "tex") {
    pdfStage.classList.add("hidden");
    texStage.classList.remove("hidden");
    legend.classList.add("hidden");
  } else {
    texStage.classList.add("hidden");
    pdfStage.classList.remove("hidden");
    legend.classList.toggle("hidden", state.viewMode !== "xray" || isDocEmpty());
    if (res.ok) {
      const folder = state.viewMode === "xray" ? "xray" : "page";
      img.src = `/api/build/${res.build_id}/${folder}/${state.currentPage}.png?t=${Date.now()}`;
      img.classList.remove("hidden");
      applyZoom();
    }
  }
}

/* ==================== CONTENT PANEL (FlowCV Overview -> Focused Editor) ==================== */
function renderContentPanel() {
  const el = document.getElementById("panelContent");
  if (state.focusedView) {
    renderFocusedEditor(el, state.focusedView);
    return;
  }

  const pid = state.doc.active_profile_id;
  const h = state.doc.header;
  const onboard = isDocEmpty()
    ? `
      <div class="onboard-card">
        <h3>Start with your clean IITK resume</h3>
        <p>Unofficial student-built pre-filter before senior review. Everything stays strictly inside your browser — zero sign-up, zero tracking.</p>
        <div style="display:flex;gap:7px;flex-wrap:wrap;">
          <button class="btn btn-sm btn-primary" id="btnStartHeader">Add Details</button>
          <button class="btn btn-sm btn-secondary" id="btnOpenImportTop">Paste / Import .tex</button>
          <button class="btn btn-sm btn-ghost" id="btnLoadSampleTop">Preview Sample</button>
        </div>
      </div>`
    : `<div style="font-size:11px;color:var(--text-muted);background:var(--surface);border:1px solid var(--border);border-radius:9px;padding:7px 10px;margin-bottom:10px;display:flex;justify-content:space-between;align-items:center;gap:8px;">
        <span>Browser-local only — export a JSON backup occasionally.</span>
        <div style="display:flex;gap:5px;">
          <button class="btn btn-xs btn-soft" id="btnOpenImportTop">Import .tex</button>
          <button class="btn btn-xs btn-ghost" id="btnQuickBackup">Backup</button>
        </div>
      </div>`;

  const sectionBlock = (secKey, countLabel, rowsHtml, addLabel, onAddAttr) => `
    <div class="card">
      <div class="card-title-row">
        <div class="card-title">${esc(SECTION_LABELS[secKey])} <span class="card-count">${countLabel}</span></div>
        <button class="btn btn-xs btn-soft" ${onAddAttr}>+ ${addLabel}</button>
      </div>
      <div class="entry-list">
        ${rowsHtml || `<div class="empty-hint">No entries yet — click “+ ${addLabel}” to begin.</div>`}
      </div>
    </div>`;

  const entryRows = (secKey) => {
    const byTid = state.compileResult?.analysis?.by_target_id || {};
    return state.doc[secKey]
      .map((e, i) => {
        const en = isEnabled(e.enabled_profiles, pid);
        const ragged = e.bullets.filter((b) => ["ragged", "orphan"].includes(byTid[b.id]?.status)).length;
        const impBadge =
          e.importance === "high"
            ? `<span class="badge badge-indigo">High</span>`
            : e.importance === "low"
            ? `<span class="badge badge-slate">Low</span>`
            : `<span class="badge badge-slate">Med</span>`;
        return `
          <div class="entry-row ${en ? "" : "dimmed"}" data-open-entry="${secKey}:${i}">
            <div class="entry-row-main">
              <div class="entry-row-title">${esc(e.title || "Untitled entry")}</div>
              <div class="entry-row-sub">${esc(e.subtitle || e.date || `${e.bullets.length} bullet(s)`)}</div>
            </div>
            <div class="entry-row-meta">
              ${impBadge}
              ${ragged > 0 ? `<span class="badge badge-red">${ragged} wrap</span>` : ""}
              <span style="color:var(--text-faint);font-size:15px;">›</span>
            </div>
          </div>`;
      })
      .join("");
  };

  el.innerHTML = `
    <div class="panel-heading">
      <div>
        <h2>Content</h2>
        <p>Editing <strong>${esc(activeProfile().name)}</strong> · Click any item to edit in focus mode</p>
      </div>
    </div>
    ${onboard}

    <div class="card">
      <div class="card-title-row">
        <div class="card-title">Personal Details & Header</div>
        <button class="btn btn-xs btn-secondary" data-open-simple="header">Edit</button>
      </div>
      <div class="entry-row" data-open-simple="header">
        <div class="entry-row-main">
          <div class="entry-row-title">${esc(h.name || "Your Full Name")}</div>
          <div class="entry-row-sub">${esc(h.department || "Add degree, department, @iitk.ac.in & links")}</div>
        </div>
        <div class="entry-row-meta">
          ${h.name && h.department ? `<span class="badge badge-green">Ready</span>` : `<span class="badge badge-amber">Incomplete</span>`}
          <span style="color:var(--text-faint);font-size:15px;">›</span>
        </div>
      </div>
    </div>

    <div class="card">
      <div class="card-title-row">
        <div class="card-title">Academic Qualifications <span class="card-count">${state.doc.education.length}</span></div>
        <button class="btn btn-xs btn-soft" data-open-simple="academics">Manage</button>
      </div>
      <div class="entry-row" data-open-simple="academics">
        <div class="entry-row-main">
          <div class="entry-row-title">${state.doc.education.length ? esc(state.doc.education[0].degree || "IIT Kanpur Degree") : "IITK CPI, Class XII & Class X"}</div>
          <div class="entry-row-sub">${state.doc.education.length ? `${state.doc.education.length} qualification row(s)` : "Click to add degree rows"}</div>
        </div>
        <span style="color:var(--text-faint);font-size:15px;">›</span>
      </div>
    </div>

    ${sectionBlock("experience", state.doc.experience.length, entryRows("experience"), "Add", 'data-add-entry="experience"')}
    ${sectionBlock("projects", state.doc.projects.length, entryRows("projects"), "Add", 'data-add-entry="projects"')}
    ${sectionBlock("competitions", state.doc.competitions.length, entryRows("competitions"), "Add", 'data-add-entry="competitions"')}
    ${sectionBlock("pors", state.doc.pors.length, entryRows("pors"), "Add", 'data-add-entry="pors"')}

    <div class="card">
      <div class="card-title-row">
        <div class="card-title">Achievements, Skills & Courses</div>
      </div>
      <div class="entry-list">
        <div class="entry-row" data-open-simple="achievements">
          <div class="entry-row-main"><div class="entry-row-title">Achievements</div><div class="entry-row-sub">${state.doc.achievements.length} item(s)</div></div>
          <span style="color:var(--text-faint);font-size:15px;">›</span>
        </div>
        <div class="entry-row" data-open-simple="skills">
          <div class="entry-row-main"><div class="entry-row-title">Technical Skills</div><div class="entry-row-sub">${state.doc.skills.length} group(s)</div></div>
          <span style="color:var(--text-faint);font-size:15px;">›</span>
        </div>
        <div class="entry-row" data-open-simple="courses">
          <div class="entry-row-main"><div class="entry-row-title">Relevant Courses</div><div class="entry-row-sub">${state.doc.courses.length} course(s)</div></div>
          <span style="color:var(--text-faint);font-size:15px;">›</span>
        </div>
        <div class="entry-row" data-open-simple="extracurriculars">
          <div class="entry-row-main"><div class="entry-row-title">Extra-Curriculars</div><div class="entry-row-sub">${state.doc.extracurriculars.length} entry/entries</div></div>
          <span style="color:var(--text-faint);font-size:15px;">›</span>
        </div>
      </div>
    </div>
  `;

  document.getElementById("btnStartHeader")?.addEventListener("click", () => {
    state.focusedView = { kind: "header" };
    renderContentPanel();
  });
  document.getElementById("btnOpenImportTop")?.addEventListener("click", openImportModal);
  document.getElementById("btnQuickBackup")?.addEventListener("click", exportJson);
  document.getElementById("btnLoadSampleTop")?.addEventListener("click", loadSampleDemo);

  el.querySelectorAll("[data-open-simple]").forEach((b) =>
    b.addEventListener("click", () => {
      const k = b.dataset.openSimple;
      if (k === "extracurriculars") {
        if (state.doc.extracurriculars.length === 0) addNewEntry("extracurriculars");
        else { state.focusedView = { kind: "entry", section: "extracurriculars", index: 0 }; renderContentPanel(); }
        return;
      }
      state.focusedView = { kind: k };
      renderContentPanel();
    })
  );
  el.querySelectorAll("[data-open-entry]").forEach((r) =>
    r.addEventListener("click", () => {
      const [section, idx] = r.dataset.openEntry.split(":");
      state.focusedView = { kind: "entry", section, index: Number(idx) };
      renderContentPanel();
    })
  );
  el.querySelectorAll("[data-add-entry]").forEach((b) =>
    b.addEventListener("click", () => addNewEntry(b.dataset.addEntry))
  );
}

function addNewEntry(sec) {
  const newE = {
    id: uid(sec.slice(0, 3)),
    title: "",
    subtitle: "",
    tag: "",
    date: "",
    link: "",
    link_icon: "github",
    banner_note: "",
    importance: "high",
    enabled_profiles: Object.keys(state.doc.profiles),
    bullets: [{ id: uid("b"), bucket: "Impact", text: "", enabled_profiles: Object.keys(state.doc.profiles) }],
  };
  state.doc[sec].push(newE);
  state.focusedView = { kind: "entry", section: sec, index: state.doc[sec].length - 1 };
  renderContentPanel();
}

function renderFocusedEditor(el, view) {
  const backHtml = `
    <div class="back-bar">
      <button class="btn btn-sm btn-ghost" id="btnBackOverview">← Back to sections</button>
    </div>`;

  if (view.kind === "header") {
    const h = state.doc.header;
    const rc = checkRoll(h.roll_hint);
    const pc = checkPhone(h.phone);
    const emObj = h.links_row1.find((l) => l.icon === "email") || h.links_row1[0];
    const ec = checkEmail(emObj?.label || "");
    el.innerHTML = `${backHtml}
      <div class="card">
        <div class="card-title-row"><div class="card-title">Personal Details</div></div>
        <div class="form-stack">
          <div class="form-field">
            <label>Full Name</label>
            <input type="text" data-h="name" value="${esc(h.name)}" placeholder="e.g., Priya Verma" />
          </div>
          <div class="form-grid-2">
            <div class="form-field">
              <label>IITK Roll Number <span class="opt">(checked)</span></label>
              <input type="text" class="${rc.inp || ""}" id="inpRoll" data-h="roll_hint" value="${esc(h.roll_hint)}" placeholder="e.g., 240123" />
              <span class="field-msg ${rc.cls}" id="msgRoll">${esc(rc.msg)}</span>
            </div>
            <div class="form-field">
              <label>Mobile <span class="opt">(optional)</span></label>
              <input type="text" class="${pc.inp || ""}" id="inpPhone" data-h="phone" value="${esc(h.phone)}" placeholder="+91 9876543210" />
              <span class="field-msg ${pc.cls}" id="msgPhone">${esc(pc.msg)}</span>
            </div>
          </div>
          <div class="form-field">
            <label>Header Subtitle</label>
            <input type="text" data-h="subtitle" value="${esc(h.subtitle)}" placeholder="Pre-Final Year Undergraduate | Indian Institute of Technology Kanpur" />
          </div>
          <div class="form-field">
            <label>Degree & Department</label>
            <input type="text" data-h="department" value="${esc(h.department)}" placeholder="e.g., B.Tech. in Electrical Engineering" />
          </div>
        </div>
      </div>

      <div class="card">
        <div class="card-title-row"><div class="card-title">Contact & Profile Links</div></div>
        <div class="form-stack">
          ${[...h.links_row1.map((l, i) => ({ r: 1, i, l })), ...h.links_row2.map((l, i) => ({ r: 2, i, l }))]
            .map(({ r, i, l }) => {
              const isEmail = l.icon === "email";
              const msg = isEmail ? `<span class="field-msg ${ec.cls}" id="msgEmail">${esc(ec.msg)}</span>` : "";
              const ph = isEmail ? "username@iitk.ac.in" : l.icon === "linkedin" ? "linkedin.com/in/handle" : l.icon === "github" ? "github.com/username" : "Handle / rating";
              return `
                <div class="form-field">
                  <label>${esc(l.icon.toUpperCase())}</label>
                  <div class="form-grid-2">
                    <input type="text" data-lnk="${r}:${i}:label" value="${esc(l.label)}" placeholder="${ph}" class="${isEmail ? (ec.inp || "") : ""}" />
                    <input type="text" data-lnk="${r}:${i}:url" value="${esc(l.url)}" placeholder="${isEmail ? "mailto:username@iitk.ac.in" : "https://..."}" />
                  </div>
                  ${msg}
                </div>`;
            })
            .join("")}
        </div>
      </div>`;

    bindBack();
    el.querySelectorAll("[data-h]").forEach((inp) => {
      inp.addEventListener("input", () => {
        h[inp.dataset.h] = inp.value;
        if (inp.dataset.h === "roll_hint") applyFieldCheck(inp, "msgRoll", checkRoll(inp.value));
        if (inp.dataset.h === "phone") applyFieldCheck(inp, "msgPhone", checkPhone(inp.value));
        scheduleCompile();
      });
    });
    el.querySelectorAll("[data-lnk]").forEach((inp) => {
      inp.addEventListener("input", () => {
        const [row, idx, f] = inp.dataset.lnk.split(":");
        const arr = row === "1" ? h.links_row1 : h.links_row2;
        arr[Number(idx)][f] = inp.value;
        if (arr[Number(idx)].icon === "email" && f === "label") {
          if (inp.value.includes("@") && !arr[Number(idx)].url) arr[Number(idx)].url = `mailto:${inp.value.trim()}`;
          applyFieldCheck(inp, "msgEmail", checkEmail(inp.value));
        }
        scheduleCompile();
      });
    });
    return;
  }

  if (view.kind === "academics") {
    el.innerHTML = `${backHtml}
      <div class="card">
        <div class="card-title-row">
          <div class="card-title">Academic Qualifications</div>
          <button class="btn btn-xs btn-soft" id="btnAddEdu">+ Add Row</button>
        </div>
        <div class="form-stack">
          ${state.doc.education
            .map((row, i) => {
              const sc = checkScore(row.score);
              return `
                <div class="bullet-card">
                  <div class="bullet-card-head">
                    <strong>Row ${i + 1}</strong>
                    <button class="btn btn-xs btn-danger-soft" data-del-edu="${i}">Remove</button>
                  </div>
                  <div class="form-grid-2">
                    <div class="form-field"><label>Year</label><input type="text" data-edu="${i}:year" value="${esc(row.year)}" placeholder="2024 - Present"/></div>
                    <div class="form-field"><label>CPI / %</label><input type="text" class="${sc.inp || ""}" data-edu="${i}:score" value="${esc(row.score)}" placeholder="8.6 / 10.0"/><span class="field-msg ${sc.cls}" id="msgEdu${i}">${esc(sc.msg)}</span></div>
                  </div>
                  <div class="form-field"><label>Degree / Certificate</label><input type="text" data-edu="${i}:degree" value="${esc(row.degree)}" placeholder="B.Tech. in ... / Class XII (CBSE)"/></div>
                  <div class="form-field"><label>Institute</label><input type="text" data-edu="${i}:institute" value="${esc(row.institute)}" placeholder="Indian Institute of Technology Kanpur"/></div>
                </div>`;
            })
            .join("") || `<div class="empty-hint">Add your IIT Kanpur degree, Class XII, and Class X rows.</div>`}
        </div>
      </div>`;
    bindBack();
    document.getElementById("btnAddEdu").addEventListener("click", () => {
      const defaults = [
        { year: "2024 - Present", degree: "", institute: "Indian Institute of Technology Kanpur", score: "" },
        { year: "2024", degree: "Class XII (CBSE)", institute: "", score: "" },
        { year: "2022", degree: "Class X (ICSE)", institute: "", score: "" },
      ];
      const next = defaults[state.doc.education.length] || { year: "", degree: "", institute: "", score: "" };
      state.doc.education.push({ id: uid("edu"), ...next, enabled_profiles: Object.keys(state.doc.profiles) });
      renderContentPanel();
    });
    el.querySelectorAll("[data-del-edu]").forEach((b) =>
      b.addEventListener("click", () => { state.doc.education.splice(Number(b.dataset.delEdu), 1); renderContentPanel(); scheduleCompile(300); })
    );
    el.querySelectorAll("[data-edu]").forEach((inp) =>
      inp.addEventListener("input", () => {
        const [i, f] = inp.dataset.edu.split(":");
        state.doc.education[Number(i)][f] = inp.value;
        if (f === "score") applyFieldCheck(inp, `msgEdu${i}`, checkScore(inp.value));
        scheduleCompile();
      })
    );
    return;
  }

  if (view.kind === "achievements") {
    el.innerHTML = `${backHtml}
      <div class="card">
        <div class="card-title-row">
          <div class="card-title">Achievements</div>
          <button class="btn btn-xs btn-soft" id="btnAddAch">+ Add</button>
        </div>
        <div class="form-stack">
          ${state.doc.achievements
            .map(
              (a, i) => `
              <div class="bullet-card">
                <div class="bullet-card-head">
                  <label class="chk-inline"><input type="checkbox" data-atog="${i}" ${isEnabled(a.enabled_profiles) ? "checked" : ""}/>Include in ${esc(activeProfile().name)}</label>
                  <div style="display:flex;gap:5px;">
                    <input type="text" style="width:78px;padding:3px 6px;font-size:11px" data-adate="${i}" value="${esc(a.date)}" placeholder="Jun '24"/>
                    <button class="btn btn-xs btn-soft" data-coach-ach="${i}">Coach</button>
                    <button class="btn btn-xs btn-danger-soft" data-del-ach="${i}">×</button>
                  </div>
                </div>
                <textarea rows="2" data-atext="${i}" placeholder="e.g., Secured **All India Rank [X]** in **JEE Advanced** among 1.8L+ candidates.">${esc(a.text)}</textarea>
              </div>`
            )
            .join("") || `<div class="empty-hint">Add JEE rank, olympiads, hackathons, or scholarships.</div>`}
        </div>
      </div>`;
    bindBack();
    document.getElementById("btnAddAch").addEventListener("click", () => {
      state.doc.achievements.push({ id: uid("ach"), text: "", date: "", enabled_profiles: Object.keys(state.doc.profiles) });
      renderContentPanel();
    });
    el.querySelectorAll("[data-atog]").forEach((cb) =>
      cb.addEventListener("change", () => {
        const a = state.doc.achievements[Number(cb.dataset.atog)];
        a.enabled_profiles = toggleInProfile(a.enabled_profiles, cb.checked);
        compileNow();
      })
    );
    el.querySelectorAll("[data-adate]").forEach((inp) =>
      inp.addEventListener("input", () => { state.doc.achievements[Number(inp.dataset.adate)].date = inp.value; scheduleCompile(); })
    );
    el.querySelectorAll("[data-atext]").forEach((ta) =>
      ta.addEventListener("input", () => { state.doc.achievements[Number(ta.dataset.atext)].text = ta.value; scheduleCompile(); })
    );
    el.querySelectorAll("[data-del-ach]").forEach((b) =>
      b.addEventListener("click", () => { state.doc.achievements.splice(Number(b.dataset.delAch), 1); renderContentPanel(); scheduleCompile(300); })
    );
    el.querySelectorAll("[data-coach-ach]").forEach((b) =>
      b.addEventListener("click", () => openCoach("achievements", -1, Number(b.dataset.coachAch)))
    );
    return;
  }

  if (view.kind === "skills") {
    el.innerHTML = `${backHtml}
      <div class="card">
        <div class="card-title-row">
          <div class="card-title">Technical Skills</div>
          <button class="btn btn-xs btn-soft" id="btnAddSk">+ Group</button>
        </div>
        <div class="form-stack">
          ${state.doc.skills
            .map(
              (s, i) => `
              <div class="bullet-card">
                <div class="bullet-card-head">
                  <input type="text" style="width:160px;font-weight:600" data-sk="${i}:category" value="${esc(s.category)}" placeholder="Languages / Tools"/>
                  <button class="btn btn-xs btn-danger-soft" data-del-sk="${i}">×</button>
                </div>
                <input type="text" data-sk="${i}:values" value="${esc(s.values)}" placeholder="C++, Python, Go, SQL, Docker, Git"/>
              </div>`
            )
            .join("") || `<div class="empty-hint">Add skill groups (e.g., Languages, Libraries & Tools).</div>`}
        </div>
      </div>`;
    bindBack();
    document.getElementById("btnAddSk").addEventListener("click", () => {
      state.doc.skills.push({ id: uid("sk"), category: state.doc.skills.length === 0 ? "Languages" : "Libraries & Tools", values: "", enabled_profiles: Object.keys(state.doc.profiles) });
      renderContentPanel();
    });
    el.querySelectorAll("[data-sk]").forEach((inp) =>
      inp.addEventListener("input", () => { const [i, f] = inp.dataset.sk.split(":"); state.doc.skills[Number(i)][f] = inp.value; scheduleCompile(); })
    );
    el.querySelectorAll("[data-del-sk]").forEach((b) =>
      b.addEventListener("click", () => { state.doc.skills.splice(Number(b.dataset.delSk), 1); renderContentPanel(); scheduleCompile(300); })
    );
    return;
  }

  if (view.kind === "courses") {
    el.innerHTML = `${backHtml}
      <div class="card">
        <div class="card-title-row">
          <div class="card-title">Relevant Courses</div>
          <button class="btn btn-xs btn-soft" id="btnAddC">+ Add</button>
        </div>
        <div class="form-stack">
          ${state.doc.courses
            .map(
              (c, i) => `
              <div style="display:flex;align-items:center;gap:6px;">
                <input type="checkbox" data-ctog="${i}" ${isEnabled(c.enabled_profiles) ? "checked" : ""} style="width:15px;height:15px;accent-color:var(--primary)"/>
                <input type="text" data-cname="${i}" value="${esc(c.name)}" placeholder="e.g., Data Structures & Algorithms"/>
                <button class="btn btn-xs btn-danger-soft" data-del-c="${i}">×</button>
              </div>`
            )
            .join("") || `<div class="empty-hint">Add your strongest relevant courses (4 fit cleanly per row).</div>`}
        </div>
      </div>`;
    bindBack();
    document.getElementById("btnAddC").addEventListener("click", () => {
      state.doc.courses.push({ id: uid("c"), name: "", enabled_profiles: Object.keys(state.doc.profiles) });
      renderContentPanel();
    });
    el.querySelectorAll("[data-ctog]").forEach((cb) =>
      cb.addEventListener("change", () => { const c = state.doc.courses[Number(cb.dataset.ctog)]; c.enabled_profiles = toggleInProfile(c.enabled_profiles, cb.checked); compileNow(); })
    );
    el.querySelectorAll("[data-cname]").forEach((inp) =>
      inp.addEventListener("input", () => { state.doc.courses[Number(inp.dataset.cname)].name = inp.value; scheduleCompile(); })
    );
    el.querySelectorAll("[data-del-c]").forEach((b) =>
      b.addEventListener("click", () => { state.doc.courses.splice(Number(b.dataset.delC), 1); renderContentPanel(); scheduleCompile(300); })
    );
    return;
  }

  // Focused Entry Editor (Experience, Projects, Competitions, PoRs, Extra-curriculars)
  const { section, index } = view;
  const entry = state.doc[section][index];
  if (!entry) { state.focusedView = null; renderContentPanel(); return; }
  const dc = checkDateRange(entry.date);
  const bRec = (state.compileResult?.space_budget?.entries || []).find((x) => x.entry_id === entry.id);

  el.innerHTML = `${backHtml}
    <div class="card">
      <div class="card-title-row">
        <label class="chk-inline"><input type="checkbox" id="chkEntryActive" ${isEnabled(entry.enabled_profiles) ? "checked" : ""}/>Show in ${esc(activeProfile().name)}</label>
        <button class="btn btn-xs btn-danger-soft" id="btnDelEntry">Delete Entry</button>
      </div>
      <div class="form-stack">
        <div class="form-field"><label>Title / Role</label><input type="text" data-ef="title" value="${esc(entry.title)}" placeholder="e.g., Software Engineering Intern / Project Name"/></div>
        <div class="form-field"><label>Organization / Prof / Tech Stack</label><input type="text" data-ef="subtitle" value="${esc(entry.subtitle)}" placeholder="e.g., C++, Lock-Free Queues | Self Project"/></div>
        <div class="form-grid-2">
          <div class="form-field">
            <label>Date Range</label>
            <input type="text" class="${dc.inp || ""}" data-ef="date" value="${esc(entry.date)}" placeholder="May'26 - Jul'26"/>
            <span class="field-msg ${dc.cls}" id="msgEntryDate">${esc(dc.msg)}</span>
          </div>
          <div class="form-field"><label>Tag <span class="opt">(optional)</span></label><input type="text" data-ef="tag" value="${esc(entry.tag)}" placeholder="Intern / Term Paper"/></div>
        </div>
        <div class="form-field"><label>GitHub / Link <span class="opt">(optional)</span></label><input type="text" data-ef="link" value="${esc(entry.link)}" placeholder="https://github.com/username/repo"/></div>
        <div class="form-field">
          <div class="label-row">
            <label>Relative Importance <span class="opt">(drives space budget)</span></label>
            <div class="imp-group">
              ${["high", "medium", "low"].map((lv) => `<button class="imp-btn ${lv} ${entry.importance === lv ? "active" : ""}" data-imp="${lv}">${lv[0].toUpperCase() + lv.slice(1)}</button>`).join("")}
            </div>
          </div>
          ${bRec ? `<span class="field-msg ok">Space plan: ${bRec.recommended_lines_per_bullet} line(s)/bullet · Target ${esc(bRec.target_words_per_bullet)}</span>` : ""}
        </div>
      </div>
    </div>

    <div class="card">
      <div class="card-title-row">
        <div class="card-title">Bullet Points <span class="card-count">${entry.bullets.length}</span></div>
        <button class="btn btn-xs btn-soft" id="btnAddBullet">+ Bullet</button>
      </div>
      <div class="form-stack">
        ${entry.bullets
          .map(
            (b, bi) => `
            <div class="bullet-card ${isEnabled(b.enabled_profiles) ? "" : "dimmed"}">
              <div class="bullet-card-head">
                <div style="display:flex;align-items:center;gap:6px;">
                  <input type="checkbox" data-btog="${bi}" ${isEnabled(b.enabled_profiles) ? "checked" : ""} style="width:14px;height:14px;accent-color:var(--primary)"/>
                  <input type="text" class="bucket-inp" data-bbucket="${bi}" value="${esc(b.bucket)}" placeholder="Bucket"/>
                </div>
                <div style="display:flex;align-items:center;gap:5px;">
                  <span data-badges-for="${esc(b.id)}">${getBulletBadges(b.id)}</span>
                  <button class="btn btn-xs btn-soft" data-coach="${bi}">Coach</button>
                  <button class="btn btn-xs btn-danger-soft" data-del-b="${bi}">×</button>
                </div>
              </div>
              <textarea rows="3" data-btext="${bi}" placeholder="Start with strong verb + **method/tech** + **quantified impact**">${esc(b.text)}</textarea>
              <div data-hint-for="${esc(b.id)}">${getBulletTip(b.id)}</div>
            </div>`
          )
          .join("")}
      </div>
    </div>`;

  bindBack();
  document.getElementById("chkEntryActive").addEventListener("change", (e) => {
    entry.enabled_profiles = toggleInProfile(entry.enabled_profiles, e.target.checked);
    compileNow();
  });
  document.getElementById("btnDelEntry").addEventListener("click", () => {
    state.doc[section].splice(index, 1);
    state.focusedView = null;
    renderContentPanel();
    scheduleCompile(300);
  });
  el.querySelectorAll("[data-ef]").forEach((inp) =>
    inp.addEventListener("input", () => {
      entry[inp.dataset.ef] = inp.value;
      if (inp.dataset.ef === "date") applyFieldCheck(inp, "msgEntryDate", checkDateRange(inp.value));
      scheduleCompile();
    })
  );
  el.querySelectorAll("[data-imp]").forEach((b) =>
    b.addEventListener("click", () => {
      entry.importance = b.dataset.imp;
      renderContentPanel();
      compileNow();
    })
  );
  document.getElementById("btnAddBullet").addEventListener("click", () => {
    entry.bullets.push({ id: uid("b"), bucket: "Impact", text: "", enabled_profiles: Object.keys(state.doc.profiles) });
    renderContentPanel();
  });
  el.querySelectorAll("[data-btog]").forEach((cb) =>
    cb.addEventListener("change", () => {
      const b = entry.bullets[Number(cb.dataset.btog)];
      b.enabled_profiles = toggleInProfile(b.enabled_profiles, cb.checked);
      compileNow();
    })
  );
  el.querySelectorAll("[data-bbucket]").forEach((inp) =>
    inp.addEventListener("input", () => { entry.bullets[Number(inp.dataset.bbucket)].bucket = inp.value; scheduleCompile(); })
  );
  el.querySelectorAll("[data-btext]").forEach((ta) =>
    ta.addEventListener("input", () => { entry.bullets[Number(ta.dataset.btext)].text = ta.value; scheduleCompile(); })
  );
  el.querySelectorAll("[data-del-b]").forEach((b) =>
    b.addEventListener("click", () => { entry.bullets.splice(Number(b.dataset.delB), 1); renderContentPanel(); scheduleCompile(300); })
  );
  el.querySelectorAll("[data-coach]").forEach((b) =>
    b.addEventListener("click", () => openCoach(section, index, Number(b.dataset.coach)))
  );
}

function bindBack() {
  document.getElementById("btnBackOverview")?.addEventListener("click", () => {
    state.focusedView = null;
    renderContentPanel();
  });
}

function applyFieldCheck(inp, msgId, res) {
  inp.classList.remove("valid", "invalid");
  if (res.inp) inp.classList.add(res.inp);
  const el = document.getElementById(msgId);
  if (el) {
    el.className = `field-msg ${res.cls}`;
    el.textContent = res.msg;
  }
}

function getBulletBadges(tid) {
  const f = state.compileResult?.analysis?.by_target_id?.[tid];
  const a = state.compileResult?.audit?.by_target_id?.[tid];
  const out = [];
  if (f) {
    // Only highlight true orphans/short tails; never praise a weak bullet purely for reaching the margin!
    const isWeakDepth = a && a.score < 65;
    const cls = f.status === "orphan" ? "badge-red" : f.status === "warn" ? "badge-amber" : isWeakDepth ? "badge-slate" : "badge-green";
    const lbl = f.status === "orphan" ? `Orphan ${f.fill_pct.toFixed(0)}%` : f.status === "warn" ? `Tail ${f.fill_pct.toFixed(0)}%` : `${f.line_count}L OK`;
    out.push(`<span class="badge ${cls}">${lbl}</span>`);
  }
  if (a) {
    const cls = a.score >= 82 ? "badge-green" : a.score >= 62 ? "badge-amber" : "badge-red";
    out.push(`<span class="badge ${cls}">Depth ${a.score}</span>`);
  }
  return out.join("");
}

function getBulletTip(tid) {
  const f = state.compileResult?.analysis?.by_target_id?.[tid];
  if (!f) return "";
  const cls = f.status === "crisp" ? "ok" : f.status === "warn" ? "warn" : "err";
  return `<div class="line-tip ${cls}">${esc(f.action_hint)}</div>`;
}

function refreshFocusedBadges() {
  document.querySelectorAll("[data-badges-for]").forEach((el) => (el.innerHTML = getBulletBadges(el.dataset.badgesFor)));
  document.querySelectorAll("[data-hint-for]").forEach((el) => (el.innerHTML = getBulletTip(el.dataset.hintFor)));
}

/* ==================== DESIGN PANEL (Mini SVG Thumbnails!) ==================== */
function miniThumb(kind) {
  if (kind === "classic") {
    return `<div class="tpl-thumb">
      <div style="height:6px;width:55%;background:#334155;border-radius:1px"></div>
      <div style="height:2px;background:#94a3b8"></div>
      <div style="height:5px;background:#e2e8f0;margin-top:2px"></div>
      <div style="height:8px;border:1px solid #cbd5e1"></div>
      <div style="height:5px;background:#e2e8f0;margin-top:2px"></div>
      <div style="height:2px;width:95%;background:#94a3b8"></div>
      <div style="height:2px;width:88%;background:#94a3b8"></div>
      <div style="height:5px;background:#e2e8f0;margin-top:2px"></div>
      <div style="height:2px;width:92%;background:#94a3b8"></div>
    </div>`;
  }
  if (kind === "consult") {
    return `<div class="tpl-thumb">
      <div style="height:6px;width:55%;background:#334155;border-radius:1px"></div>
      <div style="height:2px;background:#94a3b8"></div>
      <div style="height:5px;background:#e2e8f0;margin-top:2px"></div>
      <div style="display:grid;grid-template-columns:28% 1fr;gap:2px;flex:1;margin-top:2px">
        <div style="background:#cbd5e1"></div><div style="border:1px solid #cbd5e1"></div>
        <div style="background:#cbd5e1"></div><div style="border:1px solid #cbd5e1"></div>
        <div style="background:#cbd5e1"></div><div style="border:1px solid #cbd5e1"></div>
      </div>
    </div>`;
  }
  return `<div class="tpl-thumb">
    <div style="height:6px;width:55%;background:#334155;border-radius:1px"></div>
    <div style="height:5px;background:#e2e8f0;margin-top:2px"></div>
    <div style="display:grid;grid-template-columns:28% 1fr;gap:2px;height:18px"><div style="background:#cbd5e1"></div><div style="border:1px solid #cbd5e1"></div></div>
    <div style="height:5px;background:#e2e8f0;margin-top:2px"></div>
    <div style="height:2px;width:94%;background:#94a3b8"></div>
    <div style="height:2px;width:85%;background:#94a3b8"></div>
  </div>`;
}

function renderDesignPanel() {
  const prof = activeProfile();
  const L = prof.layout;
  const el = document.getElementById("panelDesign");
  el.innerHTML = `
    <div class="panel-heading"><div><h2>Design</h2><p>Authentic IITK layouts for <strong>${esc(prof.name)}</strong></p></div></div>

    <div class="card">
      <div class="card-title-row"><div class="card-title">Template Archetype</div></div>
      <div class="tpl-grid">
        ${[["classic", "Classic Tech", "SDE / Quant"], ["consult", "Consult Grid", "Shaded left col"], ["hybrid", "Hybrid IITK", "Best of both"]]
          .map(([id, name, sub]) => `<div class="tpl-card ${L.style === id ? "active" : ""}" data-style="${id}">${miniThumb(id)}<strong>${name}</strong><span>${sub}</span></div>`)
          .join("")}
      </div>
    </div>

    <div class="card">
      <div class="card-title-row"><div class="card-title">Accent Theme</div></div>
      <div class="swatch-grid">
        ${THEME_META.map((t) => `<button class="swatch-pill ${L.theme === t.id ? "active" : ""}" data-theme="${t.id}"><span class="swatch-circle" style="background:${t.swatch}"></span>${t.name}</button>`).join("")}
      </div>
    </div>

    <div class="card">
      <div class="card-title-row">
        <div class="card-title">Spacing & Density</div>
        <div style="display:flex;gap:4px;">
          ${[["ultra_tight", "Tight"], ["iitk_standard", "Standard"], ["balanced", "Roomy"]].map(([id, l]) => `<button class="btn btn-xs ${L.density === id ? "btn-primary" : "btn-ghost"}" data-density="${id}">${l}</button>`).join("")}
        </div>
      </div>
      <div class="slider-grid">
        ${slider("font_size_pt", "Font Size", L.font_size_pt, 8.0, 10.4, 0.1, "pt")}
        ${slider("margin_in", "Margins", L.margin_in, 0.14, 0.40, 0.005, "in")}
        ${slider("section_gap_pt", "Section Gap", L.section_gap_pt, 1.0, 10.0, 0.2, "pt")}
        ${slider("entry_gap_pt", "Entry Gap", L.entry_gap_pt, 0.5, 8.0, 0.2, "pt")}
        ${slider("line_stretch", "Line Height", L.line_stretch, 0.92, 1.20, 0.01, "x")}
        ${slider("bullet_gap_pt", "Bullet Gap", L.bullet_gap_pt, 0.0, 3.5, 0.1, "pt")}
        ${slider("course_columns", "Course Cols", L.course_columns, 3, 5, 1, "")}
        ${slider("bucket_col_cm", "Bucket Width", L.bucket_col_cm, 1.4, 2.8, 0.05, "cm")}
      </div>
    </div>

    <div class="card">
      <div class="card-title-row"><div class="card-title">Section Order & Visibility</div></div>
      ${L.section_order
        .map((sec, idx) => {
          const hid = prof.hidden_sections.includes(sec);
          return `<div class="order-item">
            <label class="chk-inline"><input type="checkbox" data-secvis="${sec}" ${!hid ? "checked" : ""}/>${esc(SECTION_LABELS[sec] || sec)}</label>
            <div style="display:flex;gap:3px;">
              <button class="btn btn-xs btn-ghost" data-up="${idx}" ${idx === 0 ? "disabled" : ""}>↑</button>
              <button class="btn btn-xs btn-ghost" data-dn="${idx}" ${idx === L.section_order.length - 1 ? "disabled" : ""}>↓</button>
            </div>
          </div>`;
        })
        .join("")}
    </div>`;

  el.querySelectorAll("[data-style]").forEach((c) => c.addEventListener("click", () => { L.style = c.dataset.style; renderDesignPanel(); compileNow(); }));
  el.querySelectorAll("[data-theme]").forEach((c) => c.addEventListener("click", () => { L.theme = c.dataset.theme; renderDesignPanel(); compileNow(); }));
  el.querySelectorAll("[data-density]").forEach((b) => b.addEventListener("click", () => { L.density = b.dataset.density; Object.assign(L, DENSITY_PRESETS[b.dataset.density]); renderDesignPanel(); compileNow(); }));
  el.querySelectorAll("[data-slider]").forEach((r) =>
    r.addEventListener("input", () => {
      L[r.dataset.slider] = Number(r.value);
      el.querySelector(`[data-sv="${r.dataset.slider}"]`).textContent = r.value + r.dataset.unit;
      scheduleCompile(450);
    })
  );
  el.querySelectorAll("[data-secvis]").forEach((cb) =>
    cb.addEventListener("change", () => {
      const s = new Set(prof.hidden_sections);
      if (cb.checked) s.delete(cb.dataset.secvis); else s.add(cb.dataset.secvis);
      prof.hidden_sections = Array.from(s);
      compileNow();
    })
  );
  el.querySelectorAll("[data-up]").forEach((b) =>
    b.addEventListener("click", () => { const i = Number(b.dataset.up); [L.section_order[i - 1], L.section_order[i]] = [L.section_order[i], L.section_order[i - 1]]; renderDesignPanel(); compileNow(); })
  );
  el.querySelectorAll("[data-dn]").forEach((b) =>
    b.addEventListener("click", () => { const i = Number(b.dataset.dn); [L.section_order[i + 1], L.section_order[i]] = [L.section_order[i], L.section_order[i + 1]]; renderDesignPanel(); compileNow(); })
  );
}

const slider = (k, lbl, v, min, max, step, unit) =>
  `<div class="slider-row"><label><span>${lbl}</span><strong data-sv="${k}">${v}${unit}</strong></label><input type="range" data-slider="${k}" data-unit="${unit}" min="${min}" max="${max}" step="${step}" value="${v}"/></div>`;

/* ==================== AUDIT PANEL (Resume Worded Style!) ==================== */
function renderAuditPanel() {
  const el = document.getElementById("panelAudit");
  const audit = state.compileResult?.audit;
  if (!audit || isDocEmpty()) {
    el.innerHTML = `<div class="panel-heading"><div><h2>Audit Scorecard</h2><p>Resume Worded–style critique for your IITK resume</p></div></div>
      <div class="card"><div class="empty-hint">Add at least one experience or project bullet to unlock your live score, line-fill X-Ray audit, and keyword match.</div></div>`;
    return;
  }
  const p = audit.pillars;
  const sc = audit.overall_score;
  const col = sc >= 82 ? "#059669" : sc >= 62 ? "#d97706" : "#e11d48";
  const bar = (n, v) => `<div class="pillar"><span class="pillar-name">${n}</span><div class="pillar-track"><div class="pillar-bar" style="width:${v}%;background:${v >= 82 ? "#059669" : v >= 62 ? "#d97706" : "#e11d48"}"></div></div><span class="pillar-num">${v}</span></div>`;

  const filtered = audit.priorities.filter((pr) =>
    state.auditFilter === "all" ? true : state.auditFilter === "line_fill" ? pr.kind === "line_fill" || pr.kind === "overflow" : pr.kind === "depth"
  );

  el.innerHTML = `
    <div class="panel-heading"><div><h2>Audit Scorecard</h2><p>Track: <strong>${esc(activeProfile().track.toUpperCase())}</strong> · ${audit.metrics_coverage_pct}% quantified</p></div></div>

    <div class="score-hero">
      <div class="ring-lg-wrap">
        <svg class="ring-lg" viewBox="0 0 36 36">
          <path class="ring-bg" d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831"/>
          <path class="ring-fg" style="stroke:${col}" stroke-dasharray="${sc}, 100" d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831"/>
        </svg>
        <div class="ring-lg-center"><strong style="color:${col}">${sc}</strong><span>/ 100</span></div>
      </div>
      <div>
        ${bar("Depth & Impact", p.depth)}
        ${bar("Orphan Hygiene", p.line_fill)}
        ${bar("Page Balance", p.page_balance)}
        ${bar("Track Fit", p.track_fit)}
        ${bar("Hygiene", p.hygiene)}
      </div>
    </div>

    <div class="filter-pills">
      ${[["all", `All (${audit.priorities.length})`], ["line_fill", "Orphans & Page"], ["depth", "Bullet Depth"]]
        .map(([k, l]) => `<button class="filter-pill ${state.auditFilter === k ? "active" : ""}" data-af="${k}">${l}</button>`)
        .join("")}
    </div>

    ${filtered.length === 0
      ? `<div class="card" style="color:var(--green);font-weight:600;text-align:center;">No issues in this category — crisp work!</div>`
      : filtered
          .map(
            (pr) => `
        <div class="issue-card ${pr.severity}" data-jump="${esc(pr.target_id || "")}">
          <div class="issue-card-top"><strong>${esc(pr.title)}</strong>${pr.target_id ? `<span class="badge badge-indigo">Fix</span>` : ""}</div>
          <p>${esc(pr.detail)}</p>
        </div>`
          )
          .join("")}

    <div class="card" style="margin-top:12px;">
      <div class="card-title-row"><div class="card-title">Track Keywords (${esc(activeProfile().track.toUpperCase())})</div></div>
      <div class="kw-cloud" style="margin-bottom:8px;">${audit.matched_keywords.map((k) => `<span class="kw-pill kw-hit">✓ ${esc(k)}</span>`).join("") || `<span class="opt">No track signals yet</span>`}</div>
      <div class="kw-cloud">${audit.missing_keywords.map((k) => `<span class="kw-pill kw-miss">+ ${esc(k)}</span>`).join("")}</div>
    </div>`;

  el.querySelectorAll("[data-af]").forEach((b) => b.addEventListener("click", () => { state.auditFilter = b.dataset.af; renderAuditPanel(); }));
  el.querySelectorAll("[data-jump]").forEach((c) => c.addEventListener("click", () => { if (c.dataset.jump) jumpToCoach(c.dataset.jump); }));
}

function jumpToCoach(tid) {
  const ai = state.doc.achievements.findIndex((a) => a.id === tid);
  if (ai !== -1) return openCoach("achievements", -1, ai);
  for (const sec of ["experience", "projects", "competitions", "pors", "extracurriculars"]) {
    const arr = state.doc[sec];
    for (let ei = 0; ei < arr.length; ei++) {
      const bi = arr[ei].bullets.findIndex((b) => b.id === tid);
      if (bi !== -1) return openCoach(sec, ei, bi);
    }
  }
}

/* ==================== SPACE BUDGET PANEL ==================== */
function renderBudgetPanel() {
  const el = document.getElementById("panelBudget");
  const sb = state.compileResult?.space_budget;
  if (!sb) {
    el.innerHTML = `<div class="card"><div class="empty-hint">Compile once to compute your priority-weighted space budget.</div></div>`;
    return;
  }
  const pct = Math.min(100, Math.round((sb.used_lines / Math.max(1, sb.page_capacity_lines)) * 100));
  const fillCol = sb.overflow ? "var(--red)" : pct >= 86 ? "var(--green)" : "var(--amber)";

  el.innerHTML = `
    <div class="panel-heading"><div><h2>Space Budget</h2><p>Priority-aware line allocation for 1 crisp page</p></div></div>

    <div class="card">
      <div class="card-title-row">
        <div class="card-title">Page 1 Line Capacity</div>
        <span class="badge ${sb.overflow ? "badge-red" : pct >= 86 ? "badge-green" : "badge-amber"}">${sb.used_lines} / ${sb.page_capacity_lines} lines</span>
      </div>
      <div class="budget-meter"><div class="budget-fill" style="width:${pct}%;background:${fillCol}"></div></div>
      <p style="margin:6px 0 10px;font-size:12px;color:var(--text-secondary);">${esc(sb.summary)} (~${sb.words_per_full_line} words fill 1 full line.)</p>
      <button class="btn btn-sm btn-soft" id="btnBudgetAutofit">Run Auto-Fit 1p</button>
    </div>

    <div class="card">
      <div class="card-title-row"><div class="card-title">Entry Allocation Plan</div></div>
      ${sb.entries.length === 0
        ? `<div class="empty-hint">Add experience or project entries to plan lines by importance.</div>`
        : sb.entries
            .map(
              (it) => `
          <div class="bullet-card" style="margin-bottom:8px;">
            <div class="bullet-card-head">
              <strong>${esc(it.title)}</strong>
              <span class="badge ${it.importance === "high" ? "badge-indigo" : "badge-slate"}">${it.importance.toUpperCase()}</span>
            </div>
            <div style="display:flex;justify-content:space-between;font-size:11px;color:var(--text-secondary);">
              <span>Current: <strong>${it.current_lines}L</strong> · Recommended: <strong>${it.recommended_total_lines}L</strong></span>
              <span style="font-family:var(--mono);color:var(--primary);font-weight:600">${esc(it.target_words_per_bullet)}/bullet</span>
            </div>
            <div class="line-tip ${it.action.includes("Move") ? "err" : it.action.includes("Tighten") ? "warn" : "ok"}">${esc(it.guidance)}</div>
          </div>`
            )
            .join("")}
    </div>`;

  document.getElementById("btnBudgetAutofit")?.addEventListener("click", autofitNow);
}

/* ==================== CHECKS PANEL (IITK Format Validator!) ==================== */
function renderChecksPanel() {
  const el = document.getElementById("panelChecks");
  const val = state.compileResult?.validation;
  if (!val) {
    el.innerHTML = `<div class="card"><div class="empty-hint">Compiling IITK format checks…</div></div>`;
    return;
  }
  const sym = { pass: "✓", warn: "!", error: "×", info: "i" };
  el.innerHTML = `
    <div class="panel-heading"><div><h2>Format Checks</h2><p>IITK-specific roll no, email, CPI, URL & style checks</p></div></div>
    <div class="card" style="display:flex;gap:8px;flex-wrap:wrap;">
      <span class="badge badge-green">${val.passed} Passed</span>
      <span class="badge badge-amber">${val.warnings} Warnings</span>
      <span class="badge badge-red">${val.errors} Errors</span>
    </div>
    ${val.checks
      .map(
        (c) => `
      <div class="check-row">
        <div class="chk-icon ${c.status}">${sym[c.status] || "i"}</div>
        <div class="check-copy">
          <strong>${esc(c.label)} <span class="opt">· ${esc(c.category)}</span></strong>
          <span>${esc(c.message)}</span>
        </div>
      </div>`
      )
      .join("")}`;
}

/* ==================== SETTINGS PANEL ==================== */
function renderSettingsPanel() {
  const el = document.getElementById("panelSettings");
  el.innerHTML = `
    <div class="panel-heading"><div><h2>Settings & Data</h2><p>100% local privacy · Zero API cost required</p></div></div>

    <div class="card">
      <div class="card-title-row"><div class="card-title">Optional AI Rewrite (BYOK / Ollama)</div></div>
      <div class="form-stack">
        <div class="form-field">
          <label>Provider</label>
          <select id="aiProvider">
            <option value="gemini" ${state.aiPrefs.provider === "gemini" ? "selected" : ""}>Google AI Studio (Gemini — Free)</option>
            <option value="groq" ${state.aiPrefs.provider === "groq" ? "selected" : ""}>Groq (Llama 3.3 — Free)</option>
            <option value="ollama" ${state.aiPrefs.provider === "ollama" ? "selected" : ""}>Local Ollama (Offline)</option>
          </select>
        </div>
        <div class="form-field" id="aiKeyWrap"><label>API Key <span class="opt">(stays in browser only)</span></label><input type="password" id="aiApiKey" value="${esc(state.aiPrefs.api_key)}" placeholder="Paste free key"/></div>
        <div class="form-field" id="aiOllamaWrap"><label>Ollama URL</label><input type="url" id="aiOllamaUrl" value="${esc(state.aiPrefs.ollama_url)}"/></div>
        <div class="form-field"><label>Model Override <span class="opt">(optional)</span></label><input type="text" id="aiModel" value="${esc(state.aiPrefs.model)}" placeholder="Leave blank for default"/></div>
        <button class="btn btn-primary" id="btnSaveAi">Save Preferences</button>
      </div>
    </div>

    <div class="card">
      <div class="card-title-row"><div class="card-title">Resume Data</div></div>
      <p style="margin:0 0 10px;font-size:11.5px;color:var(--text-muted);line-height:1.45;">
        Unofficial student-built formatting pre-filter (use alongside senior review). Drafts live only in this browser — export a JSON backup regularly.
      </p>
      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        <button class="btn btn-secondary btn-sm" id="btnSetBackup">Backup JSON</button>
        <button class="btn btn-secondary btn-sm" id="btnSetImport">Import JSON</button>
        <button class="btn btn-soft btn-sm" id="btnSetSample">Load Sample Preview</button>
        <button class="btn btn-danger-soft btn-sm" id="btnSetClear">Start Blank</button>
      </div>
    </div>`;

  const sync = () => {
    const isOl = document.getElementById("aiProvider").value === "ollama";
    document.getElementById("aiKeyWrap").classList.toggle("hidden", isOl);
    document.getElementById("aiOllamaWrap").classList.toggle("hidden", !isOl);
  };
  sync();
  document.getElementById("aiProvider").addEventListener("change", sync);
  document.getElementById("btnSaveAi").addEventListener("click", () => {
    state.aiPrefs = {
      provider: document.getElementById("aiProvider").value,
      api_key: document.getElementById("aiApiKey").value.trim(),
      ollama_url: document.getElementById("aiOllamaUrl").value.trim(),
      model: document.getElementById("aiModel").value.trim(),
    };
    localStorage.setItem(AI_PREFS_KEY, JSON.stringify(state.aiPrefs));
    toast("AI preferences saved locally.", "success");
  });
  document.getElementById("btnSetBackup").addEventListener("click", exportJson);
  document.getElementById("btnSetImport").addEventListener("click", () => document.getElementById("jsonFileInput").click());
  document.getElementById("btnSetSample").addEventListener("click", loadSampleDemo);
  document.getElementById("btnSetClear").addEventListener("click", async () => {
    const resp = await fetch("/api/blank");
    state.doc = await resp.json();
    state.focusedView = null;
    persistLocal();
    renderAll();
    compileNow();
    toast("Cleared to a blank IITK draft.", "info");
  });
}

async function loadSampleDemo() {
  const resp = await fetch("/api/demo");
  state.doc = await resp.json();
  state.focusedView = null;
  persistLocal();
  renderAll();
  compileNow();
  toast("Loaded synthetic sample preview (click Start Blank in Settings anytime).", "success");
}

function openImportModal() {
  document.getElementById("importTextarea").value = "";
  document.getElementById("importModal").classList.remove("hidden");
}

function closeImportModal() {
  document.getElementById("importModal").classList.add("hidden");
}

async function runQuickImport() {
  const text = document.getElementById("importTextarea").value.trim();
  if (!text) return toast("Paste your resume text or upload a .tex file first.", "error");
  const btn = document.getElementById("btnRunImport");
  btn.disabled = true;
  btn.textContent = "Parsing…";
  try {
    const resp = await fetch("/api/import", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, is_latex: text.includes("\\begin{document}") || text.includes("\\item") }),
    });
    const data = await resp.json();
    if (!resp.ok || !data.ok) return toast(data.detail || "Could not parse resume text.", "error");
    state.doc = data.document;
    state.focusedView = null;
    closeImportModal();
    persistLocal();
    renderAll();
    compileNow();
    toast(`Imported ${data.summary.entries_imported} entries & ${data.summary.bullets_imported} bullets!`, "success");
  } catch (err) {
    toast(`Import error: ${err.message}`, "error");
  } finally {
    btn.disabled = false;
    btn.textContent = "Parse & Build Resume";
  }
}

/* ==================== COACH MODAL ==================== */
function openCoach(section, entryIdx, bulletIdx) {
  const isAch = section === "achievements";
  const item = isAch ? state.doc.achievements[bulletIdx] : state.doc[section][entryIdx].bullets[bulletIdx];
  const entryTitle = isAch ? "Achievements" : state.doc[section][entryIdx].title || "Entry";
  const auditItem = state.compileResult?.audit?.by_target_id?.[item.id];
  const fillItem = state.compileResult?.analysis?.by_target_id?.[item.id];

  state.coachContext = { item, entryTitle, auditItem, fillItem };
  document.getElementById("coachTitle").textContent = entryTitle;
  document.getElementById("coachEyebrow").textContent = `${activeProfile().track.toUpperCase()} · DEPTH & LINE-FILL COACH`;
  document.getElementById("coachTextarea").value = item.text;
  document.getElementById("coachUserNotes").value = "";
  document.getElementById("coachAiResult").classList.add("hidden");

  const chips = [];
  if (fillItem) chips.push(`<span class="badge ${fillItem.status === "crisp" ? "badge-green" : fillItem.status === "warn" ? "badge-amber" : "badge-red"}">Line-Fill: ${fillItem.fill_pct.toFixed(0)}% (${fillItem.line_count}L)</span>`);
  if (auditItem) chips.push(`<span class="badge ${auditItem.score >= 82 ? "badge-green" : auditItem.score >= 62 ? "badge-amber" : "badge-red"}">Depth: ${auditItem.score}/100</span>`);
  document.getElementById("coachMetrics").innerHTML = chips.join("");
  document.getElementById("coachIssues").innerHTML = (auditItem?.issues || []).map((i) => `<div class="issue-pill-line">${esc(i)}</div>`).join("");
  document.getElementById("coachQuestionList").innerHTML = (auditItem?.depth_questions || ["What concrete metric or scale proves your impact?"]).map((q) => `<li>${esc(q)}</li>`).join("");
  updateCoachWordCounter();
  document.getElementById("coachModal").classList.remove("hidden");
}

function updateCoachWordCounter() {
  const ctx = state.coachContext;
  if (!ctx) return;
  const plain = document.getElementById("coachTextarea").value.replace(/\*\*/g, "").replace(/\*/g, "").trim();
  const wc = plain ? plain.split(/\s+/).length : 0;
  const tmin = ctx.fillItem?.target_min_words ?? Math.max(18, wc);
  const tmax = ctx.fillItem?.target_max_words ?? Math.max(26, wc + 4);
  document.getElementById("coachWordTarget").textContent = `Current: ${wc} words · Target for crisp edge-to-edge margin fill: ${tmin}–${tmax} words`;
}

function closeCoach() {
  document.getElementById("coachModal").classList.add("hidden");
  state.coachContext = null;
}

function saveCoach() {
  const ctx = state.coachContext;
  if (!ctx) return;
  ctx.item.text = document.getElementById("coachTextarea").value.trim();
  closeCoach();
  persistLocal();
  renderActivePanel();
  compileNow();
}

function copyCoachPrompt() {
  const ctx = state.coachContext;
  if (!ctx) return;
  navigator.clipboard.writeText(ctx.auditItem?.ai_prompt || ctx.item.text);
  toast("Copied precision-sized prompt! Paste in free ChatGPT / Gemini.", "success");
}

async function runAiRewrite() {
  const ctx = state.coachContext;
  if (!ctx) return;
  const btn = document.getElementById("btnRunAiRewrite");
  btn.disabled = true;
  btn.textContent = "Rewriting…";
  try {
    const resp = await fetch("/api/ai/rewrite", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        provider: state.aiPrefs.provider,
        api_key: state.aiPrefs.api_key,
        ollama_url: state.aiPrefs.ollama_url,
        model: state.aiPrefs.model,
        bullet_text: document.getElementById("coachTextarea").value,
        track: activeProfile().track,
        context_title: ctx.entryTitle,
        target_min_words: ctx.fillItem?.target_min_words ?? 20,
        target_max_words: ctx.fillItem?.target_max_words ?? 28,
        user_notes: document.getElementById("coachUserNotes").value,
      }),
    });
    const data = await resp.json();
    if (!data.ok) return toast(data.error || "Add a free key in Settings (or click Copy Sized Prompt).", "error");
    document.getElementById("coachAiText").textContent = data.rewritten;
    document.getElementById("coachAiResult").classList.remove("hidden");
  } catch (err) {
    toast(`AI error: ${err.message}`, "error");
  } finally {
    btn.disabled = false;
    btn.textContent = "AI Rewrite";
  }
}

/* ==================== Backup / Import ==================== */
function exportJson() {
  const blob = new Blob([JSON.stringify(state.doc, null, 2)], { type: "application/json" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = `ResumeForge_IITK_${activeProfile().id}.json`;
  a.click();
  toast("Backup downloaded!", "success");
}

function importJson(e) {
  const file = e.target.files[0];
  if (!file) return;
  const r = new FileReader();
  r.onload = () => {
    try {
      const parsed = JSON.parse(r.result);
      if (!parsed.header || !parsed.profiles) throw new Error("Invalid backup file");
      state.doc = parsed;
      state.focusedView = null;
      persistLocal();
      renderAll();
      compileNow();
      toast("Backup restored!", "success");
    } catch (err) {
      toast(`Import failed: ${err.message}`, "error");
    }
  };
  r.readAsText(file);
  e.target.value = "";
}

/* ==================== AUTH & CLOUD SYNC ==================== */
async function checkAuthSession() {
  try {
    const resp = await fetch("/api/auth/me");
    const data = await resp.json();
    if (data.authenticated && data.user) {
      state.user = data.user;
      updateAccountChrome();
      await pullSavedResumeIfExists(false);
    } else {
      state.user = null;
      updateAccountChrome();
    }
  } catch (_) {}
}

function updateAccountChrome() {
  const openBtn = document.getElementById("btnOpenAuth");
  const wrap = document.getElementById("accountWrap");
  if (!state.user) {
    openBtn?.classList.remove("hidden");
    wrap?.classList.add("hidden");
    return;
  }
  openBtn?.classList.add("hidden");
  wrap?.classList.remove("hidden");
  const display = state.user.name?.trim() || state.user.email.split("@")[0];
  document.getElementById("accountAvatar").textContent = (display[0] || "U").toUpperCase();
  document.getElementById("accountLabel").textContent = display.slice(0, 14);
  document.getElementById("acctMenuName").textContent = display;
  document.getElementById("acctMenuEmail").textContent = state.user.email;
  const ss = document.getElementById("saveState");
  if (ss && !state.dirtyPreview) ss.textContent = "Synced to account";
}

function openAuthModal(mode = "login") {
  setAuthMode(mode);
  document.getElementById("authModal").classList.remove("hidden");
}

function closeAuthModal() {
  document.getElementById("authModal").classList.add("hidden");
}

function setAuthMode(mode) {
  const titles = {
    login: "Sign in to ResumeForge",
    register: "Create your IITK account",
    forgot: "Reset your password",
    reset: "Choose a new password",
  };
  document.getElementById("authModalTitle").textContent = titles[mode] || titles.login;
  document.getElementById("authTabs").classList.toggle("hidden", mode === "forgot" || mode === "reset");
  document.querySelectorAll("[data-auth-mode]").forEach((b) => b.classList.toggle("active", b.dataset.authMode === mode));
  document.getElementById("formLogin").classList.toggle("hidden", mode !== "login");
  document.getElementById("formRegister").classList.toggle("hidden", mode !== "register");
  document.getElementById("formForgot").classList.toggle("hidden", mode !== "forgot");
  document.getElementById("formReset").classList.toggle("hidden", mode !== "reset");
  document.getElementById("authError").classList.add("hidden");
  document.getElementById("authInfo").classList.add("hidden");
}

function showAuthError(msg) {
  const el = document.getElementById("authError");
  el.textContent = msg;
  el.classList.remove("hidden");
  document.getElementById("authInfo").classList.add("hidden");
}

function showAuthInfo(html) {
  const el = document.getElementById("authInfo");
  el.innerHTML = html;
  el.classList.remove("hidden");
  document.getElementById("authError").classList.add("hidden");
}

async function handleLoginSubmit(e) {
  e.preventDefault();
  const btn = document.getElementById("btnLoginSubmit");
  btn.disabled = true;
  try {
    const resp = await fetch("/api/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        email: document.getElementById("loginEmail").value.trim(),
        password: document.getElementById("loginPassword").value,
      }),
    });
    const data = await resp.json();
    if (!resp.ok) return showAuthError(data.detail || "Sign in failed.");
    state.user = data.user;
    updateAccountChrome();
    closeAuthModal();
    if (data.has_saved_resume) {
      await pullSavedResumeIfExists(true);
    } else if (!isDocEmpty()) {
      await syncResumeToAccount(true);
    }
    toast(`Signed in as ${data.user.email}`, "success");
  } catch (err) {
    showAuthError(err.message);
  } finally {
    btn.disabled = false;
  }
}

async function handleRegisterSubmit(e) {
  e.preventDefault();
  const email = document.getElementById("regEmail").value.trim();
  const password = document.getElementById("regPassword").value;
  const name = document.getElementById("regName").value.trim();
  const saveCurrent = document.getElementById("regSaveCurrent").checked;
  const btn = document.getElementById("btnRegSubmit");
  btn.disabled = true;
  try {
    const resp = await fetch("/api/auth/register", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        email,
        password,
        name,
        initial_document: saveCurrent ? state.doc : null,
      }),
    });
    const data = await resp.json();
    if (!resp.ok) return showAuthError(data.detail || "Could not create account.");
    state.user = data.user;
    updateAccountChrome();
    closeAuthModal();
    toast(`Account created! Welcome, ${data.user.name || data.user.email.split("@")[0]}`, "success");
  } catch (err) {
    showAuthError(err.message);
  } finally {
    btn.disabled = false;
  }
}

async function handleForgotSubmit(e) {
  e.preventDefault();
  const email = document.getElementById("forgotEmail").value.trim();
  const btn = document.getElementById("btnForgotSubmit");
  btn.disabled = true;
  try {
    const resp = await fetch("/api/auth/forgot-password", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email }),
    });
    const data = await resp.json();
    if (!resp.ok) return showAuthError(data.detail || "Could not send reset link.");
    if (data.dev_reset_link) {
      showAuthInfo(`${esc(data.message)}<br/><br/><a href="${esc(data.dev_reset_link)}">Open Reset Password Link (local dev)</a>`);
    } else {
      showAuthInfo(esc(data.message));
    }
  } catch (err) {
    showAuthError(err.message);
  } finally {
    btn.disabled = false;
  }
}

async function handleResetSubmit(e) {
  e.preventDefault();
  const np = document.getElementById("resetNewPassword").value;
  const cp = document.getElementById("resetConfirmPassword").value;
  if (np !== cp) return showAuthError("Passwords do not match.");
  const btn = document.getElementById("btnResetSubmit");
  btn.disabled = true;
  try {
    const resp = await fetch("/api/auth/reset-password", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ token: state.resetToken, new_password: np }),
    });
    const data = await resp.json();
    if (!resp.ok) return showAuthError(data.detail || "Reset link invalid or expired.");
    state.resetToken = "";
    state.user = data.user;
    updateAccountChrome();
    closeAuthModal();
    await pullSavedResumeIfExists(true);
    toast("Password updated and signed in!", "success");
  } catch (err) {
    showAuthError(err.message);
  } finally {
    btn.disabled = false;
  }
}

async function handleLogout() {
  try {
    await fetch("/api/auth/logout", { method: "POST" });
  } catch (_) {}
  state.user = null;
  updateAccountChrome();
  const ss = document.getElementById("saveState");
  if (ss) ss.textContent = "Saved locally";
  toast("Signed out. Your local draft stays in this browser.", "info");
}

async function syncResumeToAccount(silent = false) {
  if (!state.user) return;
  try {
    const resp = await fetch("/api/resume", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ document: state.doc }),
    });
    if (resp.ok) {
      const ss = document.getElementById("saveState");
      if (ss && !state.dirtyPreview) ss.textContent = "Synced to account";
      if (!silent) toast("Resume synced to your IITK account!", "success");
    } else if (!silent) {
      toast("Sync failed — please try signing in again.", "error");
    }
  } catch (_) {
    if (!silent) toast("Could not sync right now.", "error");
  }
}

async function pullSavedResumeIfExists(recompileAfter = true) {
  if (!state.user) return;
  try {
    const resp = await fetch("/api/resume");
    if (!resp.ok) return;
    const data = await resp.json();
    if (data.exists && data.document) {
      state.doc = data.document;
      state.focusedView = null;
      try { localStorage.setItem(STORAGE_KEY, JSON.stringify(state.doc)); } catch (_) {}
      renderAll();
      if (recompileAfter) compileNow();
      toast("Loaded your saved resume from your account.", "success");
    }
  } catch (_) {}
}

init();
