---
name: captions
description: Per-video step after the rough cut. Adds Edits' native word-by-word captions to the cut, styled from the project's style (font, active-word colour, line length), and fixes misheard words. Use when the user asks for captions/subtitles, or as part of edit-video.
---

# Captions

Input: the rough-cut timeline in Edits (`run.json`, `cuts.json` with `timeline_words`).
Read the project's `style/style.md` → Captions and `tokens.css` (`--fw-caption`, `--lime`) first.

## 0. Font (once per project and weight)
Edits imports a variable font as **one style**, so make a static instance per weight:
```bash
uvx --from fonttools python scripts/font_static.py style/fonts/<Var>.ttf 800 "Cabinet Grotesk ExtraBold" CabinetGrotesk-ExtraBold style/fonts/CabinetGrotesk-ExtraBold.ttf
ln -f style/fonts/CabinetGrotesk-ExtraBold.ttf ~/Movies/claude-edits/<project>/_fonts/
```
`importAccountFont {path}`; `listAccountFonts` should then list the PostScript name. Account
fonts persist, so check the list before importing again.

## 1. Scrim first (so it sits under the captions)
Edits stacks each new overlay track on top, so add the style's caption scrim **before**
generating captions. From `tokens.css`: `--scrim` (graphite, 0.78 at the bottom, fading up) over
`--caption-y` + 280 px = the bottom 840 px of 1920:
```bash
ffmpeg -v error -y -f lavfi -i "color=c=black:s=1080x1920,format=rgba" -frames:v 1 \
  -vf "geq=r=10:g=10:b=11:a='if(gt(Y,1080),255*0.78*(Y-1080)/840,0)'" V/graphics/out/scrim.png
```
Stage it, `addOverlay {path, startSeconds: 0, x: 0.5, y: 0.5, scale: 1}` (a photo lands as 3 s),
then `trim {id, side: "right", deltaSeconds: -(cut − 3)}` to cover the whole cut.
If the scrim was added after the captions: `moveToLayer {id: scrim, toLayer: <caption track>}`
puts it underneath; Edits pushes the overlapping captions to other tracks above it (fine).

## 2. Generate (on the cut, never before it)
- The timeline must hold **only the cut**. `transcribeClip` on a library item inserts that item
  on the main track (even when the timeline isn't empty), so after any QA transcription run
  `clips` and delete stray clips first. Captions over a deleted clip are deleted with it.
- `generateCaptions {style: "Word Highlight", language: "en", source: "video"}` → `jobStatus`.
  "Word Highlight" = words appear as spoken, the active word in the highlight colour
  (the closest native match to `.caption .w.is-on`).
- `setCaptionHighlightColor {color: <--lime>}` (applies to every caption in one call).

## 3. Shorten lines (style: 1–3 words per line, max 2 lines)
Edits' phrases run up to ~12 words. Save `captions` as `{"captions": [[id,start,end,text],...]}`
in `captions-edits.json`, then:
```bash
python3 scripts/caption_plan.py V/captions-edits.json V/cuts.json > V/caption-plan.json
```
Apply each caption's `times` with `splitCaption {id, time}`; for a second split, continue on
the **right-hand** new id. Edits splits by its own token times, so a word can land one piece
off from the plan. Read the pieces back (`elements {trackId, fields:[text,startTime,endTime]}`)
and `mergeCaptions` a stray single word into its neighbour where it reads better.

## 4. Fix words
Compare caption text with `cuts.json` keep text, then run every caption's text through the
project's find-and-replace list (`style/vocabulary.json` → `replace`):
`python3 scripts/vocab.py text "<caption text>" --project projects/<p>` (or `vocab.fix_text`
in a loop). Edits' captions come from its own ASR, so they mishear the same names Whisper did
(brand names, product names, local words). A new misheard name goes into `vocabulary.json`, not
just this video.
`editCaption {id, text}` **replaces the whole text of that piece**: `getElement` it first and
retype every word, or words go missing (Dec 1: "This is a handle video" was retyped as
"This is a handheld" and lost "video"). Fillers never appear if the rough cut removed them;
an "uh" in the captions means a filler tail survived the cut, so fix the cut, not the caption.

## 5. Style every caption
`setTextFont {id, family: <PostScriptName>}` is **per caption** (no apply-all): one call per id,
sent in parallel batches. Size 96 (Edits units, 1440-wide canvas) ≈ 64 px at 1080, matching
`--fs-caption`. The default position (~75 % down the frame) is inside the Instagram safe area.

## 6. Check
- `elements` on the caption track: count, every `fontFamily` = the static font, no filler words,
  text matches the cut.
- `captureFrame {times}` at 3–4 points: font, lime active word, inside the safe area.
- Update `run.json`: `steps.captions = "done"`.

## Reference run (Dec 1, 2026)
33 generated phrases → 22 splits, 1 merge → 54 captions; 4 word fixes; all 54 in
CabinetGrotesk-ExtraBold. It took one more cut rebuild: the first captions showed an "uh",
which was a filler tail the transcripts had mistimed (now fixed in `plan_cuts.py`).

## Split layout (set by the graphics step)
Captions keep their position (y 0.75) and the scrim stays full length during split blocks.
Moving them to the seam between card and window was tried and rejected (Dec 1).

## Not native (yet)
- Captions pause during full-screen title cards: delete/trim the captions under those cards
  in the graphics step.
