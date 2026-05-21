#!/usr/bin/env python3
"""Add tmux + asciinema to task environment/Dockerfiles for terminus-2 Harbor runs."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
TASKS = REPO / "tasks"

# Insert before ca-certificates in multi-line apt blocks
_MULTILINE_BEFORE_CERTS = re.compile(
    r"^(\s*)ca-certificates(\s*\\?\s*)$",
    re.MULTILINE,
)

# One-line apt install: ... python3-pip ca-certificates ...
_ONELINE_CERTS = re.compile(
    r"(apt-get install -y --no-install-recommends\s+)(.*?)(\s*ca-certificates)"
)


def patch_dockerfile(text: str) -> tuple[str, bool]:
    if re.search(r"\btmux\b", text):
        return text, False

    if "apt-get install" not in text and "apk add" not in text:
        return text, False

    new = text
    changed = False

    def _repl_ml(m: re.Match[str]) -> str:
        indent = m.group(1)
        suffix = m.group(2)
        return f"{indent}tmux \\\n{indent}asciinema \\\n{indent}ca-certificates{suffix}"

    updated, n = _MULTILINE_BEFORE_CERTS.subn(_repl_ml, new, count=1)
    if n:
        new = updated
        changed = True
    else:
        def _repl_ol(m: re.Match[str]) -> str:
            prefix, mid, certs = m.group(1), m.group(2), m.group(3)
            if "tmux" in mid:
                return m.group(0)
            return f"{prefix}{mid} tmux asciinema{certs}"

        updated, n = _ONELINE_CERTS.subn(_repl_ol, new, count=1)
        if n:
            new = updated
            changed = True

    if not changed and "ca-certificates" not in new:
        # Fallback: append packages before rm -rf /var/lib/apt/lists
        fallback = re.compile(
            r"(apt-get install -y --no-install-recommends\s+)([^\n\\]+)",
        )
        m = fallback.search(new)
        if m:
            pkgs = m.group(2).strip()
            if "tmux" not in pkgs:
                new = (
                    new[: m.start(2)]
                    + pkgs
                    + " tmux asciinema"
                    + new[m.end(2) :]
                )
                changed = True

    return new, changed


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--tasks-dir",
        type=Path,
        default=TASKS,
        help="tasks/ root (default: repo tasks/)",
    )
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)

    patched: list[str] = []
    skipped: list[str] = []
    failed: list[str] = []

    for dockerfile in sorted(args.tasks_dir.glob("*/environment/Dockerfile")):
        task = dockerfile.parent.parent.name
        text = dockerfile.read_text(encoding="utf-8")
        new_text, changed = patch_dockerfile(text)
        if not changed:
            if "tmux" in text:
                skipped.append(task)
            else:
                failed.append(task)
            continue
        if args.dry_run:
            print(f"would patch: {task}")
            patched.append(task)
            continue
        dockerfile.write_text(new_text, encoding="utf-8", newline="\n")
        print(f"patched: {task}")
        patched.append(task)

    print(f"\npatched: {len(patched)}")
    print(f"already had tmux: {len(skipped)}")
    if failed:
        print(f"no apt pattern (manual): {len(failed)}", file=sys.stderr)
        for t in failed:
            print(f"  - {t}", file=sys.stderr)
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
