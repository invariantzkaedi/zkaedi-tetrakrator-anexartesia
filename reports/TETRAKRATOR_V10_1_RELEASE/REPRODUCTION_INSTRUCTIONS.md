# ZKAEDI TETRAKRATOR v10.1 (SPHRAGIS) — Independent Reproduction Instructions

## Portable Bundle Verification (Public Key Only, Works Standalone)
From inside `TETRAKRATOR_V10_1_RELEASE/`:
```bash
python TETRAKRATOR_V10_1_VERIFY.py
python TETRAKRATOR_V10_1_EXTERNAL_AUDITOR.py --bundle-only
openssl pkeyutl -verify -pubin -inkey RELEASE_PUBLIC_KEY.pem -rawin -in SHA256SUMS -sigfile SHA256SUMS.sig
```

## Full Repository Verification (Local Hardware)
```bash
python tools/zkaedi_cli.py stop-gate
python tools/zkaedi_tetrakrator_v10_1_campaigns.py
python tools/zkaedi_tetrakrator_v10_1_seal.py
python tools/zkaedi_tetrakrator_snapshot.py --verify-snapshot
python tools/zkaedi_tetrakrator_mcp.py --smoke
python tools/TETRAKRATOR_V10_1_VERIFY.py
python tools/TETRAKRATOR_V10_1_EXTERNAL_AUDITOR.py
```
