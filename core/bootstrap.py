"""
AEGIS System Bootstrap
========================
Functions for dynamic Directorate loading and registration.
"""

import importlib
import logging
from core.a2a_types.messages import DirectorateID

logger = logging.getLogger("aegis.system.bootstrap")

def bootstrap_phase2_directorates(orchestrator) -> list[str]:
    """
    Dynamically load Phase 2 Directorates and register their
    a2a_handler functions into the given D5 orchestrator.
    """
    phase2_targets = [
        DirectorateID.D1_COLLECTION,
        DirectorateID.D2_VALIDATION,
        DirectorateID.D3_ANALYSIS,
        DirectorateID.D4_KNOWLEDGE,
        DirectorateID.D7_COMMUNICATION,
        DirectorateID.D8_DISSEMINATION,
        DirectorateID.D9_COUNTERINTEL,
        DirectorateID.D12_HITL,
    ]

    registered = []
    
    for d_id in phase2_targets:
        # e.g., "D1_COLLECTION" -> "D1_Collection"
        try:
            parts = d_id.value.split("_", 1)  # Just in case some have multiple underscores, but mostly D1_Collection format
            # Let's map directly based on the DirectorateID enum values and standard naming:
            # We know the folder formats follow the Enum name, but TitleCased after the underscore:
            # D1 -> D1_Collection
            # Actually, to make it perfectly robust without string magic, let's look up a map
            module_name = f"directorates.{d_id.name.replace('D12_HITL', 'D12_HITL').replace('D1_COLLECTION', 'D1_Collection').replace('D2_VALIDATION', 'D2_Validation').replace('D3_ANALYSIS', 'D3_Analysis').replace('D4_KNOWLEDGE', 'D4_Knowledge').replace('D7_COMMUNICATION', 'D7_Communication').replace('D8_DISSEMINATION', 'D8_Dissemination').replace('D9_COUNTERINTEL', 'D9_Counterintel')}"
            
            # Use raw string mapping for safety
            folder_map = {
                DirectorateID.D1_COLLECTION: "D1_Collection",
                DirectorateID.D2_VALIDATION: "D2_Validation",
                DirectorateID.D3_ANALYSIS: "D3_Analysis",
                DirectorateID.D4_KNOWLEDGE: "D4_Knowledge",
                DirectorateID.D7_COMMUNICATION: "D7_Communication",
                DirectorateID.D8_DISSEMINATION: "D8_Dissemination",
                DirectorateID.D9_COUNTERINTEL: "D9_Counterintelligence",
                DirectorateID.D12_HITL: "D12_HITL",
            }
            
            if d_id not in folder_map:
                continue
                
            mod_path = f"directorates.{folder_map[d_id]}"
            
            mod = importlib.import_module(mod_path)
            if hasattr(mod, "a2a_handler"):
                orchestrator.register_directorate(d_id.value, mod.a2a_handler)
                registered.append(d_id.value)
                logger.info("Successfully bootstrapped %s", d_id.value)
            else:
                logger.warning("Module %s missing 'a2a_handler'", mod_path)
        except ImportError as e:
            logger.error("Failed to import %s: %s", d_id.value, e)
            
    return registered
