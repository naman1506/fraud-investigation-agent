from pathlib import Path
from typing import Literal

from pydantic import AnyHttpUrl, Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file="backend/.env", extra="ignore", hide_input_in_errors=True
    )
    database_url: str = "sqlite:///artifacts/fraud.db"
    google_api_key: SecretStr = SecretStr("")
    gemini_model: str = Field(default="gemini-2.5-flash", min_length=1)
    llm_provider: Literal["fake", "gemini"] = "fake"
    embedding_model: str = Field(default="sentence-transformers/all-MiniLM-L6-v2", min_length=1)
    model_path: Path = Path("artifacts/model.joblib")
    faiss_index_path: Path = Path("artifacts/index")
    max_tool_calls: int = Field(6, ge=1, le=6)
    max_llm_retries: int = Field(2, ge=0, le=4)
    cors_origins: str = "http://localhost:5173,http://localhost:8080"
    app_env: str = "development"
    log_level: Literal["INFO", "WARNING", "ERROR", "DEBUG"] = "INFO"
    input_per_million: float = Field(0.30, ge=0)
    output_per_million: float = Field(2.50, ge=0)
    tool_timeout: float = Field(20, gt=0)
    llm_timeout: float = Field(30, gt=0)
    rate_limit: int = Field(60, ge=1)
    session_hours: int = Field(8, ge=1, le=24)
    idle_minutes: int = Field(30, ge=1, le=240)
    secure_cookies: bool = False
    investigation_workers: int = Field(2, ge=0, le=16)
    lease_seconds: int = Field(90, ge=15, le=900)
    max_job_attempts: int = Field(3, ge=1, le=8)

    @model_validator(mode="after")
    def validate_runtime(self):
        if self.llm_provider == "gemini" and not self.google_api_key.get_secret_value().strip():
            raise ValueError("GOOGLE_API_KEY required in gemini mode")
        if self.database_url.startswith(("postgres://", "postgresql://")):
            self.database_url = "postgresql+psycopg://" + self.database_url.split("://", 1)[1]
        url = make_url(self.database_url)
        if url.drivername not in ("sqlite", "postgresql+psycopg") or not url.database:
            raise ValueError("Use file SQLite or PostgreSQL with psycopg")
        if self.app_env.lower() in ("prod", "production"):
            self.secure_cookies = True
            if any(not value.startswith("https://") for value in self.cors_origins.split(",")):
                raise ValueError("Production requires HTTPS browser origins")
        for origin in self.cors_origins.split(","):
            if AnyHttpUrl(origin).host == "*" or str(AnyHttpUrl(origin)).rstrip("/") != origin:
                raise ValueError(
                    "Specify exact comma-separated CORS origins without trailing slash"
                )
        if url.drivername == "sqlite":
            Path(url.database).parent.mkdir(parents=True, exist_ok=True)
        return self


settings = Settings()
