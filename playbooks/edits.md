# Edits playbook

Capability map and traps for driving Instagram Edits for Mac through its automation MCP
(`http://127.0.0.1:19501/mcp`). Mapped in Phase 1 on Dec 1, 2026, schema `2026.10.19-1`.
Full tool list: `playbooks/edits-tools.md` (288 tools on the editor screen).

## Connection

- Edits must be open with Settings → Automation → Automation Server on. The MCP is registered
  in Claude Code's local config (token never in the repo).
- **The tool set follows the screen.** Home shows ~40 tools (projects, catalogs, import). Editing
  tools only appear after `newProject` / `openProject`; `closeProject` hides them again. If a tool
  "doesn't exist", check `appState` first.
- Long jobs (`generateCaptions`, sometimes `transcribeClip`) return `status: running` + `jobId`.
  Call `jobStatus` straight away; it blocks up to 20 s. Don't sleep between calls.
- Export is async: `export` → poll `exportStatus` (`preparing` → `complete`). A 3 s 1080p export
  takes ~5 s; 4K ~10 s.

## File access (sandbox) — the big one

- Edits only reads files under **`~/Movies`** (or ones the user picked in a dialog). Anything in
  the repo fails with `sandboxUnreachable`.
- **Symlinks don't work. Hard links do** (same APFS volume, zero extra disk). Stage every file
  Edits needs (footage, overlays, LUTs, fonts, audio) with `ln -f SRC ~/Movies/claude-edits/<project>/<video>/NAME`.
- This applies to `addMedia`, `addOverlay`, `importLUT`, `importAccountFont`, `export` paths.
  Export straight into the same staging folder, then hard-link/copy the final to `~/Downloads`.

## Capability map (route per pipeline step)

| Step | Edits native? | How | Verified |
| --- | --- | --- | --- |
| Project / canvas | ✅ | `newProject`, `setCanvas {aspect: 9:16 \| 16:9 \| 1:1 \| 4:5, frameRate: 24 \| 30 \| 60}` | ✅ 9:16 and 16:9 |
| Import footage | ✅ | `addMedia` (main track, at playhead) or `importToMediaBin` + `addMediaPanelItemsToTimeline` for exact placement | ✅ phone HEVC, rotation handled |
| Transcript | ✅ fast | `transcribeClip` → word start/end (source seconds for a library item), keeps fillers ("uh"). ~6 s for 85 s. **Timing can be seconds off** after a filler, and it mishears ("handheld" → "handle"). Use for fillers + QA, not as the only timing source | ✅ Dec 1 vs WhisperX |
| Pauses / fillers | ✅ | `findPauses`, `transcriptJumpCut` | listed, not yet run |
| Rough cut | ✅ | **`splitAt {id, times[]}`** (one undo step, frame-snapped) → `selectById` the removed pieces (`addToSelection`) → one `delete`; the main track ripples closed. Also `trimClip`, `splitClip`, `reorderClip`, `slipClip` | ✅ 32-segment cut, every source in/out within 1 frame |
| Noise / voice cleanup | ✅ | `setSound` (Voice Enhance reduce-noise / enhance 0–100), `processAudio` (EQ, notch, isolation) | listed; ClearVoice stays the fallback |
| Loudness | ✅ | `loudness` (LUFS + peaks) — **matches `scripts/loudness.sh` exactly** (−16.3 / −4.0 on the same span). `processAudio` `normalize {lufs}` sets level | ✅ meter |
| Limiter at −6 dBFS | ❓ | `processAudio` has no limiter step. Bake the polish with ffmpeg before import unless normalize alone stays under −6 dBFS TP | to test |
| Colour / LUT | ✅ | `importLUT` takes **our own `.cube`** (applied on clip or adjustment layer, intensity 0–1). Also `setColorGrade`, `setCurve`, `setHSL`, `setColorWheel`, `applyFilter` | ✅ export matches ffmpeg `lut3d` within ~3/255 |
| Graphics overlays | ✅ | `addOverlay {path, startSeconds, x:0.5, y:0.5, scale:1}` (a 1080×1920 clip fills the canvas; each call makes a new top track) — keeps alpha for **ProRes 4444 `.mov`, HEVC-with-alpha `.mov`, PNG**. WebM **not importable**. HyperFrames `render --format mov` is ProRes 4444 tagged bt709 and decodes lime exactly | ✅ 6 graphics + scrim on a 59 s video |
| Text / titles | ✅ | `addText`, `setTextStyle` (size, colour, bold, align, letterSpacing, boxWidth), `setTextFont`, `setTextPosition`, `setTextAnimation`, keyframes | ✅ |
| Custom fonts | ✅ | `importAccountFont` (.ttf/.otf only), stays in the account library | ✅ Clash + Cabinet |
| Captions | ✅ | `generateCaptions {style:"Word Highlight"}` → phrases (up to ~12 words); `setCaptionHighlightColor` (all captions, one call); `setTextFont` **per caption id**; `splitCaption {id,time}` → two new ids; `mergeCaptions`; `editCaption` (replaces the whole piece text) | ✅ 54-caption video, Cabinet 800 static + lime |
| SFX / music | ✅ | `addMedia {audioKind: soundEffect \| music \| voiceover}`, `addSoundEffect`, `searchMusic`/`addMusicTrack` (licensed library), `setVolume`, `setDucking`, `setFade` | listed |
| Transitions | ✅ | `addTransition` (52), `listTransitionsCatalog` | listed |
| Motion | ✅ | `setTransformKeyframes`, `setKeyframeEasing`, `setZoom`, `autoReframe`, `trackObject` (SAM 3) | listed |
| QA | ✅ | `captureFrame` (exact composition frame), `previewVideo`, `frameSheet`, `elements`, `getElement` | ✅ |
| Export | ✅ | `setExportSettings` then `export {path}` | ✅ 1080×1920, 2160×3840, 1920×1080 |

## Export facts

- First `setExportSettings` call must set all five: `resolutionType` (720p/HD/2K/4K = short edge),
  `aspectRatio` (`nineBySixteen`, `sixteenByNine`, …), `quality`, `dynamicRange` (SDR/HDR=HLG),
  `frameRate` (24/30/60, affects bitrate only). Later calls can change one field.
- `bitrate` is in **bits per second** and is honoured (`14000000` at 1080p → 14.2 Mb/s;
  `14000000` at 4K → 13.7; `20000000` at 1080p → 17.2). Tested set in a second call, after the five row fields.
  **Trap (Dec 1, 2026):** `bitrate: 14` or `20` is accepted and echoed back, but means 14 bits/s: the
  encoder falls to its floor, **0.88 Mb/s**, same for any small value (blocky face). Confirmed on a
  plain 8 s clip, so project complexity is not a factor. Always ffprobe the video bitrate anyway.
- **HEVC only.** `codec: h264` is refused ("export pipeline is HEVC-only").
- Output: HEVC Main, bt709 tags, `yuvj420p` (full range), frame rate = project canvas.
- **Audio is fixed at AAC 44.1 kHz, ~100–130 kb/s.** Not configurable. Spec says AAC 320k.

## Traps

1. **New projects default to 1440×2560 at 60 fps.** Always `setCanvas {frameRate}` to the footage's rate right after `newProject`.
2. `trimClip {side: right}` takes a **positive** delta to trim inward. A negative delta does nothing but still returns `trimmed: true`. Verify every edit with `clips`.
3. `addMedia` inserts at the playhead and **ripples** later clips (it returns `shifted`). Seek first, or use media bin + `addMediaPanelItemsToTimeline {atEnd | startTime}`.
4. `captureFrame` JPEGs are tagged **BT.2020 primaries** (nclc 9-1-2): Edits works in a wide-gamut space. Don't compare their pixel values to ffmpeg output; judge colour on the **exported file**.
5. Overlays must be encoded with **explicit bt709 matrix + tags** (`-vf scale=out_color_matrix=bt709:out_range=tv` and `-colorspace bt709 -color_primaries bt709 -color_trc bt709`). Untagged ProRes shifted #C6FF00 to (196,233,0); tagged came out (197,254,0).
6. Variable fonts import as **one style** ("Clash Display Variable Bold"); there is no weight axis. Generate static instances (fontTools `varLib.instancer`) for each weight the style uses (Clash 500/600, Cabinet 500/600/800).
7. Default text box is narrow and **breaks words mid-word**. Always set `boxWidth` (e.g. 0.9).
8. Edits' captions keep fillers ("uh"). Cut them in the rough cut, or `editCaption`.
9. `removeCatalogItem` echoes the element *before* removal; re-read with `getElement`.
10. `transcribeClip` on a library item **puts it on the main track at 0 even when the timeline isn't empty**, rippling the cut later. After any QA transcription, `clips` and delete the stray clip (its overlapping captions go with it).
11. `selectAll` + `delete` clears every track; use it to rebuild a cut from scratch.
12. Photos added with `addOverlay` last **3 s**; lengthen with `trim {side: right, deltaSeconds: -N}`.
13. New overlay tracks stack **on top**. `moveToLayer` onto an occupied track works: the moved element takes the track and the overlapping elements are pushed to tracks above it (how to put a scrim under existing captions).
14. Edits dedupes media by path: give every re-render a new file name.
15. `setTextFont` with an imported font takes the **PostScript name** (e.g. `CabinetGrotesk-ExtraBold`); there is no apply-to-all for captions (`toggleApplyAll` is a voiceover-panel switch).
16. ffmpeg here has **no `drawtext`** (no libfreetype). Text goes through Edits or HyperFrames.
17. Transform keyframes: `setTransformKeyframes` takes **clip-relative** times, `getTransformKeyframes` reports **timeline** times, and `setKeyframeEasing` wants the **stored (source-based)** time. Call it once with any time; the error lists the stored `keyframeTimes`. Easing preset 12 = easeInOutCubic (= GSAP `power2.inOut`). A keyframe's easing shapes the move *out of* it.
18. `detectSubjects` over a whole clip returns ~90 KB: too big for the transcript, so save it to a file and reduce it with a script. Its times are source seconds (map through `cuts.json`).
19. Canvas outside a scaled-down clip is black; anything that shrinks the footage needs a stage over the gaps (see the graphics skill).
20. **`addMedia {audioKind: soundEffect}` lands at 0**, not at the playhead: follow it with `move {id, toSeconds}`. All sound effects share one track.
21. **Audio length is floored to whole frames.** A 0.09 s sound at 30 fps becomes 0.067 s, cut mid-decay. Pad sound files with silence to a whole number of frames.
22. **`loudness {id}` measures the source file**, ignoring the element's `setVolume` gain. It can't verify a mix; compute gains from the files.

## B-roll and inserts (tested Dec 1, 2026 on the phase-2 test cut)

| Mode | Route | Result |
| --- | --- | --- |
| Full-screen cutaway (16:9 clip) | `addOverlay {scale: 1}` → `setTransform {fitMode: "fill", focusX, focusY}` | ✅ fills 9:16 (scale ≈3.16, clamped to cover). A 1080p 16:9 source keeps only ~608 px of width, so it looks soft: prefer 4K or vertical sources, or use the panel mode for 16:9 clips |
| Top panel (16:9 clip above the face) | `addOverlay {x: 0.5, y: 0.2, scale: 1}` | ✅ full-width 1080×608 band at the top; trims the top of the head on close framing |
| Transparent sticker | ffmpeg chromakey → ProRes 4444 `yuva444p` (bt709 tags) → `addOverlay {x, y, scale}` | ✅ alpha respected. Key: `chromakey=0x00FF00:0.18:0.06,despill=type=green`; 0.18 let some of a dark shirt through: tune per clip |
| Section breaker (code-made) | HyperFrames page from the project's tokens → `render --format mov` (ProRes 4444, 1080×1920) → `addOverlay {scale: 1}` | ✅ |

Rules learned:
- **New overlays land on top of everything, captions included.** Move each b-roll element below the scrim and captions: `moveToLayer {toLayer: 1}` (the graphics layer). Track order must stay footage → stages / b-roll → scrim → captions.
- **Overlap on a layer is resolved by pushing up:** `moveToLayer` puts the moved element on the named layer and moves whatever it overlaps to a **new layer just above**. To stack a sticker over a panel, place the sticker first, then move the panel onto the sticker's layer; the sticker goes up a layer. Then check `tracks` that the scrim and captions are still above both.
- **Overlay video keeps its audio at volume 1.** A cutaway has to be muted with `setVolume {id, volume: 0}`; a meme beat keeps it (and the rough cut leaves a gap in the voice).
- Edits read H.264 1080p and ProRes 4444 fine. yt-dlp can hand back **AV1**: fetch with `-S "vcodec:h264,res:1080"`.
- `delete` on the selected b-roll elements removes the empty tracks Edits created for them.

More b-roll results (Dec 1, second run):
- **Split stage:** an overlay at `x 0.5, y 0.17, scale 0.8` sits in the stage above the face window during a graphics block. `moveToLayer {toLayer: 2}` puts it on the scrim's layer; the scrim is pushed up to a new layer and stays above, captions on top. ✅
- **`addGif` inserts the GIF into the main track at the playhead and ripples every later element** (13 elements moved 3 s). Deleting it from the magnetic track ripples them back. Use `addOverlay {path: …gif}` instead: works, no ripple. ✅
- **`addStickerFromCutout {id}`** turns that element itself into a masked cut-out (same id). Edges are rough on dark movie footage: only for small stickers; prefer a green-screen source keyed with ffmpeg.

Proof, scroll and meme beat (Dec 5, 2026, throwaway project `TEST broll-modes 2026-12-05`,
assets in `~/Movies/claude-edits/starter/2026-12-05-broll-modes/`):

| Mode | Route | Result |
| --- | --- | --- |
| Proof card (PNG) sliding in | card pre-placed on a transparent 1080×1920 PNG → `addOverlay {x .5, y .5, scale 1}` → `trim right -1` (photos land at 3 s) → `setTransformKeyframes` `[{t 0, y .85}, {t .45, y .5}, {t 3.6, y .5}, {t 4, y .85}]` | ✅ slides in and out, alpha kept. Highlight baked into the PNG (lime rectangle *multiplied* over the capture, so the text stays dark and real) |
| Bare card PNG | `addOverlay proof-card.png {x .5, y .2, scale .9}` | ✅ **`scale` = card width as a fraction of canvas width** (0.9 → 90% wide), aspect kept |
| Page scroll (H.264, 960×1080, 7 s) | `addOverlay {x .5, y .27, scale .8}` → `setMask {shape rectangle, sizeW 1, sizeH 1, cornerRadius .035}` → `setVolume 0` | ✅ plays smoothly, rounded corners from the mask (no alpha render needed), text readable at phone size. A silent video still reports volume 1: set 0 anyway |
| Meme beat (16:9, own audio) | `addOverlay {scale 1}` at the pause start → `setTransform {fitMode fill, focusX, focusY}` → volume left at 1 | ✅ fills 9:16 (scale 3.16), face back right after, meme audio decodes (`audioLevels` ≈ −18 dB over the clip). Fill keeps only ~32% of a 16:9 width: pick a focusX that keeps the subject's face *and* the gesture; for wide gestures it may not fit (look at frames) |

Learned:
- **Edits decodes Opus audio in MP4** (the library's DiCaprio original played, ≈ −22 dB). No AAC re-encode needed.
- **Finding the pause:** `silencedetect` at −38 dB found nothing on this room tone; read the RMS envelope (`astats` per 0.1 s) and take the stretch at the noise floor (here 10.9–12.5 s at −33 dB).
- **Close framing (face fills most of the frame) leaves no free half.** A lower-half card covered the mouth and beard; a top card covered the eyes. On close shots a proof card or scroll goes in the **split stage** (footage scaled into the window below), never straight over full-frame footage.
- Not tested: transform keyframe easing (`setKeyframeEasing`), whether the slide reads linear; a proof card against real captions (this project had none; the PNG keeps y ≤ 0.72, clear of captions at 0.75).

## Music bed (tested Dec 1, 2026)
- `addMusicTrack {audioAssetId}` puts the track on its own audio track **fitted to the timeline length**; no trim needed.
- `slipClip {id, deltaSeconds}` moves where in the song it starts (in-point 0 → 30.07) without moving the clip.
- `setVolume 0.1` ≈ −20 dB; `setFade {fadeIn, fadeOut}` (an omitted side resets to 0).
- `loudness` fails on library music ("no readable source file"): levels are judged in the review listen.
