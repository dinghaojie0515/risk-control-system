"""应用配置：从环境变量 / .env 读取。"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # 数据库（验收以 Postgres 为准）
    database_url: str = "postgresql+psycopg2://risk:password@127.0.0.1:5432/risk_control"

    # LLM（灰区必选；OpenAI 兼容）
    llm_api_base: str = ""
    llm_api_key: str = ""
    llm_model: str = "qwen-plus"
    llm_timeout_ms: int = 30000
    llm_confidence_t: float = 0.6

    app_host: str = "127.0.0.1"
    app_port: int = 8000

    @property
    def sqlalchemy_database_url(self) -> str:
        url = self.database_url.strip()
        if url.startswith("DATABASE_URL="):
            url = url.split("=", 1)[1].strip()
        if url.startswith("postgresql://"):
            return url.replace("postgresql://", "postgresql+psycopg2://", 1)
        if url.startswith("postgres://"):
            return url.replace("postgres://", "postgresql+psycopg2://", 1)
        return url

    @property
    def llm_configured(self) -> bool:
        return bool(self.llm_api_base and self.llm_api_key and self.llm_model)


@lru_cache
def get_settings() -> Settings:
    return Settings()
