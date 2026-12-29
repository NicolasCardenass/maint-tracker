from datetime import date

import pytest
from rest_framework.test import APIClient

from accounts.models import User
from assets.models import Asset, Location


@pytest.fixture
def client() -> APIClient:
    """The API as someone who is not signed in sees it, with CSRF checks like in a browser."""
    return APIClient(enforce_csrf_checks=True)


@pytest.fixture
def api(db: None) -> APIClient:
    """The API for someone who is signed in."""
    client = APIClient()
    client.force_login(User.objects.create_user("ana"))
    return client


@pytest.fixture
def bakery(db: None) -> Location:
    return Location.objects.create(name="Bakery hall")


@pytest.fixture
def oven(bakery: Location) -> Asset:
    return Asset.objects.create(
        code="OVEN-1", name="Deck oven", location=bakery, running_since=date(2024, 3, 1)
    )
