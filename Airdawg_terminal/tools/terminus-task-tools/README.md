# Terminus task tools (local)

Stdlib-only helpers for **Snorkel TB-2.0** task folders under `tasks/<name>/`.

## CLI

From the **repository root** (paths can be absolute):

```text
python tools/terminus-task-tools/terminus_zip.py clean     tasks/<name>
python tools/terminus-task-tools/terminus_zip.py build    tasks/<name>
python tools/terminus-task-tools/terminus_zip.py verify   tasks/<name>.zip
python tools/terminus-task-tools/terminus_zip.py verify-task tasks/<name>
python tools/terminus-task-tools/terminus_zip.py leak-check tasks/<name>
python tools/terminus-task-tools/terminus_zip.py preflight tasks/<name>
python tools/terminus-task-tools/fixture_sha256.py       tasks/<name>/environment/.../file.bin
```

- **fixture_sha256.py** — prints SHA-256 hex of raw file bytes (tab-separated digest and path per file), or a single digest for `--stdin` (pipe fixture bytes from the shell). Use when pinning `EXPECTED_INPUT_HASHES` without fragile `python -c` one-liners on Windows.

- **clean** — drops `__pycache__`, `.pytest_cache`, `.ruff_cache`, `local-audit`, `local-plan`, `_local_audit`, root dev scripts (`run_oracle_local.py`, …), `.pyc`, `.DS_Store`.
- **build** — flat zip with `/` arcnames; omits `rubrics.txt` and cache dirs. Default output: `tasks/<name>.zip` (sibling of the task directory). **Aborts** if `tests/test.sh` is missing the Snorkel `if [ $? -eq 0 ]; then` reward tail, uses `pytest && echo 1`, or has `RC=$?` / `exit "$RC"`. Run on every revise/rebuild, not only new tasks.
- **verify** / **verify-task** — rejects backslashes in names, missing required entries, `rubrics.txt` inside the zip, or `tasks/` prefixes.
- **leak-check** — scans `instruction.md`, `tests/test_outputs.py`, `rubrics.txt`, and `environment/**/SPEC.md` for the same forbidden substrings as the project leakage grep.
- **preflight** — `ruff check <task>` + **leak-check** + `codebase_size` match + **Dockerfile must include `tmux` and `asciinema`** (terminus-2) + `tests/test.sh` Snorkel reward-tail check. Run **before** `build` on every upload/revision cycle.
- **build** — also runs **`ruff check` on the full task directory** (including `solution/*.py`) and **blocks** the zip on failure (same as CodeBuild `run_static_checks.py`). Requires `pip install ruff==0.6.9` on the host running the CLI.
- **Bulk tmux patch** — from repo root: `python tools/patch_dockerfile_tmux.py` (adds tmux/asciinema to Dockerfiles missing them).

Use `python tools/terminus-task-tools/terminus_zip.py --help` for flags (`build -o` custom zip path).

## Cursor

Rule **Terminus zip tools** (`.cursor/rules/terminus-zip-tools.mdc`) applies under `tasks/**` so agents default to these commands instead of retyping inline Python.
