---
name: music
description: Per-video step after SFX (opt-in). Shortlists 3–5 music beds from the shared asset library and Edits' music library, lets the user pick on a sheet, then places, trims, fades and levels the bed in Edits (flat, −20 dB under the voice) and records the pick in the shared library. Use when the user asks for music or a bed, or as part of edit-video when music is on.
---

# Music bed (shortlist → **user picks** → place → library)

**The user chooses the music. This step never picks it** (Dec 1: "the sound and the music has
to be something that I choose"). Opt-in: skip unless the user or the project's style asks for it.

Read first: the project's `style/style.md` → Sound (genre, level), `run.json` (`platform`:
`instagram` default; `youtube` drops licensed Edits tracks). Tool: `scripts/music.py` (`-h`).

## 1. Shortlist
- Library first: `music.py sheet` lists every bed already in `assets/catalog.json` that fits the
  platform (★ used in this project, ◇ picked in another project). Reuse is the point.
- Then Edits: `listMusicTracks {tab: "royalty-free"}` (genre queries mostly return licensed pop
  songs; browse the royalty-free tab, or `query` + `license: "royaltyFree"`). Save 3–5 that fit
  the style to `V/music/catalog.json` as `[{id, title, artist, dur, license, highlights, why}]`.
  `why` is honest: you can't hear them, so say "not heard yet" unless the user has.
  Prefer tracks at least as long as the cut from the chosen start.
- **RF vs licensed:** tracks with the RF tag (`license.type: "royaltyFree"`, the Royalty-free
  tab) are free to use anywhere, YouTube included. Every other Edits track is licensed music:
  Instagram only. Save `license` with each track; the sheet marks RF tracks and, for a
  YouTube video, lists only RF tracks and local files (local files are free everywhere).
```bash
python3 scripts/music.py sheet V
```

## 2. User picks
Send `V/music/sheet.md` and wait. "play B" → `previewMusicTrack {track: <id>}` (plays on the Mac).
They answer `B`, `B start 18.5`, `B -3`, or `none`.
```bash
python3 scripts/music.py pick V B [--start 18.5] [--trim -3]
```

## 3. Place in Edits
1. `addMusicTrack {audioAssetId: <id>}` (Edits catalog) or, for a library file, stage it with
   `ln -f` into `~/Movies/claude-edits/<p>/<v>/music/` and `addMedia {path, audioKind: "music"}`.
   Either lands at 0 and runs to the timeline's end.
2. Start inside the track at the pick's `start` (`slipClip` on the music element), then
   `trimMusicClip` so it ends with the cut. *First run: verify `slipClip` works on music; if
   not, note the working call in `playbooks/edits.md`.*
3. `setFade {id, fadeIn: 0.5, fadeOut: 1.5}`.
4. Level (flat bed, no ducking unless the style says so): `loudness {id}` on the music element
   (reads the source, ignores volume) → gain = 10^((voice LUFS − 20 − music LUFS)/20), then the
   pick's trim. Voice LUFS from `scripts/loudness.sh` on the source (or audio_polish once it runs).
   Library beds with a remembered gain for this project use that (the pick shows it).
   `setVolume {id, volume: gain}`.

## 4. Check
`elements` on the music track: one element, 0 → cut end, fades set, volume as computed.
`run.json`: `steps.music = "review"`, `music: {id, name, start, gain}`. Judged in the review listen.

## 5. After approval
```bash
python3 scripts/music.py log V [--gain <final gain>]
```
Records the bed, its highlights and the gain it ended at in the shared catalog, so it's option
A (★) next time in this project and ◇ in others. Free tracks: add the credit to `CREDITS.txt`.
