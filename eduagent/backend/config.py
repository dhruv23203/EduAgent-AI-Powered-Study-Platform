"""Application settings, read from environment variables or a local .env file."""

from functools import lru_cache
from typing import Self

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_SECRET = "dev-only-secret-do-not-use-in-production"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    environment: str = "development"
    vercel: bool = False  # Vercel sets VERCEL=1
    vercel_project_production_url: str = ""
    app_url: str = "http://localhost:3000"

    database_url: str = "sqlite:///./eduagent.db"
    redis_url: str = ""
    auth_secret: str = DEV_SECRET
    session_days: int = 30

    google_client_id: str = ""
    resend_api_key: str = ""
    email_from: str = "EduAgent <onboarding@resend.dev>"
    support_email: str = ""

    groq_api_key: str = ""
    groq_api_keys: str = ""  # optional comma-separated list, tried in order
    groq_base_url: str = "https://api.groq.com/openai/v1"
    groq_model: str = "openai/gpt-oss-120b"
    groq_check_model: str = "openai/gpt-oss-20b"
    groq_vision_model: str = "qwen/qwen3.8-27b"
    ai_daily_request_budget: int = 200  # whole app, all models
    ai_user_daily_limit: int = 30  # one learner
    quiz_double_check: bool = True

    max_upload_mb: int = 10
    default_timezone: str = "Asia/Kolkata"
    static_dir: str = ""
    client_ip_header: str = ""  # set only when the host overwrites this header, e.g. cf-connecting-ip

    @model_validator(mode="after")
    def _fit_vercel(self) -> Self:
        """Vercel's own values replace settings nobody chose, so a deploy there needs only secrets."""
        if self.vercel:
            self.environment = "production"
            self.max_upload_mb = min(self.max_upload_mb, 4)
            if "app_url" not in self.model_fields_set and self.vercel_project_production_url:
                self.app_url = f"https://{self.vercel_project_production_url}"
            if "client_ip_header" not in self.model_fields_set:
                self.client_ip_header = "x-vercel-forwarded-for"
        return self

    @property
    def max_request_mb(self) -> int:
        """All files in one request. Vercel refuses anything above 4.5 MB before it reaches this app."""
        return 4 if self.vercel else self.max_upload_mb * 3

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def ai_keys(self) -> list[str]:
        keys = [key.strip() for key in f"{self.groq_api_keys},{self.groq_api_key}".split(",")]
        return list(dict.fromkeys(key for key in keys if key and not key.startswith("your_")))

    @property
    def sqlalchemy_url(self) -> str:
        """Hosts hand out postgres:// URLs; SQLAlchemy needs the driver named."""
        for prefix in ("postgres://", "postgresql://"):
            if self.database_url.startswith(prefix):
                return "postgresql+psycopg://" + self.database_url[len(prefix):]
        return self.database_url

    def check_production(self) -> None:
        """Refuse to start a public server with development defaults."""
        if not self.is_production:
            return
        problems = []
        if self.auth_secret == DEV_SECRET or len(self.auth_secret) < 32:
            problems.append("AUTH_SECRET must be a random value of at least 32 characters")
        if not self.sqlalchemy_url.startswith("postgresql"):
            problems.append("DATABASE_URL must point to Postgres")
        if not self.redis_url:
            problems.append("REDIS_URL must be set")
        if problems:
            raise RuntimeError("Unsafe production configuration: " + "; ".join(problems))


@lru_cache
def get_settings() -> Settings:
    return Settings()
