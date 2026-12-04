# ZKAEDI ANEXARTESIA — Independent Reproduction Instructions

## 1. Verify Sealed Release Bundle Offline (Public Key Only)
```bash
cd reports/ANEXARTESIA_RELEASE
python ANEXARTESIA_VERIFY.py
openssl pkeyutl -verify -pubin -inkey RELEASE_PUBLIC_KEY.pem -rawin -in SHA256SUMS -sigfile SHA256SUMS.sig
sha256sum -c SHA256SUMS
```

## 2. Verify Public GitHub Repository & Hosted Provenance
- Repository: `invariantzkaedi/zkaedi-tetrakrator-anexartesia`
- Commit SHA: `1f882ca41b2431f85c1ee08aebb99333add2e775`
- Actions Run: `https://github.com/invariantzkaedi/zkaedi-tetrakrator-anexartesia/actions/runs/47295386435`
```bash
gh attestation verify hosted_ci_evidence/hosted-ci-provenance-summary/anexartesia_hosted_ci_summary.json --repo invariantzkaedi/zkaedi-tetrakrator-anexartesia
```

## 3. Re-Run Portable Source Reproduction Suite
```bash
python -m unittest tests.test_anexartesia_portable_ci -v
python tools/zkaedi_anexartesia_oracles.py --output-report build/orthotes_check.json
```
