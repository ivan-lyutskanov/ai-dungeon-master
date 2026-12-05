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
| `type` | `package` (pip dependency) or `config` (value in `.env.local`). Extend with new types as features need them; document any new type here in the same commit. |
| `id` | package name, or env-var key for `config` |
| `check` | single command line proving presence/absence; exit 0 = present. Use `{python}` as a placeholder for the project interpreter (the venv python if `.venv/` exists, else the system python 3 — see skill step 2); the skill always substitutes it before running. For `config`: the key exists and is non-empty in `.env.local` |
| `install` | what the agent does on approval — for `package`, a pip install into the project venv (never the system python); for `config`, the question to ask the host |

Conventions: keep `check` to one command line; quote any value containing
`#`, `: `, or other YAML special characters; never put secrets or
host-specific paths in this file; no teardown (not in v1).

---

### Feature: pdf-character-sheets

```yaml
name: PDF character sheets
unlocks: "one-page player-facing PDF export per character (ticket #19; the
  export script does not exist yet — this registers only the requirement)"
requirements:
  - type: package
    id: fpdf2
    check: "{python} -c 'import fpdf'"
    install: "create .venv/ if missing, then <venv-python> -m pip install
      fpdf2 into it (see skill step 5; pure-Python, cross-platform, no
      compiler needed)"
```
