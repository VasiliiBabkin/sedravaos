# VNEXT-008 preparation — owner-only revoked-stream reconciliation

2026-12-07. Separate opt-in vnext_reconcile_fixture, fresh schema 14
requires epoch fixture; VNX6 wire unchanged. Not production operator
workflow, public SDK, guest recovery endpoint or VNEXT-008 promotion.

## Contract

Owner-only vnext-review-revoked STORE SUBJECT STREAM returns canonical
bounded REV1 report for a revoked session or previously archived stream.
Scope checks current store identity, positive subject, exact stream;
live session must be revoked. Active session, wrong subject/store deny.
Report includes store, subject, stream, session numeric ID, current
subject epoch (not issuance epoch), ACK floor and last sequence,
all remaining terminal receipt seq/digest/outcome, raw dependency
IDs/rights, action domain and document namespace links. Sorted by seq
and object. No payload, actual application values or bearer. Prior
ACKed outcomes already pruned are not reconstructed. All metadata
remains sensitive and restricted to trusted database owner. Report
bound 32768 bytes, at most eight outstanding receipts.

Owner explicitly supplies SHA-256 of exact reviewed report including
trailing newline to vnext-archive-revoked. Recompute under BEGIN IMMEDIATE;
mismatch rejects, no automatic archival. Archive row stores exact report,
digest, subject/stream/session; same transaction removes revoked live
session, grants, stream and receipt/dependency rows. Receipt evidence
is retained in archive, not original live tables. Existing application
data/history, documents and action audit events unchanged. Idempotent
retry requires same report digest. Archived report rechecked for digest
consistency, not a signature or tamper resistance against trusted DB
owner. Old vnext-abandon-revoked destructive CLI disabled in this
fixture. Limit 4096 archived streams (fail closed when full); no
retention/erasure lifecycle yet. Releases persistent session quota,
not immediate cleanup of volatile old handles. New session does not
inherit old stream authority. No automatic resend, cross-stream
deduplication, guest ACK, user disclosure or reconstruction of unknown
unsent intent. Archive is explicit owner disposition of revoked stream;
not evidence client acknowledged or operator has resolved every pending
external obligation. Separate trusted operator reconciliation policy
and audited user-facing workflow required.

## Evidence

Build -D warnings, 14 Rust unit tests PASS, job
job_01M97VN6EF001WTRZDRXJCYG6K. Normal SHA-256
82f57692d2a258cefdca2ce9a32b210766fb305a56a09a3d773836a45f0d3656;
fault SHA-256 20e2c4e950a4869572553e5f42f9c182d531d1265094b70e32c75fe10dbf7eea.
Unchanged schema13 VM binaries retained and hash checked.

Actual job job_01M97VR9SM00V6SC94YB3HVA0T, three groups PASS:
1. Eight sessions of one subject, one active other subject. Raw seq1
   committed and ACKed, raw seq2, action seq3, doc seq4 committed and
   seq5 cancelled. Revocation preserves four outstanding receipts.
   Active stream, wrong store/subject/hash, guest direct CLI on owner DB,
   old bearer inquiry/ACK and old destructive abandon denied. Review
   matches exact receipt digests and dependency/action/doc metadata.
2. Actual SIGKILL before archive COMMIT leaves live revoked stream and
   four receipts, no archive. After COMMIT leaves one archive and no
   live receipts for removed stream; head/action event/doc segment
   unchanged. Exact retry idempotent and archived report matches.
3. Reclaim one of eight occupied session slots, mint new stream, reject
   old bearer/binding, restart broker and retrieve exact archive,
   other subject unaffected, integrity and FKs pass.

Repeat prior schema13 actual ML-DSA proof/epoch process integration
against schema14 binaries: three groups PASS, job
job_01M97VTVVE001717N879AE1RD4. Wrong key, stale epoch, key/artifact
and store binding, atomic session revocation and prior receipt retention
continue to pass in named cases. No cryptographic changes in archive
path, no PQC signing of archive or external trust floor implemented.
Schema13's four VM pairs documented separately in SR-008G-1.
No VM qualification of schema14 or migration. No proof of archive
tamper resistance or arbitrary interrupted operations across rollback.
No production services, key material or GitHub Actions changed.

CONDITIONAL GO for named owner controls and process faults only.
G08 full authentication, G11 backup fencing, G17 trust lifecycle and
all other deployment gates remain OPEN.
