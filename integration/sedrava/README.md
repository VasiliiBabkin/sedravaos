# Sedrava runtime integration candidate

R4-005, isolated engineering only. Actual language revision e467694b13bad1139e97ba754b5942801736669c (sedrava-core 0.12.0-alpha.5), Rust 1.90.0; existing SDR1 broker and schema v3. No modifications to the Sedrava language or lockfile. This is a fixed counter application, not a generic Host API, SDK or sandbox.

## Architecture gate

Before: the app's existing state, actions and rules run in the pure Sedrava runtime; persistent publication is separate. After: the same declaration is parsed by the real Rust parser, one explicitly bound existing integer object is read through SDR1, converted from int64 to checked int32, passed to transition, and an accepted candidate is published with the observed generation and a caller-provided request ID. The rule is enforced by this adapter, not universally by the OS against other clients holding a WRITE capability. No automatic discovery or issuance of rights. No duplicate business rule in adapter. The operator supplies object ID, socket path, a scoped capability and a unique request ID. Fixed single field and fixed source; no claim of general declarative mapping.

Outcome handling: explicit errors, no internal details. NOT_CONFIRMED or UNKNOWN do not establish rollback. Repeat mode resends the exact prepared body within one process; starting a new action recomputes and is NOT a safe retry. No durable client-side pending-request ledger yet. Do not reuse a request ID for a new logical operation. Do not expose this fixture as a service; argv paths and operator binding are trusted. Separate UID protects database access, not a full sandbox of the adapter; arbitrary programs and Host effects out of scope. Tokens supplied via stdin, never print them. No secret persistence in this example.

## Reproduction

Use two private, disposable checkouts of Sedrava and SedravaOS, and a suitable toolchain. Pin Sedrava at e467694b13bad1139e97ba754b5942801736669c. Copy adapter.rs as rust/sedrava-core/examples/sedra_os_adapter.rs and counter.sdr into that examples directory of the temporary Sedrava checkout. Run from Sedrava checkout:
`cargo test --locked --manifest-path rust/Cargo.toml --example sedra_os_adapter`
`cargo build --locked --manifest-path rust/Cargo.toml --example sedra_os_adapter`
From SedravaOS checkout build `rustc --edition=2021 -D warnings prototype/store.rs -o store`. Root-only synthetic harness `python3 integration/sedrava/test_adapter.py /absolute/path/to/store /absolute/path/to/sedra_os_adapter` creates transient numeric identities after checking they are unused, no account or persistent unit. Both binaries and ancestor directories must be traversable by these identities; keep sensitive files private and use a disposable workspace. Use no real data or capabilities.

Evidence and release status must be read from the corresponding experimental report. Source alone is not proof.

## R4-011: durable counter request experiment

A second adapter, durable_adapter.rs, uses the same unchanged counter.sdr, parser and transition runtime. The operator provisions one fresh private mode-0700 slot directory for each logical action. The adapter reads exactly two newline-terminated 64-hex strings (capability and unique request ID) from stdin, reads the authorized object, evaluates the action, writes the exact 99-byte SDR1 write-once body to pending.bin using exclusive creation, syncs file and directory, and only then sends. Recover loads the same frame rather than reading/recomputing the action. The slot remains after confirmation; use a different slot and fresh ID for a new operation. Partial file is quarantined; there is no automatic repair or garbage collection. The journal contains a raw bearer and is sensitive; synthetic isolated fixture only, not a production secret-storage design. Trusted directory ancestors, stable broker/store identity and trusted single guest UID required; not an authenticated journal or protection against malicious same-UID modification, physical rollback, copied database or filesystem failure. Never apply to real data.

Reproduction: use pinned Sedrava revision above and current reviewed SedravaOS v5. Copy durable_adapter.rs as rust/sedrava-core/examples/sedra_os_durable.rs and counter.sdr into the example directory. Run cargo test and cargo build --locked --manifest-path rust/Cargo.toml --example sedra_os_durable (test command uses the same flags). Compile the v5 store as above. Execute the synthetic root-only harness:
`python3 integration/sedrava/test_durable_adapter.py /absolute/path/to/store /absolute/path/to/sedra_os_durable`.
It prints actual values observed in the store, kills the adapter at two controlled points, restarts the broker, checks exact replays, stale state, revocation and corrupt/unsafe journal paths. Root is only the test harness; both service and application run as different unused numeric non-root UIDs. Do not create persistent services or expose the adapter publicly.

Evidence is in the R4-011 report when published. The historical R4-005 experiment remains separate.
