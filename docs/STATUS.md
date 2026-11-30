# Development status and synchronization checklist

2026-11-30 — R5-002 evidence snapshot. Constitution P01–P13 is unchanged.

| Track | State | Next |
|---|---|---|
| R0 research | Open; bounded models tested | independent review, deeper related work and baselines |
| R1/R2/R3 prototype | Embedded SQLite and scoped authority; 202 cumulative completed groups/tests (including negative reproductions); 153 kernel groups and 7 stress phases last passed in R4-012 | branches, typed errors, migration review, resource budgets |
| R4 runtime/effects | Local UID broker, fixed sandbox, durable receipts, SDR1, synthetic effect ledger and restricted monotone confidentiality and v5 compatibility gate and permanent mediated-copy provenance tested; general launcher and real effects pending | observer profile tested; earlier mediated-copy counterexample closed; ordinary metadata leakage and arbitrary derivation remain; paired broker optimization tested; R5-002 local native visual HTTP bridge tested; browser validation pending; secure durable-client lifecycle and effect reconciliation |
| Sedrava | Actual native two-app terminal workspace and local graphical bridge; 17 integration groups rerun | R5-003 least-privilege bridge, browser validation, general declarative mapping and secure journal lifecycle |
| Hardware | x86-64 Linux host tested; bootable OS not implemented | QEMU/bare-metal experiments only after relevant gates |
| Book | Draft chapters 1, 4, 5, 7, 8 | maintain status and citations, expand chapters with evidence |
| Public lab | Browser simulations and source snapshots | keep report and metrics synchronized; real engine lab only with separate isolation |
| Infrastructure | GitHub canonical, VDS isolated tests, persistent Rust/Cargo 1.90 and pinned runtime cache, Forgejo available but not yet used as mirror | verify mirror credentials/permissions before setup |
| Release | No production OS or certification; license decision pending | explicit owner license decision, independently reviewed release gate |

Every major increment: (1) cite constitution and hypothesis; (2) preserve exact source/test results and failures, run regression and stress gate; (3) update README, relevant specification/status, book, and report; (4) rebuild library snapshots and lab metrics, validate source hashes and public HTTPS assets; (5) document actual scope, blockers and remaining gaps. Do not equate simulation with OS execution. Do not expose experimental CLI to the web. No unsafe production deployment or hidden telemetry.

[Latest report](experiments/R5-002.md) · [Constitution](../CONSTITUTION.md) · [Laboratory](https://os.virtreal.ru/) · [Manuscript](../book/README.md)
