#!/usr/bin/env python3
"""B-roll library: find free clips, bring them in, describe them, stage them for Edits.

Clips live in the shared asset catalog (assets/catalog.json, kind "broll") with a category,
files in assets/broll/<category>/<slug>.<ext> plus a contact sheet <slug>.jpg.
Categories: own, stock, movie, tv, meme, reaction, generated, graphic, screen, other.

Source order (PLAN.md): code-made graphics first; free clips next (YouTube Creative Commons,
Wikimedia Commons, NASA, Internet Archive public-domain collections); movie/TV/meme clips from
anywhere yt-dlp reaches; Kling only as a last resort, after asking.

Commands
  search yt QUERY [--cc] [--n 8]      YouTube results (--cc: Creative Commons filter; the
                                      licence of each hit is read and shown)
  search commons QUERY [--n 8]        Wikimedia Commons videos with licence + author
  search nasa QUERY [--n 8]           NASA media (public domain)
  fetch URL --category C --name N [--start S --end E] [--key green|blue] [--crop W:H:X:Y] [--tags a,b]
                                      download only S..E (yt-dlp, H.264 preferred), then ingest
  ingest FILE --category C --name N [--start S --end E] [--key green|blue] [--source URL]
         [--licence "CC BY 3.0"] [--credit "Author, via Wikimedia Commons"] [--tags a,b]
                                      trim + make Edits-ready + contact sheet + catalog entry
  describe ID [--desc "..."] [--tags a,b] [--subjects a,b] [--mood M] [--in S] [--out S]
                                      what's in it, after looking at the contact sheet
  inbox [--category own]              ingest everything in ~/Movies/claude-edits/_broll-inbox/
  stage ID VIDEO_DIR                  hard-link into the video's Edits folder; print the
                                      Edits recipe for each presentation mode
  find ...                            = assets.py find --kind broll (same flags)

Edits-ready means: H.264 (or HEVC/ProRes kept as is) with bt709 tags, or ProRes 4444 with
alpha for keyed / transparent clips (WebM VP9 alpha, GIFs, green screen with --key).
Only the needed seconds are kept.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assets as A  # noqa: E402

UA = "video-editor-broll/0.1"
INBOX = Path.home() / "Movies" / "claude-edits" / "_broll-inbox"
KEEP_CODECS = {"h264", "hevc", "prores"}
KEYS = {"green": "0x00FF00", "blue": "0x0000FF"}
ALPHA_FMTS = ("yuva", "rgba", "argb", "bgra", "abgr", "gbrap", "ya")
COLOR = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709"]


def run(cmd, **kw):
    return subprocess.run(cmd, check=True, capture_output=True, text=True, **kw).stdout


def get_json(url):
    # curl, not urllib: the python.org build here has no CA certificates
    return json.loads(run(["curl", "-sfL", "--max-time", "30", "-A", UA, url]))


# ---------------------------------------------------------------- probe
def probe(f):
    d = json.loads(run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(f)]))
    v = next((s for s in d["streams"] if s["codec_type"] == "video"), None)
    a = next((s for s in d["streams"] if s["codec_type"] == "audio"), None)
    dur = float(d["format"].get("duration") or (v or {}).get("duration") or 0)
    out = {"dur": round(dur, 3), "audio": bool(a), "size_mb": round(int(d["format"]["size"]) / 1e6, 1)}
    if v:
        w, h = int(v["width"]), int(v["height"])
        rot = int((v.get("tags") or {}).get("rotate", 0) or 0)
        for sd in v.get("side_data_list", []):
            rot = int(sd.get("rotation", rot) or rot)
        if abs(rot) in (90, 270):
            w, h = h, w
        num, den = (v.get("r_frame_rate") or "0/1").split("/")
        out.update({"codec": v["codec_name"], "w": w, "h": h,
                    "fps": round(int(num) / max(int(den), 1), 3),
                    "orientation": "vertical" if h > w else ("square" if h == w else "horizontal"),
                    "pix_fmt": v.get("pix_fmt", ""),
                    "alpha": v.get("pix_fmt", "").startswith(ALPHA_FMTS)
                             or str((v.get("tags") or {}).get("alpha_mode", (v.get("tags") or {}).get("ALPHA_MODE", ""))) == "1"})
    return out


def has_alpha(f, info):
    return info.get("alpha", False) or info.get("pix_fmt", "").startswith(ALPHA_FMTS + ("pal8",))


# ---------------------------------------------------------------- make Edits-ready
def make_ready(src, dst_stem, start=None, end=None, key=None, crop=None):
    """Write dst_stem.mp4 (H.264) or dst_stem.mov (ProRes 4444 alpha). Returns the path."""
    info = probe(src)
    vp9 = info.get("codec") == "vp9"
    pre = ["-c:v", "libvpx-vp9"] if vp9 else []           # built-in vp9 decoder drops alpha
    trim = (["-ss", str(start)] if start is not None else []) + (["-to", str(end)] if end is not None else [])
    alpha = key or (has_alpha(src, info) and info.get("codec") in ("vp9", "vp8", "gif", "png", "apng", "prores", "qtrle"))
    if alpha:
        dst = Path(f"{dst_stem}.mov")
        vf = ([f"crop={crop}"] if crop else []) + \
             ([f"chromakey={KEYS[key]}:0.16:0.06", f"despill=type={key}"] if key else []) + \
             ["format=yuva444p10le", "scale=out_color_matrix=bt709:out_range=tv"]
        cmd = ["ffmpeg", "-v", "error", "-y", *pre, *trim, "-i", str(src), "-vf", ",".join(vf),
               "-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le", *COLOR]
        cmd += ["-c:a", "pcm_s16le"] if info["audio"] else ["-an"]
    elif info.get("codec") in KEEP_CODECS and start is None and end is None and not crop:
        dst = Path(f"{dst_stem}{Path(src).suffix.lower() if Path(src).suffix.lower() in ('.mp4', '.mov', '.m4v') else '.mp4'}")
        if Path(src).resolve() != dst.resolve():
            shutil.copy2(src, dst)
        return dst
    else:
        dst = Path(f"{dst_stem}.mp4")
        vf = (f"crop={crop}," if crop else "") + \
             "scale=trunc(iw/2)*2:trunc(ih/2)*2:out_color_matrix=bt709:out_range=tv,format=yuv420p"
        cmd = ["ffmpeg", "-v", "error", "-y", *pre, *trim, "-i", str(src), "-vf", vf,
               "-c:v", "libx264", "-crf", "16", "-preset", "slow", *COLOR, "-movflags", "+faststart"]
        cmd += ["-c:a", "aac", "-b:a", "192k"] if info["audio"] else ["-an"]
    run(cmd + [str(dst)])
    return dst


def contact_sheet(f, out, dur):
    n = 6
    fps = n / max(dur, 0.5)
    run(["ffmpeg", "-v", "error", "-y", "-i", str(f), "-vf",
         f"fps={fps:.4f},scale=360:-2,pad=360:ih+0:0:0,tile=3x2:padding=6:color=0x222222",
         "-frames:v", "1", "-q:v", "4", str(out)])


# ---------------------------------------------------------------- ingest
def ingest(src, category, name, start=None, end=None, key=None, source=None, licence=None,
           credit=None, tags=None, project=None, video=None, made_by=None, extra=None, crop=None):
    if category not in A.BROLL_CATEGORIES:
        sys.exit(f"category must be one of {A.BROLL_CATEGORIES}")
    slug = A.slug(name)
    d = A.ASSETS / "broll" / category
    d.mkdir(parents=True, exist_ok=True)
    dst = make_ready(src, d / slug, start, end, key, crop)
    info = probe(dst)
    info["alpha"] = dst.suffix == ".mov" and has_alpha(dst, info)
    sheet = d / f"{slug}.jpg"
    contact_sheet(dst, sheet, info["dur"])
    cat = A.load()
    aid = f"broll:{category}/{slug}"
    old = A.get(cat, aid)
    e = A.new_entry(aid, "broll", name, [str(dst.relative_to(A.ROOT))],
                    source=("download" if source else "user"), project=project, video=video,
                    tags=tags, credit=credit, made_by=made_by)
    e["category"] = category
    e["media"] = {k: info.get(k) for k in ("dur", "w", "h", "fps", "orientation", "audio", "alpha", "codec")}
    e["sheet"] = str(sheet.relative_to(A.ROOT))
    e["source_ref"] = {k: v for k, v in (("url", source), ("start", start), ("end", end), ("key", key), ("crop", crop)) if v is not None}
    if licence:                   # only when a source states one; never guessed or flagged
        e["licence"]["name"] = licence
    e["dur"] = info["dur"]
    e.update(extra or {})
    if old:
        for k in ("used", "desc", "subjects", "mood", "in", "out"):
            if k in old:
                e[k] = old[k]
    A.put(cat, e)
    A.save(cat)
    print(json.dumps({"id": aid, "file": e["files"][0], "sheet": e["sheet"], **e["media"]}))
    print("Next: look at the sheet and run `broll.py describe` with what's in it.")
    return aid


# ---------------------------------------------------------------- commands
def cmd_search(a):
    if a.where == "yt":
        url = (f"https://www.youtube.com/results?search_query={urllib.parse.quote_plus(a.query)}&sp=EgIwAQ%253D%253D"
               if a.cc else f"ytsearch{a.n}:{a.query}")
        lines = run(["yt-dlp", "--flat-playlist", "--playlist-end", str(a.n),
                     "--print", "%(id)s\t%(duration)s\t%(title)s", url]).strip().splitlines()
        for ln in lines[:a.n]:
            vid, dur, title = (ln.split("\t") + ["", ""])[:3]
            lic = ""
            if a.cc:
                lic = run(["yt-dlp", "--skip-download", "--print", "%(license)s", vid]).strip()
            print(f"https://youtu.be/{vid}  {dur:>6}s  {title}" + (f"  [{lic}]" if lic else ""))
    elif a.where == "commons":
        q = urllib.parse.quote(f"{a.query} filetype:video")
        s = get_json(f"https://commons.wikimedia.org/w/api.php?action=query&generator=search&gsrsearch={q}"
                     f"&gsrnamespace=6&gsrlimit={a.n}&prop=imageinfo&iiprop=url|size|extmetadata&format=json")
        for p in (s.get("query", {}).get("pages", {}) or {}).values():
            ii = p["imageinfo"][0]
            md = ii.get("extmetadata", {})
            val = lambda k: (md.get(k, {}).get("value") or "").replace("\n", " ")
            artist = __import__("re").sub("<[^>]+>", "", val("Artist")).strip()
            print(f"{ii['url']}  {ii.get('width')}x{ii.get('height')}  {p['title']}  "
                  f"[{val('LicenseShortName')}; {artist}]")
    elif a.where == "nasa":
        s = get_json(f"https://images-api.nasa.gov/search?q={urllib.parse.quote(a.query)}&media_type=video")
        for it in s["collection"]["items"][:a.n]:
            d = it["data"][0]
            print(f"https://images-api.nasa.gov/asset/{urllib.parse.quote(d['nasa_id'])}  {d['title']}  [public domain, NASA]")


def nasa_file(asset_url):
    items = get_json(asset_url)["collection"]["items"]
    mp4 = [i["href"] for i in items if i["href"].endswith(".mp4")]
    pick = next((u for u in mp4 if "~orig" in u), None) or next((u for u in mp4 if "~large" in u), mp4[0])
    return pick.replace("http://", "https://")


def cmd_fetch(a):
    (A.ASSETS / "broll").mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix=".incoming-", dir=A.ASSETS / "broll"))   # gitignored
    try:
        url = nasa_file(a.url) if "images-api.nasa.gov/asset/" in a.url else a.url
        cmd = ["yt-dlp", "-q", "--no-playlist", "-S", "vcodec:h264,res:2160", "-f", "bv*+ba/b",
               "--merge-output-format", "mp4", "-o", str(tmp / "src.%(ext)s")]
        start, end = a.start, a.end
        if (start is not None or end is not None) and "youtu" in url:
            cmd += ["--download-sections", f"*{start or 0}-{end if end is not None else 'inf'}",
                    "--force-keyframes-at-cuts"]
            start = end = None                       # already cut by yt-dlp
        run(cmd + [url])
        src = next(tmp.glob("src.*"))
        lic, credit = a.licence, a.credit
        if not lic and "youtu" in url:
            lic = run(["yt-dlp", "--skip-download", "--print", "%(license)s", url]).strip() or None
            if lic and "Creative Commons" in lic and not credit:
                credit = run(["yt-dlp", "--skip-download", "--print", "%(uploader)s (YouTube)", url]).strip()
        ingest(src, a.category, a.name, start, end, a.key, a.url, lic, credit, a.tags,
               made_by=f"broll.py fetch {a.url} {a.start}-{a.end}", crop=a.crop)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def cmd_ingest(a):
    ingest(Path(a.file), a.category, a.name, a.start, a.end, a.key, a.source, a.licence, a.credit,
           a.tags, a.project, a.video, a.made_by, crop=a.crop)


def cmd_describe(a):
    cat = A.load()
    x = A.get(cat, a.id)
    if not x:
        sys.exit(f"unknown {a.id}")
    if a.desc:
        x["desc"] = a.desc
    if a.tags:
        x["tags"] = sorted(set(x.get("tags", [])) | set(A.lst(a.tags)))
    if a.subjects:
        x["subjects"] = A.lst(a.subjects)
    if a.mood:
        x["mood"] = a.mood
    for k in ("in", "out"):
        if getattr(a, k) is not None:
            x[k] = getattr(a, k)
    A.save(cat)
    print(f"{a.id}: {x.get('desc', '')}  tags={x.get('tags')}")


def cmd_inbox(a):
    INBOX.mkdir(parents=True, exist_ok=True)
    files = [f for f in INBOX.iterdir() if f.is_file() and not f.name.startswith(".")]
    if not files:
        print(f"inbox empty: {INBOX}")
    for f in files:
        ingest(f, a.category, f.stem, source=None, made_by="inbox")
        f.unlink()                                   # the catalog copy is the keeper


def cmd_stage(a):
    x = A.get(A.load(), a.id)
    v = Path(a.video_dir).resolve()
    run_ = json.loads((v / "run.json").read_text())
    stage = Path(run_["stage_dir"]) / "broll"
    src = A.ROOT / x["files"][0]
    dst = stage / src.name
    stage.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        dst.unlink()
    os.link(src, dst)                                # Edits refuses symlinks; hard links work
    m = x["media"]
    print(f"staged {dst}  ({m['w']}x{m['h']} {m['orientation']}, {m['dur']} s, audio={m['audio']}, alpha={m['alpha']})")
    print(f"""Edits recipes (then ALWAYS: moveToLayer below the scrim + captions, check `tracks`):
  cutaway (full screen): addOverlay {{path, startSeconds, x: 0.5, y: 0.5, scale: 1}}
      → setTransform {{id, fitMode: "fill", focusX, focusY}} → setVolume {{id, volume: 0}}
      {"(16:9 1080p source: will look soft when filled; prefer the panel mode)" if m['orientation'] == 'horizontal' and m['h'] < 2000 else ""}
  top panel: addOverlay {{path, startSeconds, x: 0.5, y: 0.2, scale: 1}} → setVolume 0
  sticker / transparent: addOverlay {{path, startSeconds, x, y, scale}}   {"" if m['alpha'] else "(no alpha: re-ingest with --key)"}
  meme beat (own audio): as cutaway, keep volume, leave a gap in the voice
  trim to length: trim {{id, side: "right", deltaSeconds}}""")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("search"); p.add_argument("where", choices=["yt", "commons", "nasa"])
    p.add_argument("query"); p.add_argument("--cc", action="store_true"); p.add_argument("--n", type=int, default=8)

    def common(p):
        p.add_argument("--category", required=True, choices=A.BROLL_CATEGORIES); p.add_argument("--name", required=True)
        p.add_argument("--start", type=float); p.add_argument("--end", type=float)
        p.add_argument("--key", choices=list(KEYS)); p.add_argument("--tags")
        p.add_argument("--licence"); p.add_argument("--credit")
        p.add_argument("--crop", help="ffmpeg crop W:H:X:Y in source pixels (bars, burned-in text)")
    p = sp.add_parser("fetch"); p.add_argument("url"); common(p)
    p = sp.add_parser("ingest"); p.add_argument("file"); common(p); p.add_argument("--source")
    p.add_argument("--project"); p.add_argument("--video"); p.add_argument("--made-by")
    p = sp.add_parser("describe"); p.add_argument("id"); p.add_argument("--desc"); p.add_argument("--tags")
    p.add_argument("--subjects"); p.add_argument("--mood"); p.add_argument("--in", type=float); p.add_argument("--out", type=float)
    p = sp.add_parser("inbox"); p.add_argument("--category", default="own", choices=A.BROLL_CATEGORIES)
    p = sp.add_parser("stage"); p.add_argument("id"); p.add_argument("video_dir")
    if len(sys.argv) > 1 and sys.argv[1] == "find":
        sys.argv = [str(A.ROOT / "scripts/assets.py"), "find", "--kind", "broll", *sys.argv[2:]]
        A.main()
        return
    a = ap.parse_args()
    globals()["cmd_" + a.cmd](a)


if __name__ == "__main__":
    main()
