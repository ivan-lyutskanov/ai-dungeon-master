#!/usr/bin/env python3
"""speak-narration.py — generate ONE DM voice clip (TTS) for a campaign (#15).

Takes a narration/dialogue block (argument or stdin), sends it to a TTS
provider, and writes a .wav into the campaign's `dm-media/` dir (created on
demand, alongside `exports/`; gitignored). Prints the output path on stdout —
playback is the host's concern; the DM persona attaches/delivers the file,
nothing auto-plays.

Optional feature: needs the `gemini-api` CLI on PATH + `GEMINI_API_KEY` in the
gitignored `.env.local` (requirements-registry id `gemini-media`, bootstrap via
the /setup skill). The game is fully playable without it. Usage:

    python3 scripts/speak-narration.py "You push open the creaking doors..." \
        [--campaign slug] [--voice Fenrir] [--style "low, measured"] \
        [--provider gemini] [--name my-clip] [--stdin]

Defaults: campaign = active (`ledger/LEDGER.md`), voice = `DM_TTS_VOICE` from
`.env.local` or the built-in narrator default, provider = `gemini`. One clip
per invocation — one narration block per call. Narration text that starts
with `-` is read as a flag; pass such text via `--stdin`.

Provider seam (keep it swappable — binding decision, issue #15): TTS provider
knowledge lives ONLY in the `PROVIDERS` registry below. Each entry maps a
provider id to its argv builder (pure function: text/output/voice/style in,
command list out) and the `.env.local` keys it needs. Adding a provider later
is one dict entry — no changes to env loading, path resolution, or error
handling. The generic `generate()` below never mentions a provider by name.
Text is always passed to the provider AFTER a `--` separator so narration can
never be mistaken for a provider flag.

Failure discipline: any problem (missing CLI/key, rate limit, network, bad
usage) → one clear line on stderr, exit 1. Provider stderr is NEVER echoed
verbatim (it could carry secrets in principle); failures are reported as a
recognized category or a bare exit code. Never corrupts play: the DM keeps
playing in text and reports the failure in one line.

Exit codes: 0 = clip written, 1 = error.
"""
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _ledger  # noqa: E402

ROOT = _ledger.ROOT
ENV_FILE = ROOT / ".env.local"
DEFAULT_VOICE = "Fenrir"          # named narrator voice (see docs/research/gemini-media-cli.md)
DEFAULT_PROVIDER = "gemini"
VOICE_ENV_KEY = "DM_TTS_VOICE"    # optional .env.local override for the default voice
CLIP_TIMEOUT_S = 180


# --------------------------------------------------------------- provider seam

def gemini_cmd(text: str, out_path: Path, voice: str, style: Optional[str]) -> list:
    """argv for one gemini-api tts call (writes out_path, prints only the path).
    `--` before the text: narration is never parsed as a provider flag."""
    argv = ["gemini-api", "tts", "--voice", voice, "--out", str(out_path)]
    if style:
        argv += ["--style", style]
    return argv + ["--", text]


# Registry is the ONLY provider knowledge in this script (see module docstring).
PROVIDERS = {
    "gemini": {"cmd": gemini_cmd, "env_keys": ["GEMINI_API_KEY"]},
}


# --------------------------------------------------------------- env loading

def _clean_env_value(value: str) -> str:
    """Strip surrounding quotes; a trailing ' # comment' applies only to
    UNQUOTED values (a quoted value's comment after the closing quote is
    also stripped)."""
    value = value.strip()
    if len(value) >= 2 and value[0] in "\"'":
        end = value.find(value[0], 1)
        if end != -1:
            return value[1:end]  # inside the closing quote
    if " #" in value:
        value = value.split(" #", 1)[0].rstrip()
    return value


def load_env_file(path: Path) -> dict:
    """Parse KEY=value lines into a dict. Missing file → {}. Values are never
    printed by this script — only loaded into the provider command's env."""
    if not path.is_file():
        return {}
    env = {}
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key, value = key.strip(), _clean_env_value(value)
        if key and not key.startswith("#"):
            env[key] = value
    return env


# --------------------------------------------------------------- path helpers

def media_dir(campaign: str) -> Path:
    """Per-campaign clips dir (shared convention with #16). Pure path helper —
    creation happens in resolve_clip_path, which is the documented entry."""
    return _ledger.LEDGER / "campaigns" / campaign / "dm-media"


def safe_name(name: str) -> str:
    """'Old Maren's warning!' → 'old-maren-s-warning' (filename-safe slug)."""
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug[:64] or "clip"


def resolve_clip_path(campaign: str, name: Optional[str]) -> Path:
    """One clip per invocation: explicit --name or a timestamped default.
    Creates the campaign's dm-media/ dir on demand."""
    base = safe_name(name) if name else f"tts-{int(time.time() * 1000)}"
    d = media_dir(campaign)
    d.mkdir(parents=True, exist_ok=True)
    return d / f"{base}.wav"


# --------------------------------------------------------------- generation

def generate(text: str, out_path: Path, *, provider: str, voice: str,
             style: Optional[str] = None,
             env_values: Optional[dict] = None) -> Path:
    """Run one TTS call; return out_path. Raises VoiceError on ANY failure.
    `env_values` is the pre-loaded .env.local mapping (main loads it once and
    passes it). No provider knowledge outside the PROVIDERS lookup; only the
    provider's declared env keys are handed to its subprocess."""
    if not text.strip():
        raise VoiceError("empty narration text — nothing to speak")
    spec = PROVIDERS.get(provider)
    if spec is None:
        raise VoiceError(f"unknown provider '{provider}' — known: {', '.join(sorted(PROVIDERS))}")
    if env_values is None:
        env_values = load_env_file(ENV_FILE)
    env = {**os.environ}
    for key in spec["env_keys"]:
        env[key] = env_values.get(key, "")
    missing = [k for k in spec["env_keys"] if not env.get(k)]
    if missing:
        raise VoiceError(
            f"{', '.join(missing)} not set in .env.local — TTS is an optional "
            "feature; bootstrap it with the /setup skill")
    argv = spec["cmd"](text, out_path, voice, style)
    try:
        proc = subprocess.run(argv, env=env, capture_output=True, text=True,
                              timeout=CLIP_TIMEOUT_S)
    except FileNotFoundError:
        raise VoiceError(f"CLI '{argv[0]}' not found on PATH — TTS is an optional "
                         "feature; bootstrap it with the /setup skill") from None
    except subprocess.TimeoutExpired:
        raise VoiceError(f"provider timed out after {CLIP_TIMEOUT_S}s — clip aborted") from None
    if proc.returncode != 0:
        raise VoiceError(f"provider '{provider}' failed "
                         f"({provider_failure_category(proc)})")
    if not out_path.is_file():
        raise VoiceError(f"provider reported success but wrote no file at {out_path}")
    return out_path


def provider_failure_category(proc) -> str:
    """Map a failed provider run to a safe category string. Raw provider
    stderr/stdout is deliberately NOT echoed — it could carry secrets."""
    blob = f"{proc.stderr or ''} {proc.stdout or ''}".lower()
    if "rate limit" in blob or "429" in blob or "resource_exhausted" in blob:
        return "rate limited — try again shortly"
    if "quota" in blob:
        return "quota exceeded"
    if "api key" in blob or "unauthenticated" in blob or "401" in blob or "403" in blob:
        return "authentication problem — check GEMINI_API_KEY in .env.local"
    return f"exit {proc.returncode}"


class VoiceError(Exception):
    """One failure = one caller-facing line; never breaks play (decision #9)."""


# --------------------------------------------------------------- cli

VALUE_FLAGS = {"--campaign", "--voice", "--style", "--name", "--provider"}
BARE_FLAGS = {"--stdin", "--help"}


def parse_args(args: list) -> tuple:
    """Split argv into (positional list, {flag: value}). Unknown --flags are
    rejected loudly; values are never validated here (providers own their
    semantics). Narration starting with '-' cannot be passed positionally —
    use --stdin for that."""
    positional, flags, i = [], {}, 0
    while i < len(args):
        a = args[i]
        if a in VALUE_FLAGS:
            if i + 1 >= len(args):
                raise VoiceError(f"{a} needs a value")
            flags[a] = args[i + 1]
            i += 2
        elif a in BARE_FLAGS:
            flags[a] = True
            i += 1
        elif a.startswith("-"):
            raise VoiceError(f"unknown flag '{a}' — see --help")
        else:
            positional.append(a)
            i += 1
    return positional, flags


def main() -> int:
    args = sys.argv[1:]
    try:
        positional, flags = parse_args(args)
    except VoiceError as exc:
        print(f"voice error: {exc}", file=sys.stderr)
        return 1

    if flags.get("--help"):
        print(__doc__)
        return 0

    # text: positional argument, or --stdin / piped stdin
    if flags.get("--stdin") or (not positional and not sys.stdin.isatty()):
        text = sys.stdin.read()
    elif positional:
        text = " ".join(positional)
    else:
        print("usage: python3 scripts/speak-narration.py \"<narration text>\" "
              "[--campaign slug] [--voice NAME] [--style \"...\"] [--name clip] "
              "[--provider gemini] [--stdin]", file=sys.stderr)
        return 1

    provider = flags.get("--provider") or DEFAULT_PROVIDER
    try:
        campaign = flags.get("--campaign") or _ledger.active_campaign()
    except SystemExit as exc:
        print(f"voice error: {exc}", file=sys.stderr)
        return 1
    if campaign not in {c for c, _ in _ledger.campaigns()}:
        print(f"voice error: no campaign '{campaign}' — run scripts/list-campaigns.py",
              file=sys.stderr)
        return 1
    env_values = load_env_file(ENV_FILE)
    voice = flags.get("--voice") or env_values.get(VOICE_ENV_KEY) or DEFAULT_VOICE
    style = flags.get("--style")
    out_path = resolve_clip_path(campaign, flags.get("--name"))
    try:
        generate(text, out_path, provider=provider, voice=voice, style=style,
                 env_values=env_values)
    except VoiceError as exc:
        print(f"voice error: {exc}", file=sys.stderr)
        return 1
    except (OSError, ValueError) as exc:
        # env/ledger reads and file writes must also fail as one line, not a traceback
        print(f"voice error: {exc}", file=sys.stderr)
        return 1
    print(out_path)  # the ONLY stdout: the clip path (playback is manual)
    return 0


if __name__ == "__main__":
    sys.exit(main())
