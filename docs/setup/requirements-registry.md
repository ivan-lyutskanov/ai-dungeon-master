# Optional-features requirements registry

The `/setup` skill (`.agents/skills/setup/SKILL.md`) reads this file to know
which optional features exist and what each one needs on a given machine.
The core game is Python 3 stdlib-only and needs nothing here — this registry
covers optional features only.

This file is the single home of the registry schema (below). New feature
tickets add their entry here as part of their definition of done. Nothing in
this file installs or writes anything by itself — the agent acts only on
explicit user approval.

## Registry schema

Each feature is a fenced `yaml` block after a `### Feature: <id>` heading.
Fields:

| field | meaning |
|---|---|
| `name` | human-facing feature name used in status reports |
| `unlocks` | one line on what the feature provides |
| `requirements` | list of requirements, one per bullet (see below) |

Each requirement has:

| field | meaning |
|---|---|
| `type` | `package` (pip dependency), `tool` (external CLI on PATH), or `config` (value in `.env.local`). Extend with new types as features need them; document any new type here in the same commit. |
| `id` | package name, command name for `tool`, or env-var key for `config` |
| `check` | single command line proving presence/absence; exit 0 = present. Use `{python}` as a placeholder for the project interpreter (the venv python if `.venv/` exists, else the system python 3 — see skill step 2); the skill always substitutes it before running. For `tool`: `command -v <id>`. For `config`: the key exists and is non-empty in `.env.local` |
| `install` | what the agent does on approval — for `package`, a pip install into the project venv (never the system python); for `tool`, the documented install command (flag anything security-sensitive like a `curl \| bash` installer — approval covers it explicitly); for `config`, the question to ask the host |

Conventions: keep `check` to one command line; quote any value containing
`#`, `: `, or other YAML special characters; never put secrets or
host-specific paths in this file; no teardown (not in v1).

---

### Feature: cloudflare-image

```yaml
name: Cloudflare scene images
unlocks: "on-demand scene illustrations via scripts/draw-scene.py (ticket #23;
  Cloudflare Workers AI FLUX.1 [schnell], free daily tier that resets 00:00
  UTC; failures degrade to a copyable prompt file)"
requirements:
  - type: config
    id: CLOUDFLARE_ACCOUNT_ID
    check: grep -q '^CLOUDFLARE_ACCOUNT_ID=..' .env.local
    install: "ask the host for their Cloudflare account ID (32-char hex, in the
      dashboard URL), write CLOUDFLARE_ACCOUNT_ID=<id> to .env.local (never
      echo the value)"
  - type: config
    id: CLOUDFLARE_API_TOKEN
    check: grep -q '^CLOUDFLARE_API_TOKEN=..' .env.local
    install: "ask the host for a Cloudflare API token with Workers AI Read+Run
      permission, write CLOUDFLARE_API_TOKEN=<token> to .env.local (never echo
      the value); the token is sent ONLY in the request Authorization header
      and is never printed by the script"
```

---

### Feature: gemini-media

```yaml
name: Gemini media generation
unlocks: "voice narration/NPC dialogue via the gemini-api CLI (serves ticket
  #15 TTS; CLI reference: docs/research/gemini-media-cli.md — the scene-image
  half of this research shipped as Cloudflare Workers AI instead, ticket #23)"
requirements:
  - type: tool
    id: gemini-api
    check: command -v gemini-api
    install: "curl -fsSL https://raw.githubusercontent.com/google-gemini/gemini-api-cli/main/scripts/install.sh | bash — SECURITY-SENSITIVE (remote script to shell); name it as such when asking for approval; verify afterwards with `gemini-api whoami`"
  - type: config
    id: GEMINI_API_KEY
    check: grep -q '^GEMINI_API_KEY=..' .env.local
    install: "ask the host for their Gemini API key, write GEMINI_API_KEY=<key> to .env.local (never echo the value); when invoking gemini-api, load the key from .env.local into the command's environment"
```

Shared prerequisite: `#15` (DM voice) needs this feature — register additional
feature blocks only if they add requirements beyond the CLI + key.

---

### Feature: pdf-character-sheets

```yaml
name: PDF character sheets
unlocks: "one-page player-facing PDF export per character, via
  scripts/export-character-sheet.py (ticket #19)"
requirements:
  - type: package
    id: weasyprint
    check: "{python} -c 'import weasyprint'"
    install: "create .venv/ if missing, then <venv-python> -m pip install
      weasyprint into it (see skill step 5; the pip package itself is
      pure-Python but needs the system Pango library at run time —
      Debian/Ubuntu: apt install libpango-1.0-0 libpangoft2-1.0-0; macOS:
      brew install pango; Windows: ship the MSYS2 Pango packages)"
```
