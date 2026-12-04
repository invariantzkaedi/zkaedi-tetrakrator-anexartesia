# ZKAEDI APODOSIS v11.0.0 — External Auditor Protocol

1. Obtain `APODOSIS_EXTERNAL_AUDITOR_KIT.zip`, `SHA256SUMS`, `SHA256SUMS.sig`, `RELEASE_PUBLIC_KEY.pem`, and `KLEIDOKRATOR_TRUST_ANCHORS.json` directly from the immutable `v11.0.0-apodosis` release or CI artifact.
2. Run `python -O -B AUDIT_NOW.py` inside the unpacked directory (`exit 0`, all 16 checks + `18/18` NEMESIS V mutations caught).
3. Verify external physical hardware (`HETEROSILICON II`) or third-party audit (`TELEIOS II`) reports by submitting a signed attestation JSON conforming to `EXTERNAL_EVIDENCE_SCHEMA.json` and validating with `python -O -B APODOSIS_EXTERNAL_AUDITOR.py --verify-external-submission <path.json>`.
