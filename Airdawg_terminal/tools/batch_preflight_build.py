#!/usr/bin/env python3
"""Run preflight + build for every tasks/<name>/ with task.toml."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "terminus-task-tools" / "terminus_zip.py"
TASKS = ROOT / "tasks"
def _zip_path(task: Path) -> Path:
    return task.parent / f"{task.name}.zip"


def main() -> int:
    names = sorted(
        d.name for d in TASKS.iterdir() if d.is_dir() and (d / "task.toml").exists()
    )
    preflight_fail: list[tuple[str, str]] = []
    build_fail: list[tuple[str, str]] = []
    built: list[str] = []

    for i, name in enumerate(names, 1):
        task = TASKS / name
        print(f"[{i}/{len(names)}] {name} preflight...", flush=True)
        r = subprocess.run(
            [sys.executable, str(TOOL), "preflight", str(task)],
            capture_output=True,
            text=True,
        )
        if r.returncode != 0:
            preflight_fail.append((name, (r.stdout + r.stderr)[-1200:]))
            print(f"  FAIL preflight", flush=True)
            continue
        print(f"  clean...", flush=True)
        subprocess.run(
            [sys.executable, str(TOOL), "clean", str(task)],
            capture_output=True,
        )
        out_zip = _zip_path(task)
        print(f"  build -> {out_zip.name}...", flush=True)
        r2 = subprocess.run(
            [sys.executable, str(TOOL), "build", str(task)],
            capture_output=True,
            text=True,
        )
        if r2.returncode != 0:
            build_fail.append((name, (r2.stdout + r2.stderr)[-1200:]))
            print(f"  FAIL build", flush=True)
        else:
            built.append(name)
            print(f"  OK", flush=True)

    print("\n=== SUMMARY ===")
    print(f"tasks: {len(names)}")
    print(f"preflight fail: {len(preflight_fail)}")
    print(f"build fail: {len(build_fail)}")
    print(f"built: {len(built)}")
    print(f"zips: {TASKS}/*.zip")

    for label, items in (
        ("PREFLIGHT FAIL", preflight_fail),
        ("BUILD FAIL", build_fail),
    ):
        for name, tail in items:
            print(f"\n--- {label}: {name} ---\n{tail}")

    return 1 if (preflight_fail or build_fail) else 0


if __name__ == "__main__":
    raise SystemExit(main())
