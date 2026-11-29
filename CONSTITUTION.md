# SedravaOS — Project Constitution

Version 1.0 — 2026-11-29. Normative project direction, not a statement of implemented guarantees.

## Non-negotiable principles

P01 Data first, programs second. Users/operators control their data; applications are replaceable. Typed, versioned objects are the primary abstraction; identity alone confers no authority.
P02 Durable acknowledged state, disposable computation. Atomic transactions, explicit conflict handling, verifiable history, independent backups and recoverable operation.
P03 Default deny. No ambient guest authority. Explicit least-privilege capabilities, bounded delegation, revocation, isolation and quotas.
P04 Time is not authority. Checkout/fork must never resurrect revoked rights or obsolete security policies. External effects are separately mediated and journaled; unknown non-idempotent outcomes are never blindly retried.
P05 No unauthorized disclosure. Track derived data and information flows, including logs, AI context and historical data; independently authorized declassification only. Test covert/implicit flows separately; never promise their absence without evidence.
P06 Sovereignty and autonomy. No vendor telemetry, hidden network traffic, backdoors, vendor remote administration, mandatory accounts, cloud or online activation. Offline install, operation, recovery and update are required. Network features are explicit and controlled by the operator.
P07 Operator-owned keys, standard reviewed cryptography, signed updates, security anti-rollback, reproducible builds, dependency provenance and independent review.
P08 Small auditable trusted computing base; memory safety and isolation. Prefer evidence-backed components over unnecessary reinvention; investigate seL4 versus custom kernel before deciding.
P09 Privacy includes deletion. Retention, erasure, historical versions, backups and audit logs must have explicit policies; persistence is not immortality or indestructibility.
P10 Security is not a premium feature. Same mandatory baseline across editions and sector profiles. Commercial extensions may not bypass controls.
P11 Broad applicability is a design goal, not universal certification. Availability, safety, real-time and jurisdiction-specific assurance must be evaluated per intended use; no experimental deployment in live safety-critical systems.
P12 Evidence over marketing. State assumptions, threats, limitations and failed experiments. No universal security or novelty claim without evidence. Compare against strongest relevant baselines; stop or revise disproven hypotheses.
P13 Describe — obtain. Prefer declarative desired state and explicit effects; complexity must justify itself. Do not compromise correctness or security for convenience or compatibility.

## Governance

This file governs design, implementation, releases and research gates. README, R0 specification and security architecture are subordinate. Every change affecting security or semantics must cite applicable principle IDs in its review/decision record, document assumptions, test evidence, unresolved risks, and rollback/recovery implications. A failure of any mandatory invariant blocks the affected release/gate; a prototype may explore an explicitly marked incomplete implementation, but may not claim that property. No silent exemptions, including for privileged or premium components.

Changes to P01–P13 require an explicit owner decision, documented rationale and impact assessment; do not weaken principles to pass a test. Maintain a history through Git. License choice remains pending explicit owner decision. Research may use the authorized VDS and Forgejo, with synthetic data, isolated workloads, resource limits and no unnecessary production-service changes.

Required references: [R0](docs/R0.md), [security architecture](docs/SECURITY-ARCHITECTURE.md). All security claims are scoped to tested configurations. No certification is claimed.
