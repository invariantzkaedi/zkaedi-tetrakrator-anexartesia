/* ========================================================================= */
/* 🧬 ZCC GHOST KERNEL: POLYMORPHIC VECTOR RUNTIME IMPLEMENTATION            */
/* File: src/zcc_ghost_kernel.c                                              */
/* Standard: C99 / POSIX / IEEE-754 / Rule EF-1 through EF-6                 */
/* ========================================================================= */

#define _POSIX_C_SOURCE 200809L
#include "zcc_ghost_kernel.h"
#include "tweetnacl.h"
#include <stdlib.h>
#include <string.h>
#include <stdio.h>
#include <math.h>

/* ------------------------------------------------------------------------- */
/* CSPRNG Randombytes Implementation for TweetNaCl                           */
/* ------------------------------------------------------------------------- */

void randombytes(unsigned char *buf, unsigned long long len) {
    FILE *f = fopen("/dev/urandom", "rb");
    if (f) {
        size_t n = fread(buf, 1, (size_t)len, f);
        fclose(f);
        if (n == (size_t)len) return;
    }
    for (unsigned long long i = 0; i < len; ++i) {
        buf[i] = (unsigned char)(rand() & 0xFF);
    }
}

/* ------------------------------------------------------------------------- */
/* Internal SHA-256 Implementation (Self-Contained / Zero-Dependency)        */
/* ------------------------------------------------------------------------- */

typedef struct {
    uint32_t state[8];
    uint64_t count;
    unsigned char buffer[64];
} GK_SHA256_CTX;

#define GK_ROTR(x, n) (((x) >> (n)) | ((x) << (32 - (n))))
#define GK_CH(x, y, z) (((x) & (y)) ^ (~(x) & (z)))
#define GK_MAJ(x, y, z) (((x) & (y)) ^ ((x) & (z)) ^ ((y) & (z)))
#define GK_EP0(x) (GK_ROTR(x, 2) ^ GK_ROTR(x, 13) ^ GK_ROTR(x, 22))
#define GK_EP1(x) (GK_ROTR(x, 6) ^ GK_ROTR(x, 11) ^ GK_ROTR(x, 25))
#define GK_SIG0(x) (GK_ROTR(x, 7) ^ GK_ROTR(x, 18) ^ ((x) >> 3))
#define GK_SIG1(x) (GK_ROTR(x, 17) ^ GK_ROTR(x, 19) ^ ((x) >> 10))

static const uint32_t K256[64] = {
    0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,
    0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
    0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
    0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
    0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,
    0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
    0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,
    0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2
};

static void gk_sha256_transform(GK_SHA256_CTX *ctx, const unsigned char data[64]) {
    uint32_t a, b, c, d, e, f, g, h, i, j, t1, t2, m[64];

    for (i = 0, j = 0; i < 16; ++i, j += 4) {
        m[i] = ((uint32_t)data[j] << 24) |
               ((uint32_t)data[j + 1] << 16) |
               ((uint32_t)data[j + 2] << 8) |
               ((uint32_t)data[j + 3]);
    }
    for (; i < 64; ++i) {
        m[i] = GK_SIG1(m[i - 2]) + m[i - 7] + GK_SIG0(m[i - 15]) + m[i - 16];
    }

    a = ctx->state[0]; b = ctx->state[1]; c = ctx->state[2]; d = ctx->state[3];
    e = ctx->state[4]; f = ctx->state[5]; g = ctx->state[6]; h = ctx->state[7];

    for (i = 0; i < 64; ++i) {
        t1 = h + GK_EP1(e) + GK_CH(e, f, g) + K256[i] + m[i];
        t2 = GK_EP0(a) + GK_MAJ(a, b, c);
        h = g; g = f; f = e; e = d + t1;
        d = c; c = b; b = a; a = t1 + t2;
    }

    ctx->state[0] += a; ctx->state[1] += b; ctx->state[2] += c; ctx->state[3] += d;
    ctx->state[4] += e; ctx->state[5] += f; ctx->state[6] += g; ctx->state[7] += h;
}

static void gk_sha256_init(GK_SHA256_CTX *ctx) {
    ctx->state[0] = 0x6a09e667;
    ctx->state[1] = 0xbb67ae85;
    ctx->state[2] = 0x3c6ef372;
    ctx->state[3] = 0xa54ff53a;
    ctx->state[4] = 0x510e527f;
    ctx->state[5] = 0x9b05688c;
    ctx->state[6] = 0x1f83d9ab;
    ctx->state[7] = 0x5be0cd19;
    ctx->count = 0;
}

static void gk_sha256_update(GK_SHA256_CTX *ctx, const unsigned char *data, size_t len) {
    size_t i = 0;
    size_t index = (size_t)((ctx->count >> 3) & 0x3f);
    ctx->count += ((uint64_t)len << 3);

    size_t part_len = 64 - index;
    if (len >= part_len) {
        memcpy(&ctx->buffer[index], data, part_len);
        gk_sha256_transform(ctx, ctx->buffer);
        for (i = part_len; i + 63 < len; i += 64) {
            gk_sha256_transform(ctx, &data[i]);
        }
        index = 0;
    }
    memcpy(&ctx->buffer[index], &data[i], len - i);
}

static void gk_sha256_final(GK_SHA256_CTX *ctx, unsigned char digest[32]) {
    static const unsigned char padding[64] = { 0x80 };
    unsigned char bits[8];

    for (int i = 0; i < 8; ++i) {
        bits[i] = (unsigned char)((ctx->count >> ((7 - i) * 8)) & 0xff);
    }

    size_t index = (size_t)((ctx->count >> 3) & 0x3f);
    size_t pad_len = (index < 56) ? (56 - index) : (120 - index);
    gk_sha256_update(ctx, padding, pad_len);
    gk_sha256_update(ctx, bits, 8);

    for (int i = 0; i < 8; ++i) {
        digest[i * 4]     = (unsigned char)((ctx->state[i] >> 24) & 0xff);
        digest[i * 4 + 1] = (unsigned char)((ctx->state[i] >> 16) & 0xff);
        digest[i * 4 + 2] = (unsigned char)((ctx->state[i] >> 8) & 0xff);
        digest[i * 4 + 3] = (unsigned char)(ctx->state[i] & 0xff);
    }
}

static void gk_compute_sha256(const unsigned char *data, size_t len, unsigned char out_digest[32]) {
    GK_SHA256_CTX ctx;
    gk_sha256_init(&ctx);
    if (data && len > 0) {
        gk_sha256_update(&ctx, data, len);
    }
    gk_sha256_final(&ctx, out_digest);
}

/* ------------------------------------------------------------------------- */
/* 1. Status Taxonomy Strings                                                */
/* ------------------------------------------------------------------------- */

const char *gk_status_str(GKStatus status) {
    switch (status) {
        case GK_OK:             return "GK_OK";
        case GK_ERR_NULL:       return "GK_ERR_NULL";
        case GK_ERR_DIMENSION:  return "GK_ERR_DIMENSION";
        case GK_ERR_FLOAT:      return "GK_ERR_FLOAT";
        case GK_ERR_FORMAT:     return "GK_ERR_FORMAT";
        case GK_ERR_VERSION:    return "GK_ERR_VERSION";
        case GK_ERR_BOUNDS:     return "GK_ERR_BOUNDS";
        case GK_ERR_DIGEST:     return "GK_ERR_DIGEST";
        case GK_ERR_SIGNATURE:  return "GK_ERR_SIGNATURE";
        case GK_ERR_EXPIRED:    return "GK_ERR_EXPIRED";
        case GK_ERR_REVOKED:    return "GK_ERR_REVOKED";
        case GK_ERR_REPLAY:     return "GK_ERR_REPLAY";
        case GK_ERR_POLICY:     return "GK_ERR_POLICY";
        case GK_ERR_TARGET:     return "GK_ERR_TARGET";
        case GK_ERR_MODULE:     return "GK_ERR_MODULE";
        case GK_ERR_IMPORT:     return "GK_ERR_IMPORT";
        case GK_ERR_RESOURCE:   return "GK_ERR_RESOURCE";
        case GK_ERR_TIMEOUT:    return "GK_ERR_TIMEOUT";
        case GK_ERR_TRAP:       return "GK_ERR_TRAP";
        case GK_ERR_OUTPUT:     return "GK_ERR_OUTPUT";
        case GK_ERR_INTERNAL:   return "GK_ERR_INTERNAL";
        default:                return "GK_ERR_UNKNOWN";
    }
}

/* ------------------------------------------------------------------------- */
/* 2. Bounds & Float Validation Contracts                                    */
/* ------------------------------------------------------------------------- */

int gk_range_valid(size_t total, size_t offset, size_t length) {
    if (offset > total) return 0;
    if (length > total - offset) return 0;
    return 1;
}

int gk_float32_is_finite(float value) {
    uint32_t bits;
    memcpy(&bits, &value, sizeof(bits));
    uint32_t exponent = (bits >> 23) & 0xFF;
    return (exponent != 0xFF);
}

GKStatus gk_validate_vector(const GKVector *vector) {
    if (!vector || !vector->values) return GK_ERR_NULL;
    if (vector->dimension != GK_STANDARD_VECTOR_DIM) return GK_ERR_DIMENSION;

    for (size_t i = 0; i < vector->dimension; ++i) {
        if (!gk_float32_is_finite(vector->values[i])) {
            return GK_ERR_FLOAT;
        }
    }
    return GK_OK;
}

GKStatus gk_measure_distortion(const GKVector *orig, const GKVector *mod, float *out_l2_delta, float *out_cos_drift) {
    if (!orig || !mod || !out_l2_delta || !out_cos_drift) return GK_ERR_NULL;
    if (orig->dimension != mod->dimension || orig->dimension != GK_STANDARD_VECTOR_DIM) {
        return GK_ERR_DIMENSION;
    }

    double dot = 0.0;
    double norm_o = 0.0;
    double norm_m = 0.0;
    double l2_diff_sq = 0.0;

    for (size_t i = 0; i < orig->dimension; ++i) {
        double vo = (double)orig->values[i];
        double vm = (double)mod->values[i];
        dot += vo * vm;
        norm_o += vo * vo;
        norm_m += vm * vm;
        double diff = vo - vm;
        l2_diff_sq += diff * diff;
    }

    norm_o = sqrt(norm_o);
    norm_m = sqrt(norm_m);

    double cos_sim = 1.0;
    if (norm_o > 1e-12 && norm_m > 1e-12) {
        cos_sim = dot / (norm_o * norm_m);
        if (cos_sim > 1.0) cos_sim = 1.0;
        if (cos_sim < -1.0) cos_sim = -1.0;
    }

    *out_l2_delta = (float)sqrt(l2_diff_sq);
    *out_cos_drift = (float)(1.0 - cos_sim);
    return GK_OK;
}

GKStatus gk_check_retrieval_quality(float cos_drift, float max_allowed_drift) {
    if (cos_drift > max_allowed_drift) return GK_ERR_POLICY;
    return GK_OK;
}

/* ------------------------------------------------------------------------- */
/* Vector Mantissa Steganographic Carrier                                    */
/* ------------------------------------------------------------------------- */

GKStatus gk_embed_payload_in_vector(
    const unsigned char *payload, size_t payload_len,
    const float *orig_vector, float *stego_vector, size_t dim
) {
    if (!orig_vector || !stego_vector) return GK_ERR_NULL;
    if (dim != GK_STANDARD_VECTOR_DIM) return GK_ERR_DIMENSION;
    /* Usable payload strictly bounded by GK_MAX_USABLE_PAYLOAD_BYTES (766) */
    if (payload_len > GK_MAX_USABLE_PAYLOAD_BYTES) return GK_ERR_BOUNDS;
    if (payload_len > 0 && !payload) return GK_ERR_NULL;

    for (size_t i = 0; i < dim; ++i) {
        if (!gk_float32_is_finite(orig_vector[i])) return GK_ERR_FLOAT;
        stego_vector[i] = orig_vector[i];
    }

    /* Encode 16-bit length into first 4 floats (4 nibbles) */
    uint16_t len16 = (uint16_t)payload_len;
    unsigned char len_nibbles[4];
    len_nibbles[0] = (unsigned char)(len16 & 0x0F);
    len_nibbles[1] = (unsigned char)((len16 >> 4) & 0x0F);
    len_nibbles[2] = (unsigned char)((len16 >> 8) & 0x0F);
    len_nibbles[3] = (unsigned char)((len16 >> 12) & 0x0F);

    for (size_t i = 0; i < 4; ++i) {
        uint32_t bits;
        memcpy(&bits, &stego_vector[i], sizeof(bits));
        bits = (bits & ~0x0FU) | len_nibbles[i];
        memcpy(&stego_vector[i], &bits, sizeof(bits));
    }

    /* Encode payload bytes into subsequent floats (2 nibbles per byte) */
    size_t float_idx = 4;
    for (size_t b = 0; b < payload_len; ++b) {
        unsigned char low_nibble = payload[b] & 0x0F;
        unsigned char high_nibble = (payload[b] >> 4) & 0x0F;

        uint32_t bits_low, bits_high;
        memcpy(&bits_low, &stego_vector[float_idx], sizeof(bits_low));
        bits_low = (bits_low & ~0x0FU) | low_nibble;
        memcpy(&stego_vector[float_idx++], &bits_low, sizeof(bits_low));

        memcpy(&bits_high, &stego_vector[float_idx], sizeof(bits_high));
        bits_high = (bits_high & ~0x0FU) | high_nibble;
        memcpy(&stego_vector[float_idx++], &bits_high, sizeof(bits_high));
    }

    return GK_OK;
}

GKStatus gk_extract_payload_from_vector(
    const float *stego_vector, size_t dim,
    unsigned char *out_payload, size_t max_payload_len, size_t *out_len
) {
    if (!stego_vector || !out_len) return GK_ERR_NULL;
    if (dim != GK_STANDARD_VECTOR_DIM) return GK_ERR_DIMENSION;

    for (size_t i = 0; i < 4; ++i) {
        if (!gk_float32_is_finite(stego_vector[i])) return GK_ERR_FLOAT;
    }

    uint16_t len16 = 0;
    for (size_t i = 0; i < 4; ++i) {
        uint32_t bits;
        memcpy(&bits, &stego_vector[i], sizeof(bits));
        unsigned char nibble = (unsigned char)(bits & 0x0FU);
        len16 |= ((uint16_t)nibble) << (i * 4);
    }

    if (len16 > GK_MAX_USABLE_PAYLOAD_BYTES) return GK_ERR_BOUNDS;
    if ((size_t)len16 > max_payload_len) return GK_ERR_BOUNDS;
    if (len16 > 0 && !out_payload) return GK_ERR_NULL;

    size_t float_idx = 4;
    for (size_t b = 0; b < (size_t)len16; ++b) {
        if (!gk_float32_is_finite(stego_vector[float_idx]) || !gk_float32_is_finite(stego_vector[float_idx + 1])) {
            return GK_ERR_FLOAT;
        }
        uint32_t bits_low, bits_high;
        memcpy(&bits_low, &stego_vector[float_idx++], sizeof(bits_low));
        memcpy(&bits_high, &stego_vector[float_idx++], sizeof(bits_high));

        unsigned char low_nibble = (unsigned char)(bits_low & 0x0FU);
        unsigned char high_nibble = (unsigned char)(bits_high & 0x0FU);
        out_payload[b] = low_nibble | (high_nibble << 4);
    }

    *out_len = (size_t)len16;
    return GK_OK;
}

/* ------------------------------------------------------------------------- */
/* 3. Capsule Wire & Cryptographic Verification                              */
/* ------------------------------------------------------------------------- */

static uint32_t gk_read_le32(const unsigned char *p) {
    return ((uint32_t)p[0]) |
           ((uint32_t)p[1] << 8) |
           ((uint32_t)p[2] << 16) |
           ((uint32_t)p[3] << 24);
}

static uint64_t gk_read_le64(const unsigned char *p) {
    return ((uint64_t)gk_read_le32(p)) |
           (((uint64_t)gk_read_le32(p + 4)) << 32);
}

#define GK_WIRE_HEADER_SIZE 80

GKStatus gk_check_header(const unsigned char *data, size_t size, size_t max_module_bytes) {
    if (!data) return GK_ERR_NULL;
    if (size < GK_WIRE_HEADER_SIZE) return GK_ERR_BOUNDS;

    uint32_t magic = gk_read_le32(data);
    if (magic != GK_CAPSULE_MAGIC) return GK_ERR_FORMAT;

    uint16_t version = (uint16_t)(data[4] | (data[5] << 8));
    if (version != GK_CURRENT_VERSION) return GK_ERR_VERSION;

    uint16_t auth_scheme = (uint16_t)(data[6] | (data[7] << 8));
    if (auth_scheme != 0 &&
        auth_scheme != GK_AUTH_SCHEME_HMAC_SHA256 &&
        auth_scheme != GK_AUTH_SCHEME_ED25519) {
        return GK_ERR_FORMAT;
    }

    uint32_t mod_len = gk_read_le32(data + 68);
    uint32_t man_len = gk_read_le32(data + 72);
    uint32_t sig_len = gk_read_le32(data + 76);

    if (mod_len > max_module_bytes) return GK_ERR_RESOURCE;
    if (sig_len != GK_SIGNATURE_LEN) return GK_ERR_FORMAT;

    size_t total_payloads = (size_t)mod_len + (size_t)man_len + (size_t)sig_len;
    if (!gk_range_valid(size, GK_WIRE_HEADER_SIZE, total_payloads)) return GK_ERR_BOUNDS;
    if (size != GK_WIRE_HEADER_SIZE + total_payloads) return GK_ERR_FORMAT;

    return GK_OK;
}

GKStatus gk_parse_capsule(const unsigned char *data, size_t size, const GKLimits *limits, GKCapsule *capsule) {
    if (!data || !limits || !capsule) return GK_ERR_NULL;
    GKStatus st = gk_check_header(data, size, limits->max_module_bytes);
    if (st != GK_OK) return st;

    capsule->format_version = (uint32_t)(data[4] | (data[5] << 8));
    uint16_t auth_scheme = (uint16_t)(data[6] | (data[7] << 8));
    if (auth_scheme == 0) auth_scheme = GK_AUTH_SCHEME_HMAC_SHA256;
    capsule->auth_scheme = (uint32_t)auth_scheme;

    capsule->target_id = gk_read_le32(data + 8);
    capsule->expires_at = gk_read_le64(data + 12);
    memcpy(capsule->nonce, data + 20, GK_NONCE_LEN);
    memcpy(capsule->digest, data + 36, GK_DIGEST_LEN);

    uint32_t mod_len = gk_read_le32(data + 68);
    uint32_t man_len = gk_read_le32(data + 72);
    uint32_t sig_len = gk_read_le32(data + 76);

    capsule->module.data = data + GK_WIRE_HEADER_SIZE;
    capsule->module.length = mod_len;

    capsule->manifest.data = data + GK_WIRE_HEADER_SIZE + mod_len;
    capsule->manifest.length = man_len;

    capsule->signature.data = data + GK_WIRE_HEADER_SIZE + mod_len + man_len;
    capsule->signature.length = sig_len;

    return GK_OK;
}

void gk_compute_digest(const unsigned char *mod_data, size_t mod_len, const unsigned char *man_data, size_t man_len, unsigned char out_digest[32]) {
    GK_SHA256_CTX ctx;
    gk_sha256_init(&ctx);
    if (mod_data && mod_len > 0) {
        gk_sha256_update(&ctx, mod_data, mod_len);
    }
    if (man_data && man_len > 0) {
        gk_sha256_update(&ctx, man_data, man_len);
    }
    gk_sha256_final(&ctx, out_digest);
}

void gk_hmac_sha256(
    const unsigned char *key, size_t key_len,
    const unsigned char *data, size_t data_len,
    unsigned char out_mac[32]
) {
    unsigned char k0[64];
    memset(k0, 0, 64);
    if (key_len > 64) {
        gk_compute_sha256(key, key_len, k0);
    } else if (key && key_len > 0) {
        memcpy(k0, key, key_len);
    }

    unsigned char k_ipad[64];
    unsigned char k_opad[64];
    for (size_t i = 0; i < 64; ++i) {
        k_ipad[i] = k0[i] ^ 0x36;
        k_opad[i] = k0[i] ^ 0x5C;
    }

    GK_SHA256_CTX ctx;
    gk_sha256_init(&ctx);
    gk_sha256_update(&ctx, k_ipad, 64);
    if (data && data_len > 0) {
        gk_sha256_update(&ctx, data, data_len);
    }
    unsigned char inner_hash[32];
    gk_sha256_final(&ctx, inner_hash);

    gk_sha256_init(&ctx);
    gk_sha256_update(&ctx, k_opad, 64);
    gk_sha256_update(&ctx, inner_hash, 32);
    gk_sha256_final(&ctx, out_mac);
}

void gk_compute_canonical_envelope(const GKCapsule *capsule, unsigned char out_envelope[GK_CANONICAL_ENVELOPE_LEN]) {
    if (!capsule || !out_envelope) return;
    out_envelope[0] = 'G'; out_envelope[1] = 'K'; out_envelope[2] = 'C'; out_envelope[3] = '1';
    out_envelope[4] = (unsigned char)(capsule->format_version & 0xFF);
    out_envelope[5] = (unsigned char)((capsule->format_version >> 8) & 0xFF);
    out_envelope[6] = (unsigned char)(capsule->auth_scheme & 0xFF);
    out_envelope[7] = (unsigned char)((capsule->auth_scheme >> 8) & 0xFF);
    for (int i = 0; i < 4; ++i) out_envelope[8 + i] = (unsigned char)((capsule->target_id >> (i * 8)) & 0xFF);
    for (int i = 0; i < 8; ++i) out_envelope[12 + i] = (unsigned char)((capsule->expires_at >> (i * 8)) & 0xFF);
    memcpy(out_envelope + 20, capsule->nonce, GK_NONCE_LEN);
    memcpy(out_envelope + 36, capsule->digest, GK_DIGEST_LEN);
}

void gk_compute_signature_hmac(
    const unsigned char envelope[GK_CANONICAL_ENVELOPE_LEN],
    const unsigned char nonce[16],
    const unsigned char key[32],
    unsigned char out_sig[64]
) {
    gk_hmac_sha256(key, 32, envelope, GK_CANONICAL_ENVELOPE_LEN, out_sig);
    gk_hmac_sha256(key, 32, nonce, GK_NONCE_LEN, out_sig + 32);
}

int gk_compute_signature_ed25519(
    const unsigned char *envelope, size_t env_len,
    const unsigned char sk_pk_64[64],
    unsigned char out_sig[64]
) {
    if (!envelope || !sk_pk_64 || !out_sig || env_len > 1024) return -1;
    unsigned char sm[64 + 1024];
    unsigned long long smlen = 0;
    int rc = crypto_sign(sm, &smlen, envelope, (unsigned long long)env_len, sk_pk_64);
    if (rc != 0) return -1;
    memcpy(out_sig, sm, 64);
    return 0;
}

GKStatus gk_ed25519_verify_signature(
    const unsigned char sig[64],
    const unsigned char *m, size_t mlen,
    const unsigned char pk[32]
) {
    if (!sig || !pk) return GK_ERR_NULL;
    if (mlen > 1024) return GK_ERR_BOUNDS;

    unsigned char sm[64 + 1024];
    memcpy(sm, sig, 64);
    if (m && mlen > 0) {
        memcpy(sm + 64, m, mlen);
    }
    unsigned char mout[64 + 1024];
    unsigned long long moutlen = 0;
    int rc = crypto_sign_open(mout, &moutlen, sm, 64 + mlen, pk);
    if (rc != 0) return GK_ERR_SIGNATURE;
    return GK_OK;
}

GKStatus gk_verify_digest(const GKCapsule *capsule) {
    if (!capsule || !capsule->module.data || !capsule->manifest.data) return GK_ERR_NULL;

    unsigned char computed[GK_DIGEST_LEN];
    gk_compute_digest(capsule->module.data, capsule->module.length,
                      capsule->manifest.data, capsule->manifest.length,
                      computed);

    if (memcmp(computed, capsule->digest, GK_DIGEST_LEN) != 0) {
        return GK_ERR_DIGEST;
    }
    return GK_OK;
}

GKStatus gk_verify_signature(const GKCapsule *capsule, const GKTrustStore *trust) {
    if (!capsule || !trust) return GK_ERR_NULL;
    if (capsule->signature.length != GK_SIGNATURE_LEN || !capsule->signature.data) return GK_ERR_SIGNATURE;

    unsigned char envelope[GK_CANONICAL_ENVELOPE_LEN];
    gk_compute_canonical_envelope(capsule, envelope);

    if (capsule->auth_scheme == GK_AUTH_SCHEME_HMAC_SHA256) {
        if (trust->num_symmetric_keys == 0) return GK_ERR_SIGNATURE;
        for (size_t k = 0; k < trust->num_symmetric_keys; ++k) {
            unsigned char expected[64];
            gk_compute_signature_hmac(envelope, capsule->nonce, trust->trusted_symmetric_keys[k], expected);
            if (crypto_verify_32(capsule->signature.data, expected) == 0 &&
                crypto_verify_32(capsule->signature.data + 32, expected + 32) == 0) {
                return GK_OK;
            }
        }
        return GK_ERR_SIGNATURE;
    } else if (capsule->auth_scheme == GK_AUTH_SCHEME_ED25519) {
        if (trust->num_ed25519_keys == 0) return GK_ERR_SIGNATURE;
        for (size_t k = 0; k < trust->num_ed25519_keys; ++k) {
            if (gk_ed25519_verify_signature(capsule->signature.data, envelope, GK_CANONICAL_ENVELOPE_LEN, trust->trusted_ed25519_pubkeys[k]) == GK_OK) {
                return GK_OK;
            }
        }
        return GK_ERR_SIGNATURE;
    }

    return GK_ERR_SIGNATURE;
}

/* ------------------------------------------------------------------------- */
/* Replay Protection Durability & Journaling                                 */
/* ------------------------------------------------------------------------- */

#define GK_JOURNAL_MAGIC 0x4A4E4B47 /* 'GKNJ' */

GKStatus gk_trust_store_save_journal(const GKTrustStore *trust, const char *filepath) {
    if (!trust || !filepath) return GK_ERR_NULL;
    FILE *f = fopen(filepath, "wb");
    if (!f) return GK_ERR_RESOURCE;

    uint32_t magic = GK_JOURNAL_MAGIC;
    uint32_t version = 1;
    uint32_t count = (uint32_t)trust->seen_nonce_count;

    fwrite(&magic, 4, 1, f);
    fwrite(&version, 4, 1, f);
    fwrite(&count, 4, 1, f);

    for (size_t i = 0; i < trust->seen_nonce_count; ++i) {
        fwrite(trust->seen_nonces[i], GK_NONCE_LEN, 1, f);
        uint64_t ts = trust->seen_timestamps[i];
        fwrite(&ts, 8, 1, f);
    }
    fclose(f);
    return GK_OK;
}

GKStatus gk_trust_store_load_journal(GKTrustStore *trust, const char *filepath) {
    if (!trust || !filepath) return GK_ERR_NULL;
    FILE *f = fopen(filepath, "rb");
    if (!f) return GK_OK;

    uint32_t magic = 0, version = 0, count = 0;
    if (fread(&magic, 4, 1, f) != 1 || magic != GK_JOURNAL_MAGIC) {
        fclose(f);
        return GK_ERR_FORMAT;
    }
    if (fread(&version, 4, 1, f) != 1 || version != 1) {
        fclose(f);
        return GK_ERR_VERSION;
    }
    if (fread(&count, 4, 1, f) != 1) {
        fclose(f);
        return GK_ERR_FORMAT;
    }

    uint64_t ttl = trust->window_ttl_sec > 0 ? trust->window_ttl_sec : GK_DEFAULT_WINDOW_TTL;
    uint64_t cutoff = (trust->current_time > ttl) ? (trust->current_time - ttl) : 0;

    for (uint32_t i = 0; i < count; ++i) {
        unsigned char nonce[GK_NONCE_LEN];
        uint64_t ts = 0;
        if (fread(nonce, GK_NONCE_LEN, 1, f) != 1) break;
        if (fread(&ts, 8, 1, f) != 1) break;

        if (ts >= cutoff) {
            if (trust->seen_nonce_count < GK_MAX_SEEN_NONCES) {
                size_t slot = trust->seen_nonce_count++;
                memcpy(trust->seen_nonces[slot], nonce, GK_NONCE_LEN);
                trust->seen_timestamps[slot] = ts;
            }
        }
    }
    fclose(f);
    return GK_OK;
}

GKStatus gk_trust_store_prune_expired(GKTrustStore *trust) {
    if (!trust) return GK_ERR_NULL;
    uint64_t ttl = trust->window_ttl_sec > 0 ? trust->window_ttl_sec : GK_DEFAULT_WINDOW_TTL;
    uint64_t cutoff = (trust->current_time > ttl) ? (trust->current_time - ttl) : 0;

    size_t w = 0;
    for (size_t r = 0; r < trust->seen_nonce_count; ++r) {
        if (trust->seen_timestamps[r] >= cutoff) {
            if (w != r) {
                memcpy(trust->seen_nonces[w], trust->seen_nonces[r], GK_NONCE_LEN);
                trust->seen_timestamps[w] = trust->seen_timestamps[r];
            }
            w++;
        }
    }
    trust->seen_nonce_count = w;
    return GK_OK;
}

/* ------------------------------------------------------------------------- */
/* Strict RBAC Manifest Parser                                               */
/* ------------------------------------------------------------------------- */

typedef struct {
    char tenant[64];
    bool has_tenant;
    char action[64];
    bool has_action;
    size_t field_count;
} GKParsedManifest;

static GKStatus gk_parse_manifest(const unsigned char *data, size_t len, GKParsedManifest *out) {
    if (!out) return GK_ERR_NULL;
    memset(out, 0, sizeof(*out));
    if (!data || len == 0 || len > 512) return GK_ERR_POLICY;

    char buf[513];
    memcpy(buf, data, len);
    buf[len] = '\0';

    char *cursor = buf;
    while (*cursor != '\0') {
        while (*cursor == ' ' || *cursor == '\t' || *cursor == '\r' || *cursor == '\n') cursor++;
        if (*cursor == '\0') break;

        char *semi = strchr(cursor, ';');
        if (!semi) return GK_ERR_POLICY;
        *semi = '\0';

        char *token = cursor;
        cursor = semi + 1;

        char *sep = strchr(token, ':');
        if (!sep) sep = strchr(token, '=');
        if (!sep) return GK_ERR_POLICY;

        *sep = '\0';
        char *key = token;
        char *val = sep + 1;

        size_t klen = strlen(key);
        while (klen > 0 && (key[klen - 1] == ' ' || key[klen - 1] == '\t')) key[--klen] = '\0';
        while (*val == ' ' || *val == '\t') val++;
        size_t vlen = strlen(val);
        while (vlen > 0 && (val[vlen - 1] == ' ' || val[vlen - 1] == '\t' || val[vlen - 1] == '\r' || val[vlen - 1] == '\n')) val[--vlen] = '\0';

        if (klen == 0 || vlen == 0) return GK_ERR_POLICY;

        if (strcmp(key, "TENANT") == 0) {
            if (out->has_tenant) return GK_ERR_POLICY;
            if (vlen >= sizeof(out->tenant)) return GK_ERR_POLICY;
            memcpy(out->tenant, val, vlen);
            out->tenant[vlen] = '\0';
            out->has_tenant = true;
        } else if (strcmp(key, "ACTION") == 0) {
            if (out->has_action) return GK_ERR_POLICY;
            if (vlen >= sizeof(out->action)) return GK_ERR_POLICY;
            memcpy(out->action, val, vlen);
            out->action[vlen] = '\0';
            out->has_action = true;
        } else {
            return GK_ERR_POLICY;
        }
        out->field_count++;
    }

    if (!out->has_tenant || !out->has_action) {
        return GK_ERR_POLICY;
    }
    return GK_OK;
}

GKStatus gk_authorize(const GKCapsule *capsule, const GKRequest *request, GKTrustStore *trust) {
    if (!capsule || !request || !trust) return GK_ERR_NULL;

    /* 1. Time-to-Live & Sliding Window Check */
    if (trust->current_time > 0 && capsule->expires_at < trust->current_time) {
        return GK_ERR_EXPIRED;
    }

    uint64_t ttl = trust->window_ttl_sec > 0 ? trust->window_ttl_sec : GK_DEFAULT_WINDOW_TTL;
    uint64_t max_skew = trust->max_clock_skew_sec > 0 ? trust->max_clock_skew_sec : GK_DEFAULT_CLOCK_SKEW;

    if (trust->current_time > 0) {
        uint64_t min_valid = (trust->current_time > ttl) ? (trust->current_time - ttl) : 0;
        if (request->request_timestamp < min_valid ||
            request->request_timestamp > trust->current_time + max_skew) {
            return GK_ERR_EXPIRED;
        }
    }

    /* 2. Revocation Verification */
    for (size_t r = 0; r < trust->num_revocations; ++r) {
        if (memcmp(trust->revoked_digests[r], capsule->digest, GK_DIGEST_LEN) == 0) {
            return GK_ERR_REVOKED;
        }
    }

    /* 3. Mandatory Manifest RBAC Authorization (Strict Exact Match) */
    if (capsule->manifest.length == 0 || !capsule->manifest.data) {
        return GK_ERR_POLICY;
    }

    GKParsedManifest parsed;
    GKStatus st = gk_parse_manifest(capsule->manifest.data, capsule->manifest.length, &parsed);
    if (st != GK_OK) return st;

    if (!request->tenant_id || strcmp(parsed.tenant, request->tenant_id) != 0) {
        return GK_ERR_POLICY;
    }
    if (!request->action_scope || strcmp(parsed.action, request->action_scope) != 0) {
        return GK_ERR_POLICY;
    }

    /* 4. Replay Protection & State Recording */
    if (memcmp(request->request_nonce, capsule->nonce, GK_NONCE_LEN) == 0) {
        return GK_ERR_REPLAY;
    }

    for (size_t s = 0; s < trust->seen_nonce_count; ++s) {
        if (memcmp(trust->seen_nonces[s], request->request_nonce, GK_NONCE_LEN) == 0) {
            return GK_ERR_REPLAY;
        }
    }

    if (trust->seen_nonce_count >= GK_MAX_SEEN_NONCES) {
        gk_trust_store_prune_expired(trust);
        if (trust->seen_nonce_count >= GK_MAX_SEEN_NONCES) {
            return GK_ERR_RESOURCE;
        }
    }

    size_t slot = trust->seen_nonce_count++;
    memcpy(trust->seen_nonces[slot], request->request_nonce, GK_NONCE_LEN);
    trust->seen_timestamps[slot] = request->request_timestamp;

    if (trust->journal_path[0] != '\0') {
        gk_trust_store_save_journal(trust, trust->journal_path);
    }

    return GK_OK;
}

/* ------------------------------------------------------------------------- */
/* 4. Sandboxed Virtual Machine Execution                                    */
/* ------------------------------------------------------------------------- */

typedef enum {
    OP_HALT         = 0x00,
    OP_PUSH_I32     = 0x01,
    OP_POP          = 0x02,
    OP_ADD_I32      = 0x10,
    OP_SUB_I32      = 0x11,
    OP_MUL_I32      = 0x12,
    OP_DIV_I32      = 0x13,
    OP_LOAD_MEM     = 0x20,
    OP_STORE_MEM    = 0x21,
    OP_YIELD_OUTPUT = 0x30
} GKOpcode;

GKStatus gk_validate_module(const GKCapsule *capsule, const GKLimits *limits) {
    if (!capsule || !capsule->module.data || !limits) return GK_ERR_NULL;
    if (capsule->module.length == 0 || capsule->module.length > limits->max_module_bytes) {
        return GK_ERR_MODULE;
    }

    const unsigned char *p = capsule->module.data;
    size_t rem = capsule->module.length;

    while (rem > 0) {
        unsigned char op = *p++;
        rem--;

        switch (op) {
            case OP_HALT:
            case OP_POP:
            case OP_ADD_I32:
            case OP_SUB_I32:
            case OP_MUL_I32:
            case OP_DIV_I32:
            case OP_LOAD_MEM:
            case OP_STORE_MEM:
            case OP_YIELD_OUTPUT:
                break;

            case OP_PUSH_I32:
                if (rem < 4) return GK_ERR_MODULE;
                p += 4;
                rem -= 4;
                break;

            default:
                return GK_ERR_MODULE;
        }
    }
    return GK_OK;
}

GKStatus gk_execute(GKRuntime *runtime, const GKCapsule *capsule, const GKRequest *request, const GKLimits *limits, GKResult *result) {
    if (!runtime || !capsule || !capsule->module.data || !request || !limits || !result) {
        return GK_ERR_NULL;
    }

    runtime->sp = 0;
    runtime->fuel = limits->max_fuel;
    runtime->trapped = false;
    runtime->trap_code = GK_OK;

    result->output_len = 0;
    result->fuel_consumed = 0;

    if (!runtime->linear_memory || runtime->memory_size != limits->max_memory_bytes) {
        if (runtime->linear_memory) free(runtime->linear_memory);
        runtime->linear_memory = (unsigned char *)calloc(limits->max_memory_bytes, 1);
        if (!runtime->linear_memory) return GK_ERR_RESOURCE;
        runtime->memory_size = limits->max_memory_bytes;
    } else {
        memset(runtime->linear_memory, 0, runtime->memory_size);
    }

    const unsigned char *p = capsule->module.data;
    size_t rem = capsule->module.length;

    while (rem > 0) {
        if (runtime->fuel == 0) {
            runtime->trapped = true;
            return (runtime->trap_code = GK_ERR_RESOURCE);
        }
        runtime->fuel--;
        result->fuel_consumed++;

        unsigned char op = *p++;
        rem--;

        switch (op) {
            case OP_HALT:
                result->exec_status = GK_OK;
                return GK_OK;

            case OP_PUSH_I32: {
                if (rem < 4) return (runtime->trap_code = GK_ERR_MODULE);
                if (runtime->sp >= 256) {
                    runtime->trapped = true;
                    return (runtime->trap_code = GK_ERR_TRAP);
                }
                int32_t val = (int32_t)gk_read_le32(p);
                p += 4; rem -= 4;
                runtime->stack[runtime->sp++] = val;
                break;
            }

            case OP_POP:
                if (runtime->sp == 0) return (runtime->trap_code = GK_ERR_TRAP);
                runtime->sp--;
                break;

            case OP_ADD_I32: {
                if (runtime->sp < 2) return (runtime->trap_code = GK_ERR_TRAP);
                int32_t b = runtime->stack[--runtime->sp];
                int32_t a = runtime->stack[--runtime->sp];
                int64_t res = (int64_t)a + (int64_t)b;
                if (res < INT32_MIN || res > INT32_MAX) {
                    runtime->trapped = true;
                    return (runtime->trap_code = GK_ERR_TRAP);
                }
                runtime->stack[runtime->sp++] = (int32_t)res;
                break;
            }

            case OP_SUB_I32: {
                if (runtime->sp < 2) return (runtime->trap_code = GK_ERR_TRAP);
                int32_t b = runtime->stack[--runtime->sp];
                int32_t a = runtime->stack[--runtime->sp];
                int64_t res = (int64_t)a - (int64_t)b;
                if (res < INT32_MIN || res > INT32_MAX) {
                    runtime->trapped = true;
                    return (runtime->trap_code = GK_ERR_TRAP);
                }
                runtime->stack[runtime->sp++] = (int32_t)res;
                break;
            }

            case OP_MUL_I32: {
                if (runtime->sp < 2) return (runtime->trap_code = GK_ERR_TRAP);
                int32_t b = runtime->stack[--runtime->sp];
                int32_t a = runtime->stack[--runtime->sp];
                int64_t res = (int64_t)a * (int64_t)b;
                if (res < INT32_MIN || res > INT32_MAX) {
                    runtime->trapped = true;
                    return (runtime->trap_code = GK_ERR_TRAP);
                }
                runtime->stack[runtime->sp++] = (int32_t)res;
                break;
            }

            case OP_DIV_I32: {
                if (runtime->sp < 2) return (runtime->trap_code = GK_ERR_TRAP);
                int32_t b = runtime->stack[--runtime->sp];
                int32_t a = runtime->stack[--runtime->sp];
                if (b == 0 || (a == INT32_MIN && b == -1)) {
                    runtime->trapped = true;
                    return (runtime->trap_code = GK_ERR_TRAP);
                }
                runtime->stack[runtime->sp++] = a / b;
                break;
            }

            case OP_LOAD_MEM: {
                if (runtime->sp < 1) return (runtime->trap_code = GK_ERR_TRAP);
                uint32_t addr = (uint32_t)runtime->stack[--runtime->sp];
                if (addr + 4 > runtime->memory_size) {
                    runtime->trapped = true;
                    return (runtime->trap_code = GK_ERR_TRAP);
                }
                int32_t val = (int32_t)gk_read_le32(runtime->linear_memory + addr);
                runtime->stack[runtime->sp++] = val;
                break;
            }

            case OP_STORE_MEM: {
                if (runtime->sp < 2) return (runtime->trap_code = GK_ERR_TRAP);
                int32_t val = runtime->stack[--runtime->sp];
                uint32_t addr = (uint32_t)runtime->stack[--runtime->sp];
                if (addr + 4 > runtime->memory_size) {
                    runtime->trapped = true;
                    return (runtime->trap_code = GK_ERR_TRAP);
                }
                runtime->linear_memory[addr]     = (unsigned char)(val & 0xFF);
                runtime->linear_memory[addr + 1] = (unsigned char)((val >> 8) & 0xFF);
                runtime->linear_memory[addr + 2] = (unsigned char)((val >> 16) & 0xFF);
                runtime->linear_memory[addr + 3] = (unsigned char)((val >> 24) & 0xFF);
                break;
            }

            case OP_YIELD_OUTPUT: {
                if (runtime->sp < 2) return (runtime->trap_code = GK_ERR_TRAP);
                int32_t out_len = runtime->stack[--runtime->sp];
                int32_t out_addr = runtime->stack[--runtime->sp];

                if (out_addr < 0 || out_len < 0 || (size_t)out_addr + (size_t)out_len > runtime->memory_size) {
                    runtime->trapped = true;
                    return (runtime->trap_code = GK_ERR_TRAP);
                }
                if ((size_t)out_len > result->buffer_capacity) {
                    return GK_ERR_OUTPUT;
                }
                if (out_len > 0 && !result->output_data) {
                    return GK_ERR_OUTPUT;
                }
                if (out_len > 0) {
                    memcpy(result->output_data, runtime->linear_memory + out_addr, (size_t)out_len);
                }
                result->output_len = (size_t)out_len;
                break;
            }

            default:
                return (runtime->trap_code = GK_ERR_MODULE);
        }
    }

    runtime->trapped = true;
    result->exec_status = GK_ERR_MODULE;
    return (runtime->trap_code = GK_ERR_MODULE);
}

GKStatus gk_validate_output(const GKResult *result, const GKLimits *limits) {
    if (!result || !limits) return GK_ERR_NULL;
    if (result->output_len > limits->max_output_bytes) return GK_ERR_OUTPUT;
    return GK_OK;
}

GKStatus gk_emit_receipt(const GKVector *vector, const GKCapsule *capsule, const GKRequest *request, const GKResult *result, GKReceipt *receipt) {
    if (!vector || !capsule || !request || !result || !receipt) return GK_ERR_NULL;

    /* 1. Vector Hash */
    gk_compute_sha256((const unsigned char *)vector->values, vector->dimension * sizeof(float), receipt->vector_sha256);

    /* 2. Capsule Hash */
    memcpy(receipt->capsule_sha256, capsule->digest, GK_DIGEST_LEN);

    /* 3. Output Hash */
    if (result->output_len > 0 && result->output_data) {
        gk_compute_sha256(result->output_data, result->output_len, receipt->output_sha256);
    } else {
        gk_compute_sha256((const unsigned char *)"", 0, receipt->output_sha256);
    }

    receipt->fuel_consumed = result->fuel_consumed;
    receipt->timestamp = request->request_timestamp;
    receipt->status = result->exec_status;

    /* 4. Authenticate & Seal Receipt */
    unsigned char receipt_body[32 + 32 + 32 + 8 + 8 + 4];
    memcpy(receipt_body, receipt->vector_sha256, 32);
    memcpy(receipt_body + 32, receipt->capsule_sha256, 32);
    memcpy(receipt_body + 64, receipt->output_sha256, 32);
    for (int i = 0; i < 8; ++i) receipt_body[96 + i] = (unsigned char)((receipt->fuel_consumed >> (i * 8)) & 0xFF);
    for (int i = 0; i < 8; ++i) receipt_body[104 + i] = (unsigned char)((receipt->timestamp >> (i * 8)) & 0xFF);
    uint32_t st_u32 = (uint32_t)receipt->status;
    for (int i = 0; i < 4; ++i) receipt_body[112 + i] = (unsigned char)((st_u32 >> (i * 8)) & 0xFF);

    gk_hmac_sha256(capsule->digest, GK_DIGEST_LEN, receipt_body, sizeof(receipt_body), receipt->receipt_hmac);

    return GK_OK;
}

GKStatus gk_verify_receipt(const GKReceipt *receipt, const unsigned char capsule_digest[32]) {
    if (!receipt || !capsule_digest) return GK_ERR_NULL;

    unsigned char receipt_body[32 + 32 + 32 + 8 + 8 + 4];
    memcpy(receipt_body, receipt->vector_sha256, 32);
    memcpy(receipt_body + 32, receipt->capsule_sha256, 32);
    memcpy(receipt_body + 64, receipt->output_sha256, 32);
    for (int i = 0; i < 8; ++i) receipt_body[96 + i] = (unsigned char)((receipt->fuel_consumed >> (i * 8)) & 0xFF);
    for (int i = 0; i < 8; ++i) receipt_body[104 + i] = (unsigned char)((receipt->timestamp >> (i * 8)) & 0xFF);
    uint32_t st_u32 = (uint32_t)receipt->status;
    for (int i = 0; i < 4; ++i) receipt_body[112 + i] = (unsigned char)((st_u32 >> (i * 8)) & 0xFF);

    unsigned char expected_hmac[32];
    gk_hmac_sha256(capsule_digest, 32, receipt_body, sizeof(receipt_body), expected_hmac);

    if (memcmp(expected_hmac, receipt->receipt_hmac, 32) != 0) {
        return GK_ERR_SIGNATURE;
    }
    return GK_OK;
}

void gk_release(GKRuntime *runtime) {
    if (runtime) {
        if (runtime->linear_memory) {
            free(runtime->linear_memory);
            runtime->linear_memory = NULL;
        }
        runtime->memory_size = 0;
        runtime->sp = 0;
        runtime->fuel = 0;
        runtime->trapped = false;
    }
}

/* ------------------------------------------------------------------------- */
/* 5. Master Orchestration Contract                                          */
/* ------------------------------------------------------------------------- */

GKStatus gk_process_request(
    const GKVector *vector,
    const unsigned char *capsule_wire,
    size_t capsule_wire_len,
    GKTrustStore *trust,
    const GKRequest *request,
    GKRuntime *runtime,
    const GKLimits *limits,
    GKResult *result,
    GKReceipt *receipt
) {
    GKStatus status = GK_ERR_INTERNAL;
    GKCapsule capsule;
    memset(&capsule, 0, sizeof(capsule));

    if (!vector || !capsule_wire || !trust || !request || !runtime || !limits || !result || !receipt) {
        return GK_ERR_NULL;
    }

    status = gk_validate_vector(vector);
    if (status != GK_OK) return status;

    status = gk_parse_capsule(capsule_wire, capsule_wire_len, limits, &capsule);
    if (status != GK_OK) return status;

    status = gk_verify_digest(&capsule);
    if (status != GK_OK) return status;

    status = gk_verify_signature(&capsule, trust);
    if (status != GK_OK) return status;

    status = gk_authorize(&capsule, request, trust);
    if (status != GK_OK) return status;

    status = gk_validate_module(&capsule, limits);
    if (status != GK_OK) return status;

    status = gk_execute(runtime, &capsule, request, limits, result);
    if (status != GK_OK) {
        result->output_len = 0;
        return status;
    }

    status = gk_validate_output(result, limits);
    if (status != GK_OK) {
        result->output_len = 0;
        return status;
    }

    status = gk_emit_receipt(vector, &capsule, request, result, receipt);
    return status;
}

/* ------------------------------------------------------------------------- */
/* 6. Utility Functions                                                      */
/* ------------------------------------------------------------------------- */

GKStatus gk_preserve_error(GKStatus primary, GKStatus cleanup) {
    if (primary != GK_OK) return primary;
    return cleanup;
}

GKStatus gk_check_test_summary(const GKTestSummary *s) {
    if (!s) return GK_ERR_NULL;
    if (s->attempted == 0) return GK_ERR_INTERNAL;
    if (s->failed != 0) return GK_ERR_INTERNAL;
    if (s->passed > s->attempted) return GK_ERR_INTERNAL;
    if (s->skipped > s->attempted - s->passed) return GK_ERR_INTERNAL;
    if (s->passed != s->attempted) return GK_ERR_INTERNAL;
    return GK_OK;
}
