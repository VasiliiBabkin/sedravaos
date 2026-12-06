# VNEXT-007B — installment 2: VNX6 candidate and process recovery

2026-12-06. Based on VNEXT-006 and 007B review, local parent af41b3dc74ce5fd3d41646d56ab94c1675b1d7b8.
Private schema 12, VNX6, research only. No migration or public ABI promotion.

## Corrections

B01: trusted administrator registers up to eight subject IDs. Each has four
snapshot slots shared across its sessions and snapshot kinds, maximum eight
sessions per subject; 8 x 4 = 32 slots. Subjects remain in persistent table;
no guest subject creation or automatic identity provisioning. Explicit release
op13 checks session and store binding; expiry and retirement release handles.
Capacity is process-local to a single broker; no multi-broker reservation,
full identity authentication, queue fairness, CPU/bandwidth/storage isolation
or subject retirement policy. Revoked or abandoned session's volatile handles
can remain until expiration. Budget sizes are fixture decisions, not server SLA.

B02: op10 returns opaque snapshot handle, presence, total byte length, SHA-256,
ordered length-prefixed UTF-8 parts. No segment IDs or internal canonical
manifest returned. Internal L-DOC representation and integrity checks retained.
Two same-content responses excluding snapshot handle match byte-for-byte despite
three intervening allocations for another namespace. This closes the tested
segment-number channel, not all allocation, raw object ID, length/timing or
global-capacity channels. Native VNX5 adapter is incompatible; new typed bridge
still needed.

B03: op12 bounded integer stack expression, target, at most 32 instructions,
LOAD/LITERAL/checked ADD/SUB only, at most 16 distinct dependencies including
target. Broker derives exact set, checks session binding, live read/write
rights, raw target policy, incarnation and versions before evaluating.
No guest code execution or arbitrary Sedrava integration. Exact expression
bytes are domain-separated as VNX6-COMPUTE and use existing shared ordered
receipt path; conflict and success durable, overflow/denial common
non-confirmation. Raw CAS deliberately remains declared-set only; negative
control still accepts externally computed value from omitted read.
No claim of all-program dependency completeness.

All four operation digest domains use VNX6. Initial candidate integration
caught stale VNX5-DOC digest prefix; fixed and full candidate groups rerun.
Prior VNX5 compiled separately. No compatibility or migration claim.

## Journal and evidence

V6 journal user_version 6, four operation tags, exact typed body and digest.
Expression encoding and structure checked at prepare and recovery. No bearer
persisted; private directory, EXTRA, durable local record before ACK. Two
unit tests: mixed four-kind states and malformed/recomputed-digest corruption.
No V5-to-V6 migration or encrypted local storage.

Rust: 14/14 unit tests. Actual integration: 5 normal groups (B01, B02,
restricted B03, malformed/overflow/revocation/protected target/wire rejection,
shared action/raw/doc sequence and retirement), two SIGKILL before/after
compute COMMIT, one real client SIGKILL and broker restart group. 8/8 groups.
Four committed operations (compute/raw/action/document), fifth unsent compute
recovered as Unknown, explicitly cancelled, ACK=5, retired. Recovered values
110,7,23 and one document segment/action event; no repeated effect. Journal
and database integrity checked; synthetic bearer bytes absent. In BEFORE
case old value 100 and no receipt; explicit cancel fences late request.
AFTER case value 105 and committed receipt, repeated request unchanged.
No VM stop or block fault in this installment; earlier VNX5 qualification
does not transfer.

Normal binary SHA-256 07c2d5eb0d1affc31a42e823561d5cbe6fd2462a97d225442fa33a84c3dad9f6
Fault binary SHA-256 8dc7326b67c56e0b6ab3a13093717f6e15d3aa4959ca9cde841256437c301bad
VNX5 reference build SHA-256 fd0cd2b3f3eb43c736b1fda442d591d834973de803a3dd1a27c63f19068b7c8f
Job job_01M965ZE6T001PGGV254J0SR35 succeeded. Actual code/test harness saved
locally. Build with rustc --edition=2021 -D warnings -O --cfg vnext_fixture
--cfg vnext_receipt_fixture --cfg vnext_resolution_fixture --cfg
vnext_action_fixture --cfg vnext_document_fixture --cfg vnext_guest_fixture
--cfg broker_parallel_fixture prototype/store.rs; fault adds
--cfg vnext_fault_fixture. Unit build --test. Reference omit guest flag.
Run test_contract_007b_candidate.py NORMAL FAULT VNX5, alongside
test_broker_002.py, client_journal_v6.py, compute_journal_worker.py, using
disposable synthetic UID/GIDs 61077/61078.

CONDITIONAL GO for named candidate tests; NO-GO for public ABI or independent
subject isolation claim. Next pure runtime and mediated SDK, updated native
adapter, VNX6 VM qualification and remaining SR-008E gates. GitHub Actions
not invoked.
