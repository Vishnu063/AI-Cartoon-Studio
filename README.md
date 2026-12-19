# AI Cartoon Studio V5.1

Make a narrated 2D story on your computer. The studio uses animated vector actors, illustrated sets and an editable timeline. It runs on localhost. No paid API key is required.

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
