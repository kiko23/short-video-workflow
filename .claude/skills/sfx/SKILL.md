---
name: sfx
description: Per-video step after graphics. Finds the moments that could take a sound (graphic events and meme moments in the transcript), shortlists 2–3 options each from the project's sound library and Edits' catalog, lets the user pick on a cue sheet, then places and levels the picks in Edits and grows the library. Use for sound effects, meme sounds, whooshes, clicks, or as part of edit-video.
---

# SFX (moments → shortlist → **user picks** → place → library)

**The user chooses the sounds. This step never picks them.** It finds the moments, shortlists
options, places and levels what the user picked, and remembers it (Dec 1: "the sound and the
music has to be something that I choose").

Input: `graphics/graphics.json`, `cuts.json` (`timeline_words`), the Edits timeline with
graphics placed. Read the project's `style/style.md` → Sound first. Sounds come from the shared
asset library (`assets/catalog.json`, see `.claude/skills/assets`), so every project's picks are offered.
Tool: `scripts/sfx.py` (run `python3 scripts/sfx.py -h`). Files go in `V/sfx/`.

## 1. Moments
```bash
python3 scripts/sfx.py moments V
```
Graphic events from the graphics plan → `sfx/moments.json`: `block-in` (split move-in),
`block-out`, `card-in` (a card swap, skipped within 0.9 s of the block entrance), `list-item`
(a chip on its word).

**Meme moments: you add them** by reading the cut transcript (`timeline_words`). Look for a
punchline, an aside ("or what not"), something the speaker does on camera, a reveal, the
sign-off. Roles: `punchline, awkward, surprise, fail, win, sarcasm, reveal, thinking`.
Add `{"role", "at", "what", "line"}` to `moments.json` (they survive a re-run of `moments`).
- At most about 1 per 12–15 s. They are offers; the user strikes most of them.
- `at` = the start of the word it lands on, or just after the line ends. Not mid-sentence over
  a key word. A sound must end before the cut does.
- Say what's in the transcript; don't invent what the speaker does on screen.

## 2. Shortlist
For every role in `moments.json`, `searchSoundEffects {query}` in Edits' catalog (or a
`category`: comedy, reactions, transitions, game…). Keep 2–3 short, fitting results per role in
`sfx/catalog.json` as `{"<role>": [{"id", "title", "durationSeconds"}]}` (plus `_queries`).
Prefer sounds under ~1.5 s for meme roles; nothing over 3 s.
```bash
python3 scripts/sfx.py sheet V
```
`cuesheet.md`: graphic moments of one role are **one choice** (the same sound on every chip:
consistency); each meme moment is its own optional choice. Options: library sounds for that role
first (★ used in this project, then this project's unused, then ◇ other projects'), then
Edits catalog results, A/B/C. Edits sounds are dropped when `run.json` `platform` is youtube.

## 3. User picks
Send `sfx/cuesheet.md` and wait. They answer like `1A 2B 3- 4C 5A-3`
(`-` = no sound, `-3` = 3 dB quieter). "play 4B" → `previewSoundEffect {effect: <id>}` for a
catalog sound (plays on the Mac), or `afplay <file>` for a library file.
```bash
python3 scripts/sfx.py pick V "1A 2B 3- 4C 5A-3"
python3 scripts/sfx.py placed V      # → sfx/placement.json + the call list
```

## 4. Place in Edits
- Remove earlier cues on the sound-effect track (`deleteSoundEffect {id}`) when redoing.
- **Library file** (pack or the user's own): stage `ln -f <project>/<file>
  ~/Movies/claude-edits/<p>/<v>/sfx/<name>-f<fps>.wav` (new name whenever the file changes:
  Edits dedupes by path), then per cue, one at a time: `addMedia {path, audioKind:
  "soundEffect"}` (always lands at **0**) → `move {id, toSeconds: at}`.
- **Catalog sound**: `seek {seconds: at}` → `addSoundEffect {effect: <id>}` (lands at the
  playhead).
- Gain (`setVolume`, linear): use the library `gain` when it has one (placement shows it with
  the trim applied). Otherwise measure: `loudness {id}` on the placed element (it reads the
  source, ignoring volume) → gain = 10^((voice LUFS − under_db − integratedLufs)/20).
  Defaults: graphic sounds 11 dB under the voice, meme sounds 5 dB under; `-3` picks add 3.
  Voice LUFS from `scripts/loudness.sh` on the source (or `audio_polish` once that runs).

## 5. Check
`elements {trackId: <sound-effect track>, fields: [startTime, endTime]}`: one element per
placement row, start within one frame of `at`, full lengths, nothing past the cut's end.
`run.json`: `steps.sfx = "review"`; the levels are judged in the review listen.

## 6. After the user approves the video (or the sounds)
```bash
python3 scripts/sfx.py log V --gain edits:<id>=<gain as set> ...
```
Adds every picked sound to the shared catalog (`assets/catalog.json`) with its role, the project, the video, its type
(`run.json` `video_type`), and the gain it ended at, so next time it's option A with ★.
If the user asked for a sound to be louder/quieter in review, log the final gain.

## Library (shared: `assets/catalog.json`, kind `sfx`)
Entries `{id, kind: sfx, name, files[], source, roles[], tags[], gain, dur, licence.platform,
used[{project, video, type, role, n, gain}]}`. Gain is remembered **per project** (last gain
that project set; `assets.gain_for`).
- `file:` sounds: the synthesised pack in `assets/sfx/pack-soft/` (`scripts/make_sfx.py
  assets/sfx/<pack>`, files padded to whole frames because Edits floors audio length to frames)
  and the user's own. Register one with
  `python3 scripts/sfx.py add projects/<p> <file> --roles list-item,punchline --tags meme`
  (linked into `assets/sfx/`).
- `edits:` sounds come from Edits' catalog: **Instagram-only** (`platform`). For a YouTube
  export use `file:` sounds.

## Reference run (Dec 1, 2026, 59 s explainer-list)
First pass (auto-picked pack, 16 cues) was accepted for that video but a little loud (−3 dB);
the user then asked to choose sounds per video with room for meme sounds → this flow.
Cue sheet: 4 graphic choices (16 placements) + 4 meme offers (aside, reveal, eye squeeze,
sign-off).
