/* ================================================================ */
/* ZCC CRYPTOGRAPHIC SUBSTRATE: NIST FIPS 204 ML-DSA-65             */
/* ================================================================ */
/* File: include/zcc_mldsa.h                                        */
/* Description: Native C99 implementation of FIPS 204 ML-DSA-65     */
/*              (NIST Category 3 stateless lattice digital          */
/*              signatures), supporting pure context-separated,     */
/*              deterministic, randomized, internal, and externalMu   */
/*              signing and verification.                           */
/* ================================================================ */

#ifndef ZCC_MLDSA_H
#define ZCC_MLDSA_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define MLDSA65_Q              8380417
#define MLDSA65_N              256
#define MLDSA65_D              13
#define MLDSA65_K              6
#define MLDSA65_L              5
#define MLDSA65_ETA            4
#define MLDSA65_TAU            49
#define MLDSA65_BETA           196
#define MLDSA65_GAMMA1         (1 << 19)
#define MLDSA65_GAMMA2         261888
#define MLDSA65_OMEGA          55
#define MLDSA65_CTILDEBYTES    48
#define MLDSA65_SEEDBYTES      32
#define MLDSA65_RNDBYTES       32
#define MLDSA65_TRBYTES        64
#define MLDSA65_CRHBYTES       64
#define MLDSA65_PUBLICKEYBYTES 1952
#define MLDSA65_SECRETKEYBYTES 4032
#define MLDSA65_SIGBYTES       3309
#define MLDSA65_MAX_CTX_LEN    255

int zcc_mldsa65_keygen(uint8_t pk[MLDSA65_PUBLICKEYBYTES],
                       uint8_t sk[MLDSA65_SECRETKEYBYTES]);

int zcc_mldsa65_keygen_derand(uint8_t pk[MLDSA65_PUBLICKEYBYTES],
                              uint8_t sk[MLDSA65_SECRETKEYBYTES],
                              const uint8_t xi[MLDSA65_SEEDBYTES]);

int zcc_mldsa65_sign(uint8_t sig[MLDSA65_SIGBYTES],
                     const uint8_t *msg,
                     size_t msg_len,
                     const uint8_t sk[MLDSA65_SECRETKEYBYTES],
                     int deterministic);

int zcc_mldsa65_sign_context(uint8_t sig[MLDSA65_SIGBYTES],
                             const uint8_t *msg,
                             size_t msg_len,
                             const uint8_t *ctx,
                             size_t ctx_len,
                             const uint8_t sk[MLDSA65_SECRETKEYBYTES],
                             int deterministic);

int zcc_mldsa65_sign_context_rnd(uint8_t sig[MLDSA65_SIGBYTES],
                                 const uint8_t *msg,
                                 size_t msg_len,
                                 const uint8_t *ctx,
                                 size_t ctx_len,
                                 const uint8_t sk[MLDSA65_SECRETKEYBYTES],
                                 const uint8_t rnd[MLDSA65_RNDBYTES]);

int zcc_mldsa65_sign_internal(uint8_t sig[MLDSA65_SIGBYTES],
                              const uint8_t *msg,
                              size_t msg_len,
                              const uint8_t sk[MLDSA65_SECRETKEYBYTES],
                              const uint8_t rnd[MLDSA65_RNDBYTES]);

int zcc_mldsa65_sign_extmu(uint8_t sig[MLDSA65_SIGBYTES],
                           const uint8_t mu[MLDSA65_CRHBYTES],
                           const uint8_t sk[MLDSA65_SECRETKEYBYTES],
                           const uint8_t rnd[MLDSA65_RNDBYTES]);

int zcc_mldsa65_verify(const uint8_t sig[MLDSA65_SIGBYTES],
                       const uint8_t *msg,
                       size_t msg_len,
                       const uint8_t pk[MLDSA65_PUBLICKEYBYTES]);

int zcc_mldsa65_verify_context(const uint8_t sig[MLDSA65_SIGBYTES],
                               const uint8_t *msg,
                               size_t msg_len,
                               const uint8_t *ctx,
                               size_t ctx_len,
                               const uint8_t pk[MLDSA65_PUBLICKEYBYTES]);

int zcc_mldsa65_verify_internal(const uint8_t sig[MLDSA65_SIGBYTES],
                                const uint8_t *msg,
                                size_t msg_len,
                                const uint8_t pk[MLDSA65_PUBLICKEYBYTES]);

int zcc_mldsa65_verify_extmu(const uint8_t sig[MLDSA65_SIGBYTES],
                             const uint8_t mu[MLDSA65_CRHBYTES],
                             const uint8_t pk[MLDSA65_PUBLICKEYBYTES]);

#ifdef __cplusplus
}
#endif

#endif /* ZCC_MLDSA_H */
