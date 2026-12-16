"""Tests for LinkedIn micro-outreach character limits and anti-cliche linter."""

from app.services.outreach_engine import build_outreach_entry


def test_strips_ai_cliches_and_enforces_300_char_limit() -> None:
    noisy = (
        "I hope this message finds you well. I am a passionate self-starter looking to "
        "hit the ground running at your company. " + ("word " * 70)
    )
    entry = build_outreach_entry(
        persona="recruiter",
        channel="connection_note",
        raw_message=noisy,
        hook_reason="Test",
    )

    assert len(entry.message) <= 300
    assert entry.char_count == len(entry.message)
    assert "I hope this message finds you well" in entry.cliches_removed
    assert "passionate self-starter" in entry.cliches_removed
    assert "hit the ground running" in entry.cliches_removed
    assert "passionate self-starter" not in entry.message.lower()
