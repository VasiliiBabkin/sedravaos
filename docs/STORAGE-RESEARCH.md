# SedravaOS Storage Research (SR)

30.11.2026. Approved direction, no selection of final storage engine/layout. Constitution P01–P09, P12–P13 governs. Existing schema v5 and SDR1 remain reference; no silent security relaxation or migration. Data identity, contents, current authority, audit, receipts and effect state have distinct lifecycles.

## Current priority (01.12.2026)

The historical program below is retained for evidence. [vNext stabilization](VNEXT-ROADMAP.md) governs new implementation order: explicit point dependencies, atomic reads, current authority and shared receipts before public ABI and further group-commit optimization. The guest-visible global generation is a reference implementation detail, not the new API. Incremental branch-capable storage must be compared under equivalent semantics. SR-008 remains mandatory on disposable virtual storage. No journal or backend selection.

## Requirements

- Preserve atomic multi-object commits, typed identity, monotonic generation, currently valid rights and confidentiality, history/forks without resurrecting authority, receipts across checkout. Never use content hash as capability.
- Bound work, storage, read amplification, retention and recovery. No cross-security-domain deduplication by default; evaluate equality/timing leaks. A hash authenticates content only against a trusted expected digest; authenticated root and anti-rollback are separate problems.
- Keep SQLite as baseline until the strongest semantically comparable layout and storage backend have been evaluated. Never compare a no-authority prototype as equivalent to the full kernel.
- Measure actual file growth, peak transient disk, memory, p50/p95/p99, throughput, read/write amplification, recovery, and worst cases; document failures. Establish equal semantics before performance claims.
- For durable operations explicitly select and verify journal settings. Candidate DELETE/EXTRA versus WAL/FULL, retain production v5 unchanged until crash qualification. Group commit may amortize sync, but never acknowledge before durability.
- All destructive tests only on disposable dedicated virtual disks/VM images; no fault injection on production VDS block devices. Test process crash, VM crash with controlled cache, simulated block failure, independent backups and physical-power loss separately.

## Program
| ID | Work | Status |
|---|---|---|
| SR-001 | Actual v5 growth, baseline replay, storage cost | initial bounded experiment PASS |
| SR-002 | Persistent fixed-domain tree over SQLite, immutable nodes | fixed-domain paged tree and bounded fork experiment PASS; dynamic-key/atomicity not qualified |
| SR-003 | Compare indexed linear history, plain tree, hashed-node tree, strong branch-capable baseline | initial linear and branch trials PASS; deep fork/dynamic key/security equivalence, authenticated root open |
| SR-004 | Retention, reachability, compaction, GC, privacy, quota recovery | isolated rebase/flat trial and process crash PASS; incremental GC, reader races, quota and erasure open |
| SR-005 | Receipt lifecycle: sequence/epoch/floor, conflict fingerprint, explicit expired/unknown, separate proof retention | isolated ordered stream trial 8192 commits, 13 groups PASS; real ABI/client journal/legacy coexistence open |
| SR-006 | Profile IPC, open/parse, auth, tree/SQL, sync, receipt response | real v5 broker, 1024 observations PASS; history/SQL and sync major costs; broader workloads open |
| SR-007 | Group commit, batch reads, concurrency and latency | isolated 16 trials, 2048 writes and four process-crash scenarios PASS; native broker and batch read work open |
| SR-008 | Explicit journal profiles, VM/block fault campaigns, reproducible recovery | planned |
| SR-009 | Atomic outbox and effect link, durable claim, reconciliation, unknown outcomes | planned |
| SR-010 | Semantically equivalent strong SQLite baseline; decision and migration gate; optional SedravaSQL experiment | planned |

SR-001–003 first report: [SR-001-003](experiments/SR-001-003.md). [SR-003B](experiments/SR-003B.md) completed 42 trials with branch histories and batched writes. Delta and checkpoint baselines remain strong candidates; no layout selected. Next deep forks crossing checkpoint boundaries, dynamic keys and large payloads, then SR-004 retention/GC. No production replacement based on bounded trials.

## Coordination with L-DOC
Verified candidate Sedrava source branch commit 1aea87cafd35e9239832068dbc0e95c7bc01054a; released alpha.5 unchanged. DocumentStore contract: [LDOC-OS-001](https://github.com/VasiliiBabkin/sedrava/blob/1aea87cafd35e9239832068dbc0e95c7bc01054a/docs/SEDRAVAOS_L_DOC_STORAGE_TASK.ru.md). [Real v5 transport preflight](experiments/LDOC-OS-001-PREFLIGHT.md) passed for pre-existing writable objects only. New independent OS candidate must implement explicit create authority scoped to a document namespace, fresh IDs never reused across checkout, immutable segment type, manifest CAS, bounded all-or-nothing publication, current rights including all referenced versions, independent receipt inquiry and consistent snapshot read. Use real pinned native DocumentStore codec and actual runtime; reject missing cap, stale generation/version, duplicate IDs, orphan references, incorrect hash, oversized writes, ID collisions, wrong types, revoked authority. Do not treat trusted preallocation/upsert as create-only or expose SQL/host paths. Keep old note and transfer adapters. Separate preview branch, mandatory regressions and migration tests before merge. No automatic GC without explicit policy; uncommitted staging cannot be visible as published document.

No further change to language needed for this immediate integration; the next language-side gate is true editor widget and efficient document representation after measured runtime workload, not required for transport. SedravaSQL receives contract and baseline workloads later, not a mandate to implement an unchosen layout. Sedravarch receives realistic cold history only after retention and workload are specified; no compression claims. Sedraweb unchanged.

## Update: LDOC-OS-001A

[Independent candidate](experiments/LDOC-OS-001A.md) uses actual pinned Rust codec/trait and transactional SQLite. Ten groups PASS, including creation, immutable segments, manifest CAS, scoped receipt and exact SIGKILL before/after commit, real competing processes. Separate schema and trusted test operator; v5 unchanged. Need v5-derived candidate with explicit namespace scope, document types, broker ABI, confidentiality/provenance, revocation and migration qualification. Do not reuse the candidate as production service. 56 selected v5 checks rerun PASS. No additional language/SQL/archive/browser task yet.

## Update: SR-004A / LDOC-OS-001B

[SR-004A](experiments/SR-004A.md): 241 roots, 12 kept, 229 pruned; delta rebase + VACUUM 450560→249856 bytes. All retained values and crash barriers verified on isolated synthetic SQLite. Authority/receipt records are synthetic invariants, not actual capability enforcement; physical deletion not qualified. No final layout chosen. SR-005 receipt lifecycle now a priority along with incremental compaction and reader/pin races.

[LDOC-OS-001B](experiments/LDOC-OS-001B.md): separate v5-derived v6 candidate supports actual document types, scoped creation, live revocation, classification, checked SDR1 and native DocumentStore. 11 integration groups, 6 unit tests, 81 selected regression groups plus real cross-schema refusal PASS. No migration or merge; fixed numeric IDs, no broker allocator, no durable native journal, no full stress or power-loss proof. Need migration and crash gates, then GUI. Main v5 unchanged. No new dependency task to other projects.

## Update: SR-005A / LDOC-OS-001C

[SR-005A](experiments/SR-005A.md): 8192 additional commits, peak 17 retained receipts, explicit acknowledgment and durable sequence floor, 13 groups including four process crash barriers. Receipt detail bounded, not history or total disk; separate ABI and client durability required. Existing random-ID receipts remain untouched.

[LDOC-OS-001C](experiments/LDOC-OS-001C.md): offline copy-only v5→v6 migration fixture 5 groups, exact old source preserved; two real broker SIGKILL barriers before/after COMMIT and 11 repeated document groups PASS. No in-place upgrade or automatic service cutover. Next: SR-006 latency attribution and candidate comparison; sequence protocol integration, migration crash/scale and client durable journal gates. No additional cross-project dependency yet.

## Update: SR-006A / SR-007A (01.12.2026)

[SR-006A](experiments/SR-006A.md): 1024 paired real v5 broker operations; observed sync calls account for median 46.70% (128 objects) and 43.78% (1024) of instrumented write latency, not 80%. Connection setup ~0.06 ms, history/write SQL p50 1.4186→4.6601 ms. No claim exact causal attribution; instrumentation and shared host variation. [SR-007A](experiments/SR-007A.md): isolated real-schema SQLite group commit, 8 configurations ×2 rounds, 2048 writes, per-item live auth/CAS/receipt, no success before group COMMIT, 4 process crash groups PASS. DELETE/EXTRA and WAL/FULL tested; no production profile selected. Larger groups improve throughput but increase confirmation latency. No new kernel or ABI changes. Next SR-008 controlled virtual storage failures; only disposable storage, and no physical power-loss equivalence claim. Native scheduling, persistent connections, batch reads and client journals remain open. No additional cross-project dependency yet.

## Update: SR-008A (02.12.2026)

[Actual isolated VM power-cut emulation](experiments/SR-008A.md): initial DELETE/FULL lost both completed changes and receipt after COMMIT before response; integrity preserved but durability failed. Corrected VNX2 uses DELETE/EXTRA with runtime verification. Five independent disposable ext4 VM scenarios pass (before/after COMMIT, after delivered success, before/after ACK), plus 23 host checks. No live server shutdown, no physical power cut, WAL/block-fault/randomized campaigns remain open. No production profile or migration approval. Preserve negative evidence; previous process-crash-only results do not imply power-loss durability.

## Update: SR-008B (02.12.2026)

[Volatile NBD block-cache fixture](experiments/SR-008B.md): six controls PASS, WAL/EXTRA (two VM trials) and DELETE/EXTRA (one VM trial) PASS. Positive controls actually discard unflushed sectors; all three real broker cut points had zero dirty sectors. Valid FLUSH EIO tested at device interface, not yet in broker COMMIT. No physical qualification, no performance conclusion, no production storage selection. Next in-operation errors, nonempty-cache cuts and randomized/torn/reordered writes.

## Update: SR-008C (02.12.2026)

[In-flight faults](experiments/SR-008C.md): five real VM seed/recovery pairs PASS (nonempty-cache cut and live FLUSH EIO for WAL/EXTRA and DELETE/EXTRA, one torn-sector DELETE/EXTRA), nine device controls PASS. Dirty entries discarded 112,72,216,160,176 sectors respectively; 256 bytes of one sector deliberately persisted in torn case. All original values and coherent Unknown recovered; no success reported during live EIO. Deterministic first nonempty FLUSH after pre-COMMIT handshake only; no arbitrary reordered writes, randomized campaign or physical qualification.

## Update: SR-008D (02.12.2026)

[Subset persistence and client journal](experiments/SR-008D.md): 3 VM trials PASS, 1 inconclusive fixture attempt, 15 unit controls PASS. WAL/EXTRA selected 8 of 17 distinguishably changed sectors, persisted out of offset order, then lost remaining volatile data; old state and Unknown recovered. DELETE/EXTRA actual client journal recovered after losing responses and after server ACK before local confirmation. Journal cuts had zero dirty sectors. No randomized wall-clock cut, full reorder campaign or independent client disk fault qualification. Retain all evidence; no profile selection.
