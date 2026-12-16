"""Hidden-seniority trap detector and claim-vs-evidence requirement auditor."""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.models import (
    FresherProfile,
    JobInput,
    RequirementAuditItem,
    TrapFlag,
)

# Canonical skill vocabulary for deterministic JD extraction & audit
KNOWN_TECH_SKILLS: list[str] = [
    "Python",
    "Java",
    "C++",
    "Go",
    "Rust",
    "JavaScript",
    "TypeScript",
    "React",
    "Next.js",
    "Node.js",
    "FastAPI",
    "Django",
    "Flask",
    "Spring Boot",
    "SQL",
    "PostgreSQL",
    "MySQL",
    "SQLite",
    "MongoDB",
    "Redis",
    "Kafka",
    "Docker",
    "Kubernetes",
    "AWS",
    "GCP",
    "Azure",
    "Terraform",
    "Git",
    "GitHub Actions",
    "CI/CD",
    "REST APIs",
    "GraphQL",
    "Pytest",
    "PyTorch",
    "TensorFlow",
    "Scikit-Learn",
    "Pandas",
    "Spark",
    "Airflow",
    "LangChain",
    "LLM",
    "RAG",
    "Linux",
]

_YEARS_PATTERN = re.compile(
    r"(?:minimum|min\.?|at\s+least|with)?\s*(\d{1,2})\s*(?:\+|to\s*\d{1,2}|-\s*\d{1,2})?\s*(?:years?|yrs?)\s+(?:of\s+)?(?:experience|exp|work|industry|professional|hands-on)",
    re.IGNORECASE,
)

_IMPLICIT_SENIOR_PATTERNS: list[tuple[re.Pattern[str], str, str, str]] = [
    (
        re.compile(r"\b(?:architect|design\s+end-to-end|own\s+production|on-call\s+sla|multi-region)\b", re.IGNORECASE),
        "IMPLICIT_SENIOR_OWNERSHIP",
        "medium",
        "Expects autonomous production architecture/SLA ownership unusual for true fresher roles.",
    ),
    (
        re.compile(r"\b(?:lead\s+(?:a\s+)?team|mentor\s+junior|manage\s+stakeholders|cross-functional\s+lead)\b", re.IGNORECASE),
        "IMPLICIT_LEADERSHIP_SCOPE",
        "high",
        "Includes people or cross-functional leadership expectations mismatched with entry level.",
    ),
]

_UNPAID_OR_BOND_PATTERNS: list[tuple[re.Pattern[str], str, str]] = [
    (
        re.compile(r"\b(?:unpaid|no\s+stipend|zero\s+compensation|commission\s+only)\b", re.IGNORECASE),
        "UNPAID_ROLE_FLAG",
        "Mentions unpaid or zero-base compensation.",
    ),
    (
        re.compile(r"\b(?:service\s+agreement|employment\s+bond|\d+\s*-?\s*year\s+bond|training\s+fee|security\s+deposit)\b", re.IGNORECASE),
        "BOND_OR_DEPOSIT_FLAG",
        "Mentions an employment bond, training fee, or security deposit.",
    ),
]

_VISA_BLOCKER_PATTERN = re.compile(
    r"\b(?:us\s+citizen|security\s+clearance|no\s+visa\s+sponsorship|must\s+not\s+require\s+sponsorship)\b",
    re.IGNORECASE,
)


@dataclass(slots=True)
class TrapAnalysisOutput:
    experience_required_detected: str
    is_fresher_friendly: bool
    trap_flags: list[TrapFlag]
    requirement_audit: list[RequirementAuditItem]
    apply_roi_score: int
    verdict: str
    verdict_summary: str
    missing_skills_roadmap: list[str]


def _extract_snippet(text: str, start: int, end: int, pad: int = 45) -> str:
    lo = max(0, start - pad)
    hi = min(len(text), end + pad)
    return " ".join(text[lo:hi].split())


def _skill_pattern(skill: str) -> re.Pattern[str]:
    escaped = re.escape(skill)
    if skill in {"C++"}:
        return re.compile(r"(?<!\w)C\+\+(?!\w)", re.IGNORECASE)
    if skill == "REST APIs":
        return re.compile(r"\bREST(?:ful)?\s*APIs?\b", re.IGNORECASE)
    return re.compile(rf"(?<!\w){escaped}(?!\w)", re.IGNORECASE)


def extract_jd_skills(description: str) -> list[str]:
    found: list[str] = []
    for skill in KNOWN_TECH_SKILLS:
        if _skill_pattern(skill).search(description):
            found.append(skill)
    return found


def _profile_evidence_map(profile: FresherProfile) -> dict[str, list[str]]:
    """Map normalized lowercase skill -> list of source IDs where it is evidenced."""
    evidence: dict[str, list[str]] = {}

    def add_source(skill: str, src: str) -> None:
        key = skill.lower()
        evidence.setdefault(key, [])
        if src not in evidence[key]:
            evidence[key].append(src)

    for skill in profile.skills:
        add_source(skill, "profile_skills")

    for exp in profile.experiences:
        blob = " ".join([exp.title, *exp.tech_stack, *exp.bullets])
        for s in exp.tech_stack:
            add_source(s, exp.id)
        for known in KNOWN_TECH_SKILLS:
            if _skill_pattern(known).search(blob):
                add_source(known, exp.id)

    for proj in profile.projects:
        blob = " ".join([proj.title, *proj.tech_stack, *proj.bullets])
        for s in proj.tech_stack:
            add_source(s, proj.id)
        for known in KNOWN_TECH_SKILLS:
            if _skill_pattern(known).search(blob):
                add_source(known, proj.id)

    return evidence


def analyze_traps_and_fit(job: JobInput, profile: FresherProfile) -> TrapAnalysisOutput:
    """Run deterministic fresher-trap detection and claim-vs-evidence requirement audit."""
    desc = job.description
    traps: list[TrapFlag] = []

    max_years = 0
    years_quote = ""
    for match in _YEARS_PATTERN.finditer(desc):
        yrs = int(match.group(1))
        if yrs > max_years:
            max_years = yrs
            years_quote = _extract_snippet(desc, match.start(), match.end())

    if max_years >= 3:
        traps.append(
            TrapFlag(
                code="EXPERIENCE_INFLATION_HIGH",
                severity="high",
                category="experience_inflation",
                evidence_quote=years_quote,
                explanation=f"Listed as '{job.listed_level}', yet requires {max_years}+ years of experience.",
            )
        )
    elif max_years == 2:
        traps.append(
            TrapFlag(
                code="EXPERIENCE_INFLATION_MEDIUM",
                severity="medium",
                category="experience_inflation",
                evidence_quote=years_quote,
                explanation="Asks for 2 years experience; worth applying only with strong internship/project proof or referral.",
            )
        )

    for pattern, code, sev, explanation in _IMPLICIT_SENIOR_PATTERNS:
        m = pattern.search(desc)
        if m:
            traps.append(
                TrapFlag(
                    code=code,
                    severity=sev,  # type: ignore[arg-type]
                    category="experience_inflation",
                    evidence_quote=_extract_snippet(desc, m.start(), m.end()),
                    explanation=explanation,
                )
            )

    for pattern, code, explanation in _UNPAID_OR_BOND_PATTERNS:
        m = pattern.search(desc)
        if m:
            traps.append(
                TrapFlag(
                    code=code,
                    severity="high",
                    category="unpaid_or_bond",
                    evidence_quote=_extract_snippet(desc, m.start(), m.end()),
                    explanation=explanation,
                )
            )

    visa_match = _VISA_BLOCKER_PATTERN.search(desc)
    if visa_match and "sponsor" in profile.work_authorization.lower() and "without" not in profile.work_authorization.lower():
        traps.append(
            TrapFlag(
                code="VISA_REQUIREMENT_CONFLICT",
                severity="high",
                category="visa_mismatch",
                evidence_quote=_extract_snippet(desc, visa_match.start(), visa_match.end()),
                explanation="JD restricts sponsorship, which may conflict with your profile's work authorization.",
            )
        )

    jd_skills = extract_jd_skills(desc)
    if len(jd_skills) >= 12:
        traps.append(
            TrapFlag(
                code="STACK_OVERLOAD",
                severity="low",
                category="stack_overload",
                evidence_quote=", ".join(jd_skills[:8]) + "...",
                explanation=f"Mentions {len(jd_skills)} distinct technologies—likely a wish-list JD rather than strict hard requirements.",
            )
        )

    evidence = _profile_evidence_map(profile)
    audit: list[RequirementAuditItem] = []
    verified_count = 0
    bridgeable_count = 0
    missing_skills: list[str] = []

    for idx, skill in enumerate(jd_skills):
        importance = "must_have" if idx < max(4, len(jd_skills) // 2) else "nice_to_have"
        sources = evidence.get(skill.lower(), [])
        project_or_intern = [s for s in sources if s != "profile_skills"]
        if project_or_intern:
            verified_count += 1
            audit.append(
                RequirementAuditItem(
                    requirement=skill,
                    importance=importance,  # type: ignore[arg-type]
                    status="verified_proof",
                    matched_source_ids=project_or_intern,
                    explanation=f"Backed by concrete work in {', '.join(project_or_intern)}.",
                )
            )
        elif sources:
            bridgeable_count += 1
            audit.append(
                RequirementAuditItem(
                    requirement=skill,
                    importance=importance,  # type: ignore[arg-type]
                    status="bridgeable_gap",
                    matched_source_ids=sources,
                    explanation=f"Listed in your skills, but add a bullet showing applied {skill} usage.",
                )
            )
        else:
            missing_skills.append(skill)
            status = "hard_blocker" if importance == "must_have" and max_years >= 2 else "bridgeable_gap"
            if status == "bridgeable_gap":
                bridgeable_count += 1
            audit.append(
                RequirementAuditItem(
                    requirement=skill,
                    importance=importance,  # type: ignore[arg-type]
                    status=status,  # type: ignore[arg-type]
                    matched_source_ids=[],
                    explanation=f"Not yet evidenced in your profile; frame transferable work or build a quick demo using {skill}.",
                )
            )

    total_skills = max(1, len(jd_skills))
    coverage_ratio = (verified_count + 0.45 * bridgeable_count) / total_skills
    base_score = int(round(coverage_ratio * 82)) + 15

    penalty = 0
    for flag in traps:
        if flag.severity == "high":
            penalty += 32
        elif flag.severity == "medium":
            penalty += 14
        else:
            penalty += 4

    roi_score = max(5, min(98, base_score - penalty))
    has_high_trap = any(f.severity == "high" for f in traps)
    is_fresher_friendly = max_years <= 1 and not has_high_trap

    if has_high_trap or roi_score < 35:
        verdict = "SKIP_TRAP"
        verdict_summary = (
            "High-severity fresher trap or low ROI detected—avoid spending manual effort here unless you have an internal referral."
        )
    elif roi_score >= 72 and max_years <= 1:
        verdict = "DIRECT_APPLY"
        verdict_summary = (
            "Strong fresher fit with verified project/internship proof. Apply promptly and send a 300-char note."
        )
    elif roi_score >= 55:
        verdict = "APPLY_WITH_REFERRAL"
        verdict_summary = (
            "Competitive match, but pairing your application with an alumni/team referral will significantly boost callback odds."
        )
    else:
        verdict = "STRETCH_BRIDGE"
        verdict_summary = (
            "Stretch role with bridgeable skill gaps. Highlight transferable architecture/testing proof before applying."
        )

    exp_label = (
        f"{max_years}+ years detected"
        if max_years > 0
        else "0-1 years / Entry-level friendly"
    )

    return TrapAnalysisOutput(
        experience_required_detected=exp_label,
        is_fresher_friendly=is_fresher_friendly,
        trap_flags=traps,
        requirement_audit=audit,
        apply_roi_score=roi_score,
        verdict=verdict,
        verdict_summary=verdict_summary,
        missing_skills_roadmap=missing_skills[:5],
    )
