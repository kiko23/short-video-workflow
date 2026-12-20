#!/usr/bin/env python3
"""A project's vocabulary (style/vocabulary.json): Whisper hint + find-and-replace list.

Library (stdlib only, so every venv can import it):
    load(project_dir) -> dict | None
    prompt(vocab) -> str                      the initial_prompt for Whisper
    fix_text(text, vocab) -> str              replace in a caption / segment string
    fix_words(words, vocab) -> list[str]      replace in a word list, in place; a multi-word
                                              match becomes one word spanning their times

CLI:
    python3 scripts/vocab.py fix TRANSCRIPT.json --project projects/<p>   (rewrites in place)
    python3 scripts/vocab.py text "some caption" --project projects/<p>
"""
import json, re, sys
from pathlib import Path


def load(project):
    p = Path(project) / "style" / "vocabulary.json"
    if not p.exists():
        return None
    v = json.loads(p.read_text())
    v.setdefault("language", "en"); v.setdefault("hint", []); v.setdefault("replace", {})
    return v


def prompt(v):
    """Whisper copies the prompt's spelling and style. A disfluent prompt makes it write
    'uh'/'umm' out instead of tidying them away (Dec 5 test: 0 fillers with a plain or names-only
    prompt, 10 of 11 with this one). The hint names follow, so it spells them right."""
    p = "Umm, let me think like, hmm... Okay, here's what I'm, like, thinking. Uh, so, uh, I mean, you know."
    if v and v.get("hint"):
        p += " Umm, " + ", ".join(v["hint"]) + "."
    return p


def _rules(v):
    # longest source first, so "hicks field" wins over a one-word rule
    return sorted(((k.lower().split(), val) for k, val in (v or {}).get("replace", {}).items()),
                  key=lambda r: -len(r[0]))


def fix_text(text, v):
    for src, dst in _rules(v):
        pat = r"(?<![\w-])" + r"[\s]+".join(re.escape(s) for s in src) + r"(?![\w-])"
        text = re.sub(pat, lambda m: dst, text, flags=re.I)
    return text


def _norm(t):
    return re.sub(r"[^\w'-]", "", t.lower())


def fix_words(words, v, key="word"):
    """words: [{key, start, end, ...}]. Keeps leading space and trailing punctuation."""
    log, i = [], 0
    rules = _rules(v)
    while i < len(words):
        for src, dst in rules:
            n = len(src)
            seg = words[i:i + n]
            if len(seg) == n and [_norm(w[key]) for w in seg] == src:
                raw = seg[-1][key]
                first = seg[0][key]
                lead = first[: len(first) - len(first.lstrip())]
                tail = re.search(r"[^\w'-]*$", raw.strip()).group(0)
                old = " ".join(w[key].strip() for w in seg)
                merged = dict(seg[0], **{key: lead + dst + tail, "end": seg[-1]["end"]})
                words[i:i + n] = [merged]
                log.append(f'{old} → {dst} @{merged["start"]:.2f}')
                break
        i += 1
    return log


def fix_transcript(path, v):
    d = json.loads(Path(path).read_text())
    log = []
    for s in d.get("segments", []):
        log += fix_words(s.get("words", []), v)
        s["text"] = fix_text(s.get("text", ""), v)
    Path(path).write_text(json.dumps(d, indent=1, ensure_ascii=False) + "\n")
    return log


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["fix", "text"]); ap.add_argument("arg")
    ap.add_argument("--project", required=True)
    a = ap.parse_args()
    v = load(a.project)
    if not v:
        sys.exit(f"no style/vocabulary.json in {a.project}")
    if a.cmd == "fix":
        for line in fix_transcript(a.arg, v):
            print(line)
    else:
        print(fix_text(a.arg, v))
