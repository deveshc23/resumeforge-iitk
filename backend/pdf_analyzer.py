"""Real pdflatex compilation + PyMuPDF (fitz) Line-Fill & Visual X-Ray Analyzer.

Measures the ACTUAL rendered bounding box of every bullet line in the compiled PDF:
  - Vertical page fill % and exact overflow detection
  - Last-line horizontal fill % for every single bullet & achievement
  - Automatic word-delta hints ("Trim ~4 words" vs "Add ~8 words") from measured chars/width
  - High-DPI clean preview PNG + translucent Line-Fill X-Ray overlay PNG
"""

from __future__ import annotations

import hashlib
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import fitz  # PyMuPDF
from PIL import Image, ImageDraw, ImageFont

from .latex_generator import RenderedTarget


BUILD_ROOT = Path(__file__).resolve().parent.parent / "build"
BUILD_ROOT.mkdir(parents=True, exist_ok=True)


def _prune_old_builds(keep: int = 15) -> None:
    """Keep disk/memory footprint tiny on free cloud containers (e.g., Render 512MB)."""
    try:
        dirs = [p for p in BUILD_ROOT.iterdir() if p.is_dir()]
        if len(dirs) <= keep:
            return
        dirs.sort(key=lambda p: p.stat().st_mtime, reverse=True)
        for old in dirs[keep:]:
            shutil.rmtree(old, ignore_errors=True)
    except Exception:
        pass


def _norm_tokens(text: str) -> List[str]:
    cleaned = re.sub(r"[^a-z0-9]+", " ", text.lower())
    return [t for t in cleaned.split() if len(t) > 1]


def _load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for candidate in (
        "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/consola.ttf",
    ):
        if Path(candidate).exists():
            try:
                return ImageFont.truetype(candidate, size=size)
            except OSError:
                pass
    return ImageFont.load_default()


def _extract_pdf_lines(page: fitz.Page) -> List[Dict]:
    """Extract visually ordered text lines with exact bounding boxes from a PDF page."""
    raw = page.get_text("dict")
    lines: List[Dict] = []
    for block in raw.get("blocks", []):
        if block.get("type") != 0:
            continue
        for ln in block.get("lines", []):
            spans = [s for s in ln.get("spans", []) if s.get("text", "").strip()]
            if not spans:
                continue
            text = "".join(s["text"] for s in spans).strip()
            x0 = min(s["bbox"][0] for s in spans)
            y0 = min(s["bbox"][1] for s in spans)
            x1 = max(s["bbox"][2] for s in spans)
            y1 = max(s["bbox"][3] for s in spans)
            lines.append(
                {
                    "text": text,
                    "x0": x0,
                    "y0": y0,
                    "x1": x1,
                    "y1": y1,
                    "spans": spans,
                }
            )
    lines.sort(key=lambda d: (round(d["y0"], 1), d["x0"]))
    return lines


def _extract_filled_rects(page: fitz.Page) -> List[fitz.Rect]:
    """Extract wide shaded section/entry header bars so bullets NEVER merge across bars."""
    bars: List[fitz.Rect] = []
    try:
        for d in page.get_drawings():
            r = d.get("rect")
            fill = d.get("fill")
            if r and fill and r.width > page.rect.width * 0.55 and 8.0 <= r.height <= 26.0:
                bars.append(fitz.Rect(r))
    except Exception:
        pass
    return bars


def _is_inside_bar(y_mid: float, bars: List[fitz.Rect]) -> bool:
    return any(b.y0 - 0.5 <= y_mid <= b.y1 + 0.5 for b in bars)


def _group_bullet_lines(
    lines: List[Dict],
    margin_pt: float,
    page_width: float,
    shaded_bars: List[fitz.Rect],
) -> List[Dict]:
    """Group consecutive rendered PDF lines belonging to each bullet symbol (•).

    Handles both itemize lists and consult-style shaded-column bucket tables accurately,
    using baseline pitch (y0 deltas) and shaded-bar boundaries instead of brittle bbox gaps.
    """
    bullet_markers = ("•", "\u2022", "\u2219", "\uf0b7")
    groups: List[Dict] = []

    def is_bullet_start(text: str) -> bool:
        t = text.lstrip()
        return any(t.startswith(m) for m in bullet_markers)

    # Merge fragments lying on the same visual row (within 3.2pt vertical midpoint delta)
    rows: List[Dict] = []
    for ln in lines:
        ymid = 0.5 * (ln["y0"] + ln["y1"])
        if rows and abs(ymid - rows[-1]["ymid"]) < 3.2:
            row = rows[-1]
            row["parts"].append(ln)
            row["x0"] = min(row["x0"], ln["x0"])
            row["x1"] = max(row["x1"], ln["x1"])
            row["y0"] = min(row["y0"], ln["y0"])
            row["y1"] = max(row["y1"], ln["y1"])
            row["ymid"] = 0.5 * (row["y0"] + row["y1"])
        else:
            rows.append(
                {
                    "y0": ln["y0"],
                    "y1": ln["y1"],
                    "ymid": ymid,
                    "x0": ln["x0"],
                    "x1": ln["x1"],
                    "parts": [ln],
                }
            )

    active_group: Optional[Dict] = None
    content_right = page_width - margin_pt

    for row in rows:
        row["parts"].sort(key=lambda p: p["x0"])

        # Hard boundary: shaded section heading or entry title bar
        if _is_inside_bar(row["ymid"], shaded_bars):
            if active_group is not None:
                groups.append(active_group)
                active_group = None
            continue

        bullet_idx = None
        for i, p in enumerate(row["parts"]):
            if is_bullet_start(p["text"]):
                bullet_idx = i
                break

        if bullet_idx is not None:
            if active_group is not None:
                groups.append(active_group)
            b_parts = row["parts"][bullet_idx:]
            bullet_x0 = b_parts[0]["x0"]
            stripped = b_parts[0]["text"].lstrip("•\u2022\u2219\uf0b7 ").strip()
            if not stripped and len(b_parts) > 1:
                text_start_x = b_parts[1]["x0"]
            else:
                text_start_x = bullet_x0

            # Detect trailing right-aligned achievement date (e.g., "Jun '24", "Apr '25")
            has_right_date = False
            date_x0 = None
            measure_parts = list(b_parts)
            date_re = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s*'?\d{2}"
            if (
                len(b_parts) >= 2
                and b_parts[-1]["x0"] > content_right - 95
                and re.search(date_re, b_parts[-1]["text"])
                and len(b_parts[-1]["text"].strip()) <= 14
            ):
                has_right_date = True
                date_x0 = b_parts[-1]["x0"]
                measure_parts = b_parts[:-1]
            elif len(b_parts) >= 1 and re.search(date_re + r"\s*$", b_parts[-1]["text"]):
                # Date was merged into same text block as achievement line (PyMuPDF span grouping)
                has_right_date = True
                date_x0 = b_parts[-1]["x1"] - 36.0

            row_text = " ".join(p["text"] for p in measure_parts)
            measure_x1 = max(p["x1"] for p in measure_parts)
            active_group = {
                "bullet_x0": bullet_x0,
                "text_x0": text_start_x,
                "is_table_cell": bullet_x0 > margin_pt + 28.0,
                "lines": [
                    {
                        "text": row_text,
                        "x0": bullet_x0,
                        "text_x0": text_start_x,
                        "x1": measure_x1,
                        "y0": min(p["y0"] for p in measure_parts),
                        "y1": max(p["y1"] for p in measure_parts),
                        "ymid": row["ymid"],
                        "has_right_date": has_right_date,
                        "date_x0": date_x0,
                    }
                ],
            }
        elif active_group is not None:
            prev_ln = active_group["lines"][-1]
            # Use baseline/midpoint pitch (robust even when glyph bboxes slightly overlap vertically!)
            pitch = row["ymid"] - prev_ln["ymid"]
            # Check if any shaded bar lies BETWEEN prev_ln and current row
            crossed_bar = any(prev_ln["ymid"] < b.y0 and b.y1 < row["ymid"] for b in shaded_bars)
            # Only consider parts aligned at or slightly right of the bullet's left edge
            cont_parts = [p for p in row["parts"] if p["x0"] >= active_group["bullet_x0"] - 4.0]
            # In consult/hybrid tables, a vertically centered left-column bucket label
            # (e.g., "Systems", "Objective", "Impact") creates an isolated left-only row
            # halfway between line 1 and line 2 — skip it without closing the bullet!
            if not cont_parts and not crossed_bar and active_group.get("is_table_cell"):
                continue
            first_x0 = cont_parts[0]["x0"] if cont_parts else 0.0
            row_txt = " ".join(p["text"] for p in cont_parts).strip()

            # Continuation lines in itemize sit near text_x0 (+0..16pt right of bullet_x0);
            # in consult table cells they wrap flush with bullet_x0 or text_x0.
            aligned = abs(first_x0 - active_group["text_x0"]) <= 18.0 or abs(first_x0 - active_group["bullet_x0"]) <= 18.0
            # Guard against headers/table labels/dates
            not_header = not row_txt.startswith(("Year", "Degree", "Languages", "Programming", "Relevant"))
            not_pure_date = not re.fullmatch(r"\(?[A-Za-z]{3}'?\d{2}\s*[-–]\s*[A-Za-z0-9']+\)?", row_txt)

            if not crossed_bar and cont_parts and 5.0 <= pitch <= 15.8 and aligned and not_header and not_pure_date:
                # For tabular rows with a short wrapped left bucket label, drop any part far left
                active_group["lines"].append(
                    {
                        "text": row_txt,
                        "x0": cont_parts[0]["x0"],
                        "text_x0": cont_parts[0]["x0"],
                        "x1": max(p["x1"] for p in cont_parts),
                        "y0": min(p["y0"] for p in cont_parts),
                        "y1": max(p["y1"] for p in cont_parts),
                        "ymid": row["ymid"],
                        "has_right_date": False,
                        "date_x0": None,
                    }
                )
            else:
                groups.append(active_group)
                active_group = None

    if active_group is not None:
        groups.append(active_group)

    return groups


def _match_target(group_text: str, targets: List[RenderedTarget], used: set[str]) -> Optional[RenderedTarget]:
    g_tokens = set(_norm_tokens(group_text))
    if not g_tokens:
        return None
    best_target: Optional[RenderedTarget] = None
    best_score = 0.0
    for t in targets:
        if t.target_id in used:
            continue
        t_tokens = set(_norm_tokens(t.plain_text))
        if not t_tokens:
            continue
        inter = len(g_tokens & t_tokens)
        score = inter / max(1, min(len(g_tokens), len(t_tokens)))
        # Bonus for full coverage (distinguishes similar bullets)
        score = 0.65 * score + 0.35 * (inter / max(1, len(g_tokens | t_tokens)))
        if score > best_score:
            best_score = score
            best_target = t
    if best_target and best_score >= 0.38:
        used.add(best_target.target_id)
        return best_target
    return None


def analyze_pdf(
    pdf_path: Path,
    targets: List[RenderedTarget],
    margin_in: float,
    force_single_page: bool = True,
    render_dpi: int = 165,
    include_xray: bool = True,
) -> Dict:
    """Inspect compiled PDF geometry, measure bullet line-fill, and render PNG + X-Ray."""
    doc = fitz.open(str(pdf_path))
    page_count = len(doc)
    margin_pt = margin_in * 72.0
    build_dir = pdf_path.parent

    bullet_metrics: List[Dict] = []
    pages_info: List[Dict] = []
    used_target_ids: set[str] = set()

    for page_idx in range(page_count):
        page = doc[page_idx]
        rect = page.rect
        pw, ph = rect.width, rect.height
        lines = _extract_pdf_lines(page)

        usable_h = max(1.0, ph - 2 * margin_pt)
        max_y1 = max((ln["y1"] for ln in lines), default=margin_pt)
        bottom_fill_pct = round(min(100.0, max(0.0, ((max_y1 - margin_pt) / usable_h) * 100.0)), 1)

        shaded_bars = _extract_filled_rects(page)
        groups = _group_bullet_lines(lines, margin_pt=margin_pt, page_width=pw, shaded_bars=shaded_bars)
        page_bullets: List[Dict] = []

        # Determine true content right edge on this page (handles tiny tabular padding inside consult grid)
        max_content_x1 = max(
            (ln["x1"] for ln in lines if ln["x1"] <= pw - margin_pt + 4.0),
            default=pw - margin_pt,
        )
        right_edge = max(pw - margin_pt - 5.0, min(pw - margin_pt, max_content_x1))

        for g in groups:
            full_text = " ".join(ln["text"] for ln in g["lines"])
            full_text_clean = re.sub(r"^[•\u2022\u2219\uf0b7]\s*", "", full_text).strip()
            last_ln = g["lines"][-1]
            # Skip spurious tiny fragments
            if len(full_text_clean) < 18:
                continue

            target = _match_target(full_text_clean, targets, used_target_ids)
            is_table = target.in_table if target else g.get("is_table_cell", False)
            if last_ln.get("has_right_date") and last_ln.get("date_x0"):
                col_right = last_ln["date_x0"] - 4.0
            else:
                col_right = (right_edge - 4.0) if is_table else (pw - margin_pt - 2.0)
            line_x0 = g["text_x0"]
            usable_w = max(80.0, col_right - line_x0)
            raw_x1 = min(last_ln["x1"], col_right) if last_ln.get("has_right_date") else last_ln["x1"]
            fill_pct = round(min(100.0, max(0.0, ((raw_x1 - line_x0) / usable_w) * 100.0)), 1)
            line_count = len(g["lines"])

            # Estimate rendered characters per full line for precise word-delta math
            full_line_widths = [ln["x1"] - line_x0 for ln in g["lines"][:-1]]
            total_chars = len(full_text_clean)
            if full_line_widths:
                avg_chars_per_pt = sum(len(ln["text"]) for ln in g["lines"][:-1]) / max(1.0, sum(full_line_widths))
            else:
                avg_chars_per_pt = total_chars / max(40.0, last_ln["x1"] - line_x0)
            chars_per_line = max(45.0, avg_chars_per_pt * usable_w)
            avg_word_len = max(4.8, total_chars / max(1, len(full_text_clean.split())))

            # Classify status
            if last_ln.get("has_right_date") or fill_pct >= 86.0:
                status = "crisp"
                action_hint = "Crisp edge-to-edge finish"
                target_min_words = len(full_text_clean.split())
                target_max_words = len(full_text_clean.split())
            elif fill_pct >= 68.0:
                status = "warn"
                missing_chars = (0.94 - fill_pct / 100.0) * chars_per_line
                add_w = max(2, round(missing_chars / (avg_word_len + 1)))
                action_hint = f"Slightly short ({fill_pct:.0f}%): add ~{add_w} words of depth/metric to hit 94%+"
                cur_w = len(full_text_clean.split())
                target_min_words = cur_w + max(1, add_w - 1)
                target_max_words = cur_w + add_w + 2
            else:
                status = "orphan" if (line_count >= 2 and fill_pct < 38.0) else "ragged"
                # Suggest both trim (to fit line_count - 1) and expand (to fill line_count)
                cur_w = len(full_text_clean.split())
                if line_count >= 2:
                    excess_chars = (fill_pct / 100.0 + 0.04) * chars_per_line
                    cut_w = max(2, round(excess_chars / (avg_word_len + 1)))
                    missing_chars = (0.93 - fill_pct / 100.0) * chars_per_line
                    add_w = max(3, round(missing_chars / (avg_word_len + 1)))
                    if fill_pct < 42.0:
                        action_hint = f"Untidy wrap ({fill_pct:.0f}% of line {line_count}): cut ~{cut_w} words for crisp {line_count-1}-liner"
                        target_min_words = max(8, cur_w - cut_w - 2)
                        target_max_words = max(10, cur_w - cut_w + 1)
                    else:
                        action_hint = f"Ends midway ({fill_pct:.0f}% of line {line_count}): add ~{add_w} words OR cut ~{cut_w} words"
                        target_min_words = cur_w + max(2, add_w - 2)
                        target_max_words = cur_w + add_w + 2
                else:
                    missing_chars = (0.92 - fill_pct / 100.0) * chars_per_line
                    add_w = max(3, round(missing_chars / (avg_word_len + 1)))
                    action_hint = f"Short single line ({fill_pct:.0f}%): add ~{add_w} words of metric/method"
                    target_min_words = cur_w + max(2, add_w - 2)
                    target_max_words = cur_w + add_w + 2

            entry_info = {
                "target_id": target.target_id if target else f"p{page_idx+1}_b{len(page_bullets)+1}",
                "section": target.section if target else "resume",
                "entry_id": target.entry_id if target else "",
                "entry_title": target.entry_title if target else "",
                "bucket": target.bucket if target else "",
                "page": page_idx + 1,
                "line_count": line_count,
                "fill_pct": fill_pct,
                "status": status,
                "action_hint": action_hint,
                "word_count": len(full_text_clean.split()),
                "target_min_words": target_min_words,
                "target_max_words": target_max_words,
                "preview_text": full_text_clean[:110] + ("..." if len(full_text_clean) > 110 else ""),
                "bbox": [round(line_x0, 1), round(last_ln["y0"], 1), round(last_ln["x1"], 1), round(last_ln["y1"], 1)],
                "col_right": round(col_right, 1),
                "has_right_date": bool(last_ln.get("has_right_date")),
            }
            page_bullets.append(entry_info)
            bullet_metrics.append(entry_info)

        # Render Clean Preview PNG
        scale = render_dpi / 72.0
        pix = page.get_pixmap(dpi=render_dpi, alpha=False)
        clean_path = build_dir / f"page_{page_idx+1}.png"
        pix.save(str(clean_path))

        # Render X-Ray Annotated Overlay PNG
        xray_path = build_dir / f"xray_{page_idx+1}.png"
        if include_xray:
            base_img = Image.open(clean_path).convert("RGBA")
            overlay = Image.new("RGBA", base_img.size, (0, 0, 0, 0))
            draw = ImageDraw.Draw(overlay)
            badge_font = _load_font(max(12, int(10 * scale / 2.2)))

            # Draw right margin guide line
            rx = int(right_edge * scale)
            draw.line([(rx, int(margin_pt * scale)), (rx, int((ph - margin_pt) * scale))], fill=(99, 102, 241, 80), width=2)

            # Draw bottom fill gauge line
            by = int(max_y1 * scale)
            bottom_color = (16, 185, 129, 180) if 88 <= bottom_fill_pct <= 100 and page_count == 1 else (245, 158, 11, 185)
            if force_single_page and page_count > 1 and page_idx == 0:
                bottom_color = (239, 68, 68, 210)
            draw.line([(int(margin_pt * scale), by + 3), (int((pw - margin_pt) * scale), by + 3)], fill=bottom_color, width=3)

            for b in page_bullets:
                lx0, ly0, lx1, ly1 = [v * scale for v in b["bbox"]]
                cr = b["col_right"] * scale
                if b["status"] == "crisp":
                    fill_col = (16, 185, 129, 34)
                    empty_col = (16, 185, 129, 12)
                    border_col = (5, 150, 105, 170)
                    badge_bg = (5, 150, 105, 225)
                elif b["status"] == "warn":
                    fill_col = (245, 158, 11, 42)
                    empty_col = (245, 158, 11, 22)
                    border_col = (217, 119, 6, 195)
                    badge_bg = (217, 119, 6, 232)
                else:
                    fill_col = (239, 68, 68, 48)
                    empty_col = (239, 68, 68, 30)
                    border_col = (220, 38, 38, 220)
                    badge_bg = (220, 38, 38, 238)

                # Highlight the filled portion of the last line
                draw_x1 = min(lx1, cr)
                draw.rectangle([lx0, ly0 - 1, draw_x1, ly1 + 1], fill=fill_col)
                # Highlight the ragged empty trailing gap so students immediately see dead whitespace!
                if draw_x1 < cr - 4:
                    draw.rectangle([draw_x1, ly0 - 1, cr, ly1 + 1], fill=empty_col, outline=border_col, width=1)
                # Tick at line end
                draw.line([(draw_x1, ly0 - 2), (draw_x1, ly1 + 2)], fill=border_col, width=2)

                # Crisp % badge right near the end of the line (keep clear of achievement right-aligned dates!)
                label = f"{b['fill_pct']:.0f}%"
                bbox_t = draw.textbbox((0, 0), label, font=badge_font)
                tw, th = bbox_t[2] - bbox_t[0], bbox_t[3] - bbox_t[1]
                if b.get("has_right_date"):
                    bx = max(int(lx0) + 4, int(cr) - tw - 8)
                elif b["status"] != "crisp":
                    bx = min(base_img.width - tw - 10, max(int(lx1) + 4, int(cr) - tw - 8))
                else:
                    bx = int(cr) - tw - 6
                by_top = int(ly0 + (ly1 - ly0 - th) / 2) - 1
                draw.rounded_rectangle([bx - 4, by_top - 1, bx + tw + 4, by_top + th + 2], radius=4, fill=badge_bg)
                draw.text((bx, by_top), label, font=badge_font, fill=(255, 255, 255, 255))

            merged = Image.alpha_composite(base_img, overlay).convert("RGB")
            merged.save(str(xray_path))

        pages_info.append(
            {
                "page": page_idx + 1,
                "width_pt": round(pw, 1),
                "height_pt": round(ph, 1),
                "bottom_fill_pct": bottom_fill_pct,
                "bullet_count": len(page_bullets),
                "crisp_count": sum(1 for b in page_bullets if b["status"] == "crisp"),
                "warn_count": sum(1 for b in page_bullets if b["status"] == "warn"),
                "ragged_count": sum(1 for b in page_bullets if b["status"] in ("ragged", "orphan")),
            }
        )

    doc.close()

    total_bullets = len(bullet_metrics)
    crisp_count = sum(1 for b in bullet_metrics if b["status"] == "crisp")
    warn_count = sum(1 for b in bullet_metrics if b["status"] == "warn")
    ragged_count = sum(1 for b in bullet_metrics if b["status"] in ("ragged", "orphan"))
    avg_fill = round(sum(b["fill_pct"] for b in bullet_metrics) / max(1, total_bullets), 1)
    overflow = bool(force_single_page and page_count > 1)
    p1_fill = pages_info[0]["bottom_fill_pct"] if pages_info else 0.0

    # Visual line-fill score (0-100)
    if total_bullets == 0:
        line_fill_score = 70
    else:
        raw_score = sum(
            100 if b["status"] == "crisp" else (74 if b["status"] == "warn" else (32 if b["status"] == "orphan" else 48))
            for b in bullet_metrics
        ) / total_bullets
        line_fill_score = round(raw_score)

    # Page balance score
    if overflow:
        page_score = max(25, 65 - (page_count - 1) * 20)
    elif force_single_page:
        if 90.0 <= p1_fill <= 99.5:
            page_score = 100
        elif 84.0 <= p1_fill < 90.0:
            page_score = 86
        elif 75.0 <= p1_fill < 84.0:
            page_score = 70
        else:
            page_score = max(40, round(p1_fill * 0.85))
    else:
        page_score = 95

    return {
        "page_count": page_count,
        "overflow": overflow,
        "page_1_fill_pct": p1_fill,
        "avg_line_fill_pct": avg_fill,
        "total_bullets": total_bullets,
        "crisp_count": crisp_count,
        "warn_count": warn_count,
        "ragged_count": ragged_count,
        "line_fill_score": line_fill_score,
        "page_balance_score": page_score,
        "pages": pages_info,
        "bullets": bullet_metrics,
        "by_target_id": {b["target_id"]: b for b in bullet_metrics},
    }


def _extract_latex_errors(log_text: str) -> List[str]:
    errors: List[str] = []
    lines = log_text.splitlines()
    for i, ln in enumerate(lines):
        if ln.startswith("!"):
            ctx = lines[i + 1] if i + 1 < len(lines) else ""
            errors.append(f"{ln} {ctx}".strip())
    return errors[:8]


def compile_and_analyze(
    tex_source: str,
    targets: List[RenderedTarget],
    margin_in: float,
    force_single_page: bool = True,
    include_xray: bool = True,
) -> Dict:
    """Compile LaTeX with pdflatex, run PyMuPDF X-Ray, and cache build artifacts."""
    pdflatex = shutil.which("pdflatex")
    if not pdflatex:
        return {"ok": False, "error": "pdflatex not found on PATH. Install MiKTeX or TeX Live."}

    digest = hashlib.sha1(f"{tex_source}|{include_xray}|{force_single_page}".encode("utf-8")).hexdigest()[:12]
    _prune_old_builds(keep=15)
    build_dir = BUILD_ROOT / digest
    build_dir.mkdir(parents=True, exist_ok=True)

    tex_path = build_dir / "resume.tex"
    pdf_path = build_dir / "resume.pdf"
    tex_path.write_text(tex_source, encoding="utf-8")

    t0 = time.perf_counter()
    # Clean old outputs before recompiling
    for stale in build_dir.glob("page_*.png"):
        stale.unlink(missing_ok=True)
    for stale in build_dir.glob("xray_*.png"):
        stale.unlink(missing_ok=True)

    # Single pass is fast (~1.2s) and sufficient since there are no cross-page refs;
    # run two passes only if tabularx/tcolorbox logs request rerun.
    cmd = [pdflatex, "-interaction=nonstopmode", "-halt-on-error", "resume.tex"]
    proc = subprocess.run(cmd, cwd=str(build_dir), capture_output=True, text=True, timeout=30)
    log_text = proc.stdout + "\n" + proc.stderr

    if "Rerun to get" in log_text and pdf_path.exists():
        proc = subprocess.run(cmd, cwd=str(build_dir), capture_output=True, text=True, timeout=30)
        log_text = proc.stdout + "\n" + proc.stderr

    compile_ms = round((time.perf_counter() - t0) * 1000)

    if not pdf_path.exists():
        errs = _extract_latex_errors(log_text) or [log_text[-800:]]
        return {
            "ok": False,
            "build_id": digest,
            "compile_ms": compile_ms,
            "error": "LaTeX compilation failed",
            "latex_errors": errs,
        }

    warnings = [ln for ln in log_text.splitlines() if "Overfull \\hbox" in ln or "Overfull \\vbox" in ln][:8]
    analysis = analyze_pdf(
        pdf_path=pdf_path,
        targets=targets,
        margin_in=margin_in,
        force_single_page=force_single_page,
        include_xray=include_xray,
    )
    analysis["latex_warnings"] = warnings
    analysis["build_id"] = digest
    analysis["compile_ms"] = compile_ms
    return {
        "ok": True,
        "build_id": digest,
        "compile_ms": compile_ms,
        "pdf_url": f"/api/build/{digest}/resume.pdf",
        "tex_url": f"/api/build/{digest}/resume.tex",
        "analysis": analysis,
    }
