from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Hardware Tracker"
    # Local dev defaults to a file-backed SQLite DB. In CI / production set:
    #   DATABASE_URL=sqlite+libsql://<db-name>-<org>.turso.io?authToken=<token>
    database_url: str = "sqlite:///./data/hardware_tracker.db"

    # Scraper tuning (used by the GitHub Actions runner as well)
    scrape_user_agent: str = (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/126.0 Safari/537.36"
    )
    scrape_timeout_seconds: float = 20.0
    scrape_max_concurrency: int = 8

    # Only roles scoring at or above this threshold are surfaced.
    min_role_score: float = 0.5

    daily_question_timezone: str = "America/Los_Angeles"


@lru_cache
def get_settings() -> Settings:
    return Settings()
