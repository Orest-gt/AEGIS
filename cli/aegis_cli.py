"""
AEGIS Terminal Interface (Director CLI)
=========================================
The sole human interface into the AEGIS Autonomous Engine.
Uses Python's cmd module to provide a REPL while the FastAPI A2A
backbone runs in a hidden background thread.
"""

import sys
import os

# Patch for Python 3.13 cmd / readline bug on Windows
try:
    import readline
    if not hasattr(readline, "backend"):
        readline.backend = "unknown"
except ImportError:
    pass

import cmd
import threading
import time
import httpx
from typing import Dict, Any

# Ensure project root is in sys.path so 'api' and 'core' imports work
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from api.server import start_internal_server
from core.settings import settings
import logging

# Suppress noisy logs for CLI clarity unless explicitly requested
logging.getLogger("httpx").setLevel(logging.WARNING)

class AegisCLI(cmd.Cmd):
    intro = (
        "\n" + "=" * 60 + "\n"
        "  AEGIS AUTONOMOUS INTELLIGENCE AGENCY\n"
        "  Director CLI Terminal — DARK MODE READY\n"
        "  Type 'help' or '?' to list commands.\n"
        + "=" * 60 + "\n"
    )
    prompt = "AEGIS> "

    def __init__(self):
        super().__init__()
        self.api_url = "http://127.0.0.1:8642"
        self.http = httpx.Client(timeout=30.0)

    def do_status(self, arg):
        """Show system status (Kill Switch, active missions, LLM backend)."""
        try:
            res = self.http.get(f"{self.api_url}/kill-switch/status")
            status = res.json()
            sys_state = status.get("status", "UNKNOWN")
            
            print(f"\n[SYSTEM STATUS]")
            print(f"Kill Switch:   {sys_state}")
            print(f"LLM Backend:   {settings.LLM_BACKEND.upper()}")
            print(f"D12 Gate:      ENABLED")
            
            if sys_state == "HALTED" or sys_state == "PARTIAL_HALT":
                 print(f"Halted Branches: {status.get('halted_branches', [])}")
                 
            # Hit D11 for active missions
            m_res = self.http.get(f"{self.api_url}/d11/summary")
            if m_res.status_code == 200:
                print(f"Mission Stats: {m_res.json()}")
                
        except Exception as e:
            print(f"Failed to connect to internal AEGIS backbone: {e}")
        print()

    def do_mission(self, arg):
        """
        Start onboarding sequence (interactive Q&A via D11)
        Usage: mission <objective>
        Example: mission Map the corporate structure of Omnicorp.
        """
        if not arg:
            print("Error: Objective required. Usage: mission <objective>")
            return
            
        print(f"\n[D11] Contacting Intelligence Engine...")
        try:
            # Start
            res = self.http.post(f"{self.api_url}/d11/onboarding/start", json={"objective": arg})
            res.raise_for_status()
            data = res.json()
            session_id = data["session_id"]
            
            print(f"\n[D11] {data['message']}\n")
            
            # Clarify
            print("\n[D11] Enter your answers below.")
            print("(You can paste multiple lines. Type 'END' on a new line and press Enter to submit, or press Ctrl+C to abort.)")
            
            lines = []
            while True:
                try:
                    line = input("[D11]> ")
                    if line.strip().upper() == "END":
                        break
                    lines.append(line)
                except KeyboardInterrupt:
                    print("\n[SYSTEM] Onboarding aborted by Director.\n")
                    return
            
            answers = "\n".join(lines)
            if not answers.strip():
                print("\n[SYSTEM] Empty clarification provided. Aborting.\n")
                return

            print("\n[D11] Analyzing boundaries and generating JSON Scope Manifest...")
            
            c_res = self.http.post(f"{self.api_url}/d11/onboarding/clarify", json={
                "session_id": session_id,
                "answers": answers
            })
            c_res.raise_for_status()
            c_data = c_res.json()
            
            if c_data["status"] == "ERROR":
                print(f"Error: {c_data['error']}")
                return
                
            manifest = c_data["manifest"]
            print("\n" + "=" * 50)
            print(" SCOPE MANIFEST ".center(50))
            print("=" * 50)
            print(f"Scope: {manifest.get('scope_assessment')}")
            print(f"Legal Rules of Engagement: {manifest.get('legal_rating')}")
            for i, t in enumerate(manifest.get("tasks", [])):
                print(f"  [{i+1}] {t.get('target_directorate')} -> {t.get('title')}: {t.get('priority')}")
            print("=" * 50 + "\n")
            
            # Authorize
            print("WARNING: Signature locks system into DARK MODE.")
            token = input("Enter cryptographic Director Token to AUTHORIZE: ")
            
            a_res = self.http.post(f"{self.api_url}/d11/onboarding/authorize", json={
                "session_id": session_id,
                "director_token": token
            })
            
            if a_res.status_code == 200:
                print(f"\n[SYSTEM] {a_res.json().get('message')}\n")
            else:
                print(f"\n[SYSTEM REJECTED] Invalid signature.\n")
                
        except Exception as e:
            print(f"Onboarding fault: {e}\n")

    def emptyline(self):
        """Do nothing on empty input line instead of repeating last command."""
        pass

    def do_missions(self, arg):
        """
        List all active and pending missions.
        Usage: missions
        """
        try:
            res = self.http.get(f"{self.api_url}/d11/missions")
            if res.status_code != 200:
                print("Failed to fetch missions.")
                return
            m_list = res.json()
            if not m_list:
                print("\n[SYSTEM] No missions registered.\n")
                return
            print(f"\n--- Registered Missions ({len(m_list)}) ---")
            for m in m_list:
                prog = m.get('progress', 0.0) * 100
                print(f"[{m.get('status')}] {m.get('mission_id')} - {m.get('title')}: {prog:.0f}%")
            print()
        except Exception as e:
            print(f"Failed to fetch missions: {e}\n")

    def do_models(self, arg):
        """
        Display current model registry table or refresh via D13 search.
        Usage: models         (Displays current table)
        Usage: models refresh (Triggers D13 OSINT search for SOTA updates)
        """
        if arg.strip().lower() == "refresh":
            print("\n[D13] Initiating OSINT web-scrape for current LLM leaderboards...")
            import asyncio
            from directorates.D13_RDE.model_scout import ModelScout
            scout = ModelScout()
            loop = asyncio.get_event_loop()
            if loop.is_closed():
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
            new_reg = loop.run_until_complete(scout.refresh_registry())
            print("[D13] Registry successfully updated based on current internet data.\n")
            
        # Display current
        from core.model_registry import registry
        print("\n--- Current D13 Cognitive Configurations ---")
        for backend, tiers in registry._cache.items():
            print(f"\n[{backend.upper()} BACKEND]")
            for t, mod in tiers.items():
                print(f"  {t.ljust(12)} -> {mod}")
        print()

    def do_backend(self, arg):
        """
        Switch LLM backend at runtime.
        Usage: backend local
        Usage: backend api
        """
        arg = arg.strip().lower()
        if arg not in ["local", "api"]:
            print("Usage: backend <local|api>")
            return
            
        settings.LLM_BACKEND = arg
        print(f"\n[SYSTEM] LLM Engine routed to {arg.upper()} node.\n")

    def do_halt(self, arg):
        """Trigger full system halt."""
        print("Executing KILL SWITCH...")
        try:
            self.http.post(f"{self.api_url}/kill-switch/halt", json={
                "reason": "Terminal Override", "source": "Director"
            })
            print("[SYSTEM] ALL SUBNODES HALTED.\n")
        except:
            print("Failed to dispatch Kill Switch via internal router.\n")

    def do_resume(self, arg):
        """Resume from halt (requires token). Usage: resume <token>"""
        if not arg:
            print("Usage: resume <director_token>")
            return
        try:
            res = self.http.post(f"{self.api_url}/kill-switch/resume", json={
                "director_token": arg.strip()
            })
            if res.json().get("success"):
                print("\n[SYSTEM] HALT LIFTED. Missions resuming.\n")
            else:
                print("\n[SYSTEM] Authorization denied.\n")
        except:
             print("Failed to contact Kill Switch logic.\n")

    def do_exit(self, arg):
        """Shutdown AEGIS CLI."""
        print("Detaching from internal backbone. Goodbye, Director.")
        return True
        
    def do_EOF(self, arg):
        return self.do_exit(arg)

if __name__ == '__main__':
    print("Booting internal A2A backbone...")
    start_internal_server(host="127.0.0.1", port=8642)
    time.sleep(1.5) # Wait for FastAPI to bind
    
    cli = AegisCLI()
    # Fix for piped stdin on Windows/Python3.13
    if not sys.stdin.isatty():
        cli.use_rawinput = False
        
    # Explicit loop to handle Ctrl+C cleanly
    while True:
        try:
            cli.cmdloop()
            break
        except KeyboardInterrupt:
            print("^C\nUse 'exit' to cleanly detach.")
