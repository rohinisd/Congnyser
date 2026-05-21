#!/usr/bin/env python3
"""Scaffold Terminus batch 6 tasks (#51-#60) from proven templates."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
TASKS = REPO / "tasks"

SKIP_DIRS = {"logs", "__pycache__", ".pytest_cache", ".ruff_cache"}
SKIP_FILES = {".pyc", ".DS_Store"}


def apply_replacements(text: str, pairs: list[tuple[str, str]]) -> str:
    for old, new in sorted(pairs, key=lambda x: -len(x[0])):
        text = text.replace(old, new)
    return text


def copy_task(src: str, dst: str, pairs: list[tuple[str, str]]) -> None:
    src_path = TASKS / src
    dst_path = TASKS / dst
    if dst_path.exists():
        shutil.rmtree(dst_path)
    for root, dirs, files in os.walk(src_path):
        root_p = Path(root)
        rel = root_p.relative_to(src_path)
        if any(part in SKIP_DIRS for part in rel.parts):
            dirs[:] = []
            continue
        out_root = dst_path / rel
        out_root.mkdir(parents=True, exist_ok=True)
        for name in files:
            if name in SKIP_FILES:
                continue
            src_f = root_p / name
            rel_f = rel / name
            out_f = dst_path / rel_f
            if name == "Dockerfile":
                text = src_f.read_text(encoding="utf-8")
                text = apply_replacements(text, pairs)
                out_f.write_text(text, encoding="utf-8", newline="\n")
                continue
            if src_f.suffix in {".md", ".txt", ".json", ".sh", ".py", ".toml", ".schema.json"}:
                text = src_f.read_text(encoding="utf-8")
                text = apply_replacements(text, pairs)
                out_f.write_text(text, encoding="utf-8", newline="\n")
            else:
                shutil.copy2(src_f, out_f)


def patch_toml(dst: str, *, category: str, languages: list[str], tags: list[str]) -> None:
    path = TASKS / dst / "task.toml"
    text = path.read_text(encoding="utf-8")
    text = re.sub(r'category = "[^"]+"', f'category = "{category}"', text)
    lang = ", ".join(f'"{x}"' for x in languages)
    text = re.sub(r"languages = \[[^\]]+\]", f"languages = [{lang}]", text)
    tag = ", ".join(f'"{t}"' for t in tags)
    text = re.sub(r"tags = \[[^\]]+\]", f"tags = [{tag}]", text)
    path.write_text(text, encoding="utf-8", newline="\n")


def input_tree_sha(lab: Path) -> str:
    hasher = hashlib.sha256()
    for entry in sorted(lab.rglob("*"), key=lambda p: p.relative_to(lab).as_posix()):
        if not entry.is_file():
            continue
        rel = entry.relative_to(lab).as_posix()
        hasher.update(rel.encode("utf-8"))
        hasher.update(b"\0")
        hasher.update(entry.read_bytes())
        hasher.update(b"\0")
    return hasher.hexdigest()


def canonical_sha(report: Path) -> str:
    return hashlib.sha256(report.read_bytes()).hexdigest()


def field_hashes(report: dict, fields: list[str]) -> dict[str, str]:
    out: dict[str, str] = {}
    for field in fields:
        key = field.split(".", 1)[1]
        blob = json.dumps(
            report["summary"][key],
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=True,
        )
        out[field] = hashlib.sha256(blob.encode("utf-8")).hexdigest()
    return out


def pin_hashes_in_tests(task: str, env_prefix: str, lab_dir: str, report_name: str, field_list: list[str]) -> None:
    test_py = TASKS / task / "tests" / "test_outputs.py"
    text = test_py.read_text(encoding="utf-8")
    lab = TASKS / task / "environment" / lab_dir
    report = Path(f"/app/{report_name}")

    # Run oracle locally via docker
    tag = f"td2-pin-{task}"
    env_dir = TASKS / task / "environment"
    task_dir = TASKS / task
    logs = task_dir / "logs" / "verifier"
    logs.mkdir(parents=True, exist_ok=True)
    subprocess.run(["docker", "build", "-t", tag, str(env_dir)], check=True, capture_output=True)
    td = str(task_dir).replace("\\", "/")
    subprocess.run(
        [
            "docker",
            "run",
            "--rm",
            "--network=none",
            "-v",
            f"{td}/solution:/solution:ro",
            "-v",
            f"{td}/tests:/tests:ro",
            "-v",
            f"{td}/logs/verifier:/logs/verifier",
            tag,
            "bash",
            "-c",
            "bash /solution/solve.sh",
        ],
        check=True,
        capture_output=True,
    )
    out_local = task_dir / report_name
    # docker wrote to /app inside container - need copy out
    subprocess.run(
        [
            "docker",
            "run",
            "--rm",
            "--network=none",
            "-v",
            f"{td}/solution:/solution:ro",
            "-v",
            f"{td}:/app:rw",
            tag,
            "bash",
            "-c",
            f"bash /solution/solve.sh && test -f /app/{report_name}",
        ],
        check=True,
    )
    report_path = task_dir / report_name
    if not report_path.is_file():
        raise SystemExit(f"missing report after oracle: {report_path}")
    rep = json.loads(report_path.read_text(encoding="utf-8"))
    tree = input_tree_sha(lab)
    canon = canonical_sha(report_path)
    fh = field_hashes(rep, field_list)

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
    report_path.unlink(missing_ok=True)


# --- Task definitions -------------------------------------------------------

IPTABLES_BASE = [
    ("bash-iptables-rule-audit", "bash-fstab-mount-audit"),
    ("iptables_lab", "fstab_lab"),
    ("iptables_audit", "fstab_mount_audit"),
    ("iptables_audit.json", "fstab_mount_audit.json"),
    ("IPTR_", "FSTB_"),
    ("iptables rule", "fstab mount"),
    ("iptables", "fstab"),
    ("Iptables", "Fstab"),
    ("chain_profiles", "mount_class_profiles"),
    ("normalized_rules", "normalized_entries"),
    ("ingested_rule_count", "ingested_entry_count"),
    ("normalized_rule_count", "normalized_entry_count"),
    ("effective_rule_count", "effective_entry_count"),
    ("duplicate_rule_id", "duplicate_entry_id"),
    ("rule_id", "entry_id"),
    ("match_fingerprint", "mount_fingerprint"),
    ("custom_chains", "custom_mount_classes"),
    ("chains.json", "mount_classes.json"),
    ("chain_capacity", "class_capacity"),
    ("require_jump_pair", "require_dep_pair"),
    ("forbid_port_overlap", "forbid_option_overlap"),
    ("jump_pair_missing_id", "dep_pair_missing_id"),
    ("port_overlap_partner_id", "option_overlap_partner_id"),
    ("evicted_chain_share", "evicted_class_share"),
    ("jump_chain", "depends_mount"),
    ("jump_chain_norm", "depends_mount_norm"),
    ("JUMP", "DEPENDS"),
    ("jump_cycle", "depends_cycle"),
    ("bad_jump", "bad_depends"),
    ("missing_chain", "missing_mount_class"),
    ("orphan_chain", "orphan_mount_class"),
    ("unreachable_chain", "unreachable_mount_class"),
    ("cycle_detected", "cycle_detected"),
    ('"INPUT", "OUTPUT", "FORWARD"', '"LOCAL", "NETWORK", "VIRTUAL"'),
    ('"INPUT"', '"LOCAL"'),
    ('"OUTPUT"', '"NETWORK"'),
    ('"FORWARD"', '"VIRTUAL"'),
    ("protocol_aliases.json", "fstype_aliases.json"),
    ("protocol", "fstype"),
    ("protocol_norm", "fstype_norm"),
    ("src_cidr", "device_pattern"),
    ("dst_cidr", "mount_point"),
    ("src_cidr_norm", "device_pattern_norm"),
    ("dst_cidr_norm", "mount_point_norm"),
    ("src_port", "mount_opts_a"),
    ("dst_port", "mount_opts_b"),
    ("src_port_norm", "mount_opts_a_norm"),
    ("dst_port_norm", "mount_opts_b_norm"),
    ("port_overlap", "option_overlap"),
    ("parse_ports", "parse_opts"),
    ("ports_to_canonical", "opts_to_canonical"),
    ("port_covers", "opt_covers"),
    ("normalize_cidr", "normalize_path"),
    ("cidr_covers", "path_covers"),
    ('"rules"', '"entries"'),
    ("bash-iptables-rule-audit", "bash-fstab-mount-audit"),
]

SUDOERS_BASE = [
    ("bash-sudoers-merge-audit", "bash-udev-rule-audit"),
    ("sudoers_lab", "udev_lab"),
    ("sudoers_audit", "udev_rule_audit"),
    ("sudoers_audit.json", "udev_rule_audit.json"),
    ("SUDO_", "UDEV_"),
    ("sudoers", "udev"),
    ("Sudoers", "Udev"),
    ("host_profiles", "subsystem_profiles"),
    ("normalized_entries", "normalized_rules"),
    ("entry_id", "rule_id"),
    ("privilege_fingerprint", "match_fingerprint"),
    ("host_norm", "subsystem"),
    ("host_capacity", "subsystem_capacity"),
    ("require_cmd_pair", "require_attr_pair"),
    ("forbid_cmd_overlap", "forbid_attr_overlap"),
    ("cmd_overlap_partner_id", "attr_overlap_partner_id"),
    ("Cmnd_Alias", "Attr_Alias"),
    ("alias_registry.json", "attr_registry.json"),
    ("alias_", "attr_"),
    ("principal", "device"),
    ("principal_norm", "device_norm"),
    ("commands", "attrs"),
    ("runas", "group"),
    ("runas_norm", "group_norm"),
    ("nopasswd", "bootproto"),
    ("NOPASSWD", "BOOTPROTO"),
    ("PASSWD", "STATIC"),
    ('"entries"', '"rules"'),
]

VOTE_BASE = [
    ("go-vote-term-reconcile", "go-ini-section-merge"),
    ("vote_lab", "ini_lab"),
    ("vote_reconcile.json", "ini_merge_audit.json"),
    ("VTL_", "INI_"),
    ("vote", "ini"),
    ("Vote", "Ini"),
    ("ballot", "section"),
    ("ballot_id", "section_id"),
    ("effective_votes", "effective_sections"),
    ("evicted_capacity_share", "evicted_key_share"),
    ("term_state.json", "namespace_state.json"),
    ("term_fence", "namespace_fence"),
    ("stale_term", "stale_namespace"),
    ("votes", "pairs"),
    ("vote-row.schema.json", "pair-row.schema.json"),
    ("votereconcile", "inimerge"),
]

BATCH = [
    {
        "dst": "bash-fstab-mount-audit",
        "src": "bash-iptables-rule-audit",
        "pairs": IPTABLES_BASE,
        "category": "system-administration",
        "languages": ["bash"],
        "tags": ["bash", "fstab", "mount-merge", "shadow-pass", "constrained-eviction"],
        "num": 51,
        "fields": [
            "summary.constrained_evicted_count",
            "summary.integrity_finding_count",
            "summary.merge_contested_count",
            "summary.normalized_entry_count",
            "summary.shadow_finding_count",
        ],
        "lab": "fstab_lab",
        "report": "fstab_mount_audit.json",
        "env": "FSTB_",
    },
    {
        "dst": "bash-udev-rule-audit",
        "src": "bash-sudoers-merge-audit",
        "pairs": SUDOERS_BASE,
        "category": "system-administration",
        "languages": ["bash"],
        "tags": ["bash", "udev", "attr-merge", "alias-shadow", "constrained-eviction"],
        "num": 52,
        "fields": [
            "summary.constrained_evicted_count",
            "summary.integrity_finding_count",
            "summary.merge_contested_count",
            "summary.normalized_rule_count",
            "summary.shadow_finding_count",
        ],
        "lab": "udev_lab",
        "report": "udev_rule_audit.json",
        "env": "UDEV_",
    },
    {
        "dst": "bash-tmpfiles-snippet-audit",
        "src": "bash-pam-stack-audit",
        "pairs": [
            ("bash-pam-stack-audit", "bash-tmpfiles-snippet-audit"),
            ("pam_lab", "tmpfiles_lab"),
            ("pam_stack_audit", "tmpfiles_snippet_audit"),
            ("pam_stack_audit.json", "tmpfiles_snippet_audit.json"),
            ("PAM_", "TMPF_"),
            ("pam", "tmpfiles"),
            ("Pam", "Tmpfiles"),
            ("stack_profiles", "path_profiles"),
            ("normalized_modules", "normalized_snippets"),
            ("module_id", "snippet_id"),
            ("stack_fingerprint", "path_fingerprint"),
            ("stack_capacity", "path_capacity"),
            ("require_module_pair", "require_snippet_pair"),
            ("forbid_line_overlap", "forbid_path_overlap"),
            ('"modules"', '"snippets"'),
        ],
        "category": "system-administration",
        "languages": ["bash"],
        "tags": ["bash", "tmpfiles", "snippet-merge", "stack-shadow"],
        "num": 55,
        "fields": [
            "summary.constrained_evicted_count",
            "summary.integrity_finding_count",
            "summary.merge_contested_count",
            "summary.normalized_snippet_count",
            "summary.shadow_finding_count",
        ],
        "lab": "tmpfiles_lab",
        "report": "tmpfiles_snippet_audit.json",
        "env": "TMPF_",
    },
    {
        "dst": "bash-auditd-path-audit",
        "src": "bash-cron-spool-audit",
        "pairs": [
            ("bash-cron-spool-audit", "bash-auditd-path-audit"),
            ("cron_lab", "auditd_lab"),
            ("cron_spool_audit", "auditd_path_audit"),
            ("cron_spool_audit.json", "auditd_path_audit.json"),
            ("CRON_", "AUDD_"),
            ("cron", "auditd"),
            ("Cron", "Auditd"),
            ("job_profiles", "path_profiles"),
            ("normalized_jobs", "normalized_paths"),
            ("job_id", "path_id"),
            ("schedule_fingerprint", "watch_fingerprint"),
            ("host_capacity", "key_capacity"),
            ('"jobs"', '"paths"'),
        ],
        "category": "security",
        "languages": ["bash"],
        "tags": ["bash", "auditd", "watch-merge", "path-shadow"],
        "num": 60,
        "fields": [
            "summary.constrained_evicted_count",
            "summary.integrity_finding_count",
            "summary.merge_contested_count",
            "summary.normalized_path_count",
            "summary.shadow_finding_count",
        ],
        "lab": "auditd_lab",
        "report": "auditd_path_audit.json",
        "env": "AUDD_",
    },
    {
        "dst": "go-ini-section-merge",
        "src": "go-vote-term-reconcile",
        "pairs": VOTE_BASE,
        "category": "system-administration",
        "languages": ["go"],
        "tags": ["go", "ini", "section-merge", "namespace-fence", "constrained-eviction"],
        "num": 53,
        "fields": [],
        "lab": "ini_lab",
        "report": "ini_merge_audit.json",
        "env": "INI_",
        "go": True,
    },
    {
        "dst": "go-makefile-target-audit",
        "src": "go-abi-stub-link-audit",
        "pairs": [
            ("go-abi-stub-link-audit", "go-makefile-target-audit"),
            ("abi_lab", "make_lab"),
            ("abi_stub_audit.json", "makefile_target_audit.json"),
            ("ABI_", "MAKE_"),
            ("abi", "make"),
            ("Abi", "Make"),
            ("stub", "target"),
            ("link_audit", "target_audit"),
            ("abistub", "maketarget"),
        ],
        "category": "build-and-dependency-management",
        "languages": ["go"],
        "tags": ["go", "makefile", "target-dag", "prerequisite-merge"],
        "num": 58,
        "fields": [],
        "lab": "make_lab",
        "report": "makefile_target_audit.json",
        "env": "MAKE_",
        "go": True,
    },
    {
        "dst": "rust-toml-table-merge",
        "src": "rust-helm-values-merge",
        "pairs": [
            ("rust-helm-values-merge", "rust-toml-table-merge"),
            ("helm_lab", "toml_lab"),
            ("helm_values_audit.json", "toml_table_audit.json"),
            ("HELM_", "TOML_"),
            ("helm", "toml"),
            ("Helm", "Toml"),
            ("values", "tables"),
            ("chart", "document"),
        ],
        "category": "build-and-dependency-management",
        "languages": ["rust"],
        "tags": ["rust", "toml", "table-merge", "coalesce-precedence"],
        "num": 56,
        "fields": [],
        "lab": "toml_lab",
        "report": "toml_table_audit.json",
        "env": "TOML_",
        "rust": True,
    },
    {
        "dst": "rust-sstable-level-audit",
        "src": "rust-wal-segment-replay",
        "pairs": [
            ("rust-wal-segment-replay", "rust-sstable-level-audit"),
            ("wal_lab", "sstable_lab"),
            ("wal_replay_audit.json", "sstable_level_audit.json"),
            ("WAL_", "SST_"),
            ("wal", "sstable"),
            ("Wal", "Sstable"),
            ("segment", "level"),
            ("torn_write", "tombstone_gap"),
        ],
        "category": "debugging",
        "languages": ["rust"],
        "tags": ["rust", "sstable", "level-merge", "tombstone-recovery"],
        "num": 54,
        "fields": [],
        "lab": "sstable_lab",
        "report": "sstable_level_audit.json",
        "env": "SST_",
        "rust": True,
    },
    {
        "dst": "cpp-numa-node-audit",
        "src": "cpp-cgroup-slice-audit",
        "pairs": [
            ("cpp-cgroup-slice-audit", "cpp-numa-node-audit"),
            ("cgroup_lab", "numa_lab"),
            ("cgroup_audit.json", "numa_node_audit.json"),
            ("CGROUP_", "NUMA_"),
            ("cgroup", "numa"),
            ("Cgroup", "Numa"),
            ("slice", "node"),
            ("weight", "distance"),
        ],
        "category": "system-administration",
        "languages": ["cpp", "bash"],
        "tags": ["cpp", "numa", "node-tree", "distance-propagation"],
        "num": 57,
        "fields": [],
        "lab": "numa_lab",
        "report": "numa_node_audit.json",
        "env": "NUMA_",
        "cpp": True,
    },
    {
        "dst": "ts-unit-chain-convert",
        "src": "ts-lab-calibration-audit",
        "pairs": [
            ("ts-lab-calibration-audit", "ts-unit-chain-convert"),
            ("calibration_lab", "units_lab"),
            ("calibration_audit.json", "unit_chain_audit.json"),
            ("CAL_", "UNIT_"),
            ("calibration", "unit"),
            ("Calibration", "Unit"),
            ("curve", "chain"),
            ("residual", "conversion_residual"),
        ],
        "category": "scientific-computing",
        "languages": ["typescript"],
        "tags": ["typescript", "unit-conversion", "chain-residual", "calibration-gate"],
        "num": 59,
        "fields": [],
        "lab": "units_lab",
        "report": "unit_chain_audit.json",
        "env": "UNIT_",
        "ts": True,
    },
]

import os  # noqa: E402


def main() -> None:
    for spec in BATCH:
        print(f"clone {spec['src']} -> {spec['dst']}")
        copy_task(spec["src"], spec["dst"], spec["pairs"])
        patch_toml(
            spec["dst"],
            category=spec["category"],
            languages=spec["languages"],
            tags=spec["tags"],
        )
    print("done cloning; run validate_all_tasks.ps1 -Start 51 -End 60 after registry rows added")


if __name__ == "__main__":
    main()
