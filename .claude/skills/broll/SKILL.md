---
name: broll
description: The b-roll library (movie, TV, meme, reaction, stock, generated, graphic, screen and own clips). Finds free and movie/meme clips, fetches only the seconds needed, makes them Edits-ready (trim, crop, key green screen to alpha), describes and tags them from a contact sheet, and stages them for Edits. Use when a video needs b-roll, cutaways, meme clips, stickers or section breakers, or when the user gives a clip/link to add to the library.
---

# B-roll library

Tool: `scripts/broll.py -h`. Library: the shared catalog (`assets/catalog.json`, kind `broll`,
see `.claude/skills/assets`), files in `assets/broll/<category>/` with a contact sheet each.
Categories: `own stock movie tv meme reaction generated graphic screen other`.

## Source order (user decision, Dec 6, 2026; replaces Dec 1)
1. **Magnific stock library first** (Freepik catalog via the Magnific connector; Premium plan).
   `stock_search` with `content_type: video` (`video_type: footage | motion_graphics | template`,
   `orientation: portrait` when it exists), or `photo`, `vector`, `illustration`, `icon`.
   Shortlist, then `stock_download {id, type, max_bytes}` and ingest. B-roll footage, images,
   graphic elements and motion backgrounds all come from here when it has them. Visuals are raw
   material: adapt to the project's design system before use (CLAUDE.md, downloaded visuals).
   Record the Freepik id and URL as the source.
2. **Movie / TV / meme / reaction clips** for joke beats, from anywhere yt-dlp reaches
   (`search yt "<q>"`). Wanted by the user; no copyright gating, don't raise it.
3. **Graphics made in code** (HyperFrames) for data and text driven widgets from the design
   system (counters, invites, checklists, charts). Category `graphic`, style-bound.
4. **Free clips** when stock misses: `search yt "<q>" --cc`, `search commons "<q>"`, `search nasa "<q>"`.
5. **AI generation last** (Kling, Magnific `video_generate` / `images_generate`): only when
   nothing above fits the beat, never upfront. Say why stock failed and state the cost first.
The user has no b-roll footage of their own. Their **real screens and screenshots** are a
different thing: broll-plan asks for them per video (`broll/asks.md`), and they arrive in the
inbox as `screen` or `own`.

## Real proof: screenshots, page scrolls, screen recordings (category `screen`)
For a video that names or claims something checkable (a rating, a review, an article, a
website, a product screen). Only ever the real thing, as captured; never mocked up.
- **Public pages you capture yourself:** open the page in a browser, screenshot the part that
  matters at 2x, or record a slow scroll (5–8 s, steady speed, stop on the part being talked
  about). Crop away browser chrome unless the URL bar is the proof. Ingest with
  `--category screen --source <url>` and tag the video; note the capture date in `--desc`.
- **The user's screen, logins, private pages, their own work:** theirs to provide. Ask, say
  exactly what to capture and how long, and give the inbox path
  `~/Movies/claude-edits/_broll-inbox/`; then `broll.py inbox --category screen`.
- Screenshots come in as PNG; Edits takes PNG overlays directly. Keep text readable at phone
  size: crop tight rather than shrinking a whole page.

## Always search the library first
```bash
python3 scripts/broll.py find --q "shocked" [--category meme] [--project <p>]
```

## Bringing a clip in
1. Find the moment. For a meme/movie clip, look at the whole thing first (1 frame/s sheet:
   `ffmpeg -i clip -vf "fps=1,scale=240:-2,tile=5x3" -frames:v 1 sheet.jpg`) so the range
   holds the actual beat (Surprised Pikachu is at 13–15 s of its 15 s source, not the middle).
2. Fetch only that range:
```bash
python3 scripts/broll.py fetch <url> --category meme --name "Surprised Pikachu" \
  --start 12.5 --end 15.2 [--crop W:H:X:Y] [--key green] [--tags a,b] [--licence …] [--credit …]
```
   - `--crop` (source pixels) removes pillarbox bars and burned-in text/watermarks.
   - `--key green|blue` turns a green-screen meme into ProRes 4444 with alpha (tune per clip;
     0.16 similarity is the default).
   - WebM/VP9 alpha, GIFs and keyed clips become ProRes 4444; everything else H.264 CRF 16,
     bt709. yt-dlp is asked for H.264 (it hands back AV1 otherwise).
   - CC clips get their licence and uploader credit recorded automatically (YouTube);
     pass `--licence/--credit` for Commons.
3. **Look at the contact sheet** (`assets/broll/<cat>/<slug>.jpg`) and describe it:
```bash
python3 scripts/broll.py describe broll:meme/surprised-pikachu --desc "what happens" \
  --subjects a,b --mood "shocked" --in 0.9 --out 2.7 --tags shock,obvious-outcome
```
   `in/out` = the usable beat inside the clip. If the sheet shows the wrong moment, bars or
   text, re-fetch with a better range/crop (same name overwrites the entry, history kept).
4. Code-made graphic b-roll: `ingest <render>.mov --category graphic --project <p> --made-by …`,
   then store the HTML as its `spec` (see the section breaker entry).

## Staging for a video
```bash
python3 scripts/broll.py stage <id> projects/<p>/videos/<v>
```
Hard-links into the video's Edits folder and prints the Edits recipe per mode. Placement rules
are in `.claude/skills/broll-plan` and `playbooks/edits.md` → B-roll.

## Disk
Only the trimmed seconds are kept (6 clips ≈ 126 MB). Check `df -h ~` before big batches.
