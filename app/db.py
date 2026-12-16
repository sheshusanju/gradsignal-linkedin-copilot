"""SQLite persistence layer for profiles, analyzed jobs, and application pipeline."""

from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterator

from app.config import get_db_path
from app.models import (
    ApplicationCreate,
    ApplicationRecord,
    ApplicationUpdate,
    FresherProfile,
    JobAnalysisResult,
    ProfileExperience,
    ProfileProject,
)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def default_sample_profile() -> FresherProfile:
    """Realistic fresher profile loaded on first boot so the workspace works immediately."""
    return FresherProfile(
        id="default",
        full_name="Aarav Mehta",
        headline="CS Graduate '26 | Python, FastAPI, React & Applied ML",
        graduation_year=2026,
        degree="B.Tech in Computer Science & Engineering",
        university="National Institute of Technology",
        location="Bengaluru / Remote",
        work_authorization="Authorized to work (India / Remote)",
        notice_period="Immediate",
        expected_compensation="6-10 LPA (Flexible for high-growth engineering teams)",
        target_roles=[
            "Software Engineer - New Grad",
            "Associate Backend Engineer",
            "Junior Full Stack Developer",
            "Associate AI / ML Engineer",
        ],
        skills=[
            "Python",
            "FastAPI",
            "SQL",
            "PostgreSQL",
            "TypeScript",
            "React",
            "Docker",
            "Git",
            "REST APIs",
            "Pytest",
            "Redis",
            "LLM Integration",
        ],
        experiences=[
            ProfileExperience(
                id="intern_1",
                company="FinPulse Labs",
                title="Software Engineering Intern",
                duration="May 2025 - Aug 2025",
                is_internship=True,
                tech_stack=["Python", "FastAPI", "PostgreSQL", "Docker", "Pytest"],
                bullets=[
                    "Built FastAPI webhook ingestion endpoints processing 12k daily payment events with Pydantic validation.",
                    "Reduced slow SQL query latency by optimizing composite PostgreSQL indexes and adding Pytest integration checks.",
                    "Containerized the billing microservice with Docker and wired GitHub Actions CI checks.",
                ],
            )
        ],
        projects=[
            ProfileProject(
                id="proj_1",
                title="DocuGuard RAG Evaluation Toolkit",
                role="Creator",
                tech_stack=["Python", "FastAPI", "SQLite", "React", "Docker"],
                bullets=[
                    "Implemented hybrid BM25 + dense retrieval pipeline with automated faithfulness scoring across 250 test queries.",
                    "Built REST APIs and an interactive React diff dashboard to compare prompt and chunking regressions.",
                ],
                github_url="https://github.com/example/docuguard",
            ),
            ProfileProject(
                id="proj_2",
                title="CampusFlow Queue & Notification Engine",
                role="Backend Lead",
                tech_stack=["Python", "Redis", "PostgreSQL", "TypeScript"],
                bullets=[
                    "Designed a Redis-backed asynchronous job worker with exponential backoff retries and dead-letter logging.",
                    "Delivered real-time status updates via WebSockets for 1,400 student hackathon registrations.",
                ],
                github_url="https://github.com/example/campusflow",
            ),
        ],
        certifications=[
            "AWS Certified Cloud Practitioner",
            "Postman API Fundamentals Student Expert",
        ],
    )


class Database:
    """Lightweight SQLite store."""

    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = db_path or get_db_path()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_schema()

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def init_schema(self) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS profiles (
                    id TEXT PRIMARY KEY,
                    payload TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS job_analyses (
                    job_id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    company TEXT NOT NULL,
                    verdict TEXT NOT NULL,
                    apply_roi_score INTEGER NOT NULL,
                    payload TEXT NOT NULL,
                    analyzed_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS applications (
                    id TEXT PRIMARY KEY,
                    job_id TEXT NOT NULL UNIQUE,
                    title TEXT NOT NULL,
                    company TEXT NOT NULL,
                    location TEXT NOT NULL,
                    url TEXT NOT NULL,
                    status TEXT NOT NULL,
                    apply_roi_score INTEGER NOT NULL,
                    verdict TEXT NOT NULL,
                    applied_at TEXT,
                    next_followup_at TEXT,
                    followup_stage INTEGER NOT NULL DEFAULT 0,
                    notes TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )

    def get_profile(self, profile_id: str = "default") -> FresherProfile:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT payload FROM profiles WHERE id = ?", (profile_id,)
            ).fetchone()
            if row:
                return FresherProfile.model_validate_json(row["payload"])

        sample = default_sample_profile()
        self.save_profile(sample)
        return sample

    def save_profile(self, profile: FresherProfile) -> FresherProfile:
        now = utc_now_iso()
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO profiles (id, payload, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    payload = excluded.payload,
                    updated_at = excluded.updated_at
                """,
                (profile.id, profile.model_dump_json(), now),
            )
        return profile

    def save_analysis(self, result: JobAnalysisResult) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO job_analyses (job_id, title, company, verdict, apply_roi_score, payload, analyzed_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(job_id) DO UPDATE SET
                    title = excluded.title,
                    company = excluded.company,
                    verdict = excluded.verdict,
                    apply_roi_score = excluded.apply_roi_score,
                    payload = excluded.payload,
                    analyzed_at = excluded.analyzed_at
                """,
                (
                    result.job_id,
                    result.title,
                    result.company,
                    result.verdict,
                    result.apply_roi_score,
                    result.model_dump_json(),
                    result.analyzed_at,
                ),
            )

    def get_analysis(self, job_id: str) -> JobAnalysisResult | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT payload FROM job_analyses WHERE job_id = ?", (job_id,)
            ).fetchone()
            if not row:
                return None
            return JobAnalysisResult.model_validate_json(row["payload"])

    def list_analyses(self, limit: int = 25) -> list[JobAnalysisResult]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT payload FROM job_analyses ORDER BY analyzed_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [JobAnalysisResult.model_validate_json(r["payload"]) for r in rows]

    def upsert_application(self, payload: ApplicationCreate) -> ApplicationRecord:
        now_dt = datetime.now(timezone.utc).replace(microsecond=0)
        now = now_dt.isoformat()
        applied_at = now if payload.status in {"applied", "outreach_sent"} else None
        next_followup = (
            (now_dt + timedelta(days=4)).isoformat()
            if payload.status in {"applied", "outreach_sent"}
            else None
        )

        with self.connect() as conn:
            existing = conn.execute(
                "SELECT * FROM applications WHERE job_id = ?", (payload.job_id,)
            ).fetchone()
            if existing:
                conn.execute(
                    """
                    UPDATE applications
                    SET status = ?, notes = ?, updated_at = ?,
                        applied_at = COALESCE(applied_at, ?),
                        next_followup_at = COALESCE(next_followup_at, ?)
                    WHERE job_id = ?
                    """,
                    (
                        payload.status,
                        payload.notes or existing["notes"],
                        now,
                        applied_at,
                        next_followup,
                        payload.job_id,
                    ),
                )
                row = conn.execute(
                    "SELECT * FROM applications WHERE job_id = ?", (payload.job_id,)
                ).fetchone()
                return self._row_to_app(row)

            app_id = f"app_{uuid.uuid4().hex[:10]}"
            conn.execute(
                """
                INSERT INTO applications (
                    id, job_id, title, company, location, url, status,
                    apply_roi_score, verdict, applied_at, next_followup_at,
                    followup_stage, notes, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?)
                """,
                (
                    app_id,
                    payload.job_id,
                    payload.title,
                    payload.company,
                    payload.location,
                    payload.url,
                    payload.status,
                    payload.apply_roi_score,
                    payload.verdict,
                    applied_at,
                    next_followup,
                    payload.notes,
                    now,
                    now,
                ),
            )
            row = conn.execute(
                "SELECT * FROM applications WHERE id = ?", (app_id,)
            ).fetchone()
            return self._row_to_app(row)

    def update_application(self, app_id: str, patch: ApplicationUpdate) -> ApplicationRecord | None:
        now_dt = datetime.now(timezone.utc).replace(microsecond=0)
        now = now_dt.isoformat()
        with self.connect() as conn:
            existing = conn.execute(
                "SELECT * FROM applications WHERE id = ?", (app_id,)
            ).fetchone()
            if not existing:
                return None

            new_status = patch.status if patch.status is not None else existing["status"]
            new_notes = patch.notes if patch.notes is not None else existing["notes"]
            new_stage = (
                patch.followup_stage
                if patch.followup_stage is not None
                else existing["followup_stage"]
            )

            applied_at = existing["applied_at"]
            next_followup = existing["next_followup_at"]
            if new_status in {"applied", "outreach_sent"} and not applied_at:
                applied_at = now
                next_followup = (now_dt + timedelta(days=4)).isoformat()
            elif patch.followup_stage is not None and new_stage > existing["followup_stage"]:
                days = 6 if new_stage == 1 else 7
                next_followup = (now_dt + timedelta(days=days)).isoformat()
            elif new_status in {"interview", "offer", "rejected", "skipped_trap"}:
                next_followup = None

            conn.execute(
                """
                UPDATE applications
                SET status = ?, notes = ?, followup_stage = ?,
                    applied_at = ?, next_followup_at = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    new_status,
                    new_notes,
                    new_stage,
                    applied_at,
                    next_followup,
                    now,
                    app_id,
                ),
            )
            row = conn.execute(
                "SELECT * FROM applications WHERE id = ?", (app_id,)
            ).fetchone()
            return self._row_to_app(row)

    def list_applications(self) -> list[ApplicationRecord]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM applications ORDER BY updated_at DESC"
            ).fetchall()
            return [self._row_to_app(r) for r in rows]

    def delete_application(self, app_id: str) -> bool:
        with self.connect() as conn:
            cur = conn.execute("DELETE FROM applications WHERE id = ?", (app_id,))
            return cur.rowcount > 0

    @staticmethod
    def _row_to_app(row: sqlite3.Row) -> ApplicationRecord:
        return ApplicationRecord(
            id=row["id"],
            job_id=row["job_id"],
            title=row["title"],
            company=row["company"],
            location=row["location"],
            url=row["url"],
            status=row["status"],
            apply_roi_score=row["apply_roi_score"],
            verdict=row["verdict"],
            applied_at=row["applied_at"],
            next_followup_at=row["next_followup_at"],
            followup_stage=row["followup_stage"],
            notes=row["notes"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )
