# SedravaOS

Research project for a data-centric operating environment and, conditionally, a standalone operating system.

**Status (2026-12-04): experimental Linux-hosted core, VNEXT-006/VNX5; common receipts for ordinary objects, fixed domain actions and L-DOC, with 44 tests/groups in the latest recorded campaign. Full experimental source publication remains incomplete. No bootable product, security proof or qualified server performance.**

## Project constitution

[CONSTITUTION.md](CONSTITUTION.md) is the governing project document. Its principles P01–P13 apply to every design, implementation and release. See also [security architecture](docs/SECURITY-ARCHITECTURE.md).

## Current development direction

After independent architecture review, the project is stabilizing a single vNext research line. v5/main is the behavioral reference; v6 and storage experiments are starting evidence, not a released core. New public ABI and GUI expansion are paused until the contracts are validated. See [vNext roadmap and ADRs](docs/VNEXT-ROADMAP.md).

**First practical target: SedravaOS Server.** Owner-approved [ADR-0005](docs/adr/0005-server-first.md) establishes a minimal Linux-based server VM as the first target profile, with Desktop retained on the same core. Standalone kernel work remains conditional on R6. No production deployment is authorized.

## Architecture declaration

- Data first; programs second.
- Durable state, disposable computation.
- Explicit, attenuable capabilities; no ambient authority in the guest model.
- Atomic changes and inspectable history.
- Restoring data must never restore revoked authority.
- External effects are governed separately from historical state.
- Persistence does not mean indefinite retention or physical indestructibility.
- Complexity must earn its place through evidence.
- No claimed advantage without reproducible tests.

The proposed primitive is a versioned graph of typed objects; computations perform capability-limited transactions. External effects are explicitly mediated. Object identity is not authority.

## Research program

R0: specification, related work, threat model and falsification criteria. R1: durable object store. R2: capabilities. R3: time and transactions. R4: isolated execution and external effects. R5: demonstrator. R6: comparison and decision gate. R7+: standalone OS only if warranted.

See [research specification](docs/R0.md) for hypotheses and gates. The first host will be Linux, with Rust and a conventional transactional storage engine; the project does not depend on Sedrava or SedravaSQL.

## Living book and engineering

- [SedravaOS — Архитектура цифрового доверия](book/README.md) (Russian manuscript).
- [Portability and Sedrava integration roadmap](docs/PORTABILITY-AND-SEDRAVA.md).
- [R1-001: durable storage experiment](docs/experiments/R1-001.md), including exact reproduction and limitations.

- [R2-001: transactional authority experiment](docs/experiments/R2-001.md), 27 test groups in the trusted host scope.

- [R2-002: stress audit](docs/experiments/R2-002.md) and [R2-003: hardening](docs/experiments/R2-003.md).
- [R1-002: embedded storage and confirmed-commit recovery](docs/experiments/R1-002.md).
- [Public laboratory](https://os.virtreal.ru/) and [publication sources](website/README.md).

- [R4-001: Linux local authority broker](docs/experiments/R4-001.md) and [development status](docs/STATUS.md).

- [R4-002: bounded Linux guest execution](docs/experiments/R4-002.md).

- [R4-003: durable object-write receipts](docs/experiments/R4-003.md).

- [R4-004: typed guest ABI](docs/experiments/R4-004.md) and [SDR1 wire specification](docs/GUEST-ABI.md).

- [R4-005: real Sedrava runtime integration](docs/experiments/R4-005.md) and [adapter sources](integration/sedrava/README.md).

- [R4-006: mediated synthetic external effects](docs/experiments/R4-006.md).

- [R4-007: conservative object confidentiality and mediated copy](docs/experiments/R4-007.md).

- [R4-008: schema compatibility gate and label model](docs/experiments/R4-008.md).

- [R4-009: metadata observer and concurrent flow boundaries](docs/experiments/R4-009.md).

- [R4-010: permanent internal-copy provenance](docs/experiments/R4-010.md).

- [R4-011: durable client recovery and real Sedrava program](docs/experiments/R4-011.md), [execution transcript and reproduction](docs/experiments/R4-011-DEMO.ru.md).

- [R4-012: in-process SHA-256 and broker performance](docs/experiments/R4-012.md).

- [R5-001: real two-application workspace](docs/experiments/R5-001.md), [local interactive reproduction](integration/workspace/README.md).

- [R5-002: local graphical workspace](docs/experiments/R5-002.md).

- [R5-003: real Chromium verification and screenshots](docs/experiments/R5-003.md).

- [R5-004: native two-object transaction](docs/experiments/R5-004.md).

- [R5-005: typed bindings and native note](docs/experiments/R5-005.md).

- [Storage Research](docs/STORAGE-RESEARCH.md): first measured comparison of storage layouts, [SR-001–003](docs/experiments/SR-001-003.md).
- [LDOC-OS-001 transport preflight](docs/experiments/LDOC-OS-001-PREFLIGHT.md): native document bytes through actual v5 ABI; full DocumentStore integration pending.

- [SR-003B: branch-capable history comparison](docs/experiments/SR-003B.md).
- [LDOC-OS-001A: isolated native DocumentStore candidate](docs/experiments/LDOC-OS-001A.md), separate experimental branch; no production replacement.

- [LDOC-OS-001B: native document broker v6 candidate](docs/experiments/LDOC-OS-001B.md), fresh schema only, no migration.
- [SR-004A: retention and compaction](docs/experiments/SR-004A.md), isolated research.

- [SR-005A: bounded receipt detail](docs/experiments/SR-005A.md), isolated research.
- [LDOC-OS-001C: offline copy migration and real broker crash tests](docs/experiments/LDOC-OS-001C.md), no service cutover.

- [SR-006A: actual v5 broker profiling](docs/experiments/SR-006A.md).
- [SR-007A: isolated group commit](docs/experiments/SR-007A.md), no production profile or API change.

## Non-goals

No claims of universal ransomware prevention, exactly-once arbitrary external effects, elimination of backups, or novelty solely from combining known concepts. No production deployment before independent review and empirical validation.

Project naming and architecture are provisional. A license has not yet been selected; public visibility alone does not grant an open-source license.
