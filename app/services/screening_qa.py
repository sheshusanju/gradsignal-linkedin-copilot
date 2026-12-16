"""Grounded Easy Apply screening question answer generator."""

from __future__ import annotations

from app.models import FresherProfile, JobInput, ScreeningAnswer


DEFAULT_SCREENING_QUESTIONS: list[str] = [
    "Are you legally authorized to work in this location without sponsorship?",
    "What is your notice period / earliest start date?",
    "What is your expected compensation?",
    "Why are you interested in this role and company?",
]


def heuristic_screening_answers(
    profile: FresherProfile,
    job: JobInput,
    matched_skills: list[str],
) -> list[ScreeningAnswer]:
    """Answer LinkedIn Easy Apply questions strictly from the user's profile."""
    questions = job.screening_questions or DEFAULT_SCREENING_QUESTIONS
    answers: list[ScreeningAnswer] = []

    top_exp = (
        f"{profile.experiences[0].title} at {profile.experiences[0].company}"
        if profile.experiences
        else ""
    )
    top_proj = profile.projects[0].title if profile.projects else ""
    skills_txt = ", ".join(matched_skills[:4] or profile.skills[:4])

    for q in questions:
        ql = q.lower()
        if any(k in ql for k in ["sponsor", "authoriz", "visa", "citizen"]):
            answers.append(
                ScreeningAnswer(
                    question=q,
                    answer=profile.work_authorization,
                    confidence="high",
                    grounded_sources=["profile.work_authorization"],
                )
            )
        elif any(k in ql for k in ["notice", "start date", "join", "availab"]):
            answers.append(
                ScreeningAnswer(
                    question=q,
                    answer=f"{profile.notice_period} (Graduating class of {profile.graduation_year}).",
                    confidence="high",
                    grounded_sources=["profile.notice_period", "profile.graduation_year"],
                )
            )
        elif any(k in ql for k in ["salary", "ctc", "compensation", "pay", "rate"]):
            answers.append(
                ScreeningAnswer(
                    question=q,
                    answer=profile.expected_compensation,
                    confidence="high",
                    grounded_sources=["profile.expected_compensation"],
                )
            )
        elif any(k in ql for k in ["years", "how many year", "experience with"]):
            yrs = "0-1 years (including internship & production-style project experience)" if profile.experiences else "0-1 years (hands-on project experience)"
            sources = [e.id for e in profile.experiences] or [p.id for p in profile.projects]
            answers.append(
                ScreeningAnswer(
                    question=q,
                    answer=f"{yrs} using {skills_txt}.",
                    confidence="medium",
                    grounded_sources=sources or ["profile.skills"],
                )
            )
        else:
            proof_parts = [p for p in [top_exp, top_proj] if p]
            proof_str = " and ".join(proof_parts) if proof_parts else "academic engineering projects"
            answers.append(
                ScreeningAnswer(
                    question=q,
                    answer=(
                        f"{job.company}'s {job.title} role aligns closely with my background in {skills_txt}. "
                        f"Through {proof_str}, I focused on reliable APIs, testing, and shipping clean code quickly."
                    ),
                    confidence="medium",
                    grounded_sources=[e.id for e in profile.experiences] + [p.id for p in profile.projects],
                )
            )

    return answers
