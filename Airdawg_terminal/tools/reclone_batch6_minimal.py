#!/usr/bin/env python3
"""Re-clone batch6 tasks with minimal safe renames only."""
import shutil
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
TASKS = REPO / "tasks"

JOBS = [
    ("go-makefile-target-audit", "go-abi-stub-link-audit", [
        ("go-abi-stub-link-audit", "go-makefile-target-audit"),
        ("abi_lab", "make_lab"),
        ("abi_stub_audit.json", "makefile_target_audit.json"),
        ("ABI_", "MAKE_"),
        ("abistub", "maketarget"),
    ], "abi_lab", "make_lab"),
    ("rust-toml-table-merge", "rust-helm-values-merge", [
        ("rust-helm-values-merge", "rust-toml-table-merge"),
        ("helm_lab", "toml_lab"),
        ("helm_values_audit.json", "toml_table_audit.json"),
        ("HVM_", "TOML_"),
    ], "helm_lab", "toml_lab"),
    ("rust-sstable-level-audit", "rust-wal-segment-replay", [
        ("rust-wal-segment-replay", "rust-sstable-level-audit"),
        ("wal_lab", "sstable_lab"),
        ("wal_replay_audit.json", "sstable_level_audit.json"),
        ("WAL_", "SST_"),
    ], "wal_lab", "sstable_lab"),
    ("cpp-numa-node-audit", "cpp-cgroup-slice-audit", [
        ("cpp-cgroup-slice-audit", "cpp-numa-node-audit"),
        ("cgroup_lab", "numa_lab"),
        ("cgroup_audit.json", "numa_node_audit.json"),
        ("CGROUP_", "NUMA_"),
    ], "cgroup_lab", "numa_lab"),
    ("ts-unit-chain-convert", "ts-lab-calibration-audit", [
        ("ts-lab-calibration-audit", "ts-unit-chain-convert"),
        ("calibration_lab", "units_lab"),
        ("calibration_audit.json", "unit_chain_audit.json"),
        ("CAL_", "UNIT_"),
    ], "calibration_lab", "units_lab"),
    ("bash-udev-rule-audit", "bash-sudoers-merge-audit", [
        ("bash-sudoers-merge-audit", "bash-udev-rule-audit"),
        ("sudoers_lab", "udev_lab"),
        ("sudoers_audit.json", "udev_rule_audit.json"),
        ("SUDO_", "UDEV_"),
        ("sudoers", "udev"),
    ], "sudoers_lab", "udev_lab"),
    ("bash-tmpfiles-snippet-audit", "bash-pam-stack-audit", [
        ("bash-pam-stack-audit", "bash-tmpfiles-snippet-audit"),
        ("pam_lab", "tmpfiles_lab"),
        ("pam_stack_audit.json", "tmpfiles_snippet_audit.json"),
        ("PAM_", "TMPF_"),
        ("pam_stack", "tmpfiles_snippet"),
        ("pam_audit_ref", "tmpfiles_audit_ref"),
    ], "pam_lab", "tmpfiles_lab"),
    ("bash-auditd-path-audit", "bash-cron-spool-audit", [
        ("bash-cron-spool-audit", "bash-auditd-path-audit"),
        ("cron_lab", "auditd_lab"),
        ("cron_spool_audit.json", "auditd_path_audit.json"),
        ("CRON_", "AUDD_"),
        ("cron_spool", "auditd_path"),
        ("cron_audit_ref", "auditd_audit_ref"),
    ], "cron_lab", "auditd_lab"),
]


def reclone(dst: str, src: str, pairs: list[tuple[str, str]], old_lab: str, new_lab: str) -> None:
    dst_p = TASKS / dst
    if dst_p.exists():
        shutil.rmtree(dst_p)
    shutil.copytree(
        TASKS / src,
        dst_p,
        ignore=shutil.ignore_patterns("logs", "__pycache__", ".pytest_cache"),
    )
    for f in dst_p.rglob("*"):
        if not f.is_file():
            continue
        if f.suffix not in {
            ".md", ".txt", ".json", ".sh", ".py", ".toml", ".go", ".rs", ".ts", ".tsx", ".schema.json"
        }:
            continue
        text = f.read_text(encoding="utf-8")
        orig = text
        for a, b in sorted(pairs, key=lambda x: -len(x[0])):
            text = text.replace(a, b)
        if text != orig:
            f.write_text(text, encoding="utf-8", newline="\n")
    lab_src = dst_p / "environment" / old_lab
    lab_dst = dst_p / "environment" / new_lab
    if lab_src.is_dir() and not lab_dst.exists():
        lab_src.rename(lab_dst)
    df = dst_p / "environment" / "Dockerfile"
    if df.is_file():
        t = df.read_text(encoding="utf-8").replace(old_lab, new_lab)
        df.write_text(t, encoding="utf-8", newline="\n")
    print(f"ok {dst}")


def main() -> None:
    for job in JOBS:
        reclone(*job)


if __name__ == "__main__":
    main()
