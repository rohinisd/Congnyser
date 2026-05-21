#!/usr/bin/env bash
set -u
cd /mnt/c/Users/rohin/Projects/Airdawg_terminal
for t in "$@"; do
  echo "=== $t ==="
  spec=$(find "tasks/$t/environment" -name SPEC.md 2>/dev/null | head -1)
  if [ -n "$spec" ]; then
    actual=$(sha256sum "$spec" | cut -d' ' -f1)
    expected=$(grep -E '"SPEC.md":' "tasks/$t/tests/test_outputs.py" 2>/dev/null | head -1 | sed -E 's/.*"([0-9a-f]{64})".*/\1/')
    echo "  spec=$spec"
    echo "  actual=$actual"
    echo "  expected=$expected"
    if [ "$actual" = "$expected" ]; then
      echo "  MATCH"
    else
      echo "  DRIFT"
    fi
  else
    echo "  no SPEC.md"
  fi
done
