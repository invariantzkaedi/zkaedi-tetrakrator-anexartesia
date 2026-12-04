# Reproduction Instructions — ZKAEDI APODOSIS v11.0.0

```bash
# 1. Verify sealed release offline under optimized Python (-O -B)
python -O -B APODOSIS_INDEPENDENT_VERIFIER.py
python -O -B auditor_handoff/AUDIT_NOW.py

# 2. Reproduce AUTOGENESIS III deterministic C99 rebuilds & TARTARUS V containment in clean venv
python -m venv .venv_repro && .venv_repro/bin/python -O -B tests/test_apodosis_portable_ci.py

# 3. Verify Sigstore OIDC provenance attestation out-of-band
gh attestation verify APODOSIS_EXTERNAL_AUDITOR_KIT.zip --repo invariantzkaedi/zkaedi-tetrakrator-anexartesia
```
