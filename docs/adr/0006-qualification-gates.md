# ADR-0006 — Qualification before interface promotion

Accepted direction, 2026-12-04. Extends ADR-0005, does not amend Constitution.

VNEXT-007A: specify typed private guest contract, opaque scoped handles,
explicit inputs, bounded pure transition outputs, no ambient authority,
exact operation body and typed result lifecycle. Distinguish logical contract,
wire encoding and deployment isolation. No public ABI.

VNEXT-007B: destructive review at minimum privilege extension, historical
rollback, indirect delegation/confused deputy and replay after uncertainty.
Also malformed encoding, quota/DoS, stale handles, revocation races,
side-channel scope, dependency completeness and crash recovery. Any failed
mandatory invariant blocks promotion. Review and implementation iterate.

VNEXT-007C: pure runtime boundary, mediated adapter, resource limits and
SDK with durable journal. No ambient filesystem, network, process, clock
or random access. Explicitly supplied inputs may carry time/randomness.
Build-time dependency audit and process containment are separate gates.

SR-008E runs independently of 007: matched FULL/EXTRA syscall tracing and
repeat original VNX2 scenario; VNX5 pinned build VM qualification including
raw/action/document, cancellation, ACK, client journal and live IO faults.
Trace confirms mechanism difference, not definitive causal attribution
without controlled crash evidence. Partial experiments retain separate status.
Require both runtime/contract and applicable durability gates before 008
promotion; repeat fault tests after affected changes.

VNEXT-010A: storage architecture selection using equivalent semantics:
current read, historical read at multiple depths, write, fork/checkout,
plus retention/compaction under concurrent readers. Full map reference,
linear index (not equivalent branching), branch-aware delta/checkpoint,
persistent trees. No universal complexity claim for physical SQLite I/O.
Stage matrix to fit lab resources: N=1k/10k/100k, history=100/1k/10k,
clients=1/4/8/16/32, mixes 90/10,50/50,10/90. Measure latency percentiles,
throughput, CPU/RAM, logical writes and allocated bytes, recovery; publish
seeds and exact workload. Linear-only candidates cannot win branch tests
by omitting required behavior. VNEXT-010B optimizes measured bottlenecks
and group commit, preserves authority/receipts and pre-ack durability.
Not a commitment to run every Cartesian combination.

Disaster recovery requires coherent state planes and external rollback
fencing; separate authority journal alone is insufficient. Forward-only
schema evolution is proposed policy, not proof of migration safety.
Old writers must reject newer schema; read compatibility is separately
specified. Deletion tombstones are a candidate, not physical erasure:
consider historical copies, backup, hashes and receipt verification.
Define side-channel threat scope; assess allocation IDs, lengths, timing.
Reproducibility requires complete publishable source, pinned environment
and negative evidence. Maintain [guarantee register](../GUARANTEES.md).

Server-first direction unchanged; no production deployment authorized.
