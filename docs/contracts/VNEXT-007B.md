# VNEXT-007B — destructive review, installment 1

2026-12-04. Review of private contract 007A draft 0.1 and actual
VNX5/schema 11 candidate 7bca65947b3f384ad305dee8b10200d2676c4c9d.
Normal binary SHA-256 68f7b0d5bb779b33f8be29f512850e53940a74aed36a851dd2977de5a76f8851.
Synthetic sessions share guest UID 61078; not independent authenticated subjects.
No public service, production data or sandbox. Local test_contract_007b.py,
fresh disposable database, actual Unix broker, separate owner UID 61077.
Final job job_01M90TEXJZ005E7AFKZTCZFK1X succeeded, with explicit
counterexamples counted separately from passing checks.

## Passed groups (4)

1. Seven scope/kind/authority probes: cross-session document handle,
   wrong document namespace, document handle used for raw write, raw handle
   used for document, change outside declared snapshot, direct protected
   pair mutation even preserving sum, read-only document publication.
   All denied and no receipt created.
2. Seven malformed representations: truncated/extra raw bytes, duplicate
   change ID, zero sequence, duplicate read ID, invalid UTF-8, empty part.
   InvalidFrame and no receipt created.
3. Checkout to same root invalidates previous snapshot by incarnation;
   a revoked document grant does not revive after checkout.
4. Unknown inquiry, invalid ACK beyond last, explicit cancellation,
   exact/altered replay, wrong typed digest, cumulative ACK and Expired
   were checked. No delayed execution of cancelled request.

These checks do not prove delegation safety, per-application authentication,
arbitrary backup rollback resistance, pure execution or network security.

## Reproduced limitations (3)

B01 — global snapshot quota. A single session holds all 32 handles;
an independently bound permitted reader receives common non-confirmation.
Retirement of first drained session releases handles, reader succeeds.
This violates the proposed single-session resource-isolation requirement,
not the documented current global fixture quota. Require bounded subject
admission, per-subject budgets, explicit release/expiry and global
overload policy. Per-session quota alone is not protection against a
subject creating many sessions; distinguish availability under overload
from isolation and fairness. Test multi-session exhaustion later.

B02 — global numeric allocator metadata. Two separately bound sessions
have disjoint document grants (100 and 300). A cannot read namespace 300.
A's first segment ID 301, another session creates three segments, A's
next segment ID 305. In this controlled workload the gap reveals three
intervening allocations; a gap in general is not proof of their owner,
type or exact count of operations. No text disclosure established.
Guest view should omit globally increasing IDs; a future opaque alias
or content view requires explicit mapping, collision/binding/revocation
tests. Preserve canonical internal L-DOC representation. Length/timing
channels remain open and must be scoped rather than claimed closed.

B03 — dependency completeness outside declared snapshot. Two raw
objects 3 and 4 start at 100 and 5. Client U reads object 4 separately
then prepares object 3. V writes 4=6; U submits 3=105 based on the old
value 5 and is accepted, as object 3 has not changed. When U declares
both objects in one snapshot and V changes 4 again, U's subsequent
commit conflicts. Raw point-set CAS checks exactly the declared set,
not all arbitrary computations or earlier reads. No violation of its
documented semantics. A stronger guest guarantee needs constrained
evaluation with host-tracked dependencies or trusted domain action,
not belief in an untrusted adapter's declarations. Do not generalize
fixed transfer policy to arbitrary business invariants.

## Contract corrections

Draft 0.2 clarifies B01–B03, separates declared-set raw CAS from
trusted derivation, and explicitly treats ACK as a client's instruction.
The broker verifies bound stream and terminal prefix, but cannot prove
that a hostile client actually persisted its journal. The SDK's
durable-local-before-ACK discipline is a separate verified-client
obligation, not a broker-enforced fact. A malicious authorized client
can discard access to its own receipts; no claim of recovery for that
case. Historical data, policy updates, credentials, document allocation
and effect delivery have separate threat models.

## Decision

NO-GO for freezing public ABI, independent-subject resource isolation or
claiming complete guest dependency tracking. CONDITIONAL GO only for the
four passing groups. B01 and B02 require design corrections and later
counterexample reruns; B03 requires precise raw contract and a separately
tested computation/provenance boundary. No broker code changes in this
review; pinned VM evidence remains comparable. 007B remains OPEN for
delegation, actual runtime containment, rollback fencing, resource
policy, stale authority races and side-channel threat scope. Next
candidate must not be promoted merely because the test runner returned 0.
