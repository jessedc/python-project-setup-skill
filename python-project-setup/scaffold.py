# /// script
# requires-python = ">=3.13"
# dependencies = []
# ///
"""Deterministically scaffold a uv-managed Python project from bundled templates.

All file contents come from the ``templates/`` directory next to this script — the
single source of truth. The only inputs are two names, validated up front:

  * ``--name``     the project / distribution name (e.g. ``myproj``)
  * ``--package``  the importable package name (e.g. ``mypkg``); derived from
                   ``--name`` when omitted (``-`` → ``_``, lowercased).

Generation is pure and idempotent: it writes only the listed files, refuses to clobber
anything that already exists (unless ``--force``), and applies the same byte-for-byte
templates every run. Re-running on a partial scaffold converges to the same state.

Usage:
    uv run --script scaffold.py --name myproj
    uv run --script scaffold.py --name myproj --package mypkg --dir ./myproj
    uv run --script scaffold.py --name myproj --check     # also run the validation gate
"""

from __future__ import annotations

import argparse
import keyword
import re
import subprocess
import sys
from pathlib import Path

TEMPLATES = Path(__file__).resolve().parent / "templates"

# (template filename, output path relative to target dir, executable?)
# {pkg} is substituted with the package name. File *contents* additionally have
# __PROJECT__ / __PACKAGE__ placeholders replaced.
FILES: list[tuple[str, str, bool]] = [
    ("python-version", ".python-version", False),
    ("gitignore", ".gitignore", False),
    ("README.md", "README.md", False),
    ("pyproject.toml", "pyproject.toml", False),
    ("cli.py", "{pkg}/cli.py", False),
    ("test_smoke.py", "tests/test_smoke.py", False),
    ("check.sh", "scripts/check.sh", True),
    ("fix.sh", "scripts/fix.sh", True),
]
# Empty files created directly (no template).
EMPTY_FILES = ["{pkg}/__init__.py"]

# PEP 503-ish distribution name: alnum runs joined by single . _ or - .
PROJECT_RE = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9._-]*[A-Za-z0-9])?$")


def fail(msg: str) -> "None":
    print(f"error: {msg}", file=sys.stderr)
    raise SystemExit(2)


def validate_names(name: str, package: str) -> None:
    if not PROJECT_RE.match(name):
        fail(
            f"invalid project name {name!r}: use letters, digits, and . _ - "
            "(must start and end alphanumeric)"
        )
    if not package.isidentifier():
        fail(f"invalid package name {package!r}: must be a valid Python identifier")
    if keyword.iskeyword(package):
        fail(f"invalid package name {package!r}: is a Python keyword")
    if package != package.lower():
        fail(f"invalid package name {package!r}: use lowercase (PEP 8)")


def render(text: str, name: str, package: str) -> str:
    return text.replace("__PROJECT__", name).replace("__PACKAGE__", package)


def main() -> int:
    p = argparse.ArgumentParser(description="Scaffold a uv-managed Python project.")
    p.add_argument("--name", required=True, help="project / distribution name (e.g. myproj)")
    p.add_argument("--package", help="importable package name (default: name with - → _, lowercased)")
    p.add_argument("--dir", help="target directory (default: ./<name>)")
    p.add_argument("--force", action="store_true", help="overwrite existing files")
    p.add_argument("--no-git", dest="git", action="store_false", help="skip `git init`")
    p.add_argument(
        "--check",
        action="store_true",
        help="after generating, run `uv sync` + `./scripts/check.sh` and exit with its status",
    )
    args = p.parse_args()

    name = args.name
    package = args.package or name.replace("-", "_").lower()
    validate_names(name, package)

    target = Path(args.dir) if args.dir else Path(name)
    target = target.resolve()

    # Resolve the full plan first, so we write nothing if any collision exists.
    plan: list[tuple[Path, str, bool]] = []  # (path, content, executable)
    for tmpl, rel, executable in FILES:
        content = render((TEMPLATES / tmpl).read_text(), name, package)
        plan.append((target / rel.format(pkg=package), content, executable))
    for rel in EMPTY_FILES:
        plan.append((target / rel.format(pkg=package), "", False))

    existing = [path for path, _, _ in plan if path.exists()]
    if existing and not args.force:
        rels = "\n  ".join(str(p.relative_to(target)) for p in existing)
        fail(
            f"{len(existing)} file(s) already exist under {target} — refusing to overwrite.\n"
            f"  {rels}\n"
            "Re-run with --force to overwrite, or remove them first."
        )

    # Write everything.
    written: list[Path] = []
    for path, content, executable in plan:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
        if executable:
            path.chmod(0o755)
        written.append(path)

    # Verify the manifest landed (deterministic, checkable outcome).
    missing = [path for path in written if not path.exists()]
    if missing:
        fail("internal error: some files were not written: " + ", ".join(map(str, missing)))

    print(f"✓ scaffolded {name} (package: {package}) in {target}")
    for path in written:
        print(f"  + {path.relative_to(target)}")

    if args.git and not (target / ".git").exists():
        subprocess.run(["git", "init", "-q"], cwd=target, check=True)
        print("  + .git (initialized)")

    if args.check:
        # flush=True keeps each marker above its subprocess output when stdout is piped.
        print("\n→ uv sync", flush=True)
        subprocess.run(["uv", "sync"], cwd=target, check=True)
        print("→ ./scripts/check.sh", flush=True)
        return subprocess.run(["bash", "scripts/check.sh"], cwd=target).returncode

    print(
        "\nNext:\n"
        f"  cd {target}\n"
        "  uv sync\n"
        "  ./scripts/check.sh        # must exit 0\n"
        "  git add -A && git commit -m 'Initial project scaffold'"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
