#!/usr/bin/env python3
"""draw-scene.py — generate ONE scene image for a campaign (#16).

Takes a scene description (argument or stdin), composes it with a style theme
prefix, and fetches an image from an image-generation provider. Writes the
file into the campaign's `dm-media/` dir (created on demand, shared convention
with #15; gitignored) and prints ONLY the output path on stdout. Viewing is
manual — a device concern; nothing auto-opens.

FREE provider, NO KEY: the v1 provider is Pollinations.ai's Classic API
(anonymous, verified working 2026-12-05, issue #16). This script therefore
never reads `.env.local` and needs no bootstrap — unlike `speak-narration.py`,
nothing gates it. The anonymous tier throttles ~1 req/15 s and may carry a
Pollinations watermark/attribution; credit "image.pollinations.ai" if the
table asks. Usage:

    python3 scripts/draw-scene.py "The drowned pier in a lightning storm..." \
        [--campaign slug] [--width N] [--height N] [--seed N] [--name scene] \
        [--provider pollinations] [--stdin]

Defaults: campaign = active (`ledger/LEDGER.md`), size 768x432 (16:9, clamped
to Pollinations' 768x768 area cap), one file per invocation, name = timestamped
`scene-<ms>` (or --name, slugified). Scene text starting with `-` cannot be
passed positionally — use --stdin.

Theme (prompt-engineering style consistency — Pollinations has no
image-to-image): full prompt = THEME + ", " + scene text. Theme resolution:
1. per-campaign override: `image_theme:` frontmatter key in
   `ledger/campaigns/<campaign>/preferences/campaign.md` (host-managed
   preference; this script reads it, never writes it);
2. fallback: DEFAULT_THEME below — the global default for every campaign.
Seeds are unpinned by default (--seed available); style words carry the look.

Provider seam (keep it swappable — binding decision, issue #16): provider
knowledge lives ONLY in the `PROVIDERS` registry below. Each entry maps a
provider id to a request builder (pure function: prompt/width/height/seed in,
(url, params) out) — for Pollinations the URL-encoded prompt IS the request
path, so `params` is the query dict. Future entries: Cloudflare Workers AI,
paid Gemini (see docs/research/gemini-media-cli.md) — adding one is a dict
entry plus builder; the generic `build_request`/`fetch_image` never mention a
provider by name.

Failure discipline mirrors #15: any problem (rate limit, network, bad usage) →
one clear `image error: ...` line on stderr, exit 1, never breaks play. Before
that, transient fetch failures (throttling, 5xx, network/timeout, empty body)
retry transparently (RETRY_MAX tries spaced RETRY_WAIT_S apart — the anonymous
tier throttles ~1 req/15 s); deterministic 4xx client errors fail fast. When
the fetch still fails, the script degrades gracefully: the ready-made
Pollinations URL is the product, so it prints `image fallback: <url>` on STDOUT
(the deliverable the DM hands to the host to open in a browser) followed by the
`image error:` line on STDERR, and exits 1. Usage errors print no fallback URL.

Exit codes: 0 = image file written and path printed; 1 = error (fallback URL
may have been printed).
"""
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _ledger  # noqa: E402

ROOT = _ledger.ROOT
DEFAULT_THEME = (
    "dark fantasy oil painting, dramatic low-key lighting, muted earth tones, "
    "painterly concept art, no text, no watermark"
)  # global default style prefix; per-campaign override in campaign preferences
DEFAULT_PROVIDER = "pollinations"
DEFAULT_WIDTH = 768   # 16:9 default size (decision #4)
DEFAULT_HEIGHT = 432
AREA_CAP = 768 * 768  # Pollinations caps the canvas at 768x768 area
MIN_WIDTH = MIN_HEIGHT = 64
RETRY_WAIT_S = 15     # anonymous tier throttles ~1 req/15 s — space retries out
RETRY_MAX = 3         # total attempts: 1 initial + 2 spaced retries
FETCH_TIMEOUT_S = 120
MAX_PROMPT_CHARS = 1800  # keeps the GET url sane; Pollinations 4xxs longer ones


class ImageError(Exception):
    """One failure = one caller-facing line; never breaks play (issue #16)."""


# --------------------------------------------------------------- provider seam

def pollinations_request(prompt: str, width: int, height: int,
                         seed: Optional[int]) -> tuple:
    """(url, params) for one Pollinations Classic API image request.

    Anonymous, no key (issue #16). The URL-encoded prompt is the request path;
    params is the query dict. `quote(..., safe="")` also escapes `/`, `?`, `&`
    so no prompt text can alter the URL structure."""
    quoted = urllib.parse.quote(prompt, safe="")
    url = f"https://image.pollinations.ai/prompt/{quoted}"
    params = {"width": width, "height": height, "nologo": "true"}
    if seed is not None:
        params["seed"] = seed
    return url, params


# Registry is the ONLY provider knowledge in this script (see module docstring).
PROVIDERS = {
    "pollinations": {"request": pollinations_request},
    # future entries: "cloudflare": ..., "gemini-paid": ... (research: gemini-media-cli.md)
}


def build_request(scene_text: str, theme: str, provider: str, width: int,
                  height: int, seed: Optional[int]) -> tuple:
    """(url, params) for the composed prompt via the chosen provider's builder.
    Pure and generic: no provider names outside the PROVIDERS registry."""
    spec = PROVIDERS.get(provider)
    if spec is None:
        raise ImageError(
            f"unknown provider '{provider}' — known: {', '.join(sorted(PROVIDERS))}")
    return spec["request"](compose_prompt(scene_text, theme), width, height, seed)


def compose_prompt(scene_text: str, theme: Optional[str]) -> str:
    """Full prompt = theme prefix + ', ' + scene text. theme None → the global
    DEFAULT_THEME; the theme words carry the visual style (decision #3)."""
    return f"{theme if theme is not None else DEFAULT_THEME}, {scene_text}"


def _is_retryable_http(code: int) -> bool:
    """Only throttling and server-side errors are worth a 15 s wait; 4xx client
    errors are deterministic — fail fast into the fallback."""
    return code == 429 or code >= 500


def request_url(url: str, params: dict) -> str:
    """Compose the final GET url: query params urlencoded after the path."""
    return f"{url}?{urllib.parse.urlencode(params)}" if params else url


# --------------------------------------------------------------- theme loading

def load_theme(campaign: str) -> str:
    """Theme for one campaign: `image_theme` frontmatter key in the campaign's
    preferences/campaign.md, else DEFAULT_THEME. READ-ONLY — the host manages
    that file (feedback skill); this script never writes ledger files."""
    prefs = _ledger.LEDGER / "campaigns" / campaign / "preferences" / "campaign.md"
    if prefs.is_file():
        meta, _ = _ledger.load(prefs)
        theme = meta.get("image_theme")
        if isinstance(theme, str) and theme.strip():
            return theme.strip()
    return DEFAULT_THEME


# --------------------------------------------------------------- size helpers

def clamp_size(width: int, height: int) -> tuple:
    """Clamp to [MIN, AREA_CAP]: over-cap sizes scale down proportionally so
    the 16:9-style aspect survives; non-positives collapse to the minimum."""
    width = max(width, MIN_WIDTH)
    height = max(height, MIN_HEIGHT)
    if width * height > AREA_CAP:
        scale = (AREA_CAP / (width * height)) ** 0.5
        width = max(int(width * scale), MIN_WIDTH)
        height = max(int(height * scale), MIN_HEIGHT)
    return width, height


def ext_for_content_type(content_type: str) -> str:
    """File extension from an HTTP Content-Type header; anything unknown →
    .jpg (Pollinations' default). Strips parameters like '; charset=binary'."""
    base = (content_type or "").split(";")[0].strip().lower()
    known = {"image/jpeg": ".jpg", "image/png": ".png",
             "image/webp": ".webp", "image/gif": ".gif"}
    return known.get(base, ".jpg")


# --------------------------------------------------------------- path helpers

def media_dir(campaign: str) -> Path:
    """Per-campaign images dir (shared convention with #15)."""
    return _ledger.LEDGER / "campaigns" / campaign / "dm-media"


def safe_name(name: str) -> str:
    """'The drowned pier!' → 'the-drowned-pier' (filename-safe slug)."""
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug[:64] or "scene"


def scene_path(campaign: str, name: Optional[str], ext: str) -> Path:
    """One image per invocation: explicit --name or a timestamped default.
    Creates the campaign's dm-media/ dir on demand."""
    base = safe_name(name) if name else f"scene-{int(time.time() * 1000)}"
    d = media_dir(campaign)
    d.mkdir(parents=True, exist_ok=True)
    return d / f"{base}{ext}"


# --------------------------------------------------------------- fetching

def failure_category(exc: Exception) -> str:
    """Safe category string for a fetch failure. Response bodies are NEVER
    echoed (could carry anything); only the status code / short reason."""
    code = getattr(exc, "code", None)
    if code == 429:
        return "rate limited (HTTP 429) — anonymous tier throttles ~1 req/15 s"
    if code is not None:
        return f"HTTP {code}"
    reason = getattr(exc, "reason", None)
    if reason is not None:
        return f"network error ({reason})"
    return "network error"


def _urlopen(request, timeout=None):
    """Default network boundary — patch point for tests (no network in tests)."""
    return urllib.request.urlopen(request, timeout=timeout)


def fetch_image(url: str, params: dict, *, tries: Optional[int] = None,
                wait_s: int = RETRY_WAIT_S, timeout_s: int = FETCH_TIMEOUT_S,
                urlopen=None) -> tuple:
    """GET the image; return (body_bytes, content_type). Transient failures
    (throttling, 5xx, network/timeout, empty body) retry transparently, spaced
    `wait_s` apart (never sleeping after the last try); deterministic 4xx
    client errors fail fast. On exhaustion raise ImageError with a safe
    category AND a `fallback_url` attribute (the ready-made URL the host can
    open in a browser). `urlopen` is an injection seam for tests; defaults to
    the real network boundary."""
    tries = RETRY_MAX if tries is None else tries
    urlopen = _urlopen if urlopen is None else urlopen
    request = urllib.request.Request(request_url(url, params))
    last_exc = None
    for attempt in range(1, tries + 1):
        try:
            with urlopen(request, timeout=timeout_s) as resp:
                content_type = resp.headers.get_content_type()
                body = resp.read()
            if not body:
                raise urllib.error.URLError("empty response body")
            return body, content_type
        except (urllib.error.HTTPError, urllib.error.URLError,
                TimeoutError, OSError) as exc:
            last_exc = exc
            code = getattr(exc, "code", None)
            if code is not None and not _is_retryable_http(code):
                break  # deterministic failure — no point waiting 15 s twice
            if attempt < tries:
                print(f"image retry: attempt {attempt}/{tries} failed "
                      f"({failure_category(exc)}) — retrying in {wait_s}s",
                      file=sys.stderr)
                time.sleep(wait_s)
    err = ImageError(f"failed after {attempt} tries: "
                     f"{failure_category(last_exc)}")
    err.fallback_url = request_url(url, params)  # the URL IS the deliverable
    raise err


# --------------------------------------------------------------- generation

def generate(scene_text: str, campaign: str, *, theme: Optional[str] = None,
             provider: str = DEFAULT_PROVIDER, width: int = DEFAULT_WIDTH,
             height: int = DEFAULT_HEIGHT, seed: Optional[int] = None,
             name: Optional[str] = None, tries: Optional[int] = None,
             urlopen=None) -> Path:
    """Generate one scene image; write it into the campaign's dm-media/ dir
    and return its path. Raises ImageError on ANY failure. No provider
    knowledge outside the PROVIDERS registry; needs no key, reads no env."""
    if not scene_text.strip():
        raise ImageError("empty scene description — nothing to draw")
    prompt = compose_prompt(scene_text, theme)
    if len(prompt) > MAX_PROMPT_CHARS:
        raise ImageError(f"scene too long ({len(prompt)} chars — max {MAX_PROMPT_CHARS}); "
                         "trim the description")
    width, height = clamp_size(width, height)
    url, params = build_request(scene_text, theme, provider, width, height, seed)
    body, content_type = fetch_image(url, params, tries=tries, urlopen=urlopen)
    path = scene_path(campaign, name, ext_for_content_type(content_type))
    path.write_bytes(body)
    return path


# --------------------------------------------------------------- cli

VALUE_FLAGS = {"--campaign", "--width", "--height", "--seed", "--name",
               "--provider"}
INT_FLAGS = {"--width", "--height", "--seed"}
BARE_FLAGS = {"--stdin", "--help"}


def parse_args(args: list) -> tuple:
    """Split argv into (positional list, {flag: value}). Unknown --flags are
    rejected loudly; size/seed flags must be integers. Scene text starting
    with '-' cannot be passed positionally — use --stdin for that."""
    positional, flags, i = [], {}, 0
    while i < len(args):
        a = args[i]
        if a in VALUE_FLAGS:
            if i + 1 >= len(args):
                raise ImageError(f"{a} needs a value")
            if a in INT_FLAGS:
                try:
                    int(args[i + 1])
                except ValueError:
                    raise ImageError(f"{a} must be an integer, "
                                     f"got '{args[i + 1]}'") from None
            flags[a] = args[i + 1]
            i += 2
        elif a in BARE_FLAGS:
            flags[a] = True
            i += 1
        elif a.startswith("-"):
            raise ImageError(f"unknown flag '{a}' — see --help")
        else:
            positional.append(a)
            i += 1
    return positional, flags


def _int_flag(flags: dict, flag: str, default: Optional[int]) -> Optional[int]:
    """Value of an integer flag (already validated by parse_args). None default
    = flag unset (so --seed 0 stays a real pinned seed, not 'unpinned')."""
    return int(flags[flag]) if flag in flags else default


def main() -> int:
    args = sys.argv[1:]
    try:
        positional, flags = parse_args(args)
    except ImageError as exc:
        print(f"image error: {exc}", file=sys.stderr)
        return 1

    if flags.get("--help"):
        print(__doc__)
        return 0

    # scene text: positional argument, or --stdin / piped stdin
    if flags.get("--stdin") or (not positional and not sys.stdin.isatty()):
        scene_text = sys.stdin.read()
    elif positional:
        scene_text = " ".join(positional)
    else:
        print("usage: python3 scripts/draw-scene.py \"<scene description>\" "
              "[--campaign slug] [--width N] [--height N] [--seed N] "
              "[--name scene] [--provider pollinations] [--stdin]",
              file=sys.stderr)
        return 1

    try:
        campaign = flags.get("--campaign") or _ledger.active_campaign()
    except SystemExit as exc:
        print(f"image error: {exc}", file=sys.stderr)
        return 1
    if campaign not in {c for c, _ in _ledger.campaigns()}:
        print(f"image error: no campaign '{campaign}' — "
              "run scripts/list-campaigns.py", file=sys.stderr)
        return 1

    provider = flags.get("--provider") or DEFAULT_PROVIDER
    width = _int_flag(flags, "--width", DEFAULT_WIDTH)
    height = _int_flag(flags, "--height", DEFAULT_HEIGHT)
    seed = _int_flag(flags, "--seed", None)
    name = flags.get("--name")
    try:
        theme = load_theme(campaign)
        path = generate(scene_text, campaign, theme=theme, provider=provider,
                        width=width, height=height, seed=seed, name=name)
    except ImageError as exc:
        # graceful degradation: when the FETCH itself failed, the ready-made
        # URL IS the product — print it on stdout for the DM to hand over,
        # plus the one-line error on stderr. Usage errors print no URL.
        fallback_url = getattr(exc, "fallback_url", None)
        if fallback_url:
            print(f"image fallback: {fallback_url}")
        print(f"image error: {exc}", file=sys.stderr)
        return 1
    except (OSError, ValueError) as exc:
        # ledger reads / file writes must also fail as one line, never a traceback
        print(f"image error: {exc}", file=sys.stderr)
        return 1
    print(path)  # the ONLY success stdout: the image path (viewing is manual)
    return 0


if __name__ == "__main__":
    sys.exit(main())
