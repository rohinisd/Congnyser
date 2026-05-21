#!/usr/bin/env python3
"""Recompute pinned hashes in ts-mmo-loot-table-audit tests from oracle output."""
import hashlib
import json
import sys
from pathlib import Path

REPO = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
TASK = REPO / "tasks/ts-mmo-loot-table-audit"
LAB = TASK / "environment/loot_table_lab"
REPORT = Path("/app/loot_table_audit.json")


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def main() -> None:
    sys.path.insert(0, str(TASK / "tests"))
    import test_outputs as t  # noqa: E402

    report_path = Path(os.environ.get("MLT_REPORT_PATH", str(REPORT)))
    if not report_path.is_file():
        report_path = TASK / "local-audit/loot_table_audit.json"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    ref = t.audit_py(LAB, report_path)

    print("match", report == ref)
    print("drop_selection", report.get("drop_selection"))

    input_hashes = {}
    for p in sorted(LAB.rglob("*")):
        if p.is_file() and p.name not in ("Dockerfile",):
            rel = p.relative_to(LAB).as_posix()
            input_hashes[rel] = sha256_bytes(p.read_bytes())

    text = json.dumps(report, indent=2, sort_keys=True, ensure_ascii=True) + "\n"
    report_sha = sha256_bytes(text.encode("utf-8"))
    field_hashes = {
        k: sha256_bytes(
            (json.dumps(report[k], indent=2, sort_keys=True, ensure_ascii=True) + "\n").encode(
                "utf-8"
            )
        )
        for k in t.TOP_LEVEL_KEYS
    }

    print("EXPECTED_REPORT_SHA256 =", repr(report_sha))
    for k, v in field_hashes.items():
        print(f"  {k}: {v}")
    print("INPUT count", len(input_hashes))


if __name__ == "__main__":
    import os

    main()
