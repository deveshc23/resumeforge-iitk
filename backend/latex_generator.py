"""Authentic, pixel-aligned IIT Kanpur dense LaTeX generator.

Replaces fragile negative-vspace/hardcoded-cm hacks from legacy SPO templates with exact
\\textwidth/tabularx geometry while preserving the iconic IITK look:
  - classic : Tight 1-page SDE/Quant/Core format (sde.tex / quant.tex)
  - consult : Shaded left-column bucket grid (consult.tex)
  - hybrid  : Shaded bucket grid for Experience & PoRs, crisp bullets for Projects
  - master  : Clean multi-page union of every enabled entry (final_master.tex)
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, List, Tuple

from .models import (
    AchievementItem,
    BulletItem,
    CourseItem,
    EducationRow,
    EntryItem,
    HeaderLink,
    LayoutConfig,
    ProfileConfig,
    ResumeDocument,
    SkillGroup,
)


THEME_PALETTES: Dict[str, Dict[str, str]] = {
    "iitk_gray": {
        "sec_bg": "224,224,224",
        "sec_fg": "18,18,18",
        "sub_bg": "238,238,238",
        "sub_fg": "20,20,20",
        "bucket_bg": "214,214,214",
        "accent": "45,45,45",
        "rule": "35,35,35",
    },
    "slate_navy": {
        "sec_bg": "218,226,238",
        "sec_fg": "16,35,66",
        "sub_bg": "236,240,247",
        "sub_fg": "20,38,68",
        "bucket_bg": "212,221,235",
        "accent": "28,62,115",
        "rule": "28,62,115",
    },
    "deep_teal": {
        "sec_bg": "214,234,234",
        "sec_fg": "14,56,60",
        "sub_bg": "235,245,245",
        "sub_fg": "18,58,62",
        "bucket_bg": "208,229,229",
        "accent": "16,94,102",
        "rule": "16,94,102",
    },
    "burgundy_exec": {
        "sec_bg": "238,222,226",
        "sec_fg": "76,20,34",
        "sub_bg": "246,238,240",
        "sub_fg": "70,22,34",
        "bucket_bg": "232,212,218",
        "accent": "115,28,48",
        "rule": "115,28,48",
    },
    "charcoal_ink": {
        "sec_bg": "226,229,233",
        "sec_fg": "22,28,36",
        "sub_bg": "240,242,245",
        "sub_fg": "26,32,40",
        "bucket_bg": "216,220,226",
        "accent": "52,65,82",
        "rule": "38,48,62",
    },
}

ICON_MAP: Dict[str, str] = {
    "email": r"\faEnvelope",
    "linkedin": r"\faLinkedin",
    "github": r"\faGithub",
    "code": r"\faCode",
    "globe": r"\faGlobe",
    "phone": r"\faPhone",
    "scholar": r"\faGraduationCap",
}


@dataclass
class RenderedTarget:
    """Tracks every bullet/achievement emitted into LaTeX for PDF X-Ray mapping."""

    target_id: str
    section: str
    entry_id: str
    entry_title: str
    bucket: str
    raw_text: str
    plain_text: str
    in_table: bool = False


_LATEX_ESCAPES = {
    "\\": r"\textbackslash{}",
    "&": r"\&",
    "%": r"\%",
    "$": r"\$",
    "#": r"\#",
    "_": r"\_",
    "{": r"\{",
    "}": r"\}",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
}

_UNICODE_SUBS = {
    "\u2013": "--",
    "\u2014": "---",
    "\u2018": "'",
    "\u2019": "'",
    "\u201c": "``",
    "\u201d": "''",
    "\u2026": "...",
    "\u00a0": " ",
    "\u00b1": r"$\pm$",
    "\u00d7": r"$\times$",
    "\u2192": r"$\rightarrow$",
    "\u2264": r"$\leq$",
    "\u2265": r"$\geq$",
    "\u2248": r"$\approx$",
    "\u20b9": "INR ",
    "\u00b5": r"$\mu$",
}


def strip_markdown(text: str) -> str:
    """Strip **bold** and *italic* markers for clean plain-text matching & auditing."""
    t = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    t = re.sub(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)", r"\1", t)
    return re.sub(r"\s+", " ", t).strip()


def escape_plain_latex(text: str) -> str:
    """Safely escape raw plain text for LaTeX (no markdown parsing)."""
    if not text:
        return ""
    out: List[str] = []
    for ch in text:
        if ch in _UNICODE_SUBS:
            out.append(_UNICODE_SUBS[ch])
        elif ch in _LATEX_ESCAPES:
            out.append(_LATEX_ESCAPES[ch])
        else:
            out.append(ch)
    return "".join(out)


def _escape_segment_preserving_math(text: str) -> str:
    """Escape text while allowing simple inline math like $R^2$ or $O(n\\log n)$."""
    # Only treat $...$ as math if it contains math hints (^, _, \, =, <, >, +, -) and no spaces next to $
    parts = re.split(r"(\$(?!\s)[^$]{1,40}(?<!\s)\$)", text)
    rendered: List[str] = []
    for idx, part in enumerate(parts):
        if idx % 2 == 1 and re.search(r"[\^_\\=<>±]|pm|times|log|mu|sigma", part):
            rendered.append(part)
        else:
            rendered.append(escape_plain_latex(part))
    return "".join(rendered)


def format_rich_text(text: str) -> str:
    """Convert **bold** and *italic* markdown to safe LaTeX."""
    if not text:
        return ""
    tokens = re.split(r"(\*\*.+?\*\*|(?<!\*)\*(?!\*).+?(?<!\*)\*(?!\*))", text)
    parts: List[str] = []
    for tok in tokens:
        if not tok:
            continue
        if tok.startswith("**") and tok.endswith("**") and len(tok) > 4:
            parts.append(r"\textbf{" + _escape_segment_preserving_math(tok[2:-2]) + "}")
        elif tok.startswith("*") and tok.endswith("*") and len(tok) > 2:
            parts.append(r"\textit{" + _escape_segment_preserving_math(tok[1:-1]) + "}")
        else:
            parts.append(_escape_segment_preserving_math(tok))
    return "".join(parts)


def escape_url(url: str) -> str:
    """Minimal safe escaping for \\href URLs."""
    return url.replace("%", r"\%").replace("#", r"\#").strip()


def _format_links(links: List[HeaderLink], show_icons: bool) -> str:
    items: List[str] = []
    for lnk in links:
        if not lnk.label.strip():
            continue
        icon_tex = (ICON_MAP.get(lnk.icon, r"\faGlobe") + r"\hspace{2.5pt}") if show_icons else ""
        label_tex = escape_plain_latex(lnk.label.strip())
        if lnk.url.strip():
            items.append(rf"{icon_tex}\href{{{escape_url(lnk.url)}}}{{{label_tex}}}")
        else:
            items.append(f"{icon_tex}{label_tex}")
    return r" \hspace{4pt}$|$\hspace{4pt} ".join(items)


def _section_heading(title: str, layout: LayoutConfig, first: bool = False) -> str:
    gap = "1.5pt" if first else f"{layout.section_gap_pt:.1f}pt"
    if layout.section_box_uppercase:
        # Authentic IITK small-caps header bar
        heading = r"\textsc{\textbf{" + escape_plain_latex(title.upper()) + r"}}"
    else:
        heading = r"\textbf{" + escape_plain_latex(title) + r"}"
    return (
        rf"\vspace{{{gap}}}" + "\n"
        r"\begin{tcolorbox}[iitksec]"
        + heading
        + r"\end{tcolorbox}"
        + rf"\vspace{{{max(1.2, layout.entry_gap_pt * 0.65):.1f}pt}}"
    )


def _entry_bar(entry: EntryItem, layout: LayoutConfig) -> str:
    title_tex = r"\textbf{" + escape_plain_latex(entry.title) + "}"
    parts = [title_tex]
    if entry.subtitle.strip():
        parts.append(r"\textit{" + escape_plain_latex(entry.subtitle.strip()) + "}")
    if entry.tag.strip():
        parts.append(r"\textit{" + escape_plain_latex(entry.tag.strip()) + "}")
    left = r" $|$ ".join(parts)
    if entry.link.strip():
        icon_cmd = {"github": r"\faGithub", "globe": r"\faGlobe", "scholar": r"\faGraduationCap"}.get(
            entry.link_icon, r"\faGithub"
        )
        left += rf" \hspace{{2pt}}\href{{{escape_url(entry.link)}}}{{\color{{iitkaccent}}{icon_cmd}}}"
    right = (r"\mbox{\textit{(" + escape_plain_latex(entry.date.strip()) + ")}}") if entry.date.strip() else ""
    return (
        r"\begin{tcolorbox}[iitksub]"
        + left
        + (r"\hspace{6pt plus 1fill}" + right if right else "")
        + r"\end{tcolorbox}"
    )


def _is_enabled(item_profiles: List[str], profile_id: str) -> bool:
    if profile_id == "master":
        return "master" in item_profiles or len(item_profiles) > 0
    return profile_id in item_profiles


def _render_academics(rows: List[EducationRow], layout: LayoutConfig) -> str:
    if not rows:
        return ""
    lines = [
        r"{\renewcommand{\arraystretch}{" + f"{min(1.18, layout.line_stretch + 0.08):.2f}" + "}",
        r"\setlength{\tabcolsep}{4pt}",
        r"\noindent\begin{tabularx}{\textwidth}{|>{\centering\arraybackslash}p{2.35cm}|>{\centering\arraybackslash}X|>{\centering\arraybackslash}p{6.6cm}|>{\centering\arraybackslash}p{2.15cm}|}",
        r"\hline",
        r"\rowcolor{iitksubbg}\textbf{Year} & \textbf{Degree / Certificate} & \textbf{Institute} & \textbf{CPI / \%} \\",
        r"\hline",
    ]
    for idx, row in enumerate(rows):
        score_tex = escape_plain_latex(row.score)
        if idx == 0 and layout.bold_cpi:
            score_tex = r"\textbf{" + score_tex + "}"
        lines.append(
            f"{escape_plain_latex(row.year)} & {escape_plain_latex(row.degree)} & "
            f"{escape_plain_latex(row.institute)} & {score_tex} \\\\"
        )
        lines.append(r"\hline")
    lines.append(r"\end{tabularx}}")
    return "\n".join(lines)


def _render_achievements(
    items: List[AchievementItem],
    profile_id: str,
    layout: LayoutConfig,
    targets: List[RenderedTarget],
) -> str:
    active = [a for a in items if _is_enabled(a.enabled_profiles, profile_id)]
    if not active:
        return ""
    lines = [rf"\begin{{itemize}}[leftmargin=1.15em, itemsep={layout.bullet_gap_pt:.1f}pt, topsep=1pt, parsep=0pt, partopsep=0pt]"]
    for a in active:
        date_tex = (r"\hspace{8pt plus 1fill}\mbox{\textit{" + escape_plain_latex(a.date.strip()) + "}}") if a.date.strip() else ""
        lines.append(rf"  \item {format_rich_text(a.text)}{date_tex}")
        targets.append(
            RenderedTarget(
                target_id=a.id,
                section="achievements",
                entry_id="achievements",
                entry_title="Achievements",
                bucket="",
                raw_text=a.text,
                plain_text=strip_markdown(a.text),
                in_table=False,
            )
        )
    lines.append(r"\end{itemize}")
    return "\n".join(lines)


def _render_entry_bullets(
    entry: EntryItem,
    bullets: List[BulletItem],
    section: str,
    layout: LayoutConfig,
    use_bucket_table: bool,
    targets: List[RenderedTarget],
) -> str:
    parts: List[str] = [_entry_bar(entry, layout)]
    if entry.banner_note.strip():
        parts.append(
            r"\vspace{0.8pt}\noindent\hspace{2pt}{\footnotesize "
            + format_rich_text(entry.banner_note.strip())
            + r"}\par\vspace{0.8pt}"
        )
    else:
        parts.append(r"\vspace{0.8pt}")

    if use_bucket_table and bullets:
        # Group consecutive bullets sharing the same bucket label (like consult.tex)
        grouped: List[Tuple[str, List[BulletItem]]] = []
        for b in bullets:
            b_label = b.bucket.strip() or "Point"
            if grouped and grouped[-1][0] == b_label:
                grouped[-1][1].append(b)
            else:
                grouped.append((b_label, [b]))

        col_cm = layout.bucket_col_cm
        parts.append(r"{\renewcommand{\arraystretch}{" + f"{min(1.16, layout.line_stretch + 0.04):.2f}" + "}")
        parts.append(r"\setlength{\tabcolsep}{4pt}")
        parts.append(r"\setlength{\extrarowheight}{1.8pt}")
        parts.append(
            rf"\noindent\begin{{tabular}}{{|>{{\centering\arraybackslash\columncolor{{iitkbucketbg}}}}m{{{col_cm:.2f}cm}}|>{{\raggedright\arraybackslash}}m{{\dimexpr\textwidth-{col_cm:.2f}cm-16pt-1.2pt\relax}}|}}"
        )
        parts.append(r"\hline")
        for label, group_bullets in grouped:
            cell_lines: List[str] = []
            for b in group_bullets:
                cell_lines.append(r"$\bullet$\hspace{2.5pt}" + format_rich_text(b.text))
                targets.append(
                    RenderedTarget(
                        target_id=b.id,
                        section=section,
                        entry_id=entry.id,
                        entry_title=entry.title,
                        bucket=label,
                        raw_text=b.text,
                        plain_text=strip_markdown(b.text),
                        in_table=True,
                    )
                )
            joined = r" \newline ".join(cell_lines)
            parts.append(
                r"\textbf{" + escape_plain_latex(label) + r"} & " + joined + r" \tabularnewline"
            )
            parts.append(r"\hline")
        parts.append(r"\end{tabular}}")
    elif bullets:
        parts.append(
            rf"\begin{{itemize}}[leftmargin=1.15em, itemsep={layout.bullet_gap_pt:.1f}pt, topsep=0.6pt, parsep=0pt, partopsep=0pt]"
        )
        for b in bullets:
            parts.append(rf"  \item {format_rich_text(b.text)}")
            targets.append(
                RenderedTarget(
                    target_id=b.id,
                    section=section,
                    entry_id=entry.id,
                    entry_title=entry.title,
                    bucket=b.bucket.strip(),
                    raw_text=b.text,
                    plain_text=strip_markdown(b.text),
                    in_table=False,
                )
            )
        parts.append(r"\end{itemize}")
    return "\n".join(parts)


def _render_entries_section(
    entries: List[EntryItem],
    section: str,
    profile_id: str,
    layout: LayoutConfig,
    targets: List[RenderedTarget],
) -> str:
    if layout.style == "consult":
        use_table = True
    elif layout.style == "hybrid":
        use_table = section in ("experience", "pors", "extracurriculars")
    else:
        # Classic uses shaded/clean bucket table only for experience if buckets are set, matching sde.tex!
        use_table = section in ("experience",)

    blocks: List[str] = []
    for entry in entries:
        if not _is_enabled(entry.enabled_profiles, profile_id):
            continue
        bullets = [b for b in entry.bullets if _is_enabled(b.enabled_profiles, profile_id)]
        if not bullets and not entry.banner_note.strip():
            continue
        has_buckets = any(b.bucket.strip() for b in bullets)
        blocks.append(
            _render_entry_bullets(
                entry,
                bullets,
                section=section,
                layout=layout,
                use_bucket_table=use_table and has_buckets,
                targets=targets,
            )
        )
    if not blocks:
        return ""
    sep = f"\n\\vspace{{{layout.entry_gap_pt:.1f}pt}}\n"
    return sep.join(blocks)


def _render_skills(groups: List[SkillGroup], profile_id: str, layout: LayoutConfig) -> str:
    active = [g for g in groups if _is_enabled(g.enabled_profiles, profile_id)]
    if not active:
        return ""
    col_spec = "|".join([r">{\raggedright\arraybackslash}X"] * len(active))
    lines = [
        r"{\renewcommand{\arraystretch}{" + f"{min(1.18, layout.line_stretch + 0.06):.2f}" + "}",
        r"\setlength{\tabcolsep}{5pt}",
        rf"\noindent\begin{{tabularx}}{{\textwidth}}{{|{col_spec}|}}",
        r"\hline",
        r"\rowcolor{iitksubbg}" + " & ".join(r"\textbf{" + escape_plain_latex(g.category) + "}" for g in active) + r" \\",
        r"\hline",
        " & ".join(escape_plain_latex(g.values) for g in active) + r" \\",
        r"\hline",
        r"\end{tabularx}}",
    ]
    return "\n".join(lines)


def _render_courses(courses: List[CourseItem], profile_id: str, layout: LayoutConfig) -> str:
    active = [c for c in courses if _is_enabled(c.enabled_profiles, profile_id)]
    if not active:
        return ""
    ncols = max(3, min(5, layout.course_columns))
    col_spec = "|".join([r">{\centering\arraybackslash}X"] * ncols)
    lines = [
        r"{\renewcommand{\arraystretch}{" + f"{min(1.16, layout.line_stretch + 0.04):.2f}" + "}",
        r"\setlength{\tabcolsep}{3pt}",
        rf"\noindent\begin{{tabularx}}{{\textwidth}}{{|{col_spec}|}}",
        r"\hline",
    ]
    for i in range(0, len(active), ncols):
        chunk = active[i : i + ncols]
        row_cells = [escape_plain_latex(c.name) for c in chunk]
        while len(row_cells) < ncols:
            row_cells.append("")
        lines.append(" & ".join(row_cells) + r" \\")
        lines.append(r"\hline")
    lines.append(r"\end{tabularx}}")
    return "\n".join(lines)


def generate_latex(doc: ResumeDocument, profile_id: str | None = None) -> Tuple[str, ProfileConfig, List[RenderedTarget]]:
    """Build complete warning-free IITK LaTeX + target manifest for PDF X-Ray analysis."""
    pid = profile_id or doc.active_profile_id
    profile = doc.profiles.get(pid)
    if profile is None:
        profile = next(iter(doc.profiles.values())) if doc.profiles else ProfileConfig(id=pid, name=pid.upper(), track="sde")

    layout = profile.layout
    palette = THEME_PALETTES.get(layout.theme, THEME_PALETTES["iitk_gray"])
    targets: List[RenderedTarget] = []

    microtype_line = r"\usepackage{microtype}" if layout.use_microtype else ""
    paper_opts = f"{layout.paper_size}, margin={layout.margin_in:.3f}in"
    base_pt = layout.font_size_pt
    leading_pt = round(base_pt * 1.19 * layout.line_stretch, 2)

    preamble = f"""% Generated by ResumeForge IITK — Dense SPO-Ready LaTeX (profile: {profile.id})
\\documentclass[10pt]{{extarticle}}
\\usepackage[{paper_opts}]{{geometry}}
\\usepackage[T1]{{fontenc}}
\\usepackage[utf8]{{inputenc}}
\\usepackage{{lmodern}}
{microtype_line}
\\usepackage[most]{{tcolorbox}}
\\usepackage{{enumitem}}
\\usepackage{{tabularx}}
\\usepackage{{colortbl}}
\\usepackage{{array}}
\\usepackage{{xcolor}}
\\usepackage{{fontawesome}}
\\usepackage[hidelinks]{{hyperref}}

\\definecolor{{iitksecbg}}{{RGB}}{{{palette['sec_bg']}}}
\\definecolor{{iitksecfg}}{{RGB}}{{{palette['sec_fg']}}}
\\definecolor{{iitksubbg}}{{RGB}}{{{palette['sub_bg']}}}
\\definecolor{{iitksubfg}}{{RGB}}{{{palette['sub_fg']}}}
\\definecolor{{iitkbucketbg}}{{RGB}}{{{palette['bucket_bg']}}}
\\definecolor{{iitkaccent}}{{RGB}}{{{palette['accent']}}}
\\definecolor{{iitkrule}}{{RGB}}{{{palette['rule']}}}

\\pagestyle{{empty}}
\\setlength{{\\parindent}}{{0pt}}
\\setlength{{\\parskip}}{{0pt}}
\\linespread{{{layout.line_stretch:.2f}}}
\\raggedbottom
\\sloppy
\\setlength{{\\hfuzz}}{{1pt}}

\\tcbset{{
  iitksec/.style={{
    enhanced,
    colback=iitksecbg,
    colframe=iitksecbg,
    coltext=iitksecfg,
    boxrule=0pt,
    arc=0pt,
    outer arc=0pt,
    left=4pt,
    right=4pt,
    top=2.2pt,
    bottom=2.2pt,
    boxsep=0pt,
    before skip=0pt,
    after skip=0pt,
    width=\\textwidth,
    fontupper=\\normalsize,
  }},
  iitksub/.style={{
    enhanced,
    colback=iitksubbg,
    colframe=iitksubbg,
    coltext=iitksubfg,
    boxrule=0pt,
    arc=0pt,
    outer arc=0pt,
    left=4pt,
    right=4pt,
    top=1.8pt,
    bottom=1.8pt,
    boxsep=0pt,
    before skip=0pt,
    after skip=0pt,
    width=\\textwidth,
  }}
}}

\\begin{{document}}
\\fontsize{{{base_pt:.2f}pt}}{{{leading_pt:.2f}pt}}\\selectfont
"""

    h = doc.header
    display_name = h.name.strip() or "Your Full Name"
    display_sub = h.subtitle.strip() or "Indian Institute of Technology Kanpur"
    display_dept = h.department.strip() or "Degree & Department"
    r1_links = _format_links(h.links_row1, layout.show_header_icons)
    r2_items = list(h.links_row2)
    if h.phone.strip():
        r2_items.append(HeaderLink(id="_phone", icon="phone", label=h.phone.strip(), url=""))
    r2_links = _format_links(r2_items, layout.show_header_icons)
    header_block = f"""% === HEADER ===
\\noindent{{\\fontsize{{{base_pt + 9.0:.1f}pt}}{{{base_pt + 11.0:.1f}pt}}\\selectfont\\textbf{{\\color{{iitksecfg}}{escape_plain_latex(display_name)}}}}}\\par
\\vspace{{1.2pt}}
\\noindent\\begin{{tabularx}}{{\\textwidth}}{{@{{}}X r@{{}}}}
{escape_plain_latex(display_sub)} & {r1_links} \\\\
{escape_plain_latex(display_dept)} & {r2_links} \\\\
\\end{{tabularx}}
\\vspace{{1.2pt}}
{{\\color{{iitkrule}}\\hrule height 0.9pt}}
\\vspace{{2.0pt}}
"""

    sections_tex: List[str] = []
    first_section = True

    for sec_key in profile.layout.section_order:
        if sec_key in profile.hidden_sections:
            continue
        sec_title = profile.section_titles.get(sec_key, sec_key.title())
        body = ""
        if sec_key == "academics":
            active_edu = [e for e in doc.education if _is_enabled(e.enabled_profiles, pid)]
            body = _render_academics(active_edu, layout)
        elif sec_key == "achievements":
            body = _render_achievements(doc.achievements, pid, layout, targets)
        elif sec_key == "experience":
            body = _render_entries_section(doc.experience, "experience", pid, layout, targets)
        elif sec_key == "projects":
            body = _render_entries_section(doc.projects, "projects", pid, layout, targets)
        elif sec_key == "competitions":
            body = _render_entries_section(doc.competitions, "competitions", pid, layout, targets)
        elif sec_key == "skills":
            body = _render_skills(doc.skills, pid, layout)
        elif sec_key == "courses":
            body = _render_courses(doc.courses, pid, layout)
        elif sec_key == "pors":
            body = _render_entries_section(doc.pors, "pors", pid, layout, targets)
        elif sec_key == "extracurriculars":
            body = _render_entries_section(doc.extracurriculars, "extracurriculars", pid, layout, targets)

        if body.strip():
            sections_tex.append(_section_heading(sec_title, layout, first=first_section) + "\n" + body)
            first_section = False

    if not sections_tex:
        sections_tex.append(
            r"\vspace{24pt}\begin{center}{\color{gray}\textit{Add your Academic Qualifications, Experience, Projects, and PoRs on the left to build your IIT Kanpur resume live.}}\end{center}"
        )

    tex = preamble + "\n" + header_block + "\n" + "\n\n".join(sections_tex) + "\n\\end{document}\n"
    return tex, profile, targets
