#!/usr/bin/env bash
cd /mnt/c/Users/rohin/Projects/Airdawg_terminal
for t in "$@"; do
  echo "=== $t ==="
  grep -nE 'SPEC\.md|EXPECTED_INPUT' "tasks/$t/tests/test_outputs.py" | head -5
done
