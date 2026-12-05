# Research: Gemini media generation CLI — scene images + voice narration

> Research captured 2026-12-04 (supplied by Ivan from a Gemini research agent run;
> **partial capture — the pasted output lost its command examples**, marked below).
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

The CLI only **writes files** (`.png`/`.jpg`, `.wav`) to disk — playback and
transport are host concerns: `afplay`/`open` on local macOS; on a headless VPS
or chat bridge, save to a workspace dir (e.g. `./dm-media/`) and let the session
bridge deliver to players.

## Findings

### 1. Scene & character art (`gemini-api image`)

- Default model: `gemini-nano-banana-2.1`; default output PNG.
- JPEG alternative: `--output-mime-type image/jpeg`.
- Edit/evolve mode: `-i <previous-image>` keeps visual consistency (recurring
  NPCs, scene continuity).
- *GAP: full flag list + example invocations lost in capture.*

### 2. Narration & NPC dialogue (`gemini-api tts`)

- Default model: `gemini-3.8-flash-tts`; 24 kHz mono `.wav`.
- Voice control: `--voice` (e.g. Fenrir, Kore, Puck, Charon, Aoede) plus
  `--style` / `--voice-prompt`.
- Multi-speaker dialogue: `--multi-speaker`, lines formatted as `Speaker: text`.
- *GAP: full flag list + example invocations lost in capture.*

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

capture → **research (partial)** → grilling (per ticket) → decision → build

- [ ] Ivan supplies the full research output (command examples/flags)
- [ ] Fold into #16 (images) and #15 (TTS) grilling when those tickets activate
