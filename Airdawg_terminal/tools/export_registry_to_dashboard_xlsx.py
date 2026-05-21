#!/usr/bin/env python3
"""Export tasks/REGISTRY.md rows to an Excel sheet for the Terminus Task Tracker dashboard."""

from __future__ import annotations

import re
import sys
from pathlib import Path

try:
    from openpyxl import Workbook
    from openpyxl.styles import Font
except ImportError:
    print("openpyxl required: pip install openpyxl", file=sys.stderr)
    sys.exit(1)

REPO = Path(__file__).resolve().parents[1]
REGISTRY = REPO / "tasks" / "REGISTRY.md"
OUT = REPO / "tasks" / "Terminus_Task_Dashboard_Import.xlsx"

# Dashboard form columns (required first, then optional)
COLUMNS = [
    "TRAINER NAME",
    "TASK NAME",
    "STATUS",
    "DATE",
    "LANGUAGE",
    "DOMAIN",
    "TASK ID",
    "SUBMITTED ON ID",
    "TASK FOLDER LINK (GDRIVE)",
    "UPLOADED TO SNORKEL",
    "AUTOEVAL REVISION COUNT",
    "MANUAL REVIEW COUNT",
    "LAST REVIEWER REMARKS",
    "ISSUES",
    "NOTE",
]

DEFAULT_TRAINER = "Rohini D"

# Map REGISTRY category -> dashboard DOMAIN label
DOMAIN_MAP = {
    "security": "Security",
    "data-processing": "Data Processing",
    "software-engineering": "Software Engineering",
    "scientific-computing": "Scientific Computing",
    "system-administration": "System Administration",
    "build-and-dependency-management": "Build & Dependency Management",
    "debugging": "Debugging",
    "games": "Games",
    "machine-learning": "Machine Learning",
}

LANG_MAP = {
    "go": "Go",
    "bash": "Bash",
    "cpp": "C++",
    "rust": "Rust",
    "typescript": "TypeScript",
    "python": "Python",
}


def title_lang(raw: str) -> str:
    primary = raw.split(",")[0].strip().lower()
    return LANG_MAP.get(primary, primary.title())


def map_status(raw: str) -> str:
    s = raw.strip().lower()
    if s.startswith("submission-ready"):
        return "Submission Ready"
    if s.startswith("draft"):
        return "In Progress"
    if "pending" in s or "harbor" in s:
        return "In Progress"
    return raw.split("(")[0].strip().title() or "In Progress"


def map_snorkel(status_detail: str) -> str:
    low = status_detail.lower()
    if "resubmit" in low or "re-submit" in low:
        return "Resubmit"
    if "platform" in low and ("hard" in low or "%" in status_detail):
        return "Uploaded (platform feedback)"
    return "Not yet"


def extract_issues(status_detail: str) -> str:
    low = status_detail.lower()
    issues = []
    if "tmux" in low:
        issues.append("tmux infra")
    if "harbor" in low and "pending" in low:
        issues.append("harbor trials pending")
    if "trivial" in low:
        issues.append("difficulty too easy")
    if "draft" in low:
        issues.append("validation pending")
    return "; ".join(issues)


def parse_registry(text: str) -> list[dict]:
    rows: list[dict] = []
    # | # | name | category | difficulty | codebase | langs | milestones | status | date |
    pat = re.compile(
        r"^\|\s*(\d+)\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|?\s*$"
    )
    for line in text.splitlines():
        m = pat.match(line.strip())
        if not m:
            continue
        num, name, category, _diff, _size, langs, _milestones, status_raw, date_raw = m.groups()
        name = name.strip()
        if not name or name.startswith("-"):
            continue
        category = category.strip()
        status_detail = status_raw.strip()
        date = date_raw.strip()
        folder = REPO / "tasks" / name
        folder_link = ""
        if folder.is_dir():
            folder_link = str(folder).replace("\\", "/")

        rows.append(
            {
                "TRAINER NAME": DEFAULT_TRAINER,
                "TASK NAME": name,
                "STATUS": map_status(status_detail),
                "DATE": date,
                "LANGUAGE": title_lang(langs.strip()),
                "DOMAIN": DOMAIN_MAP.get(category.lower(), category.replace("-", " ").title()),
                "TASK ID": num,
                "SUBMITTED ON ID": "",
                "TASK FOLDER LINK (GDRIVE)": folder_link,
                "UPLOADED TO SNORKEL": map_snorkel(status_detail),
                "AUTOEVAL REVISION COUNT": 0,
                "MANUAL REVIEW COUNT": 0,
                "LAST REVIEWER REMARKS": status_detail,
                "ISSUES": extract_issues(status_detail),
                "NOTE": f"Registry #{num}; difficulty {_diff.strip()}; languages {langs.strip()}",
            }
        )
    rows.sort(key=lambda r: int(r["TASK ID"]))
    return rows


def write_xlsx(records: list[dict], path: Path) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "Tasks"
    header_font = Font(bold=True)
    for col, heading in enumerate(COLUMNS, start=1):
        cell = ws.cell(row=1, column=col, value=heading)
        cell.font = header_font
    for row_idx, rec in enumerate(records, start=2):
        for col_idx, key in enumerate(COLUMNS, start=1):
            ws.cell(row=row_idx, column=col_idx, value=rec.get(key, ""))
    ws.freeze_panes = "A2"
    for col in ws.columns:
        max_len = 0
        letter = col[0].column_letter
        for cell in col:
            if cell.value is not None:
                max_len = max(max_len, len(str(cell.value)))
        ws.column_dimensions[letter].width = min(max_len + 2, 60)
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)


def main() -> None:
    if not REGISTRY.is_file():
        print(f"Missing {REGISTRY}", file=sys.stderr)
        sys.exit(1)
    text = REGISTRY.read_text(encoding="utf-8", errors="replace")
    records = parse_registry(text)
    if not records:
        print("No task rows parsed from REGISTRY.md", file=sys.stderr)
        sys.exit(1)
    write_xlsx(records, OUT)
    print(f"Wrote {len(records)} rows -> {OUT}")


if __name__ == "__main__":
    main()
