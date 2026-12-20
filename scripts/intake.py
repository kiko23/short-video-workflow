#!/usr/bin/env python3
"""Intake: put a raw clip into a project's video folder, stage it for Edits, write run.json.

Usage: python3 scripts/intake.py PROJECT VIDEO SRC [SRC ...] [--force]

- PROJECT   folder name under projects/ (must exist; never created here)
- VIDEO     video folder name, e.g. 2026-12-01-upi-autopay
- SRC       raw clip(s); several clips are kept in the given order

Files are hard-linked (no extra disk) into projects/<p>/videos/<v>/raw/ and into
~/Movies/claude-edits/<p>/<v>/ (Edits is sandboxed to ~/Movies; symlinks are refused).
Falls back to a copy only if the source is on another volume.
"""
import argparse, json, os, shutil, subprocess, sys, datetime
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run as R  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
STAGE_ROOT = Path.home() / "Movies" / "claude-edits"
SUBDIRS = ["raw", "transcript", "audio", "graphics", "outputs"]


def link(src: Path, dst: Path) -> str:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        if os.path.samefile(src, dst):
            return "exists"
        dst.unlink()
    try:
        os.link(src, dst)
        return "hardlink"
    except OSError:  # cross-volume
        shutil.copy2(src, dst)
        return "copy"


def probe(path: Path) -> dict:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "format=duration,size:stream=index,codec_type,codec_name,profile,width,height,"
         "r_frame_rate,avg_frame_rate,nb_frames,pix_fmt,color_space,color_primaries,"
         "color_transfer,color_range,sample_rate,channels,bit_rate:stream_side_data=rotation",
         "-of", "json", str(path)],
        capture_output=True, text=True, check=True).stdout
    d = json.loads(out)
    v = next((s for s in d["streams"] if s["codec_type"] == "video"), None)
    a = next((s for s in d["streams"] if s["codec_type"] == "audio"), None)
    info = {"duration": round(float(d["format"]["duration"]), 3),
            "size_mb": round(int(d["format"]["size"]) / 1e6, 1)}
    if v:
        rot = 0
        for sd in v.get("side_data_list", []):
            if "rotation" in sd:
                rot = int(sd["rotation"])
        w, h = v["width"], v["height"]
        dw, dh = (h, w) if abs(rot) % 180 == 90 else (w, h)
        r = float(Fraction(v["r_frame_rate"]))
        avg = float(Fraction(v["avg_frame_rate"])) if v["avg_frame_rate"] != "0/0" else r
        hdr = v.get("color_transfer") in ("arib-std-b67", "smpte2084")
        info["video"] = {
            "codec": v["codec_name"], "profile": v.get("profile"),
            "coded": [w, h], "rotation": rot, "display": [dw, dh],
            "orientation": "vertical" if dh > dw else ("horizontal" if dw > dh else "square"),
            "fps": round(r, 3), "fps_avg": round(avg, 3),
            "vfr": abs(r - avg) / r > 0.01,
            "pix_fmt": v.get("pix_fmt"),
            "color": {k: v.get("color_" + k) for k in ("space", "primaries", "transfer", "range")},
            "hdr": hdr,
            "bitrate_mbps": round(int(v.get("bit_rate", 0)) / 1e6, 1),
        }
    if a:
        info["audio"] = {"codec": a["codec_name"], "rate": int(a["sample_rate"]),
                         "channels": a["channels"],
                         "bitrate_kbps": round(int(a.get("bit_rate", 0)) / 1e3)}
    return info


def canvas_for(clips: list) -> dict:
    """Edits canvas: aspect from the display orientation, frame rate snapped to 24/30/60."""
    v = clips[0]["probe"]["video"]
    aspect = {"vertical": "9:16", "horizontal": "16:9", "square": "1:1"}[v["orientation"]]
    fps = min((24, 30, 60), key=lambda f: abs(f - v["fps"]))
    return {"aspect": aspect, "frameRate": fps}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project"); ap.add_argument("video"); ap.add_argument("src", nargs="+")
    ap.add_argument("--force", action="store_true", help="overwrite an existing run.json")
    a = ap.parse_args()

    pdir = ROOT / "projects" / a.project
    if not (pdir / "style").is_dir():
        sys.exit(f"no project '{a.project}' (expected {pdir}/style). Run new-project first.")
    vdir = pdir / "videos" / a.video
    run_path = vdir / "run.json"
    if run_path.exists() and not a.force:
        sys.exit(f"{run_path} exists; pass --force to redo intake")
    for s in SUBDIRS:
        (vdir / s).mkdir(parents=True, exist_ok=True)
    stage = STAGE_ROOT / a.project / a.video
    stage.mkdir(parents=True, exist_ok=True)

    clips, warnings = [], []
    for i, s in enumerate(a.src):
        src = Path(s).expanduser().resolve()
        if not src.is_file():
            sys.exit(f"missing source: {src}")
        name = src.name if len(a.src) == 1 else f"{i + 1:02d}_{src.name}"
        raw = vdir / "raw" / name
        how_raw = link(src, raw)
        how_stage = link(raw, stage / name)
        info = probe(raw)
        if "video" not in info:
            sys.exit(f"{src.name}: no video stream")
        clips.append({"name": name, "source": str(src), "raw": str(raw.relative_to(ROOT)),
                      "staged": str(stage / name), "link": {"raw": how_raw, "stage": how_stage},
                      "probe": info})
        v = info["video"]
        if v["vfr"]:
            warnings.append(f"{name}: variable frame rate (avg {v['fps_avg']} vs {v['fps']}); "
                            "cut on timestamps, not frame numbers")
        if v["hdr"]:
            warnings.append(f"{name}: HDR ({v['color']['transfer']}); export is SDR bt709")
        if "audio" not in info:
            warnings.append(f"{name}: no audio stream")
        if "copy" in (how_raw, how_stage):
            warnings.append(f"{name}: copied (different volume), uses extra disk")

    if len({c["probe"]["video"]["orientation"] for c in clips}) > 1:
        warnings.append("clips have mixed orientation")

    run = {
        "project": a.project, "video": a.video,
        "created": datetime.datetime.now().isoformat(timespec="seconds"),
        "stage_dir": str(stage),
        "clips": clips,
        "duration": round(sum(c["probe"]["duration"] for c in clips), 3),
        "canvas": canvas_for(clips),
        "warnings": warnings,
        "steps": {**R.default_steps(R.pipeline({"project": a.project})), "intake": "done"},
        "platform": R.pipeline({"project": a.project})["platform"],
        "edits": {"project_id": None},
    }
    run_path.write_text(json.dumps(run, indent=1) + "\n")
    print(json.dumps({"run": str(run_path.relative_to(ROOT)), "duration": run["duration"],
                      "canvas": run["canvas"], "clips": [c["name"] for c in clips],
                      "warnings": warnings}, indent=1))


if __name__ == "__main__":
    main()
