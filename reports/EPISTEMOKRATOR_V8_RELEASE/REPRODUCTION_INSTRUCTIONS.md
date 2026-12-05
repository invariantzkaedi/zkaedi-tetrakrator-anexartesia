# ZKAEDI EPISTEMOKRATOR VIII Reproduction Instructions

## Scope: Hosted CPU CI (`G10`) vs. Sequential RTX 5070 Qualification (`G03`–`G08`)
- **4-OS Hosted CI (`ubuntu-latest`, `ubuntu-24.04-arm`, `windows-latest`, `macos-latest`)** verifies:
  - `ATARAXIA VIII` boundary & `NaN`/`+-inf`/`None`/bad-type guards (`G02`).
  - `APODEIXIS VIII` claim-level receipts & `ALETHEIA VIII` semantic mutations (`G09`).
  - `APORIA VIII` 1,000 worst-case synthetic unanswerables (`G04`) & `NEMESIS VIII` 10,000 poisoned payloads (`G05`).
  - Standalone Ed25519 + SHA256SUMS + tamper rejection via `python -O -B tools/EPISTEMOKRATOR_INDEPENDENT_VERIFIER.py` (`G11`).
  - **Hosted CI does NOT run GGUF LLM GPU inference.**

## Local Sequential RTX 5070 Qualification (`ANAGNORISIS VIII` 1000Q)
```powershell
.\.venv-win\Scripts\python.exe tools\zkaedi_epistemokrator_stage0.py
.\.venv-win\Scripts\python.exe tools\zkaedi_epistemokrator_gpu_runner.py `
  --studio-bin <PATH_TO_STUDIO_BIN> --model-small <1.5B_GGUF> --model-large <7B_GGUF>
.\.venv-win\Scripts\python.exe tools\zkaedi_epistemokrator_seal.py
```
