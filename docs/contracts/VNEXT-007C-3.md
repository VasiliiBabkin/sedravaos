# VNEXT-007C-3 — signed application package and local installation registry

2026-12-06. Research candidate, local parent b9ee8cb6ac7682898e0b3e93ee97719a82f45574.
Unchanged VNX6 and pure interpreter, extends ADR-0007.
Not a public package format, production installer or system update mechanism.

## Package and trust

Canonical UTF-8 JSON, maximum 1 MiB, source maximum 400000 UTF-8 bytes.
Exact fields: format 1, target sedrava-pure-vnx6, algorithm ML-DSA-65,
application name, positive monotonic integer release, pinned public key
SHA-256 identifier, source and its SHA-256, requested named actions,
logical named state fields and write flags, document mode and constants.
Detached ML-DSA-65 signature, 3309 bytes, over SEDRA-APP-PACKAGE-V1
domain prefix including zero byte followed by exact canonical JSON.
Duplicate keys, unexpected fields, wrong target/algorithm, noncanonical
encoding, invalid types, out-of-bounds inputs and wrong source digest
reject. No archive extraction, file installation paths or executable hooks.

Use existing OpenSSL 3.5.10 in /opt/sedra-pqc/runtime/openssl-3.5.10,
explicit private library/module environment, default provider, bounded
verification subprocess. Trust policy supplies the pinned ML-DSA-65
public key (DER SPKI, exact algorithm header and length), not the package.
No signer-selected trust key, algorithm fallback or own cryptographic
primitive. Signing keys created only by disposable test harness, never
passed to guest. No claim of module certification, certificate PKI or
complete resistance to quantum attack.

The trusted local installer policy independently permits app identity,
actions, logical field mapping to object IDs, maximum write rights,
document mode and constants. Signed package requests only names and
rights, not physical object identifiers. Even a valid signature cannot
expand these local permissions. Existing broker remains final authority
for live access and raw-write rules. Public key authentication does not
grant capabilities. Policy minimum version and enabled flag are checked
at install and load. Trust-policy creation, durable rotation/revocation
and independent identity provisioning are not implemented.

## Registry and execution

Local owner-private SQLite registry, DELETE/EXTRA verified, fsync parent
directory, schema 1. Atomic row contains version, exact signed payload
and signature. BEGIN IMMEDIATE serializes comparisons and installation.
Older versions rejected; same version exact payload idempotent (valid
fresh signature checked), different payload at same version rejected.
Reverify stored signature, policy and recorded version at each active
load. Active context holds local registry write reservation across
invocation; no cached old package execution through this wrapper.
This is a local single-registry property, not distributed fencing.

invoke_installed constructs the 007C-2 Adapter only from the verified
source and installer-resolved manifest, preserving journal and live
broker checks. Recovery in integration harness opens active verified
package and uses existing Adapter. No arbitrary package-supplied Python
or root code. The fixture root orchestrates synthetic UIDs as before.
No new network/production service, upstream modifications or keys.

Important limits: the registry's version floor survives ordinary process
restart but not arbitrary rollback of the registry database itself.
An intact older registry is accepted if no independent trusted minimum
is supplied; test demonstrates this limitation, then shows configured
minimum 3 rejecting old version 1. This is not a trusted external
monotonic storage implementation. Backup fencing remains G11 OPEN.
No automatic upgrade of live journals/streams, old-version draining,
atomic registry+broker migration, key rollover, expiry, revocation
distribution, signer isolation or persistent installed-policy store.
The SDK journal is bound to the resolved manifest, not release number.
Do not promote package installation to general system updates.

## Evidence

Final control job job_01M96BTP3N002H4P4Z630K3N6T succeeded, 4 groups:
- Real ML-DSA-65 signature verification, altered source, truncated/changed
  signature, different signing and pinned verification keys rejected.
- Validly signed forbidden requests rejected: target, algorithm, app,
  boolean/zero version, wrong source digest, extra actions, rights
  expansion, unknown/duplicate fields, duplicate JSON key, noncanonical
  encoding; disabled policy rejects.
- Version 1 then 2, same exact payload idempotence, stale version
  rejection, different same-version release rejection, reopen floor.
- Actual SIGKILL before registry transaction commit of version 3,
  recovery at version 2; explicit reinstall 3 and reopen, integrity_check,
  changed stored payload rejected by verification.
Separate limitation control: intact older registry accepted without
external minimum; configured floor 3 rejects version 1. Not counted as
a security PASS for rollback resistance.

Integration job job_01M96BV3G80095EH8K5Y6M8MG9 succeeded, one group.
Actual signed application, separate unprivileged pure interpreter,
VNX6 store with initial 100 and read-only input 5: two invocations
save 105 then 110, each with inquiry and durable ACK. Validly signed
attempt to acquire write access to input rejected; installed version
and broker head unchanged, input remains 5. SQLite integrity and
foreign-key checks pass. No process fault in this integration group.
No VM/block fault test of registry or VNX6 in this installment.

Reproduce test_signed_package.py with research/guest and research/vnext
on PYTHONPATH. test_mediated_signed.py uses same disposable fixture
dependencies and exact binaries as 007C-2, plus signed_package.py and
test_signed_package.py. Synthetic keys only, no production changes.
GitHub Actions not invoked.

CONDITIONAL GO for the named package and local registry controls.
G17: conditional application artifact signature verification and ordinary
local monotonic installation; full update/rollback protection OPEN.
Public ABI, independently authenticated subjects, production installer,
full isolation and VNX6 VM qualification remain OPEN.
