# External Backend Setup Guide

This guide explains how to set up external backends for AEGIS.

## Prerequisites

### 1. Ollama (LLM Backend)

**Purpose:** Local LLM inference for D3, D9, D11, D13

**Installation:**
```bash
# Download from https://ollama.com
# Install and start Ollama daemon
ollama serve
```

**Configuration:**
- Default URL: `http://localhost:11434`
- Set via env var: `OLLAMA_BASE_URL=http://localhost:11434`

**Required Models:**
```bash
ollama pull llama3.3
ollama pull llava  # For vision tasks
```

**Verify:**
```bash
curl http://localhost:11434/api/tags
```

---

### 2. Whisper.cpp (Audio Transcription)

**Purpose:** Audio transcription for D3 Analysis

**Installation:**
```bash
# Clone and build
git clone https://github.com/ggml-org/whisper.cpp
cd whisper.cpp
make
```

**Configuration:**
- Set path via env var: `WHISPER_CPP_PATH=/path/to/whisper`
- Set model path via env var: `WHISPER_MODEL_PATH=/path/to/models`
- Set model size via env var: `WHISPER_MODEL_SIZE=large-v3`

**Download Models:**
```bash
# Download model to WHISPER_MODEL_PATH
wget https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-large-v3.bin
```

**Verify:**
```bash
/path/to/whisper --help
```

---

### 3. VideoPipe (Video Analysis)

**Purpose:** Video analysis for D3 Analysis

**Installation:**
```bash
# Clone from https://github.com/sherlockchou86/VideoPipe
git clone https://github.com/sherlockchou86/VideoPipe
cd VideoPipe
# Follow installation instructions in repo
```

**Configuration:**
- Set path via env var: `VIDEOPIPE_PATH=/path/to/videopipe`
- Set config via env var: `VIDEOPIPE_CONFIG_PATH=/path/to/config`

**Verify:**
```bash
/path/to/videopipe --version
```

---

### 4. Sentence Transformers (Embeddings)

**Purpose:** Text/image embeddings for D3, D4

**Installation:**
```bash
pip install sentence-transformers
```

**Configuration:**
- Set model via env var: `SENTENCE_TRANSFORMERS_MODEL=sentence-transformers/all-MiniLM-L6-v2`
- Set device via env var: `SENTENCE_TRANSFORMERS_DEVICE=cpu` (or `cuda` for GPU)

**Verify:**
```python
from sentence_transformers import SentenceTransformer
model = SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')
```

---

## Quick Status Check

Run this to check which backends are available:

```bash
python -c "from core.backends.backend_config import BackendConfig; import json; print(json.dumps(BackendConfig.get_backend_status(), indent=2))"
```

Expected output:
```json
{
  "ollama": {
    "available": true,
    "url": "http://localhost:11434"
  },
  "whisper": {
    "available": false,
    "path": "whisper"
  },
  "videopipe": {
    "available": false,
    "path": "videopipe"
  },
  "sentence_transformers": {
    "available": true,
    "model": "sentence-transformers/all-MiniLM-L6-v2"
  }
}
```

---

## Running Integration Tests

Once backends are installed, run integration tests:

```bash
# Test all available backends
python -m pytest tests_integration_backends.py -v

# Test specific backend
python -m pytest tests_integration_backends.py::test_ollama_backend_chat -v
```

Tests will automatically skip if backend is not available.

---

## Environment Variables Template

Create `.env` file in project root:

```bash
# Ollama
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_TIMEOUT=300.0

# Whisper.cpp
WHISPER_CPP_PATH=/path/to/whisper
WHISPER_MODEL_PATH=/path/to/models
WHISPER_MODEL_SIZE=large-v3

# VideoPipe
VIDEOPIPE_PATH=/path/to/videopipe
VIDEOPIPE_CONFIG_PATH=/path/to/config

# Sentence Transformers
SENTENCE_TRANSFORMERS_MODEL=sentence-transformers/all-MiniLM-L6-v2
SENTENCE_TRANSFORMERS_DEVICE=cpu
```

Load in Python:
```python
from dotenv import load_dotenv
load_dotenv()
```

---

## Minimal Setup (Quick Start)

**For basic LLM functionality only:**
1. Install Ollama
2. Pull llama3.3 model
3. Set `OLLAMA_BASE_URL` env var
4. Run: `python -m pytest tests_integration_backends.py::test_ollama_backend_chat -v`

**For full functionality:**
1. Install all backends above
2. Configure environment variables
3. Run: `python -m pytest tests_integration_backends.py -v`
