---
name: edit-video
description: The orchestrator. Runs a talking-head clip through every per-video step in order (intake → rough cut → captions → graphics + b-roll → SFX → music → review → export → bake-in), skipping parked steps, stopping only where the user must decide (picks on real videos, the review, the "go"), and resuming from run.json in a fresh session. Use when the user says "edit this video/clip", "continue the edit", "where are we on <video>", or gives a raw file to turn into a short video.
---

# Edit video (orchestrator)

One video, end to end. The steps are the skills; this skill only sequences them, keeps
`run.json` honest and stops at the right places. State tool: `scripts/run.py` (`-h`).

## 0. Where are we
- **New video:** establish the project (ask if unclear), then the `intake` skill. Right after it:
  `python3 scripts/run.py init V` (add `--test` when the clip is test material: then every pick is
  a placeholder you choose, see below).
- **Existing video / new session:** `python3 scripts/run.py status V`. It prints the step table
  and the next step with the skill to load and what to read first. Never redo a step marked
  done unless the user asks.
- Read the project's `style/style.md` and `brief.md` once at the start. `style/pipeline.json`
  holds platform, parked steps, music (on / opt-in / off) and picks (user / placeholder).

## 1. The loop
Repeat until `run.py next` says review:
1. `run.py next V` → load that step's skill and follow it in full (its checks included).
2. `run.py set V <step> doing` when you start, then `done` (or `review` for steps judged in the
   review listen: graphics, broll, sfx, music) when its checks pass. `set` refuses a step whose
   earlier steps aren't finished or whose inputs are missing: fix the cause, don't `--force`
   unless the user asked to skip ahead.
3. Steps with no skill (`audio_enhance`, `audio_polish`, `color_grade`) are parked for projects
   that say so; otherwise `skipped` with a note until those skills exist.
4. **Graphics and b-roll are one visual plan:** do `graphics` planning and `broll` moments in
   the same pass so they never claim the same seconds, then build/place each.
5. Edits trouble: relaunch, wait for 127.0.0.1:19501, `openProject` (`run.json` `edits`), carry
   on. The same failure twice → stop and tell the user.

Between steps say one line of progress (what's done, what's next). Don't narrate tool calls.

## 2. Where it stops
| Stop | Real video | Test run (`run.json` `test: true`) |
|---|---|---|
| SFX picks | send the cue sheet, `set V sfx waiting --note "cue sheet sent"`, end the turn | choose placeholders yourself, `run.py pick V sfx "<what>"`, no sheet |
| Music | only if asked or `music: on`; sheet → `waiting` | place one placeholder bed to exercise the mechanics, `pick` it |
| B-roll asks | send `broll/asks.md` (real screenshots/recordings the video needs), `set V broll waiting --note "asks sent"` | capture public pages yourself, skip the rest |
| B-roll | shortlist per moment, user picks; no memes where the transcript has no motivated beat | placeholders, `pick` each, same rule: no forced memes |
| **Review** | always | always |
| Export | only on the user's "go" | only on the user's "go" |

Taste questions on real videos stay the user's (cut list on early runs, picks, review notes).
On test runs never ask for creative picks or play options; say they're placeholders.

## 3. Review (always stops here)
1. QA pass over the whole timeline: `tracks` (order: footage → stages/b-roll → scrim →
   captions → audio, nothing above captions), `captureFrame` at the start, each block/insert
   middle and the end; `loudness` for the voice. Fix what's wrong before showing it.
2. `run.py review V` → `V/review.md` (what's in the edit, placeholders, warnings, what to watch).
3. `run.py set V review waiting --note "review sent"`, send a short summary + the path, and
   **end the turn.** Edits shows the edit; the user watches it there.
4. Notes → back to the step that owns each note (`set <step> doing`), fix, re-run its checks,
   a new `review.md`. Repeat.
5. "go" / "export" → `run.py approve V --quote "<their exact words>"`, then the `export` skill.

## 4. After export
`export` → `done`, then `bake_in`: the bake-in in CLAUDE.md (reverse-engineer the final
timeline into the project's `style/`, log it in `feedback.md`) and promote what was made into
the shared library (`.claude/skills/assets`: `graphic-add`, `sfx.py log`, `music.py log`,
`broll.py` uses). `set V bake_in done`.
**Test runs skip it:** `set V bake_in skipped --note "test run"`. With no user feedback and only
placeholders, a bake-in would write guesses into the style and stand-ins into the library. Bake in
only real videos the user has given notes on.

## Rules
- Export once. Never re-encode an export.
- The Edits token never appears anywhere.
- Every look value comes from the project's `style/`; never borrow another project's.
- Check `df -h ~` before renders and downloads; clean the video's scratch when tight.
