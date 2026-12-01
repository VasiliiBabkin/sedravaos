# ADR-0004 — Single vNext development line

Status: accepted engineering direction 2026-12-01. P02/P04/P07/P08/P09/P12/P13.

v5/main is the frozen behavioral reference for kernel contracts; fixes, documentation and regression evidence remain permitted. v6 document candidate and SR-006C–007C findings are the starting source for vNext research. New application contracts and implementations target one common vNext core, not separate document/general architectures. No promotion of existing v6 as-is. Freeze new public ABI, GUI/editor expansion and native group-commit priority until transaction/authority/receipt contracts are reviewed and exercised. Existing demos remain evidence.

Base v6 research commit 2302dcaf8d70aacaf25a0718e98ef92a21508d53. First executable model validates ADR-0002 independently of current storage implementation; no ABI/schema change. Next real broker point-set read/commit and shared receipt protocol; incremental branch-capable history comparison with equal authority/invariants; per-app isolation; copy-only migration with complete differential v5 regression. Reuse earlier experiments but label differences and failures. SedravaSQL remains optional SR-010 comparison; no engine selection. Standalone kernel only after R6 comparison.

Cutover gate: independently reviewed semantic and security contract; real implementation; scale, retention, recovery and migration crash tests; verify all planes, exact source preservation and target integrity, reject wrong schema/instance, durable activation marker, backup/restore and tested recovery; no auto-fallback to old data after first new commit. Before cutover rollback may discard isolated candidate; afterwards forward recovery only. No production service touched by this decision.
