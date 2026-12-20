#!/usr/bin/env python3
"""Build HyperFrames overlays for a talking-head video from a graphics plan (split layout).

Usage: python3 scripts/build_graphics.py VIDEO_DIR [--plan graphics/graphics.json] [--style PROJECT]

Everything visual comes from the project's style (tokens.css/components.css, incl. the
--split-* geometry), never from this file, so the same plan renders in any project's look.
Blocks stored in the shared library (scripts/assets.py graphic-add) come back with
`assets.py graphic-place`.

Graphics never cover the face. Each graphic *block* is one overlay clip: a stage
(graphite + soft light field + faint grid) with a rounded window the footage shows
through, and white sheets on the paper stage. In Edits the footage scales to --split-scale
and moves to --split-y over the same --d-split with easeInOutCubic (= GSAP power2.inOut),
so the window always stays inside the footage while both move (see scripts/split_layout.py).

Plan (times are cut-timeline seconds):
  {"project": "...", "duration": 59.1, "blocks": [
    {"id": "b1", "start": 0, "end": 23.2, "enter": false,     # already split at start
     "cards": [
       {"type": "kinetic", "start": 0.1, "end": 5.9, "kicker": "...", "words": [...], "em": 3},
       {"type": "checklist", "start": 6.1, "end": 16.4, "kicker": "...",
        "items": [{"text": "Face", "at": 6.45}, ...]}]}]}
A block exits over its last --d-split seconds (end - 0.6 .. end).

Writes VIDEO_DIR/graphics/hf/: compositions/<id>.html, solo-<id>.html (render these, one
MOV per block) and index.html (every block at its time, for snapshots only).
"""
import argparse, html, json, os, re, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GSAP = ROOT / "node_modules/hyperframes/dist/vendor/npm/gsap@3.15.0/dist/gsap.min.js"
ICONS = ROOT / "node_modules/lucide-static/icons"

W, H = 1080, 1920
# Split geometry comes from the project's tokens.css (--split-*), so a block stored in the
# shared asset library re-renders in any project's layout. These are only fallbacks.
SPLIT_SCALE, SPLIT_Y, D_SPLIT = 0.8, 0.6, 0.6
WIN_TOP, WIN_INSET, WIN_R = 650, 12, 48
HOLE = FULL = None
GRID = 90


def read_tokens(path):
    return dict(re.findall(r"(--[\w-]+)\s*:\s*([^;]+);", Path(path).read_text()))


def num(v, unit=""):
    v = v.strip()
    if v.endswith("ms"):
        return float(v[:-2]) / 1000
    return float(v[:-len(unit)] if unit and v.endswith(unit) else v.rstrip("spx"))


def set_geometry(tokens):
    global SPLIT_SCALE, SPLIT_Y, D_SPLIT, WIN_TOP, WIN_INSET, WIN_R, HOLE, FULL
    t = tokens
    SPLIT_SCALE = num(t.get("--split-scale", str(SPLIT_SCALE)))
    SPLIT_Y = num(t.get("--split-y", str(SPLIT_Y)))
    D_SPLIT = num(t.get("--d-split", f"{int(D_SPLIT * 1000)}ms"))
    WIN_TOP = num(t.get("--split-window-top", f"{WIN_TOP}px"))
    WIN_INSET = num(t.get("--split-window-inset", f"{WIN_INSET}px"))
    WIN_R = num(t.get("--split-window-radius", f"{WIN_R}px"))
    vid_left = W * (1 - SPLIT_SCALE) / 2                 # footage left edge when split
    if "--split-window-x" in t:                          # wide source overhangs the canvas
        vid_left, WIN_INSET = num(t["--split-window-x"], "px"), 0
    global GRID
    GRID = num(t.get("--stage-grid-size", f"{GRID}px"))
    HOLE = dict(x=vid_left + WIN_INSET, y=WIN_TOP, width=W - 2 * (vid_left + WIN_INSET),
                height=H + 100 - WIN_TOP, rx=WIN_R)      # bottom corners off-frame
    FULL = dict(x=0, y=0, width=W, height=H + 100, rx=0)


set_geometry({})


def link(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        dst.unlink()
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


def icon(name):
    svg = (ICONS / f"{name}.svg").read_text()
    svg = re.sub(r"<!--.*?-->", "", svg, flags=re.S).strip()
    svg = re.sub(r'class="[^"]*"', 'aria-hidden="true"', svg, count=1)
    svg = re.sub(r'\s(width|height)="24"', "", svg)
    svg = svg.replace('stroke-width="2"', 'stroke-width="3"')
    return re.sub(r"\s+", " ", svg)


CSS = """
  #root { position: absolute; inset: 0; }
  .stage svg { position: absolute; inset: 0; width: 100%; height: 100%; }
  .slot { position: absolute; left: var(--safe-left); right: var(--safe-left); top: var(--safe-top);
          height: var(--split-card-h, 570px); display: flex; flex-direction: column; justify-content: center; }
  .slot .kinetic { margin: 0; font-size: 124px; }
  .slot .accent.sm { font-size: 52px; }
"""


def attrs(d):
    return " ".join(f'{k}="{v:.1f}"' for k, v in d.items())


def stage(bid):
    # scrim first (shows only through the window while it opens/closes), then the paper
    return f"""    <div class="stage">
      <svg viewBox="0 0 {W} {H}" aria-hidden="true">
        <defs>
          <mask id="{bid}-m" maskUnits="userSpaceOnUse" x="0" y="0" width="{W}" height="{H}">
            <rect width="{W}" height="{H}" fill="#fff"/>
            <rect id="{bid}-hole" {attrs(FULL)} fill="#000"/>
          </mask>
          <linearGradient id="{bid}-scrim" x1="0" y1="1" x2="0" y2="0">
            <stop offset="0" stop-color="#0a0a0b" stop-opacity="0.78"/><stop offset="1" stop-color="#0a0a0b" stop-opacity="0"/>
          </linearGradient>
          <pattern id="{bid}-grid" width="{GRID}" height="{GRID}" patternUnits="userSpaceOnUse">
            <path d="M{GRID} 0H0V{GRID}" fill="none" style="stroke: var(--stage-grid)" stroke-width="2"/>
          </pattern>
        </defs>
        <rect id="{bid}-sc" y="1080" width="{W}" height="840" fill="url(#{bid}-scrim)"/>
        <g mask="url(#{bid}-m)">
          <rect width="{W}" height="{H}" style="fill: var(--stage-bg)"/>
          <rect width="{W}" height="{H}" fill="url(#{bid}-grid)"/>
        </g>
        <rect id="{bid}-rim" {attrs(FULL)} fill="none" style="stroke: var(--stage-rim)" stroke-width="2" opacity="0"/>
      </svg>
    </div>"""


def esc(t):
    return html.escape(t)


def accent(c, cls="accent"):
    return f'<p class="{cls}">{esc(c["accent"])}</p>' if c.get("accent") else ""


def box_in(sel, at):
    return f'    tl.fromTo("{sel}", {{ scaleX: 0 }}, {{ scaleX: 1, duration: 0.36, ease: "expo.out" }}, {at:.3f});\n'


def kinetic(cid, c):
    words = []
    for i, w in enumerate(c["words"]):
        if i == c.get("em"):
            words.append(f'<span class="m" style="overflow:visible"><span class="w em">{esc(w)}'
                         f'<span id="{cid}-bx" class="box"></span></span></span>')
        else:
            words.append(f'<span class="m"><span class="w">{esc(w)}</span></span>')
    body = (f'      <div id="{cid}" class="sheet">\n        {accent(c)}\n'
            f'        <h2 class="kinetic">{" ".join(words)}</h2>\n      </div>')
    t0 = c["start"]
    s = f'    tl.fromTo("#{cid} .w", {{ yPercent: 110 }}, {{ yPercent: 0, duration: 0.48, ease: "expo.out", stagger: 0.07 }}, {t0 + 0.08:.3f});\n'
    if "em" in c:
        s += box_in(f"#{cid}-bx", max(c.get("em_at", 0), t0 + 0.3 + 0.07 * len(c["words"])))
    return body, s


def stat(cid, c):
    r, circ = 116, 2 * 3.14159265 * 116
    body = (f'      <div id="{cid}" class="sheet">\n        {accent(c)}\n'
            f'        <div class="stat"><svg class="ring" viewBox="0 0 300 300" aria-hidden="true">'
            f'<circle class="track" cx="150" cy="150" r="{r}"/>'
            f'<circle id="{cid}-f" class="fill" cx="150" cy="150" r="{r}" transform="rotate(-90 150 150)" '
            f'stroke-dasharray="{circ:.1f}" stroke-dashoffset="{circ:.1f}"/></svg>'
            f'<div><div class="num"><span id="{cid}-n">0</span>{esc(c.get("unit", ""))}</div>'
            f'<div class="lbl">{esc(c["label"])}</div></div></div>\n'
            f'        <h2 class="kinetic" style="font-size:76px;margin-top:24px">'
            f'<span class="w em">{esc(c["em_text"])}<span id="{cid}-bx" class="box"></span></span></h2>\n      </div>')
    t0, v = c["start"], c["value"]
    s = (f'    tl.to("#{cid}-f", {{ attr: {{ "stroke-dashoffset": {circ * (1 - v / 100):.1f} }}, duration: 1.0, ease: "power3.out" }}, {t0 + 0.2:.3f});\n'
         f'    const {cid.replace("-", "_")}_o = {{ v: 0 }};\n'
         f'    tl.to({cid.replace("-", "_")}_o, {{ v: {v}, duration: 1.0, ease: "power3.out", onUpdate: () => {{ document.querySelector("#{cid}-n").textContent = Math.round({cid.replace("-", "_")}_o.v); }} }}, {t0 + 0.2:.3f});\n'
         + box_in(f"#{cid}-bx", c["em_at"]))
    return body, s


def rows(cid, c):
    tick = icon("check")
    rs = "".join(f'<div id="{cid}-i{i}" class="row{" is-bad" if it.get("bad") else ""}">'
                 f'<span class="ico">{icon(it["icon"])}</span><span class="n">{esc(it["n"])}</span>'
                 f'<span>{esc(it["text"])}</span><span class="tick">{icon("x") if it.get("bad") else tick}</span></div>'
                 for i, it in enumerate(c["items"]))
    body = (f'      <div id="{cid}" class="sheet" style="padding-top:36px;padding-bottom:24px">\n'
            f'        {accent(c, "accent sm")}\n        <div class="rows">{rs}</div>\n      </div>')
    s = ""
    for i, it in enumerate(c["items"]):
        at = max(it["at"] - 0.05, c["start"] + 0.3)
        s += (f'    tl.fromTo("#{cid}-i{i}", {{ opacity: 0, x: -36 }}, {{ opacity: 1, x: 0, duration: 0.32, ease: "expo.out" }}, {at:.3f});\n'
              f'    tl.fromTo("#{cid}-i{i} .tick", {{ scale: 0 }}, {{ scale: 1, duration: 0.3, ease: "back.out(2)" }}, {at + 0.12:.3f});\n')
    return body, s


def nods(cid, c):
    tints = ["#ffe3c2", "#d9e8ff", "#e4f7c0", "#f3dcff", "#ffd9dc"]
    faces = "".join(f'<span class="face" style="background:{tints[i % 5]}">{esc(n)}</span>'
                    for i, n in enumerate(c["faces"]))
    body = (f'      <div id="{cid}" class="sheet">\n        {accent(c)}\n'
            f'        <div class="faces">{faces}</div>\n'
            f'        <span id="{cid}-p" class="pill pill--blue">{icon(c.get("icon", "flask-conical"))}{esc(c["pill"])}</span>\n      </div>')
    t0, t1 = c["start"], c["end"]
    s = (f'    tl.to("#{cid} .face", {{ y: 18, duration: 0.32, ease: "sine.inOut", yoyo: true, repeat: {max(1, int((t1 - t0 - 0.8) / 0.32) // 2 * 2 - 1)}, stagger: 0.09 }}, {t0 + 0.5:.3f});\n'
         f'    tl.fromTo("#{cid}-p", {{ scale: 0.4, opacity: 0 }}, {{ scale: 1, opacity: 1, duration: 0.4, ease: "back.out(1.8)" }}, {c["pill_at"]:.3f});\n')
    return body, s


def invite(cid, c):
    body = (f'      <div id="{cid}" class="sheet invite">\n'
            f'        <div class="top"><span class="bar"></span><div>'
            f'<p class="title">{esc(c["title"])}</p>'
            + "".join(f'<div class="meta">{esc(m)}</div>' for m in c["meta"]) +
            f'</div></div>\n'
            f'        <div class="btns"><span class="btn btn--yes">Accept</span><span class="btn">Maybe</span><span class="btn">Decline</span></div>\n'
            f'        <span id="{cid}-st" class="stamp">{esc(c["stamp"])}</span>\n      </div>')
    s = f'    tl.fromTo("#{cid}-st", {{ scale: 2.2, opacity: 0, rotation: -8 }}, {{ scale: 1, opacity: 1, rotation: 6, duration: 0.32, ease: "back.out(1.6)" }}, {c["stamp_at"]:.3f});\n'
    return body, s


CARDS = {"kinetic": kinetic, "stat": stat, "rows": rows, "nods": nods, "invite": invite}


def block(b):
    bid, t0, dur = b["id"], b["start"], b["end"] - b["start"]
    bodies, s = [], ""
    hole, rim = f"#{bid}-hole", f"#{bid}-rim"
    split = {**HOLE}
    if b.get("enter", True):
        s += (f'    tl.fromTo("{hole}", {{ attr: {{ {", ".join(f"{k}: {v:.1f}" for k, v in FULL.items())} }} }}, '
              f'{{ attr: {{ {", ".join(f"{k}: {v:.1f}" for k, v in split.items())} }}, duration: {D_SPLIT}, ease: "power2.inOut" }}, 0);\n'
              f'    tl.fromTo("{rim}", {{ attr: {{ {", ".join(f"{k}: {v:.1f}" for k, v in FULL.items())} }}, opacity: 0 }}, '
              f'{{ attr: {{ {", ".join(f"{k}: {v:.1f}" for k, v in split.items())} }}, opacity: 1, duration: {D_SPLIT}, ease: "power2.inOut" }}, 0);\n')
    else:
        s += (f'    tl.set("{hole}", {{ attr: {{ {", ".join(f"{k}: {v:.1f}" for k, v in split.items())} }} }}, 0);\n'
              f'    tl.set("{rim}", {{ attr: {{ {", ".join(f"{k}: {v:.1f}" for k, v in split.items())} }}, opacity: 1 }}, 0);\n')
    out = dur - D_SPLIT
    s += (f'    tl.to("{hole}", {{ attr: {{ {", ".join(f"{k}: {v:.1f}" for k, v in FULL.items())} }}, duration: {D_SPLIT}, ease: "power2.inOut" }}, {out:.3f});\n'
          f'    tl.to("{rim}", {{ attr: {{ {", ".join(f"{k}: {v:.1f}" for k, v in FULL.items())} }}, opacity: 0, duration: {D_SPLIT}, ease: "power2.inOut" }}, {out:.3f});\n')
    for j, c in enumerate(b["cards"]):
        cid = f"{bid}-c{j}"
        local = {**c, "start": c["start"] - t0, "end": c["end"] - t0}
        for k in [k for k in local if k.endswith("_at")]:
            local[k] = c[k] - t0
        if "items" in local:
            local["items"] = [{**it, "at": it["at"] - t0} for it in c["items"]]
        body, cs = CARDS[c["type"]](cid, local)
        bodies.append(f'    <div class="slot">\n{body}\n    </div>')
        # card in: rise + fade after the stage settles; out: faster, drop 24px
        s += (f'    tl.fromTo("#{cid}", {{ y: 48, opacity: 0 }}, {{ y: 0, opacity: 1, duration: 0.48, ease: "expo.out" }}, {local["start"]:.3f});\n'
              + cs +
              f'    tl.to("#{cid}", {{ y: 24, opacity: 0, duration: 0.28, ease: "expo.in" }}, {local["end"] - 0.28:.3f});\n')
    body = stage(bid) + "\n" + "\n".join(bodies)
    return f"""<template>
  <style>{CSS}</style>
  <div id="root" data-composition-id="{bid}" data-width="{W}" data-height="{H}">
{body}
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
{s}    window.__timelines["{bid}"] = tl;
  </script>
</template>
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video_dir"); ap.add_argument("--plan", default="graphics/graphics.json")
    ap.add_argument("--style", help="render with another project's design system (restyle preview)")
    a = ap.parse_args()
    vdir = Path(a.video_dir).resolve()
    plan = json.loads((vdir / a.plan).read_text())
    style = ROOT / "projects" / (a.style or plan["project"]) / "style"
    set_geometry(read_tokens(style / "tokens.css"))
    hf = vdir / "graphics" / "hf"
    (hf / "compositions").mkdir(parents=True, exist_ok=True)
    assets = hf / "assets"
    link(GSAP, assets / "gsap.min.js")
    for f in ("tokens.css", "components.css"):
        link(style / f, assets / "style" / f)
    for f in [f for f in style.glob("fonts/*") if f.suffix in (".woff2", ".woff", ".ttf", ".otf")]:
        link(f, assets / "style" / "fonts" / f.name)

    def page(duration, host_lines):
        return f"""<!doctype html>
<html lang="en" data-resolution="portrait">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width={W}, height={H}" />
    <script src="assets/gsap.min.js"></script>
    <link rel="stylesheet" href="assets/style/tokens.css" />
    <link rel="stylesheet" href="assets/style/components.css" />
    <style>
      * {{ box-sizing: border-box; }}
      html, body {{ margin: 0; width: {W}px; height: {H}px; overflow: hidden; background: transparent; }}
      #root {{ position: relative; width: 100%; height: 100%; }}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{duration}" data-width="{W}" data-height="{H}">
{chr(10).join(host_lines)}
    </div>
    <script>
      const tl = gsap.timeline({{ paused: true }});
      window.__timelines["main"] = tl;
    </script>
  </body>
</html>
"""

    def host(b, start, i):
        return (f'      <div id="{b["id"]}" data-composition-id="{b["id"]}" '
                f'data-composition-src="compositions/{b["id"]}.html" data-start="{start}" '
                f'data-duration="{round(b["end"] - b["start"], 3)}" data-track-index="{i + 1}" '
                f'data-track-kind="graphics" data-width="{W}" data-height="{H}" '
                f'style="z-index: {i + 1}"></div>')

    for old in list(hf.glob("solo-*.html")) + list((hf / "compositions").glob("*.html")):
        old.unlink()
    hosts = []
    for i, b in enumerate(plan["blocks"]):
        (hf / "compositions" / f'{b["id"]}.html').write_text(block(b))
        hosts.append(host(b, b["start"], i))
        (hf / f'solo-{b["id"]}.html').write_text(page(round(b["end"] - b["start"], 3), [host(b, 0, 0)]))
    (hf / "index.html").write_text(page(plan["duration"], hosts))
    print(json.dumps({"project": str(hf.relative_to(ROOT)),
                      "blocks": [(b["id"], b["start"], b["end"]) for b in plan["blocks"]]}))


if __name__ == "__main__":
    main()
