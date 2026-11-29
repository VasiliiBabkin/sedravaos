# R2-002 baseline — NO-GO

2026-11-29. Preregistered plan: R2-002-plan.md. Target store.rs blob f31152a5f6e9bb2fa1eacb6bbf33e0c711a93c8a; stress_gate.py f5f8443b17e1760117f4b84fe05683d33953a0cd. All four fetched sources matched git hash-object. Ubuntu 24.04.5 VDS, rustc 1.75, SQLite CLI 3.45.1 (environment from previous run). Gateway job job_01M8K280TY00TR1BMD1P73XN38 exit 1. Synthetic temporary DBs; unprivileged; nice 10; <=4 concurrent requests. No changes to store during baseline.

27 prior groups PASS. Stress phases:
- differential PASS: 400 operations, accepted 160, denied 240, 9 roots; 11.947s; issue 57, checkout 48, read 48, mixed 50, delegate 43, write 60, history 55, revoke 39.
- races PASS: 64 rounds with 4 writers (256 attempts), one commit per round; 64 revoke/write races, writes first 34, revoke first 30; 6.787s.
- crashes PASS: 80 attempts (60 random, 20 staged), 79 kill signals issued, 76 old complete states, 4 new complete states, 2 acknowledged writes, no partial states or acknowledged loss; 4.501s. Kill signal count does not establish exact crash window.
- bounds PASS: 23 checks, including payload, signed integers, generation overflow, lock contention; 5.236s.
- growth PASS: 100 commits x32 changes, 3202 versions and root-entry rows, 176128 database bytes, 2.636s. Not a comparative benchmark.
- malformed FAIL: non-UTF-8 argument b'\\xff' causes Rust panic, exit 101. Use args_os + explicit conversion, fail closed with exit 1.
- diagnostic FAIL: deliberately inserted dangling foreign key via trusted SQLite connection with FK enforcement off; integrity command reported violation but exited 0. This is a diagnostic defect, not a guest bypass. Require nonzero exit when integrity or foreign-key check reports an error.

Stress harness counted 2907 synchronous CLI invocations including oracle readback; p50 8.134 ms, p95 21.544 ms, p99 32.432 ms (mixed workload including SQLite startup, not syscall latency; concurrent calls not included in crashed-process timing). Harness phase prints PASS for successful execution of a finding probe before summary marks it FAIL; summary and process exit are authoritative. Raw counts here transcribed from job output.

NO-GO under preregistered criteria. No claim of power failure resilience, guest isolation, absence of leaks, physical corruption tolerance or production readiness. Known argv/DB bearer secret exposure and lack of quotas remain open. Temporary working files cleaned by shell trap. Fix and retest without relaxing acceptance criteria.
