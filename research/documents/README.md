# LDOC-OS-001 storage candidate — research only

Pinned Sedrava 1aea87cafd35e9239832068dbc0e95c7bc01054a, OS candidate 239dfe334c2007fcba63c7fd1d38e8998b834f61. Separate SQLite application ID 1396986448/schema1, not a migration or replacement for v5. Trusted in-process test operator; no guest IPC, no public service, no production data. READ=1, WRITE=2, HISTORY=4, CREATE=8. Owner registers a document namespace (not a manifest), then grants document-scoped opaque capability. Live scope grants reading all segments actually referenced by that document; no general cross-document access or independent per-segment grant. Publication requires 11 (READ/WRITE/CREATE), history read 5. Fresh segment IDs cannot collide with any reserved namespace or prior ID. All immutable rows, manifest version, generation and receipt inserted in one DELETE/EXTRA SQLite transaction. Existing manifest version CAS is separate from global generation CAS. Exact requests bound to issuing cap digest, scope and canonical fingerprint; revoke denies replay/receipt. Unknown is not permission to retry; no automatic retry. History does not roll back authority. No checkout/fork, confidentiality provenance integration, delegation, GC, authenticated root, backup, data erasure or power-loss proof. Schema triggers block ordinary UPDATE/DELETE, not trusted host/schema tampering. Receipt lookup leaks possible existence distinction (Unknown/Denied); not production privacy. Separate private DB only. IDs/receipts are bounded (8192/4096), no retention implementation. SQLite binding remains minimal, not audited.

## Reproduce

Use two new trusted checkouts of pinned commits on Linux. Copy this example and the original unchanged OS SQLite module into Sedrava (not vice versa):
```bash
e="$lang/rust/sedrava-core/examples"
mkdir -p "$e/sqlite"
cp "$os/research/documents/ldoc_store.rs" "$e/sedra_os_ldoc_store.rs"
cp "$os/prototype/sqlite.rs" "$e/sqlite/mod.rs"
cp "$lang/examples/documents/writer.sdr" "$e/ldoc_writer.sdr"
cargo build --offline --locked --manifest-path "$lang/rust/Cargo.toml" --example sedra_os_ldoc_store
bin="$lang/rust/target/debug/examples/sedra_os_ldoc_store"
umask 077
d=$(mktemp -d)
"$bin" scenario "$d/scenario.db"
python3 "$os/research/documents/test_crash.py" "$bin"
# Delete the disposable directory after examining test results.
```
Offline build requires cached dependencies. Do not copy fixture commands into real service. The explicit test barriers exist only in this research example. Test script uses fresh temporary files and does not print capabilities. Run as ordinary development user, no sudo.
