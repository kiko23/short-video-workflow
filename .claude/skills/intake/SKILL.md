---
name: intake
description: First per-video step. Puts a raw clip into a project's video folder, stages it for Edits (hard link into ~/Movies), reads its format and writes run.json. Use when a new video edit starts, or the user says "edit this clip / new video from <file>".
---

# Intake

Turns a raw clip on disk into `projects/<project>/videos/<video>/` with a `run.json` every
later step reads. No footage in chat: work from the path the user gives (Downloads or Movies).

## Steps

1. **Project.** Establish which project this is (`projects/<p>/`). If it's unclear, ask. Never
   create a project here; `the supplied starter template` does that.
2. **Video name.** `YYYY-MM-DD-<short-slug>` from the topic (ask for the topic if unknown).
3. **Run intake:**
   ```bash
   python3 scripts/intake.py <project> <video> <src> [<src2> ...]
   ```
   - Hard-links the clip into `videos/<video>/raw/` and into
     `~/Movies/claude-edits/<project>/<video>/` (Edits only reads `~/Movies`; symlinks are
     refused). Copies only if the source is on another volume, and warns.
   - ffprobes each clip: display size after rotation, fps vs average fps (VFR), colour tags,
     HDR, audio.
   - Writes `run.json`: clips, staged paths, total duration, the Edits canvas
     (`aspect` from orientation, `frameRate` snapped to 24/30/60), warnings, step status.
   - Refuses to overwrite an existing `run.json` (pass `--force` to redo).
4. **Read the warnings out loud** in one line each:
   - VFR (phones): fine; every later step cuts on timestamps, never frame numbers.
   - HDR: the export is SDR bt709; say so.
   - Mixed orientation across clips: ask which canvas.
5. **Open Edits** (read `playbooks/edits.md` first): `newProject`, then right away
   `setCanvas {aspect, frameRate}` from `run.json` (Edits defaults to 60 fps),
   `renameProject` to `<project> · <video>`, `importToMediaBin` the staged path.
   Save the project id and alias id in `run.json` under `edits`.

## Checks
- `run.json` exists, `steps.intake == "done"`, the staged file's link count went up (`ls -l`).
- `getCanvas` matches `run.json.canvas`.

## Notes
- The project's footage look and audio quality may be **parked** (see the project's
  `style.md`): intake never judges footage, it only records the format.
