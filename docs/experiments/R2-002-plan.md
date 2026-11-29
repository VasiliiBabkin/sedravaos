# R2-002 — Stress gate preregistration

Target store.rs blob f31152a5f6e9bb2fa1eacb6bbf33e0c711a93c8a (R2-001). No implementation changes during baseline.
Use private synthetic DBs, unprivileged, at most 4 concurrent subprocess requests, one lab job, cleanup on exit. No production services or disk-filling tests. Fixed seed 20261129. Record raw counters, timings, discrepancies and source hashes. Test groups:
- rerun existing 27 groups;
- 400 generated state/authority operations with independent Python oracle and checks after each, including historical versions and rejected operations;
- 64 four-writer same-generation contests, exactly one success, plus 64 write/revoke races with durable event ordering;
- 60 randomized process-group SIGKILL attempts during two-object writes, plus 20 deterministic staged kills; compare state to old or new complete state, no partial versions, acknowledged writes never lost; report actual outcomes;
- boundary cases for types, payload size, masks, integer and generation overflow, malformed input, SQLite lock contention; report failure separately from valid denials;
- limited history growth and latency measurement, no claim of performance advantage.

Gate: any observed partial commit, acknowledged data loss, unauthorized accepted operation, unexpected panic or unreported integrity failure => NO-GO for affected stage. Known missing isolation and secret transport remain open, regardless of stress result. No power-cut, physical media failure, OS sandbox or network leakage claim.