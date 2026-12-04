# ZKAEDI TETRAKRATOR v10.1 — Runtime Key Rotation & Revocation Guide

1. **Routine Rotation:** Invoke `RuntimeKeyringManager(repo_root).rotate_key(reason="scheduled_rotation")`.
   - Previous active key transitions `ACTIVE` -> `ROTATED` in `TETRAKRATOR_V10_1_RUNTIME_TRUST_STORE.json`.
   - Prior receipts signed by the rotated key remain verifiable against the public trust store; newly minted receipts use the new active key.
2. **Emergency Revocation:** Invoke `RuntimeKeyringManager(repo_root).revoke_key(key_id, reason="compromise_suspected")`.
   - Compromised key transitions to `REVOKED` and a replacement `ACTIVE` runtime key is generated automatically.
   - `verify_compute_receipt(..., trust_store=...)` and `DurableReceiptConsumer.consume(...)` reject all receipts from the revoked `key_id` immediately.
3. **Invariant Check:** Call `RuntimeKeyringManager(repo_root).verify_role_separation(release_public_pem)` to assert zero overlap with Release Key `d2157ee73ce960ea`.
