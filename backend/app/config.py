from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import field_validator
from typing import List, Optional


class Settings(BaseSettings):
    app_name: str = "DrawMark AI"
    debug: bool = False
    database_url: str = "sqlite+aiosqlite:///./drawmark.db"
    secret_key: str  # no default — required env var
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    openai_api_key: Optional[str] = None
    openai_model: str = "gpt-4.1-mini-2025-04-14"
    allowed_origins: List[str] = [
        "http://localhost:5033",
        "http://127.0.0.1:5033",
        "http://localhost:5173",
        "http://localhost:3000",
    ]
    rate_limit_per_minute: int = 60

    # Whisper Large v3 via DeepInfra (matches portfolio PDF spec)
    deepinfra_api_key: Optional[str] = None
    deepinfra_base_url: str = "https://api.deepinfra.com/v1/openai"
    whisper_model: str = "openai/whisper-large-v3"
    mock_whisper: bool = False

    # Azure Document Intelligence (for OCR of scanned drawings)
    azure_di_endpoint: Optional[str] = None
    azure_di_key: Optional[str] = None

    @field_validator("secret_key")
    @classmethod
    def validate_secret_key(cls, v: str) -> str:
        weak = {"drawmark-secret-key-change-in-production-2024", "secret", ""}
        if v.lower() in weak or len(v) < 32:
            raise ValueError("secret_key must be at least 32 chars")
        return v

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


settings = Settings()
