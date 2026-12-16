"""LinkedIn micro-outreach generator with anti-cliche linter and follow-up cadence."""

from __future__ import annotations

import re

from app.models import (
    FollowUpStep,
    FresherProfile,
    JobInput,
    OutreachMessage,
)

CLICHE_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\bi hope this (?:message|note|email) finds you well[.!,]?\s*", re.IGNORECASE), "I hope this message finds you well"),
    (re.compile(r"\bpassionate self-starter\b", re.IGNORECASE), "passionate self-starter"),
    (re.compile(r"\bhit the ground running\b", re.IGNORECASE), "hit the ground running"),
    (re.compile(r"\bsynerg(?:y|ize)\b", re.IGNORECASE), "synergy"),
    (re.compile(r"\bdear (?:sir|madam|hiring manager)[,:]?\s*", re.IGNORECASE), "Dear Sir/Madam"),
    (re.compile(r"\bthank you in advance for your time and consideration[.!]?\s*", re.IGNORECASE), "thank you in advance"),
]


def lint_and_bound_message(
    raw_text: str,
    char_limit: int,
) -> tuple[str, list[str]]:
    """Strip robotic AI cliches and enforce LinkedIn character limits cleanly."""
    cleaned = " ".join(raw_text.strip().split())
    removed: list[str] = []

    for pattern, label in CLICHE_PATTERNS:
        if pattern.search(cleaned):
            cleaned = pattern.sub("", cleaned)
            removed.append(label)

    cleaned = re.sub(r"\s+([,.!?])", r"\1", cleaned).strip()
    cleaned = re.sub(r"^[,.\s]+", "", cleaned).strip()

    if len(cleaned) > char_limit:
        truncated = cleaned[: char_limit - 3].rsplit(" ", 1)[0].rstrip(" ,;:-")
        cleaned = truncated + "..."

    return cleaned, removed


def build_outreach_entry(
    persona: str,
    channel: str,
    raw_message: str,
    hook_reason: str,
) -> OutreachMessage:
    char_limit = 300 if channel == "connection_note" else 600
    final_msg, removed = lint_and_bound_message(raw_message, char_limit)
    return OutreachMessage(
        persona=persona,  # type: ignore[arg-type]
        channel=channel,  # type: ignore[arg-type]
        char_limit=char_limit,
        char_count=len(final_msg),
        message=final_msg,
        cliches_removed=removed,
        hook_reason=hook_reason,
    )


def heuristic_outreach_messages(
    profile: FresherProfile,
    job: JobInput,
    matched_skills: list[str],
) -> list[OutreachMessage]:
    """Generate crisp, non-robotic persona messages within LinkedIn's char limits."""
    top_proj = profile.projects[0].title if profile.projects else "my recent backend project"
    top_intern = (
        f"{profile.experiences[0].title} at {profile.experiences[0].company}"
        if profile.experiences
        else f"{profile.degree} ({profile.graduation_year})"
    )
    skills_str = ", ".join(matched_skills[:3]) if matched_skills else ", ".join(profile.skills[:3])

    drafts = [
        (
            "alumni",
            "connection_note",
            f"Hi! Fellow {profile.university or 'CS'} grad ('{str(profile.graduation_year)[-2:]}) here. Applied for {job.title} at {job.company}. Built {top_proj} using {skills_str}—would love any quick advice on the team's hiring bar!",
            f"Shared university/grad context + concrete project ({top_proj})",
        ),
        (
            "recruiter",
            "connection_note",
            f"Hi! I just applied for {job.title} at {job.company}. With {top_intern} and hands-on {skills_str} projects, I'd be glad to connect and share my tailored resume.",
            "Direct role signal + immediate proof of stack alignment",
        ),
        (
            "hiring_manager",
            "inmail_or_dm",
            f"Hi, I applied for {job.title} at {job.company}. During my {top_intern} and while building {top_proj}, I worked extensively with {skills_str}. If your team is actively reviewing early-career candidates, I'd welcome a 10-minute chat or feedback on my GitHub work.",
            "Specific engineering work + low-friction ask",
        ),
        (
            "team_engineer",
            "connection_note",
            f"Hey! Saw your work on {job.company}'s engineering team. I'm a {profile.graduation_year} grad applying for {job.title}—built {top_proj} ({skills_str}) and curious how your team structures onboarding.",
            "Peer engineering curiosity without sounding transactional",
        ),
    ]

    return [
        build_outreach_entry(persona, channel, text, hook)
        for persona, channel, text, hook in drafts
    ]


def build_followup_cadence(job: JobInput, profile: FresherProfile) -> list[FollowUpStep]:
    top_proj = profile.projects[0].title if profile.projects else "my portfolio project"
    return [
        FollowUpStep(
            day_offset=0,
            stage_name="Apply + Micro-Note",
            action_summary="Submit application with verified bullets and send 1 alumni + 1 recruiter connection note.",
            template=f"Applied for {job.title} at {job.company} and sent a concise note highlighting {top_proj}.",
        ),
        FollowUpStep(
            day_offset=4,
            stage_name="Polite Bump",
            action_summary="If connection accepted without reply, send a 2-sentence follow-up referencing the Job ID.",
            template=f"Thanks for connecting! Sharing a quick follow-up on my {job.title} application at {job.company}—happy to send a 2-minute walkthrough of {top_proj} if helpful.",
        ),
        FollowUpStep(
            day_offset=10,
            stage_name="Value-Add Close",
            action_summary="Share a concrete repo/demo artifact relevant to the role before moving on.",
            template=f"Hi again—built a small improvement related to {job.title} in {top_proj} this week. Keeping you posted in case the {job.company} team is still interviewing.",
        ),
    ]
