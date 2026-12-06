# ADR-0007 — post-quantum-ready cryptographic profile

2026-12-06. Owner directs use of PQC from the start. Extends ADR-0005/0006;
Constitution unchanged. Target policy, not a completed security certification.

Use maintained external implementations, not new cryptographic primitives.
Inventory cryptographic use, algorithm/version identifiers, key purpose,
trust anchor, expiry, rotation/revocation, migration and compatibility.
Separate key establishment, identity, authorization, at-rest confidentiality,
integrity hashes and update signing. A key or signature is not a capability
grant; retain live policy checks, subject binding, replay and receipt rules.

Server target: TLS 1.3 hybrid X25519MLKEM768 (RFC 10024). Restricted profile
requires hybrid negotiation and fails closed on classical-only offers.
Any future compatibility profile requires explicit policy and separate test
and disclosure; no silent downgrade. Hybrid agreement does not by itself
supply post-quantum authentication. Certificate trust, hostname verification,
identity and PQ signature interoperability remain separate gates.
ML-KEM (FIPS 203) for key establishment, ML-DSA (FIPS 204) for update/application
signatures (candidate ML-DSA-65), SLH-DSA (FIPS 205) as alternate trust profile
to qualify, not automatic fallback. AES-256-GCM and ChaCha20-Poly1305 are
candidate symmetric AEADs; validate nonces, key lifecycle and protocol use.
Do not replace receipt SHA-256 blindly; receipt digests bind exact bytes,
not a digital signature or encryption. Algorithm changes require versioning,
domain separation, migration and compatible historical verification.
No cryptographic approval claim for a particular jurisdiction or module.

Keep signing keys distinct from server/session keys. Signed canonical manifest
binds artifact digest, target, version and algorithm identifiers; verify
against authenticated trust policy and monotonic update floor. Plan offline
root, key rollover, revocation, compromise recovery and rollback fencing.
Test malformed signatures, substituted keys, algorithm confusion, downgrade,
wrong host, replay/rollback, handshake resource limits and failure recovery.
Protect backup and historical data by separate encryption/key management
policy; do not claim cryptographic deletion of all copies.

Local OpenSSL 3.5.10 default-provider smoke evidence:
ML-KEM-768 encapsulation/decapsulation, ML-DSA-65 and SLH-DSA-SHA2-128s
signature positive and altered-message negative checks; loopback TLS1.3
X25519MLKEM768 and TLS_AES_256_GCM_SHA384 with verified classical ECDSA
certificate, classical-only X25519 rejected. No production service or key
changed. This is primitive/protocol compatibility, not integrated SedravaOS
PQC authentication, FIPS module validation or full quantum-resistance proof.

Normative sources:
https://csrc.nist.gov/pubs/fips/203/final
https://csrc.nist.gov/pubs/fips/204/final
https://csrc.nist.gov/pubs/fips/205/final
https://datatracker.ietf.org/doc/html/rfc10024

VNEXT-008 identity and key lifecycle; VNEXT-009 strict hybrid network,
authorization and downgrade tests; SERVER-003 signed updates and recovery.
No public exposure until relevant gates pass.
