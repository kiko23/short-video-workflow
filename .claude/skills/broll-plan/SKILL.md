---
name: broll-plan
description: Per-video step, planned together with graphics. Reads the cut transcript like an editor, finds the moments that earn a visual (real proof of a claim, a sarcastic or awkward beat, a named thing, a section change, an explanation), asks the user for any real screenshots or screen recordings the video needs, fills each moment from the b-roll library or sources/builds one, picks the presentation the moment needs (full-screen takeover, proof card, corner sticker, split stage, section breaker, meme beat), and places it in Edits with captions on top. Use for b-roll, real screenshots, screen recordings, cutaways, meme inserts, section breakers, or as part of edit-video.
---

# B-roll plan (one visual plan with graphics)

Input: `cuts.json` (`timeline_words`), `graphics/graphics.json`, the project's `style/style.md`
(b-roll section: tone, how often, which modes) and `brief.md`. Library and sourcing:
`.claude/skills/broll`. Studied examples: the project's `references/references.md` → B-roll.

**The rule over everything: an insert has to earn its place.** A video is allowed to have
no memes at all, and most serious stretches should have none. Being asked for b-roll doesn't
mean filling the video with it. If you can't quote the line and say in one sentence what the
insert adds that the face and captions don't, it doesn't go in. Forced inserts are worse than
no inserts (Dec 5 review: a Surprised Pikachu on a neutral line, dropped on top of the face,
"very forced").

## 1. Read the transcript like an editor
Read the whole cut transcript first, then list moments in `broll/plan.json`:
`{"at", "end", "kind", "line", "why", "want", "mode", "source"}`. `line` quotes the words,
`why` is the one sentence of reason. Kinds:

- **`proof`: a real thing the viewer should see to believe it.** The speaker names or claims
  something checkable: a rating or review count, a review, comment or tweet being read out, an
  article or headline, a number from a source, a website or app ("go to X"), a real product's
  screen or feature, their own design work, something on their screen. Show the **real
  thing** (screenshot, a scroll through the page, a screen recording) **while it's being said**.
  When the speaker reads text out, the card shows that text and the phrase being read is
  highlighted. This is the most valuable kind; look for it first.
- **`reaction`: a meme on a motivated beat.** Only where the speaker *made* a beat: sarcasm,
  irony, self-deprecation, an awkward moment they leaned into, an aside under their breath,
  a deliberate exaggeration or understatement ("lots and lots of times", "it's been 84
  years", "what can we do?"), a punchline, a setup that wants a reaction. The meme has to
  *mean* the same thing as the beat (a shrug for "what can we do?", Titanic's old Rose for
  "it's been 84 years"). A generic shock face on a plain sentence is noise. **No such beat →
  no meme**, and say so in the plan ("no sarcastic or awkward beats: no memes").
- `illustrate`: a concrete thing or person is named and seeing it helps (a dish, a city, a
  celebrity's photo as a small cut-out next to the name).
- `section`: the topic changes → section breaker (code-made).
- `explain`: a process or idea → explainer graphic (code-made), usually in the split stage.

Graphics blocks already cover lists and hooks: b-roll never fights a graphic for the same
seconds. Pacing comes from the project's style; never two reactions in a row, never a reaction
in the first line, and a talking stretch that's working can stay on the face.

## 2. Ask for what has to come from the user
Some proof can't be made or found by you: the user's own screen, their own product or client
work, a private page, a moment from their phone, a screenshot of something they saw. Before
building anything, write `broll/asks.md` and send it to the user:

```
## Real visuals this video needs
| # | At | Line | What to show | Who |
| 1 | 0:04 | "3.9 stars, 4,000 reviews" | Google Maps listing for <place>, rating visible | I can grab it: <url> |
| 2 | 0:41 | "my dashboard showed…" | your screen: the dashboard, scrolling to the chart | you: screen recording, 5–8 s |
| 3 | 1:10 | "this one comment said…" | the comment, full text readable | you: screenshot (I couldn't find it) |
## Ideas: real screenshots from the internet that would help
- 0:22 "everyone's switching to X": X's pricing page, scroll from plans to the price
```

- **You can capture public pages yourself** (a site, an app store listing, a public review, an
  article): load the page, take the screenshot or record a slow scroll, crop to the part that
  matters. Say which URL you used. Anything behind a login, or the user's own screen, is theirs
  to provide.
- **Suggest proof the user didn't think of**: wherever a claim would land harder with the real
  page behind it.
- **Never fake proof.** A review, a rating, a comment, a tweet, a real company's screen are only
  ever shown as captured, never mocked up or written by you. Code-made UI is fine for a concept
  ("an app that does X"), never presented as a real product.
- Real video: `run.py set V broll waiting --note "asks sent"` and end the turn; continue when
  the files arrive (they go to `~/Movies/claude-edits/_broll-inbox/`, then `broll.py inbox
  --category screen`). Moments the user skips are dropped, not replaced with something forced.
- Test run: list the asks in the plan, capture public pages yourself, mark the rest skipped.

## 3. Fill each moment
`broll.py find --q "<want>"` first; else source by the order in the broll skill. Proof is
category `screen` (captured pages, screenshots, screen recordings) or `own`. On real videos,
memes and illustrations get a 2–3 option shortlist on a sheet like the sfx cue sheet and the
user picks; on test runs pick placeholders yourself, and **placeholders follow the same rule**:
a test clip with no motivated beat gets no meme (test meme mechanics on a throwaway project,
not by forcing one into the edit). Anything `assets.py find` marks `adapt` (downloaded motion
backgrounds, overlays, textures, stock images) is adapted to this project's design system before
it is placed (assets skill, "Downloaded packs").

## 4. Mode: decided by what the moment needs
Ask: does the viewer need the face right now? Is the insert the punchline, or a comment beside
the speaker? Is it something to read?

| Mode | When | Edits |
|---|---|---|
| **full-screen takeover** | the insert *is* the beat: a meme punchline, a reaction clip, a scene that replaces the face for ≤ 2.5 s, often with its own sound | `addOverlay {scale: 1}` → `setTransform {fitMode: "fill", focusX, focusY}`; 16:9 sources get a vertical crop that keeps the action, never a soft half-empty frame. Vertical or ≥ 1080p-tall sources only |
| **meme beat** | a takeover whose own audio is the joke | as takeover, overlay volume on; needs a voice gap (the rough cut leaves the pause, or the meme replaces a line it punctuates) |
| **corner sticker** | a reaction *beside* the speaker, who keeps talking (a side-eye dog after an awkward line) | keyed alpha cut-out or GIF via **`addOverlay`** (never `addGif`: it ripples the main track), small, in a corner or the lower side, **off the face**, captions clear |
| **proof card** | a real screenshot/page while the speaker talks about it | screenshot or scroll recording as a card in the **lower half** (only when the framing leaves the lower half free of the face) or in the **split stage** (face in the window: the default for close talking-head framing, where any free-standing card lands on the face). Card PNG pre-placed on a 1080×1920 canvas → `addOverlay {scale 1}` → `setTransformKeyframes` slide in/out; highlight baked into the PNG (lime multiplied over the capture). Scroll video: `addOverlay {scale .8}` + `setMask {rectangle, cornerRadius .035}` + `setVolume 0`. Hold while it's discussed. Never over the face |
| split stage | inside a graphics block (face in the window) | `addOverlay {x: .5, y: .17, scale: .8}` over the stage; replaces a card for those seconds |
| section breaker | section | code-made 2 s render, `addOverlay {scale: 1}` + a sfx role `section` |
| top panel | **only** for a 16:9 proof/illustration that must stay with the face (a wide screen recording). **Never for memes**: a meme half over the face is neither a punchline nor a comment | `addOverlay {x: .5, y: .2, scale: 1}` |

## 5. Place (every insert)
1. `broll.py stage <id> V`.
2. `addOverlay …` (new overlays land on **top**, above the captions).
3. **Move it under the scrim and captions:** `moveToLayer {toLayer: 1}` (graphics layer) when
   that layer is free at those seconds; in a split block use `toLayer: 2` (the scrim's layer:
   the scrim is pushed up a layer and stays above). Overlaps resolve by pushing the *existing*
   element up a new layer, so place the lower element last onto the upper one's layer.
   A full-screen meme beat may hide the captions for its length if the meme carries its own text.
4. `trim` to the planned length (`in/out` from the library entry), mute unless it's a meme beat.
5. `tracks`: footage → stages / b-roll → scrim → captions → audio. Nothing above the captions.

## 6. QA
`captureFrame` at each insert's middle and ±0.2 s around its edges: captions readable, face
not covered by a sticker or proof card, face back when it ends, no black edges, sticker edges
clean, proof text readable at phone size. Then watch each insert in context and ask again:
does it land, or is it forced? Cut the ones that are forced. `run.json`: `steps.broll`,
inserts with ids, modes, times, and the asks with their answers.

## 7. After approval
Every clip used: `assets.py use <id> --project P --video V --role <kind>`; new code-made
graphics into the library (`broll.py ingest … --category graphic` + spec). Captured proof is
stored as `screen` with its URL and capture date; it's specific to one video, so tag it with
the video and don't offer it for reuse unless it's general (a homepage, an app listing).
