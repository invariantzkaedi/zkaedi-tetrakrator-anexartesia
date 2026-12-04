# ZKAEDI TETRAKRATOR v10.1 (SPHRAGIS) — Security & Trust Model

## 1. Separated Signing Authorities
- **Release Authority (`d2157ee73ce960ea`):** Stored exclusively in build-only release keystore (`build/keys/release/`). Signs `SHA256SUMS` release bundles ONLY. Prohibited from signing runtime compute receipts and never exposed to EXOUSIA HTTP handlers, MCP tools, or verification subprocesses.
- **Runtime Authority (`3778480be49a579c`):** Stored in runtime keyring (`build/keys/runtime/`), indexed publicly in `docs/security/TETRAKRATOR_V10_1_RUNTIME_TRUST_STORE.json`. Supports live key rotation (`ACTIVE` -> `ROTATED`) and immediate policy revocation (`REVOKED`).
- **Ephemeral Test Authority:** Disposable in-memory Ed25519 keypairs used strictly inside self-tests and authenticated semantic meta-verifiers.

## 2. Computational Attribution & Verification Boundaries
- **ALETHEIA I:** Strict backend allowlist (`zen5_cpu_ort`, `radeon_dml1`), HTTP `400` fail-closed rejection on spoofed/unsupported names, observed ORT/DXGI worker state + ORT node-level placement profiling.
- **ORTHOTES I:** Arbitrary-precision Python `int` for integers (never FP64 for large INT64 > 2^53), exact Python `bool`, 50-digit `Decimal` IEEE-754 float oracles across Identity, MatMul, Add, ReduceSum, Cast, TopK, and AporiaV5. Refuses to sign `VERIFIED*` when any contract fails.
- **MNEMOSYNE I:** Idempotent stateless public-key receipt verification separated cleanly from transactional SQLite WAL replay consumption (`PRIMARY KEY (issuer_key_id, request_nonce)` + freshness window).
- **Attestation Boundary:** Signatures bind receipt payload and content digests cryptographically and record runtime-observed execution metadata; they do NOT claim hardware TPM/TEE silicon attestation.
