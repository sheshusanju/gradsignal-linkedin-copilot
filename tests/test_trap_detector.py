"""Tests for the hidden-seniority trap detector and claim-vs-evidence audit."""

from app.db import default_sample_profile
from app.models import JobInput
from app.services.trap_detector import analyze_traps_and_fit


def test_detects_hidden_seniority_and_bond_trap() -> None:
    profile = default_sample_profile()
    job = JobInput(
        title="Junior Platform Engineer",
        company="LegacyCloud",
        listed_level="Entry level",
        description=(
            "We need a Junior engineer with minimum 3+ years of hands-on experience "
            "owning production Kubernetes clusters and leading a team of contractors. "
            "Candidates must sign a 2-year bond."
        ),
    )
    res = analyze_traps_and_fit(job, profile)

    codes = {flag.code for flag in res.trap_flags}
    assert "EXPERIENCE_INFLATION_HIGH" in codes
    assert "BOND_OR_DEPOSIT_FLAG" in codes
    assert res.is_fresher_friendly is False
    assert res.verdict == "SKIP_TRAP"


def test_accepts_genuine_fresher_role_with_verified_proof() -> None:
    profile = default_sample_profile()
    job = JobInput(
        title="Associate Backend Engineer (2026 Grad)",
        company="VectorScale",
        listed_level="Entry level",
        description=(
            "Hiring 2026 CS grads (0-1 years experience). Build Python and FastAPI REST APIs, "
            "write Pytest suites, optimize PostgreSQL queries, and ship services in Docker."
        ),
    )
    res = analyze_traps_and_fit(job, profile)

    assert res.is_fresher_friendly is True
    assert res.verdict in {"DIRECT_APPLY", "APPLY_WITH_REFERRAL"}
    assert res.apply_roi_score >= 70
    verified = [r.requirement for r in res.requirement_audit if r.status == "verified_proof"]
    assert "Python" in verified
    assert "FastAPI" in verified
