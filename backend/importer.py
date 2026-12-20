"""Quick Resume Importer — paste plain-text bullets or an existing .tex resume.

Deterministic, zero-cost, 100% local parser that turns an existing draft into a
structured IITK ResumeDocument in <1 second so students never start from zero.
"""

from __future__ import annotations

import re
import uuid
from typing import Dict, List

from .blank_data import create_blank_document
from .models import AchievementItem, BulletItem, EntryItem, HeaderLink, ResumeDocument, SkillGroup


ALL_PROFILES = ["master", "sde", "quant", "consult", "ml_ds", "core"]

_SECTION_MAP = {
    "education": "academics",
    "academic": "academics",
    "qualification": "academics",
    "achievement": "achievements",
    "award": "achievements",
    "honor": "achievements",
    "experience": "experience",
    "internship": "experience",
    "work": "experience",
    "project": "projects",
    "competition": "competitions",
    "hackathon": "competitions",
    "skill": "skills",
    "technical": "skills",
    "course": "courses",
    "position": "pors",
    "responsibilit": "pors",
    "por": "pors",
    "leadership": "pors",
    "extra": "extracurriculars",
}

_DATE_RE = re.compile(
    r"((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\s*'?\d{2,4}"
    r"(?:\s*[-–—]\s*(?:(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\s*'?\d{2,4}|Present|Ongoing|Current))?)",
    re.IGNORECASE,
)


def _uid(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:6]}"


def _clean_latex_to_text(raw: str) -> str:
    """Convert common Overleaf/SPO LaTeX constructs into plain text with **bold**."""
    t = re.sub(r"(?<!\\)%.*$", "", raw, flags=re.MULTILINE)
    # Strip preamble if full .tex uploaded
    if r"\begin{document}" in t:
        t = t.split(r"\begin{document}", 1)[1]
    if r"\end{document}" in t:
        t = t.split(r"\end{document}", 1)[0]
    # Convert \textbf{...} -> **...**
    for _ in range(3):
        t = re.sub(r"\\textbf\{([^{}]*)\}", r"**\1**", t)
        t = re.sub(r"\\textit\{([^{}]*)\}", r"\1", t)
        t = re.sub(r"\\emph\{([^{}]*)\}", r"\1", t)
    # Convert \item to bullet marker line
    t = re.sub(r"\\item\b\s*", "\n- ", t)
    # Convert section headers / tcolorbox headings to uppercase lines
    t = re.sub(r"\\(?:section|subsection)\*?\{([^{}]*)\}", r"\n\n\1\n", t)
    t = re.sub(r"\\textsc\{([^{}]*)\}", r"\1", t)
    t = re.sub(r"\\href\{[^{}]*\}\{([^{}]*)\}", r"\1", t)
    t = t.replace(r"\%", "%").replace(r"\&", "&").replace(r"\$", "$").replace(r"\_", "_")
    t = t.replace(r"$|$", " | ").replace(r"\bullet", "- ")
    t = re.sub(r"\\(?:vspace|hspace|setlength|addtolength|noindent|hfill|centering|linewidth|textwidth)\*?(?:\[[^\]]*\])?(?:\{[^{}]*\})?", " ", t)
    t = re.sub(r"\\(?:begin|end)\{[^{}]*\}(?:\[[^\]]*\])?(?:\{[^{}]*\})?", "\n", t)
    t = re.sub(r"\\[a-zA-Z]+\*?(?:\[[^\]]*\])?", " ", t)
    t = t.replace("{", " ").replace("}", " ").replace("\\\\", "\n")
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


def _detect_section(line: str) -> str | None:
    stripped = re.sub(r"[^a-zA-Z\s]", "", line).strip().lower()
    if not stripped or len(stripped) > 40 or len(stripped.split()) > 4:
        return None
    for kw, sec in _SECTION_MAP.items():
        if kw in stripped and (line.isupper() or stripped == kw or len(stripped.split()) <= 3):
            return sec
    return None


def parse_resume_text(raw_text: str, is_latex: bool = False) -> Dict:
    """Parse pasted text or .tex into a ResumeDocument + import summary."""
    text = _clean_latex_to_text(raw_text) if (is_latex or r"\begin{document}" in raw_text or r"\textbf{" in raw_text) else raw_text
    doc = create_blank_document()

    # Extract email, phone, URLs, roll number from full text
    em = re.search(r"([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})", text)
    if em:
        addr = em.group(1)
        doc.header.links_row1[0] = HeaderLink(id="lnk_email", icon="email", label=addr, url=f"mailto:{addr}")
    li = re.search(r"(https?://[^\s]*linkedin\.com/in/[^\s,;]+)", raw_text, re.IGNORECASE)
    if li:
        doc.header.links_row1[1] = HeaderLink(id="lnk_li", icon="linkedin", label="LinkedIn", url=li.group(1).rstrip(").,"))
    gh = re.search(r"(https?://[^\s]*github\.com/[A-Za-z0-9_-]+)", raw_text, re.IGNORECASE)
    if gh:
        doc.header.links_row2[0] = HeaderLink(id="lnk_gh", icon="github", label=gh.group(1).split("/")[-1], url=gh.group(1).rstrip(").,"))
    ph = re.search(r"(\+91[\s-]?)?([6-9]\d{9})\b", text)
    if ph:
        doc.header.phone = ph.group(0).strip()
    rn = re.search(r"\b((?:19|2[0-6])\d{4,6})\b", text)
    if rn:
        doc.header.roll_hint = rn.group(1)

    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    # Infer name from first non-bullet short header line if present
    for ln in lines[:4]:
        if not ln.startswith(("-", "•", "*")) and not _detect_section(ln) and "@" not in ln and len(ln.split()) in (2, 3, 4):
            doc.header.name = re.sub(r"\*", "", ln).strip()
            break

    cur_sec = "projects"
    cur_entry: EntryItem | None = None
    bullets_added = 0
    entries_added = 0

    def flush_entry() -> None:
        nonlocal cur_entry, entries_added
        if cur_entry and (cur_entry.title.strip() or cur_entry.bullets):
            target_list = getattr(doc, cur_sec if cur_sec in ("experience", "projects", "competitions", "pors", "extracurriculars") else "projects")
            target_list.append(cur_entry)
            entries_added += 1
        cur_entry = None

    for ln in lines:
        sec_hit = _detect_section(ln)
        if sec_hit:
            flush_entry()
            cur_sec = sec_hit
            continue

        is_bullet = bool(re.match(r"^(?:[-•*●▪]\s+|\d+\.\s+)", ln))
        clean_ln = re.sub(r"^(?:[-•*●▪]\s+|\d+\.\s+)", "", ln).strip()
        if not clean_ln or len(clean_ln) < 3:
            continue

        if cur_sec == "achievements":
            if is_bullet or len(clean_ln) > 20:
                dm = _DATE_RE.search(clean_ln)
                date_str = dm.group(1).strip() if dm else ""
                doc.achievements.append(AchievementItem(id=_uid("ach"), text=clean_ln, date=date_str, enabled_profiles=list(ALL_PROFILES)))
                bullets_added += 1
        elif cur_sec == "skills":
            if ":" in clean_ln:
                k, v = clean_ln.split(":", 1)
                doc.skills.append(SkillGroup(id=_uid("sk"), category=k.replace("*", "").strip()[:30], values=v.strip(), enabled_profiles=list(ALL_PROFILES)))
            elif doc.skills:
                doc.skills[-1].values = (doc.skills[-1].values + ", " + clean_ln).strip(", ")
            else:
                doc.skills.append(SkillGroup(id=_uid("sk"), category="Technical Skills", values=clean_ln, enabled_profiles=list(ALL_PROFILES)))
        elif cur_sec in ("experience", "projects", "competitions", "pors", "extracurriculars"):
            if is_bullet:
                if cur_entry is None:
                    cur_entry = EntryItem(id=_uid("e"), title="Imported Entry", importance="high", enabled_profiles=list(ALL_PROFILES), bullets=[])
                cur_entry.bullets.append(BulletItem(id=_uid("b"), bucket="Impact", text=clean_ln, enabled_profiles=list(ALL_PROFILES)))
                bullets_added += 1
            else:
                # Skip top header lines (name, email, roll no, phone) before the first section heading
                if ln == doc.header.name or "@" in ln or re.fullmatch(r"[\d\s+\-()]+", clean_ln):
                    continue
                flush_entry()
                dm = _DATE_RE.search(clean_ln)
                date_str = dm.group(1).strip() if dm else ""
                without_date = _DATE_RE.sub("", clean_ln).strip(" |()-–—")
                parts = [p.strip() for p in re.split(r"\s*\|\s*", without_date) if p.strip()]
                title = re.sub(r"\*\*", "", parts[0]) if parts else without_date[:80]
                subtitle = re.sub(r"\*\*", "", " | ".join(parts[1:])) if len(parts) > 1 else ""
                cur_entry = EntryItem(
                    id=_uid("e"),
                    title=title[:100],
                    subtitle=subtitle[:120],
                    date=date_str,
                    importance="high",
                    enabled_profiles=list(ALL_PROFILES),
                    bullets=[],
                )

    flush_entry()

    return {
        "ok": True,
        "document": doc.model_dump(),
        "summary": {
            "entries_imported": entries_added,
            "bullets_imported": bullets_added,
            "achievements_imported": len(doc.achievements),
            "skills_imported": len(doc.skills),
            "detected_email": doc.header.links_row1[0].label,
            "detected_roll": doc.header.roll_hint,
        },
    }
