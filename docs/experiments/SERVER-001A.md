# SERVER-001A — minimal offline Linux boot bundle

2026-12-11. Independent laboratory installment toward ADR-0005.
Not completion of SERVER-001 or promotion of VNEXT-008/009.
RECOVERY-005 incomplete two-host confirmation remains unchanged.

## Bundle

Pinned Linux kernel SHA-256
fc6f2a37b8dafff46ac1ff66361503b1f6eeab0e2df680447299235b7d6453be
(15128968 bytes, prior lab kernel). New initramfs SHA-256
77d2cbc0a7232bbdcbd71ac0c9732b89b0ba700e0e835d5f547da8e1e989db8c
(23637069 bytes). Unchanged schema14 broker SHA-256
82f57692d2a258cefdca2ce9a32b210766fb305a56a09a3d773836a45f0d3656.
BusyBox, Python 3.12 standard library and local dependencies.
No fault-enabled broker binary in bundle. Init mounts private ext4
disk with nosuid,nodev,noexec; runtime tmpfs; no interactive login
service. PID1 executes synthetic provisioning/restart harness. Kernel
and initramfs launched directly by existing private QEMU, not ISO,
UEFI disk, bare-metal installer or independent kernel. No claim of
minimized TCB or general reproducibility across host environments.

Host-side canonical bundle manifest covers exact kernel and initramfs
size/hash. Separate domain ML-DSA-65 signature, private disposable
publisher key, explicitly pinned public key SHA-256
69ff91a3efa85306a2964d8ad92900b309a83e6f9ee8d9dd1add29f0dfe74d7e.
Validate before every test launch using private OpenSSL 3.5.10.
Valid bundle accepted; wrong key pin and single-byte changes in each
of kernel/initramfs/manifest/signature rejected in separate copies.
Job job_01M9K14H9400Y370KNW9KC31PQ. This checks bundle files, not
boot firmware, host launcher, hypervisor or arbitrary writable
directory changes. Trusted immutable staging required. No Secure Boot,
measured boot, monotonic version floor or update/key lifecycle.

## Actual boot evidence

Build job job_01M9K11BBD00VY6XHNGR837JV8. Four actual QEMU TCG
q35 boots, 1 vCPU / 512 MiB, no NIC, no host filesystem sharing,
128 MiB disposable ext4 images, cache=none. Separate synthetic owner
UID61077 and client UID61078; no real user data. Explicit provision
mode creates fixture store and synthetic session, commits 100->105
through broker, checks unrelated object access denied and owner UID.
Resume mode requires existing store and private root fixture record;
checks store identity, integrity and FKs; exact inquiry/replay returns
committed without additional application effect. Both confirm one
receipt and values 10,20,105, only loopback network device. Explicit
provision on existing store refuses. Resume on blank ext4 refuses.
All four guests power off with expected result and QEMU exit0.

| Case | Seconds | Result |
|---|---:|---|
| provision | 41.23 | PASS |
| resume | 32.40 | PASS |
| duplicate provision | 32.01 | expected refusal |
| missing store | 34.04 | expected refusal |

Boot job job_01M9K12M1X00XK4Q7M1VFBGH7B. Independent read-only
debugfs and SQLite inspection job job_01M9K18YAX00A8Y71JFE141M6B:
blank image contains only lost+found; data image contains owner-private
database and root-private synthetic fixture record; schema14 integrity
and FKs pass, values 10,20,105, one receipt seq1 outcome0. No automatic
reprovision or duplicate execution in named tests.
These are clean boot/shutdown tests, not new abrupt power-loss
qualification. TCG elapsed times are not performance targets.

## Reproduction and limits

Local research/server/{build.py,init,guest.py,bundle.py,run.py}.
Fresh lab dir, pinned normal broker, prior private QEMU and kernel,
manifest signed with disposable key and separately pinned public key.
All commands restricted to disposable lab artifacts; prior VM and
witness evidence preserved. Synthetic harness is not a production
provisioner; its root-private credential record is test-only.
Assertion-based controls rely on ordinary Python execution, not -O.
No public network, controlled HTTP API, integrated authenticated
launcher/runtime, mandatory Recovery Witness/ledger check at boot,
complete all-plane recovery, migration, signed update lifecycle,
hostile-load/resource qualification or independent release review.
No public ABI or OWASP ASVS compliance claim. No new system packages,
production services or CI changes. Full experimental source local.

CONDITIONAL GO for offline boot bundle and named checks only.
SERVER-001 remains OPEN. Next controlled local service integration
and authenticated boot lifecycle; retain all earlier security gates.
