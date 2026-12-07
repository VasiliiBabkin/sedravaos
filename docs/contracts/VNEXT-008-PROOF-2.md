# VNEXT-008 preparation — persistent local PQC trust policy

2026-12-07. Independent local research experiment, extending PROOF-1.
No session issuance, public endpoint or promotion to VNEXT-008.

## Contract

Private owner-only SQLite registry, schema 1, pinned service identity,
explicit create-only initialization (existing file not overwritten, missing
policy not silently created), 1..8 configured subjects, ML-DSA-65 public
key, positive epoch, artifact SHA-256, enabled flag. DELETE/EXTRA checked;
parent directory fsync. No secret key storage. Updates use BEGIN IMMEDIATE
and compare expected epoch, require exactly old epoch+1. Trusted local
administrator only; no automatic registration, concurrent public API or
signed policy-distribution protocol.

PersistentGate uses the existing purpose-separated single-use challenges
and actual ML-DSA-65 signature verification. It reads current policy while
holding local SQLite write reservation through verification, so another
connection's completed rotation/revocation invalidates stale challenges.
The verification deadline is checked again after signature verification.
Service identity and subject policy are checked on open. An optional
externally supplied minimum epoch map rejects a policy older than that
minimum. No automatic creation or storage of a trusted external minimum.
A successful proof remains only a boolean; the policy transaction is
not atomic with any broker session admission. Do not equate revoking a
proof key with revoking all previously issued credentials.

## Evidence

Final job job_01M979QS0Q00JZAS0PVWE5V42P succeeded. Actual OpenSSL 3.5.10
ML-DSA-65 with disposable test keys, four passing groups:
1. Explicit initialization, missing/duplicate registry rejection, wrong
   service identity refusal, separate connection revokes key, stale
   outstanding proof denied, disabled state survives restart, stale
   epoch update rejected.
2. Rotate to different key at epoch 3, previous key fails, replacement
   succeeds and persists across reopen.
3. Deterministic clock control: valid signature verification starts at
   t=29s, completes at t=31s, deadline 30s; proof refused.
4. Actual SIGKILL before policy update COMMIT, prior policy retained;
   explicit later revocation commits and survives reopen, integrity_check ok.

Negative control: an actual SQLite backup made before first revocation
allows the original key at epoch 1 when opened without independent floor;
the externally configured minimum epoch 4 rejects that backup. This is
a counterexample to autonomous rollback resistance, not a passing security
guarantee. Full registry/OS rollback, trusted external policy state,
VM/storage-fault qualification, process separation, proof-to-broker
session binding, relay resistance and revocation of existing sessions
remain OPEN. No production service/configuration or keys changed.
No GitHub Actions invoked.

CONDITIONAL GO for the named local policy controls only.
