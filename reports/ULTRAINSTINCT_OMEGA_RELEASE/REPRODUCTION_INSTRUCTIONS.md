# ZKAEDI ULTRAINSTINCT OMEGA (IX) Reproduction Instructions

## Pinned Release Key Fingerprint
- `RELEASE_PUBLIC_KEY.pem` SHA-256: `e36796b8ee7a9fcffcc05c44ef6f8153728d4fb51d4b88cc5fffcf6baaf88112` (`key_id: d2157ee73ce960ea`)

## Scope: 4-OS Hosted CPU CI (`G10`) vs Local RTX 5070 Championship (`G03`-`G08`)
- **Hosted CI (`ubuntu-latest`, `ubuntu-24.04-arm`, `windows-latest`, `macos-latest`)** verifies:
  - Deterministic ZCC WASM32 binary header + parity vectors.
  - `LOGOS OMEGA`, `APODEIXIS IX`, `MNEMOSYNE OMEGA`, `CHRONOS` stale-cache mutation audit (`50/50`), `AUTOGENESIS CEGIS` quarantine (`4/4`), `APORIA` (`1,000`), and `NEMESIS` (`100,000`).
  - Standalone `-O -B` Ed25519 + 100% receipt Merkle tree + relative-path hygiene + `4/4` tamper rejection via `tools/ULTRAINSTINCT_INDEPENDENT_VERIFIER.py`.

## Local Reproduction Sequence
```powershell
.\.venv-win\Scripts\python.exe tools\zkaedi_ultrainstinct_stage0.py
.\.venv-win\Scripts\python.exe tools\zkaedi_ultrainstinct_championship.py `
  --studio-bin <PATH_TO_STUDIO_BIN> --model-small <1.5B_GGUF> --model-large <7B_GGUF>
.\.venv-win\Scripts\python.exe tools\zkaedi_ultrainstinct_seal.py
.\.venv-win\Scripts\python.exe -O -B tools\ULTRAINSTINCT_INDEPENDENT_VERIFIER.py --release-dir reports/ULTRAINSTINCT_OMEGA_RELEASE --repo-root .
```
