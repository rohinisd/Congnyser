---
name: terminus-task-creator
description: >-
  Author or revise Terminus Edition-2 tasks under tasks/<name>/ with correct
  layout, Dockerfile deps, Snorkel-compliant tests/test.sh reward tail,
  leakage-free instruction/tests, and preflight before every zip build. Use when
  creating a new task, fixing review feedback, rebuilding tasks/<name>.zip after
  any change to tests/test.sh, or before Snorkel upload/revision.
disable-model-invocation: true
---

# Terminus task creator

Author **one** new task under `tasks/<name>/`. Ground truth: `.cursor/rules/terminus-project.mdc`.

**Do not default to Python** for the agent solution unless the user asks — use Go, Rust, TypeScript, C++, or bash per `task.toml` `[metadata] languages`.

---

## New-task checklist (in order)

1. Copy `default-template/` → `tasks/<name>/` (or clone a sibling task in the same language family).
2. Fill `instruction.md`, `environment/` (≥22 files for `small`), `solution/solve.sh`, `tests/test_outputs.py`, `task.toml`, `rubrics.txt`.
3. **`tests/test.sh` — Snorkel static check (mandatory)** — see below.
4. `environment/Dockerfile`: pinned `@sha256`, pre-install **pytest==8.4.1** + **pytest-json-ctrf==0.3.5** (+ any imports tests use), plus **`tmux`** and **`asciinema`** (terminus-2 harness; `allow_internet=false` blocks runtime install). No `COPY solution/` or `COPY tests/`. Bulk-fix: `python tools/patch_dockerfile_tmux.py`.
5. `task.toml`: `version = "2.0"`, `difficulty = "hard"`, `codebase_size = "small"`, `[environment] workdir = "/app"`, `allow_internet = false`.
6. Leakage grep (zero hits) per `terminus-project.mdc`.
7. `python tools/terminus-task-tools/terminus_zip.py preflight tasks/<name>` — must pass (includes reward-tail check).
8. Docker oracle: `bash /solution/solve.sh && bash /tests/test.sh` with `--network=none`.
9. `terminus_zip.py build` → flat `tasks/<name>.zip` (no `rubrics.txt` inside). **`build` aborts** if reward tail is wrong.
10. Append row to `tasks/REGISTRY.md`.

---

## Before first Snorkel upload (blocking — avoids revision loops)

Run this **after** steps 7–9 for the task you are shipping. Do **not** upload an old zip after local edits.

| Step | Command / check |
|------|------------------|
| Oracle | `stb harbor run -a oracle -p ./tasks/<name>` → reward **1.0** |
| Preflight | `terminus_zip.py preflight tasks/<name>` → must print `Dockerfile OK (tmux + asciinema)` |
| Build | `terminus_zip.py build tasks/<name>` → confirm zip **mtime** changed |
| Zip sanity | Open `tasks/<name>.zip` → `environment/Dockerfile` contains **`tmux`** and **`asciinema`** |
| Rubrics | Paste `tasks/<name>/rubrics.txt` into platform (never inside zip) |
| Difficulty (optional) | One `stb harbor run -m @openai/gpt-5.2` trial if you need a difficulty hint before spend |

### Do not confuse platform errors

| Snorkel signal | Action |
|----------------|--------|
| `Failed to start tmux session` + `verifier_did_not_run 0/10` | **Infra / bad zip** — confirm tmux in uploaded Dockerfile; escalate Snorkel if zip is correct. **Do not** revise SPEC. |
| `Difficulty: EASY` / `TRIVIAL` with agents that **ran** | Harden task (compound rules), re-oracle, rebuild zip. |
| `ballot_collision_count` / summary counter mismatches | Add **formulas + pipeline stage** to `SPEC.md` (see `go-vote-term-reconcile` lesson). |

### Audit / merge tasks — SPEC requirements

For every `summary` counter in `instruction.md` / `SPEC.md`:

- State **which stream** (raw ingest vs post-filter vs survivors `S`).
- Give the **formula** (e.g. `Σ_g max(0, |g|−1)` over groups keyed by `(ballot_key, choice_id)`).
- Distinguish similarly named counters (`ballot_collision_count` ≠ `merge_contested_group_count`).

For weight normalization: **`ballot_total` / denominators use published survivors only**, not all merge winners.

---

## Revise / rebuild zip (mandatory — not only new tasks)

Any time you change a task and will upload or re-upload **`tasks/<name>.zip`** (review fix, QC loop, Snorkel **Revise**, local iteration):

1. **Normalize `tests/test.sh` first** — do not zip until this passes:
   - File ends with the Snorkel **`if [ $? -eq 0 ]; then` … `fi`** block (see below).
   - **No** `pytest ... && echo 1 > /logs/verifier/reward.txt` (CodeBuild rejects).
   - **No** `RC=$?`, **no** `exit "$RC"` after pytest.
   - **No** `pip install` / `apt-get` in `test.sh` when `allow_internet = false` — pytest in **`environment/Dockerfile`**.
   - Prefer copying **`default-template/tests/test.sh`** and only changing `python` → `python3` if needed.

2. **`task.toml` `codebase_size` must match file count** (CodeBuild hard-fails on mismatch):

   | `codebase_size` | Files under `environment/` (excl. Dockerfile, docker-compose) |
   |-----------------|------------------------------------------------------------------|
   | `small`         | **20–199**                                                       |
   | `large`         | **200+**                                                         |

   Do **not** set `large` for ~50-file fixtures (e.g. IAM vault with 53 JSON files stays **`small`**). Count with preflight output before zipping.

3. **`ruff check` on the whole task** (CodeBuild scope = `tests/` + **`solution/`** + any other `.py`):

   ```text
   pip install ruff==0.6.9
   python -m ruff check tasks/<name>/
   ```

   After extracting oracle Python into `solution/*.py`, remove dead imports (F401) and unused locals (F841) before zipping.

4. **Preflight, then build** (never hand-roll zip without these):

   ```text
   python tools/terminus-task-tools/terminus_zip.py preflight tasks/<name>
   python tools/terminus-task-tools/terminus_zip.py clean tasks/<name>
   python tools/terminus-task-tools/terminus_zip.py build tasks/<name>
   ```

   `preflight` and **`build`** enforce **ruff**, Snorkel `test.sh` tail, **and** `codebase_size` vs file count.

5. Confirm **`tasks/<name>.zip`** timestamp updated and `build` printed entry count (not blocked).

If you only fixed `instruction.md` / `environment/` / `solution/` and did **not** touch `tests/test.sh`, still run **preflight + build** before upload — do not assume an old zip is still valid.

---

## `tests/test.sh` — Snorkel `run_static_checks.py` reward tail

CodeBuild **fails** if `tests/test.sh` does not end with this block **immediately after** the `pytest` invocation (blank line between pytest and `if` is OK):

```bash
if [ $? -eq 0 ]; then
    echo 1 > /logs/verifier/reward.txt
else
    echo 0 > /logs/verifier/reward.txt
fi
```

### Required properties

| Rule | Why |
|------|-----|
| Use **`if [ $? -eq 0 ]`** directly after pytest | Snorkel grep matches this exact pattern as the file tail |
| **Four spaces** indent inside `if` / `else` branches | Matches platform expected formatting |
| **No** `RC=$?` before the `if` | Breaks static check; also makes `$?` refer to assignment, not pytest |
| **No** `if [ "$RC" -eq 0 ]` | Not accepted by edition_2 static checks |
| **No** `exit "$RC"` (or any line) after the `fi` | File must **end** on the reward `fi` block |
| **No** `pytest ... && echo 1 > /logs/verifier/reward.txt` | Snorkel grep requires the `if [ $? -eq 0 ]` block, not `&&` |
| Keep defensive eager writes + WORKDIR guard **before** pytest | Doc-06 crash-safety (see `default-template/tests/test.sh`) |
| **No** `pip install` in `test.sh` when `allow_internet = false` | Install `pytest==8.4.1` + `pytest-json-ctrf==0.3.5` in Dockerfile |

### Canonical full script

**Copy verbatim from `default-template/tests/test.sh`** when creating a task, then only change `python` → `python3` if the Docker image has no `python` symlink:

```bash
#!/bin/bash
mkdir -p /logs/verifier

echo 0 > /logs/verifier/reward.txt
echo '{"version":"1.0.0","results":{"tool":{"name":"pytest"},"summary":{"tests":0,"passed":0,"failed":0,"skipped":0},"tests":[]}}' > /logs/verifier/ctrf.json

if [ "$PWD" = "/" ]; then
    echo "Error: No working directory set. Please set a WORKDIR in your Dockerfile before running this script."
    exit 1
fi

python3 -m pytest -o cache_dir=/tmp/pytest_cache \
  --ctrf /logs/verifier/ctrf.json /tests/test_outputs.py -rA

if [ $? -eq 0 ]; then
    echo 1 > /logs/verifier/reward.txt
else
    echo 0 > /logs/verifier/reward.txt
fi
```

### Self-check before zip (create **and** revise)

```powershell
# From repo root (Docker — no host Python required)
docker run --rm -v "${PWD}:/repo:ro" -w /repo python:3.13-slim-bookworm `
  python tools/terminus-task-tools/terminus_zip.py preflight tasks/<name>
docker run --rm -v "${PWD}:/repo:ro" -w /repo python:3.13-slim-bookworm `
  python tools/terminus-task-tools/terminus_zip.py build tasks/<name>
```

`preflight` and **`build`** both fail if the Snorkel tail is missing, `RC=$?` / `exit "$RC"` is present, or `pytest && echo 1` is used.

### Bulk-fix existing tasks

If older tasks used `RC=$?` / `exit "$RC"`:

```powershell
docker run --rm -v C:\Users\rohin\Projects\Airdawg_terminal:/repo:rw -w /repo python:3.13-slim-bookworm `
  python tools/fix_test_sh_reward_tail.py
```

Then rebuild zips:

```powershell
# From repo root — preflight + clean + build every task with task.toml
python tools/batch_preflight_build.py
# Or legacy wrapper:
.\tools\rebuild_all_zips.ps1
```

Output: `tasks/<name>.zip` (sibling of `tasks/<name>/`, one per task).

---

## Ruff scope (CodeBuild BUILD phase)

`run_static_checks.py --version edition_2` runs **`ruff check` on the entire uploaded task directory**, not only `tests/`. Any Python under **`solution/`** (e.g. `oracle_reloc.py` extracted from `solve.sh`) must be lint-clean before zip.

| Failure | Fix |
|---------|-----|
| F401 unused import | Remove the import (e.g. leftover `import hashlib`) |
| F841 unused variable | Delete or use the binding |
| `ruff` missing locally | `pip install ruff==0.6.9` then re-run `terminus_zip build` |

`terminus_zip build` now runs the same ruff gate so a green zip implies CodeBuild ruff will pass.

---

## What Snorkel static check does *not* block

- `instruction_check` LLMaJ warnings (e.g. “too much Go path detail”) — **advisory** on cycle 1; fix if reviewer asks, not required for BUILD pass.
- Missing Harbor GPT-5.2 / Opus trials — platform/agent phase, not zip BUILD.

---

## Related

| Resource | Role |
|----------|------|
| `default-template/tests/test.sh` | Canonical verifier script |
| `.cursor/rules/terminus-project.mdc` | Fatal mistakes, zip, leakage |
| `.cursor/rules/tb2-verifier-crash-safety.mdc` | Crash-safety + no-network |
| `.cursor/rules/tb2-static-checks-pipeline.mdc` | Full CodeBuild gate list |
| `terminus-task-qc-oracle` skill | Oracle + local-qc loop after authoring |
| `terminus-task-tools-home` skill | `terminus_zip.py` CLI |
| `snorkel-experts-e2e` skill | Platform upload after zip is green |
