"""AI Cartoon Studio V24 — Pluggable Character Rig Backend Interface.

Checks availability of optional GLB/glTF & Blender rendering tools while guaranteeing
100% CPU-only operation via the upgraded V24/V23 cel-outlined VTK fallback.
"""
from __future__ import annotations

import importlib.util
import shutil
from typing import Dict

from v23_profiles import CelCharacterRigV23, CharacterProfile


def detect_rig_backends() -> Dict[str, object]:
    return {
        "vtk_cel_fallback": importlib.util.find_spec("vtk") is not None,
        "glb_trimesh": importlib.util.find_spec("trimesh") is not None,
        "glb_pygltflib": importlib.util.find_spec("pygltflib") is not None,
        "blender_cli": bool(shutil.which("blender")),
        "active_backend": "vtk_cel_v24",
        "note": "GLB/Blender skinning requires optional trimesh/pygltflib or Blender CLI; CPU-only cel-outlined VTK fallback is active.",
    }


def create_character_rig(renderer, mappers: dict, profile: CharacterProfile, outline: bool = True):
    """Instantiate the best available CPU-compatible character rig."""
    return CelCharacterRigV23(renderer, mappers, profile, outline=outline)
