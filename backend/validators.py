"""IIT Kanpur Format & Resume Hygiene Validator Engine.

Catches real campus-specific formatting errors before a student submits to SPO:
  - IITK Roll Number format & batch detection (21xxx–26xxx, 6-8 digits)
  - Campus email (@iitk.ac.in) vs. personal email
  - Phone number (+91 / 10-digit Indian mobile)
  - CPI scale (0.00–10.00) & Class X/XII percentage format (%)
  - LinkedIn / GitHub / Codeforces / Portfolio URL hygiene
  - Date range consistency (Mon'YY - Mon'YY / Present, no 'Sept' vs 'Sep' mismatch)
  - First-person pronouns (I, my, me, we, our) in resume bullets
  - Trailing period consistency across bullets
  - Duplicate bullets across entries
"""

from __future__ import annotations

import re
from typing import Dict, List

from .latex_generator import strip_markdown
from .models import ProfileConfig, ResumeDocument


MONTH_RE = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)'\d{2}"
DATE_RANGE_RE = re.compile(rf"^{MONTH_RE}(?:\s*-\s*(?:{MONTH_RE}|Present|Ongoing))?$", re.IGNORECASE)
FIRST_PERSON_RE = re.compile(r"\b(i|my|me|mine|we|our|ours|myself)\b", re.IGNORECASE)


def _check(
    check_id: str,
    category: str,
    label: str,
    status: str,  # pass | warn | error | info
    message: str,
    field: str = "",
) -> Dict:
    return {
        "id": check_id,
        "category": category,
        "label": label,
        "status": status,
        "message": message,
        "field": field,
    }


def validate_document(doc: ResumeDocument, profile: ProfileConfig) -> Dict:
    """Run all IITK-specific format, link, date, and style hygiene checks."""
    checks: List[Dict] = []
    h = doc.header
    pid = profile.id

    # 1. Full Name
    name = h.name.strip()
    if not name:
        checks.append(_check("name", "Identity", "Full Name", "error", "Enter your full name as registered on the SPO portal.", "header.name"))
    elif name != name.title() and name.isupper():
        checks.append(_check("name", "Identity", "Full Name", "warn", "Use Title Case (e.g., Priya Verma) instead of ALL CAPS.", "header.name"))
    elif len(name.split()) < 2:
        checks.append(_check("name", "Identity", "Full Name", "warn", "Include both first and last name as on your academic record.", "header.name"))
    else:
        checks.append(_check("name", "Identity", "Full Name", "pass", f"Looks good ({name}).", "header.name"))

    # 2. IITK Roll Number (optional in PDF, checked strictly if filled)
    roll = h.roll_hint.strip()
    if not roll:
        checks.append(_check("roll", "Identity", "IITK Roll Number", "info", "Optional for SPO formatting check (not printed unless desired). Format: 6–8 digits (e.g., 240123).", "header.roll_hint"))
    elif re.fullmatch(r"(19|2[0-6])\d{4,6}", roll):
        batch = f"Y{roll[:2]}"
        checks.append(_check("roll", "Identity", "IITK Roll Number", "pass", f"Valid IITK Roll Number detected ({batch} batch).", "header.roll_hint"))
    else:
        checks.append(_check("roll", "Identity", "IITK Roll Number", "error", "Invalid IITK Roll No. Use 6–8 digits starting with batch year (e.g., 23xxxx / 24xxxx / 26xxxx).", "header.roll_hint"))

    # 3. Department / Program
    dept = h.department.strip()
    if not dept:
        checks.append(_check("dept", "Identity", "Department & Program", "warn", "Add your degree & department (e.g., B.Tech. in Electrical Engineering).", "header.department"))
    else:
        checks.append(_check("dept", "Identity", "Department & Program", "pass", "Department & degree line present.", "header.department"))

    # 4. Phone Number (optional)
    phone = h.phone.strip().replace(" ", "").replace("-", "")
    if phone:
        clean_ph = re.sub(r"^\+91", "", phone)
        if re.fullmatch(r"[6-9]\d{9}", clean_ph):
            checks.append(_check("phone", "Identity", "Phone Number", "pass", "Valid 10-digit Indian mobile number.", "header.phone"))
        else:
            checks.append(_check("phone", "Identity", "Phone Number", "error", "Phone must be a valid 10-digit Indian mobile number (with optional +91).", "header.phone"))

    # 5. Links & Campus Email
    all_links = list(h.links_row1) + list(h.links_row2)
    email_links = [l for l in all_links if l.icon == "email" and (l.label.strip() or l.url.strip())]
    if not email_links:
        checks.append(_check("email", "Links", "IITK Email (@iitk.ac.in)", "error", "Add your official @iitk.ac.in email in Header Links.", "header.links"))
    else:
        em = email_links[0]
        candidate = em.url.replace("mailto:", "").strip() or em.label.strip()
        if re.fullmatch(r"[a-zA-Z0-9._%+-]+@iitk\.ac\.in", candidate):
            checks.append(_check("email", "Links", "IITK Email (@iitk.ac.in)", "pass", f"Official campus email verified ({candidate}).", "header.links"))
        elif re.fullmatch(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", candidate):
            checks.append(_check("email", "Links", "IITK Email (@iitk.ac.in)", "warn", "Personal email detected. SPO recommends using your official @iitk.ac.in address.", "header.links"))
        else:
            checks.append(_check("email", "Links", "IITK Email (@iitk.ac.in)", "error", "Email format looks invalid. Example: username@iitk.ac.in", "header.links"))

    for lnk in all_links:
        lbl = lnk.label.strip()
        url = lnk.url.strip()
        if not lbl and not url:
            continue
        if lnk.icon == "linkedin":
            if url and not re.search(r"linkedin\.com/in/", url, re.IGNORECASE):
                checks.append(_check(f"lnk_{lnk.id}", "Links", "LinkedIn URL", "warn", "LinkedIn URL should contain linkedin.com/in/<handle>.", "header.links"))
            elif url and not url.startswith("http"):
                checks.append(_check(f"lnk_{lnk.id}", "Links", "LinkedIn URL", "error", "Prefix LinkedIn URL with https://", "header.links"))
            elif url:
                checks.append(_check(f"lnk_{lnk.id}", "Links", "LinkedIn URL", "pass", "Valid LinkedIn profile link.", "header.links"))
        elif lnk.icon == "github":
            if url and not re.search(r"github\.com/[A-Za-z0-9-]+", url, re.IGNORECASE):
                checks.append(_check(f"lnk_{lnk.id}", "Links", "GitHub URL", "warn", "GitHub URL should look like https://github.com/<username>.", "header.links"))
            elif url and not url.startswith("http"):
                checks.append(_check(f"lnk_{lnk.id}", "Links", "GitHub URL", "error", "Prefix GitHub URL with https://", "header.links"))
            elif url:
                checks.append(_check(f"lnk_{lnk.id}", "Links", "GitHub URL", "pass", "Valid GitHub profile link.", "header.links"))
        elif lnk.icon in ("code", "globe", "scholar") and url and not url.startswith(("http://", "https://")):
            checks.append(_check(f"lnk_{lnk.id}", "Links", f"{lnk.icon.title()} URL", "error", f"URL for '{lbl or lnk.icon}' must start with https://", "header.links"))

    # 6. Academic Qualifications (CPI & % checks)
    if not doc.education:
        checks.append(_check("edu_empty", "Academics", "Education Table", "error", "Add your IIT Kanpur degree, Class XII, and Class X rows.", "academics"))
    else:
        for idx, row in enumerate(doc.education):
            sc = row.score.strip()
            deg = row.degree.strip() or f"Row {idx+1}"
            if not sc:
                checks.append(_check(f"edu_{idx}", "Academics", deg, "error", "Missing CPI / percentage score.", "academics"))
                continue
            if "/" in sc:
                m = re.search(r"(\d+(?:\.\d+)?)\s*/\s*(\d+(?:\.\d+)?)", sc)
                if m:
                    num, denom = float(m.group(1)), float(m.group(2))
                    if denom == 10 and 0 <= num <= 10:
                        checks.append(_check(f"edu_{idx}", "Academics", deg, "pass", f"Valid CPI format ({sc}).", "academics"))
                    else:
                        checks.append(_check(f"edu_{idx}", "Academics", deg, "error", f"Score '{sc}' looks out of range for a 10-point CPI scale.", "academics"))
                else:
                    checks.append(_check(f"edu_{idx}", "Academics", deg, "error", f"Invalid score format '{sc}'. Use e.g. 8.6 / 10.0.", "academics"))
            elif "%" in sc:
                m = re.search(r"(\d+(?:\.\d+)?)\s*%", sc)
                if m and 0 <= float(m.group(1)) <= 100:
                    checks.append(_check(f"edu_{idx}", "Academics", deg, "pass", f"Valid percentage ({sc}).", "academics"))
                else:
                    checks.append(_check(f"edu_{idx}", "Academics", deg, "error", f"Percentage '{sc}' must be between 0% and 100%.", "academics"))
            else:
                checks.append(_check(f"edu_{idx}", "Academics", deg, "warn", f"Add unit to '{sc}' (use '/ 10.0' for CPI or '%' for board marks).", "academics"))

    # 7. Date format consistency, pronouns, trailing periods, duplicates
    def enabled(lst: List[str]) -> bool:
        return (len(lst) > 0) if pid == "master" else (pid in lst)

    bad_dates: List[str] = []
    pronoun_hits: List[str] = []
    period_ends = 0
    no_period_ends = 0
    seen_bullets: Dict[str, str] = {}
    dup_hits: List[str] = []

    for sec_name in ("experience", "projects", "competitions", "pors", "extracurriculars"):
        if sec_name in profile.hidden_sections:
            continue
        for e in getattr(doc, sec_name):
            if not enabled(e.enabled_profiles):
                continue
            d = e.date.strip()
            if d and not DATE_RANGE_RE.match(d):
                bad_dates.append(f"{e.title or sec_name}: '{d}'")
            for b in e.bullets:
                if not enabled(b.enabled_profiles):
                    continue
                plain = strip_markdown(b.text)
                if not plain:
                    continue
                if FIRST_PERSON_RE.search(plain):
                    pronoun_hits.append(f"{e.title or sec_name}")
                if plain.endswith("."):
                    period_ends += 1
                else:
                    no_period_ends += 1
                norm = re.sub(r"[^a-z0-9]+", " ", plain.lower()).strip()
                if len(norm) > 25:
                    if norm in seen_bullets:
                        dup_hits.append(f"'{e.title}' repeats bullet from '{seen_bullets[norm]}'")
                    else:
                        seen_bullets[norm] = e.title or sec_name

    if bad_dates:
        checks.append(_check("dates", "Style", "Date Format Consistency", "warn", f"Use standard IITK style like Mon'YY - Mon'YY (e.g., May'26 - Jul'26). Check: {bad_dates[0]}", "entries"))
    elif any(getattr(doc, s) for s in ("experience", "projects", "pors")):
        checks.append(_check("dates", "Style", "Date Format Consistency", "pass", "All entry dates follow uniform Mon'YY format.", "entries"))

    if pronoun_hits:
        checks.append(_check("pronouns", "Style", "No First-Person Pronouns", "error", f"Remove 'I / my / we / our' from bullets ({', '.join(dict.fromkeys(pronoun_hits))}).", "entries"))
    elif period_ends + no_period_ends > 0:
        checks.append(_check("pronouns", "Style", "No First-Person Pronouns", "pass", "Zero first-person pronouns detected.", "entries"))

    if period_ends > 0 and no_period_ends > 0:
        checks.append(_check("periods", "Style", "Bullet Punctuation Consistency", "warn", f"Mixed endings: {period_ends} bullets end with '.' and {no_period_ends} do not. Pick one style consistently.", "entries"))
    elif period_ends + no_period_ends > 0:
        checks.append(_check("periods", "Style", "Bullet Punctuation Consistency", "pass", "Consistent trailing punctuation across all bullets.", "entries"))

    if dup_hits:
        checks.append(_check("dups", "Style", "No Duplicate Bullets", "error", dup_hits[0], "entries"))

    errors = sum(1 for c in checks if c["status"] == "error")
    warnings = sum(1 for c in checks if c["status"] == "warn")
    passed = sum(1 for c in checks if c["status"] == "pass")

    return {
        "errors": errors,
        "warnings": warnings,
        "passed": passed,
        "total": len(checks),
        "checks": checks,
    }
