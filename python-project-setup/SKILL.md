---
name: python-project-setup
description: Scaffold a new uv-managed Python project that installs as a runnable program, with a five-gate validation pipeline (ruff format + ruff check + pytest + mypy + pyright). Use in the early stages of creating a Python project — when setting up a fresh repo, choosing a layout, configuring pyproject.toml, or wiring console entry points and check/fix scripts.
---

# Python project setup (uv)

Scaffold a from-scratch `uv`-managed Python project that installs as a runnable program.
This skill is **deterministic**: a bundled generator writes every file byte-for-byte from
fixed templates, so the same two name inputs always produce the same project.

Conventions baked in:
- **`uv`** for env + dependency management (Python 3.13).
- **Package + thin shims** layout: all logic lives in one importable package; root-level
  scripts are thin wrappers. The package is installable (hatchling) and exposes console
  entry points, so `uv run myproj-cmd ...` works.
- **Five-gate validation**: `ruff format` + `ruff check` + `pytest` + `mypy` + `pyright`.

## When to use

Reach for this skill when starting a new Python project, or when an existing directory needs
a proper installable layout and validation gate. If `uv` isn't installed yet:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh   # macOS/Linux
uv --version
```

## Procedure

The scaffold is one command. **Do not hand-write the project files** — run the generator;
it is the single source of truth and guarantees a repeatable result.

1. **Collect the two names** (the only inputs the recipe is parameterized by):
   - `--name` — the project / distribution name, e.g. `myproj`. Used for the package
     metadata and the `myproj-cmd` entry point.
   - `--package` — the importable package name, e.g. `mypkg`. **Optional**; defaults to the
     project name with `-` → `_`, lowercased. Must be a valid lowercase Python identifier.

   Confirm both with the user if they haven't specified them.

2. **Run the generator.** `scaffold.py` sits next to this `SKILL.md` — invoke it by that
   relative path (substitute the directory this file lives in for `$SKILL_DIR`; do not
   guess an absolute path). The `--check` flag also runs `uv sync` and the full gate, so
   success is a single binary outcome:

   ```bash
   uv run --script "$SKILL_DIR/scaffold.py" \
       --name myproj --package mypkg --dir ./myproj --check
   ```

   It creates the layout below, runs `git init`, then (with `--check`) syncs and runs the
   five gates. It is idempotent: it refuses to overwrite existing files unless given
   `--force`, so re-running on a partial project is safe.

   ```
   myproj/
   ├── .python-version      # "3.13" — pins the interpreter uv provisions
   ├── .gitignore
   ├── pyproject.toml       # deps, entry points, tool config — single source of truth
   ├── README.md
   ├── mypkg/
   │   ├── __init__.py
   │   └── cli.py           # defines main() for the myproj-cmd entry point
   ├── scripts/
   │   ├── check.sh         # read-only validation gate (+ --fix)
   │   └── fix.sh           # auto-fixes (format + lint)
   └── tests/
       └── test_smoke.py
   ```

3. **Verify the gate is green.** If you ran without `--check`, run it now — **exit 0 is the
   definition of done**:

   ```bash
   cd myproj
   uv sync                 # create .venv, install deps, generate uv.lock
   ./scripts/check.sh      # five gates; must exit 0
   ```

4. **First commit** — confirm no secrets are staged first:

   ```bash
   git ls-files | grep -E 'secret|pem|env' || echo "clean"
   git add -A
   git commit -m "Initial project scaffold"
   ```

   Commit `uv.lock` (it is **not** git-ignored) for reproducible installs.

### Generator flags

| Flag | Effect |
|------|--------|
| `--name` | **Required.** Project / distribution name. |
| `--package` | Importable package name (default: name with `-`→`_`, lowercased). |
| `--dir` | Target directory (default: `./<name>`). |
| `--check` | After generating, run `uv sync` + `./scripts/check.sh`; exit with its status. |
| `--force` | Overwrite existing files instead of refusing. |
| `--no-git` | Skip `git init`. |

## The five gates

`check.sh` runs these read-only, in order, exiting non-zero on the first failure.
`fix.sh` runs only gates 1–2 (the auto-fixable ones); so does `check.sh --fix`.

| # | Gate   | Command                | Auto-fixable?              |
|---|--------|------------------------|----------------------------|
| 1 | Format | `ruff format --check`  | ✅ `ruff format`           |
| 2 | Lint   | `ruff check`           | ✅ `ruff check --fix`      |
| 3 | Tests  | `pytest`               | ❌                         |
| 4 | Types  | `mypy`                 | ❌ human decision          |
| 5 | Types  | `pyright`              | ❌ human decision          |

Gates 3–5 are never auto-fixed — a failing test or type error needs a real decision.
mypy and pyright run separately because pyright surfaces editor-visible diagnostics
(e.g. `reportPrivateImportUsage`) that mypy lacks.

## Rules to enforce while the project grows

- **Keep two lists in sync.** When adding a new top-level module, add it to **both**
  `[tool.mypy].files` and `[tool.pyright].include`.
- **Commit `uv.lock`; never commit** `.env`, `secrets/`, or `*.pem`.
- **Add a test for every new pure-logic unit** — tests pin behavior the other gates can't.
- **Suppress violations narrowly and explain why** (pinned error codes, reason comments).

For the deeper conventions — intentional `# noqa` / `# type: ignore` discipline, single-gate
iteration commands, distribution via `uv tool install`, and the `.env` gotcha — see
[reference.md](reference.md). The exact file contents live in [templates/](templates/), which
the generator renders; edit templates there if you want to change what gets scaffolded.

## Quick command reference

```bash
uv sync                          # install deps + create venv
uv add <pkg>                     # add runtime dependency (updates pyproject + lock)
uv add --dev <pkg>               # add dev-only dependency
uv run myproj-cmd ...            # run the installed entry point
uv run python -u -m mypkg.cli    # run as a module (unbuffered; -u flushes when piping)
uv run --env-file .env <cmd>     # load .env (uv does NOT do this automatically)
uv tool install .                # install the program globally onto PATH
./scripts/check.sh               # full validation gate
./scripts/fix.sh                 # auto-fix format + lint
```
