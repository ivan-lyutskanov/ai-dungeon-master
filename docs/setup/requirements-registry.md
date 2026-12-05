# Optional-features requirements registry

The `/setup` skill (`.agents/skills/setup/SKILL.md`) reads this file to know
which optional features exist and what each one needs on a given machine.
The core game is Python 3 stdlib-only and needs nothing here — this registry
covers optional features only.

Schema: documented in the skill. New feature tickets add their entry here as
part of their definition of done. Nothing in this file installs or writes
anything by itself — the agent acts only on explicit user approval.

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
| `type` | `package` (pip dependency) or `config` (value in `.env.local`). Extend with new types as features need them; document any new type in the skill the same commit. |
| `id` | package name, or env-var key for `config` |
| `check` | single command line proving presence/absence; exit 0 = present. Run with the venv python if `.venv/` exists, else bare `python3` (see skill). For `config`: the key exists and is non-empty in `.env.local` |
| `install` | what the agent does on approval — a pip install target for `package`, or the question to ask the host for `config` |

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
    check: python3 -c "import fpdf"
    install: "create .venv/ if missing, then python -m pip install fpdf2 into
      it (pure-Python, cross-platform, no compiler needed)"
```
