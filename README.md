# AI Cartoon Studio V2

## Street cast

The first fifteen faces in **Browse the cast** are selectable as either actor. The solo sheet designs use appearance labels only — Blue cap, Goggles, Mint hair, Orange hat and Pink cap. The two groups add Zipp, Orbit, Pix, Bolt, Miso, Jett, Rio, Echo, Flux and Cosmo. Existing saved actors are preserved.

Try **Offline** with “Mint hair runs through the forest, greets Echo on a rooftop, then high five at sunset.” Start the first clause with the main actor label. For AI stories, choose the actors on each shot after planning. The new cast uses vector adaptations with animated eyes, brows, speech shapes and articulated limbs. The character-sheet artwork is not required at runtime.

Local 2D production for a recurring unnamed hero, 30 human supporting characters and a separate [Classic editor](CLASSIC.md). The browser draws articulated vector characters and Python builds speech tracks and sends frames to FFmpeg. The studio binds only to 127.0.0.1. No paid API is required.

## Quick start on macOS

Use a recent Chrome browser, Python 3.11 or 3.12 and FFmpeg with libx264. If needed, install Python and FFmpeg with Homebrew using `brew install python@3.12 ffmpeg`. Confirm that `python3 --version` selects the intended Python.

For an existing checkout, stop the running studio with Control-C and run these commands inside its folder.

```bash
git pull --ff-only
bash start.command
```

For a new installation use the following commands.

```bash
git clone https://github.com/Vishnu063/AI-Cartoon-Studio.git
cd AI-Cartoon-Studio
bash start.command
```

Open [Studio V2](http://127.0.0.1:8765/) in one tab. Leave Terminal running. Use Control-C to stop. Only use one active project and one render at once. The older [Classic interface](http://127.0.0.1:8765/classic) remains available for the robot cast and music workflow. On Linux use Bash, Python, FFmpeg and espeak-ng or FFmpeg with flite for English.

## Try it first

1. Use the default action prompt. Click **Create video** to plan and export, or **Build storyboard** to edit the shots. Both replace the timeline. **Save project** downloads JSON before changing stories. **Open** loads saved V2 projects.
2. Choose **8-minute example · Borrowed Time** for a complete original episode. The sample uses the fixed 48-shot script in episode.txt. Choose **Build storyboard** and **Play**. The first audio pass takes time. Keep the tab open. Narration, timings and mouth shapes are prepared before playback. The server caches recent speech in memory.
3. Use **Export MP4** after editing. On 8 GB machines start with 720p and 12 fps. There is no hard real-time guarantee. Rendering 8 minutes at 24 fps needs 11,520 frames. Keep the tab in the foreground.
4. Pick **Script** for your own narration. Each line is one shot. The limit is 120 shots with 400 characters per line. **Fit to 8 minutes** adjusts speech tempo and pauses. Aim for 1,000–1,250 English words. Speech outside the allowed tempo range is rejected. Edit the script or uncheck fit to use natural timing.

## Higher-quality speech and mouth animation

The studio works with system speech and amplitude-based mouth opening by default. English on macOS uses the default system voice. System Hindi needs Lekha on macOS or espeak-ng on Linux. English Piper is optional. Stop the server before installing.

```bash
bash setup-voice.sh
bash start.command
```

Setup creates a local .venv, installs piper-tts 1.4.2 and downloads the Lessac low ONNX model and JSON into voices/. Set PIPER_MODEL to the absolute path of an alternative compatible .onnx file with adjacent .onnx.json. Check voice and model terms for your intended use.

For timed mouth shapes install [Rhubarb Lip Sync](https://github.com/DanielSWolf/rhubarb-lip-sync/releases) for your OS. Put its executable on PATH or unpack the distribution into tools/rhubarb/ with its resources intact and the executable at tools/rhubarb/rhubarb. Confirm the binary runs with `rhubarb --version` if on PATH. Restart the studio. Check the voice and sync indicators below the player. The launcher uses phonetic recognition by default. Use `FAST_SYNC=0 bash start.command` for slower dialogue-assisted English recognition. Timing is estimated, and fast consonants can be missed. Choose the speaker for each shot. Both roles use the same voice. Narrator keeps both mouths at rest.

## Generating stories

* Offline action prompts use English keywords and punctuation. Try “Walk through a school, greet Riya, handshake, then run to the rooftop at sunset.” Use the exact action name “handshake” for the shared hand pose. The editor can change actors, actions, emotions, locations, camera and weather individually.
* For an AI story install [Ollama](https://ollama.com/), start it and run `ollama pull qwen2.5:3b`. Use the same local model name in settings. The server calls only the local generate endpoint. Choose AI short or AI 8-minute mode. Try “What if every lie stopped time for one minute?” The long planner requests eight connected parts, retries malformed responses and attempts to keep narration near the timing target. Review generated text, shot continuity and duration before publishing. Model output can need edits.
* The example episode is scripted independently of Ollama. You can use the action, example and script modes without installing a language model.

## Animation scope

The unnamed hero and 30 supporting characters share a rig with individual colour, hair, clothing and accessory combinations. The 116 presets include poses, gestures and motions. Many share movement cycles. Up to two actors appear per shot. Shared actions include high five, handshake, hug, pass and help up. Fight uses a fixed opponent. The scene generator combines 16 drawn locations, five lighting or weather options and seeded details. Visibility of weather depends on the set. Seven camera presets include tracking, close framing and push or pull. These are stylized, reusable sets and animation cycles. Arbitrary new imagery, new movements and multiple simultaneous voices are outside this version.

## Verification

Run the server separately. Use a development virtual environment with Playwright installed and Chromium downloaded. The scripts also accept CHROME_PATH.

```bash
python3 -m pip install playwright
python3 -m playwright install chromium
PYTHONPATH=. python3 tests/planner.py
python3 tests/v2.py
python3 tests/hero.py
python3 tests/smoke.py
```

The planner test uses fixture responses. Linux Chromium tests cover preset drawing, JSON round trip, 1080p landscape and vertical exports, and the Classic editor. The sample episode was independently rendered with the same speech and drawing functions at 1280 × 720, 12 fps. Live Ollama output, Hindi and macOS remain unverified.
