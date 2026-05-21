#!/usr/bin/env python3
"""Align tests/test.sh reward tail with Snorkel edition_2 static check."""
from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
TASKS = REPO / "tasks"

SNORKEL_TAIL = """if [ $? -eq 0 ]; then
    echo 1 > /logs/verifier/reward.txt
else
    echo 0 > /logs/verifier/reward.txt
fi
"""


def fix_test_sh(path: Path) -> bool:
    text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    idx = re.search(r"python3? -m pytest", text)
    if not idx:
        raise ValueError(f"no pytest in {path}")
    head = text[: idx.start()]
    rest = text[idx.start() :]
    lines = rest.split("\n")
    pytest_lines: list[str] = [lines[0]]
    for i in range(1, len(lines)):
        if not lines[i - 1].rstrip().endswith("\\"):
            break
        pytest_lines.append(lines[i])
    pytest_block = "\n".join(pytest_lines).rstrip()
    new = head + pytest_block + "\n\n" + SNORKEL_TAIL
    if not new.endswith("\n"):
        new += "\n"
    if new == text:
        return False
    path.write_text(new, encoding="utf-8", newline="\n")
    return True


def main() -> None:
    n = 0
    for d in sorted(TASKS.iterdir()):
        p = d / "tests" / "test.sh"
        if p.is_file() and fix_test_sh(p):
            print("fixed", d.name)
            n += 1
    print("updated", n)


if __name__ == "__main__":
    main()
