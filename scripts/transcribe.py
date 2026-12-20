#!/usr/bin/env python3
"""Word-level transcript with Whisper large-v3-turbo on the Mac GPU (mlx-whisper). Free, local.

Usage: .venvs/mlx-whisper/bin/python scripts/transcribe.py MEDIA OUT.json --project projects/<p>
         [--model mlx-community/whisper-large-v3-turbo]

- Language is LOCKED to the project's vocabulary.json "language" (default en). Never
  auto-detect: on a short quiet clip it produced multilingual gibberish, and Hindi-heavy
  speech came out translated. Locked to English, "ka/ke/wala" stay as spoken.
- Word timestamps on. Fillers ("umm", "uh") and restarts are written out, so the rough cut
  can find them without a second transcript.
- The project's vocabulary "hint" names go in as the prompt; "replace" fixes the rest.
- Pauses are NOT taken from here: plan_cuts.py measures them from the audio loudness.

Writes {"engine", "language", "segments":[{start,end,text,words:[{word,start,end,score}]}],
        "replaced": [...]}  (same shape as the WhisperX script, so plan_cuts.py reads either).
"""
import argparse, json, subprocess, sys, tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vocab  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("media"); ap.add_argument("out")
ap.add_argument("--project", help="projects/<p>: reads style/vocabulary.json")
ap.add_argument("--model", default="mlx-community/whisper-large-v3-turbo")
ap.add_argument("--lang", help="override the project's language (still locked, never auto)")
a = ap.parse_args()

v = vocab.load(a.project) if a.project else None
if a.project and v is None:
    print(f"note: no vocabulary.json in {a.project}; no hint, no replacements", file=sys.stderr)
lang = a.lang or (v or {}).get("language") or "en"

import mlx_whisper  # noqa: E402

with tempfile.TemporaryDirectory() as td:
    wav = Path(td) / "a.wav"   # decode with the ffmpeg CLI: any container, first audio stream
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", a.media, "-vn", "-ac", "1",
                    "-ar", "16000", str(wav)], check=True)
    res = mlx_whisper.transcribe(
        str(wav), path_or_hf_repo=a.model, language=lang, task="transcribe",
        word_timestamps=True, initial_prompt=vocab.prompt(v),
        # True keeps the prompt's disfluent style past the first 30 s window (False lost
        # punctuation and fillers after it). No hallucination_silence_threshold: it dropped a
        # real word ("gaps") at a window edge in the Dec 5 test.
        condition_on_previous_text=True, verbose=None)

dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
                           "csv=p=0", a.media], capture_output=True, text=True).stdout or 0)
segs, dropped = [], []
for s in res["segments"]:
    ws = s.get("words", [])
    # Whisper invents text over trailing silence; such words come with ~zero length or sit
    # past the end of the audio (Dec 5: "What's that going to be like?" at the last 0.02 s)
    flat = sum(1 for w in ws if w["end"] - w["start"] <= 0.02 or (dur and w["start"] >= dur - 0.05))
    if ws and flat >= max(2, len(ws) / 2):
        dropped.append(s["text"].strip()); continue
    words = [{"word": w["word"], "start": round(w["start"], 3), "end": round(w["end"], 3),
              "score": round(w.get("probability", 1.0), 3)} for w in s.get("words", [])]
    if not words:
        continue
    segs.append({"start": round(s["start"], 3), "end": round(s["end"], 3),
                 "text": s["text"].strip(), "words": words})

out = {"engine": f"mlx-whisper {a.model}", "language": lang, "segments": segs, "replaced": [],
       "dropped_hallucinations": dropped}
if v:
    for s in segs:
        out["replaced"] += vocab.fix_words(s["words"], v)
        s["text"] = vocab.fix_text(s["text"], v)
Path(a.out).parent.mkdir(parents=True, exist_ok=True)
Path(a.out).write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
n = sum(len(s["words"]) for s in segs)
print(f"wrote {a.out}: {len(segs)} segments, {n} words, lang={lang} (locked), "
      f"{len(out['replaced'])} replaced")
for r in out["replaced"]:
    print("  " + r)
for d in dropped:
    print(f"  dropped (zero-length words, likely invented): {d}")
