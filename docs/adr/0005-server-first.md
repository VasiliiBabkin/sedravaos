# ADR-0005 — Server-first practical profile

Status: accepted by project owner, 2026-12-04. Constitution P01–P13 and ADR-0001–0004 remain binding.

## Decision

SedravaOS Server is the first practical target profile of the common SedravaOS architecture. SedravaOS Desktop remains a planned profile of the same object, authority, transaction, receipt, execution and effect contracts; no separate fork of core semantics. The aim is still the Living Space, not simply another database or HTTP framework.

First deliverable: a minimal bootable Linux-based VM image containing the qualified common broker, isolated application runtime, subject-aware gateway and controlled network boundary. A VM guest is not a hypervisor. No bare-metal or independent-kernel claim. Standalone kernel work remains conditional on R6 comparative evidence, not required for the initial server demonstration. Linux kernel and its drivers remain dependencies at this stage.

## Gates

- VNEXT-007: typed guest contract, deterministic pure Sedrava execution boundary, manifest and SDK; test resource and effect isolation.
- VNEXT-008: independently authenticated users, applications and service subjects, scoped sessions, issuance/revocation, separation across subjects and bounded identity lifecycle. Linux UID remains a host isolation mechanism, not the sole product identity.
- VNEXT-009: mediated network and external effects, fail-closed authorization, bounded inputs, durable intent and unknown-outcome reconciliation. No exactly-once claim for arbitrary external services.
- VNEXT-010: incremental branch-capable history, retention/compaction, scheduling, persistent connections and group-commit research with unchanged transaction/authority/receipt semantics; compare to strong conventional Linux+SQLite baseline.
- SERVER-001: minimal bootable Linux VM image, isolated local services, controlled HTTP API; initially private laboratory only. Use qualified current protocol, not a mandatory rollback to SDR1.
- SERVER-002: concurrent and hostile workload, bounded queues, subject quotas, fairness, slow/malformed clients, latency percentiles, sustainable throughput, recovery under pressure, explicit failure criteria.
- SERVER-003: authenticated administration, signed updates, backup/restore across all state planes, migration and cutover fencing, audit retention, repeated VM/block fault campaigns on the selected build, operational runbook.
- SERVER-004: first real server application in a restricted deployment after security and recovery review. Sedrava preferred optional guest; SedravaSQL evaluated independently, no automatic engine selection.

VNEXT gates and SERVER gates are qualification conditions, not dates or guaranteed performance. Existing SR-008 evidence covers pinned VNX2; VNX5/schema 11 is a research candidate with process tests, no full migration or power qualification. Common receipt protocol is not arbitrary cross-kind atomic batching. External effect guarantees depend on cooperating recipients. Public exposure and real data remain gated; failed mandatory invariants block promotion. No production service or runtime changes authorized by this decision.
