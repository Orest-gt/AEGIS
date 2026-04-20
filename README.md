# AEGIS - Autonomous Intelligence System

A fully autonomous, self-referential Intelligence Agency composed entirely of AI Agents. No humans in the loop.

## Overview

AEGIS is a distributed system of 13 Directorates, each a team of coordinated AI agents working together to achieve intelligence objectives. The system is designed to be:
- **Autonomous**: Complete self-operation without human intervention
- **Self-referential**: The system can analyze and improve itself
- **Resilient**: Each component operates independently and tolerates failure
- **Scalable**: Per-directorate resource caps and predictive scaling

## Architecture

### Directorates

| Directorate | ID | Purpose |
|-------------|----|---------|
| D1 Collection | D1_COLLECTION | Information gathering from external sources |
| D2 Validation | D2_VALIDATION | Verify and validate collected intelligence |
| D3 Analysis | D3_ANALYSIS | Analyze intelligence for patterns and insights |
| D4 Knowledge | D4_KNOWLEDGE | Store and retrieve intelligence in Neo4j |
| D5 Orchestration | D5_ORCHESTRATION | Coordinate directorate operations |
| D6 Supervision | D6_SUPERVISION | Monitor system health and crash recovery |
| D7 Communication | D7_COMMUNICATION | External communication channels |
| D8 Dissemination | D8_DISSEMINATION | Distribute intelligence to stakeholders |
| D9 Counterintelligence | D9_COUNTERINTEL | Detect threats and deception |
| D10 Resource | D10_RESOURCE | Enforce resource caps and scaling |
| D11 Command | D11_COMMAND | Mission dispatch and executive control |
| D12 HITL | D12_HITL | Human-in-the-loop gate (authorization) |
| D13 RDE | D13_RDE | Research, Development, and Evaluation |

### Core Components

- **A2A Protocol**: Inter-directorate communication using typed messages
- **Kill Switch**: System-wide halt capability with branch isolation
- **Exception Channel**: Async error propagation across directorates
- **Resource Tracker**: Per-directorate CPU, memory, disk caps
- **LLM Gateway**: Routing to local (Ollama) or cloud (Groq) backends
- **Monitoring**: Structured logging with trace context

## Installation

### Prerequisites

- Python 3.13+
- Neo4j (optional, for D4 Knowledge Graph)
- Ollama (optional, for local LLM)
- Groq API key (optional, for cloud LLM)

### Setup

```bash
# Clone repository
git clone <repository-url>
cd AEGIS

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env with your configuration
```

### Configuration

Environment variables in `.env`:

```bash
# LLM Backend Selection
LLM_BACKEND=local  # "local" (Ollama) or "api" (Groq)

# Ollama (Local)
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_DEFAULT_MODEL=llama3
OLLAMA_VISION_MODEL=llava

# Groq (API)
GROQ_API_KEY=your_api_key_here
GROQ_BASE_URL=https://api.groq.com/openai/v1

# D4 Knowledge Graph (Neo4j)
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=local

# D7 Communications (Local SMTP)
SMTP_HOST=localhost
SMTP_PORT=1025
SMTP_SECURE=false

# Security
DIRECTOR_TOKEN=local_dev_token

# Dev / Mocking
AEGIS_DEV_MOCK=false  # Set to true to bypass LLM calls
MOCK_D1=false
MOCK_D3=false

# API Exposure
AEGIS_EXPOSE_API=false
```

## Usage

### CLI

```bash
# Start AEGIS CLI
python -m cli.aegis_cli

# CLI Commands:
# - create-mission <objective>
# - list-missions
# - start-mission <mission_id>
# - complete-mission <mission_id>
# - authorize <session_id> <token>
# - resume <director_token>
# - status
# - halt
```

### API Server

```bash
# Start FastAPI server
python -m api.server

# API available at http://localhost:8000
# API docs at http://localhost:8000/docs
```

### Python API

```python
from directorates.D11_Command.executive import Executive
from api.deps import get_exception_channel, get_kill_switch

# Initialize Executive
executive = Executive(
    exception_channel=get_exception_channel(),
    kill_switch=get_kill_switch()
)

# Create and start mission
mission = executive.create_mission(
    objective="Research recent developments in quantum computing",
    tasks=[
        {"directorate": "D1", "objective": "Gather information on quantum computing"},
        {"directorate": "D3", "objective": "Analyze gathered information"},
    ]
)
mission_id = mission["mission_id"]
executive.start_mission(mission_id)
```

## Testing

### Run All Tests

```bash
# Run all tests
pytest

# Run specific test suites
pytest tests_phase1_core_integrity.py
pytest tests_phase2_directorate_integration.py
pytest tests_phase3_a2a_protocol.py
pytest tests_phase4_security.py
pytest tests_phase5_persistence.py
pytest tests_phase6_onboarding.py
pytest tests_phase7_e2e_mission.py
pytest tests_edge_cases.py
pytest tests_agent_team_architecture.py
pytest tests_integration_backends.py
```

### Mock Mode

Run tests without external dependencies:

```bash
AEGIS_DEV_MOCK=true pytest
```

## Security

- **Director Token**: Required for critical operations (resume, authorize)
- **Kill Switch**: System-wide halt with branch isolation
- **Resource Caps**: Per-directorate CPU, memory, disk limits
- **Exception Channel**: Async error propagation with HALT severity
- **Audit Log**: All operations logged with trace context

## Monitoring

### Logs

Logs are stored in `logs/` directory:
- `exceptions/exception_chain.jsonl` - Exception trace chain
- `operations/` - Operation logs

### Metrics

Resource tracking and metrics available via D10 Resource Management.

## Troubleshooting

### Backend Not Available

If external backends are not available:
1. Enable mock mode: `AEGIS_DEV_MOCK=true`
2. Or install the required backend:
   - Ollama: https://ollama.ai/
   - Whisper.cpp: https://github.com/ggerganov/whisper.cpp

### Resource Cap Exceeded

If D10 halts due to resource caps:
1. Check `state/d10_resources.json` for current usage
2. Adjust caps in configuration or reduce workload
3. Resume with director token if authorized

## Development

### Project Structure

```
AEGIS/
├── api/                 # FastAPI server and routers
├── cli/                 # Command-line interface
├── core/                # Core components (A2A, monitoring, backends)
├── directorates/        # 13 directorates
├── state/               # Persistent state files
├── logs/                # Log files
├── tests/               # Test files
├── scratch/             # Development scratchpad
└── reports/             # Mission reports
```

### Adding a New Directorate

1. Create directory under `directorates/`
2. Implement directorate with A2A handler
3. Add to `core/a2a_types/messages.py` DirectorateID enum
4. Add to `core/bootstrap.py` phase targets
5. Write tests

## Contact

orestisgatos@gmail.com