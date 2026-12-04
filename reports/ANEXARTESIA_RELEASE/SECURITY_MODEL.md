# ZKAEDI ANEXARTESIA — External Independence Security & Trust Model

## 1. Frozen Historical Lineage
- **SPHRAGIS v10.1 (`LOCAL_PASS`)** and **TETRAKRATOR v10.0 (`PASS`)** remain byte-identical and undisturbed.
- ANEXARTESIA is published strictly as an additive evidence bundle under `reports/ANEXARTESIA_RELEASE/`.

## 2. Separated Key Lifecycle & Signing Authorities
- **Release Public Key (`d2157ee73ce960ea`, PEM SHA-256 `e36796b8ee7a9fcffcc05c44ef6f8153728d4fb51d4b88cc5fffcf6baaf88112`):** Pinned in `RELEASE_PUBLIC_KEY_FINGERPRINT.txt` and identical across SPHRAGIS v10.1 and ANEXARTESIA. Private signing material never leaves local keystore storage and is never present in GitHub Actions runners.
- **5-State Key Policy (`CHRONOS`):** `ACTIVE`, `RETIRED`/`ROTATED`, `REVOKED`, `COMPROMISED`, and `UNKNOWN`, enforced across monotonic hash-chained SQLite WAL trust-store epochs rejecting rollback and irreversible downgrade transitions.

## 3. Crash Recovery, Containment & External Reproduction
- **Transactional Journal (`MNEMOSYNE II`):** SQLite WAL two-phase `PREPARED` -> `COMMITTED` journal ensuring zero duplicate committed effects across mid-flight crashes.
- **OS Containment (`TARTARUS`):** Linux `bwrap --ro-bind --unshare-net` + `prlimit` and Win32 Job Objects (`ProcessMemoryLimit` + `ActiveProcessLimit=1` + `KillOnClose`).
- **Four Separated Assurance Tiers:**
  - `LOCAL_PASS`: `PASS`
  - `HOSTED_REPRODUCTION_PASS`: `PASS` (public repo `invariantzkaedi/zkaedi-tetrakrator-anexartesia`, commit `1f882ca41b2431f85c1ee08aebb99333add2e775`, GitHub Actions run `47295386435` with Sigstore build-provenance attestation)
  - `OFF_HOST_HARDWARE_PASS`: `PENDING_SECOND_PHYSICAL_MACHINE`
  - `INDEPENDENT_AUDIT_PASS`: `PENDING_THIRD_PARTY_AUDIT`
