# VNEXT-007C-1 — standalone pure Sedrava worker

2026-12-06. Research candidate. Local parent ab1ca90f51b8c3fd7b7471f9ca90244d041ffbd5.
No change to the VNX6 broker, production services or upstream language.
Not a public ABI, independent subject identity, or complete sandbox.

## Build boundary

research/guest/build_pure.py materializes a fresh standalone crate from
Sedrava 1aea87cafd35e9239832068dbc0e95c7bc01054a (0.12.0-alpha.5).
Twelve original modules: model, parser, runtime, expr, collections,
stdlib, typed_errors, document, document_blocks, effects, navigation,
snapshot. The only original-source edit removes one document unit test
that invokes the excluded web and Android code generators. Core semantics
unchanged. Retain source hashes, the pruned offline Cargo.lock (resolved
against local cache and tested; not the complete upstream lock), and
dependency tree. Direct dependencies serde, serde_json, sha2,
unicode-segmentation. No Host, Server, SedravaSQL, filesystem adapter,
network dispatcher, package loader or getrandom dependency in the observed
normal tree. Pure library forbids unsafe code; this does not certify
transitive libraries or the native compiler.

## Transport and containment

Private one-shot request: source string, optional snapshot string,
optional action string; unknown/duplicate request fields rejected.
Parse real language, reject nonempty declared effects, validate typed
state, execute transition, emit accepted boolean plus full transport
snapshot. Because upstream persistence codec only saves persist fields,
use a separate clone of program metadata marking every state as
persistent for transport encoding/decoding only. Original program used
for actual transition; no changes to application persistence policy.
Transport snapshot schema is not an authoritative storage snapshot or
source-identity signature, and may be supplied by an untrusted caller.
No broker authority or durable publication in the worker. Result must
be treated as untrusted intent by future mediated SDK. Error emits no
state and generic REJECTED, exit 2. Invariant rejection returns old state
with accepted=false. Input maximum 20 MiB, source maximum 400000 bytes
plus original language character limit, action 128 bytes, output 17 MiB.

On x86_64 Linux the one-shot binary calls a small C seccomp installer
after trusted native startup but before input parsing; NO_NEW_PRIVS then
default EPERM allowlist, fail closed if installation fails. Read only
fd 0, write only fd 1/2, anonymous non-executable mappings, non-executable
mprotect, memory-management, futex, signal return and exit. Architecture
mismatch killed. No runtime syscalls for open, sockets, exec, clone,
getrandom or clock in allowlist. The pure Rust library remains unsafe-free
by attribute; runner uses one explicit FFI call. This is not a general
native-code security proof; vDSO, CPU instructions and timing/side channels
not controlled by syscall filtering alone. Dynamic loader runs before
filter. Trusted launcher must control binary/dependencies, environment,
working directory and descriptors; no inherited broker socket or keys.

Test orchestrator starts worker as unused synthetic UID/GID 61078, no
supplementary groups, empty private lab cwd, sanitized environment,
close_fds, only controlled stdin/stdout/stderr, address space 256 MiB,
CPU soft/hard 5/6s, file output limit 17 MiB, core disabled, 16 descriptors,
15s parent timeout. These are per-process lab limits, not per-subject
aggregate quotas or a deployed supervisor. No namespace/cgroup claim,
no network/PQC integration in worker (future network mediator holds keys).

## Evidence

VDS Linux 6.8.0-151-generic x86_64; rustc/cargo 1.90.0, offline locked.
Binary SHA-256 d6650799fb0ad2e9768a7b63d85192c2af8c945f895f795979464d286765e9f0.
Lock SHA-256 c23842a092f527d5fce12dd22f0a3180e5a38866addfd0d9d5000c42584c0b15.
32 upstream library tests PASS (selected pure modules, not whole language).
Final integration job job_01M969GZMN005RDBF4FNDRYVS2 succeeded:
8 groups PASS. Separate C probe uses same containment installer, 11 denied
syscall probes and allowed anonymous allocation control. Separate limit
probe rejects 512 MiB mapping, enforces 17 MiB file limit, terminates CPU
overrun. Actual Sedrava counter deterministic repeat and nonpersist state
round trip, invariant rejection unchanged. Actual pinned writer program
add_heading and replace_marker on multilingual document, exact 1048638
UTF-8 bytes, rejected edit leaves unchanged. Six malformed transport
requests, five unsupported Host/Server/time/random source cases, invalid
typed snapshot, unknown action and input bounds, bounded while rejection
all fail closed. No result from error path. Counts are separate from
earlier broker or PQC tests.

Reproduce with fresh empty directory, build_pure.py PINNED_LANGUAGE_REPO DIR,
cargo test --offline --locked --lib and cargo build --offline --locked
inside DIR/rust/sedrava-pure. Compile containment.c + containment_probe.c
and containment.c + limit_probe.c with cc -Wall -Wextra -Werror -O2.
Copy runner/probes/test_pure.py into a private traversable lab; root
orchestrator invokes test_pure.py RUNNER PROBE DIR LIMIT_PROBE using
unused synthetic UID/GID. No production service or GitHub Actions touched.

## Decision

CONDITIONAL GO for the named pure execution and containment controls only.
G07 remains open for production isolation: program identity and manifest
binding, trusted launcher/SDK, tracking all relevant reads, authorization
and exact durable intents, syscall/OS threat review, repeated malformed
input and aggregate resource tests, VNX6 VM qualification. No public ABI
freeze and no VNEXT-008 promotion. Full experimental broker source publication
remains incomplete. No update signing/secret material in guest.
