---
name: export
description: Last per-video step, only after the user says "export"/"go". Sets Edits' export settings from the project's style (or the defaults), exports once into the staging folder, checks the file with ffprobe against the spec, copies it to ~/Downloads and logs it. Use when the user approves a video for export.
---

# Export (once, on "go")

**Only on the user's explicit go** after the review. **Export once.** Never re-encode the export
(no ffmpeg pass afterwards, not even to fix audio).

Read first: the project's `style/style.md` → Export (overrides), `run.json` (canvas, platform).

## Spec (defaults; style overrides)
| | Vertical (Instagram) | Vertical 4K | Long-form 16:9 |
|---|---|---|---|
| `resolutionType` | `HD` (1080×1920) | `4K` (2160×3840) | `4K` (3840×2160) |
| `aspectRatio` | `nineBySixteen` | `nineBySixteen` | `sixteenByNine` |
| `bitrate` (**bits/s**) | `14000000` | `50000000` | `50000000` (`80000000` at 48–60 fps) |
| `frameRate` | canvas rate | canvas rate | canvas rate |
`dynamicRange: SDR`, `quality: high`. Edits limits (accepted, not fixable without a re-encode):
HEVC only, audio AAC 44.1 kHz ~128k (spec says 320k). Say so in the hand-off.

## Steps
1. `setExportSettings` with **all five** fields on the first call (`resolutionType`,
   `aspectRatio`, `quality`, `dynamicRange`, `frameRate`), plus `bitrate` **in bits per second**
   (`14000000`, not `14`). A small number is taken as bits/s and the encoder falls to its floor
   (~0.88 Mb/s, blocky faces): that was the Dec 1 failure.
2. `export {path: "~/Movies/claude-edits/<p>/<v>/<v>-<WxH>.mp4"}` (expanded, absolute) →
   `exportStatus` until `complete`.
3. Check with ffprobe: **video bitrate within ~20% of the setting** (else stop: don't copy it out), size, frame rate = canvas, duration = cut (± 1 frame), HEVC, bt709 tags,
   one audio stream; `scripts/loudness.sh` on the file (report, don't fix).
   Frame grabs at the first frame, each graphic block and the end: `ffmpeg -ss T -i F -frames:v 1`.
4. Hard-link to `~/Downloads/` (copy if `ln` fails). Keep the staged file (it's the master).
5. `run.json`: `steps.export = "done"`, `export: {file, downloads, settings, probe, loudness}`.
6. Then run the bake-in (CLAUDE.md) and promote reusable assets (`.claude/skills/assets`).
