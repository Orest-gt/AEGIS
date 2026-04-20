"""
AEGIS Core Settings
=====================
Loads environment variables from a local `.env` file.
Supports dual LLM backends (Ollama local, Groq API).
"""

from pydantic_settings import BaseSettings, SettingsConfigDict
from pathlib import Path

class AegisSettings(BaseSettings):
    # --- LLM Backend Selection ---
    LLM_BACKEND: str = "local"  # "local" (Ollama) or "api" (Groq)

    # Ollama (Local)
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_DEFAULT_MODEL: str = "llama3"
    OLLAMA_VISION_MODEL: str = "llava"

    # Groq (API)
    GROQ_API_KEY: str = ""
    GROQ_BASE_URL: str = "https://api.groq.com/openai/v1"

    # D4 Knowledge Graph (Neo4j)
    NEO4J_URI: str = "bolt://localhost:7687"
    NEO4J_USER: str = "neo4j"
    NEO4J_PASSWORD: str = "local"

    # D7 Communications (Local SMTP)
    SMTP_HOST: str = "localhost"
    SMTP_PORT: int = 1025     # e.g., MailHog or similar
    SMTP_SECURE: bool = False

    # Security
    DIRECTOR_TOKEN: str = "local_dev_token"
    
    # Dev / Mocking
    AEGIS_DEV_MOCK: bool = False
    MOCK_D1: bool = False
    MOCK_D3: bool = False

    # API Exposure (CLI sets this to False by default)
    AEGIS_EXPOSE_API: bool = False
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

# Singleton instance
settings = AegisSettings()
