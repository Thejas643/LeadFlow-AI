"""Shared fixtures for the capture API tests."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_repository
from app.main import app
from app.services.lead_repository import InMemoryLeadRepository


@pytest.fixture
def repository() -> InMemoryLeadRepository:
    """Return a fresh in-memory store so tests cannot see each other's leads."""
    return InMemoryLeadRepository()


@pytest.fixture
def client(repository: InMemoryLeadRepository) -> Iterator[TestClient]:
    """Return an API client bound to the fresh store."""
    app.dependency_overrides[get_repository] = lambda: repository
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
