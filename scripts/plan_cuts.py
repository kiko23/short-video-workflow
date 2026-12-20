#!/usr/bin/env python3
"""Plan a rough cut from a word-level transcript. Writes cuts.json + a readable cuts.md.

Usage: python3 scripts/plan_cuts.py TRANSCRIPT.json OUT_DIR --audio MEDIA
         [--fillers-from EDITS.json] [--duration S] [options]

Recommended: TRANSCRIPT = scripts/transcribe.py (Whisper large-v3-turbo, English locked; it
writes fillers out, so no second transcript is needed), --audio = the raw clip. With --audio,
pauses are measured from the loudness, not the transcript: each kept word's edges snap to
where its sound starts/stops, and a gap is cut only where the audio is quiet (sustained sound
in a gap is kept as a [sound] island and listed for review, so a missed word is never lost).
--fillers-from (an Edits transcript) is only needed with the WhisperX transcript, which drops
fillers.

TRANSCRIPT is either
  - Edits:    {"words": [[text, start, end], ...]}  or [{"text","start","end"}]  (source seconds)
  - WhisperX: {"segments": [{"words": [{"word","start","end"}]}]}

Rules (defaults follow the style default "trim pauses to <= 0.25 s, keep breaths that land a point"):
  - fillers (uh, um, erm, hmm...) are removed
  - a gap longer than --max-pause between kept words is cut; after a sentence end
    (. ! ?) the pause kept is --land-pause, so the point lands
  - retakes: when a phrase starts with the same --retake-words words as one of the next
    few phrases, or is a prefix of one, the earlier take is dropped (last take wins)
  - pause-only cuts shorter than --min-cut are skipped (not worth a jump cut)
  - every kept segment gets --lead before its first word and --tail after its last,
    never reaching into a removed word
"""
import argparse, json, re

import numpy as np
from pathlib import Path

FILLERS = {"uh", "um", "umm", "uhm", "erm", "er", "ah", "hmm", "mm", "mhm"}
FILLER_RE = re.compile(r"^(u+h+|u+m+|u+h+m+|e+r+m*|a+h+|h*m+|m+h+m+)$")  # ummm, uhhh, hmmm
# real words used as fillers: listed in cuts.md for a look, never cut automatically
SOFT = ["basically", "you know", "i mean", "actually", "like", "sort of", "kind of"]


def is_filler(norm):
    return norm in FILLERS or bool(FILLER_RE.match(norm))


def load_words(path):
    d = json.loads(Path(path).read_text())
    if "segments" in d:
        raw = [w for s in d["segments"] for w in s.get("words", [])]
        words = [{"text": w["word"], "start": w["start"], "end": w["end"],
                  "score": w.get("score", 1.0)} for w in raw if "start" in w and "end" in w]
        src = d.get("engine", "whisperx")
    else:
        raw = d["words"]
        words = [({"text": w[0], "start": w[1], "end": w[2]} if isinstance(w, list) else
                  {"text": w["text"], "start": w["start"], "end": w["end"]}) for w in raw]
        src = d.get("source", "edits")
    for i, w in enumerate(words):
        w["i"] = i
        w["norm"] = re.sub(r"[^a-z0-9']", "", w["text"].lower())
    return words, src


def suspect(w):
    """A WhisperX word whose alignment probably failed: ~zero confidence, or far too long."""
    dur = w["end"] - w["start"]
    return w.get("score", 1.0) < 0.2 or dur > 0.45 + 0.09 * max(1, len(w["norm"]))


def fix_timing(words, path, window=2.5):
    """Re-time suspect words from a second transcript (Edits): same word, nearest in time."""
    other, _ = load_words(path)
    fixed = []
    for w in words:
        if not suspect(w):
            continue
        mid = (w["start"] + w["end"]) / 2
        cands = [o for o in other if o["norm"] == w["norm"]
                 and abs((o["start"] + o["end"]) / 2 - mid) < window]
        if not cands:
            continue
        o = min(cands, key=lambda o: abs((o["start"] + o["end"]) / 2 - mid))
        fixed.append(f'{w["text"]} {w["start"]:.2f}-{w["end"]:.2f} → {o["start"]:.2f}-{o["end"]:.2f}')
        w["start"], w["end"] = o["start"], o["end"]
    words.sort(key=lambda w: w["start"])
    for i, w in enumerate(words):
        w["i"] = i
    return fixed


def merge_fillers(words, path, min_word=0.1):
    """Add filler words from another transcript (Edits keeps them, WhisperX drops them).
    WhisperX often stretches a neighbouring word over the filler; that word is trimmed back
    to the filler's edge if at least `min_word` s of it is left, otherwise the filler is skipped."""
    other, _ = load_words(path)
    added = 0
    for f in other:
        if not is_filler(f["norm"]):
            continue
        hits = [w for w in words if min(f["end"], w["end"]) - max(f["start"], w["start"]) > 0.02]
        ok = True
        for w in hits:
            mid = (w["start"] + w["end"]) / 2
            if mid < (f["start"] + f["end"]) / 2:   # word before the filler: end it earlier
                ok &= f["start"] - w["start"] >= min_word
            else:                                     # word after: start it later
                ok &= w["end"] - f["end"] >= min_word
        if not ok:
            continue
        for w in hits:
            if (w["start"] + w["end"]) / 2 < (f["start"] + f["end"]) / 2:
                w["end"] = f["start"]
            else:
                w["start"] = f["end"]
        words.append(dict(f, src="fillers-from")); added += 1
    words.sort(key=lambda w: w["start"])
    for i, w in enumerate(words):
        w["i"] = i
    return added


def envelope(media, hop=0.02):
    """RMS level in dBFS per `hop` seconds of the mono mix."""
    import numpy as np, subprocess
    pcm = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(media), "-vn", "-ac", "1",
                          "-ar", "16000", "-f", "s16le", "-"], capture_output=True, check=True).stdout
    x = np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768.0
    n = int(16000 * hop)
    x = x[: len(x) // n * n].reshape(-1, n)
    db = 20 * np.log10(np.sqrt((x ** 2).mean(axis=1)) + 1e-9)
    return db, hop


def loud_runs(env, t0, t1, skip, thr, min_run):
    """Runs of sound above thr inside [t0, t1] lasting >= min_run s, ignoring `skip` spans."""
    db, hop = env
    runs, start = [], None
    for k in range(max(0, int(t0 / hop)), min(len(db), int(t1 / hop)) + 1):
        t = k * hop
        on = k < len(db) and t < t1 and db[k] > thr and not any(a <= t <= b for a, b in skip)
        if on and start is None:
            start = t
        elif not on and start is not None:
            if t - start >= min_run:
                runs.append((round(start, 3), round(t, 3)))
            start = None
    return runs


def refine_fillers(words, env, thr, reach=0.12):
    """Snap each removed filler's edges to the sound itself: transcripts are often 0.1-0.2 s
    off around fillers, which leaves an audible 'uh' tail at the cut. Edges move at most
    `reach` s, so a filler never swallows the word next to it."""
    db, hop = env
    moved = 0
    for w in words:
        if w.get("rm") != "filler":
            continue
        k0, k1 = int((w["start"] - reach) / hop), int((w["end"] + reach) / hop)
        loud = [k for k in range(max(0, k0), min(len(db), k1)) if db[k] > thr]
        if not loud:
            continue
        # contiguous run that overlaps the filler most
        runs, cur = [], [loud[0]]
        for k in loud[1:]:
            if k == cur[-1] + 1:
                cur.append(k)
            else:
                runs.append(cur); cur = [k]
        runs.append(cur)
        def ov(r):
            return min(w["end"], (r[-1] + 1) * hop) - max(w["start"], r[0] * hop)
        r = max(runs, key=ov)
        if ov(r) <= 0:
            continue
        s0, s1 = max(r[0] * hop, w["start"] - reach), min((r[-1] + 1) * hop, w["end"] + reach)
        if (s0, s1) != (w["start"], w["end"]):
            w["start"], w["end"] = min(w["start"], s0), max(w["end"], s1)
            moved += 1
    # keep neighbours out of the widened filler spans
    for f in words:
        if f.get("rm") != "filler":
            continue
        for w in words:
            if w.get("rm") or w is f:
                continue
            if w["start"] < f["end"] and w["end"] > f["start"]:
                if (w["start"] + w["end"]) / 2 < (f["start"] + f["end"]) / 2:
                    w["end"] = max(w["start"] + 0.05, f["start"])
                else:
                    w["start"] = min(w["end"] - 0.05, f["end"])
    return moved


def split_silences(segs, words, env, guard_thr, a):
    """Pauses come from loudness, not the transcript. Whisper's word timings run each word
    into the next, so a pause inside a sentence never shows as a gap. Every quiet run (level
    below the guard threshold) inside a kept segment that is longer than the allowed pause is
    cut down to it, like a gap between words: --max-pause, or --land-pause after . ! ?
    "Quiet" is stricter than the guard (--silence-db above the floor): a soft word ("it" at
    floor + 4-10 dB, Dec 5) must never count as silence. No blip merging: short peaks inside
    a quiet stretch are often a soft word, not a click."""
    db, hop = env
    thr = float(np.percentile(db, 10)) + a.silence_db
    out, n = [], 0
    for s_in, s_out, last_i in segs:
        runs, k0 = [], None
        for k in range(int(s_in / hop), min(len(db), int(s_out / hop)) + 1):
            quiet = k < len(db) and k * hop < s_out and db[k] <= thr
            if quiet and k0 is None:
                k0 = k
            elif not quiet and k0 is not None:
                runs.append((k0 * hop, k * hop)); k0 = None
        cur_in = s_in
        for r0, r1 in runs:
            if r0 <= cur_in + 0.05 or r1 >= s_out - 0.05:
                continue   # silence at a segment edge is already handled by lead/tail
            before = [w for w in words if not w.get("rm") and w["norm"] != "?"
                      and (w["start"] + w["end"]) / 2 < r0 + 0.05 and w["i"] <= last_i]
            allowed = a.land_pause if before and re.search(r"[.!?]$", before[-1]["text"].strip()) \
                else a.max_pause
            cut0 = r0 + max(a.tail, allowed - a.lead)
            cut1 = r1 - a.lead
            if cut1 - cut0 < a.min_cut:
                continue
            out.append([cur_in, cut0, before[-1]["i"] if before else last_i]); n += 1
            cur_in = cut1
        out.append([cur_in, s_out, last_i])
    # a piece between two silences is dropped only if it overlaps no kept word and holds no
    # sustained sound (a lone click); a word's midpoint can sit in the silence before it
    keep = []
    for sg in out:
        has_word = any(not w.get("rm") and min(w["end"], sg[1]) - max(w["start"], sg[0]) > 0.02
                       for w in words)
        if has_word or loud_runs(env, sg[0], sg[1], [], guard_thr, a.guard_run):
            keep.append(sg)
    return keep, n


def soft_fillers(words):
    """Real words often used as fillers ("basically", "you know"): listed, never cut."""
    out, norms = [], [w["norm"] for w in words]
    for i, w in enumerate(words):
        if w.get("rm"):
            continue
        for phrase in SOFT:
            p = phrase.split()
            if norms[i:i + len(p)] == p:
                out.append({"at": w["start"], "text": phrase,
                            "context": " ".join(x["text"].strip() for x in words[max(0, i - 4):i + len(p) + 4])})
    return out


def phrases(words, gap):
    """Split into phrases on sentence punctuation or a gap longer than `gap` s (fillers ignored)."""
    out, cur = [], []
    for w in words:
        if is_filler(w["norm"]):
            continue
        if cur and (w["start"] - cur[-1]["end"] > gap):
            out.append(cur); cur = []
        cur.append(w)
        if re.search(r"[.!?]$", w["text"]):
            out.append(cur); cur = []
    if cur:
        out.append(cur)
    return out


def find_retakes(phr, n, look):
    dropped = []
    for i, p in enumerate(phr):
        a = [w["norm"] for w in p]
        for j in range(i + 1, min(i + 1 + look, len(phr))):
            b = [w["norm"] for w in phr[j]]
            same_start = len(a) >= n and len(b) >= n and a[:n] == b[:n]
            prefix = 2 <= len(a) < len(b) and b[:len(a)] == a
            if same_start or prefix:
                dropped.append((i, j))
                break
    return dropped


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("transcript"); ap.add_argument("out_dir")
    ap.add_argument("--duration", type=float, help="source duration (clamps the last tail)")
    ap.add_argument("--max-pause", type=float, default=0.25)
    ap.add_argument("--land-pause", type=float, default=0.35)
    ap.add_argument("--lead", type=float, default=0.08)
    ap.add_argument("--tail", type=float, default=0.12)
    ap.add_argument("--retake-words", type=int, default=3)
    ap.add_argument("--retake-look", type=int, default=3)
    ap.add_argument("--phrase-gap", type=float, default=0.7)
    ap.add_argument("--min-cut", type=float, default=0.2,
                    help="skip pause-only cuts shorter than this (a jump cut for nothing)")
    ap.add_argument("--no-retakes", action="store_true")
    ap.add_argument("--fillers-from", help="second transcript (Edits): fillers are taken from it, "
                    "and words whose WhisperX alignment failed are re-timed from it")
    ap.add_argument("--audio", help="media to guard cuts against sustained sound")
    ap.add_argument("--guard-db", type=float, default=12,
                    help="sound counts as speech this many dB above the noise floor")
    ap.add_argument("--silence-db", type=float, default=8,
                    help="audio this many dB above the noise floor counts as silence for pause cuts")
    ap.add_argument("--pauses-from-transcript", action="store_true",
                    help="only cut gaps between transcript words, not quiet runs in the audio")
    ap.add_argument("--guard-run", type=float, default=0.2, help="min sustained sound (s)")
    a = ap.parse_args()

    words, src = load_words(a.transcript)
    retimed = fix_timing(words, a.fillers_from) if a.fillers_from else []
    n_merged = merge_fillers(words, a.fillers_from) if a.fillers_from else 0
    env, thr, guarded = None, None, []
    if a.audio:
        import numpy as np
        env = envelope(a.audio)
        floor = float(np.percentile(env[0], 10))
        thr = floor + a.guard_db
    for w in words:
        w["rm"] = "filler" if is_filler(w["norm"]) else None
    retakes = []
    if not a.no_retakes:
        phr = phrases(words, a.phrase_gap)
        for i, j in find_retakes(phr, a.retake_words, a.retake_look):
            for w in phr[i]:
                w["rm"] = "retake"
            retakes.append({"dropped": " ".join(w["text"] for w in phr[i]),
                            "kept": " ".join(w["text"] for w in phr[j]),
                            "in": phr[i][0]["start"], "out": phr[i][-1]["end"]})

    n_refined = refine_fillers(words, env, thr) if env is not None else 0

    # Guard: sound in a gap between kept words (outside removed words) becomes a kept
    # "[sound]" island, so a mistimed or untranscribed word is never cut.
    if env is not None:
        kept0 = [w for w in words if not w["rm"]]
        islands = []
        for w, nxt in zip(kept0, kept0[1:]):
            skip = [(b["start"] - 0.03, b["end"] + 0.03) for b in words
                    if b["rm"] and w["end"] <= b["start"] and b["end"] <= nxt["start"]]
            for r0, r1 in loud_runs(env, w["end"] + 0.06, nxt["start"] - 0.06, skip, thr, a.guard_run):
                islands.append({"text": "[sound]", "norm": "?", "start": r0, "end": r1, "rm": None})
                guarded.append({"at": r0, "sound": round(r1 - r0, 2),
                                "between": f'{w["text"]} … {nxt["text"]}'})
        words += islands
        words.sort(key=lambda w: w["start"])
    for i, w in enumerate(words):
        w["i"] = i
    removed = {w["i"]: w["rm"] for w in words if w["rm"]}

    kept = [w for w in words if not w["rm"]]
    if not kept:
        raise SystemExit("nothing left to keep")
    end_limit = a.duration if a.duration else kept[-1]["end"] + a.tail

    segs = []
    seg_in = max(0.0, kept[0]["start"] - a.lead)
    for k in range(len(kept)):
        w = kept[k]
        nxt = kept[k + 1] if k + 1 < len(kept) else None
        if nxt is None:
            segs.append([seg_in, min(end_limit, w["end"] + a.tail), w["i"]])
            break
        between = [words[i] for i in range(w["i"] + 1, nxt["i"])]
        gap = nxt["start"] - w["end"]
        lands = bool(re.search(r"[.!?]$", w["text"]))
        allowed = a.land_pause if lands else a.max_pause
        if not between and gap <= allowed:
            continue
        out = w["end"] + max(a.tail, (allowed - a.lead) if not between else a.tail)
        nin = nxt["start"] - a.lead
        if between:  # a frame of margin: splits snap to the nearest project frame
            out = min(out, between[0]["start"] - 0.035)
            nin = max(nin, between[-1]["end"] + 0.035)
        if not between and env is not None and not a.pauses_from_transcript:
            continue  # pauses come from the audio: split_silences cuts only quiet runs
        if not between and nin - out < a.min_cut:
            continue  # nothing worth cutting
        out = min(out, nin) if not between else out
        segs.append([seg_in, out, w["i"]])
        seg_in = nin

    n_split = 0
    if env is not None and not a.pauses_from_transcript:
        segs, n_split = split_silences(segs, words, env, thr, a)

    # attach text to segments
    # each kept word belongs to the piece it overlaps most (Whisper stretches a word back over
    # the pause before it, so its midpoint can sit in a cut silence while its sound is kept)
    def ov(w, s_in, s_out):
        return min(w["end"], s_out) - max(w["start"], s_in)
    home = {}
    for w in kept:
        best = max(range(len(segs)), key=lambda j: ov(w, segs[j][0], segs[j][1]))
        if ov(w, segs[best][0], segs[best][1]) > 0:
            home[w["i"]] = best
    keep = []
    for j, (s_in, s_out, _) in enumerate(segs):
        txt = " ".join(w["text"].strip() for w in kept if home.get(w["i"]) == j)
        keep.append({"in": round(s_in, 3), "out": round(s_out, 3), "text": txt})

    # kept words on the cut timeline (for captions and graphics timing)
    tl_words, off = [], 0.0
    for j, k in enumerate(keep):
        for w in kept:
            if home.get(w["i"]) == j and w["norm"] != "?":
                tl_words.append({"text": w["text"],
                                 "start": round(off + max(w["start"], k["in"]) - k["in"], 3),
                                 "end": round(off + min(w["end"], k["out"]) - k["in"], 3)})
        off += k["out"] - k["in"]

    cuts, t = [], 0.0
    for k in keep:
        if k["in"] - t > 0.001:
            cuts.append({"in": round(t, 3), "out": k["in"]})
        t = k["out"]
    if end_limit - t > 0.001:
        cuts.append({"in": round(t, 3), "out": round(end_limit, 3)})
    for c in cuts:
        inside = [words[i] for i in removed if c["in"] - 0.01 <= words[i]["start"] < c["out"]]
        reasons = sorted({removed[w["i"]] for w in inside})
        c["reason"] = "+".join(reasons) if reasons else "pause"
        c["text"] = " ".join(w["text"] for w in sorted(inside, key=lambda w: w["i"]))

    soft = soft_fillers(words)
    kept_dur = sum(k["out"] - k["in"] for k in keep)
    src_dur = a.duration or end_limit
    res = {"transcript": str(a.transcript), "transcript_source": src, "params": {
        k: getattr(a, k) for k in ("max_pause", "land_pause", "lead", "tail", "min_cut", "retake_words")},
           "source_duration": round(src_dur, 3), "cut_duration": round(kept_dur, 3),
           "keep": keep, "timeline_words": tl_words, "removed": cuts,
           "split_times": sorted({t for k in keep for t in (k["in"], k["out"])
                                  if 0 < t < src_dur - 0.001}), "retakes": retakes, "guarded": guarded,
           "fillers_merged": n_merged, "fillers_refined": n_refined, "retimed": retimed, "silences_cut": n_split,
           "soft_fillers": soft, "guard_threshold_db": None if thr is None else round(thr, 1)}
    out = Path(a.out_dir); out.mkdir(parents=True, exist_ok=True)
    (out / "cuts.json").write_text(json.dumps(res, indent=1) + "\n")

    n_f = sum(1 for v in removed.values() if v == "filler")
    md = [f"# Cut list", "",
          f"{src_dur:.1f} s → **{kept_dur:.1f} s** ({len(keep)} segments). "
          f"Removed: {n_f} fillers, {len(retakes)} retakes, pauses over {a.max_pause} s "
          f"({a.land_pause} s kept after a full stop).", ""]
    if retakes:
        md += ["## Retakes (earlier take dropped — check these)", ""]
        md += [f"- {r['in']:.2f}s  ~~{r['dropped']}~~ → kept: {r['kept']}" for r in retakes]
        md += [""]
    if retimed:
        md += ["## Re-timed from the second transcript (alignment failed)", ""]
        md += [f"- {r}" for r in retimed] + [""]
    if soft:
        md += ["## Possible fillers kept (real words; cut by hand only if they add nothing)", ""]
        md += [f"- {f['at']:.2f}s  **{f['text']}**: …{f['context']}…" for f in soft]
        md += [""]
    if guarded:
        md += ["## Kept as [sound]: not in the transcript (a missed or mistimed word? listen)", ""]
        md += [f"- {g['at']:.2f}s  {g['sound']:.2f}s of sound between “{g['between']}”" for g in guarded]
        md += [""]
    md += ["## Kept", "", "| # | in | out | text |", "| --- | --- | --- | --- |"]
    md += [f"| {i + 1} | {k['in']:.2f} | {k['out']:.2f} | {k['text']} |" for i, k in enumerate(keep)]
    (out / "cuts.md").write_text("\n".join(md) + "\n")
    print(json.dumps({"segments": len(keep), "source": round(src_dur, 2),
                      "cut": round(kept_dur, 2), "fillers": n_f, "retakes": len(retakes),
                      "guarded": len(guarded), "soft_fillers": len(soft),
                      "silences_cut": n_split, "fillers_merged": n_merged, "retimed": len(retimed)}))


if __name__ == "__main__":
    main()
