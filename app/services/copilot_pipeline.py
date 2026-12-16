"""Main copilot orchestration pipeline combining LLM reasoning with deterministic guardrails."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from app.config import LLMRuntimeConfig
from app.db import utc_now_iso
from app.models import (
    FresherProfile,
    JobAnalysisResult,
    JobInput,
    OutreachMessage,
    ScreeningAnswer,
    TailoredBullet,
)
from app.services.llm_client import LLMClientError, chat_json
from app.services.outreach_engine import (
    build_followup_cadence,
    build_outreach_entry,
    heuristic_outreach_messages,
)
from app.services.resume_tailor import heuristic_tailor_bullets, verify_tailored_bullet
from app.services.screening_qa import DEFAULT_SCREENING_QUESTIONS, heuristic_screening_answers
from app.services.trap_detector import analyze_traps_and_fit, extract_jd_skills

SYSTEM_PROMPT = """You are GradSignal, an evidence-grounded career engineering copilot for fresh graduates applying on LinkedIn.
Return strictly valid JSON with keys:
- verdict_summary: string (2 concise sentences tailored to the candidate and job)
- tailored_bullets: array of {source_id, source_label, original_bullet, tailored_bullet}
  CRITICAL RULE: Rewrite ONLY existing bullets from the candidate's profile. NEVER invent numbers, percentages, metrics, or technologies absent from the candidate profile.
- outreach_messages: array of {persona, channel, message, hook_reason}
  personas: alumni, recruiter, hiring_manager, team_engineer.
  channels: connection_note (<= 300 chars), inmail_or_dm (<= 600 chars).
  Avoid cliches like "I hope this finds you well" or "passionate self-starter".
- screening_answers: array of {question, answer, confidence, grounded_sources}
- missing_skills_roadmap: array of up to 5 concise actionable learning/project items.
"""


def _job_id_for(job: JobInput) -> str:
    raw = f"{job.company.strip().lower()}::{job.title.strip().lower()}::{job.url.strip().lower()}::{job.description[:120].strip().lower()}"
    return "job_" + hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12]


def _build_source_lookup(profile: FresherProfile) -> dict[str, tuple[str, list[str], str]]:
    """Map source_id -> (source_label, tech_stack, concatenated_bullets)."""
    lookup: dict[str, tuple[str, list[str], str]] = {}
    for exp in profile.experiences:
        lookup[exp.id] = (f"{exp.title} @ {exp.company}", exp.tech_stack, " ".join(exp.bullets))
    for proj in profile.projects:
        lookup[proj.id] = (f"Project: {proj.title}", proj.tech_stack, " ".join(proj.bullets))
    return lookup


async def run_job_analysis(
    job: JobInput,
    profile: FresherProfile,
    llm_cfg: LLMRuntimeConfig,
) -> JobAnalysisResult:
    """Analyze a LinkedIn job posting with deterministic guardrails + optional live LLM synthesis."""
    trap_out = analyze_traps_and_fit(job, profile)
    jd_skills = extract_jd_skills(job.description)
    matched_skills = [
        item.requirement
        for item in trap_out.requirement_audit
        if item.status == "verified_proof"
    ]

    tailored_bullets = heuristic_tailor_bullets(profile, jd_skills)
    outreach_messages = heuristic_outreach_messages(profile, job, matched_skills)
    screening_answers = heuristic_screening_answers(profile, job, matched_skills)
    followup_cadence = build_followup_cadence(job, profile)
    verdict_summary = trap_out.verdict_summary
    roadmap = trap_out.missing_skills_roadmap
    analysis_mode = "heuristic_fallback"
    fallback_reason = ""

    if llm_cfg.is_ai_enabled:
        questions = job.screening_questions or DEFAULT_SCREENING_QUESTIONS
        user_payload = {
            "candidate_profile": profile.model_dump(),
            "job": job.model_dump(),
            "deterministic_audit": {
                "apply_roi_score": trap_out.apply_roi_score,
                "verdict": trap_out.verdict,
                "experience_required_detected": trap_out.experience_required_detected,
                "trap_flags": [f.model_dump() for f in trap_out.trap_flags],
                "matched_skills": matched_skills,
                "missing_skills": trap_out.missing_skills_roadmap,
            },
            "screening_questions_to_answer": questions,
        }
        try:
            ai_json: dict[str, Any] = await chat_json(
                llm_cfg,
                system_prompt=SYSTEM_PROMPT,
                user_prompt=(
                    "Analyze this job and generate grounded outputs for the candidate JSON:\n"
                    + json.dumps(user_payload, indent=2)
                ),
            )
            analysis_mode = f"ai:{llm_cfg.provider}:{llm_cfg.model}"

            if isinstance(ai_json.get("verdict_summary"), str) and ai_json["verdict_summary"].strip():
                verdict_summary = ai_json["verdict_summary"].strip()

            source_lookup = _build_source_lookup(profile)
            parsed_bullets: list[TailoredBullet] = []
            for item in ai_json.get("tailored_bullets", [])[:5]:
                if not isinstance(item, dict):
                    continue
                src_id = str(item.get("source_id", "")).strip()
                orig = str(item.get("original_bullet", "")).strip()
                new_b = str(item.get("tailored_bullet", "")).strip()
                if not orig or not new_b:
                    continue
                label, stack, _ = source_lookup.get(
                    src_id, (str(item.get("source_label", "Candidate Profile")), profile.skills, orig)
                )
                parsed_bullets.append(
                    verify_tailored_bullet(
                        profile=profile,
                        source_id=src_id or "profile",
                        source_label=label,
                        original_bullet=orig,
                        tailored_bullet=new_b,
                        source_stack=stack,
                        jd_skills=jd_skills,
                    )
                )
            if parsed_bullets:
                tailored_bullets = parsed_bullets

            parsed_outreach: list[OutreachMessage] = []
            valid_personas = {"alumni", "recruiter", "hiring_manager", "team_engineer"}
            for item in ai_json.get("outreach_messages", [])[:4]:
                if not isinstance(item, dict):
                    continue
                persona = str(item.get("persona", "recruiter")).strip()
                if persona not in valid_personas:
                    persona = "recruiter"
                channel = (
                    "inmail_or_dm"
                    if item.get("channel") == "inmail_or_dm" or persona == "hiring_manager"
                    else "connection_note"
                )
                msg = str(item.get("message", "")).strip()
                hook = str(item.get("hook_reason", "Grounded in candidate profile")).strip()
                if msg:
                    parsed_outreach.append(build_outreach_entry(persona, channel, msg, hook))
            if parsed_outreach:
                outreach_messages = parsed_outreach

            parsed_qa: list[ScreeningAnswer] = []
            for item in ai_json.get("screening_answers", [])[:8]:
                if not isinstance(item, dict):
                    continue
                q_txt = str(item.get("question", "")).strip()
                a_txt = str(item.get("answer", "")).strip()
                conf = str(item.get("confidence", "medium")).strip()
                if conf not in {"high", "medium", "needs_review"}:
                    conf = "medium"
                srcs = [str(s) for s in item.get("grounded_sources", [])] if isinstance(item.get("grounded_sources"), list) else []
                if q_txt and a_txt:
                    parsed_qa.append(
                        ScreeningAnswer(
                            question=q_txt,
                            answer=a_txt,
                            confidence=conf,  # type: ignore[arg-type]
                            grounded_sources=srcs,
                        )
                    )
            if parsed_qa:
                screening_answers = parsed_qa

            if isinstance(ai_json.get("missing_skills_roadmap"), list):
                cleaned_roadmap = [str(x).strip() for x in ai_json["missing_skills_roadmap"] if str(x).strip()]
                if cleaned_roadmap:
                    roadmap = cleaned_roadmap[:5]

        except LLMClientError as exc:
            fallback_reason = str(exc)
            analysis_mode = "heuristic_fallback"

    return JobAnalysisResult(
        job_id=_job_id_for(job),
        analyzed_at=utc_now_iso(),
        analysis_mode=analysis_mode,
        ai_fallback_reason=fallback_reason,
        title=job.title.strip(),
        company=job.company.strip(),
        location=job.location.strip(),
        url=job.url.strip(),
        apply_roi_score=trap_out.apply_roi_score,
        verdict=trap_out.verdict,  # type: ignore[arg-type]
        verdict_summary=verdict_summary,
        experience_required_detected=trap_out.experience_required_detected,
        is_fresher_friendly=trap_out.is_fresher_friendly,
        trap_flags=trap_out.trap_flags,
        requirement_audit=trap_out.requirement_audit,
        tailored_bullets=tailored_bullets,
        outreach_messages=outreach_messages,
        followup_cadence=followup_cadence,
        screening_answers=screening_answers,
        missing_skills_roadmap=roadmap,
    )
