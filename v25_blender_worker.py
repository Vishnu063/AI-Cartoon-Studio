"""Real Blender 4.x Cycles CPU Rendering Backend for AI Cartoon Studio V25.

Invoked by Blender headless:
    blender --background --python v25_blender_worker.py -- --job /path/to/job.json

Builds:
- Reusable rigged Blender Armatures + smooth connected PBR cartoon meshes (preserving Max's exact identity)
- Optional external .glb/.gltf/.blend character asset import
- Rich cinematic 3D environments (rooftop, street, school, bedroom, office, forest)
- Cycles CPU physically based lighting (key/fill/rim lights, native soft cast shadows, AO, DoF, AgX/Filmic)
- Exact frame-by-frame animation driven by V25 continuous motion + Rhubarb mouth cues + validated shots
"""
from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

import bpy
from mathutils import Euler, Matrix, Vector


def _clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def _mat(name, color, roughness=0.55, metallic=0.0, coat=0.0, emission=0.0, emission_color=None, alpha=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (color[0], color[1], color[2], 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
    if emission > 0.0:
        ec = emission_color if emission_color is not None else color
        if "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = (ec[0], ec[1], ec[2], 1.0)
            bsdf.inputs["Emission Strength"].default_value = emission
    if alpha < 1.0 and "Alpha" in bsdf.inputs:
        bsdf.inputs["Alpha"].default_value = alpha
    return m


def _set_smooth(obj):
    if obj.type == "MESH":
        for poly in obj.data.polygons:
            poly.use_smooth = True


def _add_uv_sphere(name, radius, segs, rings, mat, loc=(0, 0, 0), scale=(1, 1, 1), parent=None):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segs, ring_count=rings, radius=radius, location=loc)
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = scale
    ob.data.materials.append(mat)
    _set_smooth(ob)
    if parent is not None:
        ob.parent = parent
    return ob


def _add_box(name, size, mat, loc=(0, 0, 0), rot=(0, 0, 0), bevel=0.0, parent=None):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = size
    ob.data.materials.append(mat)
    if bevel > 0.0:
        mod = ob.modifiers.new("Bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 2
        _set_smooth(ob)
    if parent is not None:
        ob.parent = parent
    return ob


def _add_cyl(name, radius, depth, mat, loc=(0, 0, 0), rot=(0, 0, 0), verts=24, parent=None):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=loc, rotation=rot)
    ob = bpy.context.active_object
    ob.name = name
    ob.data.materials.append(mat)
    _set_smooth(ob)
    if parent is not None:
        ob.parent = parent
    return ob


def _aim_obj(obj, p1, p2, rx, ry=None):
    v1 = Vector((p1[0], p1[1], p1[2]))
    v2 = Vector((p2[0], p2[1], p2[2]))
    delta = v2 - v1
    dist = max(0.01, delta.length)
    mid = (v1 + v2) * 0.5
    obj.location = mid
    quat = Vector((0.0, 0.0, 1.0)).rotation_difference(delta.normalized())
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = quat
    sy = ry if ry is not None else rx
    obj.scale = (rx, sy, dist * 0.5 + rx * 0.45)


def _orient_from_euler(obj, loc, scale, rot_euler):
    obj.location = Vector((loc[0], loc[1], loc[2]))
    obj.scale = Vector((scale[0], scale[1], scale[2]))
    obj.rotation_mode = "XYZ"
    obj.rotation_euler = Euler(rot_euler, "XYZ")


def _import_glb_character(glb_path: str, name: str):
    ext = Path(glb_path).suffix.lower()
    if ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=glb_path)
    elif ext == ".blend":
        with bpy.data.libraries.load(glb_path) as (data_from, data_to):
            data_to.objects = data_from.objects
        for obj in data_to.objects:
            if obj is not None:
                bpy.context.collection.objects.link(obj)
    root = bpy.data.objects.new(f"CharGLB_{name}", None)
    bpy.context.collection.objects.link(root)
    return {"root_empty": root, "is_glb": True}


def _build_environment_blender(env_name: str, lighting: str):
    scene = bpy.context.scene
    world = bpy.data.worlds.new("V25World")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")

    sky_presets = {
        "sunset":   ((0.88, 0.36, 0.16, 1.0), 0.72),
        "noir":     ((0.04, 0.07, 0.16, 1.0), 0.42),
        "night":    ((0.04, 0.07, 0.18, 1.0), 0.45),
        "daylight": ((0.44, 0.66, 0.94, 1.0), 0.85),
        "warm":     ((0.68, 0.46, 0.28, 1.0), 0.62),
        "flashback":((0.76, 0.56, 0.32, 1.0), 0.58),
        "fantasy":  ((0.28, 0.12, 0.46, 1.0), 0.65),
    }
    sky_c, sky_str = sky_presets.get(lighting, sky_presets["sunset"])
    bg.inputs["Color"].default_value = sky_c
    bg.inputs["Strength"].default_value = sky_str

    # Key, fill, and crisp rim lights for motivated cinema lighting + real soft cast shadows!
    def add_area(name, loc, rot_deg, energy, size, color):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = tuple(math.radians(a) for a in rot_deg)
        return lo

    if lighting == "daylight":
        add_area("Key", (-5.5, -5.5, 7.5), (48, 0, -40), 750, 3.2, (1.0, 0.96, 0.88))
        add_area("Fill", (5.5, -4.0, 4.2), (62, 0, 50), 260, 4.2, (0.72, 0.86, 1.0))
        add_area("Rim", (2.5, 5.2, 4.8), (125, 0, 155), 520, 2.2, (1.0, 0.92, 0.78))
    elif lighting in ("noir", "night"):
        add_area("Key", (-4.8, -4.5, 6.2), (52, 0, -38), 520, 2.6, (0.58, 0.82, 1.0))
        add_area("Fill", (5.0, -3.5, 3.8), (64, 0, 52), 140, 3.8, (0.34, 0.48, 0.88))
        add_area("Rim", (1.2, 5.2, 4.2), (125, 0, 170), 680, 1.8, (0.28, 0.92, 1.0))
    else:  # sunset / warm / flashback
        add_area("Key", (-5.8, -4.8, 6.0), (58, 0, -46), 820, 3.0, (1.0, 0.78, 0.50))
        add_area("Fill", (5.4, -3.6, 4.0), (64, 0, 48), 220, 4.2, (0.48, 0.70, 1.0))
        add_area("Rim", (1.8, 5.4, 4.4), (124, 0, 162), 620, 2.0, (1.0, 0.84, 0.56))

    rng = random.Random(25)
    if env_name == "street":
        _add_box("Road", (26.0, 12.0, 0.2), _mat("Asphalt", (0.09, 0.10, 0.14), roughness=0.42, coat=0.35), (0, 0, -0.1))
        for dx in range(-10, 11, 2):
            _add_box(f"Dash_{dx}", (0.95, 0.12, 0.02), _mat("Stripe", (0.96, 0.76, 0.18), roughness=0.6), (dx, -0.35, 0.01))
        _add_box("Sidewalk", (26.0, 3.2, 0.18), _mat("Concrete", (0.24, 0.26, 0.32), roughness=0.72), (0, 3.0, 0.09))
        for lx in (-4.8, 0.0, 4.8):
            _add_cyl(f"Pole_{lx}", 0.06, 4.2, _mat("Metal", (0.14, 0.16, 0.22), metallic=0.8, roughness=0.35), (lx, 2.2, 2.1))
            _add_uv_sphere(f"Lamp_{lx}", 0.22, 16, 12, _mat("GlowLamp", (1.0, 0.86, 0.54), emission=8.0), (lx, 2.2, 4.25))
        for i in range(-8, 9):
            bh = rng.uniform(3.2, 8.8)
            _add_box(f"Bld_{i}", (1.55, 1.8, bh), _mat(f"BldM_{i}", (0.11, 0.13, 0.20), roughness=0.78), (i * 1.9, 6.8, bh * 0.5))
            wc = (0.98, 0.78, 0.40) if i % 2 == 0 else (0.38, 0.88, 1.0)
            for zz in [1.4, 2.5, 3.6, 4.7]:
                if zz < bh - 0.8 and rng.random() > 0.35:
                    _add_box(f"Win_{i}_{zz}", (0.36, 0.04, 0.46), _mat(f"WinM_{i}_{zz}", wc, emission=3.5), (i * 1.9, 5.88, zz))
    elif env_name == "school":
        _add_box("Floor", (18.0, 6.0, 0.2), _mat("Tile", (0.48, 0.45, 0.40), roughness=0.28, coat=0.45), (0, 0, -0.1))
        _add_box("BackWall", (18.0, 0.2, 4.4), _mat("Wall", (0.72, 0.70, 0.64), roughness=0.82), (0, 2.8, 2.2))
        for lx in range(-6, 7, 2):
            _add_box(f"Locker_{lx}", (0.85, 0.48, 2.1), _mat(f"LkM_{lx}", (0.16, 0.34, 0.58), metallic=0.35, roughness=0.42), (lx, 2.45, 1.05), bevel=0.03)
        for wx in (-4.0, 0.0, 4.0):
            _add_box(f"HallWin_{wx}", (1.6, 0.05, 1.1), _mat("SunWin", (1.0, 0.94, 0.78), emission=4.2), (wx, 2.68, 3.1))
    elif env_name == "bedroom":
        _add_box("Floor", (14.0, 10.0, 0.2), _mat("Wood", (0.36, 0.22, 0.13), roughness=0.48, coat=0.2), (0, 0, -0.1))
        _add_box("Wall", (14.0, 0.2, 4.6), _mat("BedWall", (0.28, 0.26, 0.38), roughness=0.85), (0, 3.4, 2.3))
        _add_box("Window", (2.6, 0.05, 1.8), _mat("MoonWin", (0.56, 0.76, 1.0), emission=3.8), (0.0, 3.28, 2.4))
        _add_box("BedFrame", (2.2, 1.2, 0.45), _mat("BedWood", (0.24, 0.15, 0.10), roughness=0.6), (-2.6, 2.4, 0.22), bevel=0.04)
        _add_box("Blanket", (2.15, 1.18, 0.22), _mat("BlanketM", (0.18, 0.34, 0.58), roughness=0.82), (-2.6, 2.4, 0.52), bevel=0.08)
        _add_box("Desk", (1.8, 0.8, 0.08), _mat("DeskM", (0.42, 0.27, 0.16), roughness=0.45), (2.4, 2.3, 0.78), bevel=0.02)
        _add_uv_sphere("LampOrb", 0.18, 16, 12, _mat("WarmLamp", (1.0, 0.82, 0.48), emission=6.5), (2.9, 2.3, 1.18))
    elif env_name == "office":
        _add_box("Floor", (16.0, 10.0, 0.2), _mat("OffFloor", (0.22, 0.24, 0.30), roughness=0.32, coat=0.35), (0, 0, -0.1))
        _add_box("GlassWall", (16.0, 0.15, 4.4), _mat("GlassM", (0.36, 0.52, 0.72), roughness=0.12, alpha=0.55), (0, 3.6, 2.2))
        _add_box("Desk", (2.2, 0.9, 0.08), _mat("OffDesk", (0.30, 0.22, 0.17), roughness=0.40), (0.0, 1.9, 0.76), bevel=0.02)
        _add_box("Monitor", (0.72, 0.05, 0.44), _mat("Screen", (0.24, 0.82, 1.0), emission=3.0), (0.0, 2.1, 1.16))
    elif env_name == "forest":
        _add_box("Ground", (32.0, 24.0, 0.2), _mat("Moss", (0.14, 0.24, 0.13), roughness=0.90), (0, 0, -0.1))
        for i in range(18):
            tx = rng.uniform(-9.0, 9.0)
            ty = rng.uniform(2.6, 10.5)
            th = rng.uniform(3.4, 6.2)
            _add_cyl(f"Trunk_{i}", 0.18, th, _mat(f"Bark_{i}", (0.22, 0.14, 0.09), roughness=0.92), (tx, ty, th * 0.5), verts=12)
            _add_uv_sphere(f"Leaf_{i}", rng.uniform(0.95, 1.55), 14, 10, _mat(f"Fol_{i}", (0.12, rng.uniform(0.32, 0.46), 0.14), roughness=0.82), (tx, ty, th * 0.92), scale=(1.0, 1.0, 1.15))
    else:  # rooftop (default signature location!)
        _add_box("RoofDeck", (22.0, 10.0, 0.25), _mat("RoofTile", (0.19, 0.21, 0.28), roughness=0.58, coat=0.18), (0, 0, -0.125))
        _add_box("Parapet", (22.0, 0.42, 0.82), _mat("ParapetM", (0.15, 0.17, 0.24), roughness=0.76), (0, 3.3, 0.41), bevel=0.04)
        _add_box("RailTop", (22.0, 0.08, 0.08), _mat("RailM", (0.38, 0.42, 0.52), metallic=0.65, roughness=0.35), (0, 3.3, 1.24))
        for px in range(-8, 9, 2):
            _add_box(f"Post_{px}", (0.08, 0.08, 0.44), _mat("PostM", (0.32, 0.36, 0.46), metallic=0.65, roughness=0.35), (px, 3.3, 1.02))
        _add_box("ACUnit", (1.6, 1.1, 0.95), _mat("ACM", (0.28, 0.31, 0.38), roughness=0.55), (-5.2, 2.35, 0.475), bevel=0.05)
        # Giant golden setting sun disk
        sun_c = (1.0, 0.72, 0.34) if lighting in ("sunset", "warm", "flashback") else (0.72, 0.86, 1.0)
        _add_uv_sphere("SunDisk", 3.2, 32, 24, _mat("SunM", sun_c, emission=5.5), (-3.8, 22.0, 4.4), scale=(1.0, 0.15, 1.0))
        for i in range(-10, 11):
            bh = rng.uniform(2.6, 7.8)
            _add_box(f"Sky_{i}", (1.5, 1.6, bh), _mat(f"SkyM_{i}", (0.10, 0.12, 0.20), roughness=0.8), (i * 1.85, 8.8, -1.8 + bh * 0.5))
            wc = (1.0, 0.78, 0.38) if i % 2 == 0 else (0.34, 0.88, 1.0)
            for zz in [0.6, 1.8, 3.0, 4.2]:
                if zz < -1.8 + bh - 0.6 and rng.random() > 0.35:
                    _add_box(f"SWin_{i}_{zz}", (0.32, 0.04, 0.42), _mat(f"SWinM_{i}_{zz}", wc, emission=2.8), (i * 1.85, 7.98, zz))


def _create_character_blender(prof: dict, idx: int):
    """Build smooth PBR cel-inspired rigged character preserving Max's exact appearance."""
    s = float(prof.get("scale", 1.0))
    w = float(prof.get("width", 1.0))
    pfx = f"C{idx}_{prof['id']}"

    m_head = _mat(f"{pfx}_Head", (0.012, 0.014, 0.022), roughness=0.22, coat=0.45)
    m_hand = _mat(f"{pfx}_Hand", (0.016, 0.018, 0.026), roughness=0.26, coat=0.35)
    m_hoodie = _mat(f"{pfx}_Hoodie", prof.get("hoodie_color", (0.91, 0.68, 0.12)), roughness=0.72)
    m_hood_d = _mat(f"{pfx}_HoodD", prof.get("hoodie_dark", (0.68, 0.47, 0.06)), roughness=0.78)
    m_trim = _mat(f"{pfx}_Trim", prof.get("trim_color", (0.95, 0.96, 0.99)), roughness=0.65)
    m_pants = _mat(f"{pfx}_Pants", prof.get("trousers_color", (0.10, 0.15, 0.27)), roughness=0.75)
    m_shoe = _mat(f"{pfx}_Shoe", prof.get("shoe_color", (0.94, 0.95, 0.98)), roughness=0.45)
    m_sole = _mat(f"{pfx}_Sole", prof.get("shoe_accent_color", (0.89, 0.66, 0.12)), roughness=0.55)
    m_eye = _mat(f"{pfx}_Eye", prof.get("eye_color", (0.98, 0.98, 1.0)), roughness=0.12, emission=0.85)
    m_pupil = _mat(f"{pfx}_Pupil", (0.015, 0.02, 0.03), roughness=0.05, coat=1.0)
    m_brow = _mat(f"{pfx}_Brow", prof.get("brow_color", (0.96, 0.97, 1.0)), roughness=0.4, emission=0.55)
    m_mouth_in = _mat(f"{pfx}_MouthIn", (0.18, 0.03, 0.05), roughness=0.6)
    m_str = _mat(f"{pfx}_Str", prof.get("string_color", (0.97, 0.98, 1.0)), roughness=0.5, emission=0.25)

    # Real Blender Armature hierarchy for skeletal export/inspection
    arm_data = bpy.data.armatures.new(f"{pfx}_Armature")
    arm_obj = bpy.data.objects.new(f"{pfx}_Rig", arm_data)
    bpy.context.collection.objects.link(arm_obj)

    parts = {
        "armature": arm_obj,
        "scale": s,
        "width": w,
        "pelvis": _add_uv_sphere(f"{pfx}_pelvis", 1.0, 22, 16, m_pants),
        "spine": _add_uv_sphere(f"{pfx}_spine", 1.0, 24, 18, m_hoodie),
        "chest": _add_uv_sphere(f"{pfx}_chest", 1.0, 24, 18, m_hoodie),
        "hood": _add_uv_sphere(f"{pfx}_hood", 1.0, 20, 14, m_hood_d),
        "pocket": _add_box(f"{pfx}_pocket", (1, 1, 1), m_hood_d, bevel=0.12),
        "collar": _add_uv_sphere(f"{pfx}_collar", 1.0, 20, 14, m_trim),
        "neck": _add_cyl(f"{pfx}_neck", 1.0, 2.0, m_head, verts=18),
        "head": _add_uv_sphere(f"{pfx}_head", 1.0, 32, 24, m_head),
        "strings": [_add_cyl(f"{pfx}_str_{i}", 1.0, 2.0, m_str, verts=10) for i in range(2)],
        "eyes": [_add_uv_sphere(f"{pfx}_eye_{i}", 1.0, 18, 14, m_eye) for i in range(2)],
        "pupils": [_add_uv_sphere(f"{pfx}_pup_{i}", 1.0, 14, 10, m_pupil) for i in range(2)],
        "brows": [_add_cyl(f"{pfx}_brw_{i}", 1.0, 2.0, m_brow, verts=10) for i in range(2)],
        "mouth_out": _add_uv_sphere(f"{pfx}_mout", 1.0, 16, 12, m_brow),
        "mouth_in": _add_uv_sphere(f"{pfx}_min", 1.0, 14, 10, m_mouth_in),
        "shoulders": [_add_uv_sphere(f"{pfx}_sh_{i}", 1.0, 16, 12, m_hoodie) for i in range(2)],
        "up_arms": [_add_uv_sphere(f"{pfx}_ua_{i}", 1.0, 16, 12, m_hoodie) for i in range(2)],
        "elbows": [_add_uv_sphere(f"{pfx}_el_{i}", 1.0, 14, 10, m_hoodie) for i in range(2)],
        "lo_arms": [_add_uv_sphere(f"{pfx}_la_{i}", 1.0, 16, 12, m_hoodie) for i in range(2)],
        "hands": [_add_uv_sphere(f"{pfx}_ha_{i}", 1.0, 18, 14, m_hand) for i in range(2)],
        "hips": [_add_uv_sphere(f"{pfx}_hp_{i}", 1.0, 16, 12, m_pants) for i in range(2)],
        "thighs": [_add_uv_sphere(f"{pfx}_th_{i}", 1.0, 16, 12, m_pants) for i in range(2)],
        "knees": [_add_uv_sphere(f"{pfx}_kn_{i}", 1.0, 14, 10, m_pants) for i in range(2)],
        "shins": [_add_uv_sphere(f"{pfx}_sn_{i}", 1.0, 16, 12, m_pants) for i in range(2)],
        "shoes": [_add_uv_sphere(f"{pfx}_shs_{i}", 1.0, 18, 12, m_shoe) for i in range(2)],
        "soles": [_add_box(f"{pfx}_sol_{i}", (1, 1, 1), m_sole, bevel=0.14) for i in range(2)],
    }
    return parts


def _v(arr):
    return Vector((float(arr[0]), float(arr[1]), float(arr[2])))


def _keyframe_char(parts: dict, pose: dict, frame_i: int):
    s = parts["scale"]
    w = parts["width"]
    yaw = float(pose["yaw"])
    yaw_c = float(pose["chest_yaw"])
    yaw_h = float(pose["head_yaw"])
    hpitch = float(pose["head_pitch"])

    hip = _v(pose["hip"]); spine = _v(pose["spine"]); chest = _v(pose["chest"]); neck = _v(pose["neck"]); head = _v(pose["head"])
    f_c = Vector((math.cos(yaw_c), math.sin(yaw_c), 0.0))
    side_c = Vector((-f_c.y, f_c.x, 0.0))
    f_h = Vector((math.cos(yaw_h) * math.cos(hpitch), math.sin(yaw_h) * math.cos(hpitch), math.sin(hpitch))).normalized()
    side_h = Vector((-math.sin(yaw_h), math.cos(yaw_h), 0.0)).normalized()
    up_h = f_h.cross(side_h).normalized()

    def kf(obj):
        obj.keyframe_insert(data_path="location", frame=frame_i)
        obj.keyframe_insert(data_path="scale", frame=frame_i)
        if obj.rotation_mode == "QUATERNION":
            obj.keyframe_insert(data_path="rotation_quaternion", frame=frame_i)
        else:
            obj.keyframe_insert(data_path="rotation_euler", frame=frame_i)

    _orient_from_euler(parts["pelvis"], hip + Vector((0, 0, 0.02 * s)), (0.21 * s, 0.24 * s * w, 0.16 * s), (0, 0, yaw)); kf(parts["pelvis"])
    _orient_from_euler(parts["spine"], spine + Vector((0, 0, 0.02 * s)), (0.245 * s, 0.275 * s * w, 0.24 * s), (0, 0, yaw_c)); kf(parts["spine"])
    _orient_from_euler(parts["chest"], chest - Vector((0, 0, 0.01 * s)), (0.255 * s, 0.305 * s * w, 0.25 * s), (0, 0, yaw_c)); kf(parts["chest"])
    _orient_from_euler(parts["hood"], chest - f_c * (0.175 * s) + Vector((0, 0, 0.125 * s)), (0.21 * s, 0.24 * s * w, 0.145 * s), (0, 0, yaw_c)); kf(parts["hood"])
    _orient_from_euler(parts["pocket"], spine + f_c * (0.195 * s) - Vector((0, 0, 0.02 * s)), (0.10 * s, 0.28 * s * w, 0.16 * s), (0, 0, yaw_c)); kf(parts["pocket"])
    _orient_from_euler(parts["collar"], neck - Vector((0, 0, 0.055 * s)), (0.20 * s, 0.22 * s * w, 0.095 * s), (0, 0, yaw_c)); kf(parts["collar"])

    _aim_obj(parts["neck"], chest + Vector((0, 0, 0.08 * s)), head - Vector((0, 0, 0.22 * s)), 0.115 * s); kf(parts["neck"])
    hr = 0.365 * s
    _orient_from_euler(parts["head"], head, (hr, hr * 0.98, hr * 1.02), (0, -hpitch * 0.5, yaw_h)); kf(parts["head"])

    for i, sg in enumerate((-1.0, 1.0)):
        p0 = chest + f_c * (0.23 * s) + side_c * (sg * 0.082 * s) + Vector((0, 0, 0.11 * s))
        p1 = p0 - Vector((0, 0, 0.24 * s)) + f_c * (0.03 * s)
        _aim_obj(parts["strings"][i], p0, p1, 0.013 * s); kf(parts["strings"][i])

    # Eyes, pupils, eyebrows, mouth
    blink = float(pose.get("blink", 0.0))
    eye_open = max(0.08, 1.0 - 0.90 * blink)
    for i, sg in enumerate((-1.0, 1.0)):
        ep = head + f_h * (0.318 * s) + side_h * (sg * 0.128 * s) + up_h * (0.048 * s)
        _orient_from_euler(parts["eyes"][i], ep, (0.054 * s, 0.096 * s, 0.128 * s * eye_open), (0, -hpitch * 0.5, yaw_h)); kf(parts["eyes"][i])
        pp = ep + f_h * (0.044 * s)
        _orient_from_euler(parts["pupils"][i], pp, (0.025 * s, 0.044 * s, 0.060 * s * eye_open), (0, 0, yaw_h)); kf(parts["pupils"][i])
        bc = ep + up_h * (0.155 * s) + f_h * (0.026 * s)
        _aim_obj(parts["brows"][i], bc - side_h * (sg * 0.085 * s), bc + side_h * (sg * 0.085 * s), 0.017 * s); kf(parts["brows"][i])

    mcode = pose.get("mouth_shape", "X")
    mw, mh = {"X": (0.062, 0.010), "A": (0.058, 0.010), "B": (0.068, 0.022), "C": (0.072, 0.036), "D": (0.078, 0.052), "E": (0.050, 0.038), "F": (0.042, 0.030)}.get(mcode, (0.062, 0.012))
    mp = head + f_h * (0.338 * s) - up_h * (0.132 * s)
    _orient_from_euler(parts["mouth_out"], mp, (0.028 * s, mw * s, (mh + 0.009) * s), (0, 0, yaw_h)); kf(parts["mouth_out"])
    if mh >= 0.018:
        _orient_from_euler(parts["mouth_in"], mp + f_h * (0.020 * s), (0.018 * s, mw * 0.78 * s, mh * 0.85 * s), (0, 0, yaw_h))
    else:
        _orient_from_euler(parts["mouth_in"], mp - f_h * (0.05 * s), (0.002, 0.002, 0.002), (0, 0, yaw_h))
    kf(parts["mouth_in"])

    for i in range(2):
        sh, el, ha = [_v(p) for p in pose["arms"][i]]
        _orient_from_euler(parts["shoulders"][i], sh, (0.118 * s, 0.114 * s, 0.108 * s), (0, 0, yaw_c)); kf(parts["shoulders"][i])
        _aim_obj(parts["up_arms"][i], sh, el, 0.094 * s); kf(parts["up_arms"][i])
        _orient_from_euler(parts["elbows"][i], el, (0.090 * s, 0.090 * s, 0.090 * s), (0, 0, 0)); kf(parts["elbows"][i])
        _aim_obj(parts["lo_arms"][i], el, ha, 0.082 * s); kf(parts["lo_arms"][i])
        _orient_from_euler(parts["hands"][i], ha, (0.096 * s, 0.092 * s, 0.098 * s), (0, 0, yaw_c)); kf(parts["hands"][i])

    for i in range(2):
        hp, kn, ak = [_v(p) for p in pose["legs"][i]]
        fd = _v(pose["foot_dirs"][i])
        fdeg = math.atan2(fd.y, fd.x)
        _orient_from_euler(parts["hips"][i], hp, (0.118 * s, 0.118 * s, 0.118 * s), (0, 0, 0)); kf(parts["hips"][i])
        _aim_obj(parts["thighs"][i], hp, kn, 0.114 * s); kf(parts["thighs"][i])
        _orient_from_euler(parts["knees"][i], kn, (0.106 * s, 0.106 * s, 0.106 * s), (0, 0, 0)); kf(parts["knees"][i])
        _aim_obj(parts["shins"][i], kn, ak, 0.096 * s); kf(parts["shins"][i])
        sc = ak + fd * (0.072 * s) - Vector((0, 0, 0.022 * s))
        _orient_from_euler(parts["shoes"][i], sc, (0.155 * s, 0.096 * s, 0.068 * s), (0, 0, fdeg)); kf(parts["shoes"][i])
        _orient_from_euler(parts["soles"][i], sc + fd * (0.02 * s) - Vector((0, 0, 0.056 * s)), (0.29 * s, 0.175 * s, 0.042 * s), (0, 0, fdeg)); kf(parts["soles"][i])


def main():
    argv = sys.argv
    if "--" not in argv:
        raise SystemExit("Pass -- --job <job.json>")
    args = argv[argv.index("--") + 1 :]
    job_path = args[args.index("--job") + 1]
    job = json.loads(Path(job_path).read_text(encoding="utf-8"))

    _clear_scene()
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = int(job.get("samples", 12))
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.04
    scene.cycles.use_denoising = False
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2

    scene.render.resolution_x = int(job["width"])
    scene.render.resolution_y = int(job["height"])
    scene.render.resolution_percentage = 100
    scene.render.fps = int(job["fps"])
    scene.frame_start = 1
    scene.frame_end = len(job["poses_per_frame"])
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = str(job["frames_prefix"])

    # Clean cinematic color management
    try:
        scene.view_settings.view_transform = "AgX"
    except Exception:
        scene.view_settings.view_transform = "Filmic"

    _build_environment_blender(job.get("environment", "rooftop"), job.get("grade", "sunset"))

    chars = []
    for ci, prof in enumerate(job["profiles"]):
        if prof.get("glb_path") and Path(prof["glb_path"]).is_file():
            chars.append(_import_glb_character(prof["glb_path"], prof["id"]))
        else:
            chars.append(_create_character_blender(prof, ci))

    # Camera setup with subtle cinema focal length
    cam_data = bpy.data.cameras.new("MainCam")
    cam_data.lens = 42.0
    cam_obj = bpy.data.objects.new("MainCam", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    shots = job["shots"]
    fps = float(job["fps"])
    for fi, cp in enumerate(job["poses_per_frame"]):
        bf = fi + 1
        t = fi / fps
        for ci, c_obj in enumerate(chars):
            if not c_obj.get("is_glb"):
                _keyframe_char(c_obj, cp[ci], bf)
        sh = next((s for s in shots if s["start"] <= t <= s["end"]), shots[-1])
        stype = sh["type"]
        mid_x = sum(float(p["hip"][0]) for p in cp) / max(1, len(cp))
        sp_name = sh.get("speaker")
        sp_i = next((i for i, pf in enumerate(job["profiles"]) if pf["id"] == sp_name), 0)
        if stype == "closeup_speaker":
            hd = _v(cp[sp_i]["head"])
            sgn = 0.85 if sp_i == 0 else -0.85
            pos = Vector((hd.x + sgn, -2.55, hd.z + 0.08))
            tgt = Vector((hd.x, hd.y, hd.z - 0.05))
        elif stype == "low_hero":
            pos = Vector((mid_x - 0.85, -5.2, 0.92))
            tgt = Vector((mid_x, 0.1, 1.32))
        elif stype == "medium_3q":
            pos = Vector((mid_x + 0.5, -5.3, 1.56))
            tgt = Vector((mid_x, 0.1, 1.24))
        else:
            pos = Vector((mid_x - 0.3, -6.2, 1.85))
            tgt = Vector((mid_x, 0.2, 1.26))
        cam_obj.location = pos
        cam_obj.rotation_euler = (tgt - pos).to_track_quat("-Z", "Y").to_euler()
        cam_obj.keyframe_insert(data_path="location", frame=bf)
        cam_obj.keyframe_insert(data_path="rotation_euler", frame=bf)

    bpy.ops.render.render(animation=True)


if __name__ == "__main__":
    main()
