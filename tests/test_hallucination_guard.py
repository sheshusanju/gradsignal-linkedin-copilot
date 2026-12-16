"""Tests for the zero-hallucination resume bullet verification guard."""

from app.db import default_sample_profile
from app.services.resume_tailor import verify_tailored_bullet


def test_flags_fabricated_metrics_and_unknown_skills() -> None:
    profile = default_sample_profile()
    orig = "Built FastAPI webhook ingestion endpoints processing 12k daily payment events."
    hallucinated = (
        "Architected Kubernetes and Kafka pipelines processing 12k daily events, improving latency by 45%."
    )

    checked = verify_tailored_bullet(
        profile=profile,
        source_id="intern_1",
        source_label="SWE Intern @ FinPulse Labs",
        original_bullet=orig,
        tailored_bullet=hallucinated,
        source_stack=["Python", "FastAPI"],
        jd_skills=["Kubernetes", "Kafka", "FastAPI"],
    )

    assert checked.grounded is False
    assert any("45%" in w for w in checked.hallucination_warnings)
    assert any("Kubernetes" in w for w in checked.hallucination_warnings)


def test_allows_grounded_rewrites_citing_verified_stack() -> None:
    profile = default_sample_profile()
    orig = "Built webhook ingestion endpoints processing 12k daily payment events."
    grounded = "Built Python and FastAPI webhook ingestion endpoints processing 12k daily payment events."

    checked = verify_tailored_bullet(
        profile=profile,
        source_id="intern_1",
        source_label="SWE Intern @ FinPulse Labs",
        original_bullet=orig,
        tailored_bullet=grounded,
        source_stack=["Python", "FastAPI"],
        jd_skills=["Python", "FastAPI"],
    )

    assert checked.grounded is True
    assert checked.hallucination_warnings == []
    assert "FastAPI" in checked.added_keywords
