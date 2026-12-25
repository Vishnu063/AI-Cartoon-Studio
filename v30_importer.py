"""AI Cartoon Studio V30 — Universal 3D Character Importer & Asset Validator.

Supports: .glb, .gltf, .fbx, .blend, .obj (via headless Blender 4.2+).
Validates mesh geometry, skeleton hierarchy, bone naming/mapping, skin weights,
textures & materials, scale/orientation, proportions, and missing external dependencies.
Never silently replaces an uploaded character with a procedural placeholder!
"""
from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path
from typing import Dict, List, Optional

from v25_engine import find_blender
from v30_retarget import (
    compute_proportion_profile,
    evaluate_bone_mapping_coverage,
    map_humanoid_bones,
)

SUPPORTED_FORMATS = (".glb", ".gltf", ".fbx", ".blend", ".obj")

_INSPECT_SCRIPT = r"""
import json, sys
from pathlib import Path
import bpy
from mathutils import Vector

argv = sys.argv
asset_path = Path(argv[argv.index("--") + 1])
out_json = Path(argv[argv.index("--") + 2])

bpy.ops.wm.read_factory_settings(use_empty=True)
ext = asset_path.suffix.lower()
errors = []
try:
    if ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=str(asset_path))
    elif ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=str(asset_path))
    elif ext == ".obj":
        bpy.ops.wm.obj_import(filepath=str(asset_path))
    elif ext == ".blend":
        with bpy.data.libraries.load(str(asset_path), link=False) as (data_from, data_to):
            data_to.objects = list(data_from.objects)
        for ob in data_to.objects:
            if ob is not None:
                bpy.context.collection.objects.link(ob)
    else:
        errors.append(f"Unsupported format: {ext}")
except Exception as exc:
    errors.append(f"Import failed: {exc}")

meshes = [o for o in bpy.data.objects if o.type == "MESH"]
armatures = [o for o in bpy.data.objects if o.type == "ARMATURE"]
verts_total = sum(len(o.data.vertices) for o in meshes)
faces_total = sum(len(o.data.polygons) for o in meshes)

# Check bounding box across all meshes
xs, ys, zs = [], [], []
for ob in meshes:
    for corner in ob.bound_box:
        wc = ob.matrix_world @ Vector(corner)
        xs.append(wc.x); ys.append(wc.y); zs.append(wc.z)
dims = {
    "min_xyz": [round(min(xs), 4), round(min(ys), 4), round(min(zs), 4)] if xs else [0, 0, 0],
    "max_xyz": [round(max(xs), 4), round(max(ys), 4), round(max(zs), 4)] if xs else [0, 0, 0],
    "width_m": round(max(xs) - min(xs), 4) if xs else 0.0,
    "depth_m": round(max(ys) - min(ys), 4) if ys else 0.0,
    "height_m": round(max(zs) - min(zs), 4) if zs else 0.0,
    "ground_offset_z": round(min(zs), 4) if zs else 0.0,
}

# Skin weight audit
unweighted_verts = 0
skinned_meshes = 0
for ob in meshes:
    if any(m.type == "ARMATURE" for m in ob.modifiers) or len(ob.vertex_groups) > 0:
        skinned_meshes += 1
        for v in ob.data.vertices:
            if not v.groups or max((g.weight for g in v.groups), default=0.0) <= 1e-4:
                unweighted_verts += 1

# Bones
bone_names = []
arm_name = None
if armatures:
    arm_name = armatures[0].name
    bone_names = [b.name for b in armatures[0].data.bones]

# Materials & textures / missing external dependencies
materials = []
missing_textures = []
image_count = 0
for mat in bpy.data.materials:
    has_tex = False
    if mat.use_nodes and mat.node_tree:
        for n in mat.node_tree.nodes:
            if n.type == "TEX_IMAGE" and n.image is not None:
                has_tex = True
                image_count += 1
                if not n.image.packed_file and n.image.filepath:
                    fp = Path(bpy.path.abspath(n.image.filepath))
                    if not fp.is_file():
                        missing_textures.append(str(n.image.filepath))
    materials.append({"name": mat.name, "has_texture": has_tex})

report = {
    "asset_path": str(asset_path),
    "name": asset_path.stem,
    "format": ext,
    "errors": errors,
    "mesh_count": len(meshes),
    "vertex_count": verts_total,
    "face_count": faces_total,
    "skinned_mesh_count": skinned_meshes,
    "unweighted_vertex_count": unweighted_verts,
    "armature_count": len(armatures),
    "armature_name": arm_name,
    "bone_names": bone_names,
    "dimensions": dims,
    "material_count": len(materials),
    "materials": materials,
    "image_count": image_count,
    "missing_textures": sorted(set(missing_textures)),
}
out_json.write_text(json.dumps(report, indent=2), encoding="utf-8")
"""


def validate_character_asset(asset_path: str | Path, custom_bone_map: Optional[Dict[str, str]] = None) -> dict:
    """Import and thoroughly validate any GLB/GLTF/FBX/BLEND/OBJ character via headless Blender."""
    p = Path(asset_path).expanduser().resolve()
    if not p.is_file():
        return {"valid": False, "status": "missing_file", "errors": [f"File not found: {p}"], "asset_path": str(p)}
    ext = p.suffix.lower()
    if ext not in SUPPORTED_FORMATS:
        return {
            "valid": False,
            "status": "unsupported_format",
            "errors": [f"Unsupported format '{ext}'. Supported: {', '.join(SUPPORTED_FORMATS)}"],
            "asset_path": str(p),
        }
    blender = find_blender()
    if not blender:
        return {
            "valid": False,
            "status": "blender_missing",
            "errors": ["Blender 4.2+ executable not found in PATH or ~/.local/bin."],
            "asset_path": str(p),
        }

    with tempfile.TemporaryDirectory(prefix="v30-imp-") as tmp:
        td = Path(tmp)
        scr = td / "inspect.py"
        out_j = td / "report.json"
        scr.write_text(_INSPECT_SCRIPT, encoding="utf-8")
        res = subprocess.run(
            [blender, "--background", "--python", str(scr), "--", str(p), str(out_j)],
            capture_output=True, text=True, timeout=120,
        )
        if not out_j.is_file():
            return {
                "valid": False,
                "status": "inspect_failed",
                "errors": [f"Blender failed to inspect asset (rc={res.returncode}): {res.stderr[-400:]}"],
                "asset_path": str(p),
            }
        raw = json.loads(out_j.read_text(encoding="utf-8"))

    warnings: List[str] = []
    errors: List[str] = list(raw.get("errors", []))
    bone_map = map_humanoid_bones(raw.get("bone_names", []), custom_map=custom_bone_map)
    cov = evaluate_bone_mapping_coverage(bone_map)
    props = compute_proportion_profile(raw.get("dimensions", {}))

    if raw["mesh_count"] == 0 or raw["vertex_count"] == 0:
        errors.append("No mesh geometry found in asset.")
    if raw["missing_textures"]:
        warnings.append(f"Missing external textures: {', '.join(raw['missing_textures'])}")
    if raw["armature_count"] == 0:
        warnings.append(
            "Unrigged mesh detected (no armature). For automatic animation, provide a rigged humanoid "
            "or run the manual rigging workflow (map Pelvis, Spine, Head, Arms, Legs)."
        )
    elif not cov["is_animatable"]:
        warnings.append(
            f"Incomplete humanoid bone mapping — missing required bones: {', '.join(cov['missing_required'])}. "
            "Provide a custom bone_map JSON or adjust bone naming."
        )
    if raw["unweighted_vertex_count"] > 0:
        warnings.append(f"{raw['unweighted_vertex_count']} vertices have zero/missing skin weights.")

    dims = raw.get("dimensions", {})
    if dims.get("height_m", 0.0) < 0.2 or dims.get("height_m", 0.0) > 5.0:
        warnings.append(f"Unusual character height ({dims.get('height_m')}m); auto-scaling will be applied.")

    status = "ready_rigged" if (not errors and raw["armature_count"] > 0 and cov["is_animatable"]) else (
        "needs_rigging" if (not errors and raw["mesh_count"] > 0) else "invalid"
    )
    return {
        **raw,
        "valid": len(errors) == 0,
        "status": status,
        "errors": errors,
        "warnings": warnings,
        "bone_map": bone_map,
        "mapping_coverage": cov,
        "proportions": props,
        "manual_rigging_required": status == "needs_rigging",
    }
