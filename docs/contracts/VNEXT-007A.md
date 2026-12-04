# VNEXT-007A — private typed guest contract, review draft 0.2

2026-12-04. Revised after [007B installment 1](VNEXT-007B.md). Proposed contract, not implementation, public ABI or sandbox.
ADR-0003, ADR-0005, ADR-0006 and P01–P13 apply. Compatible in intent with
the VNX5 prototype; not a promise of wire compatibility.

## Boundary and trust

Separate (1) pure computation, (2) untrusted adapter/journal, (3) trusted
broker and policy executor, (4) host containment and durable storage.
Only broker may authorize and commit. Trusted installer resolves manifest
names to subject-scoped grants. Manifest is a request, never authority.
Runtime cannot manufacture authority, even by constructing identical bytes.
Host input and output are explicitly typed and bounded; no implicit time,
entropy, filesystem, network, SQL, subprocess or dynamic module access.
Dependency closure and OS-level containment require independent validation.

## Logical types (not wire encoding)

- Subject: installed application/service/user identity; authenticated by
  host, not accepted from guest claims. Session: bound subject, store and
  policy epoch; revocation checked live. VNX5 has only synthetic UID/bearer,
  not full independent subjects.
- ObjectRef<T>, DocRef, ActionRef<Args>: opaque references resolved from
  declared grants; distinguish read, write, execute and delegation.
  No global allocator sequence or arbitrary numeric ID in target guest API.
  VNX5 numeric manifest IDs remain a known disclosure issue.
- Snapshot<T>: bounded typed value(s), opaque revision token, scoped to
  subject/session/store/branch incarnation and full dependency set.
  For raw CAS this is the declared point set only, not a proof of all
  dependencies of arbitrary external computation. Token is not a grant. No visible global generation; stale token cannot
  bypass reauthorization. Values returned to guest cannot be recalled.
- Intent: closed tagged union RawChanges(snapshot, changes),
  PublishDocument(snapshot, parts), InvokeAction(snapshot, action, args).
  No arbitrary SQL, host command or caller code executed by broker.
  Trusted domain executor derives dependencies and validates rules.
  Raw changes are restricted to unconstrained objects; for stronger
  application computation guarantees, the mediated execution environment
  must track all reads used by the computation, or use a trusted action.
  This is an open implementation gate.
  No heterogeneous batch implied by this union.
- Prepared: store/stream identity, positive sequence, type-tagged exact
  canonical semantic body, digest. Credential excluded from durable body;
  journal durable before sending. Digest is equality binding, not authority.
- Outcome: Committed, Conflict, RuleRejected, Cancelled (terminal, only
  disclosed under live rights), Unknown (not a proof of failure),
  Expired (acknowledged prefix, not a proof of particular outcome),
  Busy (bounded admission), InvalidFrame (malformed input). Transport failure
  maps to Unknown, never auto-recompute or automatically cancel.

## Operations and lifecycle

Read and prepare do not commit. Broker chooses snapshot dependencies from
operation kind and policy for trusted actions; raw snapshot acquisition
uses the explicit point set, and every changed object must be in it. A
change outside that set rejects. Reads in other snapshots or private
computation cannot be inferred by the broker. On submit, authenticate
and bind, check exact receipt before volatile token, then validate current
rights, incarnation and dependencies in commit transaction. Commit versions,
receipt and required audit together; acknowledge only after qualified durable
commit. Subject cannot use a different session's snapshot or prepared body.
Read-only data returned only after fresh authorization; no promise of
revoking data already disclosed.

Inquiry is read-only and exact-digest-bound. Cancel is explicit: existing
terminal result preserved, otherwise next sequence fenced by durable
Cancelled receipt. No automatic replay after Unknown. Local journal records
terminal result durably before cumulative ACK; ACK removes only recorded
contiguous prefix, maintains durable floor. The broker can verify stream
and prefix but not the actual durability of a hostile client journal.
Durable-local-before-ACK is an SDK obligation; hostile early ACK may
lose the client's own receipt access. Retire only drained stream;
client must resolve local pending entries. Lost retire reply may remain
Unknown. Backup/restore requires fencing across state planes, not yet proved.

## Limits and failure semantics

All boundary values length checked before allocation, integers checked,
canonical encoding rejects duplicates, ambiguous tags and trailing bytes.
Declare per-subject budgets across all its sessions for CPU, memory, input/output, outstanding
snapshots, queues, journal bytes and operations. VNX5 limits are fixture
limits, not target service quotas (32 global snapshots, 60s TTL, 8 receipts
per stream, 16 declared objects, 31 UTF-8 parts of at most 65536 bytes).
A single subject must not exhaust the snapshot pool of other admitted
subjects within their reserved budgets. Define global overload, admission,
release, expiry and fairness separately; per-session quota is insufficient.
Guest-visible IDs must not expose global allocation order; internal
canonical identifiers may require a separate opaque view. No unbounded loops/recursion/allocations in pure execution; actual enforcement
and deterministic cost model not yet implemented. Cancellation and quota
exhaustion cannot silently change durable outcomes.

## Mandatory destructive review (007B)

1. Authority extension: forged references, read-only → write, raw bypass of
   action rules, altered payload/type, malformed encodings and scope mismatch.
2. History bypass: checkout ABA, stale snapshot, reappearing revoked grants,
   old backup/epoch and schema downgrade. Restore fencing is an open gate.
3. Indirect delegation: confused deputy, cross-app journal/handle reuse,
   delegated action/read dependencies and revoke between checks. No implicit
   transitive authority. Delegation not yet qualified.
4. Replay after failure: lost response, exact/different digest, ACK gap,
   cancellation race, retirement, unknown external effect, I/O failure.
5. Resource and disclosure: oversized length before allocation, quota isolation,
   slow client, unbounded computation, identifier/length/timing leakage.

Review acceptance requires explicit counterexamples, testable invariants,
scope and negative controls. Four attack families are a minimum, not proof.
007C may implement only reviewed private candidate; public ABI remains gated.
SR-008E is independent and must pass applicable durability checks before 008
promotion. Neither this draft nor the VNX5 bridge is isolated runtime evidence.
