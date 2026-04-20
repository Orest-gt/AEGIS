"""
AEGIS Backend — VideoPipe (Local)
==================================
Wrapper for VideoPipe video analysis framework.
Supports object detection, action recognition, and video structuring.
"""

import logging
import subprocess
from typing import List, Dict, Optional
from pathlib import Path

from core.utils.retry import retry

logger = logging.getLogger("aegis.core.backends.videopipe")


class VideoPipeBackend:
    """Wrapper for VideoPipe video analysis."""

    def __init__(
        self,
        videopipe_path: Optional[str] = None,
        config_path: Optional[str] = None,
    ):
        """
        Initialize VideoPipe backend.
        
        Args:
            videopipe_path: Path to VideoPipe executable or script
            config_path: Path to VideoPipe configuration file
        """
        self.videopipe_path = videopipe_path or "videopipe"
        self.config_path = config_path
        self._verify_installation()

    def _verify_installation(self) -> None:
        """Verify VideoPipe is installed and accessible."""
        try:
            result = subprocess.run(
                [self.videopipe_path, "--version"],
                capture_output=True,
                timeout=5,
            )
            if result.returncode != 0:
                logger.warning(
                    "VideoPipe not found at %s. Install from: https://github.com/sherlockchou86/VideoPipe",
                    self.videopipe_path,
                )
        except (subprocess.TimeoutExpired, FileNotFoundError):
            logger.warning(
                "VideoPipe not found at %s. Install from: https://github.com/sherlockchou86/VideoPipe",
                self.videopipe_path,
            )

    @retry(max_attempts=3, delay=1.0, backoff=2.0, exceptions=(subprocess.TimeoutExpired, FileNotFoundError, subprocess.SubprocessError))
    def analyze_video(
        self,
        video_path: str,
        output_dir: str,
        tasks: List[str] = None,
        frame_interval: int = 1,
    ) -> Dict:
        """
        Analyze video file using VideoPipe.
        
        Args:
            video_path: Path to video file
            output_dir: Directory for output results
            tasks: List of analysis tasks (object_detection, action_recognition, etc.)
            frame_interval: Process every Nth frame
            
        Returns:
            Dictionary with analysis results
        """
        video_file = Path(video_path)
        if not video_file.exists():
            raise FileNotFoundError(f"Video file not found: {video_path}")

        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)

        tasks = tasks or ["object_detection", "scene_classification"]

        cmd = [
            self.videopipe_path,
            "-i", str(video_file),
            "-o", str(output_path),
            "-f", str(frame_interval),
        ]

        for task in tasks:
            cmd.extend(["-t", task])

        if self.config_path:
            cmd.extend(["-c", self.config_path])

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=600,  # 10 minutes
            )

            if result.returncode != 0:
                logger.error("VideoPipe error: %s", result.stderr)
                return {
                    "success": False,
                    "error": result.stderr,
                    "output": output_dir,
                }

            # Parse output files
            results = self._parse_output(output_path, tasks)

            return {
                "success": True,
                "output": output_dir,
                "results": results,
            }

        except subprocess.TimeoutExpired:
            logger.error("VideoPipe analysis timed out")
            return {
                "success": False,
                "error": "Analysis timed out",
                "output": output_dir,
            }
        except Exception as e:
            logger.error("VideoPipe error: %s", e)
            return {
                "success": False,
                "error": str(e),
                "output": output_dir,
            }

    def _parse_output(self, output_dir: Path, tasks: List[str]) -> Dict:
        """Parse VideoPipe output files."""
        results = {}

        for task in tasks:
            task_file = output_dir / f"{task}.json"
            if task_file.exists():
                import json
                with open(task_file, "r") as f:
                    results[task] = json.load(f)
            else:
                results[task] = []

        return results

    @retry(max_attempts=3, delay=1.0, backoff=2.0, exceptions=(subprocess.TimeoutExpired, FileNotFoundError, subprocess.SubprocessError))
    def extract_frames(
        self,
        video_path: str,
        output_dir: str,
        frame_interval: int = 1,
        max_frames: int = 100,
    ) -> List[str]:
        """
        Extract frames from video for analysis.
        
        Args:
            video_path: Path to video file
            output_dir: Directory for extracted frames
            frame_interval: Extract every Nth frame
            max_frames: Maximum number of frames to extract
            
        Returns:
            List of extracted frame paths
        """
        video_file = Path(video_path)
        if not video_file.exists():
            raise FileNotFoundError(f"Video file not found: {video_path}")

        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)

        # Use FFmpeg for frame extraction (more reliable)
        cmd = [
            "ffmpeg",
            "-i", str(video_file),
            "-vf", f"select='not(mod(n\\,{frame_interval}))'",
            "-vsync", "0",
            "-frames:v", str(max_frames),
            str(output_path / "frame_%04d.jpg"),
        ]

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=300,
            )

            if result.returncode != 0:
                logger.error("FFmpeg error: %s", result.stderr)
                return []

            # Return list of extracted frames
            frames = sorted(output_path.glob("frame_*.jpg"))
            return [str(f) for f in frames]

        except subprocess.TimeoutExpired:
            logger.error("Frame extraction timed out")
            return []
        except FileNotFoundError:
            logger.warning("FFmpeg not found, using fallback method")
            return self._extract_frames_fallback(video_path, output_dir, frame_interval, max_frames)
        except Exception as e:
            logger.error("Frame extraction error: %s", e)
            return []

    def _extract_frames_fallback(
        self,
        video_path: str,
        output_dir: str,
        frame_interval: int,
        max_frames: int,
    ) -> List[str]:
        """Fallback frame extraction using OpenCV."""
        try:
            import cv2

            cap = cv2.VideoCapture(video_path)
            frame_count = 0
            extracted_count = 0

            output_path = Path(output_dir)
            output_path.mkdir(parents=True, exist_ok=True)

            frames = []

            while True:
                ret, frame = cap.read()
                if not ret or extracted_count >= max_frames:
                    break

                if frame_count % frame_interval == 0:
                    frame_path = output_path / f"frame_{extracted_count:04d}.jpg"
                    cv2.imwrite(str(frame_path), frame)
                    frames.append(str(frame_path))
                    extracted_count += 1

                frame_count += 1

            cap.release()
            return frames

        except ImportError:
            logger.error("OpenCV not installed for fallback extraction")
            return []
        except Exception as e:
            logger.error("Fallback extraction error: %s", e)
            return []
