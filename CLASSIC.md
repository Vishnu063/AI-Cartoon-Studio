# AI Cartoon Studio

## Unnamed hero · prompt to MP4

Start the server with the instructions below. If you already cloned the studio, stop the server, run `git pull --ff-only` in the repository, restart with `python3 studio.py` and refresh the browser.

Use **Hero · Prompt to video** at the top of the page. Try this prompt.

> A superhero runs through a forest, jumps over a mountain, draws his sword and fights a giant monster.

* **Create video** builds shots, generates audio and downloads an MP4. **Plan shots** lets you review and edit before rendering. Both replace the timeline. Save your project first.
* **Offline** uses English action keywords in order. Use one verb per beat. Supported actions include run, walk, jump, draw a sword, fight, wave, talk and gasp. Locations include forest, mountain ridge, city, park, room and night skyline. Narration uses your prompt clauses.
* **AI** uses the optional local Ollama model configured under the story writer. It can rewrite a free-form idea as up to eight shots, using the same animation library. Hindi voice mode requests Hindi narration. Model responses can vary.
* The hero is drawn in code with jointed limbs, a moving scarf and a sword. Fight scenes use a fixed stone monster. The renderer does not generate new characters or arbitrary actions. Music + FX adds synthesized sound cues. The original robot editor remains available.
* For a repeatable test, run `python tests/hero.py` with the server and Playwright installed as below. Set `OUTPUT=sample.mp4` before the command to keep the result. The test covers offline prompts, portrait frame drawing and 1080p landscape export.

A local 2D story editor starring Pip and 29 robots. Open the demo, preview the narration, then export an H.264/AAC MP4. The animation and music are generated locally. The optional topic writer uses a local Ollama model.

![Concept art for the 30 robots, ordered by selector number](cast.png)

The concept sheet guides the cast. The renderer draws simpler articulated versions with a shared body, distinct palettes and headpieces. One robot appears per scene. Accessories in the illustration are not separate animated props.

## Run on a Mac

Install Python 3.10+ and FFmpeg with libx264. If you use Homebrew, run the following in Terminal.

```sh
brew install python ffmpeg
git clone https://github.com/Vishnu063/AI-Cartoon-Studio.git
cd AI-Cartoon-Studio
python3 studio.py
```

Use Chrome at http://127.0.0.1:8765/classic if the browser does not open automatically. Keep Terminal running. Use one tab and one project at a time. Press Control-C to quit. No Python packages are required by the studio.

On Ubuntu use `sudo apt install python3 ffmpeg espeak-ng` and run the same clone and launch commands. Linux also supports the FFmpeg flite filter for English if espeak-ng is absent.

## Make an episode

1. Try **Preview** on the included Pune story. Click **View cast** to see the reference art.
2. Paste one narration line per scene under **New story from a script**. Click **Build scenes**. This replaces the timeline and guesses backgrounds and actions using simple English keywords. Use short sentences. The limit is 120 scenes with 400 characters each.
3. Choose a robot, setting and action for each scene. Use the arrow to move a scene earlier. Pick one companion for the film or choose none. Speech timing sets scene length. Mouth movement is a loop, without phoneme matching.
4. Select English, Hindi or silent narration. On macOS the English mode uses the default system voice, so set it to English. Hindi requires the Lekha voice. Check availability with `say -v '?' | grep Lekha`. On Linux Hindi requires espeak-ng. Check the terms for your chosen voice and model before commercial use.
5. Choose landscape or vertical, captions, music and resolution. Start with 720p on limited hardware. **Save project** downloads editable JSON. Use **Open** to restore it. Unsaved edits disappear on refresh.
6. **Export MP4** renders at 24 fps. Keep the tab open until the download finishes. **PNG frame** saves the current frame. Long videos need extra RAM for audio and final file transfer. Render in short sections on an 8 GB Mac.

## Optional topic writer

Install Ollama separately. Start the local service and run `ollama pull qwen2.5:3b` or enter another installed model name. Enter a topic and choose **Write scenes**. The app requests six scenes at 127.0.0.1:11434. Check the result before exporting. No AI service is needed for pasted scripts or offline action prompts.

## Verification

The Linux Chromium smoke test checks 30 visually different renders, JSON save and restore, and portrait H.264/AAC export. Run in another terminal with the studio already running.

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install playwright
python -m playwright install chromium
python tests/smoke.py
```

The first release was exercised on Linux with English flite narration, including a 39-second 1920×1080 demo. macOS, Hindi voices, Ollama and long episodes still need testing. This is a standalone implementation. No third-party repository installation is needed.
