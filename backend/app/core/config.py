from pydantic_settings import BaseSettings
from functools import lru_cache
import os


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # API Configuration
    gemini_api_key: str

    # File Upload Configuration
    upload_dir: str = "./uploads"
    max_file_size: int = 10 * 1024 * 1024  # 10MB in bytes
    allowed_extensions: list = [".pdf"]

    # Session Configuration
    session_timeout: int = 1800  # 30 minutes in seconds

    # CORS Configuration
    cors_origins: list = ["http://localhost:3000", "http://localhost:5173"]

    # Gemini Configuration
    gemini_model: str = "gemini-2.0-flash"  # Updated to stable model
    gemini_temperature: float = 0.7
    gemini_max_tokens: int = 150  # Reduced from 1024 - questions are short


    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
