"""
Backend Configuration
====================
Configuration for external backends (Ollama, Whisper, VideoPipe).

Following principles: Simple > Stable > Remember everything
"""

from pathlib import Path
from typing import Optional
import os


class BackendConfig:
    """Configuration for external backends."""
    
    # Ollama configuration
    OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    OLLAMA_TIMEOUT: float = float(os.getenv("OLLAMA_TIMEOUT", "300.0"))
    
    # Whisper.cpp configuration
    WHISPER_CPP_PATH: str = os.getenv("WHISPER_CPP_PATH", "whisper")
    WHISPER_MODEL_PATH: str = os.getenv("WHISPER_MODEL_PATH", ".")
    WHISPER_MODEL_SIZE: str = os.getenv("WHISPER_MODEL_SIZE", "large-v3")
    
    # VideoPipe configuration
    VIDEOPIPE_PATH: str = os.getenv("VIDEOPIPE_PATH", "videopipe")
    VIDEOPIPE_CONFIG_PATH: Optional[str] = os.getenv("VIDEOPIPE_CONFIG_PATH")
    
    # Sentence Transformers configuration
    SENTENCE_TRANSFORMERS_MODEL: str = os.getenv(
        "SENTENCE_TRANSFORMERS_MODEL",
        "sentence-transformers/all-MiniLM-L6-v2"
    )
    SENTENCE_TRANSFORMERS_DEVICE: str = os.getenv("SENTENCE_TRANSFORMERS_DEVICE", "cpu")
    
    @classmethod
    def check_ollama_available(cls) -> bool:
        """Check if Ollama backend is available."""
        try:
            import httpx
            response = httpx.get(f"{cls.OLLAMA_BASE_URL}/api/tags", timeout=5.0)
            return response.status_code == 200
        except Exception:
            return False
    
    @classmethod
    def check_whisper_available(cls) -> bool:
        """Check if Whisper.cpp backend is available."""
        try:
            import subprocess
            result = subprocess.run(
                [cls.WHISPER_CPP_PATH, "--help"],
                capture_output=True,
                timeout=5,
            )
            return result.returncode == 0
        except Exception:
            return False
    
    @classmethod
    def check_videopipe_available(cls) -> bool:
        """Check if VideoPipe backend is available."""
        try:
            import subprocess
            result = subprocess.run(
                [cls.VIDEOPIPE_PATH, "--version"],
                capture_output=True,
                timeout=5,
            )
            return result.returncode == 0
        except Exception:
            return False
    
    @classmethod
    def check_sentence_transformers_available(cls) -> bool:
        """Check if Sentence Transformers backend is available."""
        try:
            from sentence_transformers import SentenceTransformer
            return True
        except ImportError:
            return False
    
    @classmethod
    def get_backend_status(cls) -> dict:
        """Get status of all backends."""
        return {
            "ollama": {
                "available": cls.check_ollama_available(),
                "url": cls.OLLAMA_BASE_URL,
            },
            "whisper": {
                "available": cls.check_whisper_available(),
                "path": cls.WHISPER_CPP_PATH,
            },
            "videopipe": {
                "available": cls.check_videopipe_available(),
                "path": cls.VIDEOPIPE_PATH,
            },
            "sentence_transformers": {
                "available": cls.check_sentence_transformers_available(),
                "model": cls.SENTENCE_TRANSFORMERS_MODEL,
            },
        }
