"""LinkedIn job analysis and sample job presets endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Header, HTTPException, Request

from app.config import resolve_llm_config
from app.db import Database
from app.models import JobAnalysisResult, JobInput
from app.services.copilot_pipeline import run_job_analysis

router = APIRouter(prefix="/api/jobs", tags=["jobs"])

SAMPLE_JOBS: list[dict] = [
    {
        "id": "sample_fresher_good",
        "label": "Genuine New Grad: Associate Backend & AI Engineer (Clean Fit)",
        "job": {
            "title": "Associate Software Engineer - Backend & AI (2026 Grad)",
            "company": "VectorScale AI",
            "location": "Bengaluru (Hybrid)",
            "url": "https://www.linkedin.com/jobs/view/4102938471/",
            "listed_level": "Entry level",
            "workplace_type": "Hybrid",
            "easy_apply": True,
            "description": (
                "We are hiring 2025/2026 Computer Science graduates or candidates with 0-1 years of internship "
                "experience to join our Core API & Applied AI platform team.\n\n"
                "What you will build:\n"
                "- Develop clean Python and FastAPI microservices backed by PostgreSQL and Redis.\n"
                "- Build automated RAG evaluation harnesses, Pytest test suites, and Dockerized CI workflows.\n"
                "- Collaborate with senior engineers on REST APIs and lightweight React internal dashboards.\n\n"
                "Requirements:\n"
                "- Strong fundamentals in Python, SQL, Git, and REST APIs.\n"
                "- Internship or substantial project experience with FastAPI, PostgreSQL, Docker, or LLM integrations."
            ),
            "screening_questions": [
                "Are you legally authorized to work in India without visa sponsorship?",
                "What is your earliest available start date / notice period?",
                "How many years of Python and FastAPI experience do you have?",
                "Why are you interested in VectorScale AI?",
            ],
        },
    },
    {
        "id": "sample_hidden_trap",
        "label": "Hidden Trap: 'Entry Level' Role Asking 3+ Yrs & Prod SLA",
        "job": {
            "title": "Junior Platform Engineer (Entry Level)",
            "company": "LegacyCloud Corp",
            "location": "Hyderabad (On-site)",
            "url": "https://www.linkedin.com/jobs/view/4102991102/",
            "listed_level": "Entry level",
            "workplace_type": "On-site",
            "easy_apply": True,
            "description": (
                "Looking for a Junior Platform Engineer to join immediately.\n\n"
                "Requirements:\n"
                "- Minimum 3+ years of hands-on industry experience managing multi-region Kubernetes clusters.\n"
                "- Must architect end-to-end observability pipelines and own production 99.99% on-call SLA.\n"
                "- Lead cross-functional stakeholders across Terraform, Kafka, Spark, AWS, GCP, and Go.\n"
                "- Note: Selected candidates must sign a 2-year service agreement / employment bond."
            ),
            "screening_questions": [
                "How many years of production Kubernetes experience do you have?",
                "Are you comfortable signing a 2-year service agreement?",
            ],
        },
    },
    {
        "id": "sample_stretch",
        "label": "Stretch Role: Junior Full-Stack Product Engineer",
        "job": {
            "title": "Junior Full-Stack Engineer",
            "company": "FinLedger Studio",
            "location": "Remote",
            "url": "https://www.linkedin.com/jobs/view/4103012299/",
            "listed_level": "Entry level",
            "workplace_type": "Remote",
            "easy_apply": False,
            "description": (
                "Seeking an early-career Full-Stack Engineer (0-2 years experience or strong internships).\n"
                "Tech Stack: TypeScript, React, Next.js, Python, PostgreSQL, GraphQL, Docker, and AWS.\n"
                "You will ship customer-facing financial workflows, write integration tests, and optimize SQL queries."
            ),
            "screening_questions": [
                "What is your expected compensation?",
                "Tell us about a full-stack or API project you built end-to-end.",
            ],
        },
    },
]


def _db(request: Request) -> Database:
    return request.app.state.db


@router.get("/samples")
def list_sample_jobs() -> list[dict]:
    return SAMPLE_JOBS


@router.post("/analyze", response_model=JobAnalysisResult)
async def analyze_job(
    job: JobInput,
    request: Request,
    x_llm_provider: str | None = Header(default=None),
    x_llm_api_key: str | None = Header(default=None),
    x_llm_model: str | None = Header(default=None),
    x_llm_base_url: str | None = Header(default=None),
) -> JobAnalysisResult:
    llm_cfg = resolve_llm_config(
        header_provider=x_llm_provider,
        header_api_key=x_llm_api_key,
        header_model=x_llm_model,
        header_base_url=x_llm_base_url,
    )
    db = _db(request)
    profile = db.get_profile("default")
    result = await run_job_analysis(job=job, profile=profile, llm_cfg=llm_cfg)
    db.save_analysis(result)
    return result


@router.get("/history", response_model=list[JobAnalysisResult])
def get_analysis_history(request: Request) -> list[JobAnalysisResult]:
    return _db(request).list_analyses(limit=25)


@router.get("/{job_id}", response_model=JobAnalysisResult)
def get_analysis_by_id(job_id: str, request: Request) -> JobAnalysisResult:
    result = _db(request).get_analysis(job_id)
    if not result:
        raise HTTPException(status_code=404, detail="Job analysis not found.")
    return result
