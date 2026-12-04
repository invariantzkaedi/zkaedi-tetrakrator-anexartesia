# ZKAEDI APODOSIS v11.0.0 — Security Model

- **Offline Root Key Authority (`KLEIDOKRATOR`):** Key ID `ec00ba4a10dd4858` resides strictly in local root custody (`docs/security/KLEIDOKRATOR_OFFLINE_ROOT_PUBLIC_KEY.pem` public anchor only). Signs time-bounded delegations and CRLs (`KLEIDOKRATOR_REVOCATIONS.json`).
- **Release Signing Authority:** Key ID `d2157ee73ce960ea` signs release manifests and `DIADOCHOS_SUCCESSION_CHAIN.sig` under active root delegation. Zero private keys appear in bundles, repos, logs, or error strings.
- **Algorithm Agility:** `Ed25519-RFC8032-V1` (mandatory cross-platform) + `ML-DSA-65-FIPS204-V1` (verified where supported).
- **HTTP Containment (`TARTARUS V`):** Loopback bind enforcement, socket timeout + absolute deadline (`408`), incomplete-body rejection, duplicate `Content-Length` + `Transfer-Encoding` rejection, `Host`/`Origin` DNS-rebinding/CSRF guards (`403`), capability token enforcement, strict `application/json` (`415`), duplicate key / nesting depth `<= 32` / non-finite / unknown-field rejection (`400`), `4 MiB` limit (`413`), concurrency cap (`503`), rate limit (`429`), secret redaction, and `-O -B` safe runtime checks.
- **Provenance Binding:** Source commit `b29049538ec3e5ca32ad23d2d2606c09b6ca8514` / hosted CI run `47332767330` with Sigstore OIDC attestation.
