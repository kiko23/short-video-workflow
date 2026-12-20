#!/usr/bin/env python3
"""Music bed shortlist: the user picks, this script keeps the bookkeeping.

Tracks live in the shared asset catalog (assets/catalog.json, kind "music"), so a bed picked
for one video is offered for every video in every project. Per video, files go in V/music/:
  catalog.json   Edits library results the agent saved: [{id, title, artist, dur, license,
                 highlights, why}] (from listMusicTracks)
  sheet.json     options A..E (+ the pick)
  sheet.md       the same, for the user

Commands
  sheet V [--n 5]                library beds first (★ used in this project, ◇ other projects),
                                 then Edits results. YouTube videos get local files only.
  pick  V A [--start S] [--trim -3]   option, where in the track to start (default: its first
                                 highlight), level trim in dB vs the project default
  log   V [--gain G]             after approval: record the bed (and its final gain) in the
                                 shared catalog

Platform: Edits library tracks tagged RF (royalty-free; listMusicTracks license.type
"royaltyFree") are free to use anywhere, YouTube included. Every other Edits track is licensed
music and works in Instagram only. Local files are free everywhere.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assets as A  # noqa: E402

LETTERS = "ABCDE"


def load(p, d=None):
    p = Path(p)
    return json.loads(p.read_text()) if p.exists() else d


def save(p, o):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    Path(p).write_text(json.dumps(o, indent=1, ensure_ascii=False) + "\n")


def ctx(v):
    v = Path(v).resolve()
    run = load(v / "run.json", {})
    return v, run.get("project", v.parent.parent.name), run.get("platform", "instagram"), run


def is_rf(t):
    """Edits track is royalty-free (the RF tag): license may be saved as a dict or a string."""
    lic = t.get("license")
    typ = lic.get("type") if isinstance(lic, dict) else lic
    return str(typ or "").lower().replace("-", "").replace("_", "").replace(" ", "") in ("royaltyfree", "rf")


def cmd_sheet(a):
    v, project, platform, run = ctx(a.video)
    cut = run.get("rough_cut", {}).get("cut_duration")
    opts = []
    for x, _ in A.find(A.load(), kind="music", project=project, platform=platform):
        here = A.uses_in(x, project)
        opts.append({"id": x["id"], "name": x["name"], "dur": x.get("dur"), "tags": x.get("tags", []),
                     "from": "library" if here else ("project" if x.get("origin", {}).get("project") == project else "other"),
                     "platform": x["licence"].get("platform", "any"), "highlights": x.get("highlights", [])})
    for t in load(v / "music" / "catalog.json", []):
        rf = is_rf(t)
        if platform == "youtube" and not rf:
            continue                  # licensed Edits music is Instagram-only
        mid = f"edits-music:{t['id']}"
        if all(o["id"] != mid for o in opts):
                opts.append({"id": mid, "name": f"{t['title']} — {t.get('artist', '')}".strip(" —") + (" [RF]" if rf else ""),
                             "dur": round(t.get("dur", 0), 1), "tags": ["royalty-free" if rf else "licensed"],
                             "from": "edits", "platform": "any" if rf else "instagram-only",
                             "highlights": sorted(t.get("highlights", [])), "why": t.get("why", "")})
    opts = opts[:a.n]
    old = load(v / "music" / "sheet.json", {})
    sheet = {"cut_duration": cut, "platform": platform, "options": opts}
    if old.get("pick") and any(o["id"] == old["pick"]["id"] for o in opts):
        sheet["pick"] = old["pick"]
    save(v / "music" / "sheet.json", sheet)
    mark = {"library": " ★", "other": " ◇"}
    L = ["# Music bed", "",
         f"Cut is {cut} s. Pick one, e.g. `B`, `B start 18.5`, `B -3` (3 dB quieter), or `none`.",
         "Say \"play B\" to hear it on the Mac first.", "",
         "| | Track | Length | Starts at | Why |", "|---|---|---|---|---|"]
    for i, o in enumerate(opts):
        hl = o["highlights"][0] if o["highlights"] else 0
        short = " (shorter than the cut)" if cut and o.get("dur") and o["dur"] - hl < cut else ""
        L.append(f"| {LETTERS[i]} | {o['name']}{mark.get(o['from'], '')} | {o.get('dur')} s{short} | "
                 f"{hl} s | {o.get('why') or ', '.join(t for t in o['tags'] if t)} |")
    L += ["", "★ = used in this project before. ◇ = picked in another project (shared library).",
          "[RF] = royalty-free, usable anywhere. Other Edits tracks are licensed: Instagram only."
          if platform != "youtube" else "YouTube video: local files and RF Edits tracks only.", ""]
    (v / "music" / "sheet.md").write_text("\n".join(L))
    print(f"{len(opts)} options -> {v / 'music' / 'sheet.md'}")


def cmd_pick(a):
    v, project, _, _ = ctx(a.video)
    sheet = load(v / "music" / "sheet.json")
    if a.option.lower() == "none":
        sheet["pick"] = None
    else:
        o = sheet["options"][LETTERS.index(a.option.upper())]
        start = a.start if a.start is not None else (o["highlights"][0] if o["highlights"] else 0)
        sheet["pick"] = {"id": o["id"], "name": o["name"], "start": start, "trim_db": a.trim}
        x = A.get(A.load(), o["id"])
        g = A.gain_for(x, project) if x else None
        if g:
            sheet["pick"]["gain"] = round(g * 10 ** (a.trim / 20), 3)
    save(v / "music" / "sheet.json", sheet)
    print(json.dumps(sheet["pick"], ensure_ascii=False))


def cmd_log(a):
    v, project, _, run = ctx(a.video)
    sheet = load(v / "music" / "sheet.json")
    p = sheet.get("pick")
    if not p:
        print("no bed picked; nothing to log")
        return
    cat = A.load()
    if not A.get(cat, p["id"]):
        o = next(o for o in sheet["options"] if o["id"] == p["id"])
        e = A.new_entry(p["id"], "music", o["name"], source="edits-catalog", project=project,
                        video=v.name, platform=o["platform"], dur=o.get("dur"), tags=o["tags"])
        e["highlights"] = o["highlights"]
        A.put(cat, e)
    A.record_use(cat, p["id"], project, v.name, run.get("video_type"), "bed", 1,
                 a.gain if a.gain is not None else p.get("gain"))
    A.save(cat)
    print(f"logged {p['id']} for {project}/{v.name}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("sheet"); p.add_argument("video"); p.add_argument("--n", type=int, default=5)
    p = sp.add_parser("pick"); p.add_argument("video"); p.add_argument("option")
    p.add_argument("--start", type=float); p.add_argument("--trim", type=float, default=0)
    p = sp.add_parser("log"); p.add_argument("video"); p.add_argument("--gain", type=float)
    a = ap.parse_args()
    globals()["cmd_" + a.cmd](a)


if __name__ == "__main__":
    main()
