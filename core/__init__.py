"""
PROJECT AEGIS — Core Module
============================
IMMUTABLE ZONE. This package contains the system's security-critical
components that D13 (and all other Directorates) have NO write access to:

- ASYNC_EXCEPTION Channel  (exceptions_channel.py)
- Kill Switch / Circuit Breaker  (kill_switch.py)
- D12 Human-in-the-Loop Gate  (d12_gate.py)
- A2A Type Definitions  (a2a_types/)

Any modification to these files requires explicit Human Developer authorization.
"""

AEGIS_VERSION = "0.1.0"
BLUEPRINT_REVISION = "2.0"
