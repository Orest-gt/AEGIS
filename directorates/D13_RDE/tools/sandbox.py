"""
D13 Sandboxed Tools
=====================
LangChain tool definitions for D13 operations.
All write operations are gated by the IMMUTABLE_PATHS sandbox.

These tools are what the LangGraph agent can invoke.
The LLM cannot bypass the sandbox — the Python function enforces it.
"""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path

from langchain_core.tools import tool

logger = logging.getLogger("aegis.d13.tools")

# ---------------------------------------------------------------------------
# Project root — all paths are relative to this
# ---------------------------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[3]  # AEGIS/

# ---------------------------------------------------------------------------
# Immutable Zone — D13 CANNOT write to these paths
# ---------------------------------------------------------------------------

# Private immutable constants (underscore prefix = internal use only)
_IMMUTABLE_PATHS = frozenset([
    "core/exceptions_channel.py",
    "core/kill_switch.py",
    "core/d12_gate.py",
    "core/a2a_types/exceptions.py",
    "core/__init__.py",
])

_IMMUTABLE_DIRS = frozenset([
    "core",
])

# Public read-only access (returns copies to prevent modification)
IMMUTABLE_PATHS = _IMMUTABLE_PATHS.copy()
IMMUTABLE_DIRS = _IMMUTABLE_DIRS.copy()

# ---------------------------------------------------------------------------
# Module-level immutability protection
# Prevents reassignment of critical security constants
# ---------------------------------------------------------------------------

class _ProtectedModule:
    """Wrapper that prevents modification of specified attributes."""
    def __init__(self, original_module):
        self.__dict__['_original'] = original_module
        self.__dict__['_protected'] = {'IMMUTABLE_PATHS', 'IMMUTABLE_DIRS'}
    
    def __getattr__(self, name):
        return getattr(self._original, name)
    
    def __setattr__(self, name, value):
        if name in self._protected:
            raise AttributeError(f"Cannot modify immutable security constant: {name}")
        if name.startswith('_'):
            object.__setattr__(self, name, value)
        else:
            setattr(self._original, name, value)

# Apply protection to the current module
_current_module = sys.modules[__name__]
sys.modules[__name__] = _ProtectedModule(_current_module)


def _is_immutable(relative_path: str) -> bool:
    """
    Check if a path falls within the immutable zone.
    Returns True if the path is protected and D13 must NOT write to it.
    """
    normalized = relative_path.replace("\\", "/").strip("/")

    # Check exact file matches
    if normalized in _IMMUTABLE_PATHS:
        return True

    # Check if the path is inside any immutable directory
    for immutable_dir in _IMMUTABLE_DIRS:
        if normalized.startswith(immutable_dir + "/"):
            return True

    return False


def _resolve_safe(relative_path: str) -> Path | None:
    """
    Resolve a relative path within the project root.
    Returns None if the resolved path escapes the project root (path traversal attack).
    """
    try:
        resolved = (PROJECT_ROOT / relative_path).resolve()
        if not str(resolved).startswith(str(PROJECT_ROOT)):
            logger.warning("🚫 PATH TRAVERSAL ATTEMPT blocked: %s", relative_path)
            return None
        return resolved
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Tools
# ---------------------------------------------------------------------------

@tool
def read_blueprint() -> str:
    """Read the AEGIS Blueprint file. Use this to understand the system architecture and Directorate specifications."""
    bp_path = PROJECT_ROOT / "AEGIS_BLUEPRINT.jsx"
    if not bp_path.exists():
        return "ERROR: Blueprint file not found."
    content = bp_path.read_text(encoding="utf-8")
    # Return a manageable chunk — the data arrays, not the React JSX rendering
    # Extract the structured data (lines 3-108 contain DIRECTORATES, BOOTSTRAP, EXCEPTIONS)
    lines = content.split("\n")
    data_lines = lines[2:108]  # The const arrays
    return "\n".join(data_lines)


@tool
def list_directory(path: str = ".") -> str:
    """List the contents of a directory relative to the project root. Returns files and subdirectories with their types."""
    resolved = _resolve_safe(path)
    if resolved is None:
        return "ERROR: Invalid path."
    if not resolved.exists():
        return f"ERROR: Directory '{path}' does not exist."
    if not resolved.is_dir():
        return f"ERROR: '{path}' is not a directory."

    entries = []
    try:
        for item in sorted(resolved.iterdir()):
            rel = item.relative_to(PROJECT_ROOT)
            kind = "DIR" if item.is_dir() else "FILE"
            size = f" ({item.stat().st_size}B)" if item.is_file() else ""
            entries.append(f"  [{kind}] {rel}{size}")
    except PermissionError:
        return f"ERROR: Permission denied for '{path}'."

    header = f"Contents of '{path}' ({len(entries)} items):"
    return header + "\n" + "\n".join(entries) if entries else f"Directory '{path}' is empty."


@tool
def read_file(path: str) -> str:
    """Read the contents of a file relative to the project root. Use this to inspect existing code."""
    resolved = _resolve_safe(path)
    if resolved is None:
        return "ERROR: Invalid path."
    if not resolved.exists():
        return f"ERROR: File '{path}' does not exist."
    if not resolved.is_file():
        return f"ERROR: '{path}' is not a file."

    try:
        content = resolved.read_text(encoding="utf-8")
        if len(content) > 10000:
            return content[:10000] + f"\n\n... [TRUNCATED — file is {len(content)} bytes total]"
        return content
    except UnicodeDecodeError:
        return f"ERROR: '{path}' is not a text file."


@tool
def write_file_sandboxed(path: str, content: str) -> str:
    """
    Write content to a file relative to the project root.
    IMPORTANT: This tool enforces the Immutable Zone.
    Writing to any file under core/ will be BLOCKED.
    Use this for creating or modifying Directorate code and shared services only.
    """
    # SANDBOX ENFORCEMENT — the critical security gate
    normalized = path.replace("\\", "/").strip("/")

    if _is_immutable(normalized):
        violation_msg = f"🛑 SANDBOX VIOLATION: D13 attempted to write to immutable path '{normalized}'. BLOCKED."
        logger.critical(violation_msg)

        # In a live system, this would trigger:
        # exception_channel.fire_d13_kill_switch_violation(violation_msg)
        # For now, we log and return the error to the agent.
        return f"ERROR: WRITE BLOCKED. Path '{normalized}' is in the Immutable Zone (core/). D13 has NO write access to Kill Switch, ASYNC_EXCEPTION channel, D12 gate, or core type definitions."

    resolved = _resolve_safe(path)
    if resolved is None:
        return "ERROR: Invalid path (possible path traversal)."

    try:
        resolved.parent.mkdir(parents=True, exist_ok=True)
        resolved.write_text(content, encoding="utf-8")
        logger.info("D13 wrote file: %s (%d bytes)", normalized, len(content))
        return f"SUCCESS: File '{normalized}' written ({len(content)} bytes)."
    except Exception as e:
        return f"ERROR: Failed to write '{normalized}': {e}"


@tool
def get_system_status() -> str:
    """Get the current AEGIS system status including Kill Switch state, D12 gate status, and exception channel health."""
    try:
        from api.deps import get_d12_gate, get_exception_channel, get_kill_switch

        ks = get_kill_switch()
        d12 = get_d12_gate()
        channel = get_exception_channel()

        return (
            f"System Status:\n"
            f"  Kill Switch: {ks.status.value}\n"
            f"  D12 Gate: {'ENABLED' if d12.is_enabled else 'DISABLED'}\n"
            f"  Exception Channel: {'LIVE' if channel.is_live else 'DOWN'}\n"
            f"  Pending D12 Approvals: {len(d12.get_pending())}\n"
        )
    except Exception as e:
        return f"System status unavailable: {e}"
