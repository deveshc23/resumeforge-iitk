"""Spotless, PII-free blank IIT Kanpur document for first-time users.

No pre-filled fake person details — every input opens clean with helpful IITK placeholders.
"""

from __future__ import annotations

from .models import (
    HeaderInfo,
    HeaderLink,
    LayoutConfig,
    ProfileConfig,
    ResumeDocument,
)


def create_blank_document() -> ResumeDocument:
    return ResumeDocument(
        active_profile_id="sde",
        header=HeaderInfo(
            name="",
            subtitle="Pre-Final Year Undergraduate | Indian Institute of Technology Kanpur",
            department="",
            roll_hint="",
            links_row1=[
                HeaderLink(id="lnk_email", icon="email", label="", url=""),
                HeaderLink(id="lnk_li", icon="linkedin", label="", url=""),
            ],
            links_row2=[
                HeaderLink(id="lnk_gh", icon="github", label="", url=""),
                HeaderLink(id="lnk_cf", icon="code", label="", url=""),
            ],
        ),
        education=[],
        achievements=[],
        experience=[],
        projects=[],
        competitions=[],
        skills=[],
        courses=[],
        pors=[],
        extracurriculars=[],
        profiles={
            "sde": ProfileConfig(
                id="sde",
                name="SDE",
                track="sde",
                description="Systems, backend, DSA & latency-focused 1-pager (classic IITK layout).",
                layout=LayoutConfig(style="classic", density="iitk_standard", theme="iitk_gray", margin_in=0.18, font_size_pt=9.2, section_gap_pt=3.6, entry_gap_pt=2.2, line_stretch=1.01),
                hidden_sections=["extracurriculars"],
            ),
            "quant": ProfileConfig(
                id="quant",
                name="Quant",
                track="quant",
                description="Math, stochastic modelling, C++ systems & alpha research 1-pager.",
                layout=LayoutConfig(style="classic", density="iitk_standard", theme="slate_navy", margin_in=0.18, font_size_pt=9.2, section_gap_pt=3.8, entry_gap_pt=2.2, line_stretch=1.01),
                hidden_sections=["extracurriculars"],
            ),
            "consult": ProfileConfig(
                id="consult",
                name="Consult / PM",
                track="consult",
                description="Authentic IITK shaded left-column bucket grid (Objective / Approach / Impact).",
                layout=LayoutConfig(
                    style="consult",
                    density="iitk_standard",
                    theme="iitk_gray",
                    margin_in=0.18,
                    font_size_pt=9.0,
                    section_gap_pt=3.6,
                    entry_gap_pt=2.2,
                    line_stretch=1.02,
                    bucket_col_cm=1.95,
                    section_order=[
                        "academics",
                        "achievements",
                        "experience",
                        "projects",
                        "competitions",
                        "pors",
                        "extracurriculars",
                        "skills",
                        "courses",
                    ],
                ),
                hidden_sections=["skills", "courses"],
            ),
            "ml_ds": ProfileConfig(
                id="ml_ds",
                name="ML / DS",
                track="ml_ds",
                description="Applied ML, ranking, statistical rigor & experimental metrics 1-pager.",
                layout=LayoutConfig(style="hybrid", density="iitk_standard", theme="deep_teal", margin_in=0.18, font_size_pt=9.2, section_gap_pt=3.8, entry_gap_pt=2.2, line_stretch=1.01),
                hidden_sections=["extracurriculars"],
            ),
            "core": ProfileConfig(
                id="core",
                name="Core",
                track="core",
                description="Hardware, core engineering & academic excellence 1-pager.",
                layout=LayoutConfig(style="classic", density="balanced", theme="charcoal_ink", margin_in=0.20, font_size_pt=9.4, section_gap_pt=4.5, entry_gap_pt=2.8, line_stretch=1.04),
                hidden_sections=["extracurriculars"],
            ),
            "master": ProfileConfig(
                id="master",
                name="Master (2p)",
                track="master",
                description="Complete union of every verified experience, project, PoR & achievement.",
                layout=LayoutConfig(
                    style="hybrid",
                    density="balanced",
                    theme="iitk_gray",
                    margin_in=0.20,
                    font_size_pt=9.4,
                    section_gap_pt=4.5,
                    entry_gap_pt=2.8,
                    line_stretch=1.03,
                    force_single_page=False,
                ),
                hidden_sections=[],
            ),
        },
    )
