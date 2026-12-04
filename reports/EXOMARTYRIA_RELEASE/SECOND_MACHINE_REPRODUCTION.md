# ZKAEDI EXOMARTYRIA — Independent Second-Machine Reproduction Guide

To transition `HETEROSILICON` from `PENDING` to verified on an independent physical host:

1. Clone the public public-key-only repository cleanly on a second physical machine:
   ```bash
   git clone https://github.com/invariantzkaedi/zkaedi-tetrakrator-anexartesia.git
   cd zkaedi-tetrakrator-anexartesia
   git checkout 828eec5bc91170e72b6fa5cf553e2dc037243907
   ```
2. Verify frozen signed bundles and external CPython + GNU MPFR `4.2.2` numerical checks:
   ```bash
   python -m unittest tests.test_anexartesia_portable_ci tests.test_exomartyria_portable_ci -v
   python tools/zkaedi_exomartyria_orthotes.py --output-report build/repro_orthotes3.json
   ```
3. Verify hosted CI artifact attestation out-of-band:
   ```bash
   gh attestation verify hosted_ci_evidence/exomartyria-provenance-summary/exomartyria_hosted_ci_summary.json --repo invariantzkaedi/zkaedi-tetrakrator-anexartesia
   ```
4. If executing hardware-accelerated DirectML / CUDA / NPU workloads on physical silicon, attach native driver telemetry and hardware digests alongside `EXOMARTYRIA_VERIFY.py`.
