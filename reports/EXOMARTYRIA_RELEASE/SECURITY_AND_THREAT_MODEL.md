# ZKAEDI EXOMARTYRIA — Security & Threat Model

## 1. Key Hierarchy & External Trust Anchor
- **Release Authority (`d2157ee73ce960ea`, SPKI PEM SHA-256 `e36796b8ee7a9fcffcc05c44ef6f8153728d4fb51d4b88cc5fffcf6baaf88112`):** Signs release `SHA256SUMS` manifests only. Never exported in public bundles or CI runners.
- **Delegated Operational Signing (`CHRONOS II`):** Offline root issues time-bounded delegation certificates verified alongside monotonic hash-chained SQLite WAL trust-store epochs (`ACTIVE`, `RETIRED`, `REVOKED`, `COMPROMISED`, `UNKNOWN`).
- **Sigstore External Provenance (`SPHRAGIS III`):** Hosted CI provenance summary bound via `actions/attest-build-provenance` (OIDC issuer `https://token.actions.githubusercontent.com`, repository `invariantzkaedi/zkaedi-tetrakrator-anexartesia`).

## 2. Persistence & Recovery Failure Model
- **Group Commit (`METRON IV`):** Preserves `PRAGMA journal_mode=WAL` and `PRAGMA synchronous=FULL` (`2`). Bounded backpressure queue rejects overflow rather than dropping receipts; waiters are signaled strictly post-`COMMIT`.
- **Abrupt Process Termination (`MNEMOSYNE III`):** Tested across `10,000` real `fork() + kill(pid, SIGKILL)` trials and Windows `TerminateProcess` subprocess kills across `BEFORE_COMMIT`, `DURING_COMMIT`, and `AFTER_COMMIT_BEFORE_ACK`.
- **Explicit Boundary:** Physical power-loss testing (controller write-cache lying / unexpected power cut) is a separate failure model and remains `NOT_RUN`.
