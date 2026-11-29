# SedravaOS open laboratory

Public site: https://os.virtreal.ru/. First publication 2026-11-29.
Static HTML/CSS/JS, no backend application, no analytics or third-party runtime assets, no accounts or cookies created by the site code. Ordinary hosting logs may exist; external GitHub links are subject to GitHub policies. Browser exercises use in-memory synthetic state only and do not execute the real OS or run user-supplied code. All three exercises are pedagogical models; information-flow control is planned, not implemented in Rust.

Files: index.html, lab.css, lab.js, library.json (16 source snapshots with paths and blob SHAs), library-manifest.json, build_library.py, test_lab.mjs. Rebuild with `python3 website/build_library.py` and verify `git diff --exit-code -- website/library.json` on a reviewed publication commit. The library is a publication snapshot, not a live GitHub feed; refresh from reviewed source files when reports or chapters change. Do not include credentials, private notes or raw datasets. Metrics on the home page refer to R1-002, not live monitoring.

Discussion: https://github.com/VasiliiBabkin/sedravaos/issues/1 and new GitHub issues. GitHub Issues are enabled; GitHub Discussions is disabled. No native forum or authentication on this site.

Deployment: existing FastPanel vhost and valid TLS certificate preserved; static index.html served as index.php because existing vhost prefers index.php. No PHP executable code. Publish lab.css, lab.js, library.json and index, with appropriate owner/permissions; preserve rollback copy outside webroot. Initial placeholder backed up privately on VDS. No changes to other services, no package installation. CSP via meta restricts scripts/styles/connections to same origin. HTTPS resources returned 200 and published Git blob hashes matched sources (index 76d8db1a60b6423f1bb7f76feaa54b80bd13ba5b; CSS b676f6092c22794825ea4cf57f31a30b6c3d9905; JS 81da3aa4441b71a9e505a9dc33ca78daab127ac7; JSON 591d4159cea9174fbd22748390bac0eef7e5d28d).

Verification: node --check lab.js; node test_lab.mjs lab.js library.json. 9 groups passed on the actual JS and JSON fetched from public HTTPS. Tests use a minimal mock DOM and verify controls, model state and document navigation; not a real browser rendering or accessibility audit. Gateway browser balance insufficient, so real-browser/mobile checks remain pending. No GitHub Actions. Future: automate the reviewed deployment step, browser regression tests, richer labs linked to real engine through a separately isolated service, discussion moderation, no arbitrary code on production VDS.

## Publication 002

Published 2026-11-29 from commit 1377f959fe0f81725b74d10bdfa7fe2ada0815da. Gateway job job_01M8K60K6S000JY5Q2N6NHVBEX exit 0. Deterministic library rebuild matched Git; four HTTPS resources returned 200; public index and JSON hashes matched; 9 contract test groups passed again using public assets. Prior index and library retained in a private rollback directory. No service configuration changes.

## Publication 003 — R4-001

2026-11-29. Publication source commit f38e33caf8c453d2dc1b20800d4d0310fe49d6bb. Library now 18 source snapshots, four pedagogical experiments (new broker UID/capability distinction), latest metrics 57 ordinary groups and 7 stress phases. Gateway job job_01M8K85B27005RK2YDT44EWTKJ exit 0. Rebuilt catalog byte-identical; 10/10 contract groups before deployment and on public assets; four HTTPS resources returned 200. Public HTML a427ba376022e623644eed7ec3d865ce208a3120, JS 63548e5c816defe27f9d8b3135b7a19625c1fdaf, library 5149066106bfc1ef9b658aaf7a0faaea2e41fddd. Previous files saved privately for rollback. No live broker or public code execution, no changes to service configuration. Real browser/mobile visual audit remains pending.

## Publication 004 — R4-002

2026-11-29. Published from reviewed commit 6f61d154c36d6c71545184cb064682e327bdd7b6, explicitly checked out after another commit appeared on main. 19 document snapshots, four browser simulations, latest metrics 72 ordinary groups and 7 stress phases. Gateway job job_01M8KBKNSV00CYGYQP3RABMH5P exit 0. Rebuild byte-identical; 10/10 contract groups before publication and on public assets; all four HTTPS resources returned 200. Public HTML 611443d45ca127dcc1d9b37b4a8c8ea94c0878ce and JSON 755e54b0aff89a40494fe2019b5afd7bc33f76cc; JS unchanged. Prior files retained for rollback. No experimental guest launcher or broker exposed to the web. No lingering sedra-lab-* units listed at end. Mobile/real-browser visual audit remains pending.

## Publication 005 — R4-003

2026-11-29. Published from commit 50d9bb5b4cfa138ea84ef45c95dd30b1b0c328cb. 20 document snapshots, five pedagogical experiments, metrics 86 ordinary groups and seven stress phases. Gateway job job_01M8KCBQ9B00G8ND40GA0Y2H2A exit 0. Deterministic library rebuild matched Git; four public HTTPS resources compared byte-for-byte with repository; 11/11 DOM contract groups both before deployment and on live assets. HTML a8c49436cb6e3f7693625a6869bdf550835bd5ba, JS 4ff68452a9202e5c2843a18f1a1b4333529fc42e, JSON a0f451544b65e8192ea7db8bb3d54fd09f50b22d. Previous files retained privately for rollback. No public real engine or arbitrary-code service; no real browser visual audit. Next: typed guest ABI and explicit request outcomes.

## Publication 006 — R4-004

2026-11-29. Published from commit b158d88952f60b89b28818cdf53cc86f92b49997. 22 document snapshots, five existing pedagogical experiments, new SDR1 specification and report. Metrics 99 ordinary groups/tests and seven stress phases. Gateway job job_01M8KDQE4P000GFT7PTS714D11 exit 0. Deterministic rebuild matched Git; four public HTTPS assets compared byte-for-byte with source; 11/11 DOM contract groups before deployment and on public assets. HTML 78d051c320fd3348cb07e157c279ea3857221cd7, JSON 5f3a380436caf6667888347f094fa4c3bdceaa14, JS/CSS unchanged. Previous files retained privately for rollback. No live engine exposed; no real-browser visual audit. Next: client adapter for actual Sedrava integration.

## Publication 007 — R4-005

2026-11-29. Published from commit a00ea07354868741ff93bd36517b05ee2666e903. 24 document snapshots, five existing pedagogical browser experiments, real Sedrava runtime integration report and reproduction instructions. Metrics distinguish 115 cumulative verified groups/tests from 72 rerun in R4-005; seven stress phases PASS. Gateway job job_01M8KXBR6Q002W2K3THGSXKD8C exit 0: deterministic rebuild matched Git, four public HTTPS assets byte-for-byte identical, 11/11 DOM contract groups before deployment and on public assets. HTML 7ad6682e1f1dc4e0f290f2a01b70f856b0357d69, JSON 6170100784434930da8e7e162d92781f7ae58cfc. JS/CSS unchanged. Previous files retained privately for rollback. Temporary 1.5 GiB integration workspace removed; system Rust 1.75.0 unchanged. No public native execution, real-browser visual audit still pending.

## Publication 008 — R4-006

2026-11-29. Published from commit dce214bed074b2bff39b77699cf7672a312d0012. 26 document snapshots, six pedagogical experiments, new chapter 8 and external effects report. 127 cumulative verified groups/tests, 111 rerun in R4-006, seven stress phases. Gateway job job_01M8KYB27B00WVVZEFY7D9W31N exit 0: deterministic library rebuild matched Git, four public HTTPS assets matched source byte-for-byte, 12/12 DOM contract groups before publication and on live assets. HTML 0db2278c150760a76777169ee810dce10651f94a, JS 8552604a147cf18a3d48fa3eb0c6aac276fcd5c5, JSON 4922919354071fff9df9c4dc37c89b162a5fd48d, CSS unchanged. Prior files retained privately for rollback. No live effect execution or native code service exposed. Real-browser visual audit remains pending.

## Publication 009 — R4-007

2026-11-29. Published from commit f23a9a2eb003afefb1584174911b8032d58a2144. 27 documents, six existing educational simulations, 140 cumulative groups/tests with evidence and 124 kernel groups rerun; seven stress phases passed. Gateway job job_01M8M59FP300PJA5PHMDKQX8Q3 exit 0: deterministic catalog matched Git, four HTTPS assets byte-for-byte identical, 12/12 DOM contract groups before and after publication. HTML 7b38fa27471b87d0f50c8f151fa74bd94a36399e; JSON db798eb913e1b85f95e5f40601ec01c5f04bb6cc; JS/CSS unchanged. Flow simulation remains pedagogical and distinct from the restricted kernel experiment. Prior site files retained for rollback outside webroot. No public native execution; real browser visual audit pending.

## Publication 010 — R4-008

2026-11-29. Published from commit 439f162e00de59fb6eb705cec89439bb7c5ca74a. 28 documents, six existing pedagogical simulations, 148 cumulative verified groups/tests, 132 kernel groups rerun and seven stress phases PASS. Gateway job job_01M8M69XCS00YQKZPR88SRK00D exit 0: deterministic library rebuild matched Git; four public HTTPS resources compared byte-for-byte with source; 12/12 DOM contract groups before publication and on live assets. HTML f8aed4bd8efdfbbb7fcc496a0fafaf0e0d1b7b63, JSON f59b0e53e7d7ce8bb774a98c62cec47f21867c4a, JS/CSS unchanged. Previous files retained privately for rollback; no public native execution. Real-browser visual audit remains pending. Approximately 18 GiB free after publication.

## Publication 011 — R4-009

2026-11-29. Published from commit 7e16f569d85f4d626ac4aa53a6ec892c53809f06. 29 documents, six existing educational simulations, 157 cumulative completed groups/tests (including negative reproductions), 141 rerun and seven stress phases PASS. Gateway job job_01M8M7ATR800WFBZPP1J72435A exit 0: deterministic library rebuild matched Git, four HTTPS assets byte-for-byte identical, 12/12 DOM contract groups before publication and on live assets. HTML 0c776e636b6993fec2c91f652300bc95dd976db3, JSON 68246eca787f6690a04a0118a3b7cdb9f47e3720, JS/CSS unchanged. Site explicitly records earlier-public-copy counterexample; previous files retained privately for rollback. No live observer or native execution exposed. Real browser visual audit remains pending. 18 GiB free reported.

## Publication 012 — R4-010

2026-11-29. Published from commit 49481668423b74e70c193a45f9b0ae65f742a561. 30 documents, six existing educational simulations, 167 cumulative completed groups/tests including negative reproductions, 151 rerun and seven stress phases PASS. Gateway job job_01M8M80K8M00C4HCJC3ZSWKBW7 exit 0: deterministic catalog rebuild matched Git; four HTTPS assets byte-for-byte identical; 12/12 DOM contract groups before publication and on live assets. HTML ad6b88890a23427f57b9cb4f99401f31e25adb6e; JSON 793ac4c0a1fe4cfc6304682ad592ee502b2c00d7; JS/CSS unchanged. Previous files retained privately for rollback. No live kernel or arbitrary code execution; real browser visual audit remains pending. Approximately 18 GiB free reported.

## Publication 013 — R4-011

2026-11-29. Published from commit b697736b04171d8e7973adc49b86e676e53b2a8d. 32 documents, six existing educational simulations, 181 cumulative completed groups/tests (including historical negative reproductions), 108 groups/tests rerun and seven stress phases PASS. Real native Sedrava counter transcript and reproduction added as a separate document, not a live browser execution service. Gateway job job_01M8M9DGCX00D6NMZGHYR2ST0E exit 0: deterministic catalog rebuild matched Git; four HTTPS assets byte-for-byte identical; 12/12 DOM contract groups before and after publication. HTML aab2aaa9fad8291046d9d338629863b087aed53d; JSON 414b6bd6490264ddfe78b067af6db27523eb02b2; JS/CSS unchanged. Prior files retained privately for rollback. Temporary Rust/build workspace confirmed removed, system compiler unchanged, approximately 18 GiB free. No real-browser visual audit.

## Publication 014 — R4-012

2026-11-29. Published from commit 5a25f76bc545ae9922cec4e33bb2d45cad2bc5fd. 33 documents, six existing educational simulations, 183 cumulative completed groups/tests including negative reproductions, 153 kernel groups/tests rerun and seven stress phases PASS. Paired CLI and persistent broker benchmarks (2240 measurements) published with both improvements and CLI read regression. Gateway job job_01M8MA69H2009HA2D2Z18XAQSQ exit 0: deterministic library rebuild matched Git; four public HTTPS resources byte-for-byte identical; 12/12 DOM contract groups before and after publication. HTML babfca7b036faec52ba6a4b70456767795b6c2bd; JSON d76f0410b77dbfbc804784956f12511ffd9b496d; JS/CSS unchanged. Prior public assets retained privately for rollback. Candidate workspace confirmed removed; approximately 18 GiB free. No live native execution or real-browser visual audit.

## Publication 015 — R5-001

2026-11-29. Published from commit e37b6456174d301e688e84566e8b9873fbce37e7. 35 documents, six existing pedagogical simulations, 196 cumulative completed groups/tests including negative reproductions, 13 new workspace groups/tests passed and separate interactive smoke passed. Prior kernel stress results are explicitly marked R4-012. Gateway job job_01M8MDVRVW005633FE7P6PE3E7 exit 0: deterministic library rebuild matched Git; four HTTPS assets byte-for-byte identical; 12/12 DOM contract groups before and after publication. HTML 76ffd8867b6cbe6bd36e44f34d52d8e6c79408c9; JSON 4aed19dee18bb7c45a4d91a6ab91bfbf90f535cf; JS/CSS unchanged. Prior files retained privately for rollback. Persistent private Rust/Cargo and pinned native build cache retained per owner request; 17 GiB free. Public site documents actual workspace runs but does not expose native execution. Real-browser visual audit remains pending.
