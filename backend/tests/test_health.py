import socket

import pytest
from django.db import connection
from rest_framework.test import APIClient


@pytest.mark.django_db
def test_ok_when_the_database_answers(client: APIClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


@pytest.mark.django_db(transaction=True)
def test_503_while_the_database_is_unreachable(
    client: APIClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    with socket.socket() as unused:
        # Bound but not listening, so connections to this port are refused.
        unused.bind(("127.0.0.1", 0))
        connection.close()
        with monkeypatch.context() as patch:
            patch.setitem(connection.settings_dict, "HOST", "127.0.0.1")
            patch.setitem(connection.settings_dict, "PORT", unused.getsockname()[1])
            response = client.get("/api/health")
        assert response.status_code == 503
        assert response.json() == {"status": "error", "database": "unavailable"}

    assert client.get("/api/health").status_code == 200
