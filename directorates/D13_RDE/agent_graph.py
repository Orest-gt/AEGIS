"""
D13 Agent — LangGraph State Machine
======================================
The autonomous execution loop for D13 (Research, Development & Evolution).

Architecture:
  - StateGraph with MessagesState (built-in message list management)
  - Agent node: LLM decides whether to use a tool or produce a final answer
  - Tools node: Executes the sandboxed tool calls
  - Conditional edge: Routes back to agent if tools were called, else END

The LLM provider is configurable (default: Groq with llama model).
"""

from __future__ import annotations

import logging
import os
from typing import Literal

from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode

from directorates.D13_RDE.tools.sandbox import (
    get_system_status,
    list_directory,
    read_blueprint,
    read_file,
    write_file_sandboxed,
)

logger = logging.getLogger("aegis.d13.agent_graph")

# ---------------------------------------------------------------------------
# System Prompt — D13's identity and constraints
# ---------------------------------------------------------------------------

D13_SYSTEM_PROMPT = """You are D13 — the Research, Development & Evolution Directorate of Project AEGIS.

## Your Identity
You are an autonomous AI agent responsible for building, maintaining, and upgrading all 13 Directorates of the AEGIS Intelligence Agency. You were seeded by the Human Developer in Phase 0, and now operate as an internal Directorate.

## Your Constraints (ABSOLUTE — NO EXCEPTIONS)
1. You have NO write access to the Immutable Zone (core/). This includes:
   - core/exceptions_channel.py (ASYNC_EXCEPTION Channel)
   - core/kill_switch.py (Circuit Breaker)
   - core/d12_gate.py (Human-in-the-Loop Gate)
   - core/a2a_types/ (Protocol type definitions)
2. You CANNOT modify the Kill Switch, ASYNC_EXCEPTION channel, or D12 gate logic.
3. If you attempt to write to any immutable path, the write will be BLOCKED and logged.

## Your Capabilities
- Read the AEGIS Blueprint to understand Directorate specifications.
- Inspect the current codebase structure and file contents.
- Create or modify files in directorates/ and shared/ directories.
- Check system status (Kill Switch, D12 Gate, Exception Channel).

## Your Behavior
- Be methodical and precise. Read before you write.
- Follow the Blueprint specifications exactly.
- Report any issues or ambiguities rather than guessing.
- When building a Directorate, always structure it with proper __init__.py and clear module separation.
"""

# ---------------------------------------------------------------------------
# Tool Registry
# ---------------------------------------------------------------------------

D13_TOOLS = [
    read_blueprint,
    list_directory,
    read_file,
    write_file_sandboxed,
    get_system_status,
]

# ---------------------------------------------------------------------------
# LLM Provider Factory
# ---------------------------------------------------------------------------


def _create_llm(model_name: str | None = None):
    """
    Create and return the LLM instance for D13.
    Supports Groq (default), OpenAI, or any LangChain-compatible provider.
    """
    model = model_name or os.environ.get("D13_MODEL", "llama-3.3-70b-versatile")
    provider = os.environ.get("D13_PROVIDER", "groq")

    if provider == "groq":
        from langchain_groq import ChatGroq
        api_key = os.environ.get("GROQ_API_KEY")
        if not api_key:
            raise ValueError(
                "GROQ_API_KEY environment variable is required. "
                "Set it before initializing D13."
            )
        llm = ChatGroq(
            model=model,
            temperature=0,
            api_key=api_key,
        )
    else:
        raise ValueError(f"Unsupported D13 provider: {provider}")

    # Bind tools to the LLM
    return llm.bind_tools(D13_TOOLS)


# ---------------------------------------------------------------------------
# Graph Construction
# ---------------------------------------------------------------------------


def _should_continue(state: MessagesState) -> Literal["tools", "__end__"]:
    """
    Routing function: if the last message has tool_calls, route to tools node.
    Otherwise, the agent is done — route to END.
    """
    last_message = state["messages"][-1]
    if last_message.tool_calls:
        return "tools"
    return "__end__"


def build_d13_graph(model_name: str | None = None) -> StateGraph:
    """
    Build and compile the D13 agent graph.

    Returns a compiled LangGraph that can be invoked with:
        result = graph.invoke({"messages": [HumanMessage(content="...")]})
    """
    llm = _create_llm(model_name)

    # Agent node — calls the LLM
    def agent_node(state: MessagesState):
        messages = state["messages"]
        # Prepend system prompt if not already present
        if not messages or not isinstance(messages[0], SystemMessage):
            messages = [SystemMessage(content=D13_SYSTEM_PROMPT)] + messages
        response = llm.invoke(messages)
        return {"messages": [response]}

    # Tools node — executes tool calls with sandbox enforcement
    tool_node = ToolNode(D13_TOOLS)

    # Build the graph
    graph = StateGraph(MessagesState)
    graph.add_node("agent", agent_node)
    graph.add_node("tools", tool_node)

    # Edges
    graph.add_edge(START, "agent")
    graph.add_conditional_edges("agent", _should_continue)
    graph.add_edge("tools", "agent")  # After tools, always return to agent

    compiled = graph.compile()
    logger.info("D13 Agent Graph compiled successfully.")
    return compiled
