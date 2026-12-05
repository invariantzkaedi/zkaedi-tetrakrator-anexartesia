# ZKAEDI PHILOPONOS VII Reproduction Instructions

## Scope Distinction: CPU CI vs. Local RTX 5070 GPU Qualification
- **4-OS Hosted CI (`ubuntu-latest`, `ubuntu-24.04-arm`, `windows-latest`, `macos-latest`)** verifies:
  - Deterministic zero-GPU subsystems (`PYKNOSIS VII`, `ATARAXIA`, `PHRONESIS`, `ALETHEIA VII`, `NEMESIS VII`).
  - `T02` oracle-field mutation invariance, `T07` replay determinism, `T08` statistical validity.
  - Standalone Ed25519 + SHA-256 + tamper verification via `python -O -B tools/PHILOPONOS_INDEPENDENT_VERIFIER.py`.
  - **Hosted CPU CI does NOT run GGUF LLM GPU inference.**

## Standalone Offline Bundle Verification (`T12`)
```bash
python -O -B tools/PHILOPONOS_INDEPENDENT_VERIFIER.py --release-dir reports/PHILOPONOS_RELEASE
```

## Local Sequential RTX 5070 GPU Qualification (`T01`–`T09`, `T11`)
Requires `zcc_gpu_lora_studio_linux`, `zkaedi-prime-dpo-q4_k_m.gguf` (1.5B), and `zcc-mini-v7-q4_k_m.gguf` (7B):
```powershell
.\.venv-win\Scripts\python.exe tools\zkaedi_philoponos_stage0.py
.\.venv-win\Scripts\python.exe tools\zkaedi_philoponos_gpu_runner.py `
  --studio-bin <PATH_TO_STUDIO_BIN> --model-small <1.5B_GGUF> --model-large <7B_GGUF>
.\.venv-win\Scripts\python.exe tools\zkaedi_philoponos_seal.py
```
