# SERVER-001A — component inventory and repeatable packaging

2026-12-11. Independent release-engineering installment using the
already tested SERVER-001A image. No new application-integrated VM,
no changes to the earlier tested image or production services.

## Evidence

Read-only gzip/newc inventory records path, type, permission bits,
UID/GID, stored byte length and SHA-256 per archive entry. No extraction.
Bounded input, entry count and names. Job
job_01M9K1QXA000EHRV5P254ZNB2J passed three positive assertions and four
malformed synthetic archive cases. All 690 regular-file hashes and the
regular-file set match existing staging; pinned broker hash matches,
fault broker absent. Original signed initramfs hash unchanged.

Archive: 755 entries = 690 files, 61 directories, 4 symbolic links,
0 other entries. Regular-file payload 59096746 bytes; archive stream
59211776 bytes; compressed original 23637069 bytes.
Large candidates for later dependency minimization include the
Python configuration-directory libpython (9065096 bytes), Tcl
(1753856 bytes) and Tk (1518728 bytes). No removal or claim of
unneeded dependencies without subsequent execution tests.

A separate sorted cpio --reproducible and gzip -n packaging script
repacked the same trusted staging tree twice. Job
job_01M9K1S0G800YZMBH04GDCF1Y4 passed byte comparison and inventory
comparison to original. Both new archives 23606698 bytes, SHA-256
f400f1c6fb12fc3f2d562bd119790b5196840270909bd5ec8abf36778b9e2b25.
The original signed archive is not replaced. Repack not signed or
boot-qualified. Identical source tree and host toolchain only;
file timestamps remain inputs. No bit-reproducible clean source build
or cross-host reproducibility claim. Inventory is not a complete SBOM:
does not identify every component version/license, hardlink relation,
timestamps, extended attributes or vulnerability status. No untrusted
archive extraction or guarantee against arbitrary malformed inputs.

Source: research/server/inventory.py, test_inventory.py, pack_staged.py.
Full local inventory retained with SERVER-001A laboratory artifacts.
Application integration was blocked by the execution tool; no claim
of new Sedrava runtime/VM integration. No alternate execution attempted.
SERVER-001 and existing recovery/identity/network gates remain OPEN.
