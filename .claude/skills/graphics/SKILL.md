---
name: graphics
description: Per-video step after captions. Plans graphic blocks from the cut transcript, builds them in HyperFrames from the project's design system (glass cards on a stage, split layout so the face is never covered), renders each block as a transparent bt709 ProRes 4444 clip, moves the footage and captions in Edits to match, and checks frames. Use for graphics, titles, lists, overlays, or as part of edit-video.
---

# Graphics (face check → plan → build → Edits → QA)

Input: the cut + captions in Edits, `cuts.json` (`timeline_words` = word times on the cut).
Read first: the project's `style/style.md` (layout, vocabulary, consistency, icons, pacing),
`style/tokens.css` (glass + split tokens), `style/components.css`, `.claude/skills/hyperframes/SKILL.md`.
Run HyperFrames with `PATH=/opt/homebrew/bin:$PATH HYPERFRAMES_SKIP_SKILLS=1 HYPERFRAMES_NO_UPDATE_CHECK=1`.

## Rules (from the Dec 1 review)
- **Never cover the face.** Graphics over the face read as blocked/blurred.
- **Consistent, every item:** a list said aloud gets one chip per item, all of them, at the word.
  Same marker on every item. Icons only if *every* item has a literal Lucide icon.
- **Balanced:** one block per run of related beats; swap cards inside it. Full-frame face
  between blocks and wherever the face is the subject. Don't add graphics to "fill" time.
- No lower third unless the video needs it. No stand-in icons.
- **Open full-frame**: no block at t = 0; the first block enters at a clip start after the opening line.
- **Never move the captions** (they stay at y 0.75 on the scrim). Dec 1: moving them to the seam
  collided with the card and the face.

## 1. Face check
`detectSubjects {aliasId, sampleEvery: 0.5}` (result is big: save it to `transcript/subjects.json`),
map source → cut time through `cuts.json` keep segments, and list face top/bottom per 2 s.
If the face top is below ~0.30 everywhere a card would show, a small card could float above
the head; otherwise (close phone framing) use the **split layout** for every block.

## 2. Plan → `graphics/graphics.json`
Plan together with b-roll (`.claude/skills/broll-plan`): one visual plan, so a graphic block
and a b-roll insert never claim the same seconds. Inside a block, b-roll can take a card's place
in the stage.

**Look in the shared library first** (`.claude/skills/assets`): `python3 scripts/assets.py find
--kind graphic --project <p> [--tag checklist]`. A stored block that fits goes in with
`assets.py graphic-place` and is retimed; one from another project is rebuilt in this
project's design system (restyle), never used as rendered. Offer reuse/restyle options to the
user next to new blocks. Downloaded backgrounds/textures (`find --kind video --tag motion-background`,
marked `adapt`) can sit behind a block only after they are adapted to this project's tokens
(assets skill, "Downloaded packs"); never the raw clip.

```json
{"project": "<p>", "duration": <cut s>, "layout": "split", "blocks": [
  {"id": "b1", "start": 3.1, "end": 23.2,
   "cards": [
    {"type": "kinetic", "start": 3.55, "end": 5.9, "kicker": "…", "words": ["…"], "em": 3},
    {"type": "checklist", "start": 6.1, "end": 16.5, "kicker": "What it studies",
     "items": [{"text": "Face", "at": 6.45}, {"text": "Speech", "at": 7.72}]}]}]}
```
- `at` = the start of the item's first word (`timeline_words`). Every spoken item is listed.
- A block's entrance and exit each take 0.6 s (`enter: false` exists but never use it at t = 0).
- Put block edges where the footage move lands on a clip without a cut inside the 0.6 s
  (start a block at a clip start, or check no clip boundary falls in the transition).
- Show the plan to the user on early runs (taste is theirs).

## 3. Build + check
```bash
python3 scripts/build_graphics.py projects/<p>/videos/<v>
```
Writes `graphics/hf/compositions/<block>.html`, `solo-<block>.html` (render these) and `index.html`
(snapshots only). Each block = stage with a rounded window (SVG mask; the window shrinks from
full frame to the split window with `power2.inOut`, the same curve and 0.6 s as Edits) + glass
cards. In `graphics/hf/`: `npx hyperframes check --json` (ignore `multiple_root_compositions`
from the solo pages, `outside_safe_zone` on kickers, `container_overflow` on the window rim,
`first_frame_empty`, `film_silent`, `dead_stretch`) and `npx hyperframes snapshot --at <t,…>`.

## 4. Render (one MOV per block)
```bash
npx hyperframes render -c solo-<block>.html --format mov --quiet -o ../out/split-<block>-v<n>.mov
```
ProRes 4444 `yuva444p12le`, bt709. ~300 MB for a 23 s block (the stage is opaque). Never
range-render `index.html`. New file name per re-render (Edits dedupes by path).

## 5. Edits
1. Delete old graphic overlays (`selectById` + `addToSelection` + one `delete`).
2. **Footage**: split pose = `x 0.5, y 0.6, scale 0.8` (`--split-*`). Clips fully inside a block:
   `setTransform {id, x, y, scale}`. The clip holding a transition:
   `setTransformKeyframes` (clip-relative times, e.g. `[{time:0, full},{time:0.6, split}]`), then
   `setKeyframeEasing {preset: 12}` (= easeInOutCubic) on the first keyframe. **The `seconds` it
   wants are the stored keyframe times (source-based), not timeline times**: call it once with
   the timeline time, the error lists the stored `keyframeTimes`, use the first one.
3. **Overlays**: stage `ln -f` into `~/Movies/claude-edits/<p>/<v>/graphics/`, `addOverlay {path,
   startSeconds: block.start, x: 0.5, y: 0.5, scale: 1}`, then `moveToLayer {toLayer: 1}`.
   Track order must end up: footage → stages → caption scrim (full length) → captions.
   If the scrim is on track 1, re-add it (`addOverlay` scrim.png, `trim` right to the cut
   length, `moveToLayer {toLayer: 2}`; the captions it overlaps are pushed above it).
4. **Captions are not touched.** They stay at y 0.75 in split blocks too.

## 6. QA
- `captureFrame {times}` at each card's busiest moment and **mid-transition** (block start/end
  ± 0.3 s): first frame full-face, face inside the window, no black edge between stage and
  footage, captions at the bottom on the scrim, chips on their words.
- `run.json`: `steps.graphics = "done"`, blocks, overlay files and start times.

## 7. After approval
Promote every kept block: `python3 scripts/assets.py graphic-add V <block> --name "<what it
shows>" --tags … --render graphics/out/<file>.mov` (spec + render, bound to this project's style).
`build_graphics.py` takes every look value (colours, split geometry) from the project's
`tokens.css`, so never hard-code one there: it would leak into other projects' restyles.

## Reference run (Dec 1, 2026, 59 s cut, close phone framing)
v1 (cards over footage, lower third, mixed icons) was rejected: cards covered the face,
abrupt entrances, missing items, random icons. v2: 2 split blocks (0–23.2, 29.6–44.3),
4 cards (hook + 3 check lists, 10 items, every one said). v2 review: captions moved to the
seam collided with card and face, and the video opened in split: both fixed (block 1 enters at
3.1 s, captions untouched).
