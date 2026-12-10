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
    raw_data_dir: Path = Path("app/backend/data/raw")
    report_data_dir: Path = Path("app/backend/data/reports")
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
        for previous in (Path("app/data"), Path("data")):
            if path.is_relative_to(previous):
                return Path("app/backend/data") / path.relative_to(previous)
        return path

    @field_validator(
        "predictions_file", "scenario_model_file", "scenario_snapshot_file", "scenario_bundle_file",
        "scenario_evidence_file", "scenario_runs_dir", "scenario_text_model_file", "scenario_text_corpus_file",
        mode="before",
    )
    @classmethod
    def relocated_optional_files(cls, value):
        if not isinstance(value, str) or not value:
            return value
        path = Path(value)
        for previous in (Path("app/ml/artifacts"), Path("ml/artifacts")):
            if path.is_relative_to(previous):
                return (Path("app/backend/ml/artifacts") / path.relative_to(previous)).as_posix()
        previous_deploy = Path("app/deploy")
        if path.is_relative_to(previous_deploy):
            return (Path("app/backend/deploy") / path.relative_to(previous_deploy)).as_posix()
        relocated = cls.relocated_local_data(value)
        return relocated.as_posix() if relocated != path else value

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
        if path.parent == Path(".") and path.suffix.lower() in {".db", ".sqlite", ".sqlite3"}:
            path = Path("app/backend/data/databases") / path
        else:
            path = cls.relocated_local_data(path)
        return url.set(database=path.as_posix()).render_as_string(hide_password=False)


@lru_cache
def get_settings() -> Settings:
    return Settings()
