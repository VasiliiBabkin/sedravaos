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
