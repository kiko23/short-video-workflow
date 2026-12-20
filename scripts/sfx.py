"""SFX cue sheets: the user picks, this script keeps the bookkeeping.

Sounds live in the shared asset catalog (assets/catalog.json via scripts/assets.py), so a
sound picked in one project is offered in every other. Ranking: used in this project first
(★), then the project's own unused sounds, then other projects' sounds (marked ◇).
Per video, everything lives in V/sfx/:
  moments.json   moments that may get a sound (graphic events + meme moments)
  catalog.json   Edits catalog search results per role, saved by the agent
  cuesheet.json  numbered cues with options A/B/C (and later the user's picks)
  cuesheet.md    the same, for the user to read and pick from

Commands
  moments  V                 graphic events from graphics/graphics.json -> moments.json
                             (meme moments are added by the agent, see the sfx skill)
  sheet    V                 moments + library + catalog -> cuesheet.json / cuesheet.md
  pick     V "1A 2B 3- 4C"   record picks ("-" = no sound; "4C-3" = option C, 3 dB quieter)
  placed   V                 print the placement list for the picked cues (Edits calls)
  log      V [--gain ID=G]   after approval: add picked sounds to the library, count uses,
                             remember the gain each sound ended at
  add      P FILE --roles r1,r2 [--name N] [--tags t]   register a local sound file
                             (copied into assets/sfx/, shared by every project)

Roles (what a moment is):
  graphic: block-in, block-out, card-in, list-item, emphasis
  meme:    punchline, awkward, surprise, fail, win, sarcasm, reveal, thinking
"""
import argparse
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assets as A  # noqa: E402

D_SPLIT = 0.6
CARD_SKIP = 0.9
GRAPHIC_ROLES = ["block-in", "block-out", "card-in", "list-item", "emphasis"]
MEME_ROLES = ["punchline", "awkward", "surprise", "fail", "win", "sarcasm", "reveal", "thinking"]
# dB under the voice at the sound's loudest moment (style.md can override per project)
DEFAULT_UNDER_DB = {"graphic": 11, "meme": 5}
LETTERS = "ABCDE"


def load(p, default=None):
    p = Path(p)
    return json.loads(p.read_text()) if p.exists() else default


def save(p, obj):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    Path(p).write_text(json.dumps(obj, indent=1, ensure_ascii=False) + "\n")


def project_of(v):
    v = Path(v).resolve()
    return v.parent.parent  # projects/<p>/videos/<v>


def platform_of(v):
    return load(Path(v) / "run.json", {}).get("platform", "instagram")


def kind_of(role):
    return "graphic" if role in GRAPHIC_ROLES else "meme"


# ---------------------------------------------------------------- moments
def cmd_moments(a):
    v = Path(a.video)
    g = load(v / "graphics" / "graphics.json")
    moments = []
    if g:
        for b in g["blocks"]:
            if b.get("enter", True):
                moments.append({"role": "block-in", "at": b["start"], "what": f"{b['id']} moves to split"})
            for c in b["cards"]:
                if c["start"] - b["start"] > CARD_SKIP:
                    moments.append({"role": "card-in", "at": c["start"],
                                    "what": f"card: {c.get('kicker', c['type'])}"})
                for it in c.get("items", []):
                    moments.append({"role": "list-item", "at": it["at"], "what": f"chip: {it['text']}"})
            moments.append({"role": "block-out", "at": round(b["end"] - D_SPLIT, 3),
                            "what": f"{b['id']} back to full frame"})
    old = load(v / "sfx" / "moments.json", {"moments": []})
    memes = [m for m in old["moments"] if kind_of(m["role"]) == "meme"]  # keep the agent's
    allm = sorted(moments + memes, key=lambda m: m["at"])
    save(v / "sfx" / "moments.json", {"moments": allm})
    print(f"{len(moments)} graphic moments, {len(memes)} meme moments kept -> {v/'sfx'/'moments.json'}")


# ---------------------------------------------------------------- sheet
def options_for(role, cat, catalog, project, platform, n=3, prefer=()):
    """Shared-library sounds for the role first (this project's most used first), then
    Edits catalog results. Edits sounds are Instagram-only and dropped for YouTube.
    `prefer` (sound ids the agent chose for this moment's meaning) go first."""
    opts = []
    lib = {s["id"]: s for s in cat["assets"]}
    found = [lib[i] for i in prefer if i in lib]
    found += [s for s, _ in A.find(cat, kind="sfx", role=role, project=project, platform=platform)
              if s["id"] not in prefer]
    for s in found:
        here = A.uses_in(s, project)
        opts.append({"sound": s["id"], "name": s["name"], "source": s["source"], "dur": s.get("dur"),
                     "from": "library" if here else ("project" if s.get("origin", {}).get("project") == project else "other"),
                     "origin": s.get("origin", {}).get("project")})
    if platform == "youtube":
        return opts[:n]
    for c in catalog.get(role, []):
        sid = f"edits:{c['id']}"
        if all(o["sound"] != sid for o in opts):
            opts.append({"sound": sid, "name": c["title"], "source": "edits",
                         "dur": round(c.get("durationSeconds", 0), 2), "from": "catalog"})
    return opts[:n]


def cmd_sheet(a):
    v = Path(a.video)
    cat, project, platform = A.load(), project_of(v).name, platform_of(v)
    catalog = load(v / "sfx" / "catalog.json", {})
    moments = load(v / "sfx" / "moments.json")["moments"]
    old = {c["n"]: c for c in load(v / "sfx" / "cuesheet.json", {"cues": []})["cues"]}
    cues, n = [], 0
    # graphic moments of one role are ONE choice (same sound on every chip: consistency)
    groups = {}
    for m in moments:
        if kind_of(m["role"]) == "graphic":
            groups.setdefault(m["role"], []).append(m)
    for role in GRAPHIC_ROLES:
        if role in groups:
            n += 1
            ms = groups[role]
            cues.append({"n": n, "role": role, "kind": "graphic", "at": [m["at"] for m in ms],
                         "what": f"{len(ms)}× " + "; ".join(m["what"] for m in ms[:4]) + (" …" if len(ms) > 4 else ""),
                         "options": options_for(role, cat, catalog, project, platform)})
    for m in moments:
        if kind_of(m["role"]) == "meme":
            n += 1
            cues.append({"n": n, "role": m["role"], "kind": "meme", "at": [m["at"]],
                         "what": m["what"], "line": m.get("line", ""),
                         "options": options_for(m["role"], cat, catalog, project, platform,
                                                prefer=m.get("prefer", ()))})
    for c in cues:  # keep earlier picks if the sheet is rebuilt
        if c["n"] in old and "pick" in old[c["n"]]:
            c["pick"], c["trim_db"] = old[c["n"]]["pick"], old[c["n"]].get("trim_db", 0)
    save(v / "sfx" / "cuesheet.json", {"cues": cues})
    write_md(v, cues)
    print(f"{len(cues)} cues -> {v/'sfx'/'cuesheet.md'}")


def fmt_t(ts):
    s = ", ".join(f"{t:.1f}" for t in ts[:6])
    return s + (" …" if len(ts) > 6 else "")


def write_md(v, cues):
    L = ["# Sound cue sheet", "",
         "Pick one option per cue, e.g. `1A 2B 3- 4C`. `-` = no sound; `4C-3` = option C, 3 dB quieter.",
         "Say \"play 4B\" to hear an option on the Mac's speakers first.", ""]
    for kind, title in (("graphic", "Graphic moments (one sound for every moment of that kind)"),
                        ("meme", "Meme moments (each one is optional)")):
        rows = [c for c in cues if c["kind"] == kind]
        if not rows:
            continue
        L += [f"## {title}", "", "| # | Moment | Time (s) | A | B | C |", "|---|---|---|---|---|---|"]
        for c in rows:
            what = c["what"] + (f" — “{c['line']}”" if c.get("line") else "")
            mark = {"library": " ★", "other": " ◇"}
            opts = [f"{o['name']}{mark.get(o['from'], '')}" + (f" ({o['dur']}s)" if o.get("dur") else "")
                    for o in c["options"]] + ["—"] * 3
            L.append(f"| {c['n']} | **{c['role']}**: {what} | {fmt_t(c['at'])} | {opts[0]} | {opts[1]} | {opts[2]} |")
        L.append("")
    L += ["★ = used in this project before. ◇ = from another project's videos (shared library).", ""]
    (Path(v) / "sfx" / "cuesheet.md").write_text("\n".join(L))


# ---------------------------------------------------------------- pick
def cmd_pick(a):
    v = Path(a.video)
    sheet = load(v / "sfx" / "cuesheet.json")
    by_n = {c["n"]: c for c in sheet["cues"]}
    for tok in a.picks.split():
        m = re.fullmatch(r"(\d+)([A-Ea-e]|-)(?:([+-]\d+(?:\.\d+)?))?", tok)
        if not m:
            sys.exit(f"bad pick: {tok}")
        n, opt, trim = int(m[1]), m[2].upper(), float(m[3] or 0)
        c = by_n[n]
        if opt == "-":
            c["pick"] = None
        else:
            i = LETTERS.index(opt)
            if i >= len(c["options"]):
                sys.exit(f"cue {n} has no option {opt}")
            c["pick"] = c["options"][i]["sound"]
        c["trim_db"] = trim
    save(v / "sfx" / "cuesheet.json", sheet)
    open_ = [c["n"] for c in sheet["cues"] if "pick" not in c]
    print("picked." + (f" still open: {open_}" if open_ else " all cues decided."))


# ---------------------------------------------------------------- placement list
def cmd_placed(a):
    v = Path(a.video)
    cat, project = A.load(), project_of(v).name
    lib = {s["id"]: s for s in cat["assets"]}
    sheet = load(v / "sfx" / "cuesheet.json")
    out = []
    for c in sheet["cues"]:
        if not c.get("pick"):
            continue
        s = lib.get(c["pick"], {})
        g0 = A.gain_for(s, project) if s else None
        f = (s.get("files") or [None])[0]
        under = DEFAULT_UNDER_DB[c["kind"]] - c.get("trim_db", 0)
        for t in c["at"]:
            out.append({"at": t, "cue": c["n"], "role": c["role"], "sound": c["pick"],
                        "file": str(A.ROOT / f) if f else None, "edits_id": c["pick"][6:] if c["pick"].startswith("edits:") else None,
                        "gain": round(g0 * 10 ** (c.get("trim_db", 0) / 20), 3) if g0 else None,
                        "under_db": under})
    out.sort(key=lambda x: x["at"])
    save(v / "sfx" / "placement.json", {"cues": out})
    for x in out:
        how = f"seek {x['at']} → addSoundEffect {x['edits_id']}" if x["edits_id"] else f"addMedia {x['file']} → move {x['at']}"
        g = f"gain {x['gain']}" if x["gain"] else f"gain: measure, {x['under_db']} dB under voice"
        print(f"{x['at']:7.2f}  #{x['cue']} {x['role']:10} {how}  ({g})")


# ---------------------------------------------------------------- library
def cmd_log(a):
    v = Path(a.video)
    cat, project = A.load(), project_of(v).name
    sheet = load(v / "sfx" / "cuesheet.json")
    gains = dict((k, float(g)) for k, g in (x.rsplit("=", 1) for x in a.gain or []))
    vtype = load(v / "run.json", {}).get("video_type", "unknown")
    for c in sheet["cues"]:
        sid = c.get("pick")
        if not sid:
            continue
        opt = next(o for o in c["options"] if o["sound"] == sid)
        if not A.get(cat, sid):   # first use of an Edits catalog sound
            A.put(cat, A.new_entry(sid, "sfx", opt["name"], source="edits-catalog", project=project,
                                   video=v.name, platform="instagram-only", dur=opt.get("dur")))
        g = gains.get(sid, A.gain_for(A.get(cat, sid), project))
        A.record_use(cat, sid, project, v.name, vtype, c["role"], len(c["at"]), g)
    A.save(cat)
    print(f"logged picks of {v.name} -> {A.CATALOG.relative_to(A.ROOT)}")


def cmd_add(a):
    cat = A.load()
    f = Path(a.file)
    sid = f"file:{A.slug(f.stem)}"
    rel = A.link_in(f, A.ASSETS / "sfx" / f.name)
    old = A.get(cat, sid)
    e = A.new_entry(sid, "sfx", a.name or f.stem, [rel], source="user", project=Path(a.project).name,
                    roles=a.roles, tags=a.tags, gain=a.gain)
    if old:
        e["used"] = old.get("used", [])
    A.put(cat, e)
    A.save(cat)
    print(f"added {sid} -> {rel}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    for name in ("moments", "sheet", "placed", "log"):
        p = sp.add_parser(name)
        p.add_argument("video")
        if name == "log":
            p.add_argument("--gain", action="append", help="SOUND_ID=GAIN as set in Edits (repeatable)")
    p = sp.add_parser("pick")
    p.add_argument("video")
    p.add_argument("picks")
    p = sp.add_parser("add")
    p.add_argument("project")
    p.add_argument("file")
    p.add_argument("--roles", required=True)
    p.add_argument("--name")
    p.add_argument("--tags")
    p.add_argument("--gain", type=float)
    a = ap.parse_args()
    globals()[f"cmd_{a.cmd}"](a)


if __name__ == "__main__":
    main()
