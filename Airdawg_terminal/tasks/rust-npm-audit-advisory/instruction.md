Reconcile the frozen npm advisory workspace at `/app/npm_lab/` into a deterministic reachability and optional-dependency audit at `/app/npm_audit_advisory.json`. The workspace is read-only: do not add, remove, or rename anything under `/app/npm_lab/`; keep scratch work under `/app/` or `/tmp/`.

`/app/npm_lab/SPEC.md` is the binding contract for manifest grammar, semver range matching, maintenance and prod-only filters, optional dependency activation with constrained selection, freeze-aware external resolution, advisory matching on installed nodes, reachable advisory closure, optional attribution keys, and canonical JSON encoding. Read it in full before writing code.

Implement the audit in Rust using the standard library plus common crates if needed. Place your project anywhere under `/app` (for example `/app/Cargo.toml` with `src/main.rs`); the Rust toolchain is on `PATH` in the container. `/tests/` is not present during your run.

Write `/app/npm_audit_advisory.json` with exactly two top-level keys, `package_outcomes` and `summary`, encoded as canonical UTF-8 JSON per SPEC: two-space indentation, lexicographically sorted keys at every object depth, ASCII-escaped non-ASCII, and exactly one trailing newline.
