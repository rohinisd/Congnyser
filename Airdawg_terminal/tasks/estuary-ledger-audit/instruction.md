# Estuary ledger audit

Produce a deterministic JSON audit at `/app/estuary_report.json` from the read-only estuary workspace at `/app/estuary_slots/`. Do not add, modify, rename, or delete any file under `/app/estuary_slots/`; put scratch state under `/app/` or `/tmp/`. All minutes are integers on `[0, 1440)`; time intervals are half-open `[start, end)`.

Implement the audit in **Go** using the standard library. Place your program under `/app` (for example `/app/main.go` with a `go.mod` beside it), build a binary (for example `/app/bin/estuary_report`), and run it with no arguments to write `/app/estuary_report.json`. Ensure `go` is on `PATH` (`export PATH="/usr/local/go/bin:$PATH"` if needed). `/tests/` is not present during your run.

## Inputs (under `/app/estuary_slots/`)

- `control/horizon.flag` — single trimmed line, exactly `active` or `quiet` (case-sensitive). Call this `horizon_mode`.
- `graph.txt` — each non-empty, non-`#` line is two whitespace-separated dock tokens (`[A-Z0-9]+`) forming one undirected lane.
- `closures/storm.closure` — each line `dock|start|end` with integer minutes and `start < end`.
- `zones/*.slip` — slip lines `vessel|dock|start|end|teu|tags` with `0 <= start < end <= 1440`, positive integer `teu`, and `tags` a (possibly empty) comma-separated list of trimmed tokens without `|`. Empty lines and `#` comments are ignored. `tags` may include zero or more entries of the form `convoy:X` where `X` matches `[A-Za-z0-9_]+`; the row's **convoy set** is `{ X : "convoy:" + X appears in tags }`.
- `overrides/thaw.list` — optional; one vessel id per non-empty, non-`#` line.
- `overrides/*.reb` — each line `vessel|dock`.
- `docks/*.cap` — optional per-dock TEU ceilings. Each non-empty, non-`#` line begins with a dock token, then whitespace, then the literal substring `max_teu=` immediately followed by a decimal integer. Trailing text is ignored. If a dock receives multiple values across the file set, the **minimum** (tightest) cap wins.
- `policies/convoy.quota` — optional. Lines `convoy_id|max_unflagged_rows` with `convoy_id` matching `[A-Za-z0-9_]+` and `max_unflagged_rows` a non-negative integer. When the same `convoy_id` appears multiple times, the **last** non-comment occurrence is authoritative.

For each filename collection (`zones/*.slip`, `overrides/*.reb`, `docks/*.cap`), scan in ascending byte-wise lexicographic POSIX path order from `/app/estuary_slots/`.

Files under `calendar/`, `telemetry/`, `compliance/`, `backup/`, `metrics/`, `snippets/`, and `anchors/` are reference-only and MUST NOT influence the report. Under `docks/`, only `*.cap` are authoritative; under `policies/`, only `convoy.quota` is authoritative.

## Derivation

The following predicates describe the contents of the output. They do not prescribe an execution order — the output must be jointly consistent with every rule.

**Shard priority.** For each `zones/*.slip` path with basename `base`, `shard_priority` is the leading decimal integer prefix before the first `-` if present, otherwise `0`. Define `eff_priority = shard_priority` when `horizon_mode == "quiet"` and `eff_priority = -shard_priority` when `horizon_mode == "active"`.

**Slip conflict resolution.** For each `vessel`, repeatedly remove the strictly weaker row from any pair of overlapping `[start, end)` intervals until no overlaps remain. Between two overlapping rows the surviving one is the one with the higher `eff_priority`; on a tie, the lexicographically larger `base` wins when `horizon_mode == "quiet"` and the lexicographically smaller `base` wins when `horizon_mode == "active"`.

**Embargo discard.** A surviving row whose tag list contains `embargo` is discarded if `horizon_mode == "active"`, or if `horizon_mode == "quiet"` and the vessel is not listed in `thaw.list`. Discarded rows do not appear in `booking_table` but appear in `incidents` with `code = "embargo_discarded"` and `detail = "reason=embargo_tag"`.

**Reroute overlays.** Let `reroute[vessel]` be the vessel→dock map obtained by reading every `overrides/*.reb` in path order, later assignments overriding earlier ones. If `reroute[vessel]` is defined for a surviving booking row, replace `dock` with that value. `summary.reroute_rewrite_count` is the number of rows whose `dock` after replacement differs from the value before replacement.

**Component closure (direct).** Build the undirected component graph from `graph.txt`. For each closure row `dock|start|end`, define `(cstart, cend) = (start, end)` when `horizon_mode == "quiet"` and `(cstart, cend) = (start, end + 60)` when `horizon_mode == "active"`. A booking `[s, e)` closure-overlaps `(cstart, cend)` iff `s < cend` and `cstart < e`. A booking is directly flagged iff some closure row's `Cdock` lies in the same component as the booking's post-reroute `dock` and its booking interval closure-overlaps that closure's `[cstart, cend)`.

**Convoy cascade (pass 1, pre-quota).** Build the undirected graph on surviving booking rows where two rows share an edge iff their convoy sets intersect. For every connected component containing at least one directly-flagged row, mark every member of the component as flagged.

**Convoy quota enforcement.** Process the `convoy_id` keys of `policies/convoy.quota` in ascending byte-wise lexicographic order. For each `X` in that order, let `U(X)` be the booking rows whose convoy set contains `X` and that are *not yet flagged at that moment* (so earlier passes' selections are visible to later passes). If `|U(X)| > Q`, the output must additionally flag a subset `D(X) ⊆ U(X)` chosen jointly by the following three-level objective, in precedence:

1. `|D(X)| = |U(X)| - Q` (smallest cardinality that satisfies `|U(X)| - |D(X)| ≤ Q`).
2. Minimum `Σ teu` over the members of `D(X)`.
3. Lexicographically smallest ascending-sorted tuple of `(vessel, dock, start)` triples (UTF-8 byte order on the string components, integer order on `start`).

If `|U(X)| ≤ Q`, `X` contributes no flags. A row that belongs to multiple convoy ids and is selected by some `D(X)` is flagged once, counted once in `summary.quota_overflow_count`, and attributed to the `X` under which it was selected.

**Convoy cascade (pass 2, post-quota).** Reuse the same connected components defined by the convoy-graph in pass 1 (do not rebuild from the post-quota flag set; the graph topology is fixed by the original `convoy:X` tags on the surviving booking rows). For every connected component that contains at least one row newly flagged by **Convoy quota enforcement** (false after pass 1, true after the quota stage), mark every member of that component that is still unflagged after the quota stage as flagged. Pass 2 runs exactly once; the rule does not iterate further, and a row newly flagged by pass 2 does NOT re-enter the quota stage.

**Incidents from flagging.**
- For each row flagged via the direct overlap rule, emit one `component_closure` incident whose `detail` is `anchor=Cdock|span=cstart-cend` using the lexicographically smallest `(Cdock, cstart, cend)` triple among the closure rows that participate in flagging that booking.
- For each row newly flagged by **either** cascade pass (false before that pass, true after it), emit one `convoy_cascade` incident with `detail = "convoy=" + Y`, where `Y` is the lexicographically smallest member of that row's convoy set. Rows newly flagged by quota in between the two passes do NOT receive a `convoy_cascade` incident for pass 1; they may, however, trigger pass-2 cascades on their convoy-component peers.
- For each row newly flagged by quota enforcement (false after cascade pass 1, true after quota), emit one `quota_overflow` incident with `detail = "convoy=" + X + "|teu_dropped=" + str(teu)` where `X` is the convoy under which it was selected. Rows newly flagged by quota do **not** also receive a `convoy_cascade` or `component_closure` incident.
- A single row receives at most one incident from the flagging family `{component_closure, convoy_cascade, quota_overflow}`; the row's flagging source is the FIRST pass (direct → cascade-1 → quota → cascade-2) under which it became flagged.

**Dock TEU capacity clip.** Computed AFTER all four flagging passes settle (direct → cascade-1 → quota → cascade-2). When `horizon_mode == "active"`, do not clip: `dock_totals` equals the raw per-dock sums and `summary.dock_cap_overflow_teu = 0`. When `horizon_mode == "quiet"`, let `raw[d]` be the integer sum of `teu` over `booking_table` rows whose final (post-cascade-2) `component_closure` is `false`, broken down by post-reroute `dock`. Published `dock_totals[d] = min(raw[d], cap[d])` when `d` has a cap, else `raw[d]`. Omit any dock whose published value is zero. `summary.dock_cap_overflow_teu = Σ_d max(0, raw[d] - cap[d])` over docks with both a defined cap and `raw[d] > 0`.

**Lane registry.** Computed AFTER all four flagging passes. Let `S` be the set of post-reroute dock ids that occur on at least one `booking_table` row whose final (post-cascade-2) `component_closure` is `false`. Collect undirected edges from `graph.txt`, deduplicate, render each edge as `min(a,b) + "/" + max(a,b)`, and keep an edge iff both `a` and `b` lie in `S`. Sort the kept strings lexicographically.

## Output

Write `/app/estuary_report.json` as UTF-8 JSON with two-space indentation, lexicographically sorted keys at every depth, default punctuation (`,` and `: ` with one space), and **no trailing newline**. Top-level keys are exactly `booking_table`, `dock_totals`, `incidents`, `lane_registry`, `summary`.

**`booking_table`** — array of objects with exactly the keys `component_closure` (bool), `dock`, `end`, `shard`, `start`, `tags` (sorted unique strings), `teu`, `vessel`. Sort ascending by `(vessel, start, end, dock, teu, shard)`. The `shard` field is the surviving slip's **full basename including the `.slip` extension** (e.g. `"09-b.slip"`, never `"09-b"`): it equals `Path(slip_path).name`, identical to what `os.path.basename(slip_path)` returns. Stripping the extension, the leading shard-priority prefix, or any other component of the filename is a contract violation.

**`dock_totals`** — object `dock → int`. Include every dock with a strictly positive final sum; omit docks at zero. Keys sorted lexicographically.

**`incidents`** — array of objects with exactly the keys `code`, `detail`, `vessel`. Sort ascending by `(code, vessel, detail)`.

**`lane_registry`** — JSON array of the kept lane strings defined above (possibly empty), sorted lexicographically.

**`summary`** — object with exactly the following keys, sorted lexicographically:

| key | type | meaning |
|---|---|---|
| `booking_row_count` | int | `len(booking_table)`. |
| `cascade_flagged_count` | int | rows newly flagged by **either Convoy cascade pass** combined (sum of pass-1 cascades and pass-2 cascades). |
| `convoy_count` | int | distinct convoy ids `X` referenced across all `booking_table` rows. |
| `discarded_embargo_count` | int | rows discarded by the embargo rule. |
| `dock_cap_overflow_teu` | int | `0` in `active`; per the clip rule in `quiet`. |
| `flagged_closure_count` | int | rows with final `component_closure == true`. |
| `flagged_share_by_quota` | string | see below. |
| `horizon_mode` | string | `"active"` or `"quiet"`, mirrors `horizon.flag`. |
| `quota_overflow_count` | int | rows newly flagged by **Convoy quota enforcement** (false after cascade pass 1, true after quota). Cascade pass 2 does NOT increment this counter even when triggered by a quota-flagged row. |
| `reroute_rewrite_count` | int | as defined under Reroute overlays. |
| `zone_slip_file_count` | int | number of paths under `zones/` whose basename ends with `.slip`. |

The identity `flagged_closure_count == (rows flagged by direct overlap) + cascade_flagged_count + quota_overflow_count` must hold on every valid input, where `cascade_flagged_count` aggregates BOTH cascade passes and `quota_overflow_count` is unaffected by pass-2 cascades.

`flagged_share_by_quota` is the JSON string `"D.DD"`. Let `S = cascade_flagged_count + quota_overflow_count`. When `S == 0` the value is `"0.00"`. Otherwise it is the exact rational `quota_overflow_count / S` rounded to two decimals with IEEE 754 round-half-to-even (banker's rounding) on the **exact rational**, formatted with exactly two fractional digits.
