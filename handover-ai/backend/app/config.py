from typing import Literal
from functools import lru_cache
from pathlib import Path
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / '.env', extra='ignore')
    database_url: str = 'postgresql+psycopg://handover:change-me@127.0.0.1:5432/handover_ai_v2'
    secret_key: str
    data_dir: Path = BACKEND_DIR / 'data'
    chat_provider: Literal['trained', 'ollama'] = 'trained'
    ollama_fallback: bool = False
    trained_base_dir: Path | None = None
    trained_adapter_dir: Path = BACKEND_DIR.parents[1] / 'fine_tuning' / 'trained' / 'adapter'
    ollama_base_url: str = 'http://127.0.0.1:11434'
    ollama_model: str = 'qwen2.5:3b'
    embedding_model: str = 'BAAI/bge-small-en-v1.5'
    whisper_model: str = 'base'
    cors_origins: str = 'http://127.0.0.1:5173,http://localhost:5173,http://127.0.0.1:8000,http://localhost:8000'
    token_minutes: int = 480

    @field_validator('secret_key')
    @classmethod
    def secure_secret(cls, v: str) -> str:
        if len(v) < 32 or 'change-me' in v.lower() or 'your_secret' in v.lower() or 'replace_with' in v.lower():
            raise ValueError('SECRET_KEY must be a random string of at least 32 characters. Run setup first.')
        return v

    @field_validator('data_dir', 'trained_base_dir', 'trained_adapter_dir')
    @classmethod
    def absolute_data(cls, v: Path | None) -> Path | None:
        if v is None:
            return None
        return (BACKEND_DIR / v).resolve() if not v.is_absolute() else v.resolve()


@lru_cache
def get_settings() -> Settings:
    return Settings()
