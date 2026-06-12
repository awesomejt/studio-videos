"""HTTP-level integration test fixtures.

Runs against a live API (compose test profile). Set API_URL env var
(default: http://localhost:5003) before running.
"""

from __future__ import annotations

import os

import httpx
import pytest


@pytest.fixture(scope="session")
def api_url() -> str:
    return os.environ.get("API_URL", "http://localhost:5003").rstrip("/")


@pytest.fixture(scope="session")
def client(api_url: str) -> httpx.Client:
    with httpx.Client(
        base_url=api_url,
        headers={"X-Organization": "default"},
        timeout=10.0,
    ) as c:
        yield c
