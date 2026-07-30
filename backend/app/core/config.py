"""
Application configuration loaded from environment variables.
All secrets/URLs come from the environment — never hard-coded.
"""
from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # App
    APP_NAME: str = "RIT Connectors API"
    ENVIRONMENT: str = Field(default="development")
    DEBUG: bool = Field(default=True)

    # Database
    DATABASE_URL: str = Field(
        default="postgresql+psycopg2://postgres:postgres@localhost:5432/rit_connectors"
    )

    # JWT
    JWT_SECRET: str = Field(default="change-me-in-env")
    JWT_ALGORITHM: str = Field(default="HS256")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=60 * 12)  # 12 hours — admin sessions run long during events

    # Gemini
    GEMINI_API_KEY: str = Field(default="")
    GEMINI_MODEL: str = Field(default="gemini-flash-latest")

    # URLs
    FRONTEND_URL: str = Field(default="http://localhost:5173")
    BACKEND_URL: str = Field(default="http://localhost:8000")
    # Comma-separated extra CORS origins (e.g. a Vercel preview URL alongside
    # the production domain). FRONTEND_URL is always allowed regardless, so
    # single-origin setups (the default) don't need to set this at all.
    CORS_ORIGINS: str = Field(default="")

    # Uploads
    MAX_UPLOAD_SIZE_MB: int = Field(default=15)

    @property
    def cors_allow_origins(self) -> list[str]:
        extra = [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]
        origins = [self.FRONTEND_URL, *extra]
        # De-duplicate while preserving order (a trailing slash mismatch is a
        # common copy-paste mistake, but exact-match is what CORS checks).
        seen = set()
        deduped = []
        for origin in origins:
            if origin not in seen:
                seen.add(origin)
                deduped.append(origin)
        return deduped


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
