# Reference: conventions, iteration, gotchas

Background for the [python-project-setup](SKILL.md) skill. The **exact file contents are not
repeated here** — they live in [templates/](templates/) and are rendered by `scaffold.py`
(`__PROJECT__` → project name, `__PACKAGE__` → package name). Change what gets scaffolded by
editing the templates, not by copying snippets out of this doc.

## Conventions for intentional deviations

Some violations are deliberate. Suppress them *narrowly* and *explain why* — a blanket
`# noqa` or untagged `# type: ignore` hides real bugs and trips the "unused ignore" warnings
(`warn_unused_ignores = true` makes a stale ignore its own error, so they self-clean).

- **Broad `except Exception` in resilient loops** (e.g. a network reconnect loop) is sometimes
  correct. Tag it: `except Exception:  # noqa: BLE001` — otherwise bugbear's `BLE001` flags it.
- **`# type: ignore[<code>]` must carry a reason comment** explaining the deviation
  (defense-in-depth, JSON-scalar duck typing, a third-party stub gap, …). Always pin the
  specific error code — `# type: ignore[arg-type]`, not bare `# type: ignore`.
- **Adding a new top-level module?** Add it to **both** `[tool.mypy].files` and
  `[tool.pyright].include` so the two type gates keep covering the same surface.
- **Add a test for every new pure-logic unit.** Tests pin *behavior*, not just shape.

## Iterating on a single gate

Run one gate directly while iterating, instead of the whole `check.sh`:

```bash
uv run ruff format .              # reformat
uv run ruff check --fix .         # lint + auto-fix
uv run ruff check --explain B008  # what does a rule mean?
uv run pytest tests/test_foo.py -q
uv run mypy
uv run pyright
```

## Notes / gotchas

- **Commit `uv.lock`** for reproducible installs (`uv sync --frozen` reproduces it exactly);
  **never commit** `.env`, `secrets/`, `*.pem`.
- **One Python version, everywhere.** `requires-python`, ruff's `target-version`, mypy's
  `python_version`, and pyright's `pythonVersion` must all agree (the templates pin 3.13);
  `.python-version` tells `uv` which interpreter to provision. To change it, update the
  templates in one pass.
- The `[build-system]` + `[tool.hatch.build.targets.wheel]` blocks are what make the project
  *installable* — without them the `[project.scripts]` entry points won't be created.
- `uv` does **not** auto-load `.env`. Pass `--env-file .env` (or `export UV_ENV_FILE=.env`).
  Use `python -u` (unbuffered) when piping so stdout flushes promptly.
- To distribute as a standalone tool: `uv tool install .` puts `myproj-cmd` on PATH;
  `uvx --from . myproj-cmd` runs it ephemerally.
