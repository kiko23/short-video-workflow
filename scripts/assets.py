#!/usr/bin/env python3
"""Shared asset library: everything made for one video can be found and reused in any other.

One catalog for every project: assets/catalog.json (tracked in git). Media files live under
assets/<kind>/ (gitignored, hard-linked in, so promoting a file costs no disk). Each entry
records what it is, where it came from, how to make it again, what it may be used for
(licence/platform), which project's design system it is bound to (if any) and every use.

Kinds: sfx, music, graphic, broll, image, video, lut, font, other.
  broll has a category: own, stock, movie, tv, meme, reaction, generated, graphic, screen, other
  (files in assets/broll/<category>/; managed by scripts/broll.py).
  style-neutral   (style = null): sfx, music, footage, images. Usable as-is anywhere.
  style-bound     (style = <project>): graphics rendered from a project's design system.
                  Another project never uses the render; it re-renders the stored *spec*
                  with its own style (a restyle). Same project + same style hash = reuse the
                  render as-is.
  raw visual      (needs_adapt = true): downloaded visual packs (motion backgrounds,
                  overlays, textures, LUTs, stock images). Never placed as-is: each project
                  adapts it to its own design system first (recolour/grade to its tokens,
                  crop, speed, opacity), and the adapted file is added as a new asset with
                  --style <project> --derived-from <raw id>. find marks these "adapt".
Ids: file:<slug> (local sound), edits:<id> (Edits SFX catalog), edits-music:<id>,
     music:<slug>, graphic:<slug>, image:<slug>, video:<slug>, lut:<slug>.

Commands
  add FILE --kind K [--id ID] --name N [--roles a,b] [--tags a,b] [--project P --video V]
           [--source synth|generated|download|user|render] [--made-by "tool/prompt"]
           [--platform any|instagram-only] [--credit "..."] [--style P] [--gain G] [--dur S]
           [--needs-adapt] [--derived-from RAW_ID]
  ref ID --kind K --name N ...          catalog-only item (Edits library sound/track), no file
  find [--kind K] [--category C] [--q "words"] [--role R] [--tag T] [--project P]
       [--platform youtube|instagram] [--json]
                                        ranked: used in this project first, then unused, then
                                        other projects' (style-bound ones marked "restyle")
  use ID --project P --video V [--type T] [--role R] [--n N] [--gain G]
  show ID
  graphic-add VIDEO_DIR BLOCK --name N [--tags a,b] [--render FILE]
                                        store a graphic block's spec (times relative to the
                                        block) + its render, bound to that project's style
  graphic-place ID VIDEO_DIR --at T     put a stored block into another video's graphics.json
                                        at cut time T; renders with *that* video's project
                                        style (a restyle if the project differs)
  gc [--drop-renders]                   report missing files and sizes; optionally delete
                                        graphic renders (they can be re-rendered from spec)
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
CATALOG = ASSETS / "catalog.json"
KIND_DIR = {"sfx": "sfx", "music": "music", "graphic": "graphics", "broll": "broll", "image": "images",
            "video": "video", "lut": "luts", "font": "fonts", "other": "other"}
STYLE_NEUTRAL = {"sfx", "music", "broll", "image", "video", "lut", "font", "other"}
BROLL_CATEGORIES = ["own", "stock", "movie", "tv", "meme", "reaction", "generated", "graphic", "screen", "other"]


# ---------------------------------------------------------------- catalog io
def load():
    if CATALOG.exists():
        return json.loads(CATALOG.read_text())
    return {"version": 1, "assets": []}


def save(cat):
    cat["assets"].sort(key=lambda a: (a["kind"], a["id"]))
    CATALOG.write_text(json.dumps(cat, indent=1, ensure_ascii=False) + "\n")


def get(cat, aid):
    return next((a for a in cat["assets"] if a["id"] == aid), None)


def put(cat, entry):
    cat["assets"] = [a for a in cat["assets"] if a["id"] != entry["id"]] + [entry]
    return entry


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:48] or "asset"


def link_in(src, dst):
    """Hard-link src to dst (copy if across volumes). Returns repo-relative dst."""
    src, dst = Path(src).resolve(), Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists() and dst.resolve() != src:
        dst.unlink()
    if not dst.exists():
        try:
            os.link(src, dst)
        except OSError:
            shutil.copy2(src, dst)
    return str(dst.relative_to(ROOT))


def style_hash(project):
    st = ROOT / "projects" / project / "style"
    h = hashlib.sha1()
    for f in ("tokens.css", "components.css"):
        p = st / f
        if p.exists():
            h.update(p.read_bytes())
    return h.hexdigest()[:8]


def today():
    return dt.date.today().isoformat()


# ---------------------------------------------------------------- queries (importable)
def uses_in(a, project):
    return sum(u.get("n", 1) for u in a.get("used", []) if u.get("project") == project)


def gain_for(a, project):
    """Last gain this project set; else the asset's default gain."""
    for u in reversed(a.get("used", [])):
        if u.get("project") == project and u.get("gain") is not None:
            return u["gain"]
    return a.get("gain")


def platform_ok(a, platform):
    p = a.get("licence", {}).get("platform", "any")
    return platform in (None, "instagram") or p == "any"


def matches(a, q):
    """All words of q appear in the name, description, tags, subjects or mood."""
    hay = " ".join([a.get("name", ""), a.get("desc", ""), a.get("mood", ""),
                    " ".join(a.get("tags", [])), " ".join(a.get("subjects", []))]).lower()
    return all(w in hay for w in q.lower().split())


def find(cat, kind=None, role=None, tag=None, project=None, platform=None, category=None, q=None):
    """Ranked candidates. Each result: (asset, reuse) with reuse in as-is | restyle."""
    out = []
    for a in cat["assets"]:
        if category and a.get("category") != category:
            continue
        if q and not matches(a, q):
            continue
        if kind and a["kind"] != kind:
            continue
        if role and role not in a.get("roles", []):
            continue
        if tag and tag not in a.get("tags", []):
            continue
        if not platform_ok(a, platform):
            continue
        bound = a.get("style")
        if a.get("needs_adapt"):
            reuse = "adapt"               # raw download: adapt to this project's design system first
        elif bound and project and bound != project:
            reuse = "restyle"
        elif bound and project and a.get("style_hash") != style_hash(project):
            reuse = "re-render"           # same project, its style changed since
        else:
            reuse = "as-is"
        here = uses_in(a, project) if project else 0
        other = sum(u.get("n", 1) for u in a.get("used", [])) - here
        home = (a.get("origin", {}).get("project") in (None, project)) or here > 0
        rank = (0 if here else (1 if home else 2), -here, -other, a["id"])
        out.append((rank, a, reuse))
    out.sort(key=lambda r: r[0])
    return [(a, reuse) for _, a, reuse in out]


def record_use(cat, aid, project, video, vtype=None, role=None, n=1, gain=None):
    a = get(cat, aid)
    if not a:
        sys.exit(f"unknown asset {aid}")
    a["used"] = [u for u in a.get("used", [])
                 if not (u.get("video") == video and u.get("project") == project and u.get("role") == role)]
    u = {"project": project, "video": video, "type": vtype or "unknown", "role": role, "n": n}
    if gain is not None:
        u["gain"] = gain
    a["used"].append(u)
    if role and role not in a.setdefault("roles", []):
        a["roles"].append(role)
    return a


def lst(v):
    return [x for x in v.split(",") if x] if isinstance(v, str) else list(v or [])


def new_entry(aid, kind, name, files=(), **kw):
    e = {"id": aid, "kind": kind, "name": name, "files": list(files),
         "source": kw.get("source") or "user",
         "origin": {k: v for k, v in (("project", kw.get("project")), ("video", kw.get("video")),
                                      ("date", today())) if v},
         "style": kw.get("style") if kind not in STYLE_NEUTRAL else None,
         "roles": lst(kw.get("roles")), "tags": lst(kw.get("tags")),
         "licence": {"platform": kw.get("platform") or "any"},
         "used": []}
    if kw.get("credit"):
        e["licence"]["credit"] = kw["credit"]
    if kw.get("made_by"):
        e["made_by"] = kw["made_by"]
    if kw.get("needs_adapt"):
        e["needs_adapt"] = True
    for k in ("gain", "dur", "derived_from", "spec", "style_hash"):
        if kw.get(k) is not None:
            e[k] = kw[k]
    return e


# ---------------------------------------------------------------- commands
def cmd_add(a):
    cat = load()
    f = Path(a.file)
    aid = a.id or f"{'file' if a.kind == 'sfx' else a.kind}:{slug(f.stem)}"
    old = get(cat, aid)
    dst = ASSETS / KIND_DIR[a.kind] / f.name
    rel = link_in(f, dst)
    e = new_entry(aid, a.kind, a.name or f.stem, [rel], source=a.source, project=a.project,
                  video=a.video, style=a.style, roles=a.roles, tags=a.tags, platform=a.platform,
                  credit=a.credit, made_by=a.made_by, gain=a.gain, dur=a.dur,
                  needs_adapt=a.needs_adapt, derived_from=a.derived_from)
    if old:                       # re-adding keeps history
        e["used"] = old.get("used", [])
        e["origin"] = old.get("origin", e["origin"])
    put(cat, e)
    save(cat)
    print(f"{aid} -> {rel}")


def cmd_ref(a):
    cat = load()
    old = get(cat, a.id)
    e = new_entry(a.id, a.kind, a.name, [], source=a.source or "edits-catalog", project=a.project,
                  video=a.video, roles=a.roles, tags=a.tags, platform=a.platform or "instagram-only",
                  credit=a.credit, gain=a.gain, dur=a.dur)
    if old:
        e["used"], e["origin"] = old.get("used", []), old.get("origin", e["origin"])
    put(cat, e)
    save(cat)
    print(a.id)


def cmd_find(a):
    res = find(load(), a.kind, a.role, a.tag, a.project, a.platform, a.category, a.q)
    if a.json:
        print(json.dumps([{**x, "reuse": r} for x, r in res], indent=1, ensure_ascii=False))
        return
    for x, r in res:
        here = uses_in(x, a.project) if a.project else 0
        frm = x.get("origin", {}).get("project", "-")
        print(f"{x['id']:34} {x.get('category', x['kind']):8} {r:9} used here {here:<3} from {frm:16} {x['name']}"
              + (f"  [{x['licence']['platform']}]" if x["licence"].get("platform") != "any" else ""))


def cmd_use(a):
    cat = load()
    record_use(cat, a.id, a.project, a.video, a.type, a.role, a.n, a.gain)
    save(cat)
    print(f"{a.id}: used in {a.project}/{a.video}")


def cmd_show(a):
    x = get(load(), a.id)
    print(json.dumps(x, indent=1, ensure_ascii=False) if x else f"unknown {a.id}")


def cmd_graphic_add(a):
    v = Path(a.video_dir).resolve()
    plan = json.loads((v / "graphics" / "graphics.json").read_text())
    b = next(b for b in plan["blocks"] if b["id"] == a.block)
    t0 = b["start"]

    def rel(c):
        c = {**c, "start": round(c["start"] - t0, 3), "end": round(c["end"] - t0, 3)}
        if "items" in c:
            c["items"] = [{**it, "at": round(it["at"] - t0, 3)} for it in c["items"]]
        return c
    spec = {"layout": plan.get("layout", "split"), "duration": round(b["end"] - t0, 3),
            "enter": b.get("enter", True), "cards": [rel(c) for c in b["cards"]],
            "builder": "scripts/build_graphics.py"}
    project = plan["project"]
    aid = f"graphic:{slug(a.name)}"
    d = ASSETS / "graphics" / slug(a.name)
    d.mkdir(parents=True, exist_ok=True)
    (d / "spec.json").write_text(json.dumps(spec, indent=1, ensure_ascii=False) + "\n")
    sh = style_hash(project)
    files = [str((d / "spec.json").relative_to(ROOT))]
    if a.render:
        files.append(link_in(a.render, d / f"{project}-{sh}{Path(a.render).suffix}"))
    cat = load()
    old = get(cat, aid)
    e = new_entry(aid, "graphic", a.name, files, source="render", project=project, video=v.name,
                  style=project, tags=a.tags, roles=",".join(sorted({c["type"] for c in b["cards"]})),
                  made_by="scripts/build_graphics.py (HyperFrames, ProRes 4444)",
                  spec=files[0], style_hash=sh, dur=spec["duration"], derived_from=b.get("from_asset"))
    if old:
        e["used"] = old.get("used", [])
    run = json.loads((v / "run.json").read_text()) if (v / "run.json").exists() else {}
    put(cat, e)
    record_use(cat, aid, project, v.name, run.get("video_type"), "block")
    save(cat)
    print(f"{aid} -> {d.relative_to(ROOT)} ({len(spec['cards'])} cards, style {project}@{sh})")


def cmd_graphic_place(a):
    cat = load()
    x = get(cat, a.id)
    if not x or x["kind"] != "graphic":
        sys.exit(f"not a graphic asset: {a.id}")
    spec = json.loads((ROOT / x["spec"]).read_text())
    v = Path(a.video_dir).resolve()
    gp = v / "graphics" / "graphics.json"
    run = json.loads((v / "run.json").read_text())
    plan = json.loads(gp.read_text()) if gp.exists() else {
        "project": run["project"], "duration": run.get("rough_cut", {}).get("cut_duration"),
        "layout": spec["layout"], "blocks": []}
    t = a.at

    def ab(c):
        c = {**c, "start": round(c["start"] + t, 3), "end": round(c["end"] + t, 3)}
        if "items" in c:
            c["items"] = [{**it, "at": round(it["at"] + t, 3)} for it in c["items"]]
        return c
    n = 1 + len(plan["blocks"])
    while any(b["id"] == f"b{n}" for b in plan["blocks"]):
        n += 1
    blk = {"id": f"b{n}", "start": round(t, 3), "end": round(t + spec["duration"], 3),
           "enter": spec.get("enter", True), "cards": [ab(c) for c in spec["cards"]], "from_asset": a.id}
    plan["blocks"].append(blk)
    plan["blocks"].sort(key=lambda b: b["start"])
    gp.parent.mkdir(parents=True, exist_ok=True)
    gp.write_text(json.dumps(plan, indent=1, ensure_ascii=False) + "\n")
    target = plan["project"]
    if x["style"] != target:
        how = f"RESTYLE: renders with {target}'s design system (asset was {x['style']}'s)"
    elif x.get("style_hash") != style_hash(target):
        how = "RE-RENDER: same project, its style changed since this render"
    else:
        rend = [f for f in x["files"] if not f.endswith(".json")]
        how = f"AS-IS: the stored render fits if the timing is unchanged: {rend[0] if rend else '(no render kept)'}"
    print(f"{blk['id']} {blk['start']}–{blk['end']} from {a.id} -> {gp}\n{how}")
    items = [it["text"] for c in blk["cards"] for it in c.get("items", [])]
    print("Retime to this video's words (timeline_words): card start/end"
          + (f" and item 'at' for {', '.join(items)}" if items else "")
          + "; edit text if the wording differs.")


def cmd_gc(a):
    cat = load()
    total, missing, dropped = 0, [], 0
    for x in cat["assets"]:
        keep = []
        for f in x["files"]:
            p = ROOT / f
            if not p.exists():
                missing.append(f"{x['id']}: {f}")
                continue
            if a.drop_renders and x["kind"] == "graphic" and not f.endswith(".json"):
                dropped += p.stat().st_size
                p.unlink()
                continue
            total += p.stat().st_size
            keep.append(f)
        x["files"] = keep if a.drop_renders else x["files"]
    if a.drop_renders:
        save(cat)
    print(f"{len(cat['assets'])} assets, {total / 1e6:.1f} MB on disk"
          + (f", dropped {dropped / 1e6:.1f} MB of renders" if a.drop_renders else ""))
    for m in missing:
        print("missing", m)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)

    def meta(p):
        p.add_argument("--name"); p.add_argument("--roles"); p.add_argument("--tags")
        p.add_argument("--project"); p.add_argument("--video"); p.add_argument("--source")
        p.add_argument("--platform"); p.add_argument("--credit"); p.add_argument("--gain", type=float)
        p.add_argument("--dur", type=float)
    p = sp.add_parser("add"); p.add_argument("file"); p.add_argument("--kind", required=True, choices=KIND_DIR)
    p.add_argument("--id"); p.add_argument("--style"); p.add_argument("--made-by"); meta(p)
    p.add_argument("--needs-adapt", action="store_true",
                   help="raw downloaded visual: must be adapted to a project's design system before use")
    p.add_argument("--derived-from", help="id of the raw asset this file was adapted from")
    p = sp.add_parser("ref"); p.add_argument("id"); p.add_argument("--kind", required=True, choices=KIND_DIR); meta(p)
    p = sp.add_parser("find"); p.add_argument("--kind"); p.add_argument("--role"); p.add_argument("--tag")
    p.add_argument("--project"); p.add_argument("--platform", choices=["youtube", "instagram"]); p.add_argument("--json", action="store_true")
    p.add_argument("--category", choices=BROLL_CATEGORIES); p.add_argument("--q", help="words to match in name/description/tags")
    p = sp.add_parser("use"); p.add_argument("id"); p.add_argument("--project", required=True)
    p.add_argument("--video", required=True); p.add_argument("--type"); p.add_argument("--role")
    p.add_argument("--n", type=int, default=1); p.add_argument("--gain", type=float)
    p = sp.add_parser("show"); p.add_argument("id")
    p = sp.add_parser("graphic-add"); p.add_argument("video_dir"); p.add_argument("block")
    p.add_argument("--name", required=True); p.add_argument("--tags"); p.add_argument("--render")
    p = sp.add_parser("graphic-place"); p.add_argument("id"); p.add_argument("video_dir"); p.add_argument("--at", type=float, required=True)
    p = sp.add_parser("gc"); p.add_argument("--drop-renders", action="store_true")
    a = ap.parse_args()
    globals()["cmd_" + a.cmd.replace("-", "_")](a)


if __name__ == "__main__":
    main()
