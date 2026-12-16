"""Pydantic v2 domain models for GradSignal."""

from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field


class ProfileExperience(BaseModel):
    id: str = Field(..., description="Stable ID such as intern_1")
    company: str
    title: str
    duration: str = ""
    is_internship: bool = True
    tech_stack: list[str] = Field(default_factory=list)
    bullets: list[str] = Field(default_factory=list)


class ProfileProject(BaseModel):
    id: str = Field(..., description="Stable ID such as proj_1")
    title: str
    role: str = "Creator"
    tech_stack: list[str] = Field(default_factory=list)
    bullets: list[str] = Field(default_factory=list)
    github_url: str = ""


class FresherProfile(BaseModel):
    id: str = "default"
    full_name: str
    headline: str = ""
    graduation_year: int = 2026
    degree: str = "B.Tech / B.S. in Computer Science"
    university: str = ""
    location: str = "Remote / Hybrid"
    work_authorization: str = "Authorized to work without sponsorship"
    notice_period: str = "Immediate"
    expected_compensation: str = "Open to entry-level market band"
    target_roles: list[str] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)
    experiences: list[ProfileExperience] = Field(default_factory=list)
    projects: list[ProfileProject] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)


class JobInput(BaseModel):
    title: str = Field(..., min_length=2)
    company: str = Field(..., min_length=1)
    location: str = "Unspecified"
    url: str = ""
    listed_level: str = "Entry level"
    workplace_type: str = "Hybrid"
    easy_apply: bool = True
    description: str = Field(..., min_length=20)
    screening_questions: list[str] = Field(default_factory=list)


class TrapFlag(BaseModel):
    code: str
    severity: Literal["high", "medium", "low"]
    category: Literal[
        "experience_inflation",
        "unpaid_or_bond",
        "stack_overload",
        "visa_mismatch",
        "ambiguous_role",
    ]
    evidence_quote: str
    explanation: str


class RequirementAuditItem(BaseModel):
    requirement: str
    importance: Literal["must_have", "nice_to_have"]
    status: Literal["verified_proof", "bridgeable_gap", "hard_blocker"]
    matched_source_ids: list[str] = Field(default_factory=list)
    explanation: str


class TailoredBullet(BaseModel):
    source_id: str
    source_label: str
    original_bullet: str
    tailored_bullet: str
    added_keywords: list[str] = Field(default_factory=list)
    grounded: bool = True
    hallucination_warnings: list[str] = Field(default_factory=list)


class OutreachMessage(BaseModel):
    persona: Literal["alumni", "recruiter", "hiring_manager", "team_engineer"]
    channel: Literal["connection_note", "inmail_or_dm"]
    char_limit: int
    char_count: int
    message: str
    cliches_removed: list[str] = Field(default_factory=list)
    hook_reason: str


class FollowUpStep(BaseModel):
    day_offset: int
    stage_name: str
    action_summary: str
    template: str


class ScreeningAnswer(BaseModel):
    question: str
    answer: str
    confidence: Literal["high", "medium", "needs_review"]
    grounded_sources: list[str] = Field(default_factory=list)


class JobAnalysisResult(BaseModel):
    job_id: str
    analyzed_at: str
    analysis_mode: str
    ai_fallback_reason: str = ""
    title: str
    company: str
    location: str
    url: str
    apply_roi_score: int = Field(..., ge=0, le=100)
    verdict: Literal["APPLY_WITH_REFERRAL", "DIRECT_APPLY", "STRETCH_BRIDGE", "SKIP_TRAP"]
    verdict_summary: str
    experience_required_detected: str
    is_fresher_friendly: bool
    trap_flags: list[TrapFlag] = Field(default_factory=list)
    requirement_audit: list[RequirementAuditItem] = Field(default_factory=list)
    tailored_bullets: list[TailoredBullet] = Field(default_factory=list)
    outreach_messages: list[OutreachMessage] = Field(default_factory=list)
    followup_cadence: list[FollowUpStep] = Field(default_factory=list)
    screening_answers: list[ScreeningAnswer] = Field(default_factory=list)
    missing_skills_roadmap: list[str] = Field(default_factory=list)


ApplicationStatus = Literal[
    "saved",
    "tailored",
    "applied",
    "outreach_sent",
    "interview",
    "offer",
    "rejected",
    "skipped_trap",
]


class ApplicationCreate(BaseModel):
    job_id: str
    title: str
    company: str
    location: str = "Unspecified"
    url: str = ""
    status: ApplicationStatus = "saved"
    apply_roi_score: int = 0
    verdict: str = "DIRECT_APPLY"
    notes: str = ""


class ApplicationUpdate(BaseModel):
    status: ApplicationStatus | None = None
    notes: str | None = None
    followup_stage: int | None = None


class ApplicationRecord(BaseModel):
    id: str
    job_id: str
    title: str
    company: str
    location: str
    url: str
    status: ApplicationStatus
    apply_roi_score: int
    verdict: str
    applied_at: str | None = None
    next_followup_at: str | None = None
    followup_stage: int = 0
    notes: str = ""
    created_at: str
    updated_at: str


class LLMSettingsPayload(BaseModel):
    provider: str = "google_ai"
    api_key: str = ""
    model: str = ""
    base_url: str = ""
    save_to_env: bool = False


class LLMSettingsStatus(BaseModel):
    provider: str
    provider_label: str
    model: str
    base_url: str
    has_key: bool
    masked_key: str
    ai_enabled: bool
