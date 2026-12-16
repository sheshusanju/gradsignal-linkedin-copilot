"""Candidate fresher profile endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Request

from app.db import Database, default_sample_profile
from app.models import FresherProfile

router = APIRouter(prefix="/api/profile", tags=["profile"])


def _db(request: Request) -> Database:
    return request.app.state.db


@router.get("", response_model=FresherProfile)
def get_profile(request: Request) -> FresherProfile:
    return _db(request).get_profile("default")


@router.put("", response_model=FresherProfile)
def update_profile(profile: FresherProfile, request: Request) -> FresherProfile:
    profile.id = "default"
    return _db(request).save_profile(profile)


@router.post("/reset-sample", response_model=FresherProfile)
def reset_sample_profile(request: Request) -> FresherProfile:
    sample = default_sample_profile()
    return _db(request).save_profile(sample)
