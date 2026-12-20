---
name: compact-review
description: Inspect long project notes, saved connector text and browser or Edits screenshots efficiently. Use when resuming a video edit, auditing workflow notes or reviewing a set of saved frames.
---

Use scripts/compact.py from this skill folder. Run from the project directory. This is an on-demand helper. It never intercepts tools or sends files to another model.

- Run `python3 <script> text FILE 'topic'` for a literal case-insensitive search with original line numbers and surrounding lines. Supply a second query as needed. Open the original for exact text, missing context, conflicting instructions or high-stakes claims. Do not treat a short extract as a complete document. Do not pass credentials, raw chat transcripts or config secrets.
- For live browser work prefer targeted accessibility text. For saved QA frames use `python3 <script> frames OUTPUT.jpg INPUT.jpg ...` to create a numbered contact sheet at a maximum of half the original width and height per frame. Use an unused output name. Recheck originals for small text and exact framing.
- Use deterministic local checks for counts, timings, dimensions and comparisons. Leave judgement to the active model. Do not delegate or change the model without authorisation.
