"""End-to-end API flow tests using FastAPI TestClient."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_full_job_analyze_and_pipeline_flow(client: TestClient, monkeypatch) -> None:
    monkeypatch.setenv("LLM_API_KEY", "")

    samples = client.get("/api/jobs/samples")
    assert samples.status_code == 200
    good_job = samples.json()[0]["job"]

    analyzed = client.post("/api/jobs/analyze", json=good_job)
    assert analyzed.status_code == 200
    body = analyzed.json()
    assert body["analysis_mode"] == "heuristic_fallback"
    assert body["apply_roi_score"] >= 65
    assert len(body["outreach_messages"]) == 4
    assert all(m["char_count"] <= m["char_limit"] for m in body["outreach_messages"])

    created = client.post(
        "/api/applications",
        json={
            "job_id": body["job_id"],
            "title": body["title"],
            "company": body["company"],
            "location": body["location"],
            "url": body["url"],
            "status": "applied",
            "apply_roi_score": body["apply_roi_score"],
            "verdict": body["verdict"],
        },
    )
    assert created.status_code == 200
    app_rec = created.json()
    assert app_rec["status"] == "applied"
    assert app_rec["next_followup_at"] is not None

    patched = client.patch(
        f"/api/applications/{app_rec['id']}",
        json={"status": "interview", "notes": "Recruiter screen scheduled"},
    )
    assert patched.status_code == 200
    assert patched.json()["status"] == "interview"

    metrics = client.get("/api/applications/metrics/summary")
    assert metrics.status_code == 200
    assert metrics.json()["total_tracked"] == 1
    assert metrics.json()["interviews"] == 1


def test_settings_key_header_override_and_mocked_llm(client: TestClient, monkeypatch) -> None:
    async def fake_chat_json(cfg, system_prompt, user_prompt, timeout_seconds=35.0):
        return {
            "verdict_summary": "Strong backend fit backed by FinPulse internship.",
            "tailored_bullets": [
                {
                    "source_id": "intern_1",
                    "source_label": "SWE Intern @ FinPulse Labs",
                    "original_bullet": "Built FastAPI webhook ingestion endpoints processing 12k daily payment events with Pydantic validation.",
                    "tailored_bullet": "Built Python and FastAPI webhook ingestion REST APIs processing 12k daily payment events with Pydantic validation.",
                }
            ],
            "outreach_messages": [
                {
                    "persona": "alumni",
                    "channel": "connection_note",
                    "message": "I hope this message finds you well. Fellow NIT grad applying for Associate Backend Engineer!",
                    "hook_reason": "Alumni hook",
                }
            ],
            "screening_answers": [
                {
                    "question": "Why VectorScale AI?",
                    "answer": "Strong overlap with my FastAPI and RAG evaluation toolkit.",
                    "confidence": "high",
                    "grounded_sources": ["proj_1"],
                }
            ],
            "missing_skills_roadmap": ["Add a Redis caching benchmark to DocuGuard."],
        }

    monkeypatch.setattr("app.services.copilot_pipeline.chat_json", fake_chat_json)

    samples = client.get("/api/jobs/samples").json()
    resp = client.post(
        "/api/jobs/analyze",
        json=samples[0]["job"],
        headers={
            "X-LLM-Provider": "openai",
            "X-LLM-Api-Key": "sk-test-demo-key",
            "X-LLM-Model": "gpt-4o-mini",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["analysis_mode"] == "ai:openai:gpt-4o-mini"
    assert data["tailored_bullets"][0]["grounded"] is True
    assert "I hope this message finds you well" in data["outreach_messages"][0]["cliches_removed"]
