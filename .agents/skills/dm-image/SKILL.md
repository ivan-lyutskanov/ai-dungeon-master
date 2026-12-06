---
name: dm-image
description: On-demand scene image generation — the host asks the DM for a picture of a scene, NPC, or moment; the DM composes the scene text, runs draw-scene.py, and reports the image path (or the persisted prompt path on failure). Use when the host wants an illustration; never auto-generate.
---

# dm-image (stub)

Scene images are purely per-request and never break play (decision: BUILD,
issue #16; v2 provider + prompt persistence in #23). There is NO session mode:
generate only when the host asks. Terminal-only play is always complete —
images degrade to a printed prompt at worst.

## On request

1. Compose the scene text from what just happened: concrete, visual, one
   scene per image (place, mood, lighting; NPCs in action). No dice math or
   bookkeeping in the prompt.
2. Run the script once:

       python3 scripts/draw-scene.py "The drowned pier in a lightning storm..."
       # or pipe a longer description:
       { echo "..."; } | python3 scripts/draw-scene.py --stdin

   Flags: `--campaign slug`, `--steps N` (1-8, default 4 — more steps, slower,
   slightly better), `--name scene`, `--provider cloudflare` (v2 default).
   `--width N`/`--height N` are accepted but have no effect on the Cloudflare
   provider (its FLUX schnell schema fixes the output size).
3. The script prints the image path
   (`ledger/campaigns/<campaign>/dm-media/<slug>.jpg`) — deliver that file to
   the table. Viewing is manual; never auto-open anything. The matching
   `<slug>.prompt.txt` next to it is the copyable prompt.

## Prompt is persisted FIRST (prompt-before-call)

The composed prompt (theme machinery below) is written to
`dm-media/<slug>.prompt.txt` before the provider is called. Every failure —
including missing setup — leaves that file and prints
`image prompt: <path>` on stdout: hand that prompt to the host to paste into
any other image tool. Only pure usage errors (empty text, unknown flags) leave
nothing.

## Style consistency

- The script prepends a style theme to every prompt. Default: the global
  `DEFAULT_THEME` (dark-fantasy oil painting) in the script.
- Per-campaign override: the host sets an `image_theme:` frontmatter key in
  `ledger/campaigns/<campaign>/preferences/campaign.md` (e.g.
  `image_theme: "bleak nautical watercolor"`). The script READS that file;
  the host (via the feedback skill) manages it — the DM never edits ledger
  preferences.

## Provider facts (v2: Cloudflare Workers AI, FLUX.1 [schnell])

- Optional feature: needs `CLOUDFLARE_ACCOUNT_ID` + `CLOUDFLARE_API_TOKEN` in
  `.env.local` (requirements-registry id `cloudflare-image`, bootstrap via
  /setup). The token goes only into the request Authorization header and is
  never printed.
- Free daily tier: free neurons, reset 00:00 UTC. Don't fire many requests in
  quick succession; one image per host ask.
- Model `@cf/black-forest-labs/flux-1-schnell`: REST accepts only `prompt` +
  `steps` (verified 2026-12-05); output size is Cloudflare-fixed, image is
  JPEG, extension always `.jpg`.

## Failures never break play

- Any failure after the prompt write prints one `image prompt: <path>` line on
  stdout (the deliverable — the DM hands it to the host for any image tool)
  plus one `image error: …` line on stderr, and exits 1. Report the prompt
  path as the deliverable, add the error in one line, and keep playing in text.
- Quota exhaustion (HTTP 429 or "insufficient" quota) fails fast with a clear
  `daily free quota used — resets 00:00 UTC` message — don't retry until after
  the reset.
- Transient failures (5xx, network) get ONE quick automatic retry — no manual
  re-run needed on the first blip.
- Missing config or any other failure is a single `image error: …` line, exit
  1. Text play is unconditional.
