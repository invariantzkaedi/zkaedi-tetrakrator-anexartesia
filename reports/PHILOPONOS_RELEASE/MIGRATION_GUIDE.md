# ZKAEDI PHILOPONOS VII Migration Guide

## Upgrading from APODOSIS v11.0.0 & PYKNOSIS VI.1 / APORIA VI.1
1. **Stage 0 Immutable Freeze**: `tools/zkaedi_aporia6_engine.py` and `reports/APORIA6_*` remain frozen.
2. **Benchmark Hygiene**: `hold_80` and `fresh_60` are reclassified as `EXPOSED_DEV_ABLATION`.
   Unseen evaluation moves exclusively to the sealed 200-task `ANAGNORISIS_200Q_SEALED.json` benchmark.
3. **Calibrator Upgrade (`AtaraxiaCalibratorV7`)**:
   - Replaces collapsed `alpha=0.0` strata with Agresti-Coull Wilson-center posterior means (`z=1.96`)
     and one-sided 90% Wilson Lower Confidence Bounds (`z=1.28155`), fitted strictly on `TELEIOS_DEV_80Q`.
4. **Adaptive Context (`PYKNOSIS VII`) & Joint Allocator (`PHRONESIS`)**:
   - Dynamic `(128, 256, 512, 1024)` char budgets and `(m, c, k)` expected-cost selection.
5. **Separate Abstention & Selective Risk Accounting**:
   - Unconditional accuracy counts all abstentions as wrong (`0`); coverage and selective risk are reported separately.
