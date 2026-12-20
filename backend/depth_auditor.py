"""Zero-cost deterministic IIT Kanpur Recruiter Depth & Bullet Signal Auditor.

Evaluates every bullet for what campus recruiters actually screen on:
  1. Action Verb Strength (engineering/quant/consult verbs vs. weak filler)
  2. Quantification & Hard Metrics (%, x, latency, scale, rank, INR, Sharpe, O(...))
  3. Technical / Analytical Depth Triad (Action + Method/Stack + Outcome/Impact)
  4. Bold Discipline (sweet spot ~12-42% bolded tokens for rapid 6-second scanning)
  5. Track Keyword Signal (SDE, Quant, Consult/PM, ML/DS, Core)
  6. Targeted Depth Interrogation Questions + Copyable Precision-Sized AI Prompt
"""

from __future__ import annotations

import re
from typing import Dict, List, Set

from .latex_generator import strip_markdown
from .models import ProfileConfig, ResumeDocument


STRONG_VERBS: Set[str] = {
    "architected", "engineered", "formulated", "designed", "implemented", "built",
    "re-architected", "optimized", "reduced", "slashed", "accelerated", "boosted",
    "scaled", "deployed", "constructed", "automated", "spearheaded", "led",
    "launched", "delivered", "achieved", "calibrated", "derived", "modeled",
    "modelled", "validated", "benchmarked", "eliminated", "integrated", "proposed",
    "decomposed", "quantified", "negotiated", "executed", "secured", "organized",
    "mentored", "established", "resolved", "migrated", "refactored", "profiled",
    "replaced", "simulated", "evaluated", "streamlined", "synthesized", "diagnosed",
}

WEAK_OPENERS = [
    "worked on", "helped", "assisted", "responsible for", "involved in",
    "made a", "did a", "participated in", "learned", "tried to", "used",
    "tasked with", "contributed to", "part of", "looked into", "explored",
]

OUTCOME_SIGNALS: Set[str] = {
    "reducing", "reduced", "cutting", "cut", "slashing", "slashed", "improving",
    "improved", "boosting", "boosted", "achieving", "achieved", "lowering", "lowered",
    "increasing", "increased", "outperforming", "outperformed", "eliminating",
    "eliminated", "preventing", "raising", "securing", "secured", "generating",
    "generated", "saving", "saved", "delivering", "delivered", "projecting",
    "closing", "maintaining", "sustaining", "avoiding", "verifying", "bypassed",
    "latency", "throughput", "sharpe", "drawdown", "accuracy", "ndcg", "auc",
    "revenue", "churn", "lift", "cpu", "memory", "variance", "snr", "ber", "pnl",
}

METHOD_SIGNALS: Set[str] = {
    "using", "via", "with", "leveraging", "utilizing", "combining", "applying",
    "implemented", "formulated", "calibrated", "regularized", "indexed",
    "partitioned", "pipelined", "quantized", "containerized", "cache", "lock-free",
    "stochastic", "bayesian", "convex", "kalman", "hmm", "markov", "gbm", "fft",
    "cohort", "survival", "regression", "xgboost", "lightgbm", "pytorch", "faiss",
    "kafka", "redis", "postgresql", "sqlite", "c++", "python", "go", "verilog",
}

TRACK_KEYWORDS: Dict[str, List[str]] = {
    "sde": [
        "latency", "throughput", "distributed", "concurrency", "cache", "redis", "kafka",
        "sql", "postgres", "index", "docker", "kubernetes", "api", "c++", "go", "python",
        "memory", "algorithm", "complexity", "profiling", "linux", "testing", "queue", "p99",
    ],
    "quant": [
        "stochastic", "monte carlo", "c++", "sharpe", "drawdown", "alpha", "order book",
        "lob", "latency", "kalman", "cointegration", "volatility", "markov", "regression",
        "variance", "bayesian", "execution", "slippage", "backtest", "out-of-sample", "pricing",
        "probability", "optimization", "convex",
    ],
    "consult": [
        "impact", "revenue", "cost", "churn", "growth", "strategy", "stakeholder",
        "cohort", "roi", "market", "sizing", "framework", "led", "spearheaded",
        "interview", "onboarding", "activation", "margin", "adoption", "inr", "%",
        "yoY", "team", "launched",
    ],
    "ml_ds": [
        "accuracy", "ndcg", "f1", "auc", "rmse", "baseline", "transformer", "pytorch",
        "embedding", "faiss", "ranking", "cross-validation", "regularized", "lightgbm",
        "xgboost", "inference", "gpu", "quantized", "dataset", "drift", "generalization",
        "ablation", "latency", "variance",
    ],
    "core": [
        "verilog", "fpga", "vivado", "matlab", "simulink", "timing", "mhz", "fft",
        "dsp", "snr", "ber", "awgn", "pipelined", "fixed-point", "rtl", "synthesis",
        "power", "control", "signal", "pcb", "simulation", "golden model", "hardware",
    ],
    "master": [
        "latency", "accuracy", "sharpe", "revenue", "python", "c++", "baseline", "scale",
    ],
}

TRACK_DEPTH_QUESTIONS: Dict[str, List[str]] = {
    "sde": [
        "What scale or load did it handle (req/sec, rows, users, concurrent threads)?",
        "What latency, memory, or CPU metric improved (e.g., p99 X ms -> Y ms)?",
        "Which specific engineering trade-off did you make (indexing, caching, lock-free, partitioning)?",
    ],
    "quant": [
        "What exact mathematical model, prior, or estimator did you use—and why not a simpler baseline?",
        "Was it validated out-of-sample without look-ahead bias (Sharpe, drawdown, slippage, variance reduction)?",
        "What was the computational complexity, runtime speedup, or tick-data scale?",
    ],
    "consult": [
        "What was the core problem diagnosed, and how big was the affected base (users, accounts, ₹ value)?",
        "What structured analysis or primary research backed your recommendation?",
        "What quantified outcome did it deliver or project (%, INR Cr, YoY lift, hours saved)?",
    ],
    "ml_ds": [
        "What baseline did you compare against, and by how much did your metric (NDCG/F1/AUC/RMSE) improve?",
        "What was the dataset size, distribution shift, or class imbalance?",
        "How did you handle inference latency, memory footprint, or generalization on unseen splits?",
    ],
    "core": [
        "What clock frequency, power, area/DSP slice utilization, or timing margin did you achieve?",
        "What metric did you validate against a golden model (SNR, BER, THD, settling time, error %)?",
        "What standard/hardware platform did you target (e.g., Artix-7, SPICE, MATLAB/Simulink)?",
    ],
    "master": [
        "What hard metric or scale proves this wasn't a surface-level task?",
        "What concrete methodology/tool choice shows technical depth?",
    ],
}


def _count_bold_ratio(raw_text: str) -> float:
    plain_words = strip_markdown(raw_text).split()
    if not plain_words:
        return 0.0
    bold_chunks = re.findall(r"\*\*(.+?)\*\*", raw_text)
    bold_words = sum(len(c.split()) for c in bold_chunks)
    return round(min(1.0, bold_words / len(plain_words)), 2)


def _has_quantification(plain_text: str) -> bool:
    patterns = [
        r"\d+(\.\d+)?\s*%",
        r"\d+(\.\d+)?\s*x\b",
        r"\b\d+[KkMmBbLl]\+?\b",
        r"\b\d[\d,]*\+",
        r"\b\d+(\.\d+)?\s*(ms|us|ns|s|sec|mins?|hrs?|mhz|ghz|db|bps|cr|gb|mb|kb|req/s|orders/s)\b",
        r"\b(sharpe|ndcg|f1|auc|ber|p95|p99|top\s+\d+|air\s+[\d,]+|rank\s+[\d,]+)\b",
        r"\bO\([^)]+\)",
        r"\b(INR|USD|\$)\s*\d",
        r"\b\d+\.\d+\b",
    ]
    return any(re.search(p, plain_text, flags=re.IGNORECASE) for p in patterns)


def build_precision_prompt(
    raw_text: str,
    track: str,
    entry_title: str,
    target_min_words: int,
    target_max_words: int,
    issues: List[str],
    questions: List[str],
) -> str:
    """Copyable zero-cost prompt for free ChatGPT/Gemini that nails exact IITK line-fill."""
    issue_str = "; ".join(issues) if issues else "polish depth and clarity"
    q_str = "\n".join(f"- {q}" for q in questions[:2])
    return (
        f"You are an IIT Kanpur SPO resume reviewer optimizing a bullet for a {track.upper()} 1-page resume.\n"
        f"Entry: {entry_title}\n"
        f"Current bullet: {raw_text}\n"
        f"Issues detected: {issue_str}\n\n"
        f"Rewrite rules (STRICT):\n"
        f"1. Length MUST be between {target_min_words} and {target_max_words} words so it fills 92-98% of its rendered line with NO ragged trailing whitespace.\n"
        f"2. Start with a strong past-tense verb. Use **double asterisks** around only 2-3 high-signal phrases (technique + quantified result).\n"
        f"3. Do NOT invent fake numbers. If a metric is missing, insert a clear placeholder like [X%] or [Y ms] so I can fill in my real value.\n"
        f"4. Make it deeply technical/analytical—not generic fluff.\n"
        f"Questions to reflect if I provide details:\n{q_str}\n\n"
        f"Return ONLY 2 crisp options."
    )


def audit_resume(doc: ResumeDocument, profile: ProfileConfig, pdf_analysis: Dict | None = None) -> Dict:
    """Audit all active bullets, track keyword coverage, and overall readiness score."""
    pid = profile.id
    track = profile.track
    by_tid = (pdf_analysis or {}).get("by_target_id", {})

    bullet_audits: List[Dict] = []
    all_plain_chunks: List[str] = []

    def check_bullet(target_id: str, section: str, entry_id: str, entry_title: str, raw_text: str) -> None:
        plain = strip_markdown(raw_text)
        if not plain:
            return
        all_plain_chunks.append(plain)
        lower = plain.lower()
        words = plain.split()
        first_word = re.sub(r"[^a-z-]", "", words[0].lower()) if words else ""

        score = 100
        issues: List[str] = []
        strengths: List[str] = []

        # 1. Verb check
        weak_hit = next((w for w in WEAK_OPENERS if lower.startswith(w)), None)
        if weak_hit:
            score -= 22
            issues.append(f"Weak opener '{weak_hit}' — lead with a sharper action verb")
        elif first_word in STRONG_VERBS:
            strengths.append("Strong action verb")
        else:
            score -= 6

        # 2. Quantification check
        has_num = _has_quantification(plain)
        if has_num:
            strengths.append("Quantified signal")
        else:
            score -= 26
            issues.append("No quantified metric, scale, or benchmark found")

        # 3. Depth Triad (method + outcome)
        toks = set(re.findall(r"[a-z0-9+#-]+", lower))
        has_method = bool(toks & METHOD_SIGNALS) or len(re.findall(r"\*\*[^*]+\*\*", raw_text)) >= 1
        has_outcome = bool(toks & OUTCOME_SIGNALS) or has_num
        if not has_method:
            score -= 14
            issues.append("Missing concrete method/tool/framework showing HOW you built it")
        if not has_outcome:
            score -= 16
            issues.append("States activity without outcome/impact (recruiters flag this as superficial)")

        # 4. Bold discipline
        bold_ratio = _count_bold_ratio(raw_text)
        if bold_ratio == 0 and section != "achievements":
            score -= 8
            issues.append("No **bold** highlights (harder for 6-second recruiter scan)")
        elif bold_ratio > 0.48:
            score -= 10
            issues.append(f"Over-bolded ({int(bold_ratio*100)}% of words) — keep bolding selective (~15-35%)")

        # 5. Length hygiene
        if len(words) > 46:
            score -= 10
            issues.append(f"Long bullet ({len(words)} words) — risk of 3-line wall of text")
        elif len(words) < 12 and section not in ("achievements",):
            score -= 12
            issues.append(f"Too thin ({len(words)} words) — lacks IITK-level depth")

        # Attach PDF geometry if available (only flag TRUE orphan tails; never punish normal wraps!)
        geom = by_tid.get(target_id)
        if geom:
            if geom["status"] == "orphan":
                issues.insert(0, geom["action_hint"])
            elif geom["status"] == "warn":
                issues.append(geom["action_hint"])
            tmin = geom["target_min_words"]
            tmax = geom["target_max_words"]
            if geom["status"] == "crisp":
                tmin = max(14, len(words) - 2)
                tmax = max(tmin + 6, len(words) + 4)
        else:
            tmin = max(18, len(words))
            tmax = max(26, len(words) + 4)

        score = max(12, min(100, score))
        severity = "strong" if score >= 82 else ("improve" if score >= 62 else "weak")
        questions = TRACK_DEPTH_QUESTIONS.get(track, TRACK_DEPTH_QUESTIONS["sde"])

        bullet_audits.append(
            {
                "target_id": target_id,
                "section": section,
                "entry_id": entry_id,
                "entry_title": entry_title,
                "raw_text": raw_text,
                "score": score,
                "severity": severity,
                "word_count": len(words),
                "has_metric": has_num,
                "has_method": has_method,
                "has_outcome": has_outcome,
                "bold_pct": int(bold_ratio * 100),
                "strengths": strengths,
                "issues": issues,
                "line_fill": geom,
                "depth_questions": questions if score < 88 else questions[:1],
                "ai_prompt": build_precision_prompt(raw_text, track, entry_title, tmin, tmax, issues, questions),
            }
        )

    def enabled(profiles_list: List[str]) -> bool:
        return ("master" in profiles_list or len(profiles_list) > 0) if pid == "master" else (pid in profiles_list)

    if "achievements" not in profile.hidden_sections:
        for a in doc.achievements:
            if enabled(a.enabled_profiles):
                check_bullet(a.id, "achievements", "achievements", "Achievements", a.text)

    for sec_name, entries in (
        ("experience", doc.experience),
        ("projects", doc.projects),
        ("competitions", doc.competitions),
        ("pors", doc.pors),
        ("extracurriculars", doc.extracurriculars),
    ):
        if sec_name in profile.hidden_sections:
            continue
        for e in entries:
            if not enabled(e.enabled_profiles):
                continue
            for b in e.bullets:
                if enabled(b.enabled_profiles):
                    check_bullet(b.id, sec_name, e.id, e.title, b.text)

    # Track keyword coverage (across bullets + skills + courses)
    corpus_parts = list(all_plain_chunks)
    if "skills" not in profile.hidden_sections:
        corpus_parts.extend(g.values for g in doc.skills if enabled(g.enabled_profiles))
    if "courses" not in profile.hidden_sections:
        corpus_parts.extend(c.name for c in doc.courses if enabled(c.enabled_profiles))
    corpus = " ".join(corpus_parts).lower()

    expected = TRACK_KEYWORDS.get(track, TRACK_KEYWORDS["sde"])
    matched_kw = [kw for kw in expected if kw.lower() in corpus]
    missing_kw = [kw for kw in expected if kw.lower() not in corpus]
    kw_score = round(min(100, (len(matched_kw) / max(1, min(len(expected), 12))) * 100))

    depth_score = round(sum(b["score"] for b in bullet_audits) / max(1, len(bullet_audits))) if bullet_audits else 60
    line_fill_score = (pdf_analysis or {}).get("line_fill_score", 70)
    page_score = (pdf_analysis or {}).get("page_balance_score", 80)

    # Formatting hygiene (links, header, metrics coverage)
    hygiene = 100
    if not doc.header.links_row1 and not doc.header.links_row2:
        hygiene -= 20
    if not doc.education:
        hygiene -= 25
    metrics_pct = round(100 * sum(1 for b in bullet_audits if b["has_metric"]) / max(1, len(bullet_audits)))
    if metrics_pct < 60:
        hygiene -= 15
    if (pdf_analysis or {}).get("latex_warnings"):
        hygiene -= 10
    hygiene = max(20, hygiene)

    overall_score = round(
        0.30 * depth_score
        + 0.25 * line_fill_score
        + 0.20 * page_score
        + 0.15 * kw_score
        + 0.10 * hygiene
    )

    # Top priority fixes sorted by worst impact
    priorities: List[Dict] = []
    if (pdf_analysis or {}).get("overflow"):
        priorities.append(
            {
                "kind": "overflow",
                "title": f"Spilled onto {pdf_analysis['page_count']} pages — hit Auto-Fit 1 Page",
                "detail": "IITK SPO 1-pagers are rejected or clipped if they exceed page 1.",
                "severity": "critical",
            }
        )
    for b in sorted(bullet_audits, key=lambda x: (0 if x["line_fill"] and x["line_fill"]["status"] == "orphan" else 1, x["score"])):
        if b["line_fill"] and b["line_fill"]["status"] == "orphan":
            priorities.append(
                {
                    "kind": "line_fill",
                    "target_id": b["target_id"],
                    "title": f"{b['entry_title']}: Orphan tail ({b['line_fill']['fill_pct']:.0f}%)",
                    "detail": b["line_fill"]["action_hint"],
                    "severity": "medium",
                }
            )
        elif b["score"] < 72:
            priorities.append(
                {
                    "kind": "depth",
                    "target_id": b["target_id"],
                    "title": f"{b['entry_title']}: Weak bullet depth ({b['score']}/100)",
                    "detail": b["issues"][0] if b["issues"] else "Add quantified depth & method",
                    "severity": "high",
                }
            )
        if len(priorities) >= 10:
            break

    return {
        "overall_score": overall_score,
        "pillars": {
            "depth": depth_score,
            "line_fill": line_fill_score,
            "page_balance": page_score,
            "track_fit": kw_score,
            "hygiene": hygiene,
        },
        "metrics_coverage_pct": metrics_pct,
        "weak_count": sum(1 for b in bullet_audits if b["severity"] == "weak"),
        "improve_count": sum(1 for b in bullet_audits if b["severity"] == "improve"),
        "strong_count": sum(1 for b in bullet_audits if b["severity"] == "strong"),
        "matched_keywords": matched_kw,
        "missing_keywords": missing_kw[:12],
        "priorities": priorities,
        "bullets": bullet_audits,
        "by_target_id": {b["target_id"]: b for b in bullet_audits},
    }
