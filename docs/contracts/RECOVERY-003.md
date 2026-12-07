# RECOVERY-003 — durable exclusive recovery reservation

2026-12-07. Research continuation of RECOVERY-002, using the unchanged
schema14 broker and a separate witness registry on the second VDS.
No production service, mandatory kernel boot gate or live distributed lease.

## Contract

The witness holds a durable generation counter, optional active exact
acquire request, and latest exact finish request. A canonical bounded
signed request contains operation, store identity, positive generation,
current manifest digest, 32-byte random nonce and next-manifest digest
(zero for acquire). ML-DSA-65, separate request and response signature
domains. The checkpoint publisher key also signs coordinator requests
in this lab; separate from newly generated witness response key.
No public endpoint. Gateway administrative commands transport signed
messages. Private root-owned witness state and key, mode 0600; key
remains on sedrapanel-dev. Earlier RECOVERY-002 registry retained
unchanged and is NOT part of the new exclusivity boundary.

Acquire checks current head and expected generation = previous+1,
with no active reservation. Exact repeat of an active request is
idempotent; another request at same or later generation denies.
SQLite BEGIN IMMEDIATE serializes decisions; triggers prevent head
insert/update/delete while active, including prior advance method.
A reservation does not expire, even on process crash or loss of
response. No automatic release or forced takeover. A lost acquisition
response can therefore prevent progress until trusted reconciliation.

Finish is signed, bound to active generation, nonce and previous
manifest. Requires a valid signed next checkpoint, exact previous
digest, serial+1 and nondecreasing observed subject epochs. In one
transaction clears active, records finish and advances head. Exact
latest finish retry idempotent while inactive; old acquire cannot
reacquire. The witness relies on the coordinator's attestation that
the prior instance was stopped and final state captured. It does not
inspect remote process state or backup bytes itself.

The tested local coordinator checks staged schema14 backup and
publisher signature, generates fresh nonce and exclusive staging dir,
verifies signed exact acquire response, rehashes staging and checks
pinned broker binary, starts actual private broker, observes READY.
It terminates and reaps only its own child, then signs next checkpoint
after explicit stop request and validates backup. No finish packet
on timeout or unexpected child exit; the reservation stays held.
No actual client mutation workload was submitted during this run.
The coordinator is trusted and not a production supervisor.

## Evidence (two VDS instances)

New separate witness on sedrapanel-dev, private OpenSSL 3.5.10
runtime copied within that host. System OpenSSL remains 3.0.13.
New response public key SHA-256
783a5c0024aa856282fc0a46a207d8c64d5594de81a13ae94fb409cbfcb29db2.
Publisher public key same disposable RECOVERY-002 test key.
Two initial signed checkpoints accepted, head serial 2.

Actual lifecycle job job_01M98M01P700BNFY922HVMN0CQ:
ACQUIRE_REQUEST, BROKER_READY, BROKER_STOPPED, FINISH_REQUEST,
success exit. Acquire job job_01M98M0BP8005R8331090JGTDZ.
While broker socket existed, two different signed competitors
(generation 1 and 2) denied, signed responses verified on primary:
job_01M98M133Q004FHQ8A94D8EZPN and job_01M98M1MFW008RT5R9K02ZWEE7.
Valid signed successor checkpoint advance blocked by SQLite trigger
(job job_01M98M26R200NZ73T0RKVZB7P9, expected failure).
After child stopped/reaped, signed finish accepted and response
verified, job job_01M98M2J8J0071QD1MRNNA0ZDR. Head now 3.
Exact finish retry allowed, job job_01M98M4ZS8002P7V07E7R2TY56.
Replay of original acquire after finish denied, job
job_01M98M5JMH0086474GW48Z8DMW.

Actual witness process fault job job_01M98M6Z4Z004Y6FS12XCJ77G5:
forked witness receives valid generation2 acquire request.
SIGKILL before COMMIT => generation1, no active reservation;
SIGKILL after COMMIT before response => generation2, active exact
request retained. Both reopen with head3 and integrity_check ok.
Competing generation3 request denied after restart, signed reply
verified, job job_01M98M7ASE00QWCRAJGD92Z4F9.
No actual broker launched for orphan reservation. Final lab state:
head3, generation2, active, integrity ok, no lifecycle socket.
Intentionally retained as evidence, not a production lock. Actual
fault experiment is host process SIGKILL, not VM/power/network fault.
Reproduction: research/recovery/test_reservation_fault.py reproduces
the executed fault logic on a disposable registry in the named
starting state. Syntax checked after capturing script.

## Limits

This serializes distinct reservations and checkpoint changes on ONE
trusted witness. It is not proof of single execution under malicious
coordinator: exact active acquire can be retransmitted; its grant
must not be reused to start a second child. The trusted owner may
still bypass the wrapper or use another witness/raw broker CLI.
No durable local one-use grant consumption, process fencing on
coordinator SIGKILL, independent proof that old kernel stopped,
cross-host live workload, per-operation check, availability or safe
takeover protocol. A live kernel need not contact witness continuously;
the durable reservation prevents new distinct grants, not ongoing
execution or rollback of live data. No automatic timeout releases.
No guarantee against joint rollback of both hosts or witness compromise,
independence of underlying provider/control plane not established.
Separate package/receipt/client journal/external-effect checkpoint
barrier, migration, key rotation/recovery and VM qualification remain
OPEN. No OWASP ASVS compliance certification claimed.
No production services, public ports, system libraries or CI changed.

CONDITIONAL GO for these exact two-host lifecycle and process-fault
controls. G11/G17 OPEN. Next: trusted supervised lifecycle with durable
launch consumption and quarantine/reconciliation of orphan reservation;
qualify final checkpoint under a real mutation workload before considering
a production service or takeover protocol.
