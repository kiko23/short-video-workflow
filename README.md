# Short video workflow | Start here

Clone this repository, or use Code > Download ZIP and extract all of it. Open START-HERE.html in a browser for the skill links and prompts (PROMPTS.md has the same prompts). Open this folder as a project in a local coding assistant with file access. An ordinary chat can help write the script, but cannot automatically operate the editor. There is no need to install the guides globally. Ask the assistant to read AGENTS.md and the named SKILL.md files.

## First run without accounts
Paste this into your assistant:

Read AGENTS.md. Run the offline example in README.md. Check the dependencies first. Show me the ranked posts and the six-second MP4 with two caption timings. Do not install anything, connect accounts or spend credits. Stop for review.

Python 3.10+ runs the ranking. Rendering needs FFmpeg with libx264 and ffprobe. Run these commands in the repository folder or let the assistant do it.

    python3 scripts/start.py check
    python3 scripts/start.py rank example/shorts.csv
    python3 scripts/start.py assemble example sample.mp4

Expected: five fictional posts, median 1,000, top post 5.80×. Output: a silent 1080 × 1920 MP4, 180 frames at 30 fps, and a separate SRT. The sidecar is editable. Import it into an editor supporting SRT or recreate the lines in Edits. Use a new output name each time.

## Make your own
Duplicate example as my-shots. Point shots.json at your own stills or video clips inside the folder. Each shot starts at frame zero, fits inside the canvas and freezes on its last frame if short. Set seconds and caption for each shot. Add one narration file named voice.wav, voice.mp3 or voice.m4a. Clip audio is discarded. If your voiceover is longer than the planned total, extend the last shot. Then ask:

Read AGENTS.md. My source is [channel, article or carousel]. My audience is [viewer]. I want them to understand [one point]. Use projects/starter as the workspace. Show me which guides, connections and credit limits apply before doing anything paid. Start with a shortlist and wait for my choice. Save the timed script, source list and decisions as you go.

    python3 scripts/start.py assemble my-shots first-cut.mp4

## Full editing setup
The original setup was a Mac with local Edits automation. For the simple path use the rough MP4, SRT and a local editor. For the connected route, open Edits on Mac, enable its automation server if available, then connect your assistant to the local MCP address shown there with your own credentials. Confirm it can list projects. Open a fresh project and verify its title before inserting anything. See playbooks/edits.md and edits-tools.md. Tool names and availability vary by version.

From the root for a new video, use a unique slug. Intake stages files under ~/Movies/claude-edits/. Never edit the original staged hard links in place.

    python3 scripts/intake.py starter first-video first-cut.mp4
    python3 scripts/run.py init projects/starter/videos/first-video
    python3 scripts/run.py status projects/starter/videos/first-video

Read the edit-video guide for the next step and review gates. Use run.py set only after verifying each step in the editor. For Apple Silicon word timings, install the optional MLX environment. The initial model download needs internet and disk space. Install NumPy in your chosen editing environment for cut planning. Additional helpers use Pillow, fonttools, jq and bash.

    python3 -m venv .venvs/mlx-whisper
    .venvs/mlx-whisper/bin/python -m pip install mlx-whisper numpy Pillow fonttools
    .venvs/mlx-whisper/bin/python scripts/transcribe.py first-cut.mp4 words.json --project projects/starter

Use that environment’s Python for helpers needing those packages. If the original guides refer to optional WhisperX, ClearVoice, local fonts, existing music or saved sound libraries, supply them separately or use MLX, system fonts and your own assets. These extras are not required for the sample. For motion only, use Node 26 and npm install at the root for the pinned graphics tools. Use the installed HyperFrames CLI help and confirm your plan before rendering. The base graphics builder targets a speaker layout. Use the full-frame guide for a screen demo.

## What is included
Eleven project editing guides, two project helper guides, six focused replacements for third-party workflows, local scripts, style files, an empty asset catalogue, an Edits reference, a sample, and prompts. The visible START-HERE.html index opens the hidden .claude folder’s files. If your extractor omits hidden folders, re-extract using a standard ZIP utility. No paid plugin binaries, browser profiles, subscriptions, downloaded stock, voice models, personal projects, or account keys are included. Use your own accounts. The original routing mods are optional. compact-review is a local alternative for trimming long notes and reviewing frames, not a replica of automatic model selection.
