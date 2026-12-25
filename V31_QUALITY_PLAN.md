# V31 — Cinematic quality stabilization

Baseline: V30 main. Preserve existing interfaces, offline CPU operation and custom rig support. No merge until visual review.

## Implementation order
1. Story compiler: explicit actor binding, multiple actions per sentence, separate narration and dialogue, environment transitions, structured JSON validation.
2. Motion: verify natural speed, planted feet, acceleration, transitions and character fidelity across rigs.
3. Visuals: crisp outlines, coherent lighting, detailed environments and camera continuity.
4. Rendering: prototype cached static background and depth-aware compositing; compare against full Blender rendering before enabling by default.
5. Validation: run existing regression suite, add targeted tests, render identical 15-second baseline and candidate clips, inspect full playback and representative native-resolution frames.

## Acceptance criteria
- 1920x1080, 30 FPS, 16:9, synchronized audio; no unintended black or duplicate active frames.
- No visible foot sliding, clipping, abrupt camera cuts or incorrect actor assignments in benchmark.
- Report actual wall-clock rendering time, hardware, renderer and quality settings; do not claim speedup without matched measurements.
- Keep preview and production quality distinct; do not label upscaled previews native 1080p.
- Require manual visual approval before merge.

Status: planning committed; implementation and verification pending.
