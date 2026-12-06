---
name: dm-voice
description: Opt-in DM voice output (TTS) — voice narration and NPC dialogue as .wav clips during a session. Use when the host asks for voice for a session, or to mute/unmute or "say that again" while voice is on.
---

# dm-voice (stub)

Voice is opt-in per session and never breaks play (decision: BUILD, issue #15).
The game is text-only by default.

## Opt-in (session-level, never campaign-level or global)

1. Host says something like "use voice for this session" → set `voice: true`
   in `state/session.md` frontmatter (ledger write zone: `state/`). Confirm in
   one line. Without the flag (or with `voice: false`), stay silent.
2. The flag dies with the session: the next `start-session` reads it from
   `state/session.md`; `end-session`'s state rewrite naturally drops it.

## While voice is on

- Each narration/dialogue block you produce is also spoken. One clip per
  block — call the script once per block:

      python3 scripts/speak-narration.py "You push open the creaking doors..."
      # or pipe a longer block:  { echo "..."; } | python3 scripts/speak-narration.py --stdin

  The script prints the clip path (`ledger/campaigns/<campaign>/dm-media/*.wav`);
  attach/deliver that file to the table. Playback is manual — never auto-play.
- **Scope of speech: narrative + NPC dialogue ONLY.** Rules text, rolls, and
  bookkeeping stay silent.
- The TTS model speaks text **verbatim** — put acting directions in
  `--style "whispered urgently"`, never inside the spoken text.
- Default narrator voice (v1: one voice for everything): `--voice` flag or
  `DM_TTS_VOICE` in `.env.local` (default `Fenrir`). Per-NPC casting with
  batched `--multi-speaker` is a documented follow-up, not v1.

## Mid-session controls

- "mute" → `voice: false` in `state/session.md` frontmatter; "unmute" → `true`.
- "say that again" → re-run the script with the last block's text (new clip,
  same words) and deliver it.

## Failures never break play

- Script fails (missing CLI/key, rate limit, offline): it prints one
  `voice error: …` line and exits 1. Report it in one line, keep playing in
  text. Text output is unconditional.
- Requirements missing on this machine? Point at `/setup` (registry feature
  `gemini-media`); the game goes on without voice.
