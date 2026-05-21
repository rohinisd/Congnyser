#!/usr/bin/env python3
"""Print SHA-256 hashes for all files under task/environment (excl Dockerfile)."""
import hashlib
import sys
from pathlib import Path

def main() -> None:
    env = Path(sys.argv[1]) / "environment"
    for p in sorted(env.rglob("*")):
        if not p.is_file() or p.name in ("Dockerfile", "docker-compose.yaml"):
            continue
        rel = p.relative_to(env).as_posix()
        h = hashlib.sha256(p.read_bytes()).hexdigest()
        print(f'    "{rel}": "{h}",')

if __name__ == "__main__":
    main()
