"""Source-bound resume bullet tailoring with strict anti-hallucination verification."""

from __future__ import annotations

import re

from app.models import FresherProfile, TailoredBullet
from app.services.trap_detector import KNOWN_TECH_SKILLS, _skill_pattern

_NUMBER_PATTERN = re.compile(r"(?<!\w)\d+(?:\.\d+)?(?:%|k|m|x|\+)?(?!\w)", re.IGNORECASE)


def _allowed_tech_set(profile: FresherProfile, source_stack: list[str], original: str) -> set[str]:
    allowed = {s.lower() for s in profile.skills}
    allowed.update(s.lower() for s in source_stack)
    for skill in KNOWN_TECH_SKILLS:
        if _skill_pattern(skill).search(original):
            allowed.add(skill.lower())
    return allowed


def verify_tailored_bullet(
    profile: FresherProfile,
    source_id: str,
    source_label: str,
    original_bullet: str,
    tailored_bullet: str,
    source_stack: list[str],
    jd_skills: list[str],
) -> TailoredBullet:
    """Verify that a rewritten bullet introduces zero fabricated numbers or unverified skills."""
    warnings: list[str] = []

    orig_nums = set(_NUMBER_PATTERN.findall(original_bullet))
    new_nums = set(_NUMBER_PATTERN.findall(tailored_bullet))
    invented_nums = sorted(new_nums - orig_nums)
    if invented_nums:
        warnings.append(
            f"Unverified numeric claim(s) not in source bullet: {', '.join(invented_nums)}"
        )

    allowed_tech = _allowed_tech_set(profile, source_stack, original_bullet)
    introduced_unverified: list[str] = []
    added_keywords: list[str] = []
    jd_lower = {s.lower() for s in jd_skills}

    for skill in KNOWN_TECH_SKILLS:
        pat = _skill_pattern(skill)
        in_new = bool(pat.search(tailored_bullet))
        in_orig = bool(pat.search(original_bullet))
        if in_new and not in_orig:
            if skill.lower() not in allowed_tech:
                introduced_unverified.append(skill)
            elif skill.lower() in jd_lower:
                added_keywords.append(skill)

    if introduced_unverified:
        warnings.append(
            f"Introduced skill(s) absent from candidate profile: {', '.join(introduced_unverified)}"
        )

    return TailoredBullet(
        source_id=source_id,
        source_label=source_label,
        original_bullet=original_bullet,
        tailored_bullet=tailored_bullet.strip(),
        added_keywords=added_keywords,
        grounded=(len(warnings) == 0),
        hallucination_warnings=warnings,
    )


def heuristic_tailor_bullets(
    profile: FresherProfile,
    jd_skills: list[str],
    max_bullets: int = 4,
) -> list[TailoredBullet]:
    """Deterministic source-bound tailoring when no LLM API key is active."""
    candidates: list[tuple[str, str, list[str], str]] = []
    for exp in profile.experiences:
        label = f"{exp.title} @ {exp.company}"
        for bullet in exp.bullets:
            candidates.append((exp.id, label, exp.tech_stack, bullet))
    for proj in profile.projects:
        label = f"Project: {proj.title}"
        for bullet in proj.bullets:
            candidates.append((proj.id, label, proj.tech_stack, bullet))

    jd_set = {s.lower(): s for s in jd_skills}

    def score_candidate(item: tuple[str, str, list[str], str]) -> int:
        _, _, stack, bullet = item
        text = (bullet + " " + " ".join(stack)).lower()
        return sum(1 for k in jd_set if k in text)

    ranked = sorted(candidates, key=score_candidate, reverse=True)[:max_bullets]
    results: list[TailoredBullet] = []

    for source_id, source_label, stack, orig in ranked:
        matching_stack = [
            s for s in stack if s.lower() in jd_set and s.lower() not in orig.lower()
        ]
        if matching_stack:
            suffix = f" (leveraging {', '.join(matching_stack[:2])})"
            rewritten = orig.rstrip(".") + suffix + "."
        else:
            rewritten = orig

        results.append(
            verify_tailored_bullet(
                profile=profile,
                source_id=source_id,
                source_label=source_label,
                original_bullet=orig,
                tailored_bullet=rewritten,
                source_stack=stack,
                jd_skills=jd_skills,
            )
        )

    return results
