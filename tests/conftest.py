"""Shared pytest fixtures for GradSignal."""

from __future__ import annotations

from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture()
def client(tmp_path: Path) -> TestClient:
    db_file = tmp_path / "test_gradsignal.db"
    application = create_app(db_path=db_file)
    with TestClient(application) as tc:
        yield tc
