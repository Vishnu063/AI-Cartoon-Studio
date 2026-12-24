# AI Cartoon Studio V23 — Architecture

## Overview

V23 combines **CPU-compatible cel-outlined 3D skeletal animation** with a **hybrid illustrated 2D cutout storytelling pipeline** and a **SHA-256 cached multi-scene episode assembler**. All modules run offline with zero dedicated GPU and zero paid API requirements.

## Module Map

| Module | Responsibility |
|---|---|
| `v23_profiles.py` | Serializable `CharacterProfile` registry (`max`, `kid_max`, `villain`, `luna`, `dad`, `moretti`, `officer`), costume/age variants (`hoodie`, `suit`, `trenchcoat`, `uniform`), 10 expressions, and `CelCharacterRigV23` (inverted-hull dark cartoon outlines + Phong shading). |
| `v23_environments.py` | Modular storytelling environments (`rooftop`, `street` with flashing police car sirens, `dining_room` with table/chairs/flickering birthday cake candles, `office`, `bedroom`, `restaurant`, `hospital`, `school`, `fantasy`, `dance_stage` with reactive equalizer), plus pure-NumPy cinematic color grading LUTs (`sunset`, `noir`, `flashback`, `warm`, `neon`). |
| `v23_hybrid.py` | Intelligent image-to-animation pipeline: edge flood-fill background segmentation, alpha trimming, heuristic joint detection with manual overrides, overlapping limb slicing, pivot-accurate 2D limb rotation, speech mouth deformation, depth-based parallax, and floating dust motes. |
| `v23_episode.py` | Multi-mode scene renderer (`rigged_3d`, `illustrated_2d`, `rigged_2d`, `hybrid`, `dance`), physics-based parabolic jump gravity (`g = 9.81 m/s^2`), swept segment-vs-sphere continuous collision detection, multi-character eye tracking, kinetic word-by-word captions, SHA-256 per-scene caching, and FFmpeg chunked episode stitching. |
| `v23_jobs.py` | Background job manager powering `/v23`: capabilities, story compilation, cutout segmentation + joint inspection, asset-aware cached scene/episode rendering, progress reporting, and cancellation. |
| `v22_audio.py` | Shared TTS & lip-sync layer: reuses `soundtrack.py` Kokoro + Rhubarb when installed; transparently reports fallback to system TTS (`say` / `espeak-ng` / `espeak`) and multi-shape audio estimator. |
| `v23.html` | Full interactive V23 Hybrid Cinema web studio at `http://127.0.0.1:8765/v23`: story compiler, JSON import/export, scene timeline editor, background & cutout uploads, drag-to-adjust 2D joint canvas, scene preview, full episode export, progress/cancel, and honest TTS status banner. |

## Honest Boundaries

- Edge flood-fill matting removes flat backgrounds only; it does **not** fabricate hidden rear limbs or occluded backdrops from flattened single-image uploads.
- Procedural VTK meshes use smooth connected overlaps + inverted-hull outlines for crisp cartoon readability on CPU without requiring Blender at runtime.
- When Kokoro, Rhubarb, or SciPy are missing locally, audio synthesis falls back cleanly to system TTS + audio-based mouth-shape estimation and reports the fallback in render metadata.
