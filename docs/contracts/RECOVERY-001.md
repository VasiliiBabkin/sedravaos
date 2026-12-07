# RECOVERY-001 — signed offline checkpoint witness

2026-12-07. Research-only control under ADR-0007 and G11. No deployed
external witness, live broker startup gate, or production restore tool.

## Contract and trust boundary

A trusted coordinator makes a consistent SQLite backup of schema14.
Private immutable offline staging, no WAL/SHM/journal sidecars, DELETE
format, 128 MiB maximum. Inspect application ID, schema version, store
identity, integrity/FKs and subject epoch rows. Manifest binds exact file
SHA-256 and length, store, schema, ordered subject/epoch/enabled/key
fingerprint/artifact rows, positive serial, previous manifest digest
and pinned signer identity. Canonical ASCII JSON, 16 KiB bound, exact
field/type checks, duplicate keys rejected. ML-DSA-65 verifies the
domain-separated bytes SEDRA-RECOVERY-CHECKPOINT-V1 with NUL.
Existing OpenSSL 3.5.10 default provider through prior proof verifier,
no new primitive or key material in guest. Disposable lab keypairs.

Witness is separate owner-private SQLite, explicit create-only initialization,
DELETE/EXTRA, directory fsync, pinned store and verification key.
BEGIN IMMEDIATE serializes head advance. First serial 1 with zero
predecessor; subsequent serial exactly previous+1 and exact predecessor
digest. Exact repeat idempotent. All previously observed subject rows
must remain, epochs cannot decrease; same epoch requires identical
policy row. Witness stores latest signed head, not a full append-only
history. Signer is trusted to attest the backup and policy rows accurately;
witness does not inspect backup bytes on advance. No automatic blessing
of a restored file or unauthenticated external API.

Offline authorization requires valid signature and byte-identical current
head; verifies exact staged file size and hash BEFORE SQLite parses
the candidate. Then checks complete manifest fields against inspected
backup, including epoch rows and integrity. Assumes staging and trusted
coordinator cannot change file concurrently; no TOCTOU guarantee against
malicious trusted owner. Does not launch broker or issue capability.
Missing witness fails closed on open. Empty witness has no authorized
restore. Local checkpoint CAS is not a transaction spanning live broker
and witness. Changes after most recent checkpoint are not guaranteed;
unavailability of latest backup or witness blocks offline authorization.
A trusted signer can approve another snapshot at the same epoch with a
new serial; monotonic epochs do not independently prove monotonicity of
all data/capabilities/receipts. Full cross-plane recovery and fencing
remain open. File hash covers this broker DB only, not client journals,
package registries, external effects or separate trust state.

## Evidence

Actual schema14 broker, synthetic owner/client UIDs, private disposable
backup/witness directories. First checkpoint captures committed value
105 with epoch1 active session. Rotate to disabled epoch2, archive
revoked stream, create actual new SQLite backup and advance signed
checkpoint. Control copies: owner mint at old epoch succeeds on old
raw backup without gate and fails on newer backup. Actual prior valid
signed old backup rejected by current witness; validly signed stale
backup relabelled serial3 rejected because epoch decreases.
Three groups PASS, job job_01M98D46D900JVVM3J75WVQ4K6:
1. Actual old backup demonstrates resurrection of mint authority;
   current witness denies old backup and stale relabelled epoch.
2. Wrong signer, altered file, old file paired with current manifest,
   same-epoch mutation and wrong predecessor refused, exact retry accepted.
3. Actual SIGKILL before witness COMMIT retains prior checkpoint;
   explicit later advance survives reopen, prior manifest denied,
   integrity_check ok. Initial job job_01M98D1Y5Q00J5ZQF2K82WM6PS
   stopped on malformed SQLite schema in altered-file test; corrected
   to compare signed file hash before SQLite parsing, reran all groups.

Negative control: independently initialized witness containing old head
accepts old signed backup. Equivalent trust-state rollback defeats this
gate. Both directories currently on same VDS; no independent physical
rollback domain demonstrated. Need independent authenticated witness
service or hardware-backed monotonic state, provisioning/recovery of its
trust key, complete authority/data/receipt checkpoint barrier, mandatory
startup and continuous live mutation fencing, failure/liveness policy,
crash/VM/network and independent restore qualification. No production
backup restoration or changes, no CI.

CONDITIONAL GO for named offline tests; G11 remains OPEN. This is
not general rollback resistance or a deployment-ready restore workflow.
