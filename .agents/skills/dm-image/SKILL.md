---
name: dm-image
description: On-demand scene image generation — the host asks the DM for a picture of a scene, NPC, or moment; the DM composes the scene text, runs draw-scene.py, and reports the image path (or a fallback URL on failure). Use when the host wants an illustration; never auto-generate.
---

# dm-image (stub)

Scene images are purely per-request and never break play (decision: BUILD,
issue #16). There is NO session mode: generate only when the host asks.
Terminal-only play is always complete — images are an overlay.

## On request

1. Compose the scene text from what just happened: concrete, visual, one
   scene per image (place, mood, lighting; NPCs in action). No dice math or
   bookkeeping in the prompt.
2. Run the script once:

       python3 scripts/draw-scene.py "The drowned pier in a lightning storm..."
       # or pipe a longer description:
       { echo "..."; } | python3 scripts/draw-scene.py --stdin

   Flags: `--campaign slug`, `--width N`/`--height N` (default 768x432,
   16:9), `--seed N` (rarely needed), `--name scene`, `--provider
   pollinations` (v1 default).
3. The script prints the image path
   (`ledger/campaigns/<campaign>/dm-media/<slug>.jpg|png`) — deliver that
   file to the table. Viewing is manual; never auto-open anything.

## Style consistency

- The script prepends a style theme to every prompt. Default: the global
  `DEFAULT_THEME` (dark-fantasy oil painting) in the script.
- Per-campaign override: the host sets an `image_theme:` frontmatter key in
  `ledger/campaigns/<campaign>/preferences/campaign.md` (e.g.
  `image_theme: "bleak nautical watercolor"`). The script READS that file;
  the host (via the feedback skill) manages it — the DM never edits ledger
  preferences.
- Seeds are unpinned by default — the theme words carry the look; pinned
  seeds would collapse composition variety.

## Provider facts (v1: Pollinations Classic API)

- Free, anonymous, no key, no /setup bootstrap — nothing gates this script.
- The anonymous tier throttles ~1 request/15 s: the script already waits and
  retries transparently (2 spaced retries); don't fire multiple requests in
  quick succession.
- Images may carry a Pollinations watermark; credit `image.pollinations.ai`
  if the table asks.

## Failures never break play

- After the spaced retries fail, the script prints one
  `image fallback: https://image.pollinations.ai/...` line (the ready-made
  URL — hand it to the host to open in a browser) plus one `image error: …`
  line, and exits 1. Report the fallback URL as the deliverable, add the
  error in one line, and keep playing in text.
- Any other failure is a single `image error: …` line, exit 1 — report it in
  one line and move on. Text play is unconditional.
