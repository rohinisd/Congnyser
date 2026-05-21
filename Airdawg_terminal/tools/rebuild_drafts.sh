#!/usr/bin/env bash
cd /mnt/c/Users/rohin/Projects/Airdawg_terminal
for t in go-ini-section-merge rust-sstable-level-audit bash-tmpfiles-snippet-audit rust-toml-table-merge cpp-numa-node-audit go-makefile-target-audit ts-unit-chain-convert bash-auditd-path-audit; do
  echo "=== $t ==="
  python3 tools/terminus-task-tools/terminus_zip.py preflight "tasks/$t" 2>&1 | tail -3
  python3 tools/terminus-task-tools/terminus_zip.py clean "tasks/$t" >/dev/null 2>&1
  python3 tools/terminus-task-tools/terminus_zip.py build "tasks/$t" 2>&1 | tail -3
done
