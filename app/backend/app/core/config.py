from functools import lru_cache
from pathlib import Path, PureWindowsPath

from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import SecretStr, field_validator
from sqlalchemy.engine import make_url


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = (
        "postgresql+psycopg://sovereign:local_dev_only@localhost:5432/sovereign_risk"
    )
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    world_bank_base_url: str = "https://api.worldbank.org/v2"
    raw_data_dir: Path = Path("app/data/raw")
    report_data_dir: Path = Path("app/data/reports")
    predictions_blob_url: str = ""
    predictions_file: str = ""
    scenario_model_file: str = ""
    scenario_model_sha256: str = ""
    scenario_snapshot_file: str = ""
    scenario_bundle_file: str = ""
    scenario_evidence_file: str = ""
    scenario_runs_dir: str = ""
    scenario_run_label: str = "Research model"
    scenario_text_model_file: str = ""
    scenario_text_model_sha256: str = ""
    scenario_text_corpus_file: str = ""
    azure_openai_endpoint: str = ""
    azure_openai_deployment: str = ""
    azure_openai_api_key: SecretStr = SecretStr("")
    frontend_dir: Path = Path(__file__).resolve().parents[3] / "frontend" / "dist"

    @field_validator("raw_data_dir", "report_data_dir", mode="before")
    @classmethod
    def relocated_local_data(cls, value):
        # Existing ignored .env files can retain the previous relative data path.
        # Explicit external locations remain operator-controlled and unchanged.
        path = Path(value)
        if not path.is_absolute() and path.parts and path.parts[0] == "data":
            return Path("app") / path
        return path

    @field_validator("database_url", mode="before")
    @classmethod
    def relocated_sqlite_database(cls, value):
        if not isinstance(value, str) or not value.startswith("sqlite"):
            return value
        url = make_url(value)
        if not url.database or url.database == ":memory:" or url.database.startswith("file:"):
            return value
        path = Path(url.database)
        if path.is_absolute() or PureWindowsPath(url.database).is_absolute():
            return value
        if path.parts[0] == "data":
            path = Path("app") / path
        elif path.parent == Path(".") and path.suffix.lower() in {".db", ".sqlite", ".sqlite3"}:
            path = Path("app/data/databases") / path
        else:
            return value
        return url.set(database=path.as_posix()).render_as_string(hide_password=False)


@lru_cache
def get_settings() -> Settings:
    return Settings()
