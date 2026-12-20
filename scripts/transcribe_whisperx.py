#!/usr/bin/env python3
"""Word-level transcript with WhisperX (large-v3, CPU int8, English alignment).
Usage: .venvs/whisperx/bin/python scripts/transcribe.py MEDIA OUT.json [--lang en]
Writes {"segments":[{start,end,text,words:[{word,start,end,score}]}]}."""
import argparse, json
import whisperx

p = argparse.ArgumentParser()
p.add_argument("media"); p.add_argument("out")
p.add_argument("--lang", default="en"); p.add_argument("--model", default="large-v3")
a = p.parse_args()

audio = whisperx.load_audio(a.media)
model = whisperx.load_model(a.model, "cpu", compute_type="int8", language=a.lang)
res = model.transcribe(audio, batch_size=8, language=a.lang)
align, meta = whisperx.load_align_model(language_code=a.lang, device="cpu")
res = whisperx.align(res["segments"], align, meta, audio, "cpu", return_char_alignments=False)
with open(a.out, "w") as f:
    json.dump({"segments": res["segments"]}, f, indent=1)
n = sum(len(s.get("words", [])) for s in res["segments"])
print(f"wrote {a.out}: {len(res['segments'])} segments, {n} words")
