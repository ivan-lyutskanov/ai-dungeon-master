#!/usr/bin/env python3
"""draw-scene.py — generate ONE scene image for a campaign (#16, v2 in #23).

Takes a scene description (argument or stdin), composes it with a style theme
prefix, and sends it to an image-generation provider. Writes the image into
the campaign's `dm-media/` dir (created on demand, shared convention with #15;
gitignored) and prints ONLY the output path on stdout. Viewing is manual — a
device concern; nothing auto-opens.

Provider (v2, issue #23): Cloudflare Workers AI, model
`@cf/black-forest-labs/flux-1-schnell` (FLUX.1 [schnell], free daily tier —
free neurons reset 00:00 UTC). Optional feature: needs `CLOUDFLARE_ACCOUNT_ID`
+ `CLOUDFLARE_API_TOKEN` in the gitignored `.env.local` (requirements-registry
id `cloudflare-image`, bootstrap via the /setup skill). The token is used ONLY
as the request `Authorization: Bearer` header and is NEVER printed — error
paths report a status code or a category, never a response body or header.
Usage:

    python3 scripts/draw-scene.py "The drowned pier in a lightning storm..." \
        [--campaign slug] [--width N] [--height N] [--steps N] [--name scene] \
        [--provider cloudflare] [--stdin]

Prompt-before-call (binding decision, #23): the composed prompt is written to
`dm-media/<slug>.prompt.txt` and its path is printed BEFORE the provider call.
EVERY non-usage failure — including "haven't set up Cloudflare yet" — leaves
that copyable prompt file behind and prints `image prompt: <path>` on stdout
(the deliverable the DM hands to the host to paste into any other image tool),
followed by one `image error: ...` line on stderr, exit 1. Pure usage errors
(empty scene text, unknown flags, unknown provider, out-of-range steps) persist
nothing.

Defaults: campaign = active (`ledger/LEDGER.md`); size 1024x576 (16:9) kept as
the clamped client-side default — NOTE: Cloudflare's FLUX schnell REST schema
(verified 2026-12-05) accepts only `prompt` + `steps` and fixes the output
size, so `--width/--height` are retained for the provider seam and clamped
locally but are NOT sent to Cloudflare. `--steps` defaults to 4 (range 1-8,
per the model schema). One prompt+image pair per invocation, name = timestamped
`scene-<ms>` (or --name, slugified); image extension is always `.jpg` (FLUX
schnell returns JPEG). Scene text starting with `-` cannot be passed
positionally — use --stdin.

Theme (prompt-engineering style consistency): full prompt = THEME + ", " +
scene text. Theme resolution: 1. per-campaign override: `image_theme:`
frontmatter key in `ledger/campaigns/<campaign>/preferences/campaign.md`
(host-managed preference; this script reads it, never writes it); 2. fallback:
DEFAULT_THEME below — the global default for every campaign.

Provider seam (keep it swappable — binding decisions #16/#23): provider
knowledge lives ONLY in the `PROVIDERS` registry below. Each entry maps a
provider id to a request builder (pure: prompt/width/height/steps/creds in,
(url, body, headers) out), a response parser (raw response bytes in, image
bytes out), the file extension it produces, and the `.env.local` keys it
needs. Adding a provider later is one dict entry — no changes to env loading,
prompt persistence, retry, or error handling. The generic `generate`/
`fetch_image` code never mentions a provider by name.

Failure discipline mirrors #15: any problem → one clear `image error: ...`
line on stderr, exit 1, never breaks play. Transient failures (5xx status,
network/timeout, empty body) get ONE quick retry; quota-exhaustion-style
failures (HTTP 429, or "insufficient" quota in the error body) fail fast with
a clear daily-quota message. Response bodies are NEVER echoed (they could
carry anything); only the status code / short reason reaches the error line.

Exit codes: 0 = image file written and path printed; 1 = error (prompt path
may have been printed on stdout).
"""
import base64
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _ledger  # noqa: E402

ROOT = _ledger.ROOT
ENV_FILE = ROOT / ".env.local"
DEFAULT_THEME = (
    "dark fantasy oil painting, dramatic low-key lighting, muted earth tones, "
    "painterly concept art, no text, no watermark"
)  # global default style prefix; per-campaign override in campaign preferences
DEFAULT_PROVIDER = "cloudflare"
DEFAULT_WIDTH = 1024  # 16:9 default size — client-side only, see module docstring
DEFAULT_HEIGHT = 576
MIN_WIDTH = MIN_HEIGHT = 64
AREA_CAP = 1024 * 1024  # generic client-side sanity clamp, retained for the seam
DEFAULT_STEPS = 4       # model schema default (max 8)
STEPS_MIN, STEPS_MAX = 1, 8
RETRY_WAIT_S = 2        # single QUICK retry (transient only — no long backoff)
RETRY_MAX = 2           # total attempts: 1 initial + 1 retry (binding decision)
FETCH_TIMEOUT_S = 180
MAX_PROMPT_CHARS = 1800  # model cap is 2048; keep headroom for the theme prefix
QUOTA_MESSAGE = ("daily free quota used — resets 00:00 UTC; "
                 "the persisted prompt is ready for any image tool")


class ImageError(Exception):
    """One failure = one caller-facing line; never breaks play (issue #16)."""


# --------------------------------------------------------------- provider seam

def cloudflare_request(prompt: str, width: int, height: int, steps: int,
                       creds: dict) -> tuple:
    """(url, body, headers) for one Cloudflare Workers AI run request.

    FLUX.1 [schnell] REST schema (verified 2026-12-05, docs + schema-input.json)
    accepts ONLY `prompt` and `steps` — `width`/`height` are accepted here for
    seam compatibility and deliberately NOT sent (the schema has
    additionalProperties: false; the model fixes its output size). The token
    lives only in the Authorization header; `width`/`height` are unused."""
    account = creds["CLOUDFLARE_ACCOUNT_ID"]
    url = (f"https://api.cloudflare.com/client/v4/accounts/{account}"
           f"/ai/run/@cf/black-forest-labs/flux-1-schnell")
    body = json.dumps({"prompt": prompt, "steps": steps}).encode("utf-8")
    headers = {"Authorization": f"Bearer {creds['CLOUDFLARE_API_TOKEN']}",
               "Content-Type": "application/json"}
    return url, body, headers


def cloudflare_parse(payload: bytes) -> bytes:
    """Image bytes from one Cloudflare REST response body.

    Shape (verified 2026-12-05): {"success": bool, "errors": [...],
    "result": {"image": "<base64 JPEG>"}}. The JSON is parsed but NEVER
    echoed — only a bare category on failure."""
    try:
        data = json.loads(payload.decode("utf-8"))
        image_b64 = data["result"]["image"]
    except (ValueError, KeyError, TypeError, UnicodeDecodeError):
        # some API failures arrive as HTTP 200 with success:false — check for
        # a quota-shaped message before calling it an unexpected shape
        if b"insufficient" in payload or b"quota" in payload.lower():
            raise ImageError(QUOTA_MESSAGE) from None
        raise ImageError("provider returned no usable image "
                         "(unexpected response shape)") from None
    try:
        return base64.b64decode(image_b64)
    except (ValueError, TypeError):
        raise ImageError("provider returned no usable image "
                         "(undecodable image payload)") from None


# Registry is the ONLY provider knowledge in this script (see module docstring).
PROVIDERS = {
    "cloudflare": {
        "request": cloudflare_request,
        "parse": cloudflare_parse,
        "ext": ".jpg",  # FLUX schnell returns JPEG — no content sniffing
        "env_keys": ["CLOUDFLARE_ACCOUNT_ID", "CLOUDFLARE_API_TOKEN"],
    },
    # future entries: paid Gemini (research: docs/research/gemini-media-cli.md)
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
    printed by this script — only used for the provider request headers."""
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


def compose_prompt(scene_text: str, theme: Optional[str]) -> str:
    """Full prompt = theme prefix + ', ' + scene text. theme None → the global
    DEFAULT_THEME; the theme words carry the visual style."""
    return f"{theme if theme is not None else DEFAULT_THEME}, {scene_text}"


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
    """Client-side sanity clamp to [MIN, AREA_CAP]: over-cap sizes scale down
    proportionally so the 16:9-style aspect survives; non-positives collapse to
    the minimum. Retained for the provider seam — the current provider gets no
    dimensions at all."""
    width = max(width, MIN_WIDTH)
    height = max(height, MIN_HEIGHT)
    if width * height > AREA_CAP:
        scale = (AREA_CAP / (width * height)) ** 0.5
        width = max(int(width * scale), MIN_WIDTH)
        height = max(int(height * scale), MIN_HEIGHT)
    return width, height


# --------------------------------------------------------------- path helpers

def media_dir(campaign: str) -> Path:
    """Per-campaign images dir (shared convention with #15)."""
    return _ledger.LEDGER / "campaigns" / campaign / "dm-media"


def safe_name(name: str) -> str:
    """'The drowned pier!' → 'the-drowned-pier' (filename-safe slug)."""
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug[:64] or "scene"


def scene_pair(campaign: str, name: Optional[str]) -> tuple:
    """One prompt+image pair per invocation: explicit --name or a timestamped
    default. Same-slug side-by-side pairing (decision #7):
    <base>.prompt.txt → <base><ext>. Creates the campaign's dm-media/ dir
    on demand; returns (prompt_path, image_path)."""
    base = safe_name(name) if name else f"scene-{int(time.time() * 1000)}"
    d = media_dir(campaign)
    d.mkdir(parents=True, exist_ok=True)
    return d / f"{base}.prompt.txt", d / base


# --------------------------------------------------------------- fetching

def _is_quota_failure(code: Optional[int], body: bytes) -> bool:
    """Quota-exhaustion-style failures fail fast (no retry): HTTP 429, or an
    'insufficient' quota marker in the error body. The body itself is NEVER
    echoed — only its role is detected."""
    if code == 429:
        return True
    return bool(body) and b"insufficient" in body.lower()


def failure_category(exc: Exception) -> str:
    """Safe category string for a fetch failure. Response bodies are NEVER
    echoed (could carry anything); only the status code / short reason."""
    code = getattr(exc, "code", None)
    if code is not None:
        return f"HTTP {code}"
    reason = getattr(exc, "reason", None)
    if reason is not None:
        return f"network error ({reason})"
    return "network error"


def _urlopen(request, timeout=None):
    """Default network boundary — patch point for tests (no network in tests)."""
    return urllib.request.urlopen(request, timeout=timeout)


def fetch_image(request, *, tries: Optional[int] = None,
                wait_s: int = RETRY_WAIT_S, timeout_s: int = FETCH_TIMEOUT_S,
                urlopen=None) -> bytes:
    """POST the prepared request; return the raw response body bytes. Transient
    failures (5xx, network/timeout, empty body) get ONE quick retry; quota
    failures (429 / 'insufficient' in the error body) and other deterministic
    4xx fail fast. On exhaustion raise ImageError with a safe category. The
    request (and its Authorization header) is never printed; `urlopen` is an
    injection seam for tests, defaulting to the real network boundary."""
    tries = RETRY_MAX if tries is None else tries
    urlopen = _urlopen if urlopen is None else urlopen
    last_exc = None
    for attempt in range(1, tries + 1):
        try:
            with urlopen(request, timeout=timeout_s) as resp:
                payload = resp.read()
            if not payload:
                raise urllib.error.URLError("empty response body")
            return payload
        except (urllib.error.HTTPError, urllib.error.URLError,
                TimeoutError, OSError) as exc:
            last_exc = exc
            code = getattr(exc, "code", None)
            err_body = b""
            if code is not None:
                try:
                    err_body = exc.read() or b""
                except Exception:
                    err_body = b""
            if _is_quota_failure(code, err_body):
                raise ImageError(QUOTA_MESSAGE) from None
            if code is not None and code < 500:
                break  # deterministic 4xx — no point retrying
            if attempt < tries:
                print(f"image retry: attempt {attempt}/{tries} failed "
                      f"({failure_category(exc)}) — retrying in {wait_s}s",
                      file=sys.stderr)
                time.sleep(wait_s)
    raise ImageError(f"failed after {attempt} tries: "
                     f"{failure_category(last_exc)}")


# --------------------------------------------------------------- generation

def generate(scene_text: str, campaign: str, *, theme: Optional[str] = None,
             provider: str = DEFAULT_PROVIDER, width: int = DEFAULT_WIDTH,
             height: int = DEFAULT_HEIGHT, steps: int = DEFAULT_STEPS,
             name: Optional[str] = None, env_values: Optional[dict] = None,
             urlopen=None) -> Path:
    """Generate one scene image; write it into the campaign's dm-media/ dir
    and return its path. Raises ImageError on ANY failure.

    Prompt-before-call: the composed prompt file is written BEFORE any
    provider/config work beyond pure usage validation — every later failure
    still leaves the copyable prompt behind. Usage errors (empty text, unknown
    provider, out-of-range steps, oversized prompt) persist nothing. No
    provider knowledge outside the PROVIDERS registry; only the provider's
    declared env keys are looked up and only those reach the request."""
    if not scene_text.strip():
        raise ImageError("empty scene description — nothing to draw")
    if not STEPS_MIN <= steps <= STEPS_MAX:
        raise ImageError(f"--steps must be {STEPS_MIN}-{STEPS_MAX}, "
                         f"got {steps}")
    spec = PROVIDERS.get(provider)
    if spec is None:
        raise ImageError(f"unknown provider '{provider}' — "
                         f"known: {', '.join(sorted(PROVIDERS))}")
    prompt = compose_prompt(scene_text, theme)
    if len(prompt) > MAX_PROMPT_CHARS:
        raise ImageError(f"scene too long ({len(prompt)} chars — max {MAX_PROMPT_CHARS}); "
                         "trim the description")
    width, height = clamp_size(width, height)

    # prompt persisted FIRST — the deliverable survives every later failure
    prompt_path, image_path = scene_pair(campaign, name)
    prompt_path.write_text(prompt + "\n")

    try:
        if env_values is None:
            env_values = load_env_file(ENV_FILE)
        creds = {k: env_values.get(k, "") for k in spec["env_keys"]}
        missing = [k for k in spec["env_keys"] if not creds[k]]
        if missing:
            raise ImageError(
                f"{', '.join(missing)} not set in .env.local — scene images are "
                "an optional feature; bootstrap it with the /setup skill")
        url, body, headers = spec["request"](prompt, width, height, steps, creds)
        request = urllib.request.Request(url, data=body, headers=headers,
                                         method="POST")
        payload = fetch_image(request, urlopen=urlopen)
        image_path = image_path.with_suffix(spec["ext"])
        image_path.write_bytes(spec["parse"](payload))
    except (ImageError, OSError, ValueError) as exc:
        # every failure past the prompt write degrades to prompt-only output:
        # attach the prompt path so the CLI can print the copyable deliverable
        exc.prompt_path = prompt_path
        raise
    return image_path


# --------------------------------------------------------------- cli

VALUE_FLAGS = {"--campaign", "--width", "--height", "--steps", "--name",
               "--provider"}
INT_FLAGS = {"--width", "--height", "--steps"}
BARE_FLAGS = {"--stdin", "--help"}


def parse_args(args: list) -> tuple:
    """Split argv into (positional list, {flag: value}). Unknown --flags are
    rejected loudly; size/steps flags must be integers. Scene text starting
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
    = flag unset."""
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
              "[--campaign slug] [--width N] [--height N] [--steps N] "
              "[--name scene] [--provider cloudflare] [--stdin]",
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
    steps = _int_flag(flags, "--steps", DEFAULT_STEPS)
    name = flags.get("--name")
    env_values = load_env_file(ENV_FILE)
    try:
        theme = load_theme(campaign)
        path = generate(scene_text, campaign, theme=theme, provider=provider,
                        width=width, height=height, steps=steps, name=name,
                        env_values=env_values)
    except (ImageError, OSError, ValueError) as exc:
        # graceful degradation: the persisted prompt IS the deliverable —
        # print its path on stdout (the host pastes it into any other image
        # tool), plus the one-line error on stderr. Usage errors print nothing.
        # env/ledger reads and file writes must also fail as one line, never
        # a traceback.
        prompt_path = getattr(exc, "prompt_path", None)
        if prompt_path:
            print(f"image prompt: {prompt_path}")
        print(f"image error: {exc}", file=sys.stderr)
        return 1
    print(path)  # the ONLY success stdout: the image path (viewing is manual)
    return 0


if __name__ == "__main__":
    sys.exit(main())
