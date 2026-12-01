# vNext: architectural stabilization roadmap

2026-12-01. Accepted engineering direction after independent review; Constitution unchanged. No production migration or release authorization. v5 main remains behavioral reference. Single implementation line: [research/vnext-contract](https://github.com/VasiliiBabkin/sedravaos/tree/research/vnext-contract), based on v6 and SR-007C; experiments remain evidence, not guarantees. New public ABI, GUI expansion and native group-commit priority paused.

## Decisions

- [ADR-0001: state planes and recovery](adr/0001-state-planes.md)
- [ADR-0002: snapshots and transaction dependencies](adr/0002-snapshot-transactions.md)
- [ADR-0003: Sedrava guest boundary](adr/0003-sedrava-guest.md)
- [ADR-0004: unified development line](adr/0004-vnext-line.md)

## Gates, in order

0. Stabilization: ADRs recorded; executable point-set contract [VNEXT-001](https://github.com/VasiliiBabkin/sedravaos/blob/7f40208a8fc5fadf7b9150243b6e71e12e177a96/docs/experiments/VNEXT-001.md), 17 model tests PASS. Still requires review and real broker validation.
1. Real transaction engine: atomic point-set snapshots, current authority, opaque session-bound tokens, read/write dependencies, action capabilities, broker-owned allocation and independent changes. No guest-visible global generation. Compare incremental branch-capable layouts with identical semantics and strong SQLite baseline; benchmark dynamic keys, deep histories and retention.
2. Recovery: common receipt/ACK protocol, durable client journal without embedded bearer credentials, all pending operations, store-instance binding, bounded quotas and copy-only v5 migration. Differential regression, cutover/forward recovery, SR-008 controlled VM/block fault campaigns, independent backups.
3. Sedrava: pure runtime build boundary and process isolation, manifest/SDK, trusted domain executor, registered policy and action-scoped grants. Coordinate separate language branch; main Sedrava unchanged.
4. Work environment: L-DOC unified on common API, window/patch, staging and retention; real note/editor/history/manager only after contract gates.
5. Effects and optimization: SR-009 outbox/unknown reconciliation, then group commit and scheduling with unchanged semantics; SR-010 comparison and optional SedravaSQL experiment. No engine selection.
6. R6 comparison with strong conventional Linux+SQLite+capability middleware solution, including complexity, safety, recovery and development ergonomics. Standalone kernel investigation conditional, not a commitment.

Existing SR reports remain historical. The v5 isolated group-commit experiment SR-007A and v6 document broker SR-007–007C are distinct. Neither warrants promotion; do not extend global generation into SDK. Constitution retains priority over ADRs. Any failure of mandatory invariants blocks the affected gate.
