# ZKAEDI TETRAKRATOR v10.0 -> v10.1 (SPHRAGIS) Migration Guide

- **API Backends:** `/v1/compute/execute` and `/v1/compute/verified` accept ONLY `zen5_cpu_ort` and `radeon_dml1`. Legacy calls omitting `backend` default to `radeon_dml1`. Spoofed/unsupported values return HTTP `400`.
- **Verified Operations:** `/v1/compute/verified` now accepts `op` in `["Identity", "MatMul", "Add", "ReduceSum", "Cast"]`.
- **Verification vs Replay Consumption:** `POST /v1/receipts/verify` defaults to stateless idempotent verification (`consume: false`). Pass `consume: true` (or `enforce_replay_guard: true`) to record `(issuer_key_id, request_nonce)` atomically in SQLite WAL.
- **Snapshots:** `AKINESIA` snapshots no longer bundle `.sphragis_key` or `*.key` files and verify via `RELEASE_PUBLIC_KEY.pem` inside an isolated `-I -B` subprocess.
