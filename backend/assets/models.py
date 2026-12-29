from datetime import date, timedelta

from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models
from django.db.models import F, Q
from django.db.models.functions import Upper
from django.utils import timezone

# \Z and not $, which also accepts a line break at the end.
CODE_PATTERN = r"^[A-Z0-9]+(-[A-Z0-9]+)*\Z"


def not_in_the_future(value: date) -> None:
    # The day has not begun everywhere at the same time: accept it once it has somewhere (UTC+14).
    if value > (timezone.now() + timedelta(hours=14)).date():
        raise ValidationError("This date is in the future.")


class Location(models.Model):
    name = models.CharField(max_length=100)

    class Meta:
        ordering = ("name",)
        constraints = (
            models.UniqueConstraint(
                # Upper and not Lower, to compare like the "iexact" of the API: a few letters,
                # such as the Turkish dotted I, only match one of the two ways.
                Upper("name"),
                name="location_name_unique",
                violation_error_message="There is already a location with this name.",
            ),
            models.CheckConstraint(condition=Q(name__regex="[^ ]"), name="location_name_not_blank"),
        )

    def __str__(self) -> str:
        return self.name


class Asset(models.Model):
    """Something the team takes care of, such as an oven."""

    class Criticality(models.TextChoices):
        LOW = "low"
        MEDIUM = "medium"
        HIGH = "high"

    code = models.CharField(
        max_length=20,
        unique=True,
        validators=[
            RegexValidator(
                CODE_PATTERN, "Use capital letters, digits and hyphens, for example OVEN-1."
            )
        ],
        help_text="Short name written on the machine, for example OVEN-1.",
    )
    name = models.CharField(max_length=100)
    location = models.ForeignKey(Location, on_delete=models.PROTECT, related_name="assets")
    criticality = models.CharField(
        max_length=10,
        choices=Criticality.choices,
        default=Criticality.MEDIUM,
        help_text="How much the work suffers when it stops.",
    )
    running_since = models.DateField()
    retired_on = models.DateField(
        null=True,
        blank=True,
        validators=[not_in_the_future],
        help_text="Once filled in, the asset is out of use.",
    )

    class Meta:
        ordering = ("code",)
        constraints = (
            models.CheckConstraint(condition=Q(code__regex=CODE_PATTERN), name="asset_code_format"),
            models.CheckConstraint(condition=Q(name__regex="[^ ]"), name="asset_name_not_blank"),
            models.CheckConstraint(
                condition=Q(criticality__in=["low", "medium", "high"]),
                name="asset_criticality_valid",
            ),
            models.CheckConstraint(
                condition=Q(retired_on__isnull=True) | Q(retired_on__gte=F("running_since")),
                name="asset_retired_after_running",
                violation_error_message="An asset can't be retired before it starts running.",
            ),
        )

    def __str__(self) -> str:
        return f"{self.code} {self.name}"
