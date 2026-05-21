#!/usr/bin/env python3
"""Second-pass fixes for batch 6 cloned tasks."""
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
TASKS = REPO / "tasks"

FILE_RENAMES = [
    ("bash-fstab-mount-audit", "fstab_lab", "chains.json", "mount_classes.json"),
    ("bash-fstab-mount-audit", "fstab_lab", "protocol_aliases.json", "fstype_aliases.json"),
]

PATCHES: list[tuple[str, list[tuple[str, str]]]] = [
    (
        "bash-fstab-mount-audit",
        [
            ("INPUT", "LOCAL"),
            ("OUTPUT", "NETWORK"),
            ("FORWARD", "VIRTUAL"),
            ("load_json(\"protocol_aliases.json\")", "load_json(\"fstype_aliases.json\")"),
            ("protocol_aliases", "fstype_aliases"),
            ("jump_chain", "depends_mount"),
            ("jump_chain_norm", "depends_mount_norm"),
            ("test_integrity_bad_jump", "test_integrity_bad_depends"),
            ("bad_jump", "bad_depends"),
            ("normalized_rules", "normalized_entries"),
            ("ingested_rule_count", "ingested_entry_count"),
            ("normalized_rule_count", "normalized_entry_count"),
            ("effective_rule_count", "effective_entry_count"),
            ("duplicate_rule_id", "duplicate_entry_id"),
            ("rule_id", "entry_id"),
            ("r-exp-drop", "e-exp-drop"),
        ],
    ),
    (
        "rust-toml-table-merge",
        [
            ("HVM_", "TOML_"),
            ("/app/helm_lab", "/app/toml_lab"),
            ("helm_values_audit.json", "toml_table_audit.json"),
            ("helm_values_merge", "toml_table_merge"),
        ],
    ),
    (
        "rust-sstable-level-audit",
        [
            ("WAL_", "SST_"),
            ("/app/wal_lab", "/app/sstable_lab"),
            ("wal_replay_audit.json", "sstable_level_audit.json"),
            ("wal_segment_replay", "sstable_level_audit"),
        ],
    ),
    (
        "cpp-numa-node-audit",
        [
            ("CGROUP_", "NUMA_"),
            ("/app/cgroup_lab", "/app/numa_lab"),
            ("cgroup_audit.json", "numa_node_audit.json"),
            ("cgroup_slice_audit", "numa_node_audit"),
        ],
    ),
    (
        "ts-unit-chain-convert",
        [
            ("CAL_", "UNIT_"),
            ("/app/calibration_lab", "/app/units_lab"),
            ("calibration_audit.json", "unit_chain_audit.json"),
            ("lab_calibration", "unit_chain"),
        ],
    ),
    (
        "bash-tmpfiles-snippet-audit",
        [
            ("PAM_", "TMPF_"),
            ("/app/pam_lab", "/app/tmpfiles_lab"),
            ("pam_stack_audit", "tmpfiles_snippet_audit"),
        ],
    ),
    (
        "bash-auditd-path-audit",
        [
            ("CRON_", "AUDD_"),
            ("/app/cron_lab", "/app/auditd_lab"),
            ("cron_spool_audit", "auditd_path_audit"),
        ],
    ),
    (
        "bash-udev-rule-audit",
        [
            ("SUDO_", "UDEV_"),
            ("/app/sudoers_lab", "/app/udev_lab"),
            ("sudoers_audit", "udev_rule_audit"),
        ],
    ),
]


def apply(task: str, pairs: list[tuple[str, str]]) -> None:
    root = TASKS / task
    for path in root.rglob("*"):
        if not path.is_file() or path.suffix == ".pyc" or "logs" in path.parts:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        orig = text
        for a, b in sorted(pairs, key=lambda x: -len(x[0])):
            text = text.replace(a, b)
        if text != orig:
            path.write_text(text, encoding="utf-8", newline="\n")


def main() -> None:
    for task, lab, old, new in FILE_RENAMES:
        p = TASKS / task / "environment" / lab / old
        dst = TASKS / task / "environment" / lab / new
        if p.is_file() and not dst.exists():
            p.rename(dst)
            print(f"renamed {task}/{old} -> {new}")
    for task, pairs in PATCHES:
        apply(task, pairs)
        print(f"patched {task}")


if __name__ == "__main__":
    main()
