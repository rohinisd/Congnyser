Reconcile the frozen puzzle save lab at `/app/puzzle_save_lab/` into one deterministic audit at `/app/puzzle_save_audit.json`. The lab tree is read-only: do not add, remove, or rename anything under `/app/puzzle_save_lab/`; use `/app/` or `/tmp/` for scratch work.

`/app/puzzle_save_lab/SPEC.md` is the binding contract for ingest ordering, maintenance and freeze control flags, per-save SHA-256 payload chaining, chess-like move replay with pins and special moves, promotion defaults and freeze-slot gates, finding codes, status precedence, and canonical JSON layout. Read it in full before writing code.

Implement the audit in TypeScript under `/app/src/` (for example `/app/src/audit.ts` run with `npx tsx`). The image ships global `typescript` and `tsx`; keep scratch artifacts under `/app/` or `/tmp/`. `/tests/` is mounted only at verification time.

Write `/app/puzzle_save_audit.json` with exactly two top-level keys, `save_outcomes` and `summary`, encoded as canonical UTF-8 JSON per SPEC: two-space indentation, lexicographically sorted keys at every object depth, ASCII-escaped non-ASCII, and exactly one trailing newline.
