# Register of architectural guarantees

2026-12-04. Evidence register, not certification or a progress percentage.
Constitution P01–P13 remains binding. Status applies only to the named
implementation, environment and adversarial scenarios. A later change may
invalidate evidence without invalidating the intended guarantee.

Status: OPEN (not adequately tested), VIOLATED (counterexample), CONDITIONAL
(named scenarios passed). No promotion based solely on a test count. A failed
mandatory invariant blocks promotion until corrected and requalified.
Evidence must retain negative results, exact source/build identity, environment,
test procedure, observed outcomes and limitations. Re-run affected guarantees
after changes to schema, storage, policy, protocol, runtime, recovery or host.

| ID | Guarantee | Attempt to violate | Evidence and scope | Status / next gate |
|---|---|---|---|---|
| G01 | Atomic data and receipt | Interrupt commit; replay exact and modified request | [VNEXT-006](experiments/VNEXT-006.md), VNX5 process tests and [SR-008E-1](experiments/SR-008E-1.md) three post-COMMIT VM scenarios; [SR-008E-2](experiments/SR-008E-2.md) in-flight document and action fault tests | CONDITIONAL; wider VM qualification remains OPEN |
| G02 | Success only after durable commit | Cut VM after COMMIT and after reply | [SR-008A](experiments/SR-008A.md): original VNX2 DELETE/FULL loses committed state before response; EXTRA correction passes five named scenarios | VIOLATED for original FULL; CONDITIONAL corrected pinned VNX2 only; VNX5 seven DELETE/EXTRA VM scenarios CONDITIONAL; full SR-008E OPEN |
| G03 | Current authority governs historical data and receipt disclosure | Revoke/classify, checkout, query and replay | VNEXT-005/006, synthetic sessions; not arbitrary administrator or independent application isolation | CONDITIONAL; subject and restore gates |
| G04 | No duplicate execution of an ordered request | Lost result, replay, cancel race, repeated ACK | [VNEXT-004](experiments/VNEXT-004.md), [VNEXT-006](experiments/VNEXT-006.md); bounded stream, exact typed digest; SR-008E-2 mixed journal cancellation/ACK VM cases | CONDITIONAL; backup rollback and wider VM tests |
| G05 | Protected domain rule cannot be bypassed by raw write | Negative transfer, concurrent transfers, legacy CLI mutation | [VNEXT-005](experiments/VNEXT-005.md); fixed disjoint pair, trusted executor | CONDITIONAL fixed policy; general rules OPEN |
| G06 | Coherent document revision | Concurrent edit, malformed UTF-8, max size, historical classification | VNEXT-006, canonical L-DOC, 31 x 64 KiB, process loss; SR-008E-1 post-COMMIT VM document test | CONDITIONAL; broader VM loss, retention, larger docs OPEN |
| G07 | Guest computes without ambient effects | Filesystem/network/process/clock/random, malformed values, resource exhaustion | Native demonstration has full core dependencies, not isolated; [007A draft](contracts/VNEXT-007A.md) | OPEN VNEXT-007B/C |
| G08 | Subject isolation and bounded authority lifecycle | Cross-subject handle, confused deputy, grant chain, revocation race | Synthetic Linux UID/bearer fixture; [007B B01](contracts/VNEXT-007B.md): one session fills all 32 handles, denies another | VIOLATED proposed resource isolation in current fixture; subjects OPEN VNEXT-008 |
| G09 | Controlled external effects with honest uncertain result | Lost external response, duplicate delivery, revoke, retry | Internal receipt not external exactly-once proof | OPEN VNEXT-009 |
| G10 | History remains correct and affordable under branch/concurrent load | Deep historical reads, fork, checkout, compaction while reading | [SR-003B](experiments/SR-003B.md), synthetic layout comparison; VNX5 full root copy | OPEN equivalent semantics VNEXT-010A/B |
| G11 | Disaster restore does not revive revoked authority or repeat effects | Restore old backup; lose separate authority journal; mix state planes | No qualified rollback fencing | OPEN SERVER-003 |
| G12 | Schema migration is crash safe and old writers rejected | Interrupted migration, wrong version, old binary, repeated cutover | Schema guards; no VNX5 migration | OPEN |
| G13 | Retention and deletion respect owner policy | Retrieve erased content from history, cache, backup or receipt | No comprehensive erasure qualification | OPEN |
| G14 | No disclosure beyond stated threat model | Object allocation identifiers, length, timing, metadata | [007B B02](contracts/VNEXT-007B.md): segment ID gap 301→305 with three intervening allocations, disjoint grants | VIOLATED proposed allocation-order concealment; other channels OPEN |
| G15 | Independent reproducibility | Rebuild exact binaries, rerun negative and positive tests | Reports public; full candidate source publication incomplete | OPEN |

No guarantee of physical power-loss equivalence, arbitrary cross-kind batch
atomicity, exactly-once external effects, physical erasure, or security against
a privileged database owner. Unknown is not proof of failure. Keep the four
contract attack families as a minimum, not a sufficient condition for ABI freeze.

### Contract review refinement (04.12.2026)

[007B](contracts/VNEXT-007B.md) B03 reproduces an omitted dependency outside the declared raw snapshot; declared joint snapshot correctly conflicts. Raw CAS is not complete arbitrary computation provenance. ACK is a client instruction, not proof of durable local journal. Draft [007A 0.2](contracts/VNEXT-007A.md) clarifies both. Public ABI remains NO-GO.

### VNX6 and cryptography (06.12.2026)

[007B-2](contracts/VNEXT-007B-2.md): VNX5 counterexamples retained.
For VNX6 in one broker and up to eight trusted registered subjects, B01
reserved snapshots and B02 content view PASS in named tests (G08/G14
CONDITIONAL for these narrow properties only). Full independent identity,
other resources, global metadata and timing remain OPEN. B03 arithmetic
executor derives all LOAD/target dependencies; arbitrary raw computations
remain outside that guarantee. G01/G04 process recovery for four operation
kinds CONDITIONAL; VNX6 VM durability OPEN.

| ID | Guarantee | Attempt to violate | Evidence and scope | Status / next gate |
|---|---|---|---|---|
| G16 | Mandatory hybrid key agreement cannot silently fall back | Offer classical-only TLS group | [PQC-001](experiments/PQC-001.md), OpenSSL loopback, classical certificate | CONDITIONAL smoke only; integrated network OPEN |
| G17 | Updates authenticate exact artifact and resist rollback | Alter manifest, substitute key, replay old release | PQC-001 signature smoke detects changed message; no actual update verifier | OPEN SERVER-003; [ADR-0007](adr/0007-pqc-profile.md) |

PQC algorithms do not by themselves establish authority, freshness, rollback
resistance or secure implementation.

### Pure worker first evidence (06.12.2026)

G07: [007C-1](contracts/VNEXT-007C-1.md), actual separately built Sedrava
pure modules, 32 library tests, 8 process/control groups, Linux seccomp
and individual process resource limits. CONDITIONAL only for named
syscall/transport/limit tests; full guest isolation OPEN. Native prefilter
startup, vDSO/CPU/timing channels, trusted launcher, subject and manifest
binding, complete dependency tracking and mediated persistence are
separate gates. No network or PQC keys in the pure worker.

### Mediated execution (06.12.2026)

G01/G03/G04/G06/G07: [007C-2](contracts/VNEXT-007C-2.md) provides
conditional evidence for a trusted installed mapping, complete declared
state snapshot, raw/doc commit, live read revocation and mixed
process recovery. Worker output is not proof of arbitrary business
invariants. Local source/manifest digest is not a digital signature
(G17 remains OPEN). Trusted root fixture is not production launcher,
subject isolation or VM durability evidence.

### Signed applications (06.12.2026)

G17: [007C-3](contracts/VNEXT-007C-3.md) ML-DSA-65 signature, exact
artifact/source binding, independent local permission check, same-version
equivocation and older-release rejection across ordinary registry restart,
interrupted pre-COMMIT install recovery and actual signed application
execution. CONDITIONAL named controls, not system-update qualification.
G11/G17 counterexample: intact older local registry accepted absent
independent minimum; configured minimum rejects old package but is not
durable external rollback fencing. Key lifecycle, policy provenance,
atomic update/stream migration, VM faults remain OPEN.

### VNX6 first VM evidence and subject proof (07.12.2026)

G01/G02/G04/G06: [SR-008F-1](experiments/SR-008F-1.md) four named
VNX6 VM scenarios CONDITIONAL, including 56 discarded sectors at
pre-COMMIT cut, post-COMMIT receipt recovery and four-kind journal
after ACK/cancel. No transfer of VNX5 block-fault evidence. Full
durability, WAL, backup rollback, in-flight faults remain OPEN.
G08: [VNEXT-008-PROOF-1](contracts/VNEXT-008-PROOF-1.md) local
ML-DSA-65 proof, single-use challenge, key/subject/purpose binding,
expiry and in-memory key epoch controls CONDITIONAL. Actual independent
authentication/session binding, durable revocation and trust lifecycle
OPEN. No public admission endpoint.

### Matched block faults and durable trust policy (07.12.2026)

G01/G02/G04/G06: [SR-008F-2](experiments/SR-008F-2.md) VNX6 DELETE and
WAL both recover old exact state on named document dirty-cache cut and
action FLUSH EIO tests. CONDITIONAL; eight VM pairs cumulative.
Torn/reordered sector model controls do not establish guest qualification.
G08: [PROOF-2](contracts/VNEXT-008-PROOF-2.md) local key policy epoch and
revocation survive process restart and interrupted update; live policy
checked through proof verification. No broker sessions issued or revoked.
G11 counterexample: actual old policy backup accepts previous key absent
independent minimum epoch, externally configured floor rejects. Durable
external trust floor and cross-plane recovery remain OPEN.

### Partial-write recovery and atomic subject epoch (07.12.2026)

G01/G02/G04/G06: [SR-008F-3](experiments/SR-008F-3.md) schema12
DELETE/WAL named torn-sector and out-of-order subset tests PASS,
12 VM pairs cumulative, CONDITIONAL for exact faults. Physical
hardware, broader fault combinations and other gates OPEN.
G08: [PROOF-3](contracts/VNEXT-008-PROOF-3.md) actual local PQC proof
mints scoped broker session. Schema12 counterexample: proof key
revocation does not automatically revoke existing bearer. Separate
schema13 candidate checks current epoch and key/artifact/store at mint,
changes policy and revokes all old subject sessions atomically.
Named process tests CONDITIONAL; independent identity, actual launcher,
orphan admission, receipt reconciliation and VM qualification OPEN.
G11 rollback fencing remains OPEN, including all-plane backup restore.

### Epoch VM controls and revoked stream archival (07.12.2026)

G08: [SR-008G-1](experiments/SR-008G-1.md) schema13 four VM pairs
CONDITIONAL, atomic epoch/revocation before/after COMMIT in DELETE/WAL.
[PROOF-4](contracts/VNEXT-008-PROOF-4.md) schema14 owner-only explicit
archive retains exact remaining terminal receipt evidence and metadata,
reclaims persistent session slot, does not re-enable old bearer.
CONDITIONAL named process tests; no guest disclosure, ACK equivalence,
cross-stream deduplication, archive signing or independent audit proof.
G01/G04 schema14 process faults only, VM and migration OPEN.
G11 external rollback fencing still OPEN.

### Archive VM and offline witness (07.12.2026)

G01/G04/G08: [SR-008G-2](experiments/SR-008G-2.md) schema14 two
DELETE archive VM pairs CONDITIONAL, exact receipt/archive state,
no revived revoked bearer. Other journal modes and faults OPEN.
G11/G17: [RECOVERY-001](contracts/RECOVERY-001.md) signed current
checkpoint comparison, monotonic subject epoch and explicit restore
authorization CONDITIONAL for named offline process tests. Actual old
broker backup resurrects mint authority without gate. Joint witness
rollback defeats protection; signer trust, independent monotonic state,
mandatory launch gate and cross-plane continuous fencing OPEN.

### Separate-host recovery witness (07.12.2026)

G11/G17: [RECOVERY-002](contracts/RECOVERY-002.md) CONDITIONAL
for five named two-host launch controls; real ML-DSA-65 signed
fresh challenge, current backup launch, stale/replay/tamper/timeout
denial. Distinct VDS and keys, physical/control-plane independence not
proven. Trusted coordinator and private staging; mandatory only within
test wrapper. No continuing lease, concurrent advance/launch fencing,
all-plane rollback or production boot enforcement. G11 remains OPEN.

### Exclusive recovery reservation (07.12.2026)

G11/G17: [RECOVERY-003](contracts/RECOVERY-003.md) CONDITIONAL
for named two-host distinct reservation/finish controls and witness
process faults. Active reservation blocks distinct acquisition and
head changes, persists if reply lost; explicit finish advances head
atomically. Trusted coordinator, exact-request repeat, no proof of
single execution against malicious owner, no forced takeover or
continuous execution fencing. No live mutation or VM qualification.
G11 remains OPEN.

### Supervised launch and mutated checkpoint (07.12.2026)

G01/G04/G11/G17: [RECOVERY-004](contracts/RECOVERY-004.md) CONDITIONAL
for seven local actual process groups, single-use grant ledger, guarded
broker parent-death test, signed mutated backup, exact restored replay.
No guarantee against ledger rollback or trusted-owner bypass, no arbitrary
descendant containment, mandatory boot or integrated two-host supervisor
qualification. Orphan reservation retained without automatic takeover.
G11 remains OPEN.

### Durable finalization (11.12.2026)

G01/G04/G11/G17: [RECOVERY-005](contracts/RECOVERY-005.md)
CONDITIONAL for ten named local process groups. Exact durable finish
request and signed acknowledgment, lost-response retry, before/after
local COMMIT controls, next-generation admission only after confirmation.
Actual two-host workload and first witness commit observed; local ack
pending, remote retry and restored second generation unverified.
Local ledger rollback and full distributed recovery remain OPEN.

### Offline boot bundle (11.12.2026)

[SERVER-001A](experiments/SERVER-001A.md) CONDITIONAL for four named
clean VM boots, synthetic write and restart/replay, explicit missing
and existing-store refusals, five host-side signed-bundle negative
controls. No Secure Boot, mandatory recovery gate, arbitrary power
loss, public network or independent-kernel claim. SERVER-001 and
G11/G17 remain OPEN.
