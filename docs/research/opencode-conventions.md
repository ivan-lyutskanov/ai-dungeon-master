# Research: OpenCode vs. Pi repo conventions — lowest-common-denominator layout

> Design-provenance document: the implemented repo layout (AGENTS.md +
> CLAUDE.md symlink, .agents/skills/, opencode.json) follows the
> lowest-common-denominator strategy drafted here. Kept as the rationale for
> the agent-agnostic structure and as the reference for adapting the repo to
> other agents.
> Deliverable for wayfinder ticket #3 in `ivan-lyutskanov/ai-dungeon-master`.
> Intended repo path: `docs/research/opencode-conventions.md` on branch `research/opencode-conventions`.

## Summary

OpenCode (V2) and Pi converge almost perfectly on two conventions: a root **`AGENTS.md`** for always-on project instructions, and **Agent Skills** (`<dir>/SKILL.md` with `name`/`description` YAML frontmatter) for on-demand workflows — critically, *both* tools natively read the cross-tool **`.agents/skills/`** directory, so skills need no duplication or symlinks. The only real divergence is prompt templates / slash commands: Pi reads `.pi/prompts/*.md` while OpenCode reads `.opencode/commands/*.md`; both accept `$1..$n`/`$ARGUMENTS` substitution and a `description` frontmatter field, so a symlinked or shared-body approach works. A repo containing `AGENTS.md` (+ `CLAUDE.md` symlink), `.agents/skills/*/SKILL.md`, a shared `docs/workflows/` referenced from an `opencode.json` `instructions` array, and portable prompt bodies is fully usable by both agents with one copy of every markdown file.

## Findings

### A. What a repo needs for OpenCode to pick up instructions and workflows

1. **`AGENTS.md` is the primary instruction entry file.** OpenCode loads the global `~/.config/opencode/AGENTS.md`, then every `AGENTS.md` from the current workspace directory upward toward the project root/home. Nested `AGENTS.md` files *below* the workspace are discovered lazily as the agent reads files/lists directories in that area. Files are combined, not overridden. [Instructions — opencode.ai](https://opencode.ai/docs/instructions/)
2. **`CLAUDE.md` is a built-in fallback.** In any directory without an `AGENTS.md`, OpenCode reads `CLAUDE.md` instead (and `~/.claude/CLAUDE.md` globally). A directory's `AGENTS.md` always wins over its `CLAUDE.md`, so **a symlink between the two loads exactly once** — the docs explicitly bless the `CLAUDE.md -> AGENTS.md` symlink pattern. Env flags `OPENCODE_DISABLE_CLAUDE_CODE_PROMPT=1` / `OPENCODE_DISABLE_CLAUDE_CODE=1` opt out. [Instructions — opencode.ai](https://opencode.ai/docs/instructions/)
3. **`opencode.json` / `opencode.jsonc` at the project root configures everything else**, with `"$schema": "https://opencode.ai/config.json"`. Its `instructions` array adds extra instruction sources alongside discovered `AGENTS.md`: relative paths, **globs** (searched from workspace up to project root), `~/` paths, absolute paths, and HTTP(S) URLs (5s timeout). Configured instructions load after `AGENTS.md`, in listed order. This is the official way to make OpenCode read shared `docs/*.md` workflow files. [Config — opencode.ai](https://opencode.ai/docs/config/), [Instructions — opencode.ai](https://opencode.ai/docs/instructions/)
4. **Custom commands: `.opencode/commands/*.md`** (plural in V2; legacy singular `.opencode/command/` is still discovered but deprecated). Filename = command name; nested paths become `/team/review`-style names. Optional YAML frontmatter: `description`, `agent`, `model`, `subagent` (`subtask` deprecated alias). The markdown body is the prompt template. Supports `$ARGUMENTS`, positional `$1 $2 …` (highest-numbered placeholder consumes the rest), shell-output injection via `` !`cmd` `` blocks, and auto-append of arguments when no placeholder exists. Commands can also be defined in the `commands` map of `opencode.json(c)` (there `template` is required). [Commands — opencode.ai](https://opencode.ai/docs/commands/)
5. **Agents: `.opencode/agents/<name>.md`** (global: `~/.config/opencode/agents/`). Frontmatter accepts the same fields as an `agents` config entry: `description`, `mode` (`primary`/`subagent`/`all`, default `primary`), `model` (`provider/model#variant`), `permissions` (ordered `action`/`resource`/`effect` rules, last match wins), `steps`, `hidden`, `color`, `disabled`. The markdown body becomes the agent's `system` prompt. Nested paths join the ID (`.opencode/agents/team/reviewer.md → team/reviewer`). Built-ins: `build`, `plan` (primary), `general`, `explore` (subagent); overridable by ID. No JSON-only legacy fields (`temperature`, `prompt`, `tools`, …) in V2. [Agents — opencode.ai](https://opencode.ai/docs/agents/)
6. **Skills: `.opencode/skills/<id>/SKILL.md`**, and OpenCode *automatically* also searches the compatibility locations **`.claude/skills/` and `.agents/skills/`** (project and global: `~/.claude/skills`, `~/.agents/skills`, `~/.config/opencode/skills`). Project sources are searched from the current directory to the filesystem root. A skill is a directory containing `SKILL.md` (recommended) or a flat `*.md` at the source root; supporting `scripts/`, `references/` live beside it and paths inside are relative to the skill directory. Frontmatter is all optional at runtime, but **`description` is required for the skill to be advertised to the model**; `name` is only a display label (the path-derived ID is authoritative); `disable-model-invocation: true` and `metadata.opencode/autoinvoke: false` hide it from auto-selection. Precedence (low→high): built-ins → `.claude/skills` → `.agents/skills` → `~/.config/opencode/skills` → project `.opencode/skills` → explicit `skills` config entries. Extra directories or HTTP catalogs can be added via the `skills` array in `opencode.json(c)`. [Skills — opencode.ai](https://opencode.ai/docs/skills/)
7. **Plugins** are TypeScript packages (`@opencode/plugin`), listed in the `plugins` array of `opencode.json(c)` (npm packages, versioned/scoped, local directories, or `{package, options}` objects); V2 also auto-discovers local plugins from `.opencode/plugins/` (legacy `.opencode/plugin/`). Plugins are OpenCode-specific with **no Pi equivalent** — keep them out of any shared layout. [Plugins — opencode.ai](https://opencode.ai/docs/plugins/), [Migrate plugins from V1](https://opencode.ai/docs/build/plugins/migrate-v1/)

### B. Pi coding agent conventions (for comparison)

8. **Pi reads `AGENTS.md` natively**: user-level `<agent-dir>/AGENTS.md` (default `~/.pi/agent/`), then `AGENTS.md`/`CLAUDE.md` (also `AGENTS.MD`/`CLAUDE.MD`) from the workspace and its ancestor directories. `AGENTS.override.md` replaces `AGENTS.md`/`CLAUDE.md` in the same directory only. `.pi/SYSTEM.md` replaces the system prompt; `.pi/APPEND_SYSTEM.md` appends to it. Context-file discovery does not require project trust. [Configuration — docs.pi.dev](https://docs.pi.dev/latest/configuration)
9. **Pi implements the Agent Skills spec** (agentskills.io): a skill is a directory with `SKILL.md`; required frontmatter `name` (lowercase-hyphen, ≤64 chars) and `description` (≤1024 chars, states *what* and *when*); optional `license`, `compatibility`, `metadata`, `allowed-tools`, `disable-model-invocation`. Locations: `~/.pi/agent/skills/`, project `.pi/skills/`, **plus the cross-tool locations `~/.agents/skills/` and `.agents/skills/`** (project `.agents/skills/` discovered from the working directory through ancestors, stopping at repo root). Force-load with `/skill:name`. Malformed `SKILL.md` or missing `description` → not loaded. [Skills — docs.pi.dev](https://docs.pi.dev/latest/skills)
10. **Pi prompt templates: `.pi/prompts/*.md`** (project) and `~/.pi/agent/prompts/` (user). Filename = slash command. Frontmatter: `description`, `argument-hint` (`<required>` / `[optional]`). Body substitutions: `$1..$n`, `$@` / `$ARGUMENTS`, `${1:-default}`, `${@:-default}`, `${@:N}`, `${@:N:L}`, shell-like quoting. Only direct `.md` children are loaded from conventional prompt dirs. [Prompt templates — docs.pi.dev](https://docs.pi.dev/latest/prompt-templates)
11. **Project config lives in `.pi/`**: `settings.json`, `mcp.json`, `extensions/`, `skills/`, `prompts/`, `themes/` — loaded after project trust. [Configuration — docs.pi.dev](https://docs.pi.dev/latest/configuration)

### C. Lowest-common-denominator layout

12. **`AGENTS.md` at repo root is the single shared entry file.** Both tools read it natively, walk ancestor directories, and combine nested files. Add `CLAUDE.md` as a **symlink to `AGENTS.md`** for Claude Code users; OpenCode explicitly de-duplicates the symlink (AGENTS.md wins over CLAUDE.md in the same dir), and Pi reads either name once. Avoid maintaining two real files.
13. **`.agents/skills/` is the one skill directory both tools read with zero glue.** It's the Agent Skills spec location, supported by Pi natively and by OpenCode as a compatibility source (and it's also where the broader ecosystem, incl. Claude Code tooling, is converging). Use `<skill-name>/SKILL.md` with portable frontmatter: `name` = kebab-case matching the directory, `description` (what + when), optionally `disable-model-invocation`, `license`, `metadata`. Both tools advertise by name+description and load the body on demand; both resolve `scripts/`/`references/` relative to the skill directory. No symlinks or duplication needed.
14. **Shared workflow docs belong in `docs/` (plain markdown), pulled in two ways:** referenced by path from `AGENTS.md` (both agents can read files on demand), and — for OpenCode eager loading — listed in `opencode.json` `instructions` (e.g. `"docs/workflows/*.md"`). Pi has no `instructions`-array equivalent, so keep `AGENTS.md` pointers as the canonical mechanism and treat `opencode.json` as additive.
15. **Prompt templates are the only real divergence.** Locations differ (`.pi/prompts/` vs `.opencode/commands/`) and frontmatter differs slightly (`argument-hint` vs `agent`/`model`/`subagent`), but **body syntax overlaps**: both support `$1..$n` and `$ARGUMENTS`, and both accept a `description` frontmatter field; each tool ignores fields it doesn't know. Lowest-common-denominator options, in order of preference:
    a. Keep canonical templates in `.pi/prompts/` and symlink `.opencode/commands -> ../.pi/prompts` (both tools discover `.md` children; OpenCode's legacy-singular `command/` note shows path flexibility, and directory symlinks are committed to git fine on POSIX; Windows checkouts need `core.symlinks=true` or Developer Mode).
    b. If symlinks are unacceptable, keep template bodies portable (`$ARGUMENTS`, `$1`, `description` only — no `${1:-default}` Pi-isms, no `` !`cmd` `` OpenCode-isms) and duplicate only the thin frontmatter, or generate one side from the other.
16. **OpenCode-only pieces** (`.opencode/agents/`, `opencode.json` `plugins`, permissions) have no Pi counterpart; keep them isolated under `.opencode/` and `opencode.json` so they never interfere with Pi. Pi-only pieces (`.pi/settings.json`, `.pi/mcp.json`, extensions) likewise stay under `.pi/`.

### D. Recommended directory tree + entry-file strategy

```
ai-dungeon-master/
├── AGENTS.md                        # canonical always-on instructions (Pi + OpenCode native)
├── CLAUDE.md -> AGENTS.md           # symlink; OpenCode dedups, Pi reads either, Claude Code happy
├── opencode.json                    # OpenCode-only additive config (ignored by Pi)
│   {
│     "$schema": "https://opencode.ai/config.json",
│     "instructions": ["docs/workflows/*.md"]   # eager-load shared workflow docs
│   }
├── .agents/
│   └── skills/                      # ONE copy of every skill, read by Pi AND OpenCode
│       └── release-workflow/
│           ├── SKILL.md             # frontmatter: name (== dir), description (what + when)
│           ├── scripts/             # relative paths from skill dir
│           └── references/
├── .pi/
│   ├── prompts/                     # canonical prompt templates (portable bodies)
│   │   └── review.md                # frontmatter: description (+ argument-hint for Pi)
│   └── settings.json                # optional Pi project settings
├── .opencode/
│   ├── commands -> ../.pi/prompts   # symlink so /review exists in OpenCode too
│   └── agents/                      # OpenCode subagents (no Pi equivalent)
│       └── reviewer.md              # frontmatter: description, mode: subagent, permissions
└── docs/
    └── workflows/                   # plain shared markdown, referenced from AGENTS.md
        └── ticket-workflow.md       # and from opencode.json instructions glob
```

Entry-file strategy in one paragraph: `AGENTS.md` is the single source of truth for always-on guidance (build/test commands, layout, conventions) — short, because both agents load it fully every session. Multi-step procedures go into `.agents/skills/*/SKILL.md` (loaded on demand by both). Long-form shared docs stay in `docs/workflows/` and are pointed to from `AGENTS.md`; OpenCode additionally eager-loads them via the `instructions` glob in `opencode.json`. Slash-command prompts live once in `.pi/prompts/` with bodies restricted to the shared `$ARGUMENTS`/`$n` syntax, exposed to OpenCode through the `.opencode/commands` symlink. Tool-specific capabilities (OpenCode agents/plugins/permissions; Pi settings/extensions/MCP) stay siloed in `.opencode/`+`opencode.json` and `.pi/` respectively. No markdown file is duplicated anywhere.

## Sources

- Kept: Instructions — opencode.ai (https://opencode.ai/docs/instructions/) — primary doc for AGENTS.md discovery, CLAUDE.md fallback/symlink behavior, `instructions` array.
- Kept: Skills — opencode.ai (https://opencode.ai/docs/skills/) — primary doc for skill paths (incl. `.agents/skills` compatibility), frontmatter, precedence.
- Kept: Commands — opencode.ai (https://opencode.ai/docs/commands/) — primary doc for `.opencode/commands/`, frontmatter, `$ARGUMENTS`/`$n`/shell-injection syntax.
- Kept: Agents — opencode.ai (https://opencode.ai/docs/agents/) — primary doc for `.opencode/agents/`, modes, permissions.
- Kept: Config — opencode.ai (https://opencode.ai/docs/config/) — `opencode.json(c)` locations/schema; Plugins + Migrate-v1 docs — plugin array and V1→V2 renames (`command/`→`commands/`, `plugin/`→`plugins/`, `skills/` plural).
- Kept: Skills — docs.pi.dev (https://docs.pi.dev/latest/skills) — Pi Agent Skills implementation, `.agents/skills` support, required frontmatter.
- Kept: Configuration — docs.pi.dev (https://docs.pi.dev/latest/configuration) — Pi AGENTS.md/CLAUDE.md loading, `.pi/` layout.
- Kept: Prompt templates — docs.pi.dev (https://docs.pi.dev/latest/prompt-templates) — Pi `.pi/prompts/` syntax and substitutions.
- Dropped: opencode.school, tokenminning.ai, agentvera.dev, syllago.dev, knowman.io, opencode.fyi — secondary commentary restating the official docs.
- Dropped: aredel.com, quartermaster.cloud, goldziher AI-Rulez, firecrawl blog — useful corroboration of `.agents/skills` cross-tool support but not primary; official docs already confirm it.
- Dropped: anomalyco/opencode PR #6065 — historical (skill path rename to plural), superseded by current docs.

## Gaps

- Whether Pi (current version) also honors `.opencode/` anything, or OpenCode honors `.pi/prompts/`, beyond the documented compatibility dirs: docs say no; not independently verified by running the tools.
- Directory-symlink behavior (`.opencode/commands -> ../.pi/prompts`) is inferred from each tool's discovery rules, not explicitly documented; should be smoke-tested once with both CLIs on a branch checkout (and note Windows symlink caveats).
- Pi subagent/extension equivalents to OpenCode `.opencode/agents/` were out of scope here (third-party `.pi/agents` extension exists per AI-Rulez but is unverified against official docs).
- Exact OpenCode version behavior: docs reflect OpenCode V2; V1 used singular `command/`, `plugin/`, and `.opencode/skill/` in places — pin the repo guidance to V2.
