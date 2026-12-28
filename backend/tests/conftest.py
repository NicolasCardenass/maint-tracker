import pytest
from rest_framework.test import APIClient


@pytest.fixture
def client() -> APIClient:
    """The API as someone who is not signed in sees it, with CSRF checks like in a browser."""
    return APIClient(enforce_csrf_checks=True)
