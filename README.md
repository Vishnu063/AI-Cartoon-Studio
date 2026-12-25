# AI Cartoon Studio V30 — Universal Character-to-Video Production Engine

Branch: `v30-universal-character-engine` (branched from `v29.4-production-quality` `caf7de6`; **NOT merged into `main`**).

### Core V30 Architecture
- **Universal 3D Character Importer & Validator ([`v30_importer.py`](v30_importer.py)):** Supports `.glb`, `.gltf`, `.fbx`, `.blend`, `.obj` via headless Blender 4.2+. Audits mesh geometry, skeleton hierarchy, bone naming/coverage, skin weights, textures/materials, scale/orientation, missing external dependencies, and proportions. **Never silently substitutes procedural placeholders** for invalid or unrigged assets.
- **Universal Skeletal Mapping & Retargeting ([`v30_retarget.py`](v30_retarget.py)):** Canonical 18-bone humanoid alias table covering Mixamo, Blender Rigify, Unreal Mannequin, ReadyPlayerMe, VRM/GLTF, and built-in rigs; limb/height proportion scaling & ground-contact-preserving retargeting.
- **Natural-Language Story-to-Animation Engine ([`v30_story.py`](v30_story.py)):** Compiles plain-English story prompts **or** structured JSON into validated **variable-duration** scene timelines (no local LLM or paid API required).
- **Unified CLI & Web UI ([`v30_engine.py`](v30_engine.py), [`v30_app.html`](v30_app.html)):**
  - `preview`: `640×360` (16:9, `30 FPS`, fast `BLENDER_WORKBENCH`)
  - `draft`: `1280×720` (16:9, `30 FPS`, `BLENDER_EEVEE_NEXT` `s=4`)
  - `production`: `1920×1080` (16:9, `30 FPS`, `BLENDER_EEVEE_NEXT` `s=8`, `AgX`, CRF 17 H.264, AAC 192k)
  - Routes rendering through [`v29_4_engine.py`](v29_4_engine.py) / [`v29_4_blender_worker.py`](v29_4_blender_worker.py) (3-point lighting, layered railway skyline, trackside bollards, Kokoro ONNX + Rhubarb lip-sync, renderer-isolated resumable caching).

### Verified Real-World Benchmarks (CPU-Only, 4-Core Xeon, Blender 4.2.3 LTS)
- **3 distinct rigged `.glb` characters validated (`100.0%` 18-bone mapping coverage, 0 warnings, 0 errors):**
  - `cartoon_hero.glb` (`3.03m`), `realistic_tall.glb` (`3.40m`), `stylized_compact.glb` (`2.59m`).
- **2 different plain-English stories compiled & rendered end-to-end (`kokoro-onnx` + `rhubarb-phonetic`):**
  - `v30_story_rooftop.txt` → `v30_rooftop_preview.mp4`: `16.58s`, `497f @ 30 FPS`, `2.24 MB`, **`140.75s` (`0.28s/f`)**, `black=0`, `frozen=0`, `bone_err=0.0 mm`, **`slide=0.0278 cm`**.
  - `v30_story_street.txt` → `v30_street_preview.mp4`: `15.14s`, `454f @ 30 FPS`, `1.66 MB`, **`123.59s` (`0.27s/f`)**, `black=0`, `frozen=0`, `bone_err=0.0 mm`, **`slide=0.0097 cm`**.
- **Full regression suite:** **93/93 OK** (`33.232s`).

### Honest Known Limitations
- In long `rooftop` sprint sequences (`f495`), Max can run past the parapet edge if the story lacks a rooftop boundary clamp.
- `street` environment trees remain simple spheres on sticks compared to the upgraded `railway_yard` skyline.
- Full native `1920×1080@30` (`s=8`) EEVEE Next renders require `~95s/f` on 4-core CPU `llvmpipe` (resumable via `frames_{ckey}_eevee` or GPU hardware).

### Quick Start
```bash
python3 v30_engine.py --story v30_story_rooftop.txt --quality preview --out-dir v30_outputs
python3 v30_engine.py --story v30_story_street.txt --characters hero.glb,rival.glb --quality production --out-dir v30_outputs
```

---

# AI Cartoon Studio V29.3 — Final Cinematic Quality Stabilization

Status: **Stabilized & Verified (83/83 tests OK); NOT approved for `main` merge yet** — see honest visual review & CPU timing below.

### Stage 1 Verified Motion Preview & Merge-Readiness Fixes (`v29.3-final-stabilization`)
- **All 3 verified motion-preview defects FIXED & visually confirmed:**
  1. **`reaction_closeup` head cropping (`v29_3_blender_worker.py`):** Replaced blind bypass inside `_frame_camera_bbox_safe()` with projected head/chest NDC headroom framing. Visually confirmed on `f081`/`f108` — generous natural headroom, zero cropping.
  2. **Sprint gantry pillar obstruction (`v29_3_blender_worker.py`):** Added `_reposition_railway_gantries_v29_3()` placing arches wide at `x = -16.5` / `9.5`. Visually confirmed on `f297` — completely unobstructed sprint tracking shot.
  3. **`8.031 cm` turn_around foot slide (`v27_trajectory.py`, `v28_engine.py`):** Added a 2-step planted-foot pivot inside `build_continuous_trajectory_v27()` with explicit `in_turn` tracking across `walk/block → turn_around → run/sprint`. Reduced `max_stance_slide_cm` from **`8.031 cm` → `0.0501 cm`** (`160×` reduction, `0.0 mm` bone error).
- **Reproducible story JSON committed:** `v29_3_motion_preview_10s.json` (10s, 300f @ 30 FPS).
- **Verified v2 playable MP4 (`BLENDER_WORKBENCH`):** `v29_3_motion_preview_10s.mp4` (`640×360`, 16:9, `30 FPS`, `300` frames, `10.000s` H.264+AAC, `1.59 MB`, `122.29s` total = **`0.41s/f`**, `black_frames = 0`, `moving_duplicate_frames = 0`, `max_speed_mps = 4.6`, `max_accel_mps2 = 4.6`, `max_bone_err_mm = 0.0`, **`max_stance_slide_cm = 0.0501`**).
- **Full regression suite:** **84/84 OK** (`26.738s`), including `test_planted_turn_transition_zero_slide_across_characters` (`max` + `kid_max` `< 0.2 cm/f`).
- **Ready for native 1080p render (NOT yet auto-merged into `main`):**
  - `python3 v29_3_engine.py --story v29_3_motion_preview_10s.json --quality production` (`1920×1080@30 s=8`, `~95s/f` sustained = `~7.9 hrs` on 4-core CPU `llvmpipe`, resumable via `frames_{ckey}_eevee`).

### Final Cinematic Production Pass (`v29.3-final-stabilization`)
- **Hoodie/thigh seam eliminated (`v29_3_blender_worker.py`):** Flared bottom `TorsoMesh` vertices outward and tapered upper `LegRMesh`/`LegLMesh` vertices inward/down inside `_fix_hoodie_pelvis_clearance_v29_3()`. Verified at 200% zoom on `final_pass_hoodie_zoom.png` (`f235`, `1920×1080`, `s=8`): **zero blue trouser poke-through**, crisp unbroken ink hem outline.
- **Organic dust clouds & layered plasma VFX (`v29_3_blender_worker.py`):** `_upgrade_vfx_organic_v29_3()` displaces `Dust_*` into irregular billowy lobes with Fresnel-feathered translucent shaders, adds wavy cyan plasma glow to `ShockwaveRing`, and feathers `EnergyCore` with `Layer Weight -> Facing`.
- **Detailed railway skyline (`v29_3_blender_worker.py`):** `_upgrade_railway_buildings_v29_3()` adds rooftop parapets, vertical structural pilasters, and warm/cool illuminated window grids to `IndBld_*` buildings.

### Measured Sustained CPU Performance (`Blender 4.2.3 LTS`, `EEVEE Next` via `xvfb-run` + `llvmpipe`, 4-core CPU)
- **Stage A (`640×360`, `s=2`):** cold `f234` `25.15s`; sustained gaps `16.40s, 16.21s, 15.45s` (avg **`16.02s/f`** → `~80 min` for 300 frames).
- **Stage B (`1280×720`, `s=4`):** cold `f234` `39.27s`; sustained gaps `33.00s, 32.77s, 32.18s` (avg **`32.65s/f`** → `~2.7 hrs` for 300 frames).
- **Stage C (`1920×1080`, `s=8`):** cold `f235` `175.73s` total (`125.07s` Blender render → `~7.9 hrs` for 300 frames).
- Fixed per-frame `llvmpipe` shadow/raytrace overhead is `~10s/f` regardless of resolution. Full 300-frame Stage A/B/C MP4s were **not** rendered end-to-end inside this single turn; use resumable caching (`frames_{ckey}_eevee`) across sessions or GPU hardware.

### Earlier Approval Pass Fixes (`6a8fdcd`)
- **Hoodie/pelvis clearance (`v29_3_blender_worker.py`):** Added `_fix_hoodie_pelvis_clearance_v29_3()` tucking `PelvisCap`/`HipCap*` and re-skinning `HemRib` across `Pelvis` (65%) and `Spine` (35%).
- **Camera-space NDC bbox projection & revalidation (`v29_3_blender_worker.py`):** Added `_pose_world_bbox_points()` and `_project_points_ndc()`, projecting all 8 corners of the animated joint bounding box into camera space and **re-validating** after damping and collision avoidance.
- **Texture UV & transparency preservation (`v29_3_blender_worker.py`):** `_apply_textured_cel_shading_v29_3()` preserves original `TEX_IMAGE`, `orig_uv_source`, and `orig_alpha` transparency when applying directional `ShaderToRGB` cel bands.
- **Expanded temporal frozen-frame validation (`v29_3_engine.py`):** Active-motion detection now checks all actors' velocity, joint delta, facial/mouth transitions (`face_active`), active camera shot motion (`cam_active`), and VFX activity while allowing intentional stillness.

### Measured Cold-Start vs Sustained CPU Performance (`Blender 4.2.3 LTS`, `EEVEE Next` via `xvfb-run` + `llvmpipe`, 4-core CPU)
- **`1920×1080` `s=8` cold single frame (f235):** `138.27s` total (Blender render `102.25s`, startup/build overhead `~36s`).
- **`1280×720` `s=4` (4 consecutive frames `234–237` in 1 process):** `171.07s` total — cold frame 234 `39.27s`; sustained gaps `33.00s, 32.77s, 32.18s` (avg **`32.65s/f`**).
- Estimated full 300-frame CPU-only render time: `~2.7 hrs` (`720p30 s=4`) / `~7.9 hrs` (`1080p30 s=8`). Resumable via `frames_{ckey}_eevee`.

### Honest Remaining Visual Defects (Caught at 200% Zoom on `after_1080_f0235.png`)
- **Hoodie/thigh front seam:** Slight blue notch from the upper cap of `LegRMesh`/`LegLMesh` still peeks out on the front edge of the yellow hoodie hem during deep brace crouches.
- **Dust & shockwave VFX:** `RY_Dust` puffs read as smooth peach spheres on the ground, and the shockwave ring is a flat bright white band.
- **Background geometry:** Distant railway-yard buildings are simple boxy silhouettes.
- **Full 300-frame MP4s:** Complete playable 300-frame `720p30` preview and `1080p30` production MP4s were **not** rendered end-to-end inside this single CPU-only session.

### Verified Regression Suite
- `v21_motion.py --test` + `test_v22..test_v29_3_stab`: **83/83 OK** (`22.006s`).


Branch: `v29.3-final-stabilization` (branched cleanly from `v29.3-visual-perfection` `86929da`).

### Verified Defects Fixed in Stabilization Pass

1. **Renderer cache isolation (`v29_3_engine.py`):** Persistent frame directories are now keyed by renderer (`frames_{ckey}_{active_renderer}`). On `eevee → cycles` fallback, rendering switches to an isolated `frames_{ckey}_cycles` folder and re-renders **all** frames so EEVEE and Cycles frames can never mix inside one video.
2. **Original character texture preservation (`v29_3_blender_worker.py`):** `_apply_textured_cel_shading_v29_3()` detects and preserves existing `TEX_IMAGE` / UV-mapped textures on imported characters, multiplying them directly with directional `ShaderToRGB` cel bands instead of overwriting them with generic fabric tiles.
3. **Actual projected full-joint bounding-box framing (`v29_3_blender_worker.py`):** Added `_pose_world_z_bounds()` measuring min/max across **all** animated joints (head, arms, legs, feet) so running, jumping, and combat poses stay framed cleanly.
4. **Exact debris dimensions end-to-end (`v29_vfx.py`):** `simulate_debris_v29()` snapshots now carry `"dims"` and `"radius"` so visual geometry always matches physics collision bounds 1:1.
5. **Active-motion frozen-frame rejection (`v29_3_engine.py`):** Checks root velocity, full-body joint deltas (`_pose_joint_delta`), and active VFX windows; rejects exports with `>= 3` consecutive unintended duplicate active frames while allowing intentional idle stillness.

### Measured EEVEE Next Sample Comparison (`1920×1080`, `railway_yard` frame 235, 4-core CPU `llvmpipe`)

| Samples | Cold Single-Frame Time | PNG Size | Visual Findings (200% Zoomed Inspection) |
|---:|---:|---:|---|
| `s=2` | `76.85s` | `2,565 KB` | Noticeable stippling on hoodie, shadows & head highlight (**`draft` default**) |
| `s=4` | `91.81s` | `2,526 KB` | Cleaner outlines & hoodie (+15s) (**`preview` default**) |
| **`s=8`** | **`143.11s`** | **`2,449 KB`** | **Smooth shadows, crisp ink edges — selected `production` default** |
| `s=16` | `234.72s` | `2,391 KB` | Virtually identical to `s=8` at 1.64× slower speed |

### Honest Remaining Limitations & Visual Notes

- **Complete 300-frame `720p30` & `1080p30` benchmark MP4s:** Not rendered end-to-end within this single session due to 4-core CPU `llvmpipe` render time; full resumable frame-cached exports run via `v29_3_engine.py`.
- **Minor visual defect found on 200% zoom:** During Max's deep brace crouch (frame 235), a small sliver of blue trouser clips through the rear lower edge of the yellow hoodie hem.
- **Test suite:** `python3 v21_motion.py --test` → **PASS** · `test_v22`–`test_v29_3_stab` → **83/83 OK (`22.251s`)**.

---

# AI Cartoon Studio V29.3 — Professional Cinematic Visual Perfection

V29.3 builds directly on V29.2 (`a0d7775`) on branch `v29.3-visual-perfection`, cutting real native `1920×1080` railway-yard CPU render time from **`78.88s → 30.34s/frame` (`2.60×` faster vs. V29.1, `1.59×` vs. V29.2)** while **improving visual texture detail** and fixing the V29.2 running-shot head-clipping defect.

### Key V29.3 Upgrades

1. **Cached Seamless PNG Tile Textures (`v29_3_textures.py`):**
   - Replaces heavy live 6-octave 3D `ShaderNodeTexNoise` + `Bump` graphs inside Mesa `llvmpipe` with reusable cached `256×256` seamless PNGs (`gravel`, `wood_tie`, `rust_orange`, `rust_teal`, `concrete`, `asphalt`, `terrazzo`, `fabric_white`).
2. **Fabric-Preserving Directional 3-Tone Cel Shading (`v29_3_blender_worker.py`):**
   - Multiplies the baked diagonal twill fabric weave directly with `Diffuse BSDF → ShaderToRGB → ColorRamp(CONSTANT)` so characters keep tactile illustrated texture inside crisp cel light/shadow bands and backface-culled ink outlines.
3. **BBox-Aware Anti-Clipping Camera (`_frame_camera_bbox_safe`):**
   - Dynamically pulls back camera distance & widens lens (`32 mm` on `low_angle_track`) so Max's head and shoes stay cleanly framed during running/sprinting shots (verified side-by-side in `v29_2_vs_v29_3_head_fix.png`).
4. **Hardened Production Engine (`v29_3_engine.py`):**
   - Exact debris dimensions (`dims`) matching collision bounds 1:1.
   - Automatic `eevee → cycles` fallback if software GL/X11 fails.
   - Corrupt JSON cache metadata recovery (`JSONDecodeError`/`KeyError`/`ValueError`/`TypeError` → clean rebuild).
   - Movement-aware `moving_duplicate_frames` tracking (ignores intentional idle stillness).

### Run & Test

```bash
# Full regression suite (V21 rig test + 80/80 unit tests across V22–V29.3)
python3 v21_motion.py --test
PYTHONPATH=.:tests python3 -m unittest test_v22 test_v23 test_v24 test_v25 test_v26 test_v27 test_v28 test_v29 test_v29_1 test_v29_2 test_v29_3 -v

# Render Benchmarks A, B, C (CPU-only EEVEE Next + baked textures, resumable cache)
python3 v29_3_engine.py --story v29_2_bench_a_movement_10s.json --quality production --out-dir v29_3_outputs
python3 v29_3_engine.py --story v29_2_bench_b_action_10s.json --quality production --out-dir v29_3_outputs
python3 v29_3_engine.py --story v29_bench_railway_15s.json --quality production --out-dir v29_3_outputs
```

### Measured Full-Scene CPU Benchmark (`1920×1080`, 4-core Xeon CPU, no GPU)

| Version / Engine | Scene (`railway_yard`, 4f) | Avg Time / Frame | Speedup vs V29.1 | Visual Upgrade |
|---|---|---:|---:|---|
| V29 Cycles CPU (`s=8` OIDN) | Railway yard | `63.46s` | `1.24×` | PBR + ink outline |
| V29.1 Cycles CPU (`s=8` OIDN) | Railway yard | `78.88s` | `1.00×` (baseline) | Facing-based cel + outline |
| V29.2 EEVEE Next (`llvmpipe`, `s=4`) | Railway yard | `48.20s` | `1.64×` | Live Noise + `ShaderToRGB` cel |
| **V29.3 EEVEE Next (`llvmpipe`, `s=2` + baked PNGs)** | **Railway yard** | **`30.34s`** | **`2.60×`** | **Textured cel + baked env PNGs + bbox camera** |

### Honest Remaining Limitations

- **15s/frame target not yet reached on 4-core CPU:** Real full-scene `1920×1080` dropped sharply from `78.88s → 48.20s → 30.34s/f` (`2.60×` speedup), still above the `15s/f` initial target. Reaching `5–10s/f` on complex scenes requires either a GPU or baking static background passes into depth-composited 2D layers.
- **Full 300/450-frame `1080p30` MP4s:** At `30.34s/f`, a complete 300-frame 10s export takes `~2.53h` on this 4-core VM; visual verification used native `1920×1080` before/after comparison proofs (`v29_2_vs_v29_3_head_fix.png`, `v29_3_railway_storyboard.png`), and resumable frame-cached exports run via `v29_3_engine.py`.
- **Test suite:** `python3 v21_motion.py --test` → **PASS** · `test_v22`–`test_v29_3` → **80/80 OK (`21.461s`)**.

---

# AI Cartoon Studio V29.2 — Professional Cinematic Animation Perfection

V29.2 builds directly on V29.1 (`a3fb014`) on branch `v29.2-cinematic-perfection`, introducing a **CPU-only `BLENDER_EEVEE_NEXT` rasterization backend** (via `xvfb-run` + Mesa `llvmpipe`, zero GPU required) with **TRUE directional `ShaderNodeShaderToRGB` 3-tone cel shading**, native backface-culled ink outlines, shifted railway gantries, and reusable cross-environment debris physics.

### Key V29.2 Upgrades

1. **CPU `BLENDER_EEVEE_NEXT` Backend (`v29_2_blender_worker.py`, `v29_2_engine.py`):**
   - Auto-wraps Blender with `xvfb-run -a -s "-screen 0 WxHx24" env LIBGL_ALWAYS_SOFTWARE=1` when `--renderer eevee` (default); gracefully falls back to Cycles CPU via `--renderer cycles`.
   - Eliminates Cycles ray-tracing noise and OIDN blur while unlocking real `ShaderNodeShaderToRGB` directional cel shading.
2. **True Directional 3-Tone Cel Shading + Crisp Ink Outlines:**
   - Replaced camera-facing `LayerWeight` approximations with **`Diffuse BSDF → ShaderToRGB → ColorRamp(CONSTANT)`** (cool shadow band, saturated midtone, crisp highlight band) reacting directly to actual 3D lights and shadows.
   - Fast native EEVEE backface-culled `Solidify` ink outlines (`use_backface_culling = True`, zero ray overhead).
   - Imported GLB/glTF rigs receive the same compatible cel shading & outline treatment.
3. **All V29.1 Defects Fixed:**
   - **Railway gantry obstruction FIXED:** Shifted gantry arches outward (`x = -8.6, 6.4`), leaving Scene 4 escape framing completely clear.
   - **Reusable debris across all environments:** `_spawn_reusable_debris()` spawns physics-driven crates/barrels inside any environment (`railway_yard`, `street`, `rooftop`, `school`, `bedroom`).
   - **Strict validation:** Preserves `validate_exported_mp4_v29()` (resolution, FPS, frame count, duration, A/V sync, corrupt-cache rejection, black-frame rejection, `duplicate_frames` tracking).

### Run & Test

```bash
# Full regression suite (V21 rig test + 77/77 unit tests across V22–V29.2)
python3 v21_motion.py --test
PYTHONPATH=.:tests python3 -m unittest test_v22 test_v23 test_v24 test_v25 test_v26 test_v27 test_v28 test_v29 test_v29_1 test_v29_2 -v

# Render Benchmarks A, B, C (CPU-only EEVEE Next, resumable frame cache)
python3 v29_2_engine.py --story v29_2_bench_a_movement_10s.json --quality production --out-dir v29_2_outputs
python3 v29_2_engine.py --story v29_2_bench_b_action_10s.json --quality production --out-dir v29_2_outputs
python3 v29_2_engine.py --story v29_bench_railway_15s.json --quality production --out-dir v29_2_outputs
```

### Measured CPU Benchmark Comparison (`1920×1080`, 4-core Xeon CPU, no GPU)

| Engine / Version | Scene | Avg Time / Frame | Speedup vs V29.1 | Visual Style |
|---|---|---:|---:|---|
| V29 Cycles CPU (`s=8` OIDN) | Railway yard | `63.46s` | `1.24×` | PBR + ink outline |
| V29.1 Cycles CPU (`s=8` OIDN) | Railway yard | `78.88s` | `1.00×` (baseline) | Facing-based cel + outline |
| **V29.2 EEVEE Next (`llvmpipe`, `s=4`)** | **Railway yard (4f incl. compile)** | **`48.20s`** | **`1.64×`** | **True directional `ShaderToRGB` 3-tone cel + crisp ink** |
| V29.2 EEVEE Next (`llvmpipe`, `s=4`) | Isolated sphere (warm f2–f5) | `6.02–6.87s` | `~12×` (theoretical ceiling) | Simple shader without PBR noise |

### Honest Remaining Limitations & Visual Notes

- **5×–10× real-scene speedup not yet reached:** While warm simple geometry hit `6.0–6.9s/f` (`~12×` faster), full multi-light procedural PBR environments averaged `48.20s/f` cold-inclusive (`1.64×` faster than V29.1) on 4-core Mesa `llvmpipe`. Baking procedural `Noise`/`Bump` textures to static image maps is the clearest next lever for real-scene 5×+.
- **Full 300/450-frame `1080p30` MP4s:** Verified visually via native `1920×1080` renders across all 3 benchmarks (`v29_2_railway_storyboard.png`, `v29_2_bench_ab_showcase.png`, `v29_vs_v29_1_vs_v29_2.png`); complete 1,050-frame sequential exports exceed single-session CPU limits and remain resumable via `v29_2_engine.py`.
- **Minor visual defect noticed:** In Benchmark A (`bench_a_move_f0150.png`), `low_angle_track` slightly clips the top of Max's head as he sprints close to the lens — widen lens/distance in future polish.
- **Test suite:** `python3 v21_motion.py --test` → **PASS** · `test_v22`–`test_v29_2` → **77/77 OK (`23.409s`)**.

---

# AI Cartoon Studio V29.1 — Cinematic Quality & Bug Fixes

V29.1 builds directly on V29 (`dc7e4cb`) on branch `v29.1-cinematic-quality-optimization`, fixing verified V29 bugs in camera boundaries, shockwave opacity, debris physics, export/cache validation, and adding genuine Cycles-compatible 3-tone cel shading.

### Verified V29 Bugs Fixed in V29.1

1. **Dedicated `railway_yard` camera bounds (`v27_camera.py`, `v29_blender_worker.py`):** Added `ENV_CAMERA_BOUNDS["railway_yard"] = (-13.5, 13.5, -10.5, 3.05, 0.50, 7.5)` so aerial, tracking, and escape shots no longer inherit rooftop constraints. Added controlled decaying impact shake synced to `pulse_time`.
2. **Shockwave opacity (`v29_blender_worker.py`):** Wired `sw["alpha"]` directly into a keyframed `Transparent BSDF ↔ Emission` `MixShader` so the shockwave ring expands and fades smoothly instead of popping solid on/off.
3. **Shockwave-synced debris physics & settling (`v29_vfx.py`):** Added `shockwave_arrival_time_v29()` (exact inverse of blast radius curve), `_oriented_half_height()` rotated ground collision bounds, Coulomb friction damping, and sleep settling to stop resting jitter and ground penetration.
4. **Genuine 3-tone cel shading (`v29_blender_worker.py`):** Added `_apply_cel_shading_v29_1()` (matte cartoon base + stepped `LayerWeight.Facing → ColorRamp(CONSTANT)` shadow/midtone/rim separation) alongside inverted-hull ink outlines.
5. **Strict export & cache validation (`v29_engine.py`):** Bumped `V29_VERSION = "v29.1"`, added `validate_exported_mp4_v29()` (checks resolution, FPS, frame count, container duration, and A/V sync via `ffprobe` *before* reusing cached MP4s), rejects unexpected black frames, and tracks `duplicate_frames`.

### Run & Test

```bash
# Full regression suite (V21 rig test + 74/74 unit tests across V22–V29.1)
python3 v21_motion.py --test
PYTHONPATH=.:tests python3 -m unittest test_v22 test_v23 test_v24 test_v25 test_v26 test_v27 test_v28 test_v29 test_v29_1 -v

# Reproducible 15s railway yard benchmark (resumable frame cache)
python3 v29_engine.py --story v29_bench_railway_15s.json --quality production --samples 8 --out-dir v29_1_outputs
```

### Measured Before vs. After CPU Benchmark (`1920×1080`, 4-core Xeon CPU, no GPU)

| Version / Config | Avg Time / Frame | 450f (15s 1080p30) ETA | Peak RSS | Denoiser |
|---|---:|---:|---:|---|
| V29 baseline (`s=8, thr=0.05`) | `63.46s` | `7.93h` | `2,053 MB` | `OPENIMAGEDENOISE` |
| V29.1 (`s=8, thr=0.05`, 3-tone cel + shockwave alpha) | `78.88s` | `9.86h` | `2,032 MB` | `OPENIMAGEDENOISE` |
| V29.1 (`s=4, thr=0.08`, single cold frame) | `79.84s` | `9.98h` | `2,032 MB` | `OPENIMAGEDENOISE` |

### Honest Remaining Limitations

- **5×–10× CPU speedup target NOT achieved on 4-core CPU Cycles alone:** Adding the transparent shockwave `MixShader` slightly raised ray cost (`63.46s → 78.88s/f`). Reaching 5×–10× at native `1920×1080` requires either a GPU or a non-raytraced rasterizer (EEVEE w/ EGL or layered 2D/3D compositing).
- **Full 450-frame `1080p30` benchmark MP4:** At `78.88s/f`, 450 genuine frames take `~9.86h` sequentially on this 4-core VM; visual verification was performed on native `1920×1080` before/after comparison renders (`v29_vs_v29_1_comparison.png`). Full resumable rendering runs via `v29_engine.py`.
- **Minor framing defect:** In Scene 4 (`t=13.2s`, `v29_1_s8_f0397.png`), the left gantry pillar briefly overlaps the edge of the frame during the escape shot.
- **Test suite:** `python3 v21_motion.py --test` → **PASS** · `test_v22`–`test_v29_1` → **74/74 OK (`22.763s`)**.

---

# AI Cartoon Studio V29 — Premium Hybrid Cinematic Animation Engine

V29 builds directly on V28 (`75dd1c7`) on branch `v29-hybrid-cinematic-engine`, combining **stylized inverted-hull cel/ink outlines** (Cycles-compatible shadow-transparent shader) with **detailed 3D PBR environments**, **deterministic VFX/debris physics**, and **expanded cinematic camera direction**.

### Key V29 Upgrades

1. **Hybrid Cel-Shaded Ink Outlines (`v29_blender_worker.py`):**
   - `Solidify` inverted-hull outlines using a Cycles-compatible **`LightPath.Is Camera Ray ∧ ¬Geometry.Backfacing`** emission/transparent shader (`transparent_max_bounces=8`), so crisp black cartoon outlines hug every limb without darkening or shadowing the inner yellow hoodie, navy jeans, or white sneakers.
2. **Abandoned Industrial Railway Yard (`railway_yard`):**
   - Multi-tone gravel ballast bed, **34 instanced flat wooden sleeper ties** (shared mesh data), **twin brushed-steel rails** reflecting dynamic VFX light, rusted teal corrugated freight boxcar, overhead steel gantry arches + cable, concrete platform curb, warm amber yard signal lamp, golden sunset disc, and distant industrial smokestacks.
3. **Deterministic CPU-Friendly VFX & Physics (`v29_vfx.py`):**
   - Animated glowing crystalline energy core + counter-rotating rings + **dynamic Cycles Point Light**, expanding radial shockwave ring, orbiting energy motes, rising dust puffs, ballistic tumbling loose crates/barrels/rubble (`simulate_debris_v29`), and subtle post-composited pulse flash & escape speed lines.
4. **Expanded Camera Presets & 16:9 `1920×1080 @ 30/60 FPS` Engine (`v29_engine.py`):**
   - Adds `aerial_wide`, `low_angle_track`, `reaction_closeup`, and `escape_wide`.
   - Defaults: `draft` (`640×360@24 s=4`), `preview` (`1280×720@30 s=8`), `production` (**`1920×1080@30 s=16`**, optional `--fps 60`).
   - Preserves Kokoro narration, frame-level lossless PNG recovery, exact `ffprobe` validation, and source-hash caching.

### Run & Test

```bash
# Full regression suite (V21 rig test + 70/70 unit tests across V22–V29)
python3 v21_motion.py --test
PYTHONPATH=.:tests python3 -m unittest test_v22 test_v23 test_v24 test_v25 test_v26 test_v27 test_v28 test_v29 -v

# Reproducible 15-second abandoned industrial railway yard benchmark (resumable frame cache)
python3 v29_engine.py --story v29_bench_railway_15s.json --quality production --samples 8 --out-dir v29_outputs
```

### Hardware & Honest Limitations

- **Hardware:** `4 × Intel(R) Xeon(R) CPU @ 2.00GHz`, `15 GiB RAM`, no GPU, `Blender 4.2.3 LTS` with **`OPENIMAGEDENOISE`** (`s=8, thr=0.05`).
- **Measured `1920×1080` render speed:** `~58–95s/frame` on 4 CPU cores (**`~7.3–7.4h`** sequentially for 450 genuine frames of a full 15s `1080p30` export). Native `1920×1080` visual verification was completed across all 4 benchmark scenes (`v29_railway_15s_storyboard.png`); full 450-frame `1080p30` video export remains resumable via `v29_engine.py`.
- **Visual defect caught & fixed during inspection:** Early renders showed solid-black character shading (Cycles `use_backface_culling` is EEVEE-only and `Solidify` intercepted shadow rays) and unscaled instanced sleeper ties; both were fixed and re-verified visually.
- **Test suite:** `python3 v21_motion.py --test` → **PASS** · `test_v22`–`test_v29` → **70/70 OK (`33.4s`)**.

---

# AI Cartoon Studio V28 — Animation Realism & Cinematic Quality

V28 builds directly on V27.2 (`8fe4299`) on branch `v28-animation-realism`, preserving all working V27.2 features, character identities, and frame-level PNG recovery while targeting real visual and biomechanical flaws.

### Key V28 Upgrades

1. **Universal Natural Movement (`v28_motion.py`):**
   - **Distinct gait cycles:** Upright **inverted-pendulum walk** (`1.35 m/s`, highest at mid-stance) vs. **spring-mass run** (`3.10 m/s`, **true aerial flight phase**) vs. **sprint** (`4.60 m/s`, longer flight phase & higher knee drive).
   - **Genuine 3D heel-to-toe foot pitch** encoded in `foot_dirs` (`+16°` heel strike → `0°` flat → `-20°` toe push-off).
   - **Zero crouched idle/walk** across adult (`max`), child (`kid_max`), and villain (`villain`) proportions.
   - **4-phase combat choreography** (`punch`, `kick`, `flying_kick`, `block`, `dodge`, `jump`, `stagger`): anticipation → fast execution → follow-through → recovery, torso-capsule clearance clamps, and synchronized defender reactions.
   - Blink cycle offset (`+1.4s`) so opening frames show wide expressive eyes.
2. **Character Modelling & Materials (`v28_blender_worker.py`):**
   - **Eliminated mirror-ball head reflections:** Satin matte-gloss black head (`roughness=0.40`, `coat=0.14`, `coat_roughness=0.42`, `specular_ior=0.32`).
   - **Connected organic silhouettes:** `rings=22, segs=32` smoothstep-weighted tubes with subtle cloth fold modulation, **skinned shoulder & hip blend caps**, sculpted rounded kangaroo pocket, angled drawstrings w/ metal aglets, and multi-piece sneakers with ankle collar.
   - **Multi-tone procedural PBR materials** (subtle albedo, roughness, and weave micro-bump variation) with a shared **material cache** (`_MAT_CACHE`).
3. **Enhanced Environments & Lighting (`v28_blender_worker.py`):**
   - Richer `street` (crosswalk, planters/trees, layered storefronts & awnings), `rooftop` (HVAC fan grille, roof access box, cable mid-rail, varied skyline towers), `school` (locker vents, baseboard trim, corkboard), and `bedroom` (woven rug, headboard, pillow, desk, mullioned glowing window).
   - Soft large-area fill & rim lights, `f/9.0` DoF for crisp background readability, `AgX - Medium High Contrast`, and reliable Intel OIDN (`OPENIMAGEDENOISE`) detection with FFmpeg `hqdn3d` fallback when unavailable.
4. **Native 16:9 `1920×1080 @ 30 FPS` Engine (`v28_engine.py`):**
   - `draft`: `640×360 @ 24 FPS` (`s=4`) · `preview`: `1280×720 @ 30 FPS` (`s=8`) · `production`: **`1920×1080 @ 30 FPS` (`s=16`, strictly 16:9)**.
   - Frame-level lossless PNG recovery (`--no-resume` to disable), exact `ffprobe` resolution/FPS/frame-count/duration verification, and temporal luma consistency tracking (`mean_luma_step`).

### Run & Test

```bash
# Full regression suite (V21 rig test + 66/66 unit tests across V22–V28)
python3 v21_motion.py --test
PYTHONPATH=.:tests python3 -m unittest test_v22 test_v23 test_v24 test_v25 test_v26 test_v27 test_v28 -v

# Reproducible 10s original V28 benchmark scenes (CPU-only, resumable frame cache)
python3 v28_engine.py --story v28_bench_movement_10s.json --quality production --samples 8 --out-dir v28_outputs
python3 v28_engine.py --story v28_bench_combat_10s.json --quality production --samples 8 --out-dir v28_outputs
python3 v28_engine.py --story v28_bench_cinematic_10s.json --quality production --samples 8 --out-dir v28_outputs
```

### Measured Native `1920×1080` Intel OIDN CPU Benchmarks (4-core Xeon, no GPU)

| Render (`1920×1080`, `s=8`, `thr=0.05`, Intel OIDN) | Time | PNG Size | Peak Accel | Bone Error | Notes |
|---|---:|---:|---:|---:|---|
| `v28_roof_cu_s8.png` (Max close-up) | `51.05s` | `2,132 KB` | `0.0 m/s²` | `0.0 mm` | Satin head (zero mirror glare), shaded eyes |
| `v28_move_street_s8.png` (Movement: `street`) | `59.42s` | `2,199 KB` | `4.6 m/s²` | `0.0 mm` | Upright running on crosswalk w/ storefronts & trees |
| `v28_combat_rooftop_s8.png` (Combat: `rooftop`) | `75.07s` | `2,225 KB` | `4.6 m/s²` | `0.0 mm` | Max punch vs Villain block (`6` collisions, `0.04 cm/f` slide) |
| `v28_cine_school_s8.png` (Cinematic: `school`) | `75.32s` | `2,250 KB` | `4.6 m/s²` | `0.0 mm` | Max & Luna in corridor (`0.0278 cm/f` slide) |
| `v28_bed_kid_s8.png` (Universal Rig: `bedroom`) | `41.52s` | `2,087 KB` | `4.6 m/s²` | `0.0 mm` | Kid Max walking upright (`0.918 m/s` scaled pace) |

### Honest Remaining Limitations

- **Full 3 × 10s `1920×1080@30` (900 genuine frames) CPU render time:** At the measured average **`60.48s/frame`** (`s=8` Intel OIDN, peak RSS `2,018 MB`), **one** 300-frame 10s `1080p30` video takes **`~5.04 hours`** sequentially on this 4-core CPU VM without a GPU (**~15.1 hours** for all three benchmarks). Accordingly, final visual verification was performed on **native `1920×1080` Intel OIDN keyframe renders** across all environments and actions; full 300-frame `1080p30` video exports remain resumable via `v28_engine.py` on multi-core CPU or GPU hardware.
- **Test suite:** `python3 v21_motion.py --test` → **PASS** · `test_v22`–`test_v28` → **66/66 OK**.

---

# AI Cartoon Studio V27 — Natural Motion & Cinematic Perfection

V27 builds directly on V26 (`fe35752`) and V25 (`0b7e73c`) to fix the **4 verified root causes** behind sluggish/robotic motion and camera clipping:

### Verified Root Causes & Fixes

1. **Slow hardcoded speeds & full-duration cubic easing (`v27_motion.py`):** V26 used `0.78 m/s` walk / `1.45 m/s` run with full-segment `smooth(u)` easing. Replaced with **realistic human speeds** (`walk 1.35`, `fast_walk 1.70`, `run 3.10`, `sprint 4.60 m/s`), **trapezoidal accel / steady-cruise / decel velocity profiles**, **momentum preservation** across consecutive locomotion segments (`walk → run` never brakes to zero), and **cumulative gait phase continuity**.
2. **Frame-rate-dependent camera damping & clipping (`v27_camera.py`, `v27_blender_worker.py`):** V26 used `prev.lerp(cur, 0.32)` with zero wall or character-head collision avoidance. Replaced with **exponential time-based damping** (`alpha = 1 - exp(-dt / tau)` — identical across 24/30/120 Hz), **instant hard-cut reset**, **environment wall/floor bounds clamping**, and **character-head occlusion avoidance**.
3. **Narration-driven pacing (`v27_pacing.py`):** `compile_narration_shots_v27()` compiles dynamic, non-repetitive shots aligned to dialogue/reaction/action beats (targeting ~32 visual changes per 40.4s).
4. **Black-frame & smoothness QA (`v27_engine.py`):** automated per-frame black-frame check + `measure_temporal_smoothness()`.

### Before vs. After Speed Measurements (Max, `scale=1.0`)

| Action | V26 Baseline | V27 Fixed (avg / cruise) | Target Range |
|---|---:|---:|---:|
| `walk` | `0.78 m/s` | **`1.35 / 1.59 m/s`** | `1.2–1.5 m/s` |
| `fast_walk` | — | **`1.70 / 2.00 m/s`** | `1.5–1.9 m/s` |
| `run` | `1.45 m/s` | **`3.10 / 3.65 m/s`** | `2.5–4.0 m/s` |
| `sprint` | — | **`4.60 / 5.41 m/s`** | `4.0–6.0 m/s` |
| `walk_back` | `0.78 m/s` | **`0.95 / 1.12 m/s`** | Natural cautious pace |
| `strafe_left` | `0.78 m/s` | **`1.10 / 1.29 m/s`** | Athletic lateral pace |

### Run & Test

```bash
# Full regression suite (V21 rig test + 61 unit tests across V22–V27; install the audio dependencies for all tests)
python3 v21_motion.py --test
PYTHONPATH=.:tests python3 -m unittest test_v22 test_v23 test_v24 test_v25 test_v26 test_v27 -v

# Render with V27.2 engine (continuous 120 Hz trajectory + Blender 4.2.3 LTS OIDN + frame recovery)
python3 v27_engine.py --story my_scene.json --quality draft --out-dir v27_outputs
python3 v27_engine.py --story my_scene.json --quality preview --out-dir v27_outputs
python3 v27_engine.py --story my_scene.json --quality production --out-dir v27_outputs
# Optional: override samples (--samples 8 w/ OIDN gives 33.2% faster 1080p renders at near-identical clarity)
python3 v27_engine.py --story my_scene.json --quality production --samples 8 --adaptive-threshold 0.05 --out-dir v27_outputs
# Disable frame-level PNG resume if desired
python3 v27_engine.py --story my_scene.json --quality production --no-resume --out-dir v27_outputs
```

### Quality-Dependent Production Defaults (`QUALITY_DEFAULTS_V27`)

| Preset | Resolution | FPS | Samples | Adaptive Threshold | Notes |
|---|---|---:|---:|---:|---|
| `draft` | `640×360` | `24` | `4` | `0.05` | Fast motion debugging |
| `preview` | `1280×720` | `30` | `12` | `0.03` | Balanced CPU + Intel OIDN |
| `production` | `1920×1080` | `30` | `16` | `0.025` | Native Full HD + Intel OIDN when supported (benchmark override: `--samples 8 --adaptive-threshold 0.05`) |

### V27.2 Mixed-action continuity & export verification

- All action poses use the integrated trajectory's world-space root. Talk, guard, punch and similar upper-body actions preserve the trajectory's planted lower body. Full-body poses are re-anchored and cross-faded at both segment boundaries.
- Actual production solver regression: walk → run → talk → walk → idle now peaks at 3.10 m/s, 4.20 m/s² and 0.0235 cm/frame grounded-foot slide (previously 17.29 m/s, 518.74 m/s² and 24.51 cm/frame in the same mixed-action test).
- Foot landing now uses the integrated future root at touchdown and the upcoming stance travel, rather than targeting a point behind the moving character. The original 5-second benchmark had a minimum knee height of -0.087 m (below the floor); the revised solver measures +0.372 m, with natural walk/run step cadence, 4.2 m/s² peak acceleration and 0.0081 cm/frame stance slide for Max. The new regression checks Max, Young Max and Villain.
- Turning, kicking and jumping still have measurable grounded-foot displacement during full-body transitions; V27.2 fixes root discontinuities but does not claim perfect foot contact for those actions.
- PNG recovery rejects corrupted, wrong-format and wrong-size frames. FFmpeg failure or incorrect decoded MP4 resolution, frame rate, frame count or container duration now fails export rather than reporting success.
- OIDN is enabled by direct capability assignment. Builds without it report a warning and use a gentle FFmpeg denoise fallback; this is not equivalent to Intel OIDN. Output metadata reports the denoising path and adaptive threshold.
- On the review environment (Blender 4.3.2 without OIDN), 58 of 60 regression tests passed; the two failures require unavailable Kokoro/Rhubarb/audio dependencies. All V27 tests passed in that run. Native 1080p frames were rendered but a complete 5-second Cycles export was not verified there.
- Reproducible original 5-second motion/clarity benchmark (16:9, native 1080p, 30 fps):

```bash
python3 v27_engine.py --story v27_motion_quality_5s.json --quality production --out-dir v27_outputs
```

Expect a long CPU render; frame recovery resumes completed PNGs for an unchanged cache key. Judge the rendered video, not just numerical metrics, before publishing.

### Merged `origin/main` Fixes Integrated

- Merged commits `2ebb048`, `6dde89a`, and `6a43b52` cleanly into `v27-natural-motion-perfection`.
- Wired `main`'s **stride-fitted complete steps** and **planted-foot pivot turns** into `v27_motion.py`.
- Wired `main`'s **Blender `BVHTree` geometry ray-casting collision avoidance** (re-validated *after* exponential damping) plus **animated `lens` & `dof.focus_distance` keyframes** into `v27_blender_worker.py`.
- Verified **Benchmark A** (`v27_bench_a_movement.mp4`, `640×360 @ 24 FPS`, 240 frames, `192.95s`, `681.7 MB` RSS, `2.17 MB`, `7` narration-driven shots, `avg_shot_sec=1.43s`, **`0` black frames**, **`0.0 mm` bone-length error**, Kokoro `am_adam` + kinetic captions).

### Production Integration & Ultra-Clear Rendering (`v27.1` — `v27_trajectory.py` + Blender 4.2.3 LTS OIDN)

1. **Continuous 120 Hz trajectory wired into `v27_engine.py`:** `_solve_scene_motion_v27()` now uses `build_continuous_trajectory_v27()` + `sample_trajectory_pose_v27()` directly in production (tagged `"motion_engine": "v27_trajectory_120hz"`), delegating non-locomotion actions (`talk`, `kick`, `punch`, `block`, `jump`, `turn_around`, `stagger`, `celebrate`) to `evaluate_actor_timeline_v27()` with `0.16s` `blend_poses_v25` cross-fades. `v27_trajectory.py` is included in cache invalidation hashes.
2. **Frame-level lossless PNG recovery (`v27_engine.py`, `v27_blender_worker.py`):** Renders persist to `cache_dir/frames_<cache_key>/` and `detect_frame_recovery_status()` validates every PNG so interrupted runs re-render *only* missing/corrupt frames (verified: deleting `frame_0061.png` out of 120 detects `119` valid, `[61]` missing).
3. **Official Blender 4.2.3 LTS + Intel OpenImageDenoise (`OPENIMAGEDENOISE`):** Installed at `~/.local/bin/blender` (auto-preferred by `v25_engine.find_blender()`), with `use_persistent_data=True`, firefly clamping (`10.0` / `5.0`), `AgX - Medium High Contrast`, moderate `f/8.0` DoF, and H.264 `-crf 17 -preset medium` encoding.

| Metric (End-to-End `v27_engine.py` Production Solver) | Previous V27 | **V27.1 Production (`v27_trajectory_120hz`)** | Target |
|---|---:|---:|---|
| Peak acceleration (`idle→walk→run→walk→idle`) | `89.74 m/s²` | **`4.20 m/s²`** | `2–5 m/s²` |
| Peak speed (`run`) | `5.17 m/s` (spike) | **`3.10 m/s`** | `2.5–4.0 m/s` |
| Stance foot slide (incl. transitions) | `0.95–1.21 cm/frame` | **`0.0133 cm/frame`** (`0.0035` standalone, `0.0000` locked) | `< 0.1 cm/frame` |
| Bone-length error | `0.0 mm` | **`0.0 mm`** | `< 1.0 mm` |

| Native `1920×1080` Render (4-core Xeon CPU) | Blender / Denoiser | Samples / Threshold | Time | Speedup vs `s=16` | Visual Clarity |
|---|---|---|---:|---:|---|
| `hd_before_no_oidn_s4.png` | Ubuntu 4.0.2 (no OIDN) | `s=4` | `13.73s` | — | Heavy salt-and-pepper grain |
| **`roof_oidn_s8.png`** | **4.2.3 LTS + Intel OIDN** | **`s=8, thr=0.05`** | **`37.45s`** | **`33.2% faster`** | **Clean & sharp, virtually identical to `s=16`** |
| **`hd_after_oidn_s16.png`** | **4.2.3 LTS + Intel OIDN** | **`s=16, thr=0.03`** | **`56.08–56.18s`** | Baseline | **Crystal clear, zero grain** |
| `hd_after_oidn_s32.png` | 4.2.3 LTS + Intel OIDN | `s=32, thr=0.025` | `95.38s` | `-70.1%` | Identical clarity, 1.7× slower |
| `roof_bounces2.png` (2-bounce test) | 4.2.3 LTS + Intel OIDN | `s=16, max_bounces=2` | `56.51s` | `-0.8%` | No speedup — kept 4-bounce GI |
| `street_bounces2.png` (2-bounce test) | 4.2.3 LTS + Intel OIDN | `s=16, max_bounces=2` | `38.46s` | `-7.8%` (vs `35.69s`) | No speedup — kept 4-bounce GI |
| `hd_rooftop_two_chars.png` | 4.2.3 LTS + Intel OIDN | `s=16` | `87.19s` | — | Clean window reflections, soft shadows |
| `hd_school_indoor.png` | 4.2.3 LTS + Intel OIDN | `s=16` | `98.25s` | — | Spotless lockers & terrazzo floor |

### Honest Limitations

- **Full 40s `1920×1080@30` (1,200f) Cycles CPU runtime:** Even with the measured `33.2%` speedup from `s=8, thr=0.05` + Intel OIDN (`37.45s/frame` on rooftop), 1,200 frames sequentially on 4 CPU cores without a GPU takes ~12–20 hours (and ~15–30 hours at `s=16`). Full HD clarity was verified on native `1920×1080` stills; full 40s `1080p30` video export remains pending GPU or multi-machine CPU rendering.
- **Test suite:** `python3 v21_motion.py --test` → **PASS** · `PYTHONPATH=.:tests python3 -m unittest test_v22 test_v23 test_v24 test_v25 test_v26 test_v27 -v` → **58/58 OK (`20.565s`)**.

---

# AI Cartoon Studio V26 — Premium Cinematic Quality & Natural Animation

V26 builds directly on V25 (`0b7e73c`) with **layered animation & additive organic secondary motion** (`v26_motion.py`), **textured PBR materials & higher-res smoothstep-weighted character meshes** (`v26_blender_worker.py`), **3-point cinematic lighting**, **subject-locked Depth of Field**, **smooth damped camera trajectories** (`dolly_in`, `orbit_slow`, `high_angle`, `extreme_closeup`), and **source-hash caching** (`v26_engine.py`). All V25 functionality and fixes (`0.001 cm` Blender bone accuracy, `0.002–0.032 cm/frame` foot locking, gaze-aware camera) are preserved.

### Key V26 Upgrades

- **Layered Motion (`v26_motion.py`):** additive breathing/head sway (bone-length preserving, zero added foot sliding), upper/lower body layering (`walk` legs + `talk`/`point`/`guard` arms), subframe `120 Hz` curve evaluation, and `measure_temporal_smoothness()`.
- **Upgraded Characters (`v26_blender_worker.py`):** `rings=16, segs=26` smoothstep-weighted capped skinned tubes, procedural Noise fabric micro-bump & roughness, hoodie hem rib, sleeve cuffs, drawstring metal aglets, and rounded sneaker toe caps.
- **Detailed Environments & Lighting:** procedural concrete/asphalt/terrazzo/wood textures, rooftop parapet coping cap/HVAC/antenna/beacon, school lockers w/ metal handles & ceiling light strips, street lamp glows, bedroom bed/blanket/window glow, 3-point key/fill/rim lighting, AgX color management, and subject-locked Depth of Field.
- **Verification:** `python3 v21_motion.py --test` → **PASS** · `PYTHONPATH=.:tests python3 -m unittest test_v22 test_v23 test_v24 test_v25 test_v26 -v` → **40/40 OK**.
- **Rendered Samples:** `v26_max_cinema_10s.mp4` (`640×360 @ 24 FPS`, exact `240` frames, `5.55 MB`, 5 shots: `wide_est`, `dolly_in`, `medium_3q`, `low_hero`, `orbit_slow`, Kokoro + Rhubarb + kinetic captions), plus side-by-side `v25_vs_v26_comparison.png` and 4-environment `v26_showcase_sheet.png`.
- **Honest CPU Limitations:** Ubuntu 24.04's packaged `blender 4.0.2` lacks OIDN (`DENOISERS: []`, uses FFmpeg `hqdn3d`) and bundled `numpy` (needed for `io_scene_gltf2`; native `.blend` retargeting works out of the box). On 4 CPU cores without GPU/OIDN, `1920×1080 @ 30 FPS` (600 frames) takes **~2.5 hours** sequentially, so this VM rendered `640×360 @ 24 FPS` proof footage while `--quality production` targets multi-core/GPU workstations.

```bash
python3 v26_engine.py --story my_scene.json --quality draft --samples 4 --out-dir v26_outputs
python3 v26_engine.py --story my_scene.json --quality production --samples 8 --out-dir v26_outputs
```

---

# AI Cartoon Studio V25 — Cinematic Animation Quality & Blender Skeletal Backend

V25 upgrades V24 with a **real 18-bone hierarchical Blender 4.0.2 `ARMATURE` + deformable skinned Cycles CPU backend**, fixes **continuous 2D heading/turn/bone-length motion defects**, enforces **single-pass Kokoro ONNX + Rhubarb Lip Sync**, and adds **source-hash & voice-model-aware content-addressed cache invalidation**.

### Fixed Defects

1. **Continuous 2D (X & Y) movement & turn persistence** → `v25_motion.compute_segment_states()` and `_solve_segment_pose_2d()` center local locomotion before rotating around Z and translating to world `(x, y)`. A `walk → turn 90° → walk` sequence now moves cleanly along `+Y` with zero teleport jump.
2. **Custom turn angles rotate every joint** → `_rotate_pose_around_root()` rotates head, torso, arms, legs, and `foot_dirs` consistently across arbitrary turn angles (`45°`, `90°`, `135°`, `180°`).
3. **Bone-length invariance during pose blending** → `blend_poses_v25()` uses shortest-arc angle/direction slerp + reapplied 2-bone IK (`solve_ik2`) on both arms and legs + ankle ground clamping (`< 1e-3 m` error).
4. **Forward, backward & sideways locomotion** → supports `walk`, `run`, `walk_back`, `strafe_left`, and `strafe_right`.
5. **Real Blender skeletal animation (no longer empty armature)** → `v25_blender_worker.py` builds an **18-bone hierarchical `ARMATURE`**, **5 continuous skinned tube meshes** with **capped ends** and **parallel-transported ring frames** (zero elbow/knee twisting or hollow seams), rest-relative quaternion pose keyframing, bone-parented accessories/hands/shoes/face, and GLB/glTF/`.blend` skeleton discovery & retargeting (`AUTO_BONE_ALIASES` + custom `bone_map`, explicit error on missing/unsupported assets).
6. **Full 2D (X, Y) camera tracking & front-3/4 close-ups** → `closeup_speaker` and `reaction_listener` orbit to the speaking character's actual facing angle across both axes.
7. **Source-hash & model-aware cache invalidation** → `cache_key_v25()` hashes renderer source files (`v25_*.py`, `v24_*.py`, `v23_profiles.py`, `v22_characters.py`), Kokoro model/voices fingerprints, Blender version string, resolution, fps, assets, and config.
8. **Single-pass Kokoro + Rhubarb dialogue** → `synth_dialogue_once()` + `mix_scene_audio_from_bundle()`.
9. **Validated camera shot timelines** → `v24_camera.validate_shot_timeline()` guarantees monotonic `[0, duration]` bounds with zero gaps/overlaps.

### Install & Run

```bash
python3 -m pip install numpy vtk pillow kokoro-onnx scipy soundfile
# Optional Blender Cycles CPU backend (Ubuntu/Debian):
sudo apt-get install -y blender
# Optional Rhubarb Lip Sync 1.13.0 on PATH (auto-detected)

# Render with real Blender Cycles CPU skeletal backend (draft / preview / production)
python3 v25_engine.py --renderer blender --quality draft --samples 4 --out-dir v25_outputs
python3 v25_engine.py --renderer blender --quality production --samples 8 --out-dir v25_outputs

# Fast VTK CPU draft/production mode
python3 v25_engine.py --renderer vtk --quality production --out-dir v25_outputs

# Full regression suite (V21 rig test + V22–V25 unit tests)
python3 v21_motion.py --test
PYTHONPATH=.:tests python3 -m unittest test_v22 test_v23 test_v24 test_v25 -v
```

### Measured Blender Cycles CPU Performance (4-core Linux VM, no GPU)

| Render | Backend | Resolution / FPS | Frames | Time | Per-frame | Peak RSS | Size | Notes |
|---|---|---|---:|---:|---:|---:|---:|---|
| `bench_walk_turn_walk.mp4` | Blender 4.0.2 Cycles CPU (skeletal) | 640×360 @ 24 | 60 | 56.4s | 0.94s | — | 0.42 MB | Walk +X → turn 90° → walk +Y |
| `bench_run_jump.mp4` | Blender 4.0.2 Cycles CPU (skeletal) | 640×360 @ 24 | 48 | 78.3s | 1.63s | — | 0.51 MB | Run + parabolic jump |
| `bench_combat.mp4` | Blender 4.0.2 Cycles CPU (skeletal) | 640×360 @ 24 | 48 | 89.5s | 1.87s | — | 0.57 MB | Kick vs block + recoil |
| `bench_retarget.mp4` | Blender 4.0.2 Cycles CPU (skeletal) | 640×360 @ 24 | 36 | 86.1s | 2.39s | — | 0.79 MB | Max (`1.0×`) & Kid Max (`0.68×`) side-by-side |
| `bench_dialogue_cam.mp4` | Blender 4.0.2 Cycles CPU (skeletal) | 640×360 @ 24 | 48 | 77.3s | 1.61s | — | 0.43 MB | Medium → front-3/4 close-up |
| `v25_max_blender_10s.mp4` | Blender 4.0.2 Cycles CPU (skeletal) | 640×360 @ 24 | 240 | 422.3s | 1.76s | 673.2 MB | 3.27 MB | 5 shots, Kokoro (`am_adam`/`am_fenrir`) + Rhubarb + captions |
| `hd_probe_v3_0.png` | Blender 4.0.2 Cycles CPU (skeletal) | **1920×1080** (1f) | 1 | 15.8s | 15.78s | — | — | Single-frame Full HD speed probe (`samples=4`) |

### Measured P0 Quality Fixes (Baseline `0fbb6c1` → Fixed)

| Metric | Baseline (`0fbb6c1`) | Fixed | Improvement |
|---|---:|---:|---:|
| Evaluated Blender `Hand_R/L` error | `37.56 cm` | **`0.001 cm`** | **37,560× lower** |
| Evaluated Blender `Foot_R/L` error | `20.99 cm` | **`0.001 cm`** | **20,990× lower** |
| Stance foot slide — `walk` | `7.38 cm/f` | **`0.032 cm/f`** | **230× lower** |
| Stance foot slide — `walk_back` | `7.80 cm/f` | **`0.032 cm/f`** | **244× lower** |
| Stance foot slide — `strafe_left` | `5.51 cm/f` | **`0.002 cm/f`** | **2,755× lower** |
| Stance foot slide — `strafe_right` | `5.51 cm/f` | **`0.002 cm/f`** | **2,755× lower** |
| Stance foot slide — `run` | `9.01 cm/f` | **`0.004 cm/f`** | **2,252× lower** |

### V25 camera and turn-contact fixes

- Build a static world-space BVH of visible environment meshes before placing the characters. Test each camera sightline, move the camera in front of obstructions with clearance, compensate focal length for the shorter distance, and try alternate azimuths in tight spaces.
- Turn in place using alternating lifted steps and fixed support-foot anchors, with reach-aware two-bone IK. Complete each locomotion segment with both feet grounded rather than stopping mid-swing.
- Independent CPU verification: all 14 V25 tests passed, including wall obstruction, unobstructed camera identity, turn contact over ±90°/±180° and intermediate angles, and complete gait endpoints. The V21 rig test passed; 36/38 earlier/current unit tests passed together. The two audio-dependent tests failed in the review environment because speech synthesis and Rhubarb were unavailable.
- The school-wall close-up that previously rendered almost black (mean RGB 0.4/255) rendered successfully after the correction (mean RGB 150.6/255). Four 640×360 Cycles test frames decoded and were checked. Standalone turns of 1–3 seconds at 30 fps had maximum grounded ankle displacement of 0.005 cm/frame or less under the 5 mm contact-height threshold tested.
- These tests cover static set geometry and sampled turn sequences. Dynamic occluders and the complete 20-second Full HD production video still need visual validation.

### Honest Limitations

- **No OpenImageDenoise (OIDN) in Ubuntu 24.04's packaged Blender 4.0.2:** `bpy` reports `DENOISERS: []`. Cycles denoising falls back to FFmpeg `hqdn3d=3:2:4:3` temporal/spatial denoising; installing an official Blender binary from blender.org enables native OIDN.
- **Ubuntu packaged Blender Python lacks `numpy`:** `io_scene_gltf2` (`.glb`/`.gltf` import/export) requires `numpy` inside Blender's Python environment. Native `.blend` save/append/retarget roundtrip works out of the box and is verified in `tests/test_v25.py`.
- **Full HD Cycles CPU render time:** At `15.78s/frame` (`1920×1080`, `samples=4` on 4 CPU cores without GPU or OIDN), 600 frames would take **~2.5 hours** sequentially. Use `--quality draft` for fast iteration on CPU-only machines and reserve `--quality production` for multi-core/GPU hosts or overnight runs.
- Built-in Blender characters use procedural 5-tube continuous skinned meshes over an 18-bone armature (clean cartoon silhouettes, no twisted seams); hand-sculpted organic cloth/facial blend-shape meshes can be supplied via external `.glb`/`.gltf`/`.blend` models (`glb_path`).

---

# AI Cartoon Studio V23 — Hybrid Cinematic Storytelling & Episode Assembler

V23 builds on V22 with **cel-outlined 3D character rigs**, a reusable multi-age/costume `CharacterProfile` registry (`max`, `kid_max`, `villain`, `luna`, `dad`, `moretti`, `officer`), **10 facial expressions**, **parabolic jump gravity**, **continuous swept collision detection**, a **hybrid 2D cutout + parallax storytelling pipeline**, **reusable storytelling environments & props**, **kinetic word-by-word captions**, and a **SHA-256 cached multi-scene episode assembler** — all **100% CPU-compatible with zero mandatory GPU or paid APIs**. See [`ARCHITECTURE_V23.md`](ARCHITECTURE_V23.md) for the module map.

### Install & run

```bash
python3 -m pip install numpy vtk pillow
# FFmpeg required; Kokoro TTS, Rhubarb Lip Sync, and SciPy are optional (system TTS + audio-based mouth estimator are used as clearly reported fallbacks).
python3 studio.py
# Open http://127.0.0.1:8765/v23 (minimal 8-step workflow portal)
```

### CLI examples

```bash
# Render all 6 mandatory V23 benchmarks (draft 640×360 @ 24 fps)
python3 v23_episode.py --benchmark all --quality draft --out-dir v23_outputs

# Custom story-to-video JSON/text CLI (with selective scene regeneration)
python3 v23_episode.py --story custom_story.json --quality draft --out-dir v23_outputs
python3 v23_episode.py --story custom_story.json --preview-scene s2_clash --quality draft --out-dir v23_outputs
python3 v23_episode.py --story custom_story.json --force-scene ch4_promise_table --quality draft --out-dir v23_outputs

# Native Full HD 1080p @ 30 fps fight benchmark
python3 v23_episode.py --benchmark fight --quality high --out-dir v23_outputs/high

# Regression tests (V21 + V22 + V23 — 18/18 unit tests + V21 rig tests)
python3 v21_motion.py --test
PYTHONPATH=.:tests python3 -m unittest test_v22 test_v23 -v
```

### Measured CPU performance (headless Linux, no GPU)

| Benchmark | Resolution / FPS | Frames | Render time | Peak RSS | Size | Notes |
|---|---|---:|---:|---:|---:|---|
| `fight` (`draft`) | 640×360 @ 24 | 240 | 44.88s | 386.6 MB | 773 KB | 1 swept collision + SFX, dynamic camera cuts + reverse close-up |
| `dance` (`draft`) | 640×360 @ 24 | 240 | 27.92s | 431.7 MB | 1,607 KB | Beat-grid neon stage + Luna full-body choreography |
| `dialogue` (`draft`) | 640×360 @ 24 | 240 | 26.80s | 431.7 MB | 1,040 KB | Active-speaker reverse cuts, Dad mustache + Max close-ups |
| `image` (`draft`) | 640×360 @ 24 | 240 | 73.55s | 431.7 MB | 647 KB | Auto-segmented 2D cutout + parallax + lip-sync + kinetic captions |
| `story30` (`draft`) | 640×360 @ 24 | 720 | 159.02s | 431.7 MB | 2,369 KB | 3 scenes: sepia flashback, noir street + police car, hybrid 2D |
| `story60` (`draft`) | 640×360 @ 24 | 1,440 | 105.21s | 449.7 MB | 5,726 KB | 6 scenes — **3/6 SHA-256 cache hits** (`s1`–`s3` reused instantly) |
| `walk_run_10s` (`draft`) | 640×360 @ 24 | 240 | 28.82s | 386 MB | 623 KB | Custom JSON: walk → forward-leaning run → idle past police car |
| `custom_story_60s` (`draft`) | 640×360 @ 24 | 1,440 | 240s | 432 MB | 5,165 KB | 6 custom chapters (*The Quiet Bell*) across 3D, hybrid 2D & dance |
| **`custom_story_3min`** (`draft`) | **640×360 @ 24** | **4,320** | **50.62s** | **374.8 MB** | **15,721 KB** | **18 scenes / 180.03s** — **17/18 cache hits** + 1 edited scene rerender |
| `fight` (`high`) | **1920×1080 @ 30** | **300** | **156.55s** | **579.4 MB** | **2,389 KB** | Native Full HD CPU-only proof (1.92 fps, 1 collision) |

### V23 changelog (over V22)

- Added `v23_profiles.py`: serializable `CharacterProfile` registry (7 characters, kid/teen/adult scales, hoodie/suit/trenchcoat/uniform costumes), 10 expression presets, cel-style inverted-hull outlines, and properly oriented accessories (fedoras, uniform hats, glasses, ties, badges, mustache).
- Added `v23_environments.py`: modular environments (`rooftop`, `street` with flashing police car, `dining_room` with flickering birthday cake candles, `dance_stage`, `office`, `bedroom`, `restaurant`, `hospital`, `school`, `fantasy`) plus pure-NumPy color grading LUTs (`sunset`, `noir`, `flashback`, `warm`, `neon`).
- Added `v23_hybrid.py`: edge flood-fill character matting, heuristic joint detection with manual overrides, articulated 2D limb rotation, parallax depth, subtle drifting dust motes, and animated lip-sync mouth overlay.
- Added `v23_episode.py`: parabolic jump gravity, continuous swept segment-vs-sphere collision detection, dynamic camera cuts (wide/medium/active-speaker reverse close-ups/low-angle hero) with controlled impact shake, auto-fitted kinetic word-by-word captions, SHA-256 per-scene caching, and FFmpeg episode stitching.
- Added `v23.html` portal linked at `/v23` in `studio.py`/`studio.html`, `ARCHITECTURE_V23.md`, and `tests/test_v23.py`.

### Honest limitations

- When Kokoro TTS, Rhubarb Lip Sync, or SciPy are absent locally, V23 clearly reports fallback to system TTS (`say` / `espeak-ng` / `espeak`) and audio-based mouth-shape estimation (`X`, `A`–`G`).
- Single-image flood-fill segmentation removes flat backgrounds only; it does **not** recover hidden rear limbs or occluded backdrops from flattened artwork.
- 3D characters use procedural VTK meshes with smooth connected overlaps and inverted-hull cel outlines (CPU-only, no Blender runtime needed), not film-grade sculpted meshes or cloth physics.
- `1080p @ 30 fps` renders at ~1.92 fps on headless CPU; use `draft` for fast iteration and `story60` scene caching when tweaking individual shots.

---

# AI Cartoon Studio V22 — Production Quality 3D Animation

V22 adds reusable connected 3D characters (**Max** and **Villain**), multi-action combat sequencing with active-frame collision detection, voice + lip-sync integration, cinematic camera direction, custom background backplates, and a minimal web UI (`/v22`) — while keeping every existing V21 feature intact and remaining **100% CPU-compatible with zero paid APIs**.

### Install & run

```bash
python3 -m pip install numpy vtk pillow
# FFmpeg required; Kokoro TTS, Rhubarb Lip Sync, and SciPy are optional (system TTS + multi-shape audio estimator are used as clearly reported fallbacks).
python3 studio.py
# Open http://127.0.0.1:8765/v22
```

### CLI examples

```bash
# Phase 1: 4-angle character turnaround sheets
python3 v22_engine.py --turnaround max --output max_turnaround.png
python3 v22_engine.py --turnaround villain --output villain_turnaround.png

# Full 10s Standard benchmark (1280×720 @ 30 fps, exact 300 frames)
python3 v22_engine.py \
  --characters "Max, Villain" \
  --movement "Max approaches, raises his guard, dodges a punch, performs a flying kick, lands, speaks and delivers a final kick." \
  --partner-movement "Villain guards, punches, blocks the flying kick, recovers and reacts to the final strike." \
  --camera "Wide tracking shot, medium combat shot, dialogue close-up, wide impact shot." \
  --dialogue "Max: Not today!" \
  --duration 10 --quality standard --output v22_benchmark_10s.mp4 --sheet v22_benchmark_sheet.png
```

Quality presets: `draft` (`640×360 @ 24 fps`), `standard` (`1280×720 @ 30 fps`), `high` (`1920×1080 @ 30 fps`).

### Measured CPU performance & checks

Measured on headless Linux CPU (no dedicated GPU):
- **Draft movement test (`640×360 @ 24 fps`, 192 frames):** 22.3s (8.61 fps), 366.8 MB peak RSS.
- **Standard 10s benchmark (`1280×720 @ 30 fps`, exact 300 frames):** 78.2s (3.84 fps), 447.1 MB peak RSS, `max_bone_error_m = 0.0`, `min_ankle_clearance_m = 0.0`, `max_planted_foot_slide_m = 0.000024m`.
- **Tests:** `python3 v21_motion.py --test` and `PYTHONPATH=.:tests python3 -m unittest test_v22 -v`.

### Honest limitations

- When Kokoro/Rhubarb/SciPy are not installed locally, V22 clearly reports its fallback to system TTS (`say` / `espeak-ng` / `espeak`) and the audio-based multi-shape mouth estimator (`X`, `A`–`G`).
- Uploaded background images are rendered as static 2D backplates behind the 3D rigs; flattened character images are **not** automatically converted into 3D rigs.
- Geometry is stylized procedural VTK shading (zero GPU/Blender runtime requirement), not film-grade sculpted meshes or cloth simulation.
- High (`1920×1080`) renders take noticeably longer on CPU laptops; use `draft` for fast iteration.
- Unrecognized prompt clauses are reported in `warnings` rather than silently ignored.

## Legacy V22 — standalone Blender CPU preview

Render [two example shots](v22.json) with Blender 4.3 (including NumPy) and FFmpeg with libx264 on PATH. Run in the repository root. On macOS replace `blender` with `/Applications/Blender.app/Contents/MacOS/Blender` if needed.

```sh
blender -b --python-exit-code 1 -P v22_blender.py -- v22.json preview.mp4 --percent 25 --fps 12 --samples 4
```

Edit the JSON array to sequence independent shots. Each uses a V21 prompt (see below), a rig (max or nova), camera (track, push or orbit), sky (day or dusk) and optional seconds to stretch the action. Each shot resets the character on the rooftop. This CLI uses procedural joints, with no VTK dependency, imported skeletons or lip sync. The browser studio and its Kokoro controls remain unchanged.

Omit `--portrait` for landscape. Use `--percent 100` for 1280×720 or 720×1280. Defaults are 50%, 24 fps and 8 Cycles samples. Raise samples for less grain. Allow temporary disk space for the full PNG sequence. Choose a fresh MP4 name each run.

Add `--audio narration.wav` to mux an existing Kokoro export. Match shot lengths to the narration first. Short tracks are padded with silence and longer tracks cut at the end of the video. Without this option output is silent.

## AI Cartoon Studio V21 — CPU motion benchmark

V21 adds a local 3D procedural motion benchmark alongside the existing 2D studio. Install Python NumPy and VTK (`python3 -m pip install numpy vtk` in your environment) and FFmpeg, then run `python3 studio.py` and open **3D benchmark**. Choose Max or Nova and enter a short ordered prompt such as `walk, kick quickly, recover`. Supported actions are walk, run, jump, kick, recover, wait and stop; speed modifiers can appear before or after an action. At most eight actions and one kick after locomotion are supported.

CLI: `python3 v21_motion.py --prompt 'walk, kick quickly, recover' --rig max --output sample.mp4`. Run `python3 v21_motion.py --test` for joint lengths, floor clearance, planted walking feet, action order and speed regression tests on both rigs. The silent 640×360, 24 fps Max and Nova samples were rendered and decoded in a CPU software-rendering environment. Face animation, voice and lip-sync are deferred. This is a constrained procedural benchmark, not arbitrary prompt-to-video or imported-character retargeting; animation quality remains stylized, and the complete browser flow and MacBook performance have not been independently verified.

## V20 — character movement

* In a 2D character storyboard, try a 10-second shot with **walk then jump then flying kick then talk then kick** and partner **idle then block then block then idle then recoil**. Select the lead as speaker. Set both floors, check joint markers and click **Align partner for strike sequence**. This keeps the first contact and searches for the most reachable follow-up strikes. Check the preview for misses. The rig still uses peak-extension collision checks.
* Jump, flying kick, kick and punch have bounded durations centered in each beat. Walking and running use alternating world-space foot targets and two-bone IK within leg reach. Use separate, clean full-body cutouts and a clean background. A flattened scene can go straight to Wan.
* **Import COCO-17 arm motion** accepts a JSON object with a frames array of 2–900 equally spaced poses, each containing 17 pixel [x,y] pairs in COCO order. Use visible shoulders, elbows and wrists at indices 5–10, in the same orientation as the unmirrored artwork. Use the same scale on both axes. This retargets tracked arms for idle, talk, wave, walk and run across the shot. It does not extract poses from video. Legs remain procedural.
* Enable **Animate mouth** and set the mouth marker. For a blank face also enable **Draw mouth on blank face**. Select an installed Kokoro voice for local speech. Rhubarb cues drive mouth shapes when installed, otherwise Studio estimates them from audio.
* For a fight, use **AI motion clip → Built-in Wan → Build prompt from actions and camera → Generate**. Use 1–5 second shots. The preset rounds length to quarter seconds plus one endpoint frame and imports at 16 fps. Timing in the prompt is guidance only. The original rig shot remains available. Wan clips have baked-in faces and do not receive rig lip-sync. See V19 below for local model filenames.
* Run node tests/motion17.js and PYTHONPATH=.:tests python3 -m unittest hybrid18 image_motion15 quality17 from the project root.

## V19 action direction

- Upload a separate right-facing, full-body view with visible limbs. Adjust its joint markers, then use **Attach uploaded right-facing view** on the relevant character. Mirror the partner. Walking, running, jumping and fighting switch to that view. Idle, wave and talk use the original. The view change is a cut. Without a profile, the original art stays in use.
- Select **acting** under Eyes for automatic blinks, focused attacks and wider eyes on impact. Check both eye markers. Disable for helmets. Use **duel** for a contact-framed push-in, and select sparks for the shock ring. Align the partner after changing costumes, views or aspect ratio. Contact still uses a peak-extension approximation. A timed recoil reacts to a detected hit when the opposing actor attacks.
- **Built-in Wan 2.1** in AI motion clip sends the assembled opening frame to local ComfyUI without a workflow file. Use a trusted GPU installation with core CreateVideo and SaveVideo nodes. In ComfyUI models install diffusion_models/wan2.1_i2v_480p_14B_fp16.safetensors, text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors, vae/wan_2.1_vae.safetensors and clip_vision/clip_vision_h.safetensors. Restart ComfyUI on localhost port 8188. Other filenames or checkpoints need the custom workflow option. No weights are downloaded by Studio.
- Enter a motion prompt and click Generate. The preset requests up to 81 frames at 16 fps, 832×480 or portrait. Custom workflows default to 12 fps unless HD import is checked. The result is a separate shot. Review its audio timing and remove the unused alternative before export. A timeout does not cancel a running ComfyUI job. Import the saved MP4 manually if needed.

## V18 hybrid shots

1. Build a local 2D shot as below. To isolate a character, enable **Trace a character** before uploading, mark opposite corners of its bounding box and click **SAM 2**. Adjust joints after extraction. This produces a transparent cutout. Supply a separate clean background for local character movement.
2. Optional SAM 2 setup in the studio Python environment: install PyTorch for your hardware, Pillow, NumPy, safetensors and a Transformers release exposing Sam2Processor and Sam2Model. Set `export STUDIO_SAM2_MODEL=/absolute/path/to/local-model` before starting the studio. Use a Transformers-format SAM 2 directory with processor config and safetensors weights. The worker loads it locally on each request, using CUDA when available or CPU otherwise. Manual tracing remains available.
3. For complex movement, run ComfyUI on 127.0.0.1:8188. First verify your Wan image-to-video workflow can save an MP4 there. Export it in API format. Under **AI motion clip**, load the JSON and enable **Auto-connect** for one WanImageToVideo node with direct start_image from LoadImage and positive from CLIPTextEncode. Other graphs require manual placeholders as documented below. Only load trusted workflows.
4. Choose **Animate the assembled first frame** to include the characters and layers without captions. Build and edit the motion prompt, then generate. The new shot retains dialogue and removes duplicate overlays. Keep just one version before export. Without this option the original background-only import behavior applies. Check timing again after generation. Wan controls the pixels, so exact contacts, lip movement and character consistency are not guaranteed.
5. Use the existing Kokoro voice controls and FFmpeg export. Neither model weights nor a GPU service are included. For an 8 GB laptop, leave HD off and consider importing externally rendered clips.


## Try a rooftop fight

Select **2D character storyboard**, upload a clean rooftop background and paste this shot.

```text
Background: 1
Duration: 3
Action: Max flying kick
Partner action: Knox blocks
Camera: impact
Dialogue: Knox: Too slow!
Sound: impact and sparks
```

Build the shot. Add Max as lead and Knox as partner, check the joint markers, choose the final aspect ratio and click **Align partner for first strike**. Preview before exporting. This moves the partner horizontally and sets mirroring. Check the floor and height if alignment fails. Recheck after changing poses or aspect ratio.

- The rig checks the extended hand or toe against the opposing torso, head and blocking forearms at peak extension. Hits drive sparks, camera shake and the selected impact cue. A miss suppresses those effects. With a single actor the strike is staged without a target. This is an approximate contact check, not continuous collision detection.
- Walk/run travel follows the moving beats. Mirror reverses automatic travel. A signed Travel value overrides direction. Use **follow** to track the lead. Leg reach is limited by the supplied artwork.
- For a complex scene, select **Trace a character** before upload, click around the outline and cut it out. Repeat for each character. Supply a clean background separately. Occluded pixels and hidden body parts cannot be recovered. Upload side or back artwork and select **Use uploaded pose in this shot** to change the view. Check joints for each view.
- Match dialogue names to rig names or use a single first name at the start of Action or Partner action. Unknown names default to lead. Check the speaking role. Align eye and mouth markers before enabling blink, expressions and speech motion. These use the source texture.
- HD import is optional for uploaded clips and ComfyUI output. Up to 8 seconds at 30 fps and 1920×1080 or 1080×1920, subject to 32 MB input, 48 MB extracted frames and 510 million project pixels. A full HD strip may use 2 GB plus overhead. Keep the default on memory-limited devices. Sampling cannot create missing source detail.
- Regression checks from the project root: `node tests/motion17.js` and `PYTHONPATH=.:tests python3 -m unittest quality17`. The Python tests require FFmpeg, NumPy and SciPy.


## Make uploaded characters move

Select **2D character storyboard · movement, camera & dialogue**. Upload clean numbered background images. Use **Use 2D storyboard script example** or paste one block per shot (blank lines separate blocks):

```text
Background: 1
Duration: 4
Action: Max runs then jumps
Camera: tracking
Narration: Max sees danger ahead.
Sound: footsteps

Background: 1
Duration: 4
Action: Max punches then kicks
Partner action: Villain blocks then recoils
Camera: impact
Dialogue: Max: Not today!
Sound: impact and sparks
```

Build the storyboard. In **Image scenes & animation → 2D character rig**, upload an isolated, front-facing character image. Transparent PNG is best; plain backgrounds can be removed locally with the tolerance setting. Select a joint and click its position on the image to adjust it. The default joint layout is tuned for Max’s standing reference. Build the rig, choose its position and height, and click **Reuse in every image shot**. Add another image with the partner role if needed. Use **Dialogue: Villain: ...** for partner speech. Narration and dialogue use the existing voice mixer; enable Animate mouth for a simple speech-driven texture deformation and adjust the mouth marker.

The rig uses actual source pixels with linked shoulders, elbows, wrists, hips, knees, ankles and head. Supported local actions: idle, walk, run, wave, talk, jump, punch, kick, block, recoil and fight. Write ordered actions with then; supported camera prompts include still, pan left/right, tracking, push/pull, close-up, handheld and impact. Reuse artwork across scenes, preview, then export MP4. No model downloads or paid AI services needed. This is 2D cutout animation, not generative video: hidden limbs, arbitrary perspectives, detailed scenes with characters already baked into the background, and complex choreography need separate assets or manual adjustment.

Run `python tests/rig16.py` while the studio is running (Playwright and FFmpeg required).

## V15 — Image-Powered Animation

V15 adds raster artwork scenes alongside the existing animated cartoon rigs. Your reference artwork can be the **entire** scene, rather than a background with another cartoon drawn over it. No new dependencies or paid API are required for local image animation.

## Create a video from your images

1. Start the studio with `bash start.command` (see the existing setup instructions below for Kokoro and FFmpeg).
2. Select **Image storyboard · narrate uploaded images**. Upload images named `01.png`, `02.png`, etc. They are sorted by filename, with natural numeric sorting.
3. Enter exactly one narration line per image in **Story script**. Choose the target duration per image and press **Build storyboard**. Or paste a structured story in Story mode, use **Optional scene backgrounds**, and select **Complete image scenes (no vector actors)** for numbered images.
4. In **Image scenes & animation**, choose the camera, effects and framing for each shot. Add transparent character or object images as separate layers for independent motion. Set the start/end position, rotation, pivot and height. Upload numbered pose cutouts to switch poses in order, loop or ping-pong. A background-only image plus separate cutouts gives better parallax than a flattened scene.
5. Set the narrator (Kokoro if installed; system voice also works), score and effects. Preview, save the project, then **Export MP4**. The same compositor drives playback and export; captions and existing audio mixing are supported. Narration may extend the scene past its target duration.

**For Max:** generate a consistent reference sheet and artwork from ChatGPT or another image generator. Keep Max's round black head, white eyes, mustard hoodie and white sneakers consistent between images. Supply an empty background, separate transparent Max and villain poses (e.g. standing, charging, kick, recoil) for independent movement. Or upload a complete cinematic shot and use camera motion plus sparks. The local compositor cannot invent new limbs, remove a flattened character from its background, or synthesize realistic fight choreography from one still.

### Optional image-to-video AI

- Generate a short clip in an external image-to-video tool and import it with **AI motion clip → Import generated MP4/WebM**. By default the studio samples the first eight seconds at 12 fps, up to 960 pixels per side, then uses its own narration and effects. This is a memory-bounded motion strip, not full-resolution native video editing. A longer scene holds the last imported frame.
- Or run [ComfyUI](https://docs.comfy.org/development/overview) locally (or forward a trusted GPU server to local port 8188). Install a compatible image-to-video model and all required nodes. Configure a working image-to-video graph with a video output node and export it in **API format**. In the JSON, set the image loader's input to the exact string `__STUDIO_IMAGE__` and motion text input to `__STUDIO_PROMPT__`. Use only workflows you trust: they execute the installed ComfyUI nodes and may have their own service requirements.
- Select a source image in the scene, upload your workflow JSON, enter the motion prompt and press **Generate motion with ComfyUI**. The local adapter submits the workflow, waits for its video output and imports the motion strip into your scene. No model weights or hosted credentials are bundled; a GPU server is recommended for heavy video models. On an 8 GB Mac, prefer the local compositor or externally generated short clips.

### Saving and testing

Image assets are embedded once in the project JSON, reusable across shots. Save a project to retain the assets; remove unused artwork to reduce project size. The image library has limits (150 assets and 150 million decoded pixels) to protect memory. Existing V14 projects remain usable.

Run `python tests/image15.py` with the studio running and Playwright installed. Run `python -m unittest discover -s tests -p 'image_motion15.py'` for the local video adapter tests. The ComfyUI API test uses a mock server; real generation requires a separately installed model.

## V14 shadow workflow

Select **V14 · Arya and the runaway shadow** for the [one-minute screenplay](shadow14.txt). Choose **Create video** to generate a movie, or **Build storyboard** and **Preview cuts** to change actions before **Export MP4**. Try 720p at 15 fps for low-memory previews. Depth & outlines is optional and can slow rendering. No paid service is required for the built-in director or the four templates.

- A structured Action such as “Arya stretches while his shadow waves” plans two tracks. A shadow stays in the story until “his shadow disappears”. A silent silhouette and a talking silhouette use the same rig. Choose Shadow per cut to correct the planner. The older rooftop example keeps its custom animation.
- The chase and rescue are staged 2D moves. Wide shots work best. Camera inserts, other cast members and complex handoffs can obscure the shadow. This is not a collision simulator.
- Supply a cutout under the object overlay input, choose **right hand**, adjust size and use **Copy hand prop to next scene** for the same lead. Supported by Arya and the three V9 rigs. Images pivot around a grip near their lower center. Keep the hand free of other props.
- Export warns about some unmapped actions, missing hand props, hidden shadows and cut conflicts. Cancel to edit or confirm to render. These checks inspect the plan and cannot validate every rendered pixel.
- The single-prompt shadow template changes the opening question and uses the same story beats. For other plots use a structured script. The optional local writer and image server stay disabled in built-in mode.

## V13 story workflow

**Story · paste your script** accepts [this six-field example](arya13.txt). Open **Try Arya’s six-field example** in the dashboard and select **Use example in Story**, then **Create video**. Select Kokoro English and Deep to use the sample voice when installed. Arya is the default red hoodie rig. Earlier characters remain selectable.

- Only Narration is spoken. Repeat Narration for a new scene. Action may contain ordered moves separated by “then”. Give matching camera cues in order. Describe the location in Action or Narration, or use an explicit Environment line. End-screen text and Call to action appear together at the end of their scene.
- **Optional scene backgrounds** accepts numbered JPEG, PNG or WebP scenery, e.g. 02.png for scene two. Choose empty backgrounds so the animated actor can stand in front. Full-screen inserts such as radar keep their own graphics. Clear the file selection before starting a different story.
- **What If · single prompt** uses four short offline templates. The prompt changes the hook and selects a template. For original plots, choose Local AI under Story writer with an OpenAI-compatible chat model running on localhost port 1234. It outlines the plot and writes six scenes at a time. This is independent of the optional image server. Start with 12 scenes on low-memory machines. Story lengths are scene counts, not guaranteed minutes. Use **Open generated script for editing** to keep a generated story before changing it. **Create video** reruns planning. **Export MP4** renders the current edits.
- The built-in renderer uses a fixed collection of actions, sets, sound effects and camera angles. Check storyboard warnings and preview unfamiliar interactions. Generated writing does not create arbitrary new animation assets. For custom backgrounds use the numbered upload or configure the optional local image engine.

## V12 editing controls

Try [echo12.txt](echo12.txt) with **Story · paste your script** and the built-in director. Select **Build storyboard**, pick a scene, then choose **Preview cuts**. Click any thumbnail to seek. Each scene computes thumbnails only on request. Use **Export MP4** after editing. **Create video** rebuilds the whole project.

- Adjust Camera, Expression and Time share on each character cut. A share of 3 beside a share of 1 gives the first cut 75% of the available action time. The end card keeps its reserved time. Narration duration stays unchanged.
- **Replan this scene** reapplies the built-in director to the original directions for that scene. It replaces cut edits. Use Undo to recover them. Rebuild the full script after changing the order of connected handoffs.
- **Check storyboard** flags short cuts, missing partners, repeated phone transfers and hidden jump landings. It checks plan data and cannot guarantee pixel-perfect contact.
- Use “hands the phone to a friend” and “hands the phone back” with the same lead and setting. A lead who gets the phone back can carry it through a run or jump. This is a limited prop system. Desk pickups, handoffs and arbitrary props are not interchangeable.
- Request **gravity diagram** or **wave diagram** under Camera for a schematic insert. For time-aligned movement sounds, include footsteps or whoosh under Sound. These follow cut timing, not exact foot contacts.
- Use 720p for drafts on lower-memory computers. For tests, run `python tests/storyboard12.py` alongside the studio server.

## Flight demo

For a short test, paste [flight.txt](flight.txt) into **Story · paste your script**, choose **Yellow hoodie**, and build the storyboard. The four scenes use ten shots. Choose 720p at 30 fps and Kokoro for the demo. The shot list shows planned inserts. Use the pose dropdown for a still preview of each pose.

- Use **Airplane cabin** as the environment for shots of the lead. For aircraft exteriors, mention the plane in the environment or action and request **overhead** or **side view**. **Cabin window** and **cockpit** switch to passenger and pilot views.
- Request **radar screen** or **route map** in Camera for a full-screen diagram. Mention a loop or circles for a circular route. The map is schematic.
- Use “picks up the phone, nods, then puts the phone down” for a desk interaction. Phone, book, hammer and cup can stay held for a nod, look up, lowered head, speech, listening or a gasp. Walking with these desk props is unsupported.
- This built-in director uses programmed actions and sets. Review unmatched directions in the editor. The local AI artwork service is optional and runs separately.

Run `python tests/flight11.py` with the studio running to check the shot list, speech timing and both aspect ratios.

Run `bash start.command`. Choose a lead to preview the actual rig. The shot editor shows the main and second actor separately. Named roles in scripted templates can override the lead. Select **V10 · Six Fifteen** and **Build storyboard** for the frozen street demo, or use **Story · paste your script**. Write natural narration, with optional unspoken directions in brackets.

```text
[A glass observatory on Mars, two blue moons outside] I was alone.
[I wave at the window] Then someone waved back.
```

## Five-field story input

Use Story mode for any genre. Numbered headings are optional. Without headings, start each scene with Narration on a new line. Use one location per scene and put the camera moves in the same order as the actions.

```text
Narration: Nobody could hear us.
Action: The rescuer waves, then runs, then jumps.
Environment: Pine forest in the rain
Camera: Wide, tracking, close-up
Sound: Rain, footsteps and thunder

Narration: Another message arrived.
Action: She sits then picks up the phone.
Environment: Office
Camera: Wide then push in
Sound: Keyboard and ringing
```

The built-in planner matches known words, can layer multiple sound effects, and shows the selected cuts, location and audio under the storyboard. Check warnings and previews. It cannot identify every missing detail. The optional local director receives all five fields and can suggest a sequence of supported actions and camera moves. Generated background elements remain static. Run `python tests/general.py` with the studio running for examples and tests using simulated AI responses.

## Structured scene scripts

Select **Story · paste your script** and open **Scene format · Copy prompt for ChatGPT**. Paste the reply into Story, then build the storyboard. See [the 18-scene watch example](tests/watch.txt). Only Narration goes to the voice engine. End-screen text and Call to action appear on the final card. Each scene becomes one timeline entry with internal cuts. Select the manual override to replace those cuts with editor controls.

Use consecutive ranges such as (0–8 sec) or (0:08–0:14). The duration of each range is a target, not an absolute position. Gaps do not insert silence. With the eight-minute option off, narration can speed up by up to 25 percent and the shot expands if needed to avoid clipping. Allow two seconds for the end card. Keep each narration under 401 characters. The built-in renderer approximates unsupported motion, camera, audio and artwork. Check each preview.

Run `python tests/blocks.py` with the studio running and Playwright installed for scene import and frame checks.

## Visual director

- **Built-in** runs without a model. Uses known sets, props and actions, including a city avenue with traffic, birds, rain, clock tower and watch inserts. It cannot illustrate arbitrary descriptions.
- **Local AI** sends shot batches to a local OpenAI-compatible chat server at 127.0.0.1:1234. Load a single instruction model with JSON support. The adapter uses GET /v1/models and POST /v1/chat/completions without credentials. For new background art run Stable Diffusion WebUI with a loaded model and --api on 127.0.0.1:7860. Identical background prompts reuse artwork. Generated scenery and objects in it are flat images. Motion, contact and sound choices come from existing controls. Unsupported choices appear in Check storyboard.
- **Local AI with frame review** also needs a vision model on the same chat server that accepts JPEG data URLs. Export samples three frames per shot without captions, checks them against narration and directions, and offers to pause on flagged shots. It can miss errors. Use Show script to change modes. Existing saved projects retain drawings and shot decisions. Rebuilding regenerates them.

Local AI is optional and must be set up separately. Only use servers you trust. Generated shots can take time and memory. Start with two lines. Review the storyboard before exporting. Use Export MP4 after edits, as Create video rebuilds from the story.

With the studio running, run `python tests/director.py` with Playwright and Chromium installed. This exercises the actual built-in renderer and mocked local AI services.

## Earlier features

Choose **V9.3 · The Last Second** for the running demo. The What If cast uses distance-driven foot placement, heel lift and opposite arm swings. Run `node tests/rig.js` to check the gait.

Select a shot and choose **Idle motion**. Existing projects default to **natural**.

* **natural** keeps the What If trio grounded. Only fabric moves with breathing. Blinks, intentional gestures, talking, watch hands and the future self’s glitch effect remain active.
* **still** stops breathing and idle blinks on the trio. Choose **stand** for a steady pose. Directed actions, keyframes, effects and camera moves still run.
* **hold frame** holds the middle frame of the shot including the camera, background and props. Dialogue, mouth timing, captions and opening transitions continue. For a completely static picture use Narrator, no captions and a cut.

Automatic close-ups no longer drift forward. Explicit camera moves and zoom keyframes remain available. With the server running, use `python tests/idle.py` to compare rendered pixels at different times.


V9.1 refines the three animated rigs with longer legs, revised watch and flashlight poses, shaded sleeves, layered fabrics, goggles and sneaker details. The changes apply to saved scenes when you open them. Review custom framing and hand keys before exporting older projects. The renderer uses articulated vector parts, so lighting and silhouettes differ from the painted concept sheet.

Choose **V9 · Three Seconds Too Late** and **Build storyboard** to try the What If trio. Select Kokoro, Pulse and 1080p to match the example. Play to generate timed dialogue. All cast artwork is drawn locally from joint positions.

| Script role | Editor actor | Voice | Signature action |
| --- | --- | --- | --- |
| Hero | Yellow hoodie | Young | check watch |
| Investigator | Teal investigator | Guide | torch |
| Future | Dark hoodie | Deep | silence |

The role labels are production directions. They are never read aloud. For a fixed group pose use the trio action with Narrator. To stage independent moves use the standard two-actor controls. Example script lines are in future.txt.

**Pose keyframes and sound timing** includes finger extension controls for each digit. Use a free hand, save a key, move the playhead and save another key. Handheld objects and the silence gesture override finger poses. Select **Cast angle** on the main actor for a front, side, rear or turning view. A full turn uses 2D projection of facial features and body details. Hands keep front orientation during locked contact. The body silhouette and limb order are stylized. This is not a full 3D mesh or a physical cloth simulation.

The trio has 35 expression presets. Older characters use their original facial system. Rhubarb supplies mouth timings when installed. Check the voice panel for fallback status. To test with a running server and Playwright, run `python tests/cast9.py`. Set CAST_PREVIEW to a PNG path for a sheet drawn by the studio.

## V8.7 preview

Choose **V8 · Behind the Door**, **Build storyboard**, then **Play**. For the demo use Kokoro, Rhubarb, Pulse and 1080p. The example in porch.txt uses ordinary English and speaker labels. Edit the story and build again to replace all shots. Save your editable project before rebuilding.

## What's available

| Version | Try it |
| --- | --- |
| 8.0 | Use jump with the yellow hoodie for anticipation, flight and landing. Some adjacent poses blend the starting arm positions. |
| 8.1 | Use pick up or put down with cup, book, hammer or phone. The table and hand share a target during contact. Close door uses a moving knob. |
| 8.2 | Paste the opening sentence of porch.txt. The planner splits supported actions into shots. Add Dad and Kid lines for the two sides of the call. |
| 8.3 | Try world house night rain or world entry hall. These procedural sets include moving headlights or rain, lighting and furniture. |
| 8.4 | Breathing changes with emotion. The yellow hoodie blinks gradually. Install Rhubarb for timed mouth shapes. |
| 8.5 | Calls can cut between speakers. Try knock or latch as sound cues and hold or dramatic for longer pauses. |
| 8.6 | Scrub to two points in a shot and save a pose at each. Try different torso angles and wrist heights. In Layers select Lead keyframe or Partner keyframe and drag the preview. Position is shared or locked during interactions. Rebuild this shot replaces one shot from a single script line and can be undone. |
| 8.7 | Review flags possible sliding, lift, actor overlap, missing mouth timing, limiter hits, late effects and repeated actions. Click a warning to inspect its shot. |

Voice delay extends the shot and shifts mouth timing. Effects delay shifts the effects layer including ambience and trims its tail at the cut. Tracks still share shot boundaries. The key editor interpolates percentages of each shot. One key sets the whole shot. A second key creates motion. The special shadow example uses its own choreography.

These are staged 2D actions with a limited English grammar. Use explicit instructions from STORY-PROMPT.md if inference misses an action. The checks are advisory and cannot certify a render. Full rotation, general collision simulation, arbitrary object manipulation, independent multitrack editing and unrestricted story interpretation remain outside this preview.

Run the new checks from the repository root with Node and the Python dependencies installed.

```sh
node tests/rig.js
PYTHONPATH=.:tests python -m unittest auto planner contact beats voices
# With studio.py running on port 8765 and Chromium installed for Playwright
python tests/eight.py
```

## V7.1 phone exchange

Choose **V7.1 · The Last Signal** and **Build storyboard** to try a six-shot phone exchange. Use Kokoro and Pulse for the sample mix. To customize it, edit the loaded story and rebuild. The editor also offers **give phone** (lead to partner), **return phone** (partner to lead), **handshake**, **high five** and **hug**. Set the child field to match the smaller actor.

The offline planner recognizes simple English cues such as `[The child hands the phone to Dad] Narrator: He listened.` and `[Dad gives the phone back to the child] Narrator: Another message arrived.` Keep action cues separate from speech. For precise staging use the directed format in STORY-PROMPT.md. Screen ownership continues through dialogue in one location. To change ownership manually, update the following shots' **lead screen** or **partner screen** props as well. A live phone call and a shared screen are separate animations. Use the front view for contact. The hand poses are procedural and do not infer arbitrary object shapes.


Make a narrated 2D story on your computer. The studio uses animated vector actors, illustrated sets and an editable timeline. It runs on localhost. No paid API key is required.

## V7 quick start

1. Follow the macOS setup below. Choose **V7 · Three Seconds Ahead** and **Build storyboard**. The sample includes a generated rooftop plate in the repo. It works without a running image model. Select Kokoro and the Pulse score for the demo mix.
2. Use the colored track columns to inspect action, voice, effects and music. Drag a column to move all four parts of that shot together. Voice, effects and music gains are independent. They share the shot timing. **Export shot** renders just the selection. **Export MP4** renders the whole timeline.
3. Open **Layers, motion and AI art**. Choose Cast or Artwork, then drag the preview. A PNG overlay can be a transparent object or character illustration. Select drop for a gravity arc with energy loss at each bounce. Overlay motion is separate from actor hand targets. Custom illustrations do not get automatic joints.
4. Optional image generation sends a prompt only to a local Stable Diffusion WebUI instance at 127.0.0.1 port 7860 with a checkpoint loaded and --api enabled. The studio does not install that model. Generated objects may have a background. Upload transparent PNG art for clean edges. Import art or use the built-in world keywords without an image engine.
5. **Check storyboard** flags rule-based problems. **Fix safe issues** can restore missing exchange partners, adjust a face crop, turn a back-facing speaker around and reset orphaned phone movements. Review playback for visual mistakes. It cannot measure contact or detect all continuity errors from rendered pixels.
6. Use **Recover draft** in the same browser at the same local address before starting another project. One animation draft is stored locally after edits. MP4 cuts are separate. Save JSON for durable storage.
7. Use **Subtitles** for shot-timed SRT, **Thumbnail** for a poster and **YouTube draft** for editable text. Check the title and captions before publishing.

The director recognizes the shadow sequence in [shadow.txt](shadow.txt). The named dusk roof set has special staging, sign physics, and a projected silhouette. With enough time between the two dodge beats, a full export offsets their starts by three seconds using the measured speech track. The sample is designed for 16:9. The compact vertical view includes a dimmed backdrop. Choose another location for ordinary character blocking and arbitrary shot cameras.

The action selector contains 223 entries, including 98 parameterized hand gestures. These vary hand, trajectory and direction. Hoodie angle presets and turn around are stylized 2D poses. The studio does not simulate a freely rotatable 3D body. New object interactions still require explicit animation.

Run `python tests/v7.py` with the studio running and Chromium available to exercise project recovery, layer import, the repair tool, both canvas formats and one-shot export.

## V6.4 quick start

On an existing Mac installation, stop the studio with Control-C. Run `git pull --ff-only` and `bash start.command` in the project folder. For a fresh install see [Start on macOS](#start-on-macos). The editor needs both ffmpeg and ffprobe. For best speech use Kokoro with Rhubarb. The indicators under the player tell you which engines are available.

For optional timed mouth shapes, run `bash setup-lipsync.sh` once, then `FAST_SYNC=0 bash start.command`. The pinned macOS binary is Intel x86-64 and requires Rosetta on Apple silicon. The installer verifies the archive and checks that the executable runs before moving it into tools/rhubarb. Normal startup uses faster phonetic alignment when installed.

1. Pick **V6.4 · Pick up** or paste a finished [ChatGPT script](STORY-PROMPT.md). Select **Build storyboard**. The script collapses so the canvas and timeline stay visible. **Show script** reopens it.
2. Select any shot. Edit the words, drag the playhead, change the action, select an expression, or move the shot earlier or later. To split a sentence, place the cursor between words and press **Split text**. Both new shots inherit the selected action, so change the second one when necessary. Undo and Redo cover up to 40 shot edits in the current session. Global project settings and MP4 cuts have separate controls.
3. **Play** generates speech and replaces estimated shot lengths with timed durations. **Extra hold** adds up to eight seconds after the line. **Voice**, **Music** and **Effects** set relative levels before final normalization. Zero mutes that part. Use start and end zoom percentages (100–170) for a smooth move. An end zoom of zero keeps the start value. Pan shifts the frame horizontally. Check tight shots after zooming.
4. **Save project** downloads a JSON file with editable shots and custom backdrops. Keep this alongside the MP4. **Open project** restores the timeline. The saved script is the original input and does not reflect subsequent shot edits. **Export MP4** renders the current timeline. **Create video** rebuilds from the script and replaces your timeline.
5. In **Last export**, pause and click **Edit this shot** to jump back into the live project. After reopening the studio use **Open project** for animation changes. Regenerating speech requires the selected local engine.

### Cut a finished video

Use **Cut this MP4** after export or **Edit MP4** to open a local file. Pick a clip and use the video playhead with **Set start**, **Set end** or **Split here**. Move, duplicate or delete clips and adjust speed or volume per clip. **Preview cut** plays the sequence. **Export edited MP4** writes a new 30 fps H.264 file. Browser preview timing is approximate. The exported cut uses FFmpeg. Keep the original file.

The cutter handles one MP4 at a time, up to 1 GB, 32 clips and four hours. Edits are session-only and separate from the project. Reopening an MP4 cannot recover characters, individual voices or text already drawn into the image. Files are processed on the local studio server. Closing a browser tab does not stop the local server. Stop it to clear temporary files.

### V6 animation coverage

- **6.0** adds two-link arm and knee targets, ground-aligned soles and stride-linked hoodie strings. The main rig is Yellow hoodie. Other characters retain their existing style.
- **6.1** adds a staged phone pickup, an opening door, a seat and ball throws with a curved flight path and timed catches. Use the exact actions in the prompt. Props are scripted. The renderer cannot infer collisions with objects in an uploaded background.
- **6.2** adds gaze targets, expressive posture and shaking, two additional simplified hoodie views, and mouth interpolation between nearby Rhubarb cues. Audio estimates remain available without Rhubarb.
- **6.3** keeps a doorway in the same scripted location, stages both participants for throws, preserves ball ownership, and selects framing for phone shots. Review continuity after manually moving scenes. Manual timeline edits do not rerun the planner.
- **6.4** adds the two editing workflows above. Use the JSON project for animation revisions and the cutter for finished footage.

## V5.1 locations, interactions and narration

Select **V5.1 · First Throw**, choose **One Call Back · Kokoro English**, and select **Create video**. For new scripts the Kokoro narrator dropdown remembers your choice locally. Dialogue keeps its own voices. Run `bash setup-v3.sh` and restart if Kokoro is missing.

Paste these lines in Story to try a different setting.

```text
[world desert tower dusk | pass | worried] Narrator: You hand her the ball.
[world desert tower dusk | return | surprised] Narrator: She gives it straight back.
```

Use **world** followed by up to 100 characters. Combine snow, forest, desert, city, lake, tower, sunset, night or rain. Unrecognized terms vary the layout but do not generate new object types. Use exactly the same description to repeat the location. The optional **Backdrop for this location** input applies a PNG, JPEG or WebP to every shot with the same generated location. Keep the ground near 78% of image height. Images are resized to at most 2560 pixels on the longest side, converted to JPEG, and embedded once per location in saved storyboard JSON. Restore the generated backdrop to clear the override. A custom backdrop is a flat image, with no automatic occlusion or collision detection.

**pass** moves a ball from Lead to Other. **return** reverses it. The actor holds it across subsequent shots in the same location until the next transfer, new tool, cutaway or location change. Use Narrator for these two actions. Both actors use adult proportions during handoffs.

## V5 directed stories

Select **V5 · The Wrong Light** and **Create video** to render the [nine-shot sample](voyage.txt). This loads the sample into the script box and returns the selector to Story. Save current work first. Choose 16:9 for the lighthouse sequence.

For your own episode, copy [STORY-PROMPT.md](STORY-PROMPT.md) into ChatGPT, change the premise and duration, and paste the response into **Story · paste your script**. Preview the storyboard before rendering. Keep one format throughout the script. Bracketed fields separated by pipes activate the strict V5 director. Plain scripts still use the earlier keyword planner.

The local director chooses framing, pauses and voice pacing from the action, speaker and emotion. The lead defaults to Yellow hoodie. Other uses Orange hat or Sea scout if Orange hat is the lead. Dialogue uses mouth cues from Rhubarb when installed, otherwise estimated shapes. Kokoro supports role voices and pacing. System voice previews may sound mechanical.

Sets and props are drawn from a fixed library. The four inserts show specific events described in the prompt. The director does not generate arbitrary artwork, verify story logic or track prop ownership between lines. Repeat a handheld action when the item should reappear. Test a short section before rendering long episodes. The 400-shot limit is a parser limit, not a tested feature-length export guarantee.

## Paste a ChatGPT story

Choose **Story · paste your script**, paste the story and select **Create video**. The studio works offline and does not generate or expand your script. It reads up to 400 shots with up to 400 characters per line and 80,000 total. Use one labelled line per shot. Put optional visual cues in square brackets at the start. Labels and cues stay out of captions and narration.

```text
[A child runs into a tall building] Narrator: The doors opened just in time.
[The child waves] Kid: Dad! Over here!
[Dad smiles] Dad: There you are!
```

The arrival, wave and reaction have separate camera setups when both actors are present. The built-in vocabulary covers a limited set of English actions and locations. Use **Build storyboard** to check unfamiliar scenes, then **Export MP4** to preserve edits. Unlabelled paragraphs split at sentence boundaries. Use English cues for Hindi speech and choose a compatible Hindi system voice.

## Before export

- **Hear this line** previews the current speaker with the selected delivery and enabled sound cue, without music. The preview uses a separate temporary soundtrack.
- **Check storyboard** flags missing cast members, competing props, and selected phone continuity issues. Click a warning to visit its shot. Export also runs these checks. They inspect scene settings and cannot detect every visual error.
- **Child proportions** keeps the younger actor smaller during reactions. Set **Prop or insert** to **turn telescope**, **scope view** or **telescope left** for a sequence of matched shots.
- Walking and running use the distance covered in the shot to time foot contact. Short travel distances can limit stride count.
- V5 uses the existing setup-v3.sh installer. Reuse your existing environment if the voice model is installed.

## Phone scenes and recurring English voices

Choose **One Call Back · Kokoro English** once after setup. The browser remembers your voice engine at this local address. Kokoro is the default when installed. A saved storyboard keeps its own engine and per-shot voices. System English and Hindi use different voices.

In script mode put one line per shot. For example

```text
Narrator: Dad answers his mobile.
Dad: Hello?
Kid: Did you see the star?
Dad: I saw it, buddy.
Narrator: Dad hangs up.
```

Labels control casting and are removed from speech. Kid and Lead share the lead actor but use different voices. Dad uses the second actor. The planner tracks the phone separately from the speaker. Use **Who holds the phone** and **Phone movement** to fix an inference or select a handset manually. Auto retains the old receiver prop behavior. The local AI planner also accepts structured phone, delivery and voice choices. Review each shot before export, especially for ambiguous pronouns or several simultaneous actions.

## Start on macOS

Use Chrome, Python 3.11 or 3.12, and FFmpeg with libx264. Install missing dependencies with `brew install python@3.12 ffmpeg`. Stop a running copy with Control-C. From the existing project folder run

```bash
git pull --ff-only
bash setup-v3.sh
bash start.command
```

For a fresh copy, run `git clone https://github.com/Vishnu063/AI-Cartoon-Studio.git` and `cd AI-Cartoon-Studio`, then run the two bash commands. Use `PYTHON=python3.12 bash setup-v3.sh` to select Python for a new virtual environment. Setup downloads Python packages and the [Kokoro ONNX model and voices](https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.0) and verifies both model files. Subsequent launches only need `bash start.command`.

Open [Studio](http://127.0.0.1:8765/). The [V2 editor](http://127.0.0.1:8765/v2) and [Classic editor](http://127.0.0.1:8765/classic) remain available. See [V2 notes](V2.md) for the cast, optional Piper and Rhubarb setup.

## Make an episode

1. Choose **One Call Back** and **Build storyboard** for a 43-shot demonstration. Select a shot to change acting, speaker, voice, delivery, location, camera, props and effects. Use **Play** to generate speech and time the animation.
2. For your own story choose **Offline** and try “Blue cap runs to a busy station, the phone booth rings, Blue cap picks up the receiver, a shooting star appears over the water tower.” Use commas for actions or **Script** for one spoken line per shot.
3. Paste your own complete story for longer episodes. Eight minutes typically needs about 1,100 words.
4. **Create video** rebuilds the storyboard from the input. After making edits use **Save project** and **Export MP4** to preserve your work. Choose 1080p and 30 fps for the final render. Keep the tab open and use one render at a time.
5. Set the episode title, select a shot and download a thumbnail and YouTube draft. Review before publishing.

## Production limits

The director selects from built-in assets. New settings, complex physical interactions and unique props need artwork or code. Two principal actors can perform together with background extras. Check contact, continuity, caption placement and vertical crops before export. The editable example adapts a hand-directed short and uses the shared renderer.

Kokoro offers eight English voice presets. Without Rhubarb, mouth shapes are estimated from energy and high-frequency changes in the dry voice track. This is approximate and does not identify individual phonemes. The procedural score and effects mix to 48 kHz stereo with two-pass loudness normalization targeting −14 LUFS. Use music Off and disable effects for clean dialogue.

## Test

Install Playwright in a development environment and run `python -m playwright install chromium`. With the studio running, use `PYTHONPATH=. python tests/auto.py`, `PYTHONPATH=. python tests/planner.py` and `PYTHONPATH=. python tests/voices.py` for fixture tests, then `python tests/v3.py`. Set CHROME_PATH to use an existing Chromium executable. The browser test draws all example shots in both orientations and probes a short 1080p export with ffprobe.

Run `python tests/v6.py` alongside the studio for the Chromium project, custom art, motion and MP4 cutter checks. Set CHROME_PATH if needed.
