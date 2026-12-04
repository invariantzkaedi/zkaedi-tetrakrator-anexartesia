# Migration Guide: EXOMARTYRIA v10.2 -> APODOSIS v11.0.0

- Verify `v10.2-exomartyria` legacy note in `DIADOCHOS_SUCCESSION_CHAIN.json` (`LEGACY_MUTATED_VIA_CLOBBER`, pre-clobber original assets marked `UNAVAILABLE_NOT_RECONSTRUCTED`).
- Switch release automation to `tools/zkaedi_apodosis_publish.py --publish --tag vX.Y.Z-apodosis` (immutable tag creation only).
- Enable `Content-Type: application/json`, valid loopback `Host`, and valid `X-Zkaedi-Capability` headers when calling `TetrakratorComputeServer` endpoints.
- Verify offline release bundles with `python -O -B AUDIT_NOW.py` and verify external submissions with `python -O -B APODOSIS_EXTERNAL_AUDITOR.py --verify-external-submission <path.json>`.
