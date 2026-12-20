#!/usr/bin/env python3
"""Per-video run state for the edit-video orchestrator.

One source of truth for the step order, which skill runs each step, what a step needs before it
can start, and where the run is stopped (waiting for the user's picks, the review, the "go").

Step statuses
  todo      not started              doing     in progress
  waiting   blocked on the user (picks on a sheet, a question)
  review    built; judged in the review pass        done      finished
  skipped   not wanted for this video (with a note) parked    off for this project
  approved  (review step only) the user said go, with their words recorded

Per project, style/pipeline.json sets: platform, parked steps, music (on | opt-in | off),
picks (user | placeholder). A run made with --test uses placeholder picks: the agent chooses
sounds, music and b-roll itself and records them under run.json "placeholders".

Commands
  status V                 step table, the next step and what blocks it
  next   V                 just the next step: skill, files to read first
  init   V [--test]        add missing steps, apply the project's pipeline.json (safe to rerun)
  set    V STEP STATUS [--note "..."] [--force]
  pick   V STEP "what was chosen"   record a placeholder pick (test runs)
  approve V --quote "the user's words"   review -> approved (export may run)
  review V                 write V/review.md: what is in the edit, placeholders, open warnings
"""
import argparse
import datetime
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# step, skill(s), what it needs on disk (relative to the video folder), stops for the user?
STEPS = [
    ("intake",        "intake",        [],                                  False),
    ("rough_cut",     "rough-cut",     ["run.json"],                        False),
    ("audio_enhance", None,            ["cuts.json"],                       False),
    ("audio_polish",  None,            ["cuts.json"],                       False),
    ("color_grade",   None,            ["cuts.json"],                       False),
    ("captions",      "captions",      ["cuts.json"],                       False),
    ("graphics",      "graphics",      ["cuts.json"],                       False),
    ("broll",         "broll-plan",    ["cuts.json"],                       False),
    ("sfx",           "sfx",           ["cuts.json"],                       True),
    ("music",         "music",         ["cuts.json"],                       True),
    ("review",        None,            [],                                  True),
    ("export",        "export",        [],                                  True),
    ("bake_in",       "assets",        [],                                  False),
]
ORDER = [s[0] for s in STEPS]
INFO = {s[0]: s for s in STEPS}
STATUSES = {"todo", "doing", "waiting", "review", "done", "skipped", "parked", "approved"}
FINISHED = {"review", "done", "skipped", "parked", "approved"}
READ_FIRST = {
    "rough_cut": ["style/style.md → Pacing"],
    "captions": ["style/style.md → Captions", "style/tokens.css"],
    "graphics": ["style/style.md", "style/tokens.css", "style/components.css",
                 ".claude/skills/hyperframes/SKILL.md", ".claude/skills/broll-plan/SKILL.md"],
    "broll": ["graphics/graphics.json", ".claude/skills/broll/SKILL.md", "brief.md"],
    "sfx": ["graphics/graphics.json", "broll/plan.json", "style/style.md → Sound"],
    "music": ["style/style.md → Sound"],
    "export": ["style/style.md → Export"],
    "bake_in": ["feedback.md", "CLAUDE.md → after a video is approved"],
}
NO_SKILL = {
    "audio_enhance": "no skill built yet: measure noise (scripts/loudness.sh); skip with a note",
    "audio_polish": "no skill built yet: skip with a note",
    "color_grade": "no skill built yet: skip with a note",
    "review": "stop: write review.md, send it, wait for notes or \"go\"",
}
DEFAULT_PIPELINE = {"platform": "instagram", "parked": [], "music": "opt-in", "picks": "user"}


def vdir(v):
    p = Path(v)
    if not p.is_absolute():
        p = (Path.cwd() / p) if (Path.cwd() / p).exists() else ROOT / p
    if not (p / "run.json").exists():
        sys.exit(f"no run.json in {p} (run intake first)")
    return p.resolve()


def load(v):
    return json.loads((v / "run.json").read_text())


def save(v, run):
    (v / "run.json").write_text(json.dumps(run, indent=1, ensure_ascii=False) + "\n")


def pipeline(run):
    p = ROOT / "projects" / run["project"] / "style" / "pipeline.json"
    cfg = dict(DEFAULT_PIPELINE)
    if p.exists():
        cfg.update(json.loads(p.read_text()))
    return cfg


def default_steps(cfg, test=False):
    steps = {s: "todo" for s in ORDER}
    for s in cfg.get("parked", []):
        steps[s] = "parked"
    if cfg.get("music") == "off":
        steps["music"] = "skipped"
    return steps


def normalise(run, test=None):
    """Add missing steps (old runs had no broll/bake_in), apply parked, keep the order."""
    cfg = pipeline(run)
    old = run.get("steps", {})
    new = {}
    for s in ORDER:
        st = old.get(s, "todo")
        if s in cfg.get("parked", []) and st in ("todo",):
            st = "parked"
        if st == "picking":  # old name
            st = "waiting"
        new[s] = st
    run["steps"] = new
    run.setdefault("platform", cfg["platform"])
    if test is not None:
        run["test"] = test
    run.setdefault("test", False)
    run.setdefault("placeholders", [])
    run.setdefault("log", [])
    return run


def next_step(run):
    for s in ORDER:
        st = run["steps"].get(s, "todo")
        if st in FINISHED:
            if s == "review" and st != "approved":
                return s, "review"
            continue
        return s, st
    return None, None


def blockers(v, run, step):
    out = []
    i = ORDER.index(step)
    for s in ORDER[:i]:
        st = run["steps"].get(s)
        if st not in FINISHED:
            out.append(f"{s} is {st}")
    for f in INFO[step][2]:
        if not (v / f).exists():
            out.append(f"missing {f}")
    if step == "export" and run["steps"].get("review") != "approved":
        out.append("review not approved (export only on the user's \"go\")")
    return out


def music_wanted(run, cfg):
    return cfg.get("music") == "on" or run.get("music_wanted") is True


def describe_next(v, run):
    cfg = pipeline(run)
    s, st = next_step(run)
    if s is None:
        return "all steps finished"
    skill = INFO[s][1]
    lines = [f"next: {s} ({st})"]
    if s == "music" and st == "todo" and not music_wanted(run, cfg):
        lines.append("  music is opt-in and not asked for: `set V music skipped --note \"not asked\"`"
                     " unless the user wants a bed")
    if skill:
        lines.append(f"  skill: .claude/skills/{skill}/SKILL.md")
    elif s in NO_SKILL:
        lines.append(f"  {NO_SKILL[s]}")
    for f in READ_FIRST.get(s, []):
        lines.append(f"  read: {f}")
    if INFO[s][3]:
        if run.get("test") or cfg.get("picks") == "placeholder":
            if s in ("sfx", "music"):
                lines.append("  test run: choose placeholders yourself, record them with `run.py pick`,"
                             " don't send a sheet")
        if s == "review":
            lines.append("  STOP after review.md: the user reviews; export needs `approve` with their words")
        if s == "export":
            lines.append("  only after the user's go")
    if st == "waiting":
        lines.append("  waiting on the user: " + (run.get("waiting_on") or "their picks"))
    b = blockers(v, run, s)
    if b:
        lines.append("  blocked: " + "; ".join(b))
    return "\n".join(lines)


def log(run, msg):
    run["log"].append({"t": datetime.datetime.now().isoformat(timespec="seconds"), "msg": msg})


def cmd_init(a):
    v = vdir(a.video)
    run = normalise(load(v), True if a.test else None)
    save(v, run)
    cmd_status(a)


def cmd_status(a):
    v = vdir(a.video)
    run = normalise(load(v))
    mark = {"done": "✔", "approved": "✔", "review": "◐", "doing": "▶", "waiting": "⏸",
            "parked": "–", "skipped": "–", "todo": "·"}
    print(f"{run['project']} / {run['video']}" + ("   [TEST RUN: placeholder picks]" if run.get("test") else ""))
    notes = run.get("notes", {})
    for s in ORDER:
        st = run["steps"][s]
        n = f"  {notes[s]}" if s in notes else ""
        print(f"  {mark.get(st, '?')} {s:<14}{st:<9}{n}")
    if run.get("placeholders"):
        print(f"  placeholders: {len(run['placeholders'])} (listed in review.md)")
    print(describe_next(v, run))


def cmd_next(a):
    v = vdir(a.video)
    print(describe_next(v, normalise(load(v))))


def cmd_set(a):
    v = vdir(a.video)
    run = normalise(load(v))
    if a.step not in ORDER:
        sys.exit(f"unknown step {a.step}; steps: {', '.join(ORDER)}")
    if a.status not in STATUSES:
        sys.exit(f"unknown status {a.status}; one of {', '.join(sorted(STATUSES))}")
    if a.status == "approved":
        sys.exit("use `approve` (it records the user's words)")
    if a.status in ("doing", "review", "done") and not a.force:
        b = blockers(v, run, a.step)
        if b:
            sys.exit(f"can't mark {a.step} {a.status}: " + "; ".join(b) + "  (--force to override)")
    if a.step == "export" and a.status in ("doing", "done") and run["steps"]["review"] != "approved":
        sys.exit("export needs the review approved with the user's words (`approve`)")
    run["steps"][a.step] = a.status
    if a.note:
        run.setdefault("notes", {})[a.step] = a.note
    if a.status == "waiting":
        run["waiting_on"] = a.note or f"{a.step} picks"
    elif run.get("waiting_on") and a.step in (run["waiting_on"] or ""):
        run.pop("waiting_on", None)
    log(run, f"{a.step} -> {a.status}" + (f" ({a.note})" if a.note else ""))
    save(v, run)
    print(describe_next(v, run))


def cmd_pick(a):
    v = vdir(a.video)
    run = normalise(load(v))
    run["placeholders"].append({"step": a.step, "what": a.what})
    log(run, f"placeholder {a.step}: {a.what}")
    save(v, run)
    print(f"{len(run['placeholders'])} placeholders recorded")


def cmd_approve(a):
    v = vdir(a.video)
    run = normalise(load(v))
    if run["steps"]["review"] not in ("review", "doing", "waiting"):
        sys.exit("write and send the review first (`run.py review V`, then set review waiting)")
    run["steps"]["review"] = "approved"
    run["approval"] = {"quote": a.quote, "t": datetime.datetime.now().isoformat(timespec="seconds")}
    log(run, f"approved: {a.quote!r}")
    save(v, run)
    print(describe_next(v, run))


def j(v, rel):
    p = v / rel
    return json.loads(p.read_text()) if p.exists() else None


def cmd_review(a):
    v = vdir(a.video)
    run = normalise(load(v))
    rc = run.get("rough_cut", {})
    L = [f"# Review: {run['video']}", ""]
    if run.get("test"):
        L += ["**Test run.** Sounds, music and b-roll below are placeholders the agent chose to"
              " exercise the mechanics, not picks for a real video.", ""]
    L += ["## What's in the edit", "",
          f"- Cut: {rc.get('cut_duration', '?')} s from {run.get('duration')} s raw"
          f" ({run['canvas']['aspect']}, {run['canvas']['frameRate']} fps)."]
    for s in ORDER[1:-3]:
        st = run["steps"][s]
        note = run.get("notes", {}).get(s, "")
        if st in ("parked", "skipped"):
            L.append(f"- {s.replace('_', ' ').capitalize()}: {st}{' (' + note + ')' if note else ''}.")
    cap = run.get("captions", {})
    if cap:
        L.append(f"- Captions: {cap.get('count', '?')} ({cap.get('style', '')}).")
    g = run.get("graphics", {})
    if g:
        L.append(f"- Graphics: {len(g.get('overlays', {}))} block(s), layout {g.get('layout', '?')}.")
    br = run.get("broll", {})
    if br:
        L.append(f"- B-roll: {len(br.get('inserts', []))} insert(s): " +
                 ", ".join(f"{i.get('id', '?')} ({i.get('mode', '?')} at {i.get('at', '?')} s)"
                           for i in br.get("inserts", [])) + ".")
    sx = run.get("sfx", {})
    if sx:
        L.append(f"- SFX: {sx.get('cues', '?')} cue(s).")
    mu = run.get("music", {})
    if mu:
        L.append(f"- Music: {mu.get('name', mu.get('id', '?'))}, from {mu.get('start', 0)} s,"
                 f" gain {mu.get('gain', '?')}.")
    if run.get("placeholders"):
        L += ["", "## Placeholders (test run)", ""]
        L += [f"- {p['step']}: {p['what']}" for p in run["placeholders"]]
    if run.get("warnings"):
        L += ["", "## Warnings", ""] + [f"- {w}" for w in run["warnings"]]
    L += ["", "## Watch for", "",
          "- Every cut: no clipped word, no breath cut mid-way.",
          "- Captions readable over every graphic and b-roll insert.",
          "- Face never covered; full frame between blocks.",
          "- Sound and music levels in a real listen (Edits can't measure element gain).", "",
          "Reply with notes (I'll fix and send a new review) or **go** to export once."]
    (v / "review.md").write_text("\n".join(L) + "\n")
    print(v / "review.md")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    for c in ("status", "next", "review"):
        sp.add_parser(c).add_argument("video")
    p = sp.add_parser("init"); p.add_argument("video"); p.add_argument("--test", action="store_true")
    p = sp.add_parser("set"); p.add_argument("video"); p.add_argument("step"); p.add_argument("status")
    p.add_argument("--note"); p.add_argument("--force", action="store_true")
    p = sp.add_parser("pick"); p.add_argument("video"); p.add_argument("step"); p.add_argument("what")
    p = sp.add_parser("approve"); p.add_argument("video"); p.add_argument("--quote", required=True)
    a = ap.parse_args()
    globals()["cmd_" + a.cmd](a)


if __name__ == "__main__":
    main()
