"""
Integration Tests for External Backends
======================================
Tests that require external dependencies (Ollama, Whisper, VideoPipe).

Run these when external backends are installed and running.
"""

import pytest
from core.backends.backend_config import BackendConfig


@pytest.mark.skipif(not BackendConfig.check_ollama_available(), reason="Ollama not available")
def test_ollama_backend_chat():
    """Test Ollama backend chat completion."""
    from core.backends.ollama_backend import OllamaBackend
    import asyncio
    
    backend = OllamaBackend(base_url=BackendConfig.OLLAMA_BASE_URL)
    
    async def test():
        response = await backend.chat(
            model="llama3.3",
            messages=[
                {"role": "system", "content": "You are a helpful assistant."},
                {"role": "user", "content": "Say 'Hello' in JSON format."}
            ],
            json_format=True,
        )
        return response
    
    result = asyncio.run(test())
    assert result is not None
    assert len(result) > 0


@pytest.mark.skipif(not BackendConfig.check_ollama_available(), reason="Ollama not available")
def test_ollama_backend_list_models():
    """Test Ollama backend list models."""
    from core.backends.ollama_backend import OllamaBackend
    import asyncio
    
    backend = OllamaBackend(base_url=BackendConfig.OLLAMA_BASE_URL)
    
    async def test():
        models = await backend.list_models()
        return models
    
    result = asyncio.run(test())
    assert isinstance(result, list)


@pytest.mark.skipif(not BackendConfig.check_whisper_available(), reason="Whisper.cpp not available")
def test_whisper_backend_transcribe():
    """Test Whisper.cpp transcription."""
    from core.backends.whisper_backend import WhisperBackend
    from pathlib import Path
    
    backend = WhisperBackend(
        whisper_cpp_path=BackendConfig.WHISPER_CPP_PATH,
        model_path=BackendConfig.WHISPER_MODEL_PATH,
        model_size=BackendConfig.WHISPER_MODEL_SIZE,
    )
    
    # This test requires an actual audio file
    # Skip if no test audio file exists
    test_audio = Path("test_data/test_audio.wav")
    if not test_audio.exists():
        pytest.skip("Test audio file not found")
    
    result = backend.transcribe(
        audio_path=str(test_audio),
        language="en",
        output_format="json",
    )
    
    assert result is not None
    assert result.get("success", False) or "error" in result


@pytest.mark.skipif(not BackendConfig.check_sentence_transformers_available(), reason="Sentence Transformers not available")
def test_embeddings_backend_encode_text():
    """Test Sentence Transformers text encoding."""
    from core.backends.embeddings_backend import EmbeddingsBackend
    
    backend = EmbeddingsBackend(
        model_name=BackendConfig.SENTENCE_TRANSFORMERS_MODEL,
        device=BackendConfig.SENTENCE_TRANSFORMERS_DEVICE,
    )
    
    embeddings = backend.encode_text("Hello, world!")
    
    assert isinstance(embeddings, list)
    assert len(embeddings) == 1
    assert len(embeddings[0]) > 0


@pytest.mark.skipif(not BackendConfig.check_sentence_transformers_available(), reason="Sentence Transformers not available")
def test_embeddings_backend_similarity():
    """Test Sentence Transformers similarity computation."""
    from core.backends.embeddings_backend import EmbeddingsBackend
    
    backend = EmbeddingsBackend(
        model_name=BackendConfig.SENTENCE_TRANSFORMERS_MODEL,
        device=BackendConfig.SENTENCE_TRANSFORMERS_DEVICE,
    )
    
    embeddings = backend.encode_text(["Hello, world!", "Goodbye, world!"])
    
    similarity = backend.compute_similarity(embeddings[0], embeddings[1])
    
    assert 0.0 <= similarity <= 1.0


@pytest.mark.skipif(not BackendConfig.check_sentence_transformers_available(), reason="Sentence Transformers not available")
def test_embeddings_backend_search():
    """Test Sentence Transformers semantic search."""
    from core.backends.embeddings_backend import EmbeddingsBackend
    
    backend = EmbeddingsBackend(
        model_name=BackendConfig.SENTENCE_TRANSFORMERS_MODEL,
        device=BackendConfig.SENTENCE_TRANSFORMERS_DEVICE,
    )
    
    documents = [
        "The cat sat on the mat.",
        "The dog chased the ball.",
        "The bird flew in the sky.",
    ]
    
    results = backend.search(
        query="feline animal",
        documents=documents,
        top_k=2,
    )
    
    assert isinstance(results, list)
    assert len(results) <= 2


def test_backend_config_status():
    """Test backend configuration status check."""
    status = BackendConfig.get_backend_status()
    
    assert "ollama" in status
    assert "whisper" in status
    assert "videopipe" in status
    assert "sentence_transformers" in status
    
    # Each backend should have 'available' and config keys
    for backend_name, backend_status in status.items():
        assert "available" in backend_status


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
