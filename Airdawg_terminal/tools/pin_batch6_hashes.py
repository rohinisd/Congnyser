#!/usr/bin/env python3
"""Re-pin EXPECTED_* hashes after oracle run for batch 6 tasks."""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
TASKS = REPO / "tasks"

TASKS_PIN = [
    ("bash-fstab-mount-audit", "fstab_lab", "fstab_mount_audit.json", [
        "summary.constrained_evicted_count",
        "summary.integrity_finding_count",
        "summary.merge_contested_count",
        "summary.normalized_entry_count",
        "summary.shadow_finding_count",
    ]),
    ("bash-udev-rule-audit", "udev_lab", "udev_rule_audit.json", [
        "summary.constrained_evicted_count",
        "summary.integrity_finding_count",
        "summary.merge_contested_count",
        "summary.normalized_rule_count",
        "summary.shadow_finding_count",
    ]),
    ("bash-tmpfiles-snippet-audit", "tmpfiles_lab", "tmpfiles_snippet_audit.json", [
        "summary.constrained_evicted_count",
        "summary.integrity_finding_count",
        "summary.merge_contested_count",
        "summary.normalized_snippet_count",
        "summary.shadow_finding_count",
    ]),
    ("bash-auditd-path-audit", "auditd_lab", "auditd_path_audit.json", [
        "summary.constrained_evicted_count",
        "summary.integrity_finding_count",
        "summary.merge_contested_count",
        "summary.normalized_path_count",
        "summary.shadow_finding_count",
    ]),
]


def tree_sha(lab: Path) -> str:
    h = hashlib.sha256()
    for p in sorted(lab.rglob("*"), key=lambda x: x.relative_to(lab).as_posix()):
        if not p.is_file():
            continue
        rel = p.relative_to(lab).as_posix()
        h.update(rel.encode())
        h.update(b"\0")
        h.update(p.read_bytes())
        h.update(b"\0")
    return h.hexdigest()


def field_hashes(report: dict, fields: list[str]) -> dict[str, str]:
    out = {}
    for f in fields:
        key = f.split(".", 1)[1]
        blob = json.dumps(
            report["summary"][key],
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=True,
        )
        out[f] = hashlib.sha256(blob.encode()).hexdigest()
    return out


def run_oracle(task: str) -> None:
    td = str(TASKS / task).replace("\\", "/")
    tag = f"td2-pin-{task}"
    env = TASKS / task / "environment"
    subprocess.run(["docker", "build", "-t", tag, str(env)], check=True, capture_output=True)
    subprocess.run(
        [
            "docker",
            "run",
            "--rm",
            "--network=none",
            "-v",
            f"{td}:/app:rw",
            "-v",
            f"{td}/solution:/solution:ro",
            tag,
            "bash",
            "-c",
            "bash /solution/solve.sh",
        ],
        check=True,
    )


def pin(task: str, lab_name: str, report_name: str, fields: list[str]) -> None:
    run_oracle(task)
    lab = TASKS / task / "environment" / lab_name
    report = TASKS / task / report_name
    if not report.is_file():
        raise SystemExit(f"no report: {report}")
    rep = json.loads(report.read_text(encoding="utf-8"))
    tree = tree_sha(lab)
    canon = hashlib.sha256(report.read_bytes()).hexdigest()
    fh = field_hashes(rep, fields)
    test_py = TASKS / task / "tests" / "test_outputs.py"
    text = test_py.read_text(encoding="utf-8")
    text = re.sub(
        r'EXPECTED_INPUT_TREE_SHA256 = \(\s*"[^"]+"\s*\)',
        f'EXPECTED_INPUT_TREE_SHA256 = (\n    "{tree}"\n)',
        text,
    )
    text = re.sub(
        r'EXPECTED_OUTPUT_CANONICAL_HASH = \(\s*"[^"]+"\s*\)',
        f'EXPECTED_OUTPUT_CANONICAL_HASH = (\n    "{canon}"\n)',
        text,
    )
    block = "EXPECTED_FIELD_HASHES = {\n"
    for k, v in sorted(fh.items()):
        block += f'    "{k}": (\n        "{v}"\n    ),\n'
    block += "}"
    text = re.sub(r"EXPECTED_FIELD_HASHES = \{[^}]+\}", block, text, count=1, flags=re.DOTALL)
    test_py.write_text(text, encoding="utf-8", newline="\n")
    print(f"pinned {task}: tree={tree[:12]}... canon={canon[:12]}...")


def main() -> None:
    for spec in TASKS_PIN:
        pin(*spec)


if __name__ == "__main__":
    main()
