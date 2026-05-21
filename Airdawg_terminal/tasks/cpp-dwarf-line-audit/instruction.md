The read-only DWARF line lab under `/app/dwarf_lab/` holds `policies.json`, `address_weights.json`, `freeze_overrides.json`, `cu_state.json`, control flags under `control/`, every `line_shards/*.json` shard, and `SPEC.md`. Read the specification in full before coding; it defines ingest order, maintenance and tag suppression, prologue merge with last-wins overrides, CU integrity counts, address-bucket constrained eviction, adjacent-pair forbids, effective statement-flag propagation along address order, statement gap classification (`expected_break` versus `unexpected_break`), transitive address-share propagation with banker's rounding, optional attribution keys, and canonical JSON.

Implement in C++ under `/app/src/` as a program built to `/app/bin/dwarf_audit`. The binary reads `DWLA_LAB_DIR` and `DWLA_AUDIT_PATH`, defaulting to `/app/dwarf_lab/` and `/app/dwarf_audit.json`, and with no arguments writes exactly that audit file. Do not modify anything under `/app/dwarf_lab/`. The audit file must be the only new artifact at the configured output path.

**Output contract (see SPEC “effective_lines required row keys” and summary definitions):**

- Every `effective_lines` row must include all required keys listed in SPEC — including boolean fields (`experimental`, `prologue_marked`, `end_sequence`, `epilogue_begin`, `prologue_end`, `is_stmt`, etc.) even when `false`. Do not omit keys because they are default-valued.
- The per-row propagated share field is named **`effective_address_share`** (exact key; six decimal places). Do not use `address_share` or other variants.
- **`summary.line_file_count`** is the count of `line_shards/*.json` shard files under the lab directory, **not** the number of distinct `file_id` values in ingested rows.

Write `/app/dwarf_audit.json` as canonical UTF-8 JSON with two-space indentation, lexicographically sorted keys at every depth, ASCII escaping, and exactly one trailing newline. Top-level keys are exactly `effective_lines`, `gap_findings`, and `summary`. Rows and findings sort orders and optional-key omission rules follow the specification.
