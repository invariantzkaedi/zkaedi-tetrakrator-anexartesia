# ZKAEDI PANTOGNOSIS OMEGA (v10.0.0) Reproduction Instructions

## Externally Trusted Public Key Root (`SPHRAGIS X` / `XI`)
- `RELEASE_PUBLIC_KEY.pem` SHA-256: `e36796b8ee7a9fcffcc05c44ef6f8153728d4fb51d4b88cc5fffcf6baaf88112` (`key_id: d2157ee73ce960ea`)

## Standalone Bundle Audit
```bash
python3 -O -B AUDIT_NOW.py --trusted-key-fingerprint e36796b8ee7a9fcffcc05c44ef6f8153728d4fb51d4b88cc5fffcf6baaf88112
python3 -O -B -W error::ResourceWarning -m unittest tests.test_pantognosis_portable_ci -v
```

## Full Local Reproduction Sequence
```powershell
.\.venv-win\Scripts\python.exe tools\zkaedi_pantognosis_stage0.py
.\.venv-win\Scripts\python.exe tools\zkaedi_pantognosis_championship.py `
  --studio-bin <PATH_TO_STUDIO_BIN> --model-small <1.5B_GGUF> --model-large <7B_GGUF>
.\.venv-win\Scripts\python.exe tools\zkaedi_pantognosis_seal.py
.\.venv-win\Scripts\python.exe -O -B tools\PANTOGNOSIS_INDEPENDENT_VERIFIER.py --release-dir reports/PANTOGNOSIS_OMEGA_RELEASE --trusted-key-fingerprint e36796b8ee7a9fcffcc05c44ef6f8153728d4fb51d4b88cc5fffcf6baaf88112 --repo-root .
```
