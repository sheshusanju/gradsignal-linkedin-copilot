"""Application pipeline, follow-up cadence, and funnel metrics endpoints."""

from __future__ import annotations

from collections import Counter

from fastapi import APIRouter, HTTPException, Request

from app.db import Database
from app.models import ApplicationCreate, ApplicationRecord, ApplicationUpdate

router = APIRouter(prefix="/api/applications", tags=["applications"])


def _db(request: Request) -> Database:
    return request.app.state.db


@router.get("", response_model=list[ApplicationRecord])
def list_applications(request: Request) -> list[ApplicationRecord]:
    return _db(request).list_applications()


@router.post("", response_model=ApplicationRecord)
def create_or_update_application(
    payload: ApplicationCreate, request: Request
) -> ApplicationRecord:
    return _db(request).upsert_application(payload)


@router.patch("/{app_id}", response_model=ApplicationRecord)
def patch_application(
    app_id: str, patch: ApplicationUpdate, request: Request
) -> ApplicationRecord:
    updated = _db(request).update_application(app_id, patch)
    if not updated:
        raise HTTPException(status_code=404, detail="Application record not found.")
    return updated


@router.delete("/{app_id}")
def delete_application(app_id: str, request: Request) -> dict[str, bool]:
    deleted = _db(request).delete_application(app_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Application record not found.")
    return {"deleted": True}


@router.get("/metrics/summary")
def get_pipeline_metrics(request: Request) -> dict:
    apps = _db(request).list_applications()
    counts = Counter(a.status for a in apps)
    active = [a for a in apps if a.status != "skipped_trap"]
    avg_roi = (
        round(sum(a.apply_roi_score for a in active) / len(active), 1)
        if active
        else 0.0
    )
    return {
        "total_tracked": len(apps),
        "traps_avoided": counts.get("skipped_trap", 0),
        "applied_or_outreach": (
            counts.get("applied", 0)
            + counts.get("outreach_sent", 0)
            + counts.get("interview", 0)
            + counts.get("offer", 0)
        ),
        "interviews": counts.get("interview", 0) + counts.get("offer", 0),
        "avg_roi_score": avg_roi,
        "by_status": dict(counts),
    }
