/* SPDX-License-Identifier: MIT */
#include "include/zcc_pqc_sdk.h"
#include "include/zcc_mlkem.h"
#include "include/zcc_mldsa.h"
#include "include/zcc_wots.h"
#include "include/zta_core.h"
#include "include/zcc_pqc_util.h"
#include "src/crypto/fhe_encrypted_ssa.h"

#include <ctype.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int zcc_pqc_algorithm_info(zcc_pqc_alg_t alg, zcc_pqc_alg_info_t *out) {
    if (!out) return -1;
    memset(out, 0, sizeof(*out));
    out->alg = alg;
    switch (alg) {
        case ZCC_ALG_ML_KEM_512:
            out->name = "ML-KEM-512";
            out->standard = "NIST FIPS 203";
            out->nist_category = 1;
            out->public_key_bytes = MLKEM512_PUBLICKEYBYTES;
            out->secret_key_bytes = MLKEM512_SECRETKEYBYTES;
            out->ciphertext_or_sig_bytes = MLKEM512_CIPHERTEXTBYTES;
            out->shared_secret_bytes = MLKEM512_BYTES;
            out->stateful_ots = false;
            out->maturity = ZCC_STATUS_VERIFIED;
            return 0;
        case ZCC_ALG_ML_KEM_768:
            out->name = "ML-KEM-768";
            out->standard = "NIST FIPS 203";
            out->nist_category = 3;
            out->public_key_bytes = MLKEM768_PUBLICKEYBYTES;
            out->secret_key_bytes = MLKEM768_SECRETKEYBYTES;
            out->ciphertext_or_sig_bytes = MLKEM768_CIPHERTEXTBYTES;
            out->shared_secret_bytes = MLKEM768_BYTES;
            out->stateful_ots = false;
            out->maturity = ZCC_STATUS_VERIFIED;
            return 0;
        case ZCC_ALG_ML_KEM_1024:
            out->name = "ML-KEM-1024";
            out->standard = "NIST FIPS 203";
            out->nist_category = 5;
            out->public_key_bytes = MLKEM1024_PUBLICKEYBYTES;
            out->secret_key_bytes = MLKEM1024_SECRETKEYBYTES;
            out->ciphertext_or_sig_bytes = MLKEM1024_CIPHERTEXTBYTES;
            out->shared_secret_bytes = MLKEM1024_BYTES;
            out->stateful_ots = false;
            out->maturity = ZCC_STATUS_VERIFIED;
            return 0;
        case ZCC_ALG_ML_DSA_65:
            out->name = "ML-DSA-65";
            out->standard = "NIST FIPS 204";
            out->nist_category = 3;
            out->public_key_bytes = MLDSA65_PUBLICKEYBYTES;
            out->secret_key_bytes = MLDSA65_SECRETKEYBYTES;
            out->ciphertext_or_sig_bytes = MLDSA65_SIGBYTES;
            out->shared_secret_bytes = 0;
            out->stateful_ots = false;
            out->maturity = ZCC_STATUS_VERIFIED;
            return 0;
        case ZCC_ALG_WOTS_PLUS_SHA256:
            out->name = "WOTS+-SHA256";
            out->standard = "RFC 8391 (Stateful OTS)";
            out->nist_category = 3;
            out->public_key_bytes = WOTS_LEN * WOTS_HASH_SZ;
            out->secret_key_bytes = WOTS_HASH_SZ;
            out->ciphertext_or_sig_bytes = sizeof(wots_signature_t);
            out->shared_secret_bytes = 0;
            out->stateful_ots = true;
            out->maturity = ZCC_STATUS_VERIFIED;
            return 0;
        case ZCC_ALG_ZTA1_HASH_LADDER:
            out->name = "ZTA-1-HashLadder";
            out->standard = "ZKAEDI ZTA-1 (RF UWB Hardware Deferred)";
            out->nist_category = 3;
            out->public_key_bytes = ZTA_HASH_SZ;
            out->secret_key_bytes = ZTA_HASH_SZ;
            out->ciphertext_or_sig_bytes = sizeof(zta_wire_packet_t);
            out->shared_secret_bytes = 0;
            out->stateful_ots = true;
            out->maturity = ZCC_STATUS_VERIFIED;
            return 0;
        case ZCC_ALG_BFV_FHE_N4096:
            out->name = "BFV-RLWE-N4096-Q60";
            out->standard = "HomomorphicEncryption.org 128-bit bound (Experimental)";
            out->nist_category = 1;
            out->public_key_bytes = sizeof(FheRelinKey);
            out->secret_key_bytes = sizeof(FheSecretKey);
            out->ciphertext_or_sig_bytes = sizeof(FheCiphertext);
            out->shared_secret_bytes = 0;
            out->stateful_ots = false;
            out->maturity = ZCC_STATUS_EXPERIMENTAL;
            return 0;
        default:
            return -1;
    }
}

void zcc_pqc_secure_destroy(void *ptr, size_t len) {
    zcc_pqc_secure_zero(ptr, len);
}

int zcc_pqc_policy_check(zcc_pqc_alg_t alg, uint32_t min_nist_category, bool allow_experimental) {
    zcc_pqc_alg_info_t info;
    if (zcc_pqc_algorithm_info(alg, &info) != 0) return -1;
    if (info.maturity == ZCC_STATUS_DEFERRED) return -2;
    if (info.maturity == ZCC_STATUS_EXPERIMENTAL && !allow_experimental) return -3;
    if (info.nist_category < min_nist_category) return -4;
    return 0;
}

int zcc_pqc_selftest(void) {
    uint8_t d[32], z[32], m[32], xi[32];
    for (int i = 0; i < 32; i++) {
        d[i] = (uint8_t)(i + 1);
        z[i] = (uint8_t)(i + 33);
        m[i] = (uint8_t)(i + 65);
        xi[i] = (uint8_t)(i + 97);
    }

    /* 1. ML-KEM-512 / 768 / 1024 deterministic self-test */
    const zcc_mlkem_param_t params[3] = { ZCC_MLKEM_512, ZCC_MLKEM_768, ZCC_MLKEM_1024 };
    const size_t pk_lens[3] = { MLKEM512_PUBLICKEYBYTES, MLKEM768_PUBLICKEYBYTES, MLKEM1024_PUBLICKEYBYTES };
    const size_t sk_lens[3] = { MLKEM512_SECRETKEYBYTES, MLKEM768_SECRETKEYBYTES, MLKEM1024_SECRETKEYBYTES };

    for (int idx = 0; idx < 3; idx++) {
        uint8_t pk[MLKEM1024_PUBLICKEYBYTES];
        uint8_t sk[MLKEM1024_SECRETKEYBYTES];
        uint8_t ct[MLKEM1024_CIPHERTEXTBYTES];
        uint8_t ss1[32], ss2[32];
        if (zcc_mlkem_keygen_derand(params[idx], pk, sk, d, z) != 0) return -1;
        if (zcc_mlkem_validate_pk(params[idx], pk, pk_lens[idx]) != 0) return -2;
        if (zcc_mlkem_validate_sk(params[idx], sk, sk_lens[idx]) != 0) return -3;
        if (zcc_mlkem_encaps_derand(params[idx], ct, ss1, pk, m) != 0) return -4;
        if (zcc_mlkem_decaps(params[idx], ss2, ct, sk) != 0) return -5;
        if (zcc_ct_memcmp(ss1, ss2, 32) != 0) return -6;
        zcc_pqc_secure_destroy(sk, sizeof(sk));
        zcc_pqc_secure_destroy(ss1, sizeof(ss1));
        zcc_pqc_secure_destroy(ss2, sizeof(ss2));
    }

    /* 2. ML-DSA-65 deterministic sign/verify self-test */
    uint8_t *dsa_pk = (uint8_t *)calloc(1, MLDSA65_PUBLICKEYBYTES);
    uint8_t *dsa_sk = (uint8_t *)calloc(1, MLDSA65_SECRETKEYBYTES);
    uint8_t *dsa_sig = (uint8_t *)calloc(1, MLDSA65_SIGBYTES);
    if (!dsa_pk || !dsa_sk || !dsa_sig) {
        free(dsa_pk); free(dsa_sk); free(dsa_sig);
        return -7;
    }
    int dsa_ok = 0;
    const uint8_t msg[] = "ZKAEDI-SELFTEST";
    if (zcc_mldsa65_keygen_derand(dsa_pk, dsa_sk, xi) == 0 &&
        zcc_mldsa65_sign(dsa_sig, msg, sizeof(msg) - 1U, dsa_sk, 1) == 0 &&
        zcc_mldsa65_verify(dsa_sig, msg, sizeof(msg) - 1U, dsa_pk) == 0) {
        dsa_sig[100] ^= 0x01;
        if (zcc_mldsa65_verify(dsa_sig, msg, sizeof(msg) - 1U, dsa_pk) != 0) {
            dsa_ok = 1;
        }
    }
    zcc_pqc_secure_destroy(dsa_sk, MLDSA65_SECRETKEYBYTES);
    free(dsa_pk); free(dsa_sk); free(dsa_sig);
    if (!dsa_ok) return -8;

    /* 3. SHA-256 KAT self-test */
    static const uint8_t exp_abc[32] = {
        0xba,0x78,0x16,0xbf,0x8f,0x01,0xcf,0xea,0x41,0x41,0x40,0xde,0x5d,0xae,0x22,0x23,
        0xb0,0x03,0x61,0xa3,0x96,0x17,0x7a,0x9c,0xb4,0x10,0xff,0x61,0xf2,0x00,0x15,0xad
    };
    uint8_t h[32];
    zcc_sha256((const uint8_t *)"abc", 3, h);
    if (zcc_ct_memcmp(h, exp_abc, 32) != 0) return -9;

    return 0;
}

/* Streaming SHA-256 over a file (used by zcc_pqc_evidence_verify) */
typedef struct {
    uint32_t state[8];
    uint64_t total_bits;
    uint8_t  buf[64];
    size_t   buf_len;
} sdk_sha256_ctx_t;

static const uint32_t SDK_K256[64] = {
    0x428a2f98U, 0x71374491U, 0xb5c0fbcfU, 0xe9b5dba5U, 0x3956c25bU, 0x59f111f1U, 0x923f82a4U, 0xab1c5ed5U,
    0xd807aa98U, 0x12835b01U, 0x243185beU, 0x550c7dc3U, 0x72be5d74U, 0x80deb1feU, 0x9bdc06a7U, 0xc19bf174U,
    0xe49b69c1U, 0xefbe4786U, 0x0fc19dc6U, 0x240ca1ccU, 0x2de92c6fU, 0x4a7484aaU, 0x5cb0a9dcU, 0x76f988daU,
    0x983e5152U, 0xa831c66dU, 0xb00327c8U, 0xbf597fc7U, 0xc6e00bf3U, 0xd5a79147U, 0x06ca6351U, 0x14292967U,
    0x27b70a85U, 0x2e1b2138U, 0x4d2c6dfcU, 0x53380d13U, 0x650a7354U, 0x766a0abbU, 0x81c2c92eU, 0x92722c85U,
    0xa2bfe8a1U, 0xa81a664bU, 0xc24b8b70U, 0xc76c51a3U, 0xd192e819U, 0xd6990624U, 0xf40e3585U, 0x106aa070U,
    0x19a4c116U, 0x1e376c08U, 0x2748774cU, 0x34b0bcb5U, 0x391c0cb3U, 0x4ed8aa4aU, 0x5b9cca4fU, 0x682e6ff3U,
    0x748f82eeU, 0x78a5636fU, 0x84c87814U, 0x8cc70208U, 0x90befffaU, 0xa4506cebU, 0xbef9a3f7U, 0xc67178f2U
};

#define SDK_ROR(x, n) (((x) >> (n)) | ((x) << (32 - (n))))
static void sdk_sha256_block(uint32_t state[8], const uint8_t block[64]) {
    uint32_t W[64];
    for (int i = 0; i < 16; i++) {
        W[i] = ((uint32_t)block[i*4] << 24) | ((uint32_t)block[i*4+1] << 16) |
               ((uint32_t)block[i*4+2] << 8) | ((uint32_t)block[i*4+3]);
    }
    for (int i = 16; i < 64; i++) {
        uint32_t s0 = SDK_ROR(W[i-15], 7) ^ SDK_ROR(W[i-15], 18) ^ (W[i-15] >> 3);
        uint32_t s1 = SDK_ROR(W[i-2], 17) ^ SDK_ROR(W[i-2], 19) ^ (W[i-2] >> 10);
        W[i] = s1 + W[i-7] + s0 + W[i-16];
    }
    uint32_t a=state[0], b=state[1], c=state[2], d=state[3], e=state[4], f=state[5], g=state[6], h=state[7];
    for (int i = 0; i < 64; i++) {
        uint32_t ep1 = SDK_ROR(e, 6) ^ SDK_ROR(e, 11) ^ SDK_ROR(e, 25);
        uint32_t ch = (e & f) ^ ((~e) & g);
        uint32_t t1 = h + ep1 + ch + SDK_K256[i] + W[i];
        uint32_t ep0 = SDK_ROR(a, 2) ^ SDK_ROR(a, 13) ^ SDK_ROR(a, 22);
        uint32_t maj = (a & b) ^ (a & c) ^ (b & c);
        uint32_t t2 = ep0 + maj;
        h=g; g=f; f=e; e=d+t1; d=c; c=b; b=a; a=t1+t2;
    }
    state[0]+=a; state[1]+=b; state[2]+=c; state[3]+=d;
    state[4]+=e; state[5]+=f; state[6]+=g; state[7]+=h;
}

static int sdk_sha256_file_hex(const char *path, char hex_out[65]) {
    FILE *fp = fopen(path, "rb");
    if (!fp) return -1;
    sdk_sha256_ctx_t ctx;
    const uint32_t init[8] = {
        0x6a09e667U, 0xbb67ae85U, 0x3c6ef372U, 0xa54ff53aU,
        0x510e527fU, 0x9b05688cU, 0x1f83d9abU, 0x5be0cd19U
    };
    memcpy(ctx.state, init, sizeof(init));
    ctx.total_bits = 0;
    ctx.buf_len = 0;

    uint8_t chunk[4096];
    size_t n;
    while ((n = fread(chunk, 1, sizeof(chunk), fp)) > 0) {
        ctx.total_bits += (uint64_t)n * 8ULL;
        size_t off = 0;
        while (off < n) {
            size_t take = 64U - ctx.buf_len;
            if (take > (n - off)) take = n - off;
            memcpy(ctx.buf + ctx.buf_len, chunk + off, take);
            ctx.buf_len += take;
            off += take;
            if (ctx.buf_len == 64U) {
                sdk_sha256_block(ctx.state, ctx.buf);
                ctx.buf_len = 0;
            }
        }
    }
    fclose(fp);

    ctx.buf[ctx.buf_len++] = 0x80U;
    if (ctx.buf_len > 56U) {
        memset(ctx.buf + ctx.buf_len, 0, 64U - ctx.buf_len);
        sdk_sha256_block(ctx.state, ctx.buf);
        ctx.buf_len = 0;
    }
    memset(ctx.buf + ctx.buf_len, 0, 56U - ctx.buf_len);
    for (int i = 0; i < 8; i++) {
        ctx.buf[56 + i] = (uint8_t)(ctx.total_bits >> (56 - i * 8));
    }
    sdk_sha256_block(ctx.state, ctx.buf);

    static const char hx[] = "0123456789abcdef";
    for (int i = 0; i < 8; i++) {
        for (int b = 0; b < 4; b++) {
            uint8_t byte = (uint8_t)(ctx.state[i] >> (24 - b * 8));
            hex_out[(i * 4 + b) * 2 + 0] = hx[(byte >> 4) & 0x0FU];
            hex_out[(i * 4 + b) * 2 + 1] = hx[byte & 0x0FU];
        }
    }
    hex_out[64] = '\0';
    return 0;
}

int zcc_pqc_evidence_verify(const char *manifest_path) {
    if (!manifest_path) return -1;
    FILE *fp = fopen(manifest_path, "rb");
    if (!fp) return -1;
    if (fseek(fp, 0, SEEK_END) != 0) { fclose(fp); return -1; }
    long sz = ftell(fp);
    if (sz <= 0 || sz > 4L * 1024L * 1024L) { fclose(fp); return -1; }
    rewind(fp);
    char *text = (char *)calloc((size_t)sz + 1U, 1);
    if (!text) { fclose(fp); return -1; }
    if (fread(text, 1, (size_t)sz, fp) != (size_t)sz) {
        fclose(fp); free(text); return -1;
    }
    fclose(fp);

    /* Fail closed unless verified schema & status markers are present */
    if (!strstr(text, "\"schema\": \"ZKAEDI_KRYPTOKRATOR_CORRECTNESS_V1\"") ||
        !strstr(text, "\"overall_status\": \"VERIFIED\"")) {
        free(text);
        return -2;
    }

    /* Derive repo root = grandparent of KRYPTOKRATOR_RELEASE/CORRECTNESS_MANIFEST.json */
    char root_dir[512];
    snprintf(root_dir, sizeof(root_dir), "%s", manifest_path);
    char *slash = strrchr(root_dir, '/');
    if (!slash) slash = strrchr(root_dir, '\\');
    if (slash) {
        *slash = '\0';
        char *slash2 = strrchr(root_dir, '/');
        if (!slash2) slash2 = strrchr(root_dir, '\\');
        if (slash2) *slash2 = '\0';
        else snprintf(root_dir, sizeof(root_dir), ".");
    } else {
        snprintf(root_dir, sizeof(root_dir), ".");
    }

    const char *sec = strstr(text, "\"source_sha256\"");
    if (!sec) { free(text); return -3; }
    const char *brace = strchr(sec, '{');
    const char *end_brace = brace ? strchr(brace, '}') : NULL;
    if (!brace || !end_brace) { free(text); return -3; }

    int checked = 0;
    const char *p = brace + 1;
    while (p < end_brace) {
        const char *q1 = strchr(p, '"');
        if (!q1 || q1 >= end_brace) break;
        const char *q2 = strchr(q1 + 1, '"');
        if (!q2 || q2 >= end_brace) { free(text); return -4; }
        const char *colon = strchr(q2 + 1, ':');
        if (!colon || colon >= end_brace) { free(text); return -4; }
        const char *q3 = strchr(colon + 1, '"');
        const char *q4 = q3 ? strchr(q3 + 1, '"') : NULL;
        if (!q3 || !q4 || q4 >= end_brace || (q4 - (q3 + 1)) != 64) {
            free(text);
            return -4;
        }

        size_t rel_len = (size_t)(q2 - (q1 + 1));
        if (rel_len == 0 || rel_len >= 256) {
            free(text);
            return -4;
        }
        char rel[256];
        memcpy(rel, q1 + 1, rel_len);
        rel[rel_len] = '\0';
        if (strstr(rel, "..") != NULL) {
            free(text);
            return -4;
        }

        char exp_hex[65];
        memcpy(exp_hex, q3 + 1, 64);
        exp_hex[64] = '\0';

        char full_path[800];
        snprintf(full_path, sizeof(full_path), "%s/%s", root_dir, rel);
        char got_hex[65];
        if (sdk_sha256_file_hex(full_path, got_hex) != 0) {
            free(text);
            return -5;
        }
        if (zcc_ct_memcmp((const uint8_t *)got_hex, (const uint8_t *)exp_hex, 64) != 0) {
            free(text);
            return -6;
        }
        checked++;
        p = q4 + 1;
    }

    free(text);
    return (checked >= 10) ? 0 : -7;
}
