# RECOVERY-004 — supervised single-use launch and mutated checkpoint

2026-12-07. Research continuation of RECOVERY-003. Unchanged schema14
VNX6 broker. New supervisor tested on main VDS with actual local signed
witness; separate-host RECOVERY-003 witness remains unchanged. This is
not integrated two-host supervisor qualification or a production service.

## Contract

Owner-private SQLite consumption ledger, explicit create-only initialization
and missing-file rejection, DELETE/EXTRA verified, directory fsync.
One highest consumed generation and exact request hash per store.
Check publisher checkpoint signature, exact backup hash and inspected
schema/epochs, signed witness reply bound to exact acquire request,
decision, generation and manifest. BEGIN IMMEDIATE serializes consumption,
reject generation at or below consumed floor. Commit BEFORE spawning
child, even if subsequent launch fails. Never automatically release the
witness on uncertain start or coordinator death. Ledger is trusted
local state, not independent anti-rollback hardware or witness state.

Trusted single-threaded root laboratory supervisor, synthetic separate
broker/client UID/GID 61077/61078. Verify broker SHA-256 and explicitly
pinned guard SHA-256, regular non-setuid/setgid executable not group/world
writable. Root-owned, non-group/world-writable fresh stage. Copy checked
backup into private broker UID directory, rehash before handing ownership
to broker UID. Protected IPC directory. Small native Linux child guard,
executed after UID transition, checks actual parent PID, installs
PR_SET_PDEATHSIG(SIGKILL), rechecks parent, sets NO_NEW_PRIVS, execs pinned
broker. Existing broker is threaded; no detached children in named test.
Single-threaded parent; no broad PID search or kill. Stop/reap its own
child before checkpoint. Fresh root-private SQLite backup of stopped
store, fsync file and parent, inspect, sign new manifest; actual
Reservation.finish advances signed head and releases grant atomically.
Coordinator's attestation remains trusted, not remote proof of death.
No guest access to keys or ledger. No automatic replay, rollback, forced
takeover or automatic grant recreation.

## Evidence

Broker SHA-256 82f57692d2a258cefdca2ce9a32b210766fb305a56a09a3d773836a45f0d3656;
child guard built cc -O2 -Wall -Wextra -Werror, SHA-256
2ad954de7c49b6c4bc46ef0eb3162fdba3bdd79d64f2780b1b225e0994a12bcb.
Actual ML-DSA-65 publisher/witness keys disposable, generated locally.
Final job job_01M9938HTS003RVBGE79HGTFP4 succeeded, seven groups:
1. Separate disposable ledger: two processes concurrently present same
   valid grant, exactly one commits, one refused.
2. Actual SIGKILL after ledger COMMIT before spawn, consumed generation
   survives reopen, replay denied; absent ledger not recreated.
3. Before consumption, altered guard and world-writable staging denied.
   Main fixture also checks actual pre-COMMIT ledger SIGKILL leaves no
   consumption, permitting explicit first launch.
4. Actual guarded broker READY, proc status confirms all four UID fields
   equal synthetic owner and NoNewPrivs=1. Duplicate grant refused with
   same/reopened ledger and fresh stage. Separate guest submits raw
   write 100->105, action transfer 3 (10/20->7/23), two-segment UTF-8 doc.
   All three committed.
5. Stop/reap, SQLite backup, sign and advance checkpoint 1->2. Exact
   scalar values 7,23,105, three unacknowledged successful receipts,
   one action audit event and two document segments. Current backup
   accepted; old signed backup denied by witness.
6. Actual restored broker on new generation 2: inquiry and exact replay
   of all three requests return committed, no repeat application effect,
   counts unchanged, exact UTF-8 document "Документ checkpoint" read back.
7. Actual supervisor SIGKILL, root test subreaper waits for exact adopted
   broker child, confirms termination by SIGKILL. Ledger retains
   generation2; replay denied. Witness still holds generation2,
   competing generation3 denied, integrity_check ok.

First job job_01M9931HTW00GRQ50WB09HSPZD failed before READY; fixture
stage inherited restrictive umask and lacked required traversal. Explicit
0755 stage mode with protected DB/IPC subdirectories corrected, rerun
succeeded. Subsequent expanded campaigns also succeeded. Do not count
failed launch as a security test. Final synthetic witness and backups
disposed by fixture; earlier separate-host orphan evidence unchanged.
Reproduce research/recovery/test_supervised.py BROKER GUARD GUARD_SHA
with prior fixture modules, actual pinned binaries, unused synthetic
UIDs and trusted root harness on isolated private staging. No system
package or production service changes; no public port or CI.

## Limits

Local ledger replay protection assumes trusted unchanged ledger, not
rollback of ledger/host together. Fresh grant response has no separate
expiry in this contract. Exact stale signed grant could be accepted by
a newly provisioned/rolled-back ledger, therefore explicit authorized
provisioning and independent persistent consumption fencing are required.
Trusted owner/root, configured guard hash, interpreter, key material,
binary paths and directory hierarchy are in TCB; no adversarial TOCTOU
proof. Parent-death mechanism tested for this actual single-threaded
supervisor and normal threaded broker, not arbitrary services/descendants
or system-wide isolation. No cgroup/namespace supervisor, durable remote
attestation, live process fencing, forced takeover, full power/VM or
network partition campaign. A crash can intentionally leave a reservation
held forever. No automatic reconciliation of orphan reservation.
Broker DB checkpoint only, not client journals, package registry or
external effects. Existing schema14 VM evidence remains separate.
Full OWASP ASVS compliance not established.

CONDITIONAL GO for the seven named local process groups. G11/G17 OPEN.
Next integrate the supervisor and remote witness on fresh two-host test
store; durable signed finalization packet/ack journal; explicit orphan
reconciliation after independently established shutdown, and complete
cross-plane recovery/migration tests. No production boot gate yet.
