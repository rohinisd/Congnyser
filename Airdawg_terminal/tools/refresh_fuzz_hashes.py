#!/usr/bin/env python3
import hashlib
import sys
from pathlib import Path

lab = Path(sys.argv[1])
for p in sorted(lab.rglob("*")):
    if p.is_file():
        rel = p.relative_to(lab).as_posix()
        h = hashlib.sha256(p.read_bytes()).hexdigest()
        print(f'    "{rel}": "{h}",')
