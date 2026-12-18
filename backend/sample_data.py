"""100% synthetic IIT Kanpur demo resume showcasing classic, consult, and master layouts.

Zero real student PII is stored here. Includes a mix of crisp edge-to-edge bullets and
a couple of intentionally imperfect (midway-ending / superficial) bullets so students
immediately see the Line-Fill X-Ray and Depth Auditor catch real issues on first load.
"""

from __future__ import annotations

from .models import (
    AchievementItem,
    BulletItem,
    CourseItem,
    EducationRow,
    EntryItem,
    HeaderInfo,
    HeaderLink,
    LayoutConfig,
    ProfileConfig,
    ResumeDocument,
    SkillGroup,
)


def create_demo_document() -> ResumeDocument:
    all_profiles = ["master", "sde", "quant", "consult", "ml_ds", "core"]

    return ResumeDocument(
        active_profile_id="sde",
        header=HeaderInfo(
            name="Aarav Mehta",
            subtitle="Pre-Final Year Undergraduate | Indian Institute of Technology Kanpur",
            department="B.Tech. in Electrical Engineering (Minor: Statistics & Data Science)",
            links_row1=[
                HeaderLink(id="lnk_email", icon="email", label="aaravm24@iitk.ac.in", url="mailto:aaravm24@iitk.ac.in"),
                HeaderLink(id="lnk_li", icon="linkedin", label="aarav-mehta-iitk", url="https://linkedin.com"),
            ],
            links_row2=[
                HeaderLink(id="lnk_cf", icon="code", label="aarav_cf (1742)", url="https://codeforces.com"),
                HeaderLink(id="lnk_gh", icon="github", label="aaravmehta-dev", url="https://github.com"),
            ],
        ),
        education=[
            EducationRow(
                id="edu_1",
                year="2024 - Present",
                degree="B.Tech. in Electrical Engineering",
                institute="Indian Institute of Technology Kanpur",
                score="8.8 / 10.0",
                enabled_profiles=all_profiles,
            ),
            EducationRow(
                id="edu_2",
                year="2024",
                degree="Class XII (CBSE)",
                institute="Delhi Public School, R.K. Puram",
                score="96.2%",
                enabled_profiles=all_profiles,
            ),
            EducationRow(
                id="edu_3",
                year="2022",
                degree="Class X (ICSE)",
                institute="St. Xavier's High School",
                score="97.4%",
                enabled_profiles=all_profiles,
            ),
        ],
        achievements=[
            AchievementItem(
                id="ach_1",
                text="Secured **All India Rank 1,428** in **JEE Advanced 2024** among 1.80L+ candidates and **top 0.5%** in JEE Mains.",
                date="Jun '24",
                enabled_profiles=all_profiles,
            ),
            AchievementItem(
                id="ach_2",
                text="**National Finalist (Top 25 of 6,400+ teams)** at **QuantCraft India Challenge** for systematic intraday alpha research.",
                date="Jan '26",
                enabled_profiles=["master", "quant", "ml_ds", "sde", "consult"],
            ),
            AchievementItem(
                id="ach_3",
                text="Achieved **Expert (1742)** on Codeforces and **4-Star** on CodeChef; ranked top 120 in **ICPC India Online Preliminaries**.",
                date="Nov '25",
                enabled_profiles=["master", "sde", "quant"],
            ),
            AchievementItem(
                id="ach_4",
                text="Awarded **Academic Excellence Award (2024-25)** by IIT Kanpur Senate for placing in the top 5% of Electrical Engineering.",
                date="Apr '25",
                enabled_profiles=["master", "core", "consult", "quant"],
            ),
        ],
        experience=[
            EntryItem(
                id="exp_1",
                title="Software Engineering Intern",
                subtitle="VectorPay Technologies, Bengaluru",
                tag="Summer Intern",
                date="May'26 - Jul'26",
                link="https://github.com",
                bullets=[
                    BulletItem(
                        id="exp_1_b1",
                        bucket="Systems",
                        text="Re-architected the idempotent UPI webhook ingestion service in **Go & Kafka** with partitioned consumers and dead-letter retries, reducing **p99 latency from 420ms to 78ms** at **14,000 req/sec** peak traffic.",
                        enabled_profiles=["master", "sde", "ml_ds", "consult"],
                    ),
                    BulletItem(
                        id="exp_1_b2",
                        bucket="Scale",
                        text="Designed a **Redis Cluster** sliding-window rate limiter and PostgreSQL partial composite indexes, cutting database CPU utilization by **61%** and eliminating lock contention during flash settlements.",
                        enabled_profiles=["master", "sde", "consult"],
                    ),
                    BulletItem(
                        id="exp_1_b3",
                        bucket="Impact",
                        text="Worked on building an internal monitoring dashboard using React and Grafana for tracking payment errors.",
                        enabled_profiles=["master", "sde", "consult"],
                    ),
                ],
                enabled_profiles=["master", "sde", "ml_ds", "consult", "core"],
            ),
            EntryItem(
                id="exp_2",
                title="Undergraduate Research Intern",
                subtitle="Decision & Stochastic Systems Lab, IIT Kanpur (Prof. R. Kulkarni)",
                tag="Research",
                date="Dec'25 - Apr'26",
                bullets=[
                    BulletItem(
                        id="exp_2_b1",
                        bucket="Theory",
                        text="Formulated a **robust stochastic control** model for intraday inventory management under **Poisson jump-diffusion** arrivals, deriving closed-form skew adjustments that bound worst-case drawdown under regime shifts.",
                        enabled_profiles=["master", "quant", "ml_ds", "core"],
                    ),
                    BulletItem(
                        id="exp_2_b2",
                        bucket="Modelling",
                        text="Engineered a **Monte Carlo importance-sampling** engine in **C++20 / pybind11** to estimate rare tail-loss probabilities, slashing estimator variance by **48x** relative to naive sampling across 10M simulated paths.",
                        enabled_profiles=["master", "quant", "ml_ds", "sde", "core"],
                    ),
                ],
                enabled_profiles=["master", "quant", "ml_ds", "core"],
            ),
        ],
        projects=[
            EntryItem(
                id="proj_1",
                title="Low-Latency Limit Order Book & Matching Engine",
                subtitle="C++20, Lock-Free Queues, Linux perf",
                tag="Self Project",
                date="Jan'26 - Mar'26",
                link="https://github.com",
                bullets=[
                    BulletItem(
                        id="proj_1_b1",
                        bucket="Architecture",
                        text="Implemented a **price-time priority LOB** using flat memory-pooled price levels and intrusive doubly linked lists, avoiding heap allocations on the hot path to sustain **1.8M orders/sec** single-threaded throughput.",
                        enabled_profiles=["master", "sde", "quant"],
                    ),
                    BulletItem(
                        id="proj_1_b2",
                        bucket="Optimization",
                        text="Replaced mutex-guarded queues with **SPSC ring buffers** using cache-line padding and acquire-release atomics, lowering median match latency from **2.4 us to 0.39 us** as profiled with **Linux perf**.",
                        enabled_profiles=["master", "sde", "quant"],
                    ),
                    BulletItem(
                        id="proj_1_b3",
                        bucket="Testing",
                        text="Built a deterministic replay harness over synthetic ITCH-style feeds verifying zero sequence drops across 50M events.",
                        enabled_profiles=["master", "sde", "quant"],
                    ),
                ],
                enabled_profiles=["master", "sde", "quant"],
            ),
            EntryItem(
                id="proj_2",
                title="Statistical Arbitrage & Regime-Switching Execution",
                subtitle="Python, Polars, Kalman Filters",
                tag="Term Paper",
                date="Aug'25 - Nov'25",
                link="https://github.com",
                bullets=[
                    BulletItem(
                        id="proj_2_b1",
                        bucket="Objective",
                        text="Built an **out-of-sample cointegration** pipeline over 120 NSE liquid equities using **Engle-Granger** tests and rolling **Kalman hedge ratios**, eliminating look-ahead bias with strict walk-forward cross-validation.",
                        enabled_profiles=["master", "quant", "ml_ds", "consult"],
                    ),
                    BulletItem(
                        id="proj_2_b2",
                        bucket="Approach",
                        text="Integrated a **2-state Hidden Markov Model** to detect high-volatility regimes and dynamically widen entry z-scores, cutting adverse-selection stop-outs by **34%** during event-driven spikes.",
                        enabled_profiles=["master", "quant", "ml_ds", "consult"],
                    ),
                    BulletItem(
                        id="proj_2_b3",
                        bucket="Impact",
                        text="Delivered a **2.14 annualized Sharpe** and **-5.8% max drawdown** net of 4 bps slippage over a 4-year backtest, outperforming static PCA-pairs baseline by **+0.71 Sharpe**.",
                        enabled_profiles=["master", "quant", "ml_ds", "consult"],
                    ),
                ],
                enabled_profiles=["master", "quant", "ml_ds", "consult"],
            ),
            EntryItem(
                id="proj_3",
                title="Distributed Document Retrieval & Semantic Ranker",
                subtitle="PyTorch, FAISS, FastAPI, Docker",
                tag="Course Project",
                date="Jan'26 - Apr'26",
                link="https://github.com",
                bullets=[
                    BulletItem(
                        id="proj_3_b1",
                        bucket="Pipeline",
                        text="Engineered a hybrid **BM25 + dense bi-encoder** retrieval engine indexing **1.2M academic abstracts** in **FAISS IVF-PQ**, combining reciprocal rank fusion with a quantized cross-encoder reranker.",
                        enabled_profiles=["master", "sde", "ml_ds"],
                    ),
                    BulletItem(
                        id="proj_3_b2",
                        bucket="Impact",
                        text="Boosted **NDCG@10 from 0.64 to 0.81** on held-out multi-hop queries while maintaining **<65ms p95 latency** on a single T4 GPU inside containerized FastAPI workers.",
                        enabled_profiles=["master", "sde", "ml_ds"],
                    ),
                ],
                enabled_profiles=["master", "sde", "ml_ds"],
            ),
            EntryItem(
                id="proj_4",
                title="FPGA-Based Real-Time OFDM Baseband Receiver",
                subtitle="Verilog, Vivado, Xilinx Artix-7",
                tag="Lab Project",
                date="Aug'25 - Nov'25",
                bullets=[
                    BulletItem(
                        id="proj_4_b1",
                        bucket="Design",
                        text="Designed a pipelined **64-point Radix-2 SDF FFT** and fixed-point channel equalizer in **Verilog**, closing timing at **125 MHz** while utilizing only 31% of DSP slices on Artix-7.",
                        enabled_profiles=["master", "core"],
                    ),
                    BulletItem(
                        id="proj_4_b2",
                        bucket="Verification",
                        text="Validated bit-error-rate performance against MATLAB floating-point golden models under AWGN & multipath fading, achieving **<0.4 dB SNR degradation** at **1e-4 BER**.",
                        enabled_profiles=["master", "core"],
                    ),
                ],
                enabled_profiles=["master", "core"],
            ),
        ],
        competitions=[
            EntryItem(
                id="comp_1",
                title="QuantCraft India Challenge — National Finalist",
                subtitle="Alpha Research & Execution Track",
                date="Jan'26",
                bullets=[
                    BulletItem(
                        id="comp_1_b1",
                        bucket="Signal",
                        text="Constructed a **multi-horizon order-book imbalance** and trade-flow toxicity alpha using regularized LightGBM across 40M tick rows, reducing turnover by **28%** via L1 holding-period smoothing.",
                        enabled_profiles=["master", "quant", "ml_ds"],
                    ),
                    BulletItem(
                        id="comp_1_b2",
                        bucket="Execution",
                        text="Formulated a convex **Almgren-Chriss** execution scheduler balancing temporary impact against inventory risk, securing **top 25 nationwide** out of 6,400+ competing teams.",
                        enabled_profiles=["master", "quant", "ml_ds"],
                    ),
                ],
                enabled_profiles=["master", "quant", "ml_ds", "sde"],
            ),
            EntryItem(
                id="comp_2",
                title="Inter-IIT Tech Meet — National Case & Product Track",
                subtitle="Bronze Medal Contingent | IIT Kanpur",
                date="Dec'25",
                bullets=[
                    BulletItem(
                        id="comp_2_b1",
                        bucket="Diagnosis",
                        text="Decomposed **tier-2 merchant churn** across 42K SMB accounts using cohort survival analysis and 35 structured interviews, isolating onboarding KYC drop-offs as **54% of early attrition**.",
                        enabled_profiles=["master", "consult"],
                    ),
                    BulletItem(
                        id="comp_2_b2",
                        bucket="Impact",
                        text="Proposed a phased vernacular verification rollout with ROI sensitivity modeling, projecting **+19% activation lift** and **INR 14.2 Cr annualized revenue recovery** over 12 months.",
                        enabled_profiles=["master", "consult"],
                    ),
                ],
                enabled_profiles=["master", "consult"],
            ),
        ],
        skills=[
            SkillGroup(
                id="sk_1",
                category="Languages",
                values="C++, C, Python, Go, SQL, Verilog, Bash",
                enabled_profiles=["master", "sde", "quant", "ml_ds", "core"],
            ),
            SkillGroup(
                id="sk_2",
                category="Systems & Tools",
                values="Docker, Kafka, Redis, PostgreSQL, Git, Linux perf, PyTorch, Polars, FAISS, Vivado, LaTeX",
                enabled_profiles=["master", "sde", "quant", "ml_ds", "core", "consult"],
            ),
        ],
        courses=[
            CourseItem(id="c_1", name="Data Structures & Algorithms", enabled_profiles=all_profiles),
            CourseItem(id="c_2", name="Operating Systems", enabled_profiles=["master", "sde", "quant"]),
            CourseItem(id="c_3", name="Computer Networks", enabled_profiles=["master", "sde"]),
            CourseItem(id="c_4", name="Database Management Systems", enabled_profiles=["master", "sde", "ml_ds"]),
            CourseItem(id="c_5", name="Probability & Statistics", enabled_profiles=all_profiles),
            CourseItem(id="c_6", name="Stochastic Processes", enabled_profiles=["master", "quant", "ml_ds", "core"]),
            CourseItem(id="c_7", name="Linear Algebra", enabled_profiles=all_profiles),
            CourseItem(id="c_8", name="Machine Learning", enabled_profiles=["master", "ml_ds", "sde", "quant", "consult"]),
            CourseItem(id="c_9", name="Signals & Systems", enabled_profiles=["master", "core"]),
            CourseItem(id="c_10", name="Digital Electronics", enabled_profiles=["master", "core"]),
            CourseItem(id="c_11", name="Econometrics & Time Series", enabled_profiles=["master", "quant", "consult"]),
            CourseItem(id="c_12", name="Optimization Techniques", enabled_profiles=["master", "quant", "ml_ds", "consult"]),
        ],
        pors=[
            EntryItem(
                id="por_1",
                title="Secretary, Programming Club",
                subtitle="Science & Technology Council | IIT Kanpur",
                date="Apr'25 - Apr'26",
                banner_note="Led a 3-tier team of **32 secretaries & coordinators** serving **1,800+ active campus participants**",
                bullets=[
                    BulletItem(
                        id="por_1_b1",
                        bucket="Leadership",
                        text="Organized **6 campus-wide hackathons** and weekly algorithmic contests averaging **550+ participants**, securing **INR 8.5L** in industry sponsorships across 7 tech partners.",
                        enabled_profiles=all_profiles,
                    ),
                    BulletItem(
                        id="por_1_b2",
                        bucket="Initiatives",
                        text="Launched a structured **10-week Systems & CP Bootcamp** for sophomores with auto-graded judge problems, raising campus Codeforces active rated users by **41% YoY**.",
                        enabled_profiles=all_profiles,
                    ),
                ],
                enabled_profiles=all_profiles,
            ),
        ],
        extracurriculars=[
            EntryItem(
                id="ec_1",
                title="Campus Involvement & Athletics",
                bullets=[
                    BulletItem(
                        id="ec_1_b1",
                        bucket="Sports",
                        text="Represented **IIT Kanpur** at **Inter-IIT Aquatics & Table Tennis Trials**; won **Gold in Galaxy'25** General Championship table tennis.",
                        enabled_profiles=["master", "consult"],
                    ),
                    BulletItem(
                        id="ec_1_b2",
                        bucket="Mentorship",
                        text="Mentored **12 freshmen** under the Counselling Service Student Guide program, guiding academic course selection and club onboarding.",
                        enabled_profiles=["master", "consult"],
                    ),
                ],
                enabled_profiles=["master", "consult"],
            ),
        ],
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
                name="Core EE",
                track="core",
                description="Hardware, FPGA, signal processing & academic excellence 1-pager.",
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
