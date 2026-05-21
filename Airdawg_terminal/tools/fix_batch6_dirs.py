#!/usr/bin/env python3
"""Rename lab dirs and fix Dockerfile COPY after batch6 clone."""
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
TASKS = REPO / "tasks"

RENAMES = [
    ("bash-fstab-mount-audit", "iptables_lab", "fstab_lab"),
    ("bash-udev-rule-audit", "sudoers_lab", "udev_lab"),
    ("bash-tmpfiles-snippet-audit", "pam_lab", "tmpfiles_lab"),
    ("bash-auditd-path-audit", "cron_lab", "auditd_lab"),
    ("go-ini-section-merge", "vote_lab", "ini_lab"),
    ("go-makefile-target-audit", "abi_lab", "make_lab"),
    ("rust-toml-table-merge", "helm_lab", "toml_lab"),
    ("rust-sstable-level-audit", "wal_lab", "sstable_lab"),
    ("cpp-numa-node-audit", "cgroup_lab", "numa_lab"),
    ("ts-unit-chain-convert", "calibration_lab", "units_lab"),
]

GO_FIX = [
    ("go-ini-section-merge", [
        ("VTL_", "INI_"),
        ("vote_lab", "ini_lab"),
        ("vote_reconcile.json", "ini_merge_audit.json"),
        ("votereconcile", "inimerge"),
        ("type vote struct", "type pair struct"),
        ("type voteFile struct", "type pairFile struct"),
        ("Votes []vote", "Pairs []pair"),
        ('json:"votes"', 'json:"pairs"'),
        ("[]vote", "[]pair"),
        ("vote ", "pair "),
        ("vote{", "pair{"),
        ("voteKey", "pairKey"),
        ("voteFile", "pairFile"),
        ("votesIngested", "pairsIngested"),
        ("effective_votes", "effective_sections"),
        ("votes_ingested_count", "pairs_ingested_count"),
    ]),
    ("go-makefile-target-audit", [
        ("ABI_", "MAKE_"),
        ("abi_lab", "make_lab"),
        ("abi_stub_audit.json", "makefile_target_audit.json"),
        ("abistub", "maketarget"),
    ]),
]


def rename_lab(task: str, old: str, new: str) -> None:
    env = TASKS / task / "environment"
    src = env / old
    dst = env / new
    if src.is_dir() and not dst.exists():
        src.rename(dst)
    df = env / "Dockerfile"
    if df.is_file():
        t = df.read_text(encoding="utf-8")
        t = t.replace(f"COPY {old}/", f"COPY {new}/")
        t = t.replace(f"/app/{old}", f"/app/{new}")
        df.write_text(t, encoding="utf-8", newline="\n")


def patch_files(task: str, pairs: list[tuple[str, str]]) -> None:
    root = TASKS / task
    for path in root.rglob("*"):
        if not path.is_file() or path.suffix in {".pyc"}:
            continue
        if "logs" in path.parts:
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
    for task, old, new in RENAMES:
        rename_lab(task, old, new)
        print(f"renamed {task}: {old} -> {new}")
    for task, pairs in GO_FIX:
        patch_files(task, pairs)
        print(f"patched {task}")


if __name__ == "__main__":
    main()
