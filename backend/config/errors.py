"""Turns expected problems into answers that explain them, instead of a 500."""

import logging
from collections import Counter
from typing import Any

from django.db import InterfaceError, OperationalError
from django.db.models import ProtectedError
from psycopg.errors import ForeignKeyViolation, UniqueViolation
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger(__name__)


def handle_exception(exc: Exception, context: dict[str, Any]) -> Response | None:
    if isinstance(exc, ProtectedError):
        return _answer(status.HTTP_409_CONFLICT, _in_use(exc))

    # Serializers check these rules first, so the database only refuses a request when another
    # one got in between. Violations of other constraints are bugs and stay a 500.
    if isinstance(exc.__cause__, UniqueViolation | ForeignKeyViolation):
        return _answer(
            status.HTTP_409_CONFLICT,
            "This conflicts with a change made at the same time. Reload and try again.",
        )

    if isinstance(exc, OperationalError | InterfaceError):
        logger.error("Lost the database during a request", exc_info=exc)
        return _answer(
            status.HTTP_503_SERVICE_UNAVAILABLE, "The database is unavailable. Try again shortly."
        )

    return exception_handler(exc, context)


def _answer(status_code: int, detail: str) -> Response:
    return Response({"detail": detail}, status=status_code)


def _in_use(exc: ProtectedError) -> str:
    counts = Counter(type(item)._meta for item in exc.protected_objects)
    users = " and ".join(
        f"{count} {meta.verbose_name if count == 1 else meta.verbose_name_plural}"
        for meta, count in counts.items()
    )
    return f"This can't be deleted because it is used by {users}."
