# ZKAEDI TETRAKRATOR v10.1 — ANEXARTESIA External Independence Artifact

This public-key-only repository contains the frozen **SPHRAGIS v10.1** signed release bundle (`24` files) plus portable source-based cryptographic, rollback, crash-recovery, numerical (GNU MPFR 4.2.2 / GCC / Clang), and OS-containment verification modules.

- **Zero Secrets:** Exported via explicit file allowlist with fail-closed zero-secret & zero-personal-path scanning. Production release keys never leave the offline build keystore and are never present in GitHub Actions runners.
- **Pinned Release Public Key ID:** `d2157ee73ce960ea` (`SHA-256: e36796b8ee7a9fcffcc05c44ef6f8153728d4fb51d4b88cc5fffcf6baaf88112`)

## Quick Independent Verification
```bash
cd reports/TETRAKRATOR_V10_1_RELEASE
python TETRAKRATOR_V10_1_VERIFY.py
python TETRAKRATOR_V10_1_EXTERNAL_AUDITOR.py --bundle-only
openssl pkeyutl -verify -pubin -inkey RELEASE_PUBLIC_KEY.pem -rawin -in SHA256SUMS -sigfile SHA256SUMS.sig
```
