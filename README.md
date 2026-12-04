# ZKAEDI EXOMARTYRIA — Public-Key-Only Verifiable Release

This public-key-only repository contains frozen **SPHRAGIS v10.1**, frozen **ANEXARTESIA**, and the **ZKAEDI EXOMARTYRIA** portable source, cross-architecture (`x86_64` Linux, `aarch64` Linux ARM64, `x86_64` Windows), durable group-commit, external CPython `v3.12.8` IEEE-754 + GNU MPFR verification, and Node-24 SHA-pinned GitHub Actions provenance infrastructure.

- **Zero Secrets:** Exported strictly by explicit allowlist with fail-closed zero-secret & zero-personal-path scanning.
- **Pinned Release Public Key ID:** `d2157ee73ce960ea` (`SHA-256: e36796b8ee7a9fcffcc05c44ef6f8153728d4fb51d4b88cc5fffcf6baaf88112`)

## Quick Independent Verification
```bash
cd reports/ANEXARTESIA_RELEASE
python ANEXARTESIA_VERIFY.py
openssl pkeyutl -verify -pubin -inkey RELEASE_PUBLIC_KEY.pem -rawin -in SHA256SUMS -sigfile SHA256SUMS.sig
```
