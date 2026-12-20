#!/usr/bin/env python3
"""Check an Edits timeline against cuts.json.

Usage: python3 scripts/check_cut.py CUTS.json CLIPS.json [--fps 30]

CLIPS.json is the `clips` answer from Edits (saved as-is, or just its "clips" list).
Passes when the clip count matches, clips are back to back, and every clip's source
in/out is within one project frame of the planned keep range. Exit code 1 on failure.
"""
import argparse, json, sys

ap = argparse.ArgumentParser()
ap.add_argument("cuts"); ap.add_argument("clips"); ap.add_argument("--fps", type=float, default=30)
a = ap.parse_args()
keep = json.load(open(a.cuts))["keep"]
c = json.load(open(a.clips))
clips = sorted(c["clips"] if isinstance(c, dict) else c, key=lambda x: x["startTime"])
tol = 1.0 / a.fps + 1e-3
bad = []
if len(clips) != len(keep):
    bad.append(f"clip count {len(clips)} != planned {len(keep)}")
for i, (k, cl) in enumerate(zip(keep, clips)):
    di, do = cl["sourceInPoint"] - k["in"], cl["sourceOutPoint"] - k["out"]
    if abs(di) > tol or abs(do) > tol:
        bad.append(f"#{i + 1} source {cl['sourceInPoint']:.3f}-{cl['sourceOutPoint']:.3f} "
                   f"vs plan {k['in']:.3f}-{k['out']:.3f}")
    if i and abs(cl["startTime"] - clips[i - 1]["endTime"]) > tol:
        bad.append(f"#{i + 1} gap/overlap at {cl['startTime']:.3f}")
total = clips[-1]["endTime"] - clips[0]["startTime"] if clips else 0
planned = sum(k["out"] - k["in"] for k in keep)
if abs(total - planned) > tol * len(keep):
    bad.append(f"timeline {total:.3f}s vs planned {planned:.3f}s")
print(json.dumps({"clips": len(clips), "timeline": round(total, 3), "planned": round(planned, 3),
                  "pass": not bad, "problems": bad}, indent=1))
sys.exit(1 if bad else 0)
