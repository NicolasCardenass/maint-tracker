"""What changes between one installation and another, read from environment variables."""

from pathlib import Path
from typing import Literal, Self

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent

# Public, because it is in the repository: anyone could forge a session signed with it.
DEVELOPMENT_SECRET_KEY = "development-only-secret-key-do-not-use-in-production"  # noqa: S105
MIN_SECRET_KEY_LENGTH = 50


class Environment(BaseSettings):
    """Variables prefixed with ``MAINT_``, from the process or from ``backend/.env``.

    The environment is "production" unless it says otherwise, so an installation that was not
    configured refuses to start instead of running with the development defaults.
    """

    model_config = SettingsConfigDict(
        env_prefix="MAINT_",
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        # The message of a validation error would show the secret key and the database password.
        hide_input_in_errors=True,
    )

    environment: Literal["development", "production"] = "production"
    secret_key: SecretStr = SecretStr(DEVELOPMENT_SECRET_KEY)
    allowed_hosts: list[str] = []

    db_host: str = "localhost"
    db_port: int = Field(default=5432, ge=1, le=65535)
    db_name: str = "maint_tracker"
    db_user: str = "maint_tracker"
    db_password: SecretStr = SecretStr("")

    @model_validator(mode="after")
    def _check_production(self) -> Self:
        if self.environment != "production":
            return self
        key = self.secret_key.get_secret_value()
        if key == DEVELOPMENT_SECRET_KEY or len(key) < MIN_SECRET_KEY_LENGTH:
            raise ValueError(
                "MAINT_SECRET_KEY must be a random value of at least "
                f"{MIN_SECRET_KEY_LENGTH} characters in production "
                "(for development, set MAINT_ENVIRONMENT=development)"
            )
        if not self.allowed_hosts:
            raise ValueError(
                "MAINT_ALLOWED_HOSTS must list the host names of the site in production, "
                'for example ["maintenance.example.com"]'
            )
        return self
