"""Priority-Weighted Space Budget & Line-Allocation Planner.

Takes:
  - Active profile's rendered PDF metrics (page height, bottom fill %, overflow, chars/line)
  - Every entry's relative Importance (high / medium / low)
  - Current bullet counts & line counts

Outputs:
  - Exact lines used vs. estimated Page 1 capacity (and spare/overflow lines)
  - Recommended line budget & per-bullet word targets for EVERY entry, prioritizing
    High-importance projects/experiences for 2-line deep bullets and compacting Low-importance
    ones to crisp 1-liners (or moving to Master only when overflowing!).
"""

from __future__ import annotations

from typing import Dict, List

from .models import ProfileConfig, ResumeDocument


IMPORTANCE_WEIGHT = {"high": 3, "medium": 2, "low": 1}


def compute_space_budget(doc: ResumeDocument, profile: ProfileConfig, pdf_analysis: Dict | None) -> Dict:
    pid = profile.id
    layout = profile.layout
    by_tid = (pdf_analysis or {}).get("by_target_id", {})

    def enabled(lst: List[str]) -> bool:
        return (len(lst) > 0) if pid == "master" else (pid in lst)

    # Estimate rendered line capacity on A4/Letter single page based on font size & margins
    page_h_pt = 841.9 if layout.paper_size == "a4paper" else 792.0
    usable_h_pt = page_h_pt - 2 * (layout.margin_in * 72.0)
    line_h_pt = max(9.6, layout.font_size_pt * 1.19 * layout.line_stretch)
    est_capacity_lines = max(36, int(usable_h_pt / line_h_pt) - 8)

    # Estimate average words that fill 1 full rendered line (for exact word targets)
    page_w_pt = 595.3 if layout.paper_size == "a4paper" else 612.0
    usable_w_pt = page_w_pt - 2 * (layout.margin_in * 72.0) - (layout.bucket_col_cm * 28.35 if layout.style == "consult" else 14.0)
    avg_char_pt = layout.font_size_pt * 0.44
    chars_per_line = max(62, int(usable_w_pt / max(3.2, avg_char_pt)))
    words_per_full_line = max(13, round(chars_per_line / 6.1))

    # Gather active entries across sections
    items: List[Dict] = []
    current_bullet_lines = 0
    for sec in ("experience", "projects", "competitions", "pors", "extracurriculars"):
        if sec in profile.hidden_sections:
            continue
        for entry in getattr(doc, sec):
            if not enabled(entry.enabled_profiles):
                continue
            active_bullets = [b for b in entry.bullets if enabled(b.enabled_profiles)]
            cur_lines = 0
            for b in active_bullets:
                geom = by_tid.get(b.id)
                lc = geom["line_count"] if geom else max(1, round(len(b.text.split()) / max(1, words_per_full_line)))
                cur_lines += lc
            current_bullet_lines += cur_lines
            items.append(
                {
                    "entry_id": entry.id,
                    "section": sec,
                    "title": entry.title or f"Untitled ({sec})",
                    "importance": entry.importance,
                    "bullet_count": len(active_bullets),
                    "current_lines": cur_lines,
                }
            )

    p1_fill = (pdf_analysis or {}).get("page_1_fill_pct", 0.0)
    page_count = (pdf_analysis or {}).get("page_count", 1)
    overflow = bool((pdf_analysis or {}).get("overflow"))

    if pdf_analysis and not overflow and p1_fill > 0:
        spare_pt = max(0.0, (1.0 - p1_fill / 100.0) * usable_h_pt)
        spare_lines = round(spare_pt / line_h_pt)
        used_lines = est_capacity_lines - spare_lines
    elif overflow:
        spare_lines = -max(2, round((page_count - 1) * 14))
        used_lines = est_capacity_lines + abs(spare_lines)
    else:
        used_lines = current_bullet_lines + len(items) * 2
        spare_lines = est_capacity_lines - used_lines

    # Compute priority-weighted target lines for each entry
    recommendations: List[Dict] = []
    for it in items:
        imp = it["importance"]
        bc = max(1, it["bullet_count"])
        if imp == "high":
            rec_per_bullet = 2
            guidance = "Flagship item — aim for crisp 2-line deep bullets with hard metrics."
        elif imp == "medium":
            rec_per_bullet = 2 if spare_lines >= 4 else 1
            guidance = (
                "Balanced depth — 2-line bullets if space allows, else tight 1-liners."
                if spare_lines >= 4
                else "Space is tight — tighten to crisp 1-line bullets to protect High-priority depth."
            )
        else:
            rec_per_bullet = 1
            guidance = (
                "Keep concise (1 crisp line per bullet) — or uncheck for this 1-pager if overflowing."
                if spare_lines < 2
                else "Supporting item — 1 crisp edge-to-edge line per bullet."
            )

        target_lines = bc * rec_per_bullet
        w_low = max(10, round(rec_per_bullet * words_per_full_line * 0.88))
        w_high = max(w_low + 2, round(rec_per_bullet * words_per_full_line * 0.99))

        delta_lines = target_lines - it["current_lines"]
        if overflow and imp == "low":
            action = "Move to Master only or cut to 1L"
        elif delta_lines > 0 and spare_lines >= 2:
            action = f"Can expand (+{delta_lines}L depth)"
        elif delta_lines < 0 and spare_lines < 2:
            action = f"Tighten ({delta_lines}L)"
        else:
            action = "Well balanced"

        recommendations.append(
            {
                **it,
                "recommended_lines_per_bullet": rec_per_bullet,
                "recommended_total_lines": target_lines,
                "target_words_per_bullet": f"{w_low}–{w_high} words",
                "action": action,
                "guidance": guidance,
            }
        )

    return {
        "page_capacity_lines": est_capacity_lines,
        "used_lines": used_lines,
        "spare_lines": spare_lines,
        "page_1_fill_pct": p1_fill,
        "overflow": overflow,
        "words_per_full_line": words_per_full_line,
        "summary": (
            f"Overflowing — trim ~{abs(spare_lines)} lines or run Auto-Fit 1p."
            if overflow
            else f"{spare_lines} spare line(s) remaining (~{p1_fill:.0f}% full)."
            if spare_lines >= 3
            else f"Sweet spot! Page 1 is {p1_fill:.0f}% packed with crisp density."
        ),
        "entries": recommendations,
    }
