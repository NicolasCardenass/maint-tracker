from datetime import UTC, date, datetime
from typing import Any

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.test import Client
from django.utils import timezone
from pytest_django import DjangoAssertNumQueries
from rest_framework.test import APIClient

from accounts.models import User
from assets.models import Asset, Location, not_in_the_future
from tests.concurrency import second_waits_for_first

pytestmark = pytest.mark.django_db


def mixer(room: Location, **changes: Any) -> dict[str, Any]:
    return {
        "code": "MIXER-1",
        "name": "Spiral mixer",
        "location": room.pk,
        "running_since": "2025-01-10",
    } | changes


# Locations


def test_a_location_can_be_created_renamed_listed_and_deleted(api: APIClient) -> None:
    created = api.post("/api/locations", {"name": "  Packing room "})
    assert created.status_code == 201
    assert created.json()["name"] == "Packing room"
    url = f"/api/locations/{created.json()['id']}"

    assert api.patch(url, {"name": "Packing"}).json()["name"] == "Packing"
    assert [location["name"] for location in api.get("/api/locations").json()] == ["Packing"]
    assert api.delete(url).status_code == 204
    assert api.get(url).status_code == 404


def test_location_names_are_unique_whatever_the_case(api: APIClient, bakery: Location) -> None:
    response = api.post("/api/locations", {"name": "BAKERY hall"})
    assert response.status_code == 400
    assert response.json() == {"name": ["There is already a location with this name."]}

    same = api.patch(f"/api/locations/{bakery.pk}", {"name": "Bakery Hall"})
    assert same.status_code == 200


@pytest.mark.parametrize(
    ("first", "second"),
    [("\u212aitchen", "kitchen"), ("\u0130zmir", "izmir"), ("Straße", "STRASSE")],
)
def test_unusual_letters_do_not_look_like_a_conflict(
    api: APIClient, first: str, second: str
) -> None:
    """The API and the constraint must agree, whether they take the names as equal or not."""
    assert api.post("/api/locations", {"name": first}).status_code == 201
    assert api.post("/api/locations", {"name": second}).status_code in (201, 400)


def test_a_location_needs_a_name(api: APIClient) -> None:
    assert api.post("/api/locations", {"name": "   "}).status_code == 400
    assert api.post("/api/locations", {}).status_code == 400


def test_a_location_with_assets_is_not_deleted(
    api: APIClient, bakery: Location, oven: Asset
) -> None:
    response = api.delete(f"/api/locations/{bakery.pk}")
    assert response.status_code == 409
    assert response.json() == {"detail": "This can't be deleted because it is used by 1 asset."}
    assert Location.objects.filter(pk=bakery.pk).exists()


# Assets


def test_an_asset_can_be_created_and_read(api: APIClient, bakery: Location) -> None:
    created = api.post("/api/assets", mixer(bakery))
    assert created.status_code == 201
    expected = {
        "id": created.json()["id"],
        "code": "MIXER-1",
        "name": "Spiral mixer",
        "location": bakery.pk,
        "location_name": "Bakery hall",
        "criticality": "medium",
        "running_since": "2025-01-10",
        "retired_on": None,
    }
    assert created.json() == expected
    assert api.get(f"/api/assets/{expected['id']}").json() == expected
    assert api.get("/api/assets").json() == [expected]


def test_an_asset_can_be_retired_and_deleted(api: APIClient, oven: Asset) -> None:
    url = f"/api/assets/{oven.pk}"
    assert api.patch(url, {"retired_on": "2026-06-30"}).json()["retired_on"] == "2026-06-30"
    assert api.delete(url).status_code == 204
    assert api.get(url).status_code == 404


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("code", ""),
        ("code", "oven-2"),
        ("code", "OVEN 2"),
        ("code", "-OVEN"),
        ("code", "OVEN--2"),
        ("code", "O" * 21),
        ("name", " "),
        ("location", None),
        ("location", 0),
        ("location", 10**30),
        ("location", "kitchen"),
        ("criticality", "extreme"),
        ("running_since", None),
        ("running_since", "10/01/2025"),
        ("retired_on", "2025-01-09"),
        ("retired_on", "2999-12-31"),
    ],
)
def test_invalid_assets_are_refused_with_the_field(
    api: APIClient, bakery: Location, field: str, value: object
) -> None:
    response = api.post("/api/assets", mixer(bakery, **{field: value}))
    assert response.status_code == 400
    assert list(response.json()) == [field]
    assert not Asset.objects.exists()


def test_asset_codes_are_unique(api: APIClient, bakery: Location, oven: Asset) -> None:
    response = api.post("/api/assets", mixer(bakery, code="OVEN-1"))
    assert response.status_code == 400
    assert list(response.json()) == ["code"]


@pytest.mark.parametrize("change", [{"retired_on": "2024-02-29"}, {"running_since": "2026-02-01"}])
def test_changing_one_date_is_checked_against_the_saved_one(
    api: APIClient, oven: Asset, change: dict[str, str]
) -> None:
    if "running_since" in change:
        Asset.objects.update(retired_on=date(2026, 1, 1))
    response = api.patch(f"/api/assets/{oven.pk}", change)
    assert response.status_code == 400
    assert list(response.json()) == ["retired_on"]


@pytest.mark.parametrize("pk", ["0", "abc", "9" * 40])
def test_an_unknown_asset_is_a_404(api: APIClient, pk: str) -> None:
    assert api.get(f"/api/assets/{pk}").status_code == 404
    assert api.patch(f"/api/assets/{pk}", {}).status_code == 404


def test_a_body_that_is_not_an_object_is_a_400(api: APIClient) -> None:
    assert api.post("/api/assets", ["OVEN-2"]).status_code == 400
    broken = api.post("/api/assets", '{"code": ', content_type="application/json")
    assert broken.status_code == 400


@pytest.mark.parametrize(
    "body",
    [
        '{"location": 1e400}',
        '{"criticality": "\\ud800"}',
        '{"\\ud800": 1}',
        '{"name": ' + "[" * 100_000 + "]" * 100_000 + "}",
    ],
    ids=["infinite number", "half a character", "half a character as name", "too deep"],
)
def test_json_that_can_not_be_used_is_a_400(api: APIClient, body: str) -> None:
    response = api.post("/api/assets", body, content_type="application/json")
    assert response.status_code == 400
    assert "not supported" in response.json()["detail"]


def test_an_asset_can_be_retired_on_a_day_that_began_somewhere(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    noon = datetime(2026, 6, 30, 12, tzinfo=UTC)  # already July 1 in Kiribati
    monkeypatch.setattr(timezone, "now", lambda: noon)
    not_in_the_future(date(2026, 7, 1))
    with pytest.raises(ValidationError, match="in the future"):
        not_in_the_future(date(2026, 7, 2))


def test_the_list_does_not_make_one_query_per_asset(
    api: APIClient, bakery: Location, django_assert_num_queries: DjangoAssertNumQueries
) -> None:
    for number in range(5):
        Asset.objects.create(
            code=f"PACKER-{number}",
            name="Packer",
            location=bakery,
            running_since=date(2025, 1, 1),
        )
    with django_assert_num_queries(3):  # session, user, assets with their locations
        assert len(api.get("/api/assets").json()) == 5


def test_reading_and_writing_need_a_signed_in_user(client: APIClient, oven: Asset) -> None:
    for url in ("/api/locations", "/api/assets", f"/api/assets/{oven.pk}"):
        assert client.get(url).status_code == 403
    assert client.post("/api/locations", {"name": "Yard"}).status_code == 403
    assert client.delete(f"/api/assets/{oven.pk}").status_code == 403


# The database refuses what gets past the API


@pytest.mark.parametrize(
    ("change", "constraint"),
    [
        ({"code": "oven 1"}, "asset_code_format"),
        ({"code": "OVEN-1\n"}, "asset_code_format"),
        ({"name": ""}, "asset_name_not_blank"),
        ({"name": "  "}, "asset_name_not_blank"),
        ({"criticality": "extreme"}, "asset_criticality_valid"),
        ({"retired_on": date(2024, 2, 29)}, "asset_retired_after_running"),
    ],
)
def test_constraints_of_an_asset(oven: Asset, change: dict[str, Any], constraint: str) -> None:
    with pytest.raises(IntegrityError, match=constraint):
        Asset.objects.filter(pk=oven.pk).update(**change)


def test_constraints_of_a_location(bakery: Location) -> None:
    with pytest.raises(IntegrityError, match="location_name_unique"), transaction.atomic():
        Location.objects.create(name="bakery HALL")
    with pytest.raises(IntegrityError, match="location_name_not_blank"):
        Location.objects.create(name="  ")


# Two people at the same time


@pytest.mark.django_db(transaction=True)
def test_two_assets_created_at_once_with_the_same_code(api: APIClient, bakery: Location) -> None:
    with second_waits_for_first(lambda: api.post("/api/assets", mixer(bakery))) as second:
        Asset.objects.create(
            code="MIXER-1", name="Mixer", location=bakery, running_since=date(2025, 1, 1)
        )
    assert second.result().status_code == 409
    assert "at the same time" in second.result().json()["detail"]
    assert Asset.objects.count() == 1


@pytest.mark.django_db(transaction=True)
def test_a_location_is_not_deleted_while_it_receives_an_asset(
    api: APIClient, bakery: Location
) -> None:
    with second_waits_for_first(lambda: api.delete(f"/api/locations/{bakery.pk}")) as second:
        Asset.objects.create(
            code="MIXER-1", name="Mixer", location=bakery, running_since=date(2025, 1, 1)
        )
        with connection.cursor() as cursor:
            # The foreign key is checked, and its lock taken, now instead of at the commit.
            cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")
    assert second.result().status_code == 409
    assert Location.objects.filter(pk=bakery.pk).exists()


@pytest.mark.django_db(transaction=True)
def test_an_asset_is_not_created_in_a_location_that_is_being_deleted(
    api: APIClient, bakery: Location
) -> None:
    with second_waits_for_first(lambda: api.post("/api/assets", mixer(bakery))) as second:
        Location.objects.filter(pk=bakery.pk).delete()
    assert second.result().status_code == 409
    assert not Asset.objects.exists()


@pytest.mark.django_db(transaction=True)
def test_two_edits_at_once_are_both_kept(api: APIClient, oven: Asset) -> None:
    url = f"/api/assets/{oven.pk}"
    with second_waits_for_first(lambda: api.patch(url, {"criticality": "high"})) as second:
        Asset.objects.filter(pk=oven.pk).update(name="Deck oven, left")
    assert second.result().status_code == 200
    oven.refresh_from_db()
    assert (oven.name, oven.criticality) == ("Deck oven, left", "high")


@pytest.mark.django_db(transaction=True)
def test_two_edits_that_only_conflict_together(api: APIClient, oven: Asset) -> None:
    url = f"/api/assets/{oven.pk}"
    with second_waits_for_first(lambda: api.patch(url, {"retired_on": "2025-01-01"})) as second:
        Asset.objects.filter(pk=oven.pk).update(running_since=date(2026, 1, 1))
    assert second.result().status_code == 400
    assert list(second.result().json()) == ["retired_on"]


# A lost connection


@pytest.mark.django_db(transaction=True)
def test_a_lost_connection_is_a_503_and_the_next_request_works(api: APIClient, oven: Asset) -> None:
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_backend_pid()")
        pid = cursor.fetchone()[0]
    other = connection.copy()
    try:
        with other.cursor() as cursor:
            cursor.execute("SELECT pg_terminate_backend(%s, 5000)", [pid])
    finally:
        other.close()

    response = api.get("/api/assets")
    assert response.status_code == 503
    assert response.json() == {"detail": "The database is unavailable. Try again shortly."}

    connection.close_if_unusable_or_obsolete()  # Django does this at the end of each request
    assert api.get("/api/assets").status_code == 200


# Admin site


def test_the_admin_explains_what_is_wrong(admin_client: Client, bakery: Location) -> None:
    form = mixer(bakery, criticality="low", retired_on="2024-01-01")
    response = admin_client.post("/admin/assets/asset/add/", form)
    assert response.status_code == 200
    assert "retired before it starts running" in response.content.decode()

    assert (
        admin_client.post("/admin/assets/asset/add/", form | {"retired_on": ""}).status_code == 302
    )
    assert Asset.objects.get().code == "MIXER-1"


def test_the_admin_needs_a_staff_user(api: APIClient) -> None:
    assert not User.objects.get().is_staff
    assert api.get("/admin/assets/asset/").status_code == 302
