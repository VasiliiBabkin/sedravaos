# Guest ABI v1 (SDR1) — experimental wire contract

Not stable, not a public web service. Linux Unix-domain socket with existing peer UID check. No raw SQL, host paths, network, admin calls or delegation in this ABI. Legacy protocol remains available for regression. The outer request is u32 big-endian byte count followed by body (1..4,300,000 bytes); reply is status u8, u32 big-endian byte count, then payload. One request per connection. Transport failure or missing/invalid reply means UNKNOWN to the client, not evidence of rollback.

## Body
All integers big-endian; unsigned IDs/generation fit signed 64-bit positive (generation may be zero). Raw capabilities and request IDs are 32 bytes (not text). Body begins ASCII SDR1, then opcode:
- 1 READ: object u64, capability 32.
- 2 HISTORY: object u64, capability 32, historical root u64.
- 3 WRITE_ONCE: request ID 32, expected generation u64, count u8 (1..32), then count changes: object u64, capability 32, type u8, byte length u32, payload. No duplicate object IDs. Type 1 UTF-8 text including NUL, max 65536 bytes; type 2 signed int64, exactly 8 bytes. No trailing bytes.

## Reply
0 SUCCESS: for read/history, tag 1, current generation u64, type u8, byte length u32, payload. Generation and value observed inside same transaction; history returns CURRENT generation, not historical version's generation. For write, tag 2, committed generation u64. A receipt may refer to an older generation. Current generation is global metadata exposed only to authorized read/history clients; cross-object activity leakage is an open issue.

1 INVALID: empty payload, parser rejected. 2 UNSUPPORTED: empty payload, unknown version or opcode. Neither means any prior attempt failed. 3 NOT_CONFIRMED: empty payload, backend refused or could not establish success; does not distinguish revoked, conflict, quota or storage failure, and cannot establish that a previous attempt did not commit. No internal diagnostics returned. No server-side UNKNOWN flag required for disconnect; the client detects transport uncertainty. Legacy replies retain their previous meanings.

Retry only WRITE_ONCE using the same exact logical request ID and decoded arguments. Integer encodings canonical; legacy equivalent requests with different textual spellings may conflict. Current authorization still required for receipt. No guaranteed recovery after revoke. Existing global 4096-receipt limit and schema v3 retained. Do not treat as stable or universally safe, and do not automatically retry external effects.

Implementation: prototype/abi.rs, prototype/broker.rs, prototype/store.rs. Test-only client in prototype/test_abi.py; no production SDK or Sedrava adapter yet. Separate API review and language integration next.

## R4-009 restricted observer profile

A separately configured broker-observe DB SOCKET UID admits only the fixed 45-byte body SDR1, opcode 4, object u64, capability 32 bytes. It rejects all other operations (including legacy text framing) with status 1 and empty payload; authorization/backend failure returns 3 and empty payload. On success status 0, payload tag 3, type u8, length u32 and typed value; no generation or version identifier. Uses existing current read authorization and label checks. The ordinary broker does not admit this opcode. Operator must ensure observer UID cannot access the ordinary broker or other generation-returning interfaces; the mode itself is not a whole-host policy. This excludes an explicit generation field only, not timing, availability, response length of authorized values, classification-change observations, or other side channels. No write, history, delegation, or external-effect operations. No schema change. See experiments/R4-009.md.
