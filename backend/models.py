from __future__ import annotations

from typing import Dict, List, Literal, Optional
from pydantic import BaseModel, Field


LayoutStyle = Literal["classic", "consult", "hybrid"]
DensityPreset = Literal["ultra_tight", "iitk_standard", "balanced"]
ThemePreset = Literal["iitk_gray", "slate_navy", "deep_teal", "burgundy_exec", "charcoal_ink"]
TrackId = Literal["master", "sde", "quant", "consult", "ml_ds", "core"]


class HeaderLink(BaseModel):
    id: str
    icon: Literal["email", "linkedin", "github", "code", "globe", "phone", "scholar"] = "globe"
    label: str
    url: str = ""


class HeaderInfo(BaseModel):
    name: str = ""
    subtitle: str = "Pre-Final Year Undergraduate | Indian Institute of Technology Kanpur"
    department: str = ""
    roll_hint: str = ""
    phone: str = ""
    links_row1: List[HeaderLink] = Field(default_factory=list)
    links_row2: List[HeaderLink] = Field(default_factory=list)


class EducationRow(BaseModel):
    id: str
    year: str
    degree: str
    institute: str
    score: str
    enabled_profiles: List[str] = Field(default_factory=lambda: ["master", "sde", "quant", "consult", "ml_ds", "core"])


class BulletItem(BaseModel):
    id: str
    text: str
    bucket: str = ""  # Optional left-column label for consult/hybrid table rows (e.g. Objective, Approach, Impact)
    enabled_profiles: List[str] = Field(default_factory=lambda: ["master", "sde", "quant", "consult", "ml_ds", "core"])


class EntryItem(BaseModel):
    id: str
    title: str
    subtitle: str = ""
    tag: str = ""  # e.g. "Self Project", "Term Paper", "Intern"
    date: str = ""
    link: str = ""
    link_icon: Literal["github", "globe", "scholar"] = "github"
    banner_note: str = ""  # Optional line below title bar (like Award line in consult.tex PoR)
    importance: Literal["high", "medium", "low"] = "high"
    bullets: List[BulletItem] = Field(default_factory=list)
    enabled_profiles: List[str] = Field(default_factory=lambda: ["master", "sde", "quant", "consult", "ml_ds", "core"])


class AchievementItem(BaseModel):
    id: str
    text: str
    date: str = ""
    enabled_profiles: List[str] = Field(default_factory=lambda: ["master", "sde", "quant", "consult", "ml_ds", "core"])


class SkillGroup(BaseModel):
    id: str
    category: str
    values: str
    enabled_profiles: List[str] = Field(default_factory=lambda: ["master", "sde", "quant", "consult", "ml_ds", "core"])


class CourseItem(BaseModel):
    id: str
    name: str
    tag: str = ""
    enabled_profiles: List[str] = Field(default_factory=lambda: ["master", "sde", "quant", "consult", "ml_ds", "core"])


class LayoutConfig(BaseModel):
    style: LayoutStyle = "classic"
    density: DensityPreset = "iitk_standard"
    theme: ThemePreset = "iitk_gray"
    paper_size: Literal["a4paper", "letterpaper"] = "a4paper"
    margin_in: float = Field(default=0.19, ge=0.14, le=0.45)
    font_size_pt: float = Field(default=9.2, ge=8.0, le=10.5)
    section_gap_pt: float = Field(default=4.0, ge=1.0, le=12.0)
    entry_gap_pt: float = Field(default=2.5, ge=0.5, le=10.0)
    line_stretch: float = Field(default=1.02, ge=0.90, le=1.22)
    bullet_gap_pt: float = Field(default=0.8, ge=0.0, le=4.0)
    show_header_icons: bool = True
    bold_cpi: bool = True
    compact_tables: bool = True
    use_microtype: bool = True
    section_box_uppercase: bool = True
    force_single_page: bool = True
    course_columns: int = Field(default=4, ge=3, le=5)
    bucket_col_cm: float = Field(default=1.85, ge=1.4, le=2.8)
    section_order: List[str] = Field(
        default_factory=lambda: [
            "academics",
            "achievements",
            "experience",
            "projects",
            "competitions",
            "skills",
            "courses",
            "pors",
            "extracurriculars",
        ]
    )


class ProfileConfig(BaseModel):
    id: str
    name: str
    track: TrackId
    description: str = ""
    layout: LayoutConfig = Field(default_factory=LayoutConfig)
    section_titles: Dict[str, str] = Field(
        default_factory=lambda: {
            "academics": "Academic Qualifications",
            "achievements": "Achievements",
            "experience": "Work Experience",
            "projects": "Key Projects",
            "competitions": "Key Competitions",
            "skills": "Technical Skills",
            "courses": "Relevant Courses",
            "pors": "Positions of Responsibility",
            "extracurriculars": "Extra-Curriculars",
        }
    )
    hidden_sections: List[str] = Field(default_factory=list)


class ResumeDocument(BaseModel):
    schema_version: str = "1.0"
    active_profile_id: str = "sde"
    header: HeaderInfo
    education: List[EducationRow] = Field(default_factory=list)
    achievements: List[AchievementItem] = Field(default_factory=list)
    experience: List[EntryItem] = Field(default_factory=list)
    projects: List[EntryItem] = Field(default_factory=list)
    competitions: List[EntryItem] = Field(default_factory=list)
    skills: List[SkillGroup] = Field(default_factory=list)
    courses: List[CourseItem] = Field(default_factory=list)
    pors: List[EntryItem] = Field(default_factory=list)
    extracurriculars: List[EntryItem] = Field(default_factory=list)
    profiles: Dict[str, ProfileConfig] = Field(default_factory=dict)


class CompileRequest(BaseModel):
    document: ResumeDocument
    profile_id: Optional[str] = None
    include_xray: bool = True


class AIRewriteRequest(BaseModel):
    provider: Literal["gemini", "groq", "ollama"] = "gemini"
    api_key: str = ""
    ollama_url: str = "http://localhost:11434"
    model: str = ""
    bullet_text: str
    track: str = "sde"
    context_title: str = ""
    target_min_words: int = 20
    target_max_words: int = 28
    user_notes: str = ""
