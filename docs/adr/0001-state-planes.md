# ADR-0001 — State, authority, effects and client recovery

Status: accepted engineering direction 2026-12-01; implementation unqualified. Constitution P01–P05/P07–P09/P12/P13.

A data checkout or fork changes the selected branch's data view only. Immutable object/version identities, allocation reservations, current authority and classification/provenance, revocation, schema/action policy, audit, external effect ledger and receipt/ACK floors do not roll back. Historical data is not historical permission. Retention and deletion operate under current policy, accounting for pinned snapshots, history and independent backups.

The client journal is a distinct durable recovery plane, not authoritative evidence of commit. Bind operation identity to store instance, principal, epoch and sequence, canonical semantic request and declared operation; keep bearer credentials separate from durable payload. Never treat a journal as permission to execute. The trusted broker verifies the current session/grant, replays a known exact receipt only subject to current disclosure policy and does not execute changed bytes under an old identity.

Candidate lifecycle: Prepared -> DurablePending -> Sent -> Committed / Conflict / Rejected / Denied / Unknown -> Acknowledged. Expired is an explicit inquiry result for sequence at/below durable floor; it is not proof of failure or license to resubmit. Unknown remains unresolved until trustworthy reconciliation; no automatic recomputation. ACK only after the client durably records the terminal outcome; contiguous floors and bounded windows, no silent eviction. Separate audit retention from receipt detail. External effects retain their independent unknown/reconciliation contract.

Administrative disaster recovery is not checkout: restore all planes with explicit consistency/anti-rollback verification, operator-owned keys and independent backups. Do not mix newer data with older authority or reuse a store-instance namespace after uncertain restore. Physical rollback protection remains unimplemented.

Gate: cross-plane checkout/revocation/replay tests, client crashes at every durable boundary, store replacement, ACK/floor and backup/restore fault tests; no production promotion without migration and security review. Rollback of candidate code before cutover only; after new writes recover forward, not by opening stale v5.
