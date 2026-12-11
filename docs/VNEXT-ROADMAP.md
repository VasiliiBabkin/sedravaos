# vNext: architectural stabilization roadmap

2026-12-01. Accepted engineering direction after independent review; Constitution unchanged. No production migration or release authorization. v5 main remains behavioral reference. Single implementation line: [research/vnext-contract](https://github.com/VasiliiBabkin/sedravaos/tree/research/vnext-contract), based on v6 and SR-007C; experiments remain evidence, not guarantees. New public ABI, GUI expansion and native group-commit priority paused.

## Decisions

- [ADR-0001: state planes and recovery](adr/0001-state-planes.md)
- [ADR-0002: snapshots and transaction dependencies](adr/0002-snapshot-transactions.md)
- [ADR-0003: Sedrava guest boundary](adr/0003-sedrava-guest.md)
- [ADR-0004: unified development line](adr/0004-vnext-line.md)
- [ADR-0005: server-first practical profile](adr/0005-server-first.md)

## Gates, in order

0. Stabilization: ADRs recorded; executable point-set contract [VNEXT-001](https://github.com/VasiliiBabkin/sedravaos/blob/7f40208a8fc5fadf7b9150243b6e71e12e177a96/docs/experiments/VNEXT-001.md), 17 model tests PASS. Still requires review and real broker validation.
1. Real transaction engine: atomic point-set snapshots, current authority, opaque session-bound tokens, read/write dependencies, action capabilities, broker-owned allocation and independent changes. No guest-visible global generation. Compare incremental branch-capable layouts with identical semantics and strong SQLite baseline; benchmark dynamic keys, deep histories and retention.
2. Recovery: common receipt/ACK protocol, durable client journal without embedded bearer credentials, all pending operations, store-instance binding, bounded quotas and copy-only v5 migration. Differential regression, cutover/forward recovery, SR-008 controlled VM/block fault campaigns, independent backups.
3. Sedrava: pure runtime build boundary and process isolation, manifest/SDK, trusted domain executor, registered policy and action-scoped grants. Coordinate separate language branch; main Sedrava unchanged.
4. Work environment: L-DOC unified on common API, window/patch, staging and retention; real note/editor/history/manager only after contract gates.
5. Effects and optimization: SR-009 outbox/unknown reconciliation, then group commit and scheduling with unchanged semantics; SR-010 comparison and optional SedravaSQL experiment. No engine selection.
6. R6 comparison with strong conventional Linux+SQLite+capability middleware solution, including complexity, safety, recovery and development ergonomics. Standalone kernel investigation conditional, not a commitment.

Existing SR reports remain historical. The v5 isolated group-commit experiment SR-007A and v6 document broker SR-007–007C are distinct. Neither warrants promotion; do not extend global generation into SDK. Constitution retains priority over ADRs. Any failure of mandatory invariants blocks the affected gate.

## Progress: VNEXT-002

[Actual Rust broker point-set fixture](https://github.com/VasiliiBabkin/sedravaos/blob/42255e365ae4dc2faaa619a27593c6ac24416f9a/docs/experiments/VNEXT-002.md) passed 12 integration groups, including distinct guest process disjoint commits and six mixed read/write races; two real process-kill recovery groups; 9 Rust unit tests, 17 prior model tests, and 11 normal v6 native document integration groups. Fresh schema-7 fixture, private protocol, no migration or production ABI. Session bearer and UID are not independent per-app isolation; volatile bounded snapshots and full root copy remain. State recovery alone is not receipt recovery. Active implementation head advances to [research/vnext-002](https://github.com/VasiliiBabkin/sedravaos/tree/research/vnext-002), descending from VNEXT-001; prior branch retained as evidence. Next contract gate: common durable receipt identity/ACK and client journal, explicit action grants and trusted dependency derivation.

## Progress: VNEXT-003 and SR-008A (02.12.2026)

[VNEXT-003](experiments/VNEXT-003.md) adds VNX2 durable receipt/ACK fixture, bounded ordered streams and private client journal; 54 tests/groups passed in original run. Full source publication remains incomplete; local implementation base 86ccad94dca6f18d8acbb2899b5052394dafbf3b. [SR-008A](experiments/SR-008A.md) found an actual VM-loss counterexample: DELETE/FULL lost the completed transaction and receipt after COMMIT before response. Corrected local candidate 8b0929d842aabcedc66d21b8d289e9db52f5999c requires EXTRA and verifies the setting, also uses EXTRA for client journal. Five corrected VM scenarios and 23 host tests/groups pass, including after received success. NO-GO for DELETE/FULL acknowledged durability; CONDITIONAL GO for scoped corrected fixture only. No schema migration, physical disk qualification or production selection. Next: repeat and broaden fault campaign (WAL, volatile block cache and actual client VM loss), safe unknown/stream resolution, action grants. Active source is local branch research/vnext-004-power; public vNext-002 remains last fully published implementation.

## Progress: SR-008B (02.12.2026)

[SR-008B](experiments/SR-008B.md) adds a bounded NBD volatile-sector cache. Six fixture tests and three real VM cut scenarios pass (WAL/EXTRA before COMMIT and after reply, DELETE/EXTRA after reply). Wire controls discard actual unsynchronized sectors and return EIO for valid failed FLUSH; no dirty sectors remained at the broker cut points. No real guest COMMIT device-error test yet. Candidate source local commit 477efac85106f7a4361083708dcda145786616e6. Next qualify in-operation errors, nonempty-cache cuts, torn/reordered writes and client-journal VM loss; no production profile promotion.

## Progress: SR-008C (02.12.2026)

[SR-008C](experiments/SR-008C.md): five in-flight VM fault scenarios PASS, nine device controls PASS. Nonempty cache discarded in both profiles; live FLUSH EIO causes ext4 read-only remount and non-confirmation, no false success; one verified mixed old/new sector in DELETE/EXTRA. No core modification. Local implementation commit 8df04aa855a582762f3047a16cd6ecd53b4a654b. Conditional GO for tested fault points only; next seeded reorder/subset persistence and client journal VM loss, then resume unknown resolution and domain action work. Full source publication remains incomplete.

## Progress: SR-008D (02.12.2026)

[SR-008D](experiments/SR-008D.md): one seeded reordered-subset WAL/EXTRA VM trial and two actual client-journal DELETE/EXTRA VM trials PASS; 15 unit controls PASS. Later FLUSH attempt inconclusive due to insufficient distinguishable sectors, evidence retained. Local commit 4992f5367c627c445a1dd9a4ece6b6ddefa681e9. Conditional GO for completed scenarios only. Resume safe Unknown resolution and stream retirement, then trusted domain actions. Keep broader block/randomized/migration fault qualification open. Full experimental source publication remains incomplete.

## Progress: VNEXT-004 (02.12.2026)

[VNEXT-004](experiments/VNEXT-004.md) adds explicit durable cancellation, exact request fencing, acknowledged stream retirement, explicit admin abandonment after revocation and separate VNX3 client journal. 38 tests/groups PASS, including six final commit/cancel races, four broker SIGKILL groups and actual client recovery. Local commit de5fb95cabec60d022da63c837c06badc4d663c5. Conditional GO for research only; new schema 9 not migrated or VM-qualified. Lost retirement response remains Unknown; admin retention/audit and backup rollback fencing open. Next domain actions and trusted dependency derivation, common document receipts. Full experimental source publication remains incomplete.

## Progress: VNEXT-005 (03.12.2026)

[VNEXT-005](experiments/VNEXT-005.md) adds a bounded trusted directional transfer policy, independent per-session action grant, automatic pair dependencies, raw mutation guards, checkout invariant validation, durable rejection and shared VNX4 raw/action receipts and client journal. 32 tests/groups PASS, including two broker SIGKILL barriers and mixed client-journal recovery. Local commit 53db55d26946b30bc05d228110cd3afc89bf0e69. Conditional GO for fixed policy only; schema 10 not migrated or VM-qualified, no generalized rule language or full audit retention. Next common document receipts and typed Sedrava guest interface, then incremental history/migration/fault gates. Full experimental source publication remains incomplete.

## Progress: VNEXT-006 (03.12.2026)

[VNEXT-006](experiments/VNEXT-006.md) adds canonical L-DOC to the same VNX5 stream/receipt/ACK/cancellation contract as raw and action operations, opaque document snapshot and broker allocated segment IDs. 44 tests/groups PASS including actual mixed journal recovery, 31 x 64 KiB round trip and pinned native Sedrava transitions (1048637 bytes, 17 segments). Local commit 7bca65947b3f384ad305dee8b10200d2676c4c9d. Conditional GO for research. Not arbitrary atomic cross-kind batches; old DocumentStore contract must be revised rather than fabricated generation/version; native demonstration has no persistent journal. Next typed guest contract, pure runtime boundary and SDK; then history/patch optimization, migrations and VM fault reruns. Schema 11 not migrated or power-qualified. Full experimental source publication remains incomplete.


## Accepted target profile (04.12.2026)

Owner approved **SedravaOS Server first**, with Desktop remaining a planned profile of the same architecture. See [ADR-0005](adr/0005-server-first.md). VNEXT-007 through VNEXT-010 cover pure execution and typed SDK, subjects, mediated network/effects, then history and performance. SERVER-001 through SERVER-004 cover the private Linux-based bootable VM, hostile-load qualification, migration/backup/update and a restricted real application. Existing recovery, retention, migration and R6 comparison gates remain mandatory; no production promotion and no independent kernel decision. The next implementation task remains VNEXT-007.

## Review-driven qualification gates (04.12.2026)

[ADR-0006](adr/0006-qualification-gates.md) splits VNEXT-007 into A (contract), B (destructive review), C (pure runtime/SDK), and places SR-008E alongside it as an independent qualification track. Both applicable gates must pass before VNEXT-008 promotion. VNEXT-010A is architecture selection under equivalent branch-aware workloads, VNEXT-010B performance tuning. See [guarantee register](GUARANTEES.md) for scoped evidence, counterexamples and open conditions. These are qualification gates, not completion claims.

### First execution under ADR-0006 (04.12.2026)

[SR-008E-1](experiments/SR-008E-1.md): two matched SQLite syscall controls show additional post-unlink directory fdatasync in EXTRA; three VNX5 DELETE/EXTRA post-COMMIT/pre-response VM cases PASS for raw, action and document. All cuts had zero dirty entries. Full SR-008E remains OPEN. [VNEXT-007A](contracts/VNEXT-007A.md) private typed contract draft 0.1 ready for destructive review, not runtime implementation. Local candidate evidence commit 8b634f6e41a1abb4708d9ce24483cb91c2f9732c. Next 007B and remaining SR-008E gates; no promotion to 008 yet.

### SR-008E-2 / 007B installment 1 (04.12.2026)

[SR-008E-2](experiments/SR-008E-2.md): four additional VNX5 VM pairs PASS, including two nonempty-cache faults and two actual mixed-journal recoveries; 12 controls PASS. Seven VNX5 VM pairs cumulatively, only named scenarios qualified. [007B](contracts/VNEXT-007B.md): four passing review groups, three reproduced limitations (global snapshot starvation, allocation metadata, omitted computation dependency). [007A draft 0.2](contracts/VNEXT-007A.md) narrows claims. Local evidence commit af41b3dc74ce5fd3d41646d56ab94c1675b1d7b8. No public ABI freeze, no VNEXT-008 promotion. Next address subject-level resource admission, opaque guest document identifiers, tracked computation dependencies and remaining fault gates. No final backend choice.

### VNEXT-007B installment 2 and PQC (06.12.2026)

[VNX6](contracts/VNEXT-007B-2.md), schema 12, corrects the tested B01
single-subject snapshot starvation and B02 segment-number channel; B03
bounded trusted arithmetic only, ordinary raw CAS still declared-set.
14 Rust unit tests, 2 journal unit tests, 8 actual integration groups PASS,
including two compute SIGKILL barriers and mixed four-kind client recovery.
Local source commit ab1ca90f51b8c3fd7b7471f9ca90244d041ffbd5. VNX6 not VM-qualified or migrated; public ABI
NO-GO. [ADR-0007](adr/0007-pqc-profile.md) establishes PQC and crypto agility
from design start. [PQC-001](experiments/PQC-001.md) 4 smoke groups PASS
on installed OpenSSL 3.5.10, including strict hybrid TLS group rejection
of classical-only offer. Not PQ authentication or deployed integration.
Next 007C typed pure runtime/SDK and VNX6 VM qualification; subject and
network key lifecycle at 008/009, signed updates and recovery SERVER-003.

### VNEXT-007C installment 1 (06.12.2026)

[007C-1](contracts/VNEXT-007C-1.md): standalone pure Sedrava worker from
pinned upstream modules, pruned offline lock, private full-state
transport, Linux x86_64 default-deny syscall filter and unprivileged
resource-bounded test launcher. 32 library tests and 8 integration/control
groups PASS, including 11 denied syscalls, resource limits and a native
1048638-byte document round trip. Local commit d394ec2e82f78c8e3c7c67be30afcdddfab6f8ac. Conditional
for named controls, not complete sandbox or deployed SDK. Next mediated
typed intent bridge, authenticated program/manifest binding, aggregate
budgets and VNX6 VM qualification. ADR-0007 unchanged; cryptographic
keys and network effects remain outside pure worker.

### VNEXT-007C installment 2 (06.12.2026)

[007C-2](contracts/VNEXT-007C-2.md) connects actual isolated Sedrava
transitions to VNX6 through a trusted manifest-bound adapter and V6
journal. Six integration groups PASS: scalar/read-only conflict,
source and journal manifest binding, actual adapter SIGKILL/restart,
revocation/cancel, document editing and 1104012-byte exact round trip
after a concurrent conflict. Local source commit b9ee8cb6ac7682898e0b3e93ee97719a82f45574. One
homogeneous operation per transition, no arbitrary domain policy or
signed loader. VNX6 VM qualification and production isolation remain
OPEN. No public ABI or 008 promotion.

### VNEXT-007C installment 3 (06.12.2026)

[007C-3](contracts/VNEXT-007C-3.md): ML-DSA-65 signed application package,
pinned publisher key, canonical manifest, independent local permission
policy and transactional version registry. 4 controls + 1 actual mediated
execution group PASS. Local source commit 6895720f93705baddedddc1ce6c00070a1498591. Negative rollback
control: intact older registry accepted without an independent trusted
minimum; configured minimum rejects it. No external monotonic storage,
automatic live upgrade, PKI or system-update qualification. Next qualify
VNX6 in VM and examine launcher, subject identity and trust lifecycle.
ADR-0007 unchanged; no public ABI or 008 promotion.

### SR-008F-1 / subject proof preparation (07.12.2026)

[SR-008F-1](experiments/SR-008F-1.md) four VNX6 DELETE/EXTRA VM pairs
PASS: compute before/after COMMIT, mixed journal after ACK and after
cancel before local observation. First cut discards 56 dirty sectors;
others zero. 22 repeated controls PASS. First wrong-initramfs launch
retained as fixture failure, excluded. [VNEXT-008-PROOF-1](contracts/VNEXT-008-PROOF-1.md)
4 groups PASS with actual ML-DSA-65 local proof of possession, no broker
session issuance or durable identity epoch. Local evidence commit e11672681c73dc97d3f37745ee6ccff9190b3d65.
Remaining VNX6 in-flight faults, WAL, recovery and isolation gates OPEN.
No promotion to 008 or public ABI; ADR-0007 unchanged.

### SR-008F-2 / persistent subject policy (07.12.2026)

[SR-008F-2](experiments/SR-008F-2.md): four matched VNX6 in-flight VM
pairs PASS, DELETE and WAL document dirty-cache cut and action FLUSH EIO.
Discarded sectors 200/200 vs 56/72, all recovered old state with no false
receipt; no performance/backend choice conclusion. Eight VNX6 pairs
cumulatively. Ten repeated block-model controls PASS.
[PROOF-2](contracts/VNEXT-008-PROOF-2.md): four local durable ML-DSA-65
trust-policy groups PASS, actual backup rollback counterexample remains.
Local evidence commit 805906c6ca4800ee8216b01acc9b3e129f061fed. Next VNX6 torn/subset faults, WAL
post-COMMIT/mixed journal, actual session binding and rollback fencing.
No public ABI or 008 promotion.

### SR-008F-3 / atomic subject epoch candidate (07.12.2026)

[SR-008F-3](experiments/SR-008F-3.md) four VNX6 schema12 torn-sector and
seeded out-of-order subset VM pairs PASS, DELETE/WAL, exact old state and
no false receipt. Twelve named VNX6 pairs cumulatively.
[PROOF-3](contracts/VNEXT-008-PROOF-3.md): actual local ML-DSA proof-to-
session admission; reproduced cross-plane revocation defect in schema12.
Separate opt-in schema13 atomically changes epoch and revokes existing
subject sessions; checks expected key/artifact/store/epoch at mint.
14 unit tests and 3 process integration groups PASS; no schema13 VM
qualification or migration. Local evidence commit ecd7b55d089574fc376b72ff8bc36309a982c19a. Next
reconciliation of revoked streams, independent rollback fencing,
broader durability and full trusted launcher. No public ABI or 008
promotion.

### SR-008G-1 / revoked-stream reconciliation (07.12.2026)

[SR-008G-1](experiments/SR-008G-1.md) four schema13 epoch-policy VM
pairs PASS, DELETE/WAL before/after COMMIT. Retains earlier receipt,
atomic revoke and independent subject access. Synthetic fingerprints,
not PQ signature verification in VM. Separate [PROOF-4](contracts/VNEXT-008-PROOF-4.md)
schema14 owner-only explicit review/archive, exact digest binding and
transactional quota reclamation, no restoration of revoked authority.
14 Rust tests + 3 archive + 3 epoch-regression process groups PASS.
Local source commit 481e4d5c5f03255cff9f9ec484c71f31543dfc16. Schema14 VM qualification, external
rollback fencing, operator reconciliation and production launcher OPEN.
No promotion to public ABI or VNEXT-008.

### SR-008G-2 / offline recovery witness (07.12.2026)

[SR-008G-2](experiments/SR-008G-2.md): two schema14 DELETE archive
VM pairs PASS before/after COMMIT; exact receipt/archive, revoked
authority remains denied, idempotent retry. Separate [RECOVERY-001](contracts/RECOVERY-001.md)
ML-DSA-65 signed offline checkpoint witness; three actual process groups
PASS. Old raw broker backup resurrects mint authority without gate,
current witness rejects stale checkpoint and decreasing epoch. Joint
rollback defeats gate; no independent physical witness or mandatory
startup integration. Local evidence commit 7ed3b33e45f949c7b2f2907d8d56878b43966df8. G11 OPEN.
Next independent witness trust domain and recovery/startup protocol,
WAL archive, all-plane fencing and migration.

### RECOVERY-002 separate-host witness (07.12.2026)

[RECOVERY-002](contracts/RECOVERY-002.md): two real VDS instances,
separate ML-DSA-65 response key on second host, signed nonce-bound
restore authorization and actual pinned schema14 broker launch probe.
Five expected launch results: old denied, current READY, replay,
tampered staging and missing response denied. Local commit 871c2d1f8c0969dddf5be07b6e72c2f1ef3573ed.
Gateway administrative channel only, no public endpoint or production
restore. Point-in-time witness assertion; raw owner CLI not fenced,
concurrent advance/launch and live mutation fencing, independent trust
recovery and all-plane backup remain OPEN. G11/G17 not closed.

### RECOVERY-003 exclusive reservation (07.12.2026)

[RECOVERY-003](contracts/RECOVERY-003.md): real two-VDS ML-DSA-65
exclusive reservation, actual schema14 broker READY/STOPPED, distinct
competing generations and successor checkpoint blocked while active.
Signed finish atomically releases and advances, retry idempotent;
old acquire denied. Witness SIGKILL before/after COMMIT controls PASS,
orphan grant retained with next generation denied. Local commit 1a77e2b46cea7b8603285b0ea8246a32865454be.
No timeout takeover, actual mutation workload, durable local grant
consumption, mandatory boot gate or live process fencing. G11/G17 OPEN.

### RECOVERY-004 supervised single-use launch (07.12.2026)

[RECOVERY-004](contracts/RECOVERY-004.md): seven named local process
groups PASS with actual signed witness and unchanged schema14 broker.
Durable single-use consumption, concurrent/crash controls, guard
integrity, Linux parent-death signal, mixed raw/action/document mutation,
signed checkpoint and actual restored exact receipt replay. Actual
supervisor SIGKILL terminates guarded broker; witness remains reserved.
Local commit 662fa8f568b4c195010f27ae2d69ee7d8843b455. Separate two-VDS integration not yet repeated
with this supervisor. Durable finalization/ack journal, orphan
reconciliation, local ledger rollback fencing and all-plane recovery OPEN.

### RECOVERY-005 durable finalization (11.12.2026)

[RECOVERY-005](contracts/RECOVERY-005.md): ten local process groups
PASS, exact persisted finish packet and signed acknowledgment, real
broker workload/replay and process cuts. Fresh two-host witness grants
actual supervised workload; remote finish committed head2, local
packet remains pending because subsequent relay was blocked by tool.
Remote retry/confirmation and second generation not verified.
Local source commit d00e1e7747f1fca7478af9b2c8f107b8b6cfa187. Ledger rollback, orphan recovery,
VM qualification and multi-plane recovery OPEN. No server-profile
promotion.

### SERVER-001A offline boot bundle (11.12.2026)

[SERVER-001A](experiments/SERVER-001A.md): actual pinned schema14 Linux
boot bundle, ML-DSA-65 host-side manifest verification, five negative
bundle controls, four QEMU boot cases PASS/expected refusal. Actual
commit and restored receipt replay, independent disk inspection.
Local commit 32114b9ec5cfdc4569e2c122152f883c1d645ec1. No network, controlled HTTP, authenticated
runtime or Recovery Witness integration into boot. SERVER-001 OPEN;
no promotion or weakening of prior gates.

### SERVER-001A inventory (11.12.2026)

[Component inventory](experiments/SERVER-001A-INVENTORY.md): all 690
regular-file hashes match staging, fault broker absent. Two repacks
of unchanged staging are byte-identical and match original inventory.
No new signed or boot-qualified image. Source commit 17df35c1870a92031d106c59ee47c7917d2a465a.
Application integration blocked by execution tool, no new VM evidence.
Full reproducibility, SBOM, dependency pruning and SERVER-001 remain OPEN.
