#!/usr/bin/env python3
import json
import sys
from pathlib import Path

sys.path.insert(0, "/repo/tasks/ts-mmo-loot-table-audit/tests")
import test_outputs as t  # noqa: E402

lab = Path("/app/loot_table_lab")
ref = t.audit_py(lab, Path("/tmp/mmo_ref.json"))
got = json.loads(Path("/app/loot_table_audit.json").read_text(encoding="utf-8"))
print("py", ref["drop_selection"])
print("ts", got["drop_selection"])
py_ok = [r for r in ref["roll_evaluations"] if r["status"] == "ok"]
ts_ok = [r for r in got["roll_evaluations"] if r["status"] == "ok"]
print("py_ok_items", sorted({r["item_id"] for r in py_ok}))
print("ts_ok_items", sorted({r["item_id"] for r in ts_ok}))
print("py_ok_count", len(py_ok), "ts_ok_count", len(ts_ok))
for i, (a, b) in enumerate(zip(ref["roll_evaluations"], got["roll_evaluations"])):
    if a != b:
        print("diff", i, a.get("roll_key"), a.get("status"), b.get("status"), a.get("item_id"), b.get("item_id"))
