# VNEXT-008 preparation — real session admission and atomic epoch candidate

2026-12-07. Two separate research candidates, not promotion to VNEXT-008.
ADR-0007 applies. No public authentication endpoint, production service,
or independently authenticated subject deployment.

## Reference counterexample (schema 12)

LocalAdmission uses the existing persistent ML-DSA-65 proof gate under
trusted local policy lock. Service context binds proof to a particular
broker store identity. Trusted provisioner maps a label to a registered
subject and fixed capabilities; no caller-selected grants. Correct
single-use proof precedes actual owner CLI session mint, with no atomic
transaction shared between policy and broker. Credential returned to
trusted test code, not exposed to pure worker or public network.

Actual job job_01M97AWC8F00K4DJNDENVRQF5Q: three groups PASS. Wrong key
and replay mint no session; correct proof mints actual VNX6 session,
reads only authorized object, unrelated object/document denied. Explicit
broker revocation survives restart. Rotated key produces new stream,
old stream binding and wrong store refused. Negative control: disable
proof key in persistent policy, and outstanding proof cannot mint,
but previously issued VNX6 bearer still reads authorized object until
separately revoked. This violates desired end-to-end revocation, not
documented existing proof policy semantics. Do not count as a security
PASS. Multi-store atomicity, orphan admission after crash, remote
channel binding and relay protection not established.

## Separate schema 13 candidate

Opt-in vnext_epoch_fixture (requires guest fixture), fresh initialization
only; VNX6 wire unchanged, schema version 13 and separate binary.
Adds vn_subject_epochs with subject, epoch, enabled flag, pinned key
fingerprint and artifact digest. Trusted owner CLI initializes policy
once; expected epoch compare-and-set increases exactly by one and marks
all existing sessions of subject revoked in the SAME broker transaction.
Other subjects unchanged. Old vnext-session-for command unavailable
in this fixture; new vnext-auth-session checks expected store identity,
epoch, enabled, key fingerprint, artifact digest and existing grant
bounds in session insertion transaction. No arbitrary guest access to
trusted owner commands. The trusted external verifier checks actual
ML-DSA proof; broker does NOT cryptographically verify signatures
itself and cannot distinguish owner misuse. The broker epoch row is
the authoritative gate for mint/revocation in this fixture, not a
second independent registry to be updated separately. Public key material,
label mapping and selected grants still supplied by trusted harness.

Actual Rust build -D warnings, 14 unit tests PASS, job
job_01M97B1GJC00ET6FBHB935YVPG. Initial normal compile caught unguarded
fault-only barrier; corrected cfg before successful build. Normal
SHA-256 3c51306c0a29e318f7a82db899eb60d1c327ed556c7ebafae6d80b1409f7bbf5;
fault SHA-256 194d05f26925d9c852e43a09a9cc958f78723b8b1f2c0c2b50b6f8a25fb7423d.
Schema12 reference binary retained and its hash verified; reference
configuration separately compiles (not byte-identical rebuild).

Actual job job_01M97B42TF001QJ4HMTRD054M1: three groups PASS.
1. Real proof, scoped sessions, separate subject, durable raw receipt.
   Wrong proof mints no session; duplicate initialization rejected.
2. Genuine epoch-1 proof accepted by verifier, rotation before mint;
   stale mint denied, wrong store/key/artifact denied, stale policy
   writer rejected. Two old sessions revoked, other subject can read.
   Old receipt query and ACK denied, receipt retained. New key creates
   new stream, stale binding rejected.
3. Actual SIGKILL of trusted policy CLI before COMMIT retains epoch 2
   and active session; after COMMIT retains epoch 3 disabled and
   revoked session. After broker restart, revoked denied, other subject
   unaffected, receipt still present, integrity and FKs pass.

Revocation is prospective, not erasure of already disclosed data.
Revoked sessions/receipts retained, old receipt access unavailable;
explicit audited reconciliation/abandon policy needed. Revoked sessions
can occupy bounded session budget and old snapshot slots until
reclaimed/expired. No automatic deletion or claim of receipt transfer
to new stream. No durable issuer challenge consumption or admission
receipt; process loss around mint can leave orphan session. Trusted
owner/provisioner is still part of TCB; proof-to-session remote
channel binding, authenticated identity provisioning, actual launcher
and aggregate limits not qualified. Fresh schema only, no migration,
external rollback floor or VM qualification. A coordinated rollback
of old broker state can restore old epochs; existing backup fencing
counterexamples remain OPEN. No production service or CI changes.

CONDITIONAL GO for named process tests, NO-GO public ABI / public
admission. New schema13 not covered by schema12 SR-008F VM evidence.
