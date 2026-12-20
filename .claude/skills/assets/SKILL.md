---
name: assets
description: The shared asset library (assets/catalog.json + scripts/assets.py). Use before making any asset (look for one to reuse or restyle), when the user asks to reuse something from another video or project, and after a video is approved (promote what was made so every later video can use it).
---

# Shared asset library

**Everything made for one video must be reusable by any other video, in any project.**
One catalog for all projects: `assets/catalog.json` (in git). Files under `assets/<kind>/`
(gitignored; hard-linked in, so promoting costs no disk). Tool: `scripts/assets.py -h`.

| Kind | Style-bound? | Reuse in another project |
|---|---|---|
| sfx, music, broll (movie/meme/stock/…; `scripts/broll.py`), image, video, lut, font | no | as-is |
| broll category `graphic` (code-made) | yes | restyle from its HTML spec |
| downloaded visual packs: motion backgrounds, overlays, textures, LUTs, stock images (`needs_adapt`) | raw, neutral in the library; style-bound once adapted | **adapt** per project, never as-is (below) |
| graphic (HyperFrames block) | yes, to the project whose design system rendered it | **restyle**: the stored spec re-renders with the new project's tokens; the old render is never used there |

Style rule still holds: a project never takes another project's *look*. Reusing a graphic
across projects means taking its content and structure and rebuilding it in the target
project's design system. Sounds and music from other projects are *offered* (◇), never picked
for the user.

## Downloaded packs (raw visuals)
Packs the user downloads are unzipped once into the global library: LUTs in
`assets/luts/<pack>/`, sounds in `assets/sfx/<pack>/<category>/`, motion backgrounds in
`assets/video/motion-backgrounds/`. Visual items get `needs_adapt: true` (`assets.py add …
--needs-adapt`); `find` shows them as `adapt`.

**A raw visual never goes into a video as downloaded.** Adapt it to the project's design system
first, reading `projects/<p>/style/` (tokens.css palette, style.md motion/opacity rules):
- motion background / texture: recolour to the palette (e.g. ffmpeg `format=gray` then a
  gradient map from the token colours, or use the clip as a luma/mask source inside a HyperFrames
  composition whose colours come from tokens.css), crop/scale to the layout, set speed, blur and
  opacity from style.md, strip its audio, export in the format the step needs (ProRes for Edits).
- LUT: only through the project's grade (style.md / `style/luts/`), tested on that project's
  footage at the strength the project sets; a LUT is never applied raw at 100 %.
- image / overlay: recolour, crop and treat per tokens like any other graphic.
Then promote the result as a new asset bound to that project:
`assets.py add OUT --kind video --style <p> --derived-from <raw id> --made-by "<exact filters/args>"`.
Next time the same project reuses the adapted file; another project adapts the raw itself.
Sounds from packs are style-neutral and need no adapting.

## Before making something
```bash
python3 scripts/assets.py find --kind <k> [--role r] [--tag t] --project <p> [--platform youtube]
```
Ranked: used in this project → this project's unused → other projects'. `reuse` column:
`as-is`, `re-render` (same project, its style changed), `restyle` (other project's graphic).
Shortlists (sfx, music, graphics treatments) list library options first.

## Reusing a graphic block
```bash
python3 scripts/assets.py graphic-place graphic:<slug> projects/<p>/videos/<v> --at <cut s>
```
Adds the block to that video's `graphics/graphics.json` (with `from_asset`). Retime card
`start/end` and item `at` to this video's `timeline_words`, edit wording to match what's said,
then build/render as usual (`graphics` skill). AS-IS reuse of the stored render only when the
project, style hash and timing all match.

## After the video is approved (part of the bake-in)
Promote everything that was made and kept:
- graphic blocks: `assets.py graphic-add V b1 --name "<what it shows>" --tags … --render graphics/out/<file>.mov`
- sounds / music: `sfx.py log V`, `music.py log V` (they write the catalog)
- anything else generated or downloaded (images, AI video, b-roll, LUTs, a voiceover):
  `assets.py add FILE --kind <k> --name … --tags … --project <p> --video <v>
  --source generated|download|synth --made-by "<tool + prompt/args>"`
  No licence fields: downloaded/user-given assets are free to use everywhere (CLAUDE.md).
  Always record how it was made (prompt, script, args) so it can be regenerated or varied.
- `assets.py use ID --project P --video V --role R` for any reused asset not logged above.

Names describe content, not the video ("What it studies checklist", not "b1"). Tags: content
(`checklist`, `hook`), mood, video type.

## Disk
`assets.py gc` reports size and missing files. Graphic renders are regenerable from their spec:
`gc --drop-renders` frees them when disk is tight (check `df -h ~`). Never drop sfx/music/media
files: those can't be regenerated (unless `made_by` says how).
