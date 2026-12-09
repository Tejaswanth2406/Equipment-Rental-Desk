from functools import lru_cache
from urllib.parse import urlsplit

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Equipment Rental Desk API"
    environment: str = "production"
    log_level: str = "INFO"
    database_url: str
    cors_origins: list[str] = Field(default_factory=list)

    @field_validator("database_url", mode="before")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        """Normalize PostgreSQL URLs to use the psycopg 3 driver."""
        if not isinstance(value, str):
            return value

        if value.startswith("postgres://"):
            return value.replace(
                "postgres://",
                "postgresql+psycopg://",
                1,
            )

        if value.startswith("postgresql://"):
            return value.replace(
                "postgresql://",
                "postgresql+psycopg://",
                1,
            )

        return value

    @field_validator("cors_origins")
    @classmethod
    def validate_cors_origins(cls, origins: list[str]) -> list[str]:
        """Accept only explicit HTTP(S) origins without paths."""
        for origin in origins:
            parsed = urlsplit(origin)

            if (
                origin == "*"
                or origin != origin.strip()
                or parsed.scheme not in {"http", "https"}
                or not parsed.netloc
                or parsed.path
                or parsed.query
                or parsed.fragment
                or parsed.username is not None
                or parsed.password is not None
            ):
                raise ValueError("CORS origins must be explicit HTTP(S) origins without paths")

        return origins


@lru_cache
def get_settings() -> Settings:
    """Return the cached application settings."""
    return Settings()
