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

2. **Real Rendered PDF Line-Fill X-Ray**
   - Compiles your actual `.tex` via `pdflatex` and measures every rendered line using PyMuPDF (`fitz`).
   - Overlays translucent **Green (`86–100%` crisp)** / **Amber (`68–85%` short)** / **Red (`<68%` untidy wrap)** fill bars and `%` badges right over your PDF.
   - Gives exact word-delta fixes calibrated to the actual font width (e.g., *"Untidy wrap (28% of line 2): cut ~5 words for crisp 1-liner"*).

3. **Auto-Fit 1 Page Solver**
   - Sweeps font size, margins, line stretch, and gaps to lock your resume cleanly onto **1 crisp page (92–99% vertical fill)** with zero fragile `\vspace{-9mm}` hacks.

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
