import os
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent

APP_ENV = os.getenv("APP_ENV", "dev")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        # Later files override earlier ones; missing files are skipped.
        # Real environment variables override both.
        env_file=(BASE_DIR / ".env", BASE_DIR / f".env.{APP_ENV}"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "databricks-ontology-model"
    APP_ENV: str = APP_ENV

    DATABRICKS_SERVER_HOSTNAME: str | None = None
    DATABRICKS_HTTP_PATH: str | None = None
    DATABRICKS_TOKEN: str | None = None
    DATABRICKS_CATALOG: str | None = None
    DATABRICKS_SCHEMA_NAME: str | None = None

setting = Settings()
