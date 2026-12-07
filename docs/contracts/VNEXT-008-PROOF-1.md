# VNEXT-008 preparation — PQC proof of possession control

2026-12-07. Independent local research control under ADR-0007.
Not admission to VNEXT-008, session issuance, production authentication,
or a replacement for broker authority.

A trusted local provisioner maps a subject label to pinned ML-DSA-65
public key (DER SPKI), positive key epoch, artifact SHA-256 and enabled
flag. At most eight registered subjects. Separate purpose domain
SEDRA-SUBJECT-PROOF-V1 (NUL-terminated), service and verifier instance
identities, length-prefixed subject label, epoch, artifact digest, public
key digest and fresh 32-byte random challenge. Distinguish application
publisher keys from subject proof keys; package signatures use a
different domain. No key is accepted from a claimant.

One outstanding challenge per enabled subject, 30 seconds from trusted
monotonic clock. Exact challenge consumed on proof attempt, including
invalid signature. Reject mismatch, expiry, revoked/replaced policy,
wrong key or wrong purpose. Replacement requires strictly increasing
in-memory epoch, invalidates pending challenge. Fresh verifier instance
and challenge generated after restart. Expiry checked at verification
entry, not qualified for verification completing after deadline.
Single-threaded local control; issuer and verifier called only by trusted
test code. No public challenge endpoint, network/channel binding, rate
limit beyond outstanding slots, secure remote transport, durable epoch,
or multithreaded admission. A valid proof is a boolean, never a capability
or a bearer credential. A hostile caller allowed to consume a challenge
could cause denial; no public endpoint is exposed.

Use installed OpenSSL 3.5.10 default provider, bounded verification
subprocess and disposable test keys only. Four groups PASS, actual
job job_01M977VTCH00SXH69FQARXGREX:
1. Valid proof, duplicate outstanding challenge refusal, replay refused.
2. Wrong key, cross-subject and cross-purpose rejection.
3. Expiry, disabled subject, stale epoch and old key rejected;
   replacement key succeeds.
4. New verifier instance and different service reject prior proof.
All tests local, no production configuration/key changes.

Next authenticated launcher, bind proof to actual broker session and
transport, durable trust policy and revocation, key rotation/recovery,
aggregate budgets, replay/relay and crash tests. Current VNX6 subjects
are administrator-provisioned quota groups with synthetic bearer/UID
sessions, not independently authenticated principals. G08 remains OPEN.
PQC primitive use is not proof of secure authentication deployment.
