# ZKAEDI EXOMARTYRIA — Offline Verification Guide (Public Key Only)

Run inside this release bundle (or extracted External Auditor Kit):

```bash
python AUDIT_NOW.py
# Or manually:
python EXOMARTYRIA_VERIFY.py
openssl pkeyutl -verify -pubin -inkey RELEASE_PUBLIC_KEY.pem -rawin -in SHA256SUMS -sigfile SHA256SUMS.sig
sha256sum -c SHA256SUMS
```

Expected pinned public key fingerprint:
- Key ID: `d2157ee73ce960ea`
- SPKI PEM SHA-256: `e36796b8ee7a9fcffcc05c44ef6f8153728d4fb51d4b88cc5fffcf6baaf88112`
