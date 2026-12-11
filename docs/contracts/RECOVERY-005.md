# RECOVERY-005 — durable finalization and integrated remote launch

2026-12-11. Research continuation of RECOVERY-004, unchanged schema14
VNX6 broker. New lifecycle ledger and private two-host campaign.
No production deployment, automatic orphan release or mandatory OS gate.

## Contract

Fresh LifecycleLedger extends the existing owner-private DELETE/EXTRA
consumption ledger with a per-store lifecycle row. No migration from
the older ledger is implemented. In the same consume transaction it
records exact acquisition request, generation, checkpoint serial and
publisher/witness verification keys. First generation must be 1;
subsequent generations require the immediately preceding generation
to be confirmed, with matching keys and successor manifest digest.
The previous signed packet and confirmation are revalidated before
admitting the next generation. Only latest lifecycle retained; this
is not an append-only audit history.

After a trusted supervisor has stopped and reaped its broker, makes
a consistent backup, signs a new checkpoint, and forms the finish
packet, prepare verifies the exact signed request against recorded
acquisition and successor serial/predecessor. Verifies signed manifest
and actual staged backup bytes and schema. Stores exact packet before
any send. A differently encoded or signed packet is not substituted.
Pending retrieval verifies the stored packet and current backup.
Confirm verifies witness signature, exact finish request, allow
decision, generation and resulting checkpoint digest; records signed
ack transactionally. No automatic retry or rollback. Pending retrieval
refuses confirmed generation; repeated valid confirmation is
idempotent. Local state transitions consumed -> pending -> confirmed.
A lost witness response does not imply failure or permit a new launch.
The trusted caller still establishes broker shutdown; prepare does
not independently attest it.

## Local evidence

Actual job job_01M9JZ0EMZ009P0HTXQ4XHGZWZ succeeded: ten groups,
seven previous supervisor/workload controls plus three finalization
groups. Real ML-DSA-65 signatures, pinned schema14 and Linux child guard,
separate synthetic broker/client UIDs, private disposable witness.
- Concurrent consume, after-consume process loss, missing ledger,
  altered guard, unsafe stage, parent death, revoked old generation:
  previous named controls pass.
- Actual raw/action/document workload yields objects 7,23,105,
  three receipts, one action event, two segments. Restored broker
  exact inquiry/replay and UTF-8 readback pass with no repeat effect.
- SIGKILL before and after local prepare COMMIT. Before: consumed,
  after: exact packet pending. Different valid signature of same
  finish packet and altered backup refused.
- Witness commits finish, response discarded; reopened journal returns
  exact packet, repeat witness operation returns same decision and
  unchanged serial2. Fresh signature on same response accepted.
- Validly signed response with wrong head refused. SIGKILL before
  local ack COMMIT leaves pending; after COMMIT leaves confirmed.
  Confirmed request cannot become pending; repeat confirm succeeds.
- Actual restored generation2 runs; supervisor SIGKILL terminates
  exact adopted child, local consumed generation retained, next
  competing witness generation denied.

## Two-host evidence (partial)

Fresh synthetic store and new witness key on separate VDS, previously
retained RECOVERY-003 orphan registry unchanged. Publisher and
response signer keys independently generated and retained on their
own hosts. Gateway relays signed public envelopes, no public listener.
Primary prepare job job_01M9JZ3Y59003TS4ZD81GRVANC. Initial checkpoint
serial1 accepted by new witness on sedrapanel-dev. Signed remote
acquire accepted; actual primary guarded workload/stop/backup/prepare
job job_01M9JZ5S6F00H3X1G0JN92HGVR succeeded. Values 7,23,105,
three receipts, one event, two segments. First remote finish
job job_01M9JZ84PJ00WAXS0MQW4BVCW7 succeeded; its response was
deliberately not delivered to the primary. Subsequent relay was
blocked by tool safety control; not retried through another route.
Read-only verification: remote head2, generation1 inactive, integrity
ok; local ledger generation1 packet present, ack absent, integrity
ok; primary broker socket absent. This is intentionally incomplete
remote confirmation, NOT a completed remote retry or restored remote
second-generation workload. Local ten-group evidence stands separately.
Retain pending lab state for explicit future reconciliation. No
forced release or reexecution. No real user database involved.

## Limits

Local ledger can itself be rolled back, so not an independent monotonic
anchor. Trusted provisioning, paths, coordinator and signer remain in
TCB. No proof of prior process death to witness, continuous fencing,
arbitrary concurrent admin operations, full multi-plane checkpoints,
or VM/network power-loss qualification. No end-to-end remote second
generation result for this campaign. No OWASP ASVS certification.
No production services, system packages or CI changed.

CONDITIONAL GO for named local groups and actual first remote lifecycle
through witness commit. G11/G17 OPEN. Next complete explicitly permitted
remote confirmation, independently fenced local consumption, and
controlled orphan reconciliation before server-image promotion.
