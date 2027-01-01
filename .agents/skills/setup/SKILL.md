---
name: setup
description: Bootstrap optional features — check which requirements (packages, config, credentials) are present or missing on this machine, report, then install/set up ONLY what the host approves. Use when the host asks about optional features, hits a missing dependency, or says "setup".
---

# setup (skill)

The core game runs with ZERO setup: every script in `scripts/` is Python 3
stdlib, on every OS. This skill handles the OPTIONAL features listed in the
requirements registry — `docs/setup/requirements-registry.md`. Read that file
first: it is the single source of truth for what exists, what each feature
needs, AND the registry schema (documented at the top of that file).

## Hard rules (never break these)

1. **Ask first, always.** No installation, no venv creation, no config file
   write without an explicit yes from the host. Approval is per feature: one
   yes/no question covering ALL of that feature's requirements (name them in
   the question). Nothing installs or writes silently, ever — not packages,
   not a venv, not a single line in `.env.local`.
2. **State openly what you couldn't do.** A check that errored, a command the
   OS doesn't have, a permission failure — report it plainly. Never guess,
   never paper over, never claim success you didn't verify.
3. **Never commit machine state.** `.venv/` and `.env.local` are gitignored;
   never echo secret values back in chat or logs.
4. **Never block play.** If a feature's requirement is missing mid-session,
   say so in one line and point the host at `/setup`; the game goes on.

## Steps

1. **Check Python.** Run `python3 --version` (on Windows: `py --version`,
   then `python --version` as fallback). Beware the Microsoft Store alias:
   bare `python` on Windows may open the Store instead of running — treat any
   non-version output as "no Python here". If none exists: the report is
   "Python 3 is not installed on this machine — all features blocked, core
   game unaffected". Say it openly, offer the python.org installer as the fix
   (with approval), and stop.
2. **Check each feature.** Read the registry. Resolve the interpreter: if
   `.venv/` exists use its python (`.venv/bin/python` on Linux/macOS,
   `.venv/Scripts/python` on Windows), else bare `python3` (`py` on Windows).
   Registry `check` commands use `{python}` as a placeholder for that
   interpreter — always substitute it, never run a check against a different
   interpreter (a literal `python3` on Windows or against the system python
   reports false results). For every feature, run every requirement's
   `check` command. For `config` requirements: check the key exists and is
   non-empty in `.env.local` — never print its value. Tolerate a missing
   `.venv/` or `.env.local` (that just means "missing", not an error).
3. **Report.** One compact table, plus one line for the interpreter:

   ```
   Python: 3.12.3 (/usr/bin/python3)

   | feature              | requirement       | status  |
   |----------------------|-------------------|---------|
   | PDF character sheets | package: weasyprint | missing |
   ```

   Status is exactly one of: `present`, `missing`, `error` (check ran but
   failed — say what and why below the table). List every feature in the
   registry, always. If the registry is empty, say there are no optional
   features yet.
4. **Ask per feature.** For each feature with at least one non-`present`
   requirement, ask ONE yes/no: "Set up PDF character sheets? It needs:
   weasyprint installed into a project venv (.venv/, ~a few MB of pip
   packages) plus the system Pango library. Install?"
   Include everything the yes covers — venv creation, packages, config
   values. Wait for the answer before doing anything. On no: skip the
   feature and note in the report that it remains unavailable.
5. **On yes, set up.** In this order, verifying as you go:
   - **Venv (packages only, once per clone):** create it with whichever
     interpreter step 1 found (`<py> -m venv .venv`). On Debian/Ubuntu this
     can fail if the OS package `python3-venv` is absent — installing that
     OS package is itself a setup action: ask first. If `.venv/` already
     exists, reuse it.
   - **Packages:** `<venv-python> -m pip install <package-id>`. Never install
     into the system python; never use bare `pip` (it may target the wrong
     interpreter).
   - **Config:** ask the host for each value by name, one at a time. Write
     all collected values to `.env.local` at the repo root as
     `KEY=value` lines (one per line). Create the file if missing; append if
     it exists; replace a key's value if the host says to. The host may
     decline any value — leave the file without it and report that feature
     as partially set up. When a feature's commands consume config keys at
     run time, load their values from `.env.local` into that command's
     environment; never echo the values.
   - A step that fails: state it openly, stop that feature's setup, leave
     what worked in place, and report the actual state.
6. **Verify and report back.** Re-run every `check` for the feature. Report
   per requirement: now present, still missing, or failed (with the error).
   Never claim success without the check passing.
7. **Registry maintenance.** If a feature is missing from the registry but
   the host asks about it, say it's not registered — do not improvise
   requirements. New features add their own registry entry (their ticket's
   job), following the schema at the top of the registry file.

Teardown (removing packages, venv, config) is out of scope in v1 — decline
politely if asked.
