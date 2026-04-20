"""
D3 Role Templates
=================
Role templates and handlers for D3 worker agents.

Defines the standard roles for D3 Analysis workers:
- image_analyzer: Analyzes images using local models
- video_analyzer: Analyzes video content using local models
- audio_analyzer: Analyzes audio content using local models
- text_analyzer: Analyzes text content using LLM
"""

import asyncio
import logging
from typing import Any, Dict

from core.a2a_types.messages import TaskAssignment, TaskResult, DirectorateID
from directorates.D3_Analysis.worker_agent import WorkerAgent

logger = logging.getLogger("aegis.directorates.D3_Analysis")

# Singleton backends
_ollama_backend = None
_whisper_backend = None
_videopipe_backend = None


def _get_ollama_backend():
    """Get or create Ollama backend singleton."""
    global _ollama_backend
    if _ollama_backend is None:
        from core.backends.ollama_backend import OllamaBackend
        _ollama_backend = OllamaBackend()
    return _ollama_backend


def _get_whisper_backend():
    """Get or create Whisper backend singleton."""
    global _whisper_backend
    if _whisper_backend is None:
        from core.backends.whisper_backend import WhisperBackend
        _whisper_backend = WhisperBackend()
    return _whisper_backend


def _get_videopipe_backend():
    """Get or create VideoPipe backend singleton."""
    global _videopipe_backend
    if _videopipe_backend is None:
        from core.backends.videopipe_backend import VideoPipeBackend
        _videopipe_backend = VideoPipeBackend()
    return _videopipe_backend


async def image_analyzer_handler(task: TaskAssignment, agent: WorkerAgent) -> TaskResult:
    """
    Handler for the 'image_analyzer' role.
    
    Analyzes images using local models to extract features and insights.
    
    Args:
        task: The task assignment
        agent: The worker agent executing this handler
        
    Returns:
        TaskResult with image analysis
    """
    logger.info(f"Image analyzer agent {agent.agent_id} executing task: {task.task_id}")
    
    try:
        # Handle case where input_data might be a dict or need parsing
        input_data = task.input_data
        if not input_data:
            input_data = {}
        elif not isinstance(input_data, dict):
            if isinstance(input_data, str):
                import json
                try:
                    if input_data.strip():
                        input_data = json.loads(input_data)
                    else:
                        input_data = {}
                except (json.JSONDecodeError, ValueError, TypeError):
                    input_data = {}
            else:
                input_data = {}
        
        images = input_data.get("images", [])
        vision_model = input_data.get("model", "llava")
        
        if not images:
            return TaskResult(
                task_id=task.task_id,
                source=DirectorateID.D3_ANALYSIS,
                success=False,
                output={"error": "No images provided for analysis"},
                confidence=0.0
            )
        
        analyzed_images = []
        total_confidence = 0.0
        ollama = _get_ollama_backend()
        
        for img in images:
            image_path = img.get("path", img.get("url", ""))
            
            try:
                # Use Ollama vision model to analyze image
                messages = [
                    {"role": "system", "content": "You are a CIA-grade intelligence analyst. Analyze images for objects, scenes, and intelligence value. Provide a structured JSON response with 'objects', 'scene', 'threats', and 'confidence' fields."},
                    {"role": "user", "content": "Analyze this image for intelligence value. Identify objects, scene type, any threats, and confidence level."}
                ]
                
                response = await ollama.chat(
                    model=vision_model,
                    messages=messages,
                    images=[image_path],
                    json_format=True
                )
                
                # Parse the structured response
                import json
                try:
                    analysis_data = json.loads(response)
                    confidence = analysis_data.get("confidence", 0.7)
                    features = [
                        analysis_data.get("objects", []),
                        analysis_data.get("scene", ""),
                        analysis_data.get("threats", [])
                    ]
                except json.JSONDecodeError:
                    # Fallback if JSON parsing fails
                    confidence = 0.7
                    features = ["object_detection", "scene_classification", "threat_detection"]
                
                analysis = {
                    "image_url": image_path,
                    "features": features,
                    "description": response,
                    "confidence": confidence
                }
                
            except Exception as e:
                logger.warning(f"Vision model analysis failed for {image_path}: {e}")
                # Fallback to stub if model unavailable
                analysis = {
                    "image_url": image_path,
                    "features": ["object_detection", "scene_classification"],
                    "description": f"Vision model unavailable: {str(e)}",
                    "confidence": 0.5
                }
            
            analyzed_images.append(analysis)
            total_confidence += analysis["confidence"]
        
        avg_confidence = total_confidence / len(analyzed_images) if analyzed_images else 0.0
        
        output = {
            "analyzed_images": analyzed_images,
            "total_images": len(analyzed_images),
            "avg_confidence": avg_confidence
        }
        
        logger.info(f"Image analyzer agent {agent.agent_id} completed | avg_confidence={avg_confidence:.2f}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D3_ANALYSIS,
            success=True,
            output=output,
            confidence=avg_confidence
        )
        
    except Exception as e:
        logger.error(f"Image analyzer handler failed: {e}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D3_ANALYSIS,
            success=False,
            output={"error": str(e)},
            confidence=0.0
        )


def video_analyzer_handler(task: TaskAssignment, agent: WorkerAgent) -> TaskResult:
    """
    Handler for the 'video_analyzer' role.
    
    Analyzes video content using local models to extract motion and insights.
    
    Args:
        task: The task assignment
        agent: The worker agent executing this handler
        
    Returns:
        TaskResult with video analysis
    """
    logger.info(f"Video analyzer agent {agent.agent_id} executing task: {task.task_id}")
    
    try:
        # Handle case where input_data might be a dict or need parsing
        input_data = task.input_data
        if not input_data:
            input_data = {}
        elif not isinstance(input_data, dict):
            if isinstance(input_data, str):
                import json
                try:
                    if input_data.strip():
                        input_data = json.loads(input_data)
                    else:
                        input_data = {}
                except (json.JSONDecodeError, ValueError, TypeError):
                    input_data = {}
            else:
                input_data = {}
        
        videos = input_data.get("videos", [])
        output_dir = input_data.get("output_dir", "state/video_analysis")
        frame_interval = input_data.get("frame_interval", 5)
        
        if not videos:
            return TaskResult(
                task_id=task.task_id,
                source=DirectorateID.D3_ANALYSIS,
                success=False,
                output={"error": "No videos provided for analysis"},
                confidence=0.0
            )
        
        analyzed_videos = []
        total_confidence = 0.0
        videopipe = _get_videopipe_backend()
        
        for vid in videos:
            video_path = vid.get("path", vid.get("url", ""))
            
            try:
                # Use VideoPipe backend for video analysis
                result = videopipe.analyze_video(
                    video_path=video_path,
                    output_dir=output_dir,
                    tasks=["object_detection", "action_recognition", "scene_segmentation"],
                    frame_interval=frame_interval
                )
                
                if result.get("success"):
                    analysis_results = result.get("results", {})
                    
                    # Extract features from results
                    features = []
                    if "object_detection" in analysis_results:
                        features.append("object_detection")
                    if "action_recognition" in analysis_results:
                        features.append("action_recognition")
                    if "scene_segmentation" in analysis_results:
                        features.append("scene_segmentation")
                    
                    # Calculate confidence based on results
                    object_count = len(analysis_results.get("object_detection", []))
                    action_count = len(analysis_results.get("action_recognition", []))
                    confidence = min(0.9, 0.5 + (object_count * 0.05) + (action_count * 0.05))
                    
                    analysis = {
                        "video_url": video_path,
                        "features": features,
                        "output_dir": result.get("output"),
                        "results": analysis_results,
                        "object_count": object_count,
                        "action_count": action_count,
                        "confidence": confidence
                    }
                else:
                    # Fallback if VideoPipe fails
                    error = result.get("error", "Unknown error")
                    logger.warning(f"VideoPipe analysis failed for {video_path}: {error}")
                    analysis = {
                        "video_url": video_path,
                        "features": [],
                        "error": error,
                        "confidence": 0.0
                    }
                    
            except Exception as e:
                logger.warning(f"Video analysis failed for {video_path}: {e}")
                # Fallback to stub if VideoPipe unavailable
                analysis = {
                    "video_url": video_path,
                    "features": ["motion_detection", "object_tracking"],
                    "error": f"VideoPipe unavailable: {str(e)}",
                    "confidence": 0.5
                }
            
            analyzed_videos.append(analysis)
            total_confidence += analysis.get("confidence", 0.0)
        
        avg_confidence = total_confidence / len(analyzed_videos) if analyzed_videos else 0.0
        
        output = {
            "analyzed_videos": analyzed_videos,
            "total_videos": len(analyzed_videos),
            "avg_confidence": avg_confidence
        }
        
        logger.info(f"Video analyzer agent {agent.agent_id} completed | avg_confidence={avg_confidence:.2f}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D3_ANALYSIS,
            success=True,
            output=output,
            confidence=avg_confidence
        )
        
    except Exception as e:
        logger.error(f"Video analyzer handler failed: {e}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D3_ANALYSIS,
            success=False,
            output={"error": str(e)},
            confidence=0.0
        )


def audio_analyzer_handler(task: TaskAssignment, agent: WorkerAgent) -> TaskResult:
    """
    Handler for the 'audio_analyzer' role.
    
    Analyzes audio content using local models to extract speech and sound insights.
    
    Args:
        task: The task assignment
        agent: The worker agent executing this handler
        
    Returns:
        TaskResult with audio analysis
    """
    logger.info(f"Audio analyzer agent {agent.agent_id} executing task: {task.task_id}")
    
    try:
        # Handle case where input_data might be a dict or need parsing
        input_data = task.input_data
        if not input_data:
            input_data = {}
        elif not isinstance(input_data, dict):
            if isinstance(input_data, str):
                import json
                try:
                    if input_data.strip():
                        input_data = json.loads(input_data)
                    else:
                        input_data = {}
                except (json.JSONDecodeError, ValueError, TypeError):
                    input_data = {}
            else:
                input_data = {}
        
        audio_files = input_data.get("audio_files", [])
        language = input_data.get("language", "auto")
        
        if not audio_files:
            return TaskResult(
                task_id=task.task_id,
                source=DirectorateID.D3_ANALYSIS,
                success=False,
                output={"error": "No audio files provided for analysis"},
                confidence=0.0
            )
        
        analyzed_audio = []
        total_confidence = 0.0
        whisper = _get_whisper_backend()
        
        for audio in audio_files:
            audio_path = audio.get("path", audio.get("url", ""))
            
            try:
                # Use Whisper backend for transcription
                result = whisper.transcribe(
                    audio_path=audio_path,
                    language=language,
                    output_format="json"
                )
                
                if result.get("success"):
                    transcription = result.get("text", "")
                    detected_language = result.get("language", "unknown")
                    segments = result.get("segments", [])
                    
                    # Extract features from transcription
                    features = ["speech_recognition"]
                    if len(transcription) > 0:
                        features.append("sound_classification")
                    if segments and len(segments) > 1:
                        features.append("speaker_identification")
                    
                    confidence = 0.85 if transcription else 0.5
                    
                    analysis = {
                        "audio_url": audio_path,
                        "features": features,
                        "transcription": transcription,
                        "language": detected_language,
                        "segments_count": len(segments),
                        "confidence": confidence
                    }
                else:
                    # Fallback if Whisper fails
                    error = result.get("error", "Unknown error")
                    logger.warning(f"Whisper transcription failed for {audio_path}: {error}")
                    analysis = {
                        "audio_url": audio_path,
                        "features": [],
                        "error": error,
                        "confidence": 0.0
                    }
                    
            except Exception as e:
                logger.warning(f"Audio analysis failed for {audio_path}: {e}")
                # Fallback to stub if Whisper unavailable
                analysis = {
                    "audio_url": audio_path,
                    "features": ["speech_recognition", "sound_classification"],
                    "error": f"Whisper unavailable: {str(e)}",
                    "confidence": 0.5
                }
            
            analyzed_audio.append(analysis)
            total_confidence += analysis.get("confidence", 0.0)
        
        avg_confidence = total_confidence / len(analyzed_audio) if analyzed_audio else 0.0
        
        output = {
            "analyzed_audio": analyzed_audio,
            "total_audio_files": len(analyzed_audio),
            "avg_confidence": avg_confidence
        }
        
        logger.info(f"Audio analyzer agent {agent.agent_id} completed | avg_confidence={avg_confidence:.2f}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D3_ANALYSIS,
            success=True,
            output=output,
            confidence=avg_confidence
        )
        
    except Exception as e:
        logger.error(f"Audio analyzer handler failed: {e}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D3_ANALYSIS,
            success=False,
            output={"error": str(e)},
            confidence=0.0
        )


async def text_analyzer_handler(task: TaskAssignment, agent: WorkerAgent) -> TaskResult:
    """
    Handler for the 'text_analyzer' role.
    
    Analyzes text content using LLM to extract insights and synthesize reports.
    
    Args:
        task: The task assignment
        agent: The worker agent executing this handler
        
    Returns:
        TaskResult with text analysis
    """
    logger.info(f"Text analyzer agent {agent.agent_id} executing task: {task.task_id}")
    
    try:
        # Handle case where input_data might be a dict or need parsing
        input_data = task.input_data
        if not input_data:
            input_data = {}
        elif not isinstance(input_data, dict):
            if isinstance(input_data, str):
                import json
                try:
                    if input_data.strip():
                        input_data = json.loads(input_data)
                    else:
                        input_data = {}
                except (json.JSONDecodeError, ValueError, TypeError):
                    input_data = {}
            else:
                input_data = {}
        
        text_data = input_data.get("text", "")
        llm_model = input_data.get("model", "llama3.3")
        
        if not text_data:
            return TaskResult(
                task_id=task.task_id,
                source=DirectorateID.D3_ANALYSIS,
                success=False,
                output={"error": "No text provided for analysis"},
                confidence=0.0
            )
        
        ollama = _get_ollama_backend()
        
        try:
            # Use Ollama LLM for text analysis
            messages = [
                {"role": "system", "content": "You are a CIA-grade intelligence analyst. Analyze text for intelligence value. Provide a structured JSON response with 'summary', 'key_points', 'entities', 'threats', and 'confidence' fields."},
                {"role": "user", "content": f"Analyze this text for intelligence value:\n\n{text_data}"}
            ]
            
            response = await ollama.chat(
                model=llm_model,
                messages=messages,
                json_format=True
            )
            
            # Parse the structured response
            import json
            try:
                analysis_data = json.loads(response)
                analysis = {
                    "text_length": len(text_data),
                    "summary": analysis_data.get("summary", text_data[:200] + "..." if len(text_data) > 200 else text_data),
                    "key_points": analysis_data.get("key_points", []),
                    "entities": analysis_data.get("entities", []),
                    "threats": analysis_data.get("threats", []),
                    "confidence": analysis_data.get("confidence", 0.8)
                }
            except json.JSONDecodeError:
                # Fallback if JSON parsing fails
                analysis = {
                    "text_length": len(text_data),
                    "summary": text_data[:200] + "..." if len(text_data) > 200 else text_data,
                    "key_points": [response[:100]] if len(response) > 0 else [],
                    "entities": [],
                    "threats": [],
                    "confidence": 0.7
                }
            
        except Exception as e:
            logger.warning(f"LLM text analysis failed: {e}")
            # Fallback to stub if LLM unavailable
            analysis = {
                "text_length": len(text_data),
                "summary": text_data[:200] + "..." if len(text_data) > 200 else text_data,
                "key_points": ["Analysis unavailable"],
                "entities": [],
                "threats": [],
                "confidence": 0.5
            }
        
        output = {
            "analysis": analysis,
            "intelligence_report": {
                "summary": analysis["summary"],
                "key_findings": analysis["key_points"],
                "entities": analysis["entities"],
                "threats": analysis["threats"]
            }
        }
        
        logger.info(f"Text analyzer agent {agent.agent_id} completed | confidence={analysis['confidence']:.2f}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D3_ANALYSIS,
            success=True,
            output=output,
            confidence=analysis["confidence"]
        )
        
    except Exception as e:
        logger.error(f"Text analyzer handler failed: {e}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D3_ANALYSIS,
            success=False,
            output={"error": str(e)},
            confidence=0.0
        )


# Dictionary of available role templates
ROLE_TEMPLATES = {
    "image_analyzer": image_analyzer_handler,
    "video_analyzer": video_analyzer_handler,
    "audio_analyzer": audio_analyzer_handler,
    "text_analyzer": text_analyzer_handler
}


def get_role_handler(role: str):
    """
    Get the handler function for a given role.
    
    Args:
        role: The role name
        
    Returns:
        The handler function or None if not found
    """
    return ROLE_TEMPLATES.get(role)


def list_available_roles() -> list:
    """
    Get list of available role templates.
    
    Returns:
        List of role names
    """
    return list(ROLE_TEMPLATES.keys())
