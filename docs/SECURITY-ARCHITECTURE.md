# Security architecture — proposed R0 extension

Status: requirements, not implemented assurances; no certification or safety-critical deployment approval.

## Mandatory baseline

No vendor telemetry, cloud login, mandatory online activation, remote vendor administration or undocumented outbound connections. Offline installation, operation, recovery and updates must be possible. Optional network features require explicit policy and operator control. Package/update requests may disclose metadata; offline profile avoids those requests. Local diagnostics are not automatically transmitted.

Separate data, current authority, effect ledger and security policy. Default deny. No raw guest networking, filesystem, device, DMA or host process interfaces. Legacy software runs in an explicitly isolated compatibility domain; it cannot silently acquire host authority. Trusted bootstrap/admin powers must be documented and scoped. Security policy and revocation state do not roll back with application objects. Physical snapshot rollback is outside the initial trust model; investigate trusted counters or external anchors.

## Information flow

Object capabilities alone do not prevent exfiltration by an application with both read and send rights. Prototype mandatory labels using a finite lattice of security compartments; join labels for computations reading multiple sources, propagate to derived objects, output, diagnostics and model context. Explicit independently authorized declassification required to cross policy boundaries. Preserve labels across fork, export, restore and migration. Data-dependent control flow and timing channels need separate analysis: no general noninterference claim from explicit-flow tracking. Treat untrusted agents and prompts as guest input; no model is a security authority. Local inference is preferred for sensitive profiles; remote inference is an explicit external effect.

## Assurance and supply chain

Small documented trusted computing base; compare own kernel against seL4-based route before committing to R7. Memory-safe Rust where practical; review unsafe code, FFI and drivers. Pin dependencies; SBOM, review and scan dependencies, fuzz parsers and syscalls, independent security review, signed manifests and reproducible build checks. Secure boot and verified updates where supported; anti-rollback policy for security-critical components distinct from user data rollback. Encryption at rest/in transit, key ownership by operator, no custom cryptographic algorithms, independent backup and restoration testing. Audit locally; no secret handles or sensitive content in ordinary logs. Explicit retention and deletion including backups and historical objects. Isolate resource quotas and availability; fail-safe behavior depends on operational context.

## Profiles and gates

Offline, controlled network, isolated multi-tenant and high-assurance profiles are candidate configurations, not marketed editions. No profile may silently relax the baseline. Industrial systems require safety/hazard analysis, real-time deadlines, availability and isolated control loops; medical devices require device-specific validation; public-sector and critical-infrastructure deployments require jurisdiction-specific evaluation. Do not deploy research code in live safety-critical environments. Security certification is scoped to evaluated versions/configurations, not universal approval.

Reference frameworks for future gap analyses (not compliance claims):
- NIST SSDF SP 800-218: https://csrc.nist.gov/pubs/sp/800/218/final
- seL4 security proofs and assumptions: https://sel4.systems/Verification/proofs ; https://www.sel4.systems/Verification/assumptions.html
- ISA/IEC 62443: https://www.isa.org/standards-and-publications/isa-standards/isa-iec-62443-series-of-standards
- Common Criteria: https://www.commoncriteriaportal.org/
- FDA medical device cybersecurity resources: https://www.fda.gov/medical-devices/medical-device-cybersecurity

## Acceptance experiments

SEC-01 Offline cold install/boot/use/recovery with no network available; no mandatory vendor dependencies.
SEC-02 Instrument egress from clean installation, idle, update, crash and guest workloads; zero unexplained outbound traffic, including DNS and IPv6. Explicit opt-in requests tested separately.
SEC-03 A guest reading protected data and possessing ordinary network capability cannot export protected data to disallowed sink; test derived data, error logs and model context, not just direct writes.
SEC-04 Restore historical branch after revoke, declassification withdrawal or policy tightening; current policy still enforced. Previously transmitted bytes cannot be recalled.
SEC-05 Tampered, unsigned and disallowed downgraded updates rejected; recovery remains possible with authorized images.
SEC-06 Rebuild pinned source independently; compare artifacts, record exceptions; verify signature provenance.
SEC-07 Fault injection, quotas and contention; assess availability, recovery and isolation.
SEC-08 Retention and deletion test for active state, snapshots, logs and backup policy.
SEC-09 Threat model and configuration-specific assurance review before any sector deployment.

All tests initially use synthetic data and isolated environments. Test evidence must identify exact source, settings, host and scope. One counterexample falsifies the corresponding invariant; passing tests alone cannot establish universal security. Side channels, compromised hardware/firmware, privileged host compromise and authorized human disclosure remain explicit risks.
