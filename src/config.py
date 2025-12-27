"""
E-S Framework: Configuration Management

Centralized configuration handling with environment variables.
"""

import os
from pathlib import Path
from typing import Optional
from pydantic import Field
from pydantic_settings import BaseSettings
from dotenv import load_dotenv


# Load .env file
load_dotenv()


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    # API Keys
    gemini_api_key: Optional[str] = Field(default=None, alias="GEMINI_API_KEY")
    semantic_scholar_api_key: Optional[str] = Field(default=None, alias="SEMANTIC_SCHOLAR_API_KEY")
    consensus_api_key: Optional[str] = Field(default=None, alias="CONSENSUS_API_KEY")
    
    # Flask settings
    flask_env: str = Field(default="development", alias="FLASK_ENV")
    flask_debug: bool = Field(default=True, alias="FLASK_DEBUG")
    secret_key: str = Field(default="change-this-in-production", alias="SECRET_KEY")
    
    # RAG settings
    embedding_model: str = Field(default="all-MiniLM-L6-v2", alias="EMBEDDING_MODEL")
    vector_db_path: str = Field(default="./data/vectors", alias="VECTOR_DB_PATH")
    
    # Audit settings
    confidence_threshold: float = Field(default=0.80, alias="CONFIDENCE_THRESHOLD")
    max_iterations: int = Field(default=5, alias="MAX_ITERATIONS")
    default_horizon_days: int = Field(default=365, alias="DEFAULT_HORIZON_DAYS")
    
    # Database
    database_url: str = Field(default="sqlite:///./data/es_framework.db", alias="DATABASE_URL")
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"
    
    def validate_required_keys(self) -> list[str]:
        """Check which required API keys are missing."""
        missing = []
        if not self.gemini_api_key:
            missing.append("GEMINI_API_KEY")
        return missing
    
    @property
    def has_gemini(self) -> bool:
        return bool(self.gemini_api_key)
    
    @property
    def has_semantic_scholar(self) -> bool:
        return bool(self.semantic_scholar_api_key)
    
    @property
    def has_consensus(self) -> bool:
        return bool(self.consensus_api_key)


# Global settings instance
settings = Settings()


def get_settings() -> Settings:
    """Get the application settings."""
    return settings
