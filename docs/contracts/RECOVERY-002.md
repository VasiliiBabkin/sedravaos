# RECOVERY-002 — separate-host witness and one-shot restore launch gate

2026-12-07. Research continuation of RECOVERY-001 and ADR-0007.
Not a production restore service, continuously fenced kernel, or
general rollback guarantee.

## Deployment boundary

Two actual VDS instances: popizdim-ru (synthetic schema14 store, checkpoint
publisher, restore launcher) and sedrapanel-dev (witness registry and
independent response-signing key). No production store copied, no new
listening port, SSH/Gateway administrative jobs only. The separate
machines are a demonstrated logical separation; independence of provider
snapshots, administrator, control plane, physical hardware and disaster
domain is not established.

Transferred only the existing private OpenSSL 3.5.10 runtime archive
(bin/openssl, libssl, libcrypto, legacy provider), SHA-256
a26f146e5f321111f9cb24a922faed9c3325ae490b9957dba662371e54a5f08b,
3243102 bytes, via checked Gateway artifact install. Hash verified on
destination. No system libraries/packages replaced. System OpenSSL
3.0.13 verified with isolated-library variables unset on second VDS.
Private runtime used with explicit command-local library/module paths.
Witness owner-private SQLite file and ML-DSA-65 private key mode 0600,
root owned. Keys generated independently on their respective machines;
only public keys and synthetic signed manifests/replies transferred.
Distinct checkpoint-publisher and witness-signing roles. Public key pins:
publisher SHA-256 75cb4c6e182fa1d1deff63c2dbe90905a8834cfb46f575341b30c287c13a7cd6;
witness SHA-256 504e1686aeec2dfb7955460d10bb5341a233ef68777cc0dfbe112cbf40207609.
Both keys disposable research keys, not production trust anchors.

## Protocol

Reuse RECOVERY-001 signed checkpoint witness with explicit creation,
monotonic serial, previous manifest digest and nondecreasing observed
subject epochs. No database restoration or automatic checkpoint blessing.
Private administrative RPC init/advance/answer over Gateway commands,
bounded canonical JSON, no public API. The primary constructs an
in-memory launch object after checking pinned publisher signature,
exact staged bytes, schema/integrity and manifest epoch rows. Fresh
random 32-byte nonce, store ID, checkpoint serial, manifest digest and
backup hash bound in request. Witness reads current signed head under
SQLite write reservation, signs canonical request plus allow/deny and
current serial/digest using domain SEDRA-RECOVERY-START-V1 with NUL.
Response key distinct from publisher; no fallback. Launcher verifies
signature and exact request/head/decision, consumes launch object on
attempt, checks 90-second monotonic deadline before and after verification,
rechecks backup bytes before launch. No response by deadline denies.
Pinned schema14 broker binary SHA-256
82f57692d2a258cefdca2ce9a32b210766fb305a56a09a3d773836a45f0d3656.
Starts only the tested private broker process, waits for READY then
terminates that process; no public socket or actual client transaction
claimed. One launch per fresh staging directory.

Trusted coordinator must control the immutable offline staging, pinned
keys, interpreter/runtime and executable, and serialize checkpoint
advances with recovery launch. No adversarial TOCTOU guarantee or lease
preventing another advance after witness signs. The signed answer is a
point-in-time assertion, not a continuous fencing token. Raw broker CLI
still usable by trusted owner; this is mandatory within the test wrapper
only, not a compulsory OS-wide boot gate. No automated network service,
authenticated inter-server transport beyond administrative Gateway
channels, live mutation synchronization, cross-plane backup barrier,
key recovery/rotation, consensus or distributed transaction. No availability
guarantee on witness loss. Same-epoch older data approved by trusted
signer remains possible; uncheckpointed changes are not protected.
Joint rollback of witness and main remains outside the demonstrated
threat model. G11 OPEN.

## Actual evidence

Second VDS initialized witness and advanced old serial1 then disabled
epoch2 checkpoint serial2. Replay serial1 rejected. Jobs
job_01M98K10AP00B4P881MYEHMVPS, job_01M98K1CQQ001DPWJX2M2MA8HN,
job_01M98K1RW6007XWADN6ABHBY7C. Fresh witness process per command.
Final head 2, SQLite integrity_check ok.

Five launch scenarios, expected denials have nonzero exit:
- old1: job_01M98K2ZGD008VPPBKF3X5QBA5, signed deny, no broker READY.
- new1: job_01M98K3NFC00R379JS3ZB4NHWK, signed allow, BROKER_READY,
  process terminated by probe.
- replay1: job_01M98K4A1300ZMM4KQ00WJ19RF, actual old allow reused in
  new launch object, different nonce, denied.
- tamper1: job_01M98K6SQQ00Z6BDVPPYKXBWVD, actual fresh signed allow,
  staged file altered before response delivery, denied on rehash.
- timeout1: job_01M98K66A700F2N9E7FAQRE90R, no response delivered,
  deadline expired, denied.
All expected results observed; no remaining lab sockets. Actual response
signatures and decisions rechecked, deterministic expired/single-use
object control PASS, job job_01M98K9J0K0093K8NJ4AYFG3C0. No production
state touched. Initial two shell preparation attempts had quoting error,
partial disposable dirs only; corrected using Python, new backup
preparation script also independently exercised successfully.

Source: research/recovery/{remote_witness,restore_launcher,prepare_remote_lab,
test_remote_responses}.py plus existing checkpoint.py and pqc_proof.py.
On trusted private second VDS use remote_witness.py ROOT init/advance/answer
with private runtime, separately generated witness key, pinned publisher
public key and store ID. On primary use prepare_remote_lab.py in fresh
owner-private dir with pinned binary; pin witness public key; run
restore_launcher.py with synthetic old/new and unique case. Relay only
challenge and signed envelope using trusted administrative channels.
Not a deployment recipe for an internet-facing service.

CONDITIONAL GO for these exact two-host controls. G11/G17 not closed.
Next enforce actual startup lifecycle, explicit witness fencing protocol
for concurrent checkpoint and launch, independent recovery of witness
trust anchor and coordinated all-plane backups, VM/fault/network tests.
No CI or production services changed. Full experimental source remains
local.
