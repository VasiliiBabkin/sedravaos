# VNEXT-007C-2 — mediated Sedrava execution and VNX6 persistence

2026-12-06. Research-only continuation of 007C-1, local parent
d394ec2e82f78c8e3c7c67be30afcdddfab6f8ac. Unchanged VNX6/schema 12
broker and pure worker. No public ABI, deployable SDK or production service.

## Contract

A trusted installer supplies a local immutable manifest: source SHA-256,
allowed action names, mapping of state field names to object/namespace IDs,
write flags, document mode and explicit constant values. Source must match
hash. Mapping rejects duplicate names and object IDs, bounded 1..16
fields. One operation kind per action: homogeneous int32 raw state or
one L-DOC document and constant inputs. Not cross-kind batching. The
manifest hash is a local equality check, not an authenticated signature
or capability. Broker independently checks live rights and raw-write policy.
The SDK journal is bound to the exact installed manifest digest in a
separate sdk_manifest table, in addition to the V6 store/stream binding.
Only pristine unbound journals can be adopted; no migration guarantee.

Trusted adapter acquires a single broker snapshot covering every mapped
state field (including read-only inputs), or one document snapshot.
Validates bounded wire types, content hash and UTF-8. Builds a full-state
transport snapshot from the real pure worker template, overwrites mapped
fields with broker values; constant inputs are fixed by installer.
No arbitrary caller state or separate reads enter this action. Worker
receives only source, named action and typed state snapshot; no broker
handle, object ID mapping, credential, journal, socket or cryptographic
key. Output checked for exact state fields, schema/signature consistency,
types, constants, and read-only mutation. Rejected state must be unchanged.
No publication on rejection or invalid output; release unused snapshot.

For raw writes, include all writable fields in exact V6 prepared body,
even unchanged; broker checks all declared snapshot dependencies and
live read/write grants at commit. Read-only dependency changes conflict.
For document edits, UTF8 scalar-aligned chunks <=65536 bytes, <=31 parts;
broker allocates internal IDs and checks snapshot/version. No arbitrary
business-rule trust in guest result: raw path applies only to admitted
unconstrained objects. A compromised worker could propose valid but
incorrect values. This is not a proof of arbitrary computation provenance
or trusted domain action semantics.

Durable V6 client journal before submit; one outstanding operation in
this adapter. Uncertain reply or denial leaves pending, inquiry on
recovery only, explicit cancellation, ACK only durable contiguous terminal
prefix. No automatic recomputation/resend, no auto cancellation. Release
of prepared uncertain snapshot not guaranteed before expiry. Source and
manifest identity are not included in broker's raw/doc digest; the exact
operation bytes are. No signed application loader or multi-client SDK.

## Actual laboratory

Root-only trusted fixture orchestrates synthetic broker owner UID 61077,
socket client UID 61078, pure worker UID 61079, all unused and with no
supplementary groups. Worker has sanitized environment, controlled stdio,
closed inherited descriptors, 256 MiB address space, 5/6s CPU, 17 MiB
file limit, 15s timeout and previous seccomp filter. Root orchestration
is a test harness, not a proposed privileged application service.
No changes to production, network endpoints or upstream interpreter.
PQC keys and networking remain outside the worker (ADR-0007).

Final job job_01M96A4T3X00XKDDPDXK5NH0PZ succeeded, 6 groups PASS:
1. actual scalar transition, source substitution and changed installed
   manifest refused, uninstalled action refused, read-only mutation and
   rejected invariant leave state unchanged, outstanding journal gates next call.
2. read-only input updated concurrently (5 -> 6); stale total remains
   105, durable conflict and ACK.
3. actual SIGKILL of trusted-side adapter after commit response before
   local observe; stop and restart actual broker, value 111 retained,
   journal inquiry finds committed and ACK, head unchanged, bearer absent
   from journal bytes. No VM power-cut or block-fault claim.
4. revoke read capability after snapshot, no write, Unknown retained;
   ACK cannot clear pending, explicit cancellation then ACK.
5. actual isolated document program edits twice, exact readback,
   invariant rejection.
6. another session publishes a large document between snapshot and
   save; durable conflict, fresh explicit invocation then exact
   1104012-byte round trip. All data integrity and FK checks pass.

Run test_mediated.py NORMAL FAULT VNX5 with mediated.py,
client_journal_v6.py, test_broker_002.py and pinned sedrava-pure in
private traversable lab dir, root test harness using unused synthetic
UIDs. Broker fault executable is fixture argument but not used in this
campaign. No GitHub Actions invoked.

CONDITIONAL GO for these exact process tests. G07 full isolation and
production SDK OPEN; program/manifest signing and authenticated
subjects, independent deployment launcher and aggregate resource
limits, hostile output/recovery review, VNX6 VM qualification and
remaining SR-008E gates required. No promotion to 008 or public ABI.
