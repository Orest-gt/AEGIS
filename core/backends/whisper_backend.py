"""
AEGIS Backend — Whisper.cpp (Local)
====================================
Wrapper for Whisper.cpp audio transcription.
Supports multiple model sizes and quantization.
"""

import logging
import subprocess
from typing import Optional, Dict
from pathlib import Path

from core.utils.retry import retry

logger = logging.getLogger("aegis.core.backends.whisper")


class WhisperBackend:
    """Wrapper for Whisper.cpp audio transcription."""

    def __init__(
        self,
        whisper_cpp_path: Optional[str] = None,
        model_path: Optional[str] = None,
        model_size: str = "large-v3",
    ):
        """
        Initialize Whisper backend.
        
        Args:
            whisper_cpp_path: Path to whisper.cpp executable
            model_path: Path to model files directory
            model_size: Model size (tiny, base, small, medium, large-v3)
        """
        self.whisper_cpp_path = whisper_cpp_path or "whisper"
        self.model_path = model_path or "."
        self.model_size = model_size
        self._verify_installation()

    def _verify_installation(self) -> None:
        """Verify whisper.cpp is installed and accessible."""
        try:
            result = subprocess.run(
                [self.whisper_cpp_path, "--help"],
                capture_output=True,
                timeout=5,
            )
            if result.returncode != 0:
                logger.warning(
                    "whisper.cpp not found at %s. Install from: https://github.com/ggml-org/whisper.cpp",
                    self.whisper_cpp_path,
                )
        except (subprocess.TimeoutExpired, FileNotFoundError):
            logger.warning(
                "whisper.cpp not found at %s. Install from: https://github.com/ggml-org/whisper.cpp",
                self.whisper_cpp_path,
            )

    @retry(max_attempts=3, delay=1.0, backoff=2.0, exceptions=(subprocess.TimeoutExpired, FileNotFoundError, subprocess.SubprocessError))
    def transcribe(
        self,
        audio_path: str,
        language: Optional[str] = None,
        output_format: str = "json",
        threads: int = 4,
    ) -> Dict:
        """
        Transcribe audio file using Whisper.cpp.
        
        Args:
            audio_path: Path to audio file (WAV, MP3, FLAC, etc.)
            language: Language code (e.g., "en", "el", "auto")
            output_format: Output format (json, txt, srt, vtt)
            threads: Number of threads to use
            
        Returns:
            Dictionary with transcription results
        """
        audio_file = Path(audio_path)
        if not audio_file.exists():
            raise FileNotFoundError(f"Audio file not found: {audio_path}")

        cmd = [
            self.whisper_cpp_path,
            "-m", f"{self.model_path}/ggml-{self.model_size}.bin",
            "-f", str(audio_file),
            "-of", str(audio_file.with_suffix("")),
            "-ot", output_format,
            "-t", str(threads),
        ]

        if language and language != "auto":
            cmd.extend(["-l", language])
        else:
            cmd.append("-ml")  # Auto-detect language

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=300,  # 5 minutes
            )

            if result.returncode != 0:
                logger.error("Whisper.cpp error: %s", result.stderr)
                return {
                    "success": False,
                    "error": result.stderr,
                    "text": "",
                }

            # Parse output based on format
            if output_format == "json":
                import json
                json_path = audio_file.with_suffix(".json")
                if json_path.exists():
                    with open(json_path, "r") as f:
                        data = json.load(f)
                    return {
                        "success": True,
                        "text": data.get("text", ""),
                        "segments": data.get("segments", []),
                        "language": data.get("language", "unknown"),
                    }
            else:
                txt_path = audio_file.with_suffix(".txt")
                if txt_path.exists():
                    with open(txt_path, "r") as f:
                        text = f.read()
                    return {
                        "success": True,
                        "text": text,
                        "language": language or "unknown",
                    }

            return {
                "success": True,
                "text": result.stdout,
                "language": language or "unknown",
            }

        except subprocess.TimeoutExpired:
            logger.error("Whisper.cpp transcription timed out")
            return {
                "success": False,
                "error": "Transcription timed out",
                "text": "",
            }
        except Exception as e:
            logger.error("Whisper.cpp error: %s", e)
            return {
                "success": False,
                "error": str(e),
                "text": "",
            }

    @retry(max_attempts=3, delay=1.0, backoff=2.0, exceptions=(subprocess.TimeoutExpired, FileNotFoundError, subprocess.SubprocessError))
    def transcribe_with_timestamps(
        self,
        audio_path: str,
        language: Optional[str] = None,
        threads: int = 4,
    ) -> Dict:
        """
        Transcribe audio with detailed timestamps.
        
        Args:
            audio_path: Path to audio file
            language: Language code
            threads: Number of threads
            
        Returns:
            Dictionary with segments containing timestamps
        """
        audio_file = Path(audio_path)
        if not audio_file.exists():
            raise FileNotFoundError(f"Audio file not found: {audio_path}")

        cmd = [
            self.whisper_cpp_path,
            "-m", f"{self.model_path}/ggml-{self.model_size}.bin",
            "-f", str(audio_file),
            "-of", str(audio_file.with_suffix("")),
            "-ot", "json",
            "-t", str(threads),
            "-ts",  # Enable timestamps
        ]

        if language and language != "auto":
            cmd.extend(["-l", language])
        else:
            cmd.append("-ml")

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=300,
            )

            if result.returncode != 0:
                return {
                    "success": False,
                    "error": result.stderr,
                    "segments": [],
                }

            import json
            json_path = audio_file.with_suffix(".json")
            if json_path.exists():
                with open(json_path, "r") as f:
                    data = json.load(f)
                return {
                    "success": True,
                    "segments": data.get("segments", []),
                    "language": data.get("language", "unknown"),
                }

            return {
                "success": True,
                "segments": [],
                "language": language or "unknown",
            }

        except Exception as e:
            logger.error("Whisper.cpp timestamp error: %s", e)
            return {
                "success": False,
                "error": str(e),
                "segments": [],
            }
