---
title: ResumeForge IITK
emoji: 📄
colorFrom: indigo
colorTo: blue
sdk: docker
app_port: 7860
pinned: false
---

# ResumeForge IITK

**Dense SPO-ready LaTeX Studio · Real PDF Line-Fill X-Ray · ₹0 Recruiter Depth Auditor**

Built specifically for IIT Kanpur's internship & placement ecosystem (**1 Master Resume → 5 tailored 1-pagers**), replacing airy ChatGPT LaTeX templates and manual line-wrapping pain.

---

## Quick Start (100% Local & ₹0)

### Prerequisites
- Python 3.10+ (`fastapi`, `uvicorn`, `pydantic`, `pymupdf`, `pillow`)
- LaTeX compiler on `PATH` (`MiKTeX` on Windows or `TeX Live` on Linux/macOS)

### Launch Studio
```powershell
cd app
python run.py
```
Then open **http://127.0.0.1:8080** in your browser.

---

## What It Does

1. **Master → 5 Tailored One-Pagers (`SDE`, `Quant`, `Consult / PM`, `ML / DS`, `Core EE`, `Master (2p)`)**
   - Edit once in your Master profile; toggle individual entries and bullets per profile.
   - Switch instantly between authentic IITK layout archetypes:
     - **Technical Classic** (dense `sde.tex` / `quant.tex` style)
     - **Consult Shaded Grid** (iconic `consult.tex` shaded left-column `Objective / Approach / Impact` tables)
     - **Hybrid IITK** (bucket grid for Experience & PoRs, crisp bullets for Projects)

2. **Orphan & Overflow X-Ray (No Padding Bias)**
   - Compiles your actual `.tex` via `pdflatex` and measures rendered glyph bounding boxes via PyMuPDF (`fitz`).
   - Leaves **normal 1-line and 2-line wraps clean** — only flags **true orphan tails** (`<22%` lone dangling words on line 2+) and **page overflow** onto page 2!
   - Optional subtle amber indicator on short tails (`22–35%`).

3. **Fast Auto-Fit 1-Page Solver (≤3 Compiles)**
   - Analytically picks the optimal spacing preset and verifies in at most 3 real `pdflatex` compiles.

4. **60-Second Quick Import**
   - Paste plain-text bullets or upload an existing Overleaf `.tex` resume to auto-populate sections, entries, email, roll number, and links locally in under 1 second.

5. **Security & Free-Tier Hardening**
   - Gemini BYOK keys sent via `x-goog-api-key` HTTP header (never query string).
   - Server-side Ollama proxy strictly restricted to loopback (`localhost`) and disabled when `HOSTED_MODE=true`.
   - Global compile semaphore, per-IP rate limiting, and document size caps protect small free-tier containers.
   - Unofficial student-built formatting pre-filter — pair with senior review for content judgment.

4. **Deterministic Depth & Recruiter Signal Auditor (₹0, Zero API Keys)**
   - Grades every bullet on action-verb strength, quantification, Depth Triad (Action + Method + Outcome), bold ratio hygiene, and track keyword coverage.
   - Flags superficial filler (e.g., *"Worked on building a dashboard..."*) with track-specific **Depth Interrogation Questions**.
   - **Copy Precision-Sized Prompt:** One click copies a tailored prompt with the exact `target_min_words–target_max_words` needed to land on 92–98% line fill in free ChatGPT/Gemini.

5. **Optional BYOK / Local Ollama AI Rewrite**
   - Students can optionally plug in their own free Google AI Studio (Gemini) key, Groq key, or local Ollama URL inside the **AI & Backup** tab. Keys stay strictly in browser memory and are never written to disk.

6. **Privacy-First Architecture**
   - Resume JSON is stored exclusively in browser `localStorage` with one-click JSON backup/import.
   - Zero raw student data or placement CSVs are ever shipped with the app.

---

## Campus Rollout Roadmap (Phase 2)

Once anonymized shortlist aggregates (`cycle="intern"` vs `cycle="placement"`) are extracted offline from placement data:
- Plug the distilled JSON benchmarks into `backend/depth_auditor.py` to add **cohort-aware CPI/branch/experience fit checks** and **real shortlisted-vs-rejected signal comparisons** — still with zero raw student resumes stored in the live app.
