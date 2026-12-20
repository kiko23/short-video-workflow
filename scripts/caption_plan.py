#!/usr/bin/env python3
"""Plan caption splits so each caption is short (style: 1-3 words per line, max 2 lines).

Usage: python3 scripts/caption_plan.py CAPTIONS.json CUTS.json [--max-words 4] [--max-chars 22]

CAPTIONS.json: {"captions": [[id, start, end, text], ...]} from Edits `captions` (timeline s).
CUTS.json: cuts.json from plan_cuts.py; its timeline_words give accurate word times on the cut.
Prints, per caption, the split times (timeline s, between two words) in ascending order.
Apply with splitCaption {id, time}; after each split continue on the RIGHT-hand piece.
Breaks prefer punctuation; a 1-word tail is avoided by rebalancing.
"""
import argparse, json, re

ap = argparse.ArgumentParser()
ap.add_argument("captions"); ap.add_argument("cuts")
ap.add_argument("--max-words", type=int, default=4)
ap.add_argument("--max-chars", type=int, default=22)
a = ap.parse_args()
caps = json.load(open(a.captions))["captions"]
words = json.load(open(a.cuts))["timeline_words"]


def chunk(ws):
    out, cur = [], []
    for i, w in enumerate(ws):
        cur.append(w)
        chars = len(" ".join(x["text"] for x in cur))
        nxt = ws[i + 1] if i + 1 < len(ws) else None
        punct = re.search(r"[,.!?]$", w["text"])
        full = len(cur) >= a.max_words or (nxt and chars + 1 + len(nxt["text"]) > a.max_chars)
        if nxt and (full or (punct and len(cur) >= 2)):
            out.append(cur); cur = []
    if cur:
        out.append(cur)
    # avoid a lone last word: borrow one from the previous chunk
    if len(out) >= 2 and len(out[-1]) == 1 and len(out[-2]) >= 3:
        out[-1].insert(0, out[-2].pop())
    return out


plan, n_split = [], 0
for cid, s, e, text in caps:
    ws = [w for w in words if s <= (w["start"] + w["end"]) / 2 < e]
    if len(ws) <= 1:
        continue
    ch = chunk(ws)
    times = []
    for left, right in zip(ch, ch[1:]):
        t = (left[-1]["end"] + right[0]["start"]) / 2
        times.append(round(min(max(t, s + 0.05), e - 0.05), 3))
    if times:
        plan.append({"id": cid, "text": text, "times": times,
                     "chunks": [" ".join(w["text"] for w in c) for c in ch]})
        n_split += len(times)
print(json.dumps({"splits": n_split, "captions_after": len(caps) + n_split, "plan": plan}, indent=1))
