"""AI Cartoon Studio V29 — Premium Hybrid Cinematic Blender 4.x Cycles CPU Worker.

Combines:
- Crisp inverted-hull cel/ink cartoon outlines (Solidify + backface-culled ink material)
  on stylized V28 characters with satin non-mirror heads & skinned shoulder/hip blend caps.
- Detailed multi-layer abandoned industrial railway yard (gravel ballast, wooden sleepers,
  twin brushed-steel rails, corrugated rusted freight boxcar, steel gantry arches, signal
  lamp, distant smokestacks & golden sunset disc).
- Dynamic 3D VFX animated directly from deterministic v29_vfx.py physics:
  glowing crystalline energy core + counter-rotating rings + dynamic point light,
  expanding shockwave ring, orbiting energy motes, rising dust puffs, and tumbling
  loose crates & barrels.
- Expanded cinematic camera presets: aerial_wide, low_angle_track, reaction_closeup, escape_wide.
- Reliable Intel OIDN detection, material reuse, BVH camera collision, frame-level PNG resume.
"""
from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import v25_blender_worker as v25
import v26_blender_worker as v26
import v28_blender_worker as v28
from v27_camera import avoid_character_occlusion, clamp_camera_to_env, damp_camera_state


def _get_ink_material() -> bpy.types.Material:
    """Create a Cycles-compatible ink outline material: visible ONLY on silhouette camera rays.

    Non-camera rays (shadow, diffuse, glossy) always pass through transparently so the
    inverted-hull Solidify shell never darkens or shadows the inner character mesh.
    """
    name = "V29_InkOutline"
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.use_backface_culling = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    lp = nt.nodes.new("ShaderNodeLightPath")
    trans = nt.nodes.new("ShaderNodeBsdfTransparent")
    ink = nt.nodes.new("ShaderNodeEmission")
    ink.inputs["Color"].default_value = (0.015, 0.016, 0.024, 1.0)
    ink.inputs["Strength"].default_value = 1.0

    # Show ink only when: Is Camera Ray == 1 AND Backfacing == 0
    inv_bf = nt.nodes.new("ShaderNodeMath")
    inv_bf.operation = "SUBTRACT"
    inv_bf.inputs[0].default_value = 1.0
    nt.links.new(geom.outputs["Backfacing"], inv_bf.inputs[1])

    show_ink = nt.nodes.new("ShaderNodeMath")
    show_ink.operation = "MULTIPLY"
    nt.links.new(lp.outputs["Is Camera Ray"], show_ink.inputs[0])
    nt.links.new(inv_bf.outputs["Value"], show_ink.inputs[1])

    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(show_ink.outputs["Value"], mix.inputs["Fac"])
    nt.links.new(trans.outputs["BSDF"], mix.inputs[1])
    nt.links.new(ink.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return m


def _apply_ink_outline(obj: bpy.types.Object, thickness: float = 0.0085, ink_mat: bpy.types.Material = None):
    """Apply clean inverted-hull outline modifier using Solidify + backface culling."""
    if obj.type != "MESH" or obj.data is None:
        return
    if ink_mat is None:
        ink_mat = _get_ink_material()
    if ink_mat.name not in [m.name for m in obj.data.materials if m]:
        obj.data.materials.append(ink_mat)
    mat_idx = len(obj.data.materials) - 1
    mod = obj.modifiers.new("InkOutline", "SOLIDIFY")
    mod.thickness = float(thickness)
    mod.offset = 1.0
    mod.use_flip_normals = True
    mod.material_offset = mat_idx
    mod.use_quality_normals = True


def _apply_character_outlines_v29(char_info: dict, scale: float = 1.0, thickness: float = 0.009):
    """Add crisp stylized ink outlines to all major character silhouette meshes."""
    arm = char_info["armature"]
    ink_mat = _get_ink_material()
    skip_tokens = ("Eye_", "Pupil_", "Brow_", "MouthIn", "MouthOut", "Aglet_", "String_")
    for obj in bpy.data.objects:
        if obj.type != "MESH" or obj.parent != arm:
            continue
        if any(tok in obj.name for tok in skip_tokens):
            continue
        th = thickness * scale * (1.15 if "HeadMesh" in obj.name else 0.92)
        _apply_ink_outline(obj, thickness=th, ink_mat=ink_mat)


def _apply_cel_shading_v29_1(char_info: dict):
    """Upgrade character materials to a genuine Cycles-compatible 3-tone cel-shaded look.

    Uses matte cartoon base + stepped LayerWeight/ColorRamp shadow/midtone/rim separation
    so characters read as crisp illustrated animation while reacting to environment lights.
    """
    arm = char_info["armature"]
    skip_tokens = ("Head", "Hand", "Eye", "Pupil", "Brow", "Mouth", "Aglet", "Str", "InkOutline")
    seen = set()
    for obj in bpy.data.objects:
        if obj.type != "MESH" or obj.parent != arm:
            continue
        for mat in obj.data.materials:
            if mat is None or mat.name in seen or any(t in mat.name for t in skip_tokens):
                continue
            seen.add(mat.name)
            nt = mat.node_tree
            if nt is None:
                continue
            bsdf = nt.nodes.get("Principled BSDF")
            if bsdf is None:
                continue
            base_c = tuple(bsdf.inputs["Base Color"].default_value)
            # Matte velvet cartoon finish (zero plastic glare)
            bsdf.inputs["Roughness"].default_value = 0.90
            if "Specular IOR Level" in bsdf.inputs:
                bsdf.inputs["Specular IOR Level"].default_value = 0.08
            if "Coat Weight" in bsdf.inputs:
                bsdf.inputs["Coat Weight"].default_value = 0.0

            # 3-tone stepped silhouette band (shadow edge -> flat base -> subtle warm rim)
            lw = nt.nodes.new("ShaderNodeLayerWeight")
            lw.inputs["Blend"].default_value = 0.42
            ramp = nt.nodes.new("ShaderNodeValToRGB")
            cr = ramp.color_ramp
            cr.interpolation = "CONSTANT"
            cr.elements[0].position = 0.0
            cr.elements[0].color = (base_c[0], base_c[1], base_c[2], 1.0)
            cr.elements[1].position = 0.62
            cr.elements[1].color = (base_c[0] * 0.72, base_c[1] * 0.72, base_c[2] * 0.78, 1.0)
            e_rim = cr.elements.new(0.84)
            e_rim.color = (min(1.0, base_c[0] * 1.18 + 0.05), min(1.0, base_c[1] * 1.16 + 0.04), min(1.0, base_c[2] * 1.12 + 0.03), 1.0)
            nt.links.new(lw.outputs["Facing"], ramp.inputs["Fac"])
            nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])


def _build_railway_yard_v29(lighting: str = "sunset"):
    """Build detailed abandoned industrial railway yard at sunset with layered depth."""
    world = bpy.data.worlds.new("V29RailwayWorld")
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if lighting == "noir":
        bg.inputs["Color"].default_value = (0.07, 0.10, 0.18, 1.0)
        bg.inputs["Strength"].default_value = 0.58
    else:
        bg.inputs["Color"].default_value = (0.50, 0.25, 0.14, 1.0)
        bg.inputs["Strength"].default_value = 0.78

    # Warm low sunset key sun + cool twilight sky fill + subtle rim separation
    bpy.ops.object.light_add(type="SUN", location=(8.0, -6.5, 5.2))
    sun = bpy.context.active_object
    sun.data.color = (1.0, 0.64, 0.34)
    sun.data.energy = 3.8
    sun.data.angle = math.radians(4.8)
    sun.rotation_euler = (math.radians(66), 0.0, math.radians(48))

    bpy.ops.object.light_add(type="AREA", location=(-6.0, -4.5, 4.8))
    fill = bpy.context.active_object
    fill.data.color = (0.44, 0.60, 0.92)
    fill.data.energy = 110.0
    fill.data.size = 7.0
    fill.rotation_euler = (math.radians(56), 0.0, math.radians(-38))

    bpy.ops.object.light_add(type="AREA", location=(1.5, 5.5, 3.8))
    rim = bpy.context.active_object
    rim.data.color = (1.0, 0.78, 0.52)
    rim.data.energy = 155.0
    rim.data.size = 5.5
    rim.rotation_euler = (math.radians(-64), 0.0, math.radians(172))

    m_gravel = v28._mat_pbr("RY_Gravel", (0.24, 0.21, 0.19), roughness=0.92, bump_strength=0.22, noise_scale=52.0, albedo_var=0.18, rough_var=0.08)
    m_tie = v28._mat_pbr("RY_WoodTie", (0.22, 0.15, 0.10), roughness=0.88, bump_strength=0.16, noise_scale=28.0, albedo_var=0.14)
    m_rail = v28._mat_pbr("RY_RailSteel", (0.58, 0.58, 0.62), metallic=0.88, roughness=0.30, bump_strength=0.03)
    m_rust = v28._mat_pbr("RY_Rust", (0.36, 0.18, 0.12), metallic=0.35, roughness=0.78, bump_strength=0.18, noise_scale=26.0, albedo_var=0.18)
    m_rust_b = v28._mat_pbr("RY_RustTeal", (0.18, 0.28, 0.30), metallic=0.32, roughness=0.74, bump_strength=0.16, noise_scale=24.0, albedo_var=0.16)
    m_conc = v28._mat_pbr("RY_Concrete", (0.34, 0.33, 0.32), roughness=0.82, bump_strength=0.14, noise_scale=28.0, albedo_var=0.14)
    m_gantry = v28._mat_pbr("RY_Gantry", (0.16, 0.17, 0.20), metallic=0.76, roughness=0.46, bump_strength=0.06)
    m_crate = v28._mat_pbr("RY_Crate", (0.48, 0.33, 0.18), roughness=0.86, bump_strength=0.14, noise_scale=30.0, albedo_var=0.12)
    m_barrel = v28._mat_pbr("RY_Barrel", (0.54, 0.24, 0.14), metallic=0.55, roughness=0.58, bump_strength=0.09, albedo_var=0.14)

    # Ground gravel ballast bed & low foreground concrete platform lip
    v25._add_box("BallastBed", (34.0, 18.0, 0.24), m_gravel, (0.0, 0.0, -0.12))
    v25._add_box("PlatformCurb", (28.0, 2.2, 0.26), m_conc, (0.0, 3.6, 0.13), bevel=0.04)

    # Instanced wooden railway sleepers/ties (shared mesh data for fast CPU BVH/memory!)
    tie_mesh_obj = v25._add_box("Tie_0", (0.24, 1.95, 0.08), m_tie, (-12.0, 0.0, 0.02), bevel=0.015)
    tie_data = tie_mesh_obj.data
    for ti in range(1, 34):
        ob = bpy.data.objects.new(f"Tie_{ti}", tie_data)
        ob.location = (-12.0 + ti * 0.74, 0.0, 0.02)
        ob.scale = tie_mesh_obj.scale.copy()
        bpy.context.collection.objects.link(ob)

    # Twin brushed-steel rails
    for ry in (-0.68, 0.68):
        v25._add_box(f"Rail_{ry}", (30.0, 0.075, 0.09), m_rail, (0.0, ry, 0.095), bevel=0.01)

    # Abandoned corrugated freight boxcar behind the track (midground depth!)
    v25._add_box("BoxcarBody", (6.8, 2.5, 2.6), m_rust_b, (4.8, 4.6, 1.65), bevel=0.05)
    v25._add_box("BoxcarRoof", (7.0, 2.65, 0.18), m_rust, (4.8, 4.6, 3.02), bevel=0.04)
    v25._add_box("BoxcarDoor", (1.6, 0.14, 2.1), m_rust, (4.2, 3.32, 1.55), bevel=0.02)
    for rx in (-2.8, -1.8, -0.8, 1.6, 2.6):
        v25._add_box(f"BoxRib_{rx}", (0.10, 0.08, 2.4), m_gantry, (4.8 + rx, 3.33, 1.62))

    # Secondary rusted shipping container far left
    v25._add_box("ContainerL", (5.2, 2.3, 2.35), m_rust, (-6.2, 5.2, 1.18), bevel=0.04)

    # Overhead industrial steel gantry arches + overhead cable
    for gx in (-5.2, 3.2):
        v25._add_box(f"GantryP1_{gx}", (0.24, 0.24, 5.6), m_gantry, (gx, -2.6, 2.8))
        v25._add_box(f"GantryP2_{gx}", (0.24, 0.24, 5.6), m_gantry, (gx, 3.2, 2.8))
        v25._add_box(f"GantryTop_{gx}", (0.28, 6.2, 0.26), m_gantry, (gx, 0.3, 5.55))
    v25._add_cyl("OverheadCable", 0.022, 28.0, m_gantry, (0.0, 0.3, 5.15), rot=(0.0, math.pi * 0.5, 0.0), verts=8)

    # Warm amber yard signal lamp
    v25._add_cyl("SignalPole", 0.06, 3.2, m_gantry, (-1.8, 2.4, 1.6), verts=10)
    v25._add_box("SignalBox", (0.26, 0.24, 0.52), m_gantry, (-1.8, 2.4, 3.1), bevel=0.03)
    v25._add_uv_sphere("SignalGlow", 0.09, 12, 10, v28._mat_pbr("RY_SigGlow", (1.0, 0.62, 0.16), emission=7.5, bump_strength=0.0), (-1.8, 2.26, 3.16))

    # Distant industrial silhouettes & golden low sunset disc
    v25._add_uv_sphere("SunsetDisc", 3.2, 28, 20, v28._mat_pbr("RY_Sun", (1.0, 0.72, 0.38), emission=3.6, bump_strength=0.0), (2.2, 24.0, 4.0))
    rng = random.Random(29)
    for i in range(-6, 7):
        bh = 2.4 + rng.random() * 4.8
        bw = 1.6 + rng.random() * 1.4
        v25._add_box(f"IndBld_{i}", (bw, 2.0, bh), v28._mat_pbr(f"RY_BldM_{i}", (0.12, 0.11, 0.14), roughness=0.92, bump_strength=0.06), (i * 2.4, 13.0 + rng.random() * 1.8, bh * 0.5 - 0.5))
        if i % 3 == 0:
            v25._add_cyl(f"Stack_{i}", 0.22, bh + 2.8, m_gantry, (i * 2.4 + 0.5, 13.8, (bh + 2.8) * 0.5), verts=12)

    # Create animated loose debris props (positions driven by v29_vfx.simulate_debris_v29)
    debris_objs = {}
    debris_defs = [
        ("CrateA", "box", (0.52, 0.52, 0.52), m_crate),
        ("CrateB", "box", (0.44, 0.44, 0.44), m_crate),
        ("BarrelA", "cyl", (0.28, 0.72), m_barrel),
        ("BarrelB", "cyl", (0.26, 0.68), m_barrel),
        ("RubbleA", "box", (0.30, 0.26, 0.24), m_conc),
        ("RubbleB", "box", (0.26, 0.24, 0.22), m_conc),
    ]
    for name, kind, dims, mat in debris_defs:
        if kind == "box":
            ob = v25._add_box(name, dims, mat, (0.0, 0.0, dims[2] * 0.5), bevel=0.03)
        else:
            ob = v25._add_cyl(name, dims[0], dims[1], mat, (0.0, 0.0, dims[1] * 0.5), verts=16)
        debris_objs[name] = ob
    return debris_objs


def _create_energy_vfx_rig_v29(source_pos):
    """Create glowing crystalline energy core, 2 spinning rings, shockwave torus, point light, motes & dust."""
    sx, sy, sz = source_pos
    m_core = v28._mat_pbr("V29_CoreMat", (0.28, 0.88, 1.0), roughness=0.10, emission=5.0, bump_strength=0.0)
    m_ring = v28._mat_pbr("V29_RingMat", (0.55, 0.92, 1.0), roughness=0.18, emission=3.8, bump_strength=0.0)
    m_sw = bpy.data.materials.new("V29_ShockMat")
    m_sw.use_nodes = True
    sw_nt = m_sw.node_tree
    for n in list(sw_nt.nodes):
        sw_nt.nodes.remove(n)
    sw_out = sw_nt.nodes.new("ShaderNodeOutputMaterial")
    sw_trans = sw_nt.nodes.new("ShaderNodeBsdfTransparent")
    sw_em = sw_nt.nodes.new("ShaderNodeEmission")
    sw_em.inputs["Color"].default_value = (0.65, 0.94, 1.0, 1.0)
    sw_em.inputs["Strength"].default_value = 6.0
    sw_mix = sw_nt.nodes.new("ShaderNodeMixShader")
    sw_mix.inputs["Fac"].default_value = 0.0
    sw_nt.links.new(sw_trans.outputs["BSDF"], sw_mix.inputs[1])
    sw_nt.links.new(sw_em.outputs["Emission"], sw_mix.inputs[2])
    sw_nt.links.new(sw_mix.outputs["Shader"], sw_out.inputs["Surface"])
    m_dust = v28._mat_pbr("V29_DustMat", (0.58, 0.44, 0.34), roughness=0.95, bump_strength=0.10)

    core = v25._add_uv_sphere("EnergyCore", 1.0, 24, 16, m_core, (sx, sy, sz), (0.26, 0.26, 0.32))
    bpy.ops.mesh.primitive_torus_add(major_radius=0.52, minor_radius=0.028, location=(sx, sy, sz))
    ring_a = bpy.context.active_object; ring_a.name = "EnergyRingA"; ring_a.data.materials.append(m_ring)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.68, minor_radius=0.022, location=(sx, sy, sz))
    ring_b = bpy.context.active_object; ring_b.name = "EnergyRingB"; ring_b.data.materials.append(m_ring)

    bpy.ops.mesh.primitive_torus_add(major_radius=1.0, minor_radius=0.06, location=(sx, sy, 0.24))
    shock = bpy.context.active_object; shock.name = "ShockwaveRing"; shock.data.materials.append(m_sw)

    bpy.ops.object.light_add(type="POINT", location=(sx, sy, sz))
    e_light = bpy.context.active_object; e_light.name = "EnergyPointLight"
    e_light.data.color = (0.35, 0.85, 1.0)
    e_light.data.energy = 100.0
    e_light.data.shadow_soft_size = 0.45

    motes = []
    for i in range(10):
        mt = v25._add_uv_sphere(f"Mote_{i}", 0.048, 10, 8, m_ring, (sx, sy, sz))
        motes.append(mt)

    dust_puffs = []
    for i in range(6):
        ang = i * (math.tau / 6.0)
        dp = v25._add_uv_sphere(f"Dust_{i}", 0.35, 12, 10, m_dust, (sx + math.cos(ang) * 1.4, sy + math.sin(ang) * 1.4, -2.0))
        dust_puffs.append((dp, ang))

    return {
        "core": core, "core_mat": m_core,
        "ring_a": ring_a, "ring_b": ring_b,
        "shock": shock, "shock_mat": m_sw, "shock_mix": sw_mix,
        "light": e_light, "motes": motes, "dust": dust_puffs,
    }


def _compute_camera_v29(stype: str, cp: list, sp_i: int, ls_i: int, shot_u: float, source_pos):
    """V29 extended cinematic camera presets with purposeful framing & story focus."""
    hd = v25._v(cp[sp_i]["head"])
    root = v25._v(cp[sp_i]["hip"])
    hy = float(cp[sp_i].get("head_yaw", cp[sp_i].get("yaw", 0.0)))
    fwd = Vector((math.cos(hy), math.sin(hy), 0.0))
    right = Vector((math.sin(hy), -math.cos(hy), 0.0))
    sp = Vector(source_pos)

    if stype == "aerial_wide":
        pos = Vector((root.x - 4.2 + shot_u * 2.2, -7.8, 4.4 - shot_u * 0.6))
        tgt = Vector((root.x + 1.0, 0.3, 1.15))
    elif stype == "low_angle_track":
        pos = Vector((root.x - 2.4 + shot_u * 0.6, -3.9, 0.72))
        tgt = Vector((root.x + 0.8, 0.1, 1.18))
    elif stype == "reaction_closeup":
        pos = hd + fwd * 1.55 + right * 0.62 + Vector((0.0, 0.0, 0.05))
        tgt = hd.lerp(sp, 0.16) + Vector((0.0, 0.0, -0.02))
    elif stype == "escape_wide":
        pos = Vector((root.x + 2.8, -6.6 + shot_u * 0.8, 1.85))
        tgt = root.lerp(sp, 0.25) + Vector((0.0, 0.0, 0.35))
    else:
        return v26.compute_camera_pose_v26(stype, cp, sp_i, ls_i, shot_u=shot_u)
    pos.z = max(0.45, pos.z)
    return pos, tgt


def main():
    argv = sys.argv
    if "--" not in argv:
        raise SystemExit("Usage: blender --background --python v29_blender_worker.py -- --job job.json")
    job_path = argv[argv.index("--") + 2]
    job = json.loads(Path(job_path).read_text(encoding="utf-8"))

    v28._MAT_CACHE.clear()
    v25._clear_scene()
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = int(job.get("samples", 16))
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = float(job.get("adaptive_threshold", 0.03))
    scene.cycles.sample_clamp_direct = 10.0
    scene.cycles.sample_clamp_indirect = 5.0
    scene.render.use_persistent_data = True
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.render.use_motion_blur = bool(job.get("motion_blur", False))
    scene.render.motion_blur_shutter = 0.22

    try:
        scene.cycles.denoiser = "OPENIMAGEDENOISE"
        scene.cycles.use_denoising = True
        denoiser = "OPENIMAGEDENOISE"
    except (TypeError, ValueError, RuntimeError):
        scene.cycles.use_denoising = False
        denoiser = "unavailable"
    Path(job["frames_prefix"]).parent.joinpath("render_info.json").write_text(
        json.dumps({"denoiser": denoiser, "blender_version": bpy.app.version_string}),
        encoding="utf-8",
    )

    scene.render.resolution_x = int(job["width"])
    scene.render.resolution_y = int(job["height"])
    scene.render.resolution_percentage = 100
    scene.render.fps = int(job["fps"])
    scene.frame_start = 1
    scene.frame_end = len(job["poses_per_frame"])
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = str(job["frames_prefix"])
    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
        scene.view_settings.exposure = float(job.get("exposure", 0.0))
    except Exception:
        scene.view_settings.view_transform = "Filmic"

    env_name = job.get("environment", "railway_yard")
    debris_objs = {}
    if env_name == "railway_yard":
        debris_objs = _build_railway_yard_v29(job.get("grade", "sunset"))
    else:
        v28._build_environment_v28(env_name, job.get("grade", "sunset"))
    collision_tree = v25.build_environment_collision_tree()

    vfx_data = job.get("vfx")
    vfx_rig = None
    source_pos = tuple(vfx_data["source_pos"]) if vfx_data else (1.8, 0.0, 0.88)
    if vfx_data:
        vfx_rig = _create_energy_vfx_rig_v29(source_pos)

    rest_frames = job["poses_per_frame"][0]
    chars = []
    use_outlines = bool(job.get("cel_outlines", True))
    for ci, prof in enumerate(job["profiles"]):
        if prof.get("glb_path") and Path(prof["glb_path"]).is_file():
            ch = v25._import_and_retarget_glb_character(prof["glb_path"], prof)
        else:
            ch = v28._create_rigged_character_v28(prof, rest_frames[ci], ci)
            if use_outlines:
                _apply_cel_shading_v29_1(ch)
                _apply_character_outlines_v29(ch, scale=float(prof.get("scale", 1.0)))
        chars.append(ch)

    cam_data = bpy.data.cameras.new("MainCam")
    cam_data.lens = 38.0
    cam_data.clip_start = 0.08
    cam_data.dof.use_dof = bool(job.get("use_dof", True))
    cam_data.dof.aperture_fstop = float(job.get("fstop", 9.0))
    cam_obj = bpy.data.objects.new("MainCam", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    shots = job["shots"]
    fps = float(job["fps"])
    dt = 1.0 / max(fps, 1.0)
    prev_pos, prev_tgt, prev_shot_idx = None, None, -1

    for fi, cp in enumerate(job["poses_per_frame"]):
        bf = fi + 1
        t = fi / fps
        for ci, c_obj in enumerate(chars):
            v25._keyframe_armature_pose(c_obj, cp[ci], bf)

        # Animate deterministic debris & VFX
        if vfx_data and debris_objs:
            for item in vfx_data["debris"][fi]:
                ob = debris_objs.get(item["name"])
                if ob:
                    ob.location = item["pos"]
                    ob.rotation_euler = item["rot"]
                    ob.keyframe_insert(data_path="location", frame=bf)
                    ob.keyframe_insert(data_path="rotation_euler", frame=bf)

        if vfx_rig and vfx_data:
            en = vfx_data["energy"][fi]
            sw = vfx_data["shockwave"][fi]
            core = vfx_rig["core"]
            core.scale = (en["radius"], en["radius"], en["radius"] * 1.2)
            core.keyframe_insert(data_path="scale", frame=bf)
            bsdf = vfx_rig["core_mat"].node_tree.nodes.get("Principled BSDF")
            if bsdf and "Emission Strength" in bsdf.inputs:
                bsdf.inputs["Emission Strength"].default_value = float(en["emission"])
                bsdf.inputs["Emission Strength"].keyframe_insert(data_path="default_value", frame=bf)
                bsdf.inputs["Emission Color"].default_value = (*en["color"], 1.0)
                bsdf.inputs["Emission Color"].keyframe_insert(data_path="default_value", frame=bf)
            vfx_rig["ring_a"].rotation_euler = (0.6, en["ring_angle_a"], en["ring_angle_b"] * 0.4)
            vfx_rig["ring_a"].keyframe_insert(data_path="rotation_euler", frame=bf)
            vfx_rig["ring_b"].rotation_euler = (en["ring_angle_b"], -0.5, en["ring_angle_a"] * 0.6)
            vfx_rig["ring_b"].keyframe_insert(data_path="rotation_euler", frame=bf)
            vfx_rig["light"].data.energy = float(en["light_energy"])
            vfx_rig["light"].data.color = tuple(en["color"])
            vfx_rig["light"].data.keyframe_insert(data_path="energy", frame=bf)
            vfx_rig["light"].data.keyframe_insert(data_path="color", frame=bf)

            shock = vfx_rig["shock"]
            smix = vfx_rig["shock_mix"]
            if sw["active"]:
                shock.scale = (sw["radius"], sw["radius"], max(0.3, sw["thickness"] * 8.0))
                shock.location = (source_pos[0], source_pos[1], 0.24)
                smix.inputs["Fac"].default_value = float(sw["alpha"])
            else:
                shock.scale = (0.01, 0.01, 0.01)
                shock.location = (source_pos[0], source_pos[1], -5.0)
                smix.inputs["Fac"].default_value = 0.0
            smix.inputs["Fac"].keyframe_insert(data_path="default_value", frame=bf)
            shock.keyframe_insert(data_path="scale", frame=bf)
            shock.keyframe_insert(data_path="location", frame=bf)

            for mi, mt in enumerate(vfx_rig["motes"]):
                mt.location = vfx_data["motes"][fi][mi]
                mt.keyframe_insert(data_path="location", frame=bf)

            for di, (dp, ang) in enumerate(vfx_rig["dust"]):
                if sw["active"] and sw["dust_height"] > 0.05:
                    rr = 0.8 + sw["radius"] * 0.48
                    dp.location = (source_pos[0] + math.cos(ang) * rr, source_pos[1] + math.sin(ang) * rr, sw["dust_height"] * 0.65)
                    ds = 0.45 + sw["dust_height"] * 0.72
                    dp.scale = (ds, ds, ds * 0.65)
                else:
                    dp.location = (source_pos[0], source_pos[1], -5.0)
                    dp.scale = (0.05, 0.05, 0.05)
                dp.keyframe_insert(data_path="location", frame=bf)
                dp.keyframe_insert(data_path="scale", frame=bf)

        shot_idx = len(shots) - 1
        for si, sh in enumerate(shots):
            if sh["start"] <= t <= sh["end"]:
                shot_idx = si
                break
        sh = shots[shot_idx]
        stype = sh["type"]
        sdur = max(1e-4, float(sh["end"]) - float(sh["start"]))
        shot_u = (t - float(sh["start"])) / sdur
        sp_name = sh.get("speaker")
        sp_i = next((i for i, pf in enumerate(job["profiles"]) if pf["id"] == sp_name), 0)
        ls_i = (1 - sp_i) if len(cp) >= 2 else sp_i
        target_i = ls_i if stype == "reaction_listener" else sp_i

        raw_pos, raw_tgt = _compute_camera_v29(stype, cp, sp_i, ls_i, shot_u=shot_u, source_pos=source_pos)
        safe_pos = clamp_camera_to_env((raw_pos.x, raw_pos.y, raw_pos.z), env_name)
        safe_pos = avoid_character_occlusion(safe_pos, (raw_tgt.x, raw_tgt.y, raw_tgt.z), cp, target_i, env_name=env_name)
        is_hard_cut = (shot_idx != prev_shot_idx)

        damped_pos, damped_tgt = damp_camera_state(
            prev_pos, prev_tgt,
            safe_pos, (raw_tgt.x, raw_tgt.y, raw_tgt.z),
            dt=dt, is_hard_cut=is_hard_cut,
        )
        pos_v, tgt_v = Vector(damped_pos), Vector(damped_tgt)
        # Controlled decaying impact camera shake synced to the shockwave pulse
        if vfx_data:
            p_age = t - float(vfx_data.get("pulse_time", 9999.0))
            if 0.0 <= p_age < 0.55:
                amp = 0.09 * math.exp(-p_age * 5.2)
                pos_v.x += amp * math.sin(p_age * 46.0)
                pos_v.z += amp * 0.7 * math.cos(p_age * 58.0)
        pos_v, lens_scale = v25.avoid_camera_obstruction(pos_v, tgt_v, collision_tree)
        damped_pos = (pos_v.x, pos_v.y, pos_v.z)
        prev_pos, prev_tgt, prev_shot_idx = damped_pos, damped_tgt, shot_idx

        cam_data.lens = max(18.0, 38.0 * lens_scale)
        cam_data.keyframe_insert(data_path="lens", frame=bf)
        cam_obj.location = pos_v
        cam_obj.rotation_euler = (tgt_v - pos_v).to_track_quat("-Z", "Y").to_euler()
        cam_data.dof.focus_distance = max(0.8, (tgt_v - pos_v).length)
        cam_data.dof.keyframe_insert(data_path="focus_distance", frame=bf)
        cam_obj.keyframe_insert(data_path="location", frame=bf)
        cam_obj.keyframe_insert(data_path="rotation_euler", frame=bf)

    render_frames = job.get("render_frames")
    if render_frames and len(render_frames) < len(job["poses_per_frame"]):
        base_prefix = str(job["frames_prefix"])
        for bf in render_frames:
            scene.frame_set(int(bf))
            scene.render.filepath = f"{base_prefix}{int(bf):04d}.png"
            bpy.ops.render.render(write_still=True)
    else:
        bpy.ops.render.render(animation=True)


if __name__ == "__main__":
    main()
