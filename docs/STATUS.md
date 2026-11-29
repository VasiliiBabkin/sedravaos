# Development status and synchronization checklist

2026-11-29 — R4-009 evidence snapshot. Constitution P01–P13 is unchanged.

| Track | State | Next |
|---|---|---|
| R0 research | Open; bounded models tested | independent review, deeper related work and baselines |
| R1/R2/R3 prototype | Embedded SQLite and scoped authority; 157 cumulative completed groups/tests (including negative reproductions); 141 rerun + 7 stress phases PASS in R4-009 | branches, typed errors, migration review, resource budgets |
| R4 runtime/effects | Local UID broker, fixed sandbox, durable receipts, SDR1, synthetic effect ledger and restricted monotone confidentiality and v4 compatibility gate tested; general launcher and real effects pending | observer profile tested; ordinary metadata leak and earlier-public-copy counterexample remain; provenance, client recovery, performance profile, effect reconciliation and R5 demonstrator |
| Sedrava | Actual native Sedrava fixed counter adapter tested | general declarative mapping, durable client outcomes and stronger isolation |
| Hardware | x86-64 Linux host tested; bootable OS not implemented | QEMU/bare-metal experiments only after relevant gates |
| Book | Draft chapters 1, 4, 5, 7, 8 | maintain status and citations, expand chapters with evidence |
| Public lab | Browser simulations and source snapshots | keep report and metrics synchronized; real engine lab only with separate isolation |
| Infrastructure | GitHub canonical, VDS isolated tests, Forgejo available but not yet used as mirror | verify mirror credentials/permissions before setup |
| Release | No production OS or certification; license decision pending | explicit owner license decision, independently reviewed release gate |

Every major increment: (1) cite constitution and hypothesis; (2) preserve exact source/test results and failures, run regression and stress gate; (3) update README, relevant specification/status, book, and report; (4) rebuild library snapshots and lab metrics, validate source hashes and public HTTPS assets; (5) document actual scope, blockers and remaining gaps. Do not equate simulation with OS execution. Do not expose experimental CLI to the web. No unsafe production deployment or hidden telemetry.

[Latest report](experiments/R4-009.md) · [Constitution](../CONSTITUTION.md) · [Laboratory](https://os.virtreal.ru/) · [Manuscript](../book/README.md)
