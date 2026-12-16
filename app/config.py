"""App settings, loaded from .env (or the environment) and validated by Pydantic."""

from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Every field is read from a DATABRICKS_* variable, e.g. token <- DATABRICKS_TOKEN."""

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        env_prefix="DATABRICKS_",
        extra="ignore",
    )

    # Connection (required)
    server_hostname: str
    http_path: str
    token: SecretStr  # hidden in logs/repr; read it with .get_secret_value()

    # Where the POC objects live (optional, defaults match the README)
    catalog: str = "workspace"
    schema_name: str = "ontology_poc"

    @field_validator("server_hostname")
    @classmethod
    def strip_scheme(cls, value: str) -> str:
        """Accept a pasted workspace URL: drop https:// and any trailing slash."""
        return value.removeprefix("https://").removeprefix("http://").rstrip("/")

    @property
    def schema_path(self) -> str:
        """Fully qualified schema, e.g. workspace.ontology_poc."""
        return f"{self.catalog}.{self.schema_name}"


@lru_cache
def get_settings() -> Settings:
    """Load settings once and reuse them (also usable as a FastAPI dependency)."""
    return Settings()
