# ZKAEDI APODEIXIS OMEGA (v12.0.0) Reproduction Instructions

## Externally Trusted Public Key Root (`SPHRAGIS XIII`)
- `RELEASE_PUBLIC_KEY.pem` SHA-256: `e36796b8ee7a9fcffcc05c44ef6f8153728d4fb51d4b88cc5fffcf6baaf88112` (`key_id: d2157ee73ce960ea`)

## Standalone Bundle Audit (`HOLOMERIA XII` + `-O -B` Verifier)
```bash
python3 -O -B AUDIT_NOW.py --trusted-key-fingerprint e36796b8ee7a9fcffcc05c44ef6f8153728d4fb51d4b88cc5fffcf6baaf88112
python3 -O -B -W error::ResourceWarning -m unittest tests.test_apodeixis_v12_contracts tests.test_apodeixis_v12_portable_ci -v
```

## Full Local Reproduction Sequence
```powershell
.\.venv-win\Scripts\python.exe tools\zkaedi_apodeixis_stage0.py `
  --studio-bin <PATH_TO_STUDIO_BIN> --model-small <1.5B_GGUF> --model-large <7B_GGUF>
.\.venv-win\Scripts\python.exe tools\zkaedi_apodeixis_championship.py `
  --studio-bin <PATH_TO_STUDIO_BIN> --model-small <1.5B_GGUF> --model-large <7B_GGUF>
.\.venv-win\Scripts\python.exe tools\zkaedi_apodeixis_seal.py
.\.venv-win\Scripts\python.exe -O -B tools\APODEIXIS_INDEPENDENT_VERIFIER.py --release-dir reports/APODEIXIS_OMEGA_V12_RELEASE --trusted-key-fingerprint e36796b8ee7a9fcffcc05c44ef6f8153728d4fb51d4b88cc5fffcf6baaf88112 --repo-root .
```
