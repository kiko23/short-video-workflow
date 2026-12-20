#!/bin/bash
# Listen to a cut plan by transcript, before building it in Edits.
# Renders cuts.json's keep segments from the raw audio (scratch WAV), re-transcribes it with
# Whisper turbo and prints the words: there must be no fillers left and no kept word missing.
# Usage: scripts/listen_cut.sh V/cuts.json V/raw/<clip> projects/<p> [OUT_PREFIX]
set -euo pipefail
C=$1; R=$2; P=$3; O=${4:-$(dirname "$C")/qa-listen}
cd "$(dirname "$0")/.."
F=$(jq -r '[.keep|to_entries[]|"[0:a]atrim=\(.value.in):\(.value.out),asetpts=PTS-STARTPTS,afade=t=in:d=0.01,afade=t=out:st=\((.value.out-.value.in-0.01)):d=0.01[a\(.key)]"]|join(";")' "$C")
N=$(jq '.keep|length' "$C"); L=$(for i in $(seq 0 $((N-1))); do printf "[a$i]"; done)
ffmpeg -nostdin -v error -y -i "$R" -filter_complex "$F;${L}concat=n=$N:v=0:a=1[o]" -map "[o]" "$O.wav"
.venvs/mlx-whisper/bin/python scripts/transcribe.py "$O.wav" "$O.json" --project "$P" 2>&1 | grep -v Fetching
echo "--- re-transcript of the cut:"
jq -r '.segments[].text' "$O.json" | tr '\n' ' '; echo
python3 - "$C" "$O.json" <<'PY'
import json, re, sys, difflib
n = lambda t: re.findall(r"[a-z0-9']+", t.lower())
plan = [w for k in json.load(open(sys.argv[1]))["keep"] for w in n(k["text"]) if w != "sound"]
heard = [w for s in json.load(open(sys.argv[2]))["segments"] for w in n(s["text"])]
fill = [w for w in heard if re.fullmatch(r"u+h+|u+m+|h+m+|e+r+m+", w)]
sm = difflib.SequenceMatcher(None, plan, heard, autojunk=False)
missing = [" ".join(plan[i1:i2]) for op, i1, i2, j1, j2 in sm.get_opcodes() if op == "delete"]
changed = [f'{" ".join(plan[i1:i2])} → {" ".join(heard[j1:j2])}' for op, i1, i2, j1, j2 in sm.get_opcodes() if op == "replace"]
print(f"--- {len(plan)} planned words, {len(heard)} heard; fillers left: {len(fill)}; missing: {missing or 'none'}")
if changed:
    print("    heard differently (ASR misreads are fine, a missing word is not): " + "; ".join(changed))
PY
rm -f "$O.wav"
