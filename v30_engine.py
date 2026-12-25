#!/usr/bin/env python3
"""AI Cartoon Studio V30 — Universal Character-to-Video Production Engine & CLI.

Workflow:
1. Validate every uploaded 3D character asset (.glb/.gltf/.fbx/.blend/.obj) — NO silent
   placeholder fallback if an asset is missing, invalid, or unrigged!
2. Compile natural-language story text OR structured JSON into a validated variable-duration timeline.
3. Attach validated character assets + mapped bone rigs to the scene cast.
4. Render through the production V29.4 Blender engine (3-point lighting, layered environments,
   Kokoro ONNX + Rhubarb lip-sync, renderer-isolated resumable frame caching, CRF 17 H.264):
   - preview:    640x360  (16:9, 30 FPS)
   - draft:      1280x720 (16:9, 30 FPS)
   - production: 1920x1080 (16:9, 30 FPS)
5. Output automated verification report clearly distinguishing automated metrics from visual review.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Dict, List, Optional

from v29_4_engine import render_scene_v29_4
from v30_importer import validate_character_asset
from v30_story import compile_story_to_scene

V30_VERSION = "v30.0"

V30_QUALITY_MAP: Dict[str, dict] = {
    "preview":    {"engine_quality": "draft",      "width": 640,  "height": 360,  "fps": 30, "default_renderer": "workbench"},
    "draft":      {"engine_quality": "preview",    "width": 1280, "height": 720,  "fps": 30, "default_renderer": "eevee"},
    "production": {"engine_quality": "production", "width": 1920, "height": 1080, "fps": 30, "default_renderer": "eevee"},
}


def run_v30_pipeline(
    story_input: str | Path,
    out_dir: str | Path,
    character_assets: Optional[List[str | Path]] = None,
    quality: str = "preview",
    renderer: Optional[str] = None,
    force: bool = False,
    scene_id: str = "v30_video",
) -> dict:
    """Execute the full V30 universal character-to-video pipeline."""
    if quality not in V30_QUALITY_MAP:
        raise ValueError(f"Invalid quality '{quality}'. Choose from: {', '.join(V30_QUALITY_MAP)}")
    qspec = V30_QUALITY_MAP[quality]
    eff_renderer = renderer or qspec["default_renderer"]

    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    # 1. Validate any uploaded custom 3D character assets (fail loudly — never substitute placeholders!)
    char_reports: List[dict] = []
    if character_assets:
        for asset in character_assets:
            rep = validate_character_asset(asset)
            char_reports.append(rep)
            if not rep.get("valid"):
                raise RuntimeError(f"Character validation failed for {asset}: {rep.get('errors')}")
            if rep.get("manual_rigging_required"):
                raise RuntimeError(
                    f"Character '{asset}' requires rigging ({'; '.join(rep.get('warnings', []))}). "
                    "Refusing to substitute a procedural placeholder."
                )

    # 2. Compile story (natural-language text or JSON) into validated timeline
    cast_names = [c["name"] for c in char_reports] if char_reports else None
    scene = compile_story_to_scene(story_input, characters=cast_names, scene_id=scene_id)

    # 3. Inject validated custom GLB/FBX/BLEND/OBJ paths into scene cast
    if char_reports:
        for idx, c_entry in enumerate(scene["cast"]):
            rep = char_reports[idx % len(char_reports)]
            c_entry["glb_path"] = rep["asset_path"]
            c_entry["bone_map"] = rep["bone_map"]
            c_entry["proportions"] = rep["proportions"]

    # Save compiled story JSON alongside rendered MP4 for full reproducibility
    compiled_json = out_path / f"{scene['id']}_compiled.json"
    compiled_json.write_text(json.dumps(scene, indent=2), encoding="utf-8")

    # 4. Render via V29.4 production engine
    out_mp4 = out_path / f"{scene['id']}.mp4"
    meta = render_scene_v29_4(
        scene, out_mp4,
        quality=qspec["engine_quality"],
        renderer=eff_renderer,
        cache_dir=out_path / ".cache_v30",
        force_rebuild=force,
        fps_override=qspec["fps"],
    )

    report = {
        "v30_version": V30_VERSION,
        "story_compiled": str(compiled_json),
        "video_path": str(out_mp4),
        "characters_validated": [
            {
                "name": r["name"],
                "format": r["format"],
                "status": r["status"],
                "coverage_pct": r["mapping_coverage"]["coverage_pct"],
                "height_m": r["dimensions"]["height_m"],
            }
            for r in char_reports
        ],
        "render": meta,
        "verification": {
            "automated_passed": (
                meta.get("black_frames", 1) == 0
                and meta.get("moving_duplicate_frames", 1) == 0
                and meta.get("fps") == 30
            ),
            "requires_visual_review": [
                "Character silhouette & clothing fidelity across angles",
                "Natural weight transfer & facial expression acting",
                "Camera framing, headroom & foreground clearance",
                "Lighting contrast, dust/plasma VFX & environment polish",
            ],
        },
    }
    (out_path / f"{scene['id']}_v30_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def main():
    ap = argparse.ArgumentParser(description="AI Cartoon Studio V30 — Universal Character-to-Video Engine")
    ap.add_argument("--story", required=True, help="Path to story .txt/.json OR raw story text")
    ap.add_argument("--characters", default="", help="Comma-separated paths to .glb/.gltf/.fbx/.blend/.obj characters")
    ap.add_argument("--quality", choices=list(V30_QUALITY_MAP.keys()), default="preview")
    ap.add_argument("--renderer", choices=("workbench", "eevee", "cycles"), default=None)
    ap.add_argument("--out-dir", default="v30_outputs")
    ap.add_argument("--id", default="v30_video")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    chars = [c.strip() for c in args.characters.split(",") if c.strip()] if args.characters else None
    rep = run_v30_pipeline(
        args.story, args.out_dir, character_assets=chars,
        quality=args.quality, renderer=args.renderer, force=args.force, scene_id=args.id,
    )
    print(json.dumps(rep, indent=2))


if __name__ == "__main__":
    main()
