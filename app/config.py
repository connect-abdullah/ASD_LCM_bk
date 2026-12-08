from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_name: str = Field(default="ASD-LCM API")
    version: str = Field(default="0.1.0")
    description: str = Field(default="ASD-LCM backend")
    debug: bool = Field(default=True)
    environment: str = Field(default="development")

    # API
    api_v1_str: str = Field(default="/api/v1")

    # Database -- set in .env (Supabase or PostgreSQL credentials; see .env.example)
    DATABASE_URL: str = Field(default="postgresql://postgres:postgres@localhost:5432/asd_lcm")

    # Supabase (optional; used by clients that talk to Supabase APIs)
    SUPABASE_URL: str | None = Field(default=None)
    SUPABASE_KEY: str | None = Field(default=None)
    SUPABASE_PUBLISHABLE_KEY: str | None = Field(default=None)


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
