# Research: Gemini media generation CLI — scene images + voice narration

> Design-provenance document: the features it fed shipped (see Status at the
> bottom); kept as the reference for deferred follow-ups and setup history.
> Research captured 2026-12-04 (Gemini research agent run by Ivan; full text
> recovered from https://share.gemini.google/TIc0JricGAkt).
> Relevant enhancement tickets: #16 (on-demand scene image generation),
> #15 (DM voice output / TTS). Connects to the /setup skill (#20): this is an
> external CLI tool + API key — exactly the `config`-type registry case.

## Summary

A `gemini-api` CLI can generate both media types the DM personas currently lack,
directly from shell commands during gameplay:

- **`gemini-api image`** — scene/character illustrations. Default model
  `gemini-nano-banana-2.1`, PNG output (JPEG via `--output-mime-type image/jpeg`).
  Supports image-to-image evolution: passing a previous image with `-i/--input`
  maintains visual consistency across time-of-day changes, combat states, or
  recurring NPCs — the key property for campaign-persistent art.
- **`gemini-api tts`** — narration and NPC dialogue. Default model
  `gemini-3.8-flash-tts`, 24 kHz mono `.wav`. Single-voice lines via `--voice`
  (named voices: Fenrir, Kore, Puck, Charon, Aoede, …) and `--style` /
  `--voice-prompt` for delivery control. Multi-speaker back-and-forth NPC
  conversations via `--multi-speaker` with `Speaker:` line prefixes.

Output behavior (both subcommands): write the generated file to `--out` and
print **only the output file path** to stdout; `--output-format json` yields
structured metadata (`path`, `mime_type`, `size_bytes`, …).

The CLI only **writes files** (`.png`/`.jpg`, `.wav`) to disk — playback and
transport are host concerns: `afplay`/`open` on local macOS; on a headless VPS
or chat bridge, save to a workspace dir (e.g. `./dm-media/`) and let the session
bridge deliver to players.

## Prerequisites & environment setup (as researched)

```bash
# install (⚠ curl|bash installer — a security-sensitive setup action:
# under the #20 ask-first rule, requires explicit host approval)
curl -fsSL https://raw.githubusercontent.com/google-gemini/gemini-api-cli/main/scripts/install.sh | bash

# key: env var GEMINI_API_KEY (→ .env.local via the #20 config-type registry entry)
export GEMINI_API_KEY="YOUR_API_KEY"

# verify + workspace dir
gemini-api whoami
mkdir -p ./dm-media
```

## Findings

### 1. Scene & character art (`gemini-api image`)

- Default model: `gemini-nano-banana-2.1`; default output PNG.
- JPEG alternative: `--output-mime-type image/jpeg`.
- Edit/evolve mode: `-i <previous-image>` keeps visual consistency (recurring
  NPCs, scene continuity).

```bash
gemini-api image "Dark moody RPG concept art of a dusty abandoned frontier
  ghost town at dusk, tumbleweeds, boarded saloon windows, dramatic rim light,
  no text" --out ./dm-media/ghost-town.png

# evolve: same scene at midnight, consistent composition
gemini-api image "Same ghost town at midnight under a pale full moon with
  faint green lanterns in the clocktower" \
  -i ./dm-media/ghost-town.png --out ./dm-media/ghost-town-midnight.png

# full flag list
gemini-api image --help
```

### 2. Narration & NPC dialogue (`gemini-api tts`)

- Default model: `gemini-3.8-flash-tts`; 24 kHz mono `.wav`.
- Voice control: `--voice` (e.g. Fenrir, Kore, Puck, Charon, Aoede) plus
  `--style` / `--voice-prompt`.
- Multi-speaker dialogue: `--multi-speaker`, lines formatted as `Speaker: text`.
- **Prompting rule:** the TTS model reads transcript text literally — keep
  acting directions and tone in `--style`/`--voice-prompt`, never embed stage
  directions (e.g. `"Whispering:"`) in the spoken text.

```bash
gemini-api tts "You push open the creaking saloon doors. Dust motes drift
  through shafts of amber light as spurs chime faintly from the back room." \
  --voice Fenrir --style "low, gravelly, measured RPG narrator" \
  --out ./dm-media/scene-01.wav

# NPC back-and-forth
gemini-api tts "Stranger: Nobody stays past sundown. Barkeep: Then buy a
  drink before the bell rings." --multi-speaker \
  --out ./dm-media/saloon-banter.wav

# full flag list
gemini-api tts --help
```

### 3. Playback & delivery (host-dependent)

- Local macOS console: `afplay ./dm-media/scene-01.wav`, `open ./dm-media/ghost-town.png`.
- Headless Linux VPS / SSH / chat bridge: write to a shared workspace dir
  (`./dm-media/`); the bridge attaches and delivers files to players.
  (Ivan's Telegram bridge already has file-attach delivery — natural fit.)

## Open questions for the design pass (feeds #15 / #16 grilling)

- Where does `gemini-api` come from (npm/pip/binary)? Install path via the
  /setup skill, ask-first.
- API key handling: `config`-type registry entry → `.env.local` (per #20
  decision record). Which key/env var name?
- Cost/quotas per generated asset; defaults worth pinning (resolution, length).
- Where generated media lives in the repo: per-campaign `dm-media/`
  (gitignored like `exports/`?) vs. a campaign `state/` subdir.
- Whether scene images attach to session notes / combat state for consistency
  tracking (the `-i` evolve workflow implies a "current scene image" pointer).

## Status

capture → research (**complete**) → grilling (**done**) → decision (**BUILD**) → built (**shipped 2026-12-05**)

- [x] Full research text recovered and captured (2026-12-04)
- [x] Folded into #15/#16 grilling; both shipped 2026-12-05 (#15 TTS via PR #21,
  #16 images via PR #22 — Pollinations v1, provider-agnostic; superseded
  2026-12-05 by #23: Pollinations removed, scene images now Cloudflare
  Workers AI FLUX.1 [schnell] with prompt persistence — this doc stays as
  background for a possible future paid-Gemini provider).
- Deferred follow-ups this doc still references: per-NPC voice casting
  (`--multi-speaker`) and image-to-image evolution (`-i`, the paid-Gemini
  consistency path). Free-tier facts verified 2026-12-05: TTS works on the
  Gemini free tier; all Gemini image models are 0 requests/day on free tier
  (see issue #15/#16 comments).
