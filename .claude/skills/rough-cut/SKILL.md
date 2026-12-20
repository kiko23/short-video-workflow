---
name: rough-cut
description: Second per-video step. Builds the talking-head rough cut in Edits from word timings - removes fillers, long pauses and earlier takes, never a real word. Use after intake, or when the user asks to cut, tighten or clean up a talking-head clip.
---

# Rough cut

Input: `run.json` from `intake`, the Edits project open with the clip in the media bin.
Output: `cuts.json` + `cuts.md` in the video folder and a cut timeline in Edits that matches.
Read the project's `style/style.md` → Pacing first; its numbers override the defaults below.

## 1. Transcript (made once, then reused)

Whisper **large-v3-turbo** on the Mac GPU (mlx-whisper), free and local, never a paid service:
```bash
.venvs/mlx-whisper/bin/python scripts/transcribe.py V/raw/<clip> V/transcript/whisper.json \
  --project projects/<p>
```
~40 s for an 85 s clip. What it does, and why (Dec 5 tests on the user's own speech):
- **Language locked** to `style/vocabulary.json` → `language` (en). Never auto-detect: a short
  quiet clip came out as multilingual gibberish and Hindi-heavy speech got *translated*.
  Locked, the speaker's Hindi words stay as spoken ("product ka demo").
- **Fillers written out** ("uh", "umm") with word timings, so no second transcript is needed.
  This depends on the disfluent prompt in `scripts/vocab.py` (a plain prompt gave 0 of 11
  fillers, this one 10 of 11) and `condition_on_previous_text=True`.
- **Names:** `vocabulary.json` `hint` goes into the prompt; `replace` fixes what it still
  mishears (brand names, product names, local words...), logged in the JSON's `replaced`.
  Add every new misheard name there: it fixes the transcript *and* the captions.
- **Hallucinations dropped:** Whisper invents sentences over trailing silence; segments made
  of zero-length words are removed and listed in `dropped_hallucinations`.
- **Word timing is loose:** Whisper runs each word into the next (a word often starts back
  at the end of the previous one, over the pause). So pauses are never taken from the
  transcript; see 2.

Fallback: `.venvs/whisperx/bin/python scripts/transcribe_whisperx.py` (forced alignment, tight
word timing, but **drops fillers**: pair it with an Edits `transcribeClip` saved as
`transcript/edits.json` and pass `--fillers-from`). Edits' transcript is never the timing source
(its times can be seconds off after a filler).

## 2. Plan

```bash
python3 scripts/plan_cuts.py V/transcript/whisper.json V --duration <run.json duration> \
  --audio V/raw/<clip>
```
- **Fillers** (uh, um, umm, hmm, erm and stretched forms) are cut; their edges snap to the
  sound itself (max 0.12 s move), with a frame of margin.
- **Pauses come from loudness, not the transcript.** A quiet run in the audio (under the
  noise floor + `--silence-db`, default 8) longer than the allowed pause is cut down to it:
  0.25 s, or 0.35 s after a full stop so the point lands. Cuts under 0.2 s are skipped.
  8 dB is deliberate: at 12 dB a softly spoken "it" counted as silence and was cut; 10 dB was
  clean on the test clip but only 0.4 dB from that word. Use 10 for a tighter cut, then listen.
- **Retakes:** a phrase whose first 3 words repeat in one of the next 3 phrases (or that is a
  prefix of one) is dropped, last take wins.
- **Possible fillers** that are real words ("basically", "you know", "like", "actually") are
  listed in `cuts.md`, never cut automatically.
- **Audio guard:** sustained sound (≥ 0.2 s) between kept words is kept as a `[sound]` island
  (a word the transcript missed is never lost), listed in `cuts.md`.
- `--pauses-from-transcript` restores the old gap-based pause cutting (WhisperX only).

**Listen before building** (local, ~40 s, no Edits needed):
```bash
scripts/listen_cut.sh V/cuts.json V/raw/<clip> projects/<p>
```
Renders the keep segments, re-transcribes them and diffs against the plan: must say
`fillers left: 0; missing: none`. Misreads ("handle → handheld") are fine.

## 3. Approve (early runs)

Show the user `cuts.md` (rendered): length before → after, retakes dropped, re-timed words,
`[sound]` spots.
Taste is theirs: on early runs wait for an OK on the cut list before building.

## 4. Build in Edits (3 calls + selects)

1. If the timeline already has other cuts: `selectAll` → `delete`, then
   `addMediaPanelItemsToTimeline {aliasIds:[alias], atEnd:true}` (one clip, source 0 = timeline 0).
2. `splitAt {id: clip, times: cuts.json.split_times}` (one undo step, snaps to project frames).
3. Pieces come back in order and alternate keep/remove, starting with *remove* when the first
   keep starts after 0. Check each piece by its midpoint against `cuts.json.removed`, then
   `selectById` the first removed piece and `selectById {addToSelection:true}` the rest,
   then one `delete` (the main track ripples closed).

## 5. Check

- `clips` → save as `edits-clips.json` → `python3 scripts/check_cut.py cuts.json edits-clips.json`
  (count, back to back, each source in/out within one frame). Must pass.
- **Listen by transcript (the built cut):** export a draft (`setExportSettings` 720p/Low, file name
  `qa-*.mp4` in the staging folder; this is QA, not the one final export), `importToMediaBin` it,
  `transcribeClip` it (**this inserts the draft on the main track at 0 — `clips`, then delete
  that clip straight away**), and compare the words with `cuts.json` keep text: no fillers left, no kept
  word missing. Misreads by the ASR ("detail"/"details") are fine; a missing word is not.
- Update `run.json`: `steps.rough_cut = "done"`, `cut_duration`, Edits clip count.

## Reference runs (84.6 s phone clip)
Dec 5, turbo + loudness pauses (plan + `listen_cut.sh` only, Edits was down): 84.6 s → 64.4 s,
26 segments, 10 fillers, 15 silences cut, 1 `[sound]` island; 159/159 words, 0 fillers.
Bugs found on the way, all fixed in `plan_cuts.py`/`transcribe.py`: a piece between two
silences was dropped because its word's midpoint sat in the silence (words now belong to the
piece they overlap most); "speech" lost its "ch" (turbo ended it 0.27 s early); a soft "it"
cut at 12 dB; merging short peaks into a silence cut "actually"; invented trailing sentences.

Dec 1, WhisperX + Edits fillers:
84.6 s → 59.1 s, 32 segments, 9 fillers (edges snapped to audio), 4 re-timed words,
2 `[sound]` islands kept.
Edits build: 1 `splitAt` (64 times) + 33 selects + 1 `delete`; `check_cut` pass; the draft's
re-transcript had 0 fillers and 0 missing words. It took 4 builds to get there; each fix is now
in `plan_cuts.py`.

## Traps
- Never cut pauses from transcript timing: always pass `--audio`.
- Never let Whisper auto-detect the language, and never run it without `--project` (no
  vocabulary = no names, a plain prompt = no fillers).
- Delete old `qa-*.mp4` drafts once checked; they stay listed in Edits' media bin.
- `trimClip {side:right}` needs a positive delta; `splitAt` + `delete` avoids trims altogether.
- Captions are generated *after* the cut (on the cut timeline), so cut fillers never show up.


## Lead-in rule (Dec 7, 2026)
Leave at least 100 ms before the first word of any clip, the first clip especially. A word whose attack starts 20 ms after an in-point gets swallowed on playback (the 2026-12-05 video lost its opening "I" this way). Check the loudness envelope at every in-point, not the transcript edge.
