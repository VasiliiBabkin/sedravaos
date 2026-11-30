# v6 document broker research candidate

Fresh synthetic schema 6 only. Tested v5-derived source: 1fd57aae626c853f04129217cccd3f9f463d4f5b; later test-only updates a52243882afca47637e9ebf67298b472dfc88834. No migration, no production deployment. Pinned native Sedrava 1aea87cafd35e9239832068dbc0e95c7bc01054a. See main [LDOC-OS-001B report](https://github.com/VasiliiBabkin/sedravaos/blob/main/docs/experiments/LDOC-OS-001B.md).

## ABI (one bounded frame on existing UID-checked broker)
All numbers unsigned big-endian, limited to signed 64-bit positive IDs except generation/version zero permitted as described; cap/request 32 raw bytes; value = length u32 + bytes <=65536.
- SDR1 op5: manifest namespace u64, cap32. Current snapshot.
- op8: same plus root u64. History (R+H).
- op6: namespace, cap, request32, expected global generation u64, expected manifest version u64 (0 = absent at current root), count u8 (0..31), repeated segment ID u64/value, manifest value. Server reconstructs canonical JSON from actual ordered parts and compares exact bytes. Numeric canonical IDs, no generic JSON parser in kernel. Fresh IDs supplied by test client, allocated/reserved by atomic insertion; trusted broker-side allocator remains open. Global version ID is opaque manifest revision, not per-document counter; segments returned with logical version 1. No arbitrary nonnumeric IDs.
- op7: namespace, cap, request32. Receipt-only inquiry.
- status0/tag4: generation u64, manifest version u64, manifest value, count u8, repeated segment ID u64/value; tag5: generation u64, manifest version u64. Status1 invalid frame, 3 common non-confirmation (including denied, unknown, missing/foreign receipt, collisions, IO), 4 authorized CAS conflict. No auto retry; client maps 3 to Unknown, not definite denial. Same response code does not prove absence of timing/size channels.
- old ops1–4 unchanged for ordinary text/int; document objects denied on ordinary guest read/write/copy/effect. Observer cannot use document ops. Trusted CLI intentionally retains raw read access.
- admin-doc-namespace ID reserves manifest identity (no published version, no generation change). admin-doc-issue ID MASK issues existing cap with explicit separate create grant, requires R/W; DELEGATE=8 retains its existing meaning. Normal issuance/delegation can grant read/history but not create. Live cap chain and monotone classification checked inside same transaction; classifying any segment conservatively protects entire namespace and all its segments across history. Separate immutable typed object kinds: segment/manifest; ordinary API cannot mutate segment or bypass manifest CAS. No confidentiality-proof for arbitrary computations, no per-segment independent guest grants.
- New tables doc_create, doc_segments, doc_parts, doc_receipts; global generation/roots/entries/versions, caps/live_caps/confidential/provenance unchanged in concept. New segments, manifest, mapping, audit and receipt one COMMIT. Old root checkout does not remove identity, live rights or receipts. 256 namespaces, 8192 segments, 4096 doc receipts and existing v5 cap/receipt budgets; fail closed. No GC. v6 keeps full map copies and old roots including segments. SQLite synchronous FULL, existing journal profile not explicitly pinned; power failure unqualified. Trusted host/schema modification outside boundary.

## Reproduction
Use fresh trusted checkouts, private temp directories, no production DB.
```bash
rustc --edition=2021 -D warnings -O "$os/prototype/store.rs" -o "$d/store"
rustc --edition=2021 -D warnings --test "$os/prototype/store.rs" -o "$d/unit"
"$d/unit"
e="$lang/rust/sedrava-core/examples"
mkdir -p "$e"
cp "$os/integration/documents/native_client.rs" "$e/sedra_os_document_client.rs"
cp "$lang/examples/documents/writer.sdr" "$e/ldoc_writer.sdr"
cargo build --offline --locked --manifest-path "$lang/rust/Cargo.toml" --example sedra_os_document_client
# Place both executables in a dedicated directory accessible to unused fixture UIDs.
sudo python3 "$os/integration/documents/test_v6_broker.py" "$d/store" "$d/client"
```
Client fixture uses real parse/transition/prepare/restore and DocumentStore trait, no persistent client journal, no general GUI. Root only orchestrates synthetic distinct broker/guest identities. No full guest systemd sandbox, independent audit, migration or release qualification.
