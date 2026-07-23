from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    # Database
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/order_supervisor"

    # Temporal
    temporal_host: str = "localhost:7233"
    temporal_namespace: str = "default"
    temporal_task_queue: str = "order-supervisor"

    # LLM
    llm_base_url: str = "http://localhost:20128/v1"
    llm_api_key: str = ""
    llm_model: str = "gpt-4"
    llm_request_timeout: int = 45  # per-request timeout (s) so we can fail over

    # Fallback LLM — tried in order when the primary call fails or times out
    fallback_llm_base_url: str = ""
    fallback_llm_api_key: str = ""
    fallback_llm_models: str = ""  # comma-separated model names

    # App
    app_env: str = "development"

    @property
    def fallback_llm_model_list(self) -> list[str]:
        return [m.strip() for m in self.fallback_llm_models.split(",") if m.strip()]

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


@lru_cache
def get_settings() -> Settings:
    return Settings()
