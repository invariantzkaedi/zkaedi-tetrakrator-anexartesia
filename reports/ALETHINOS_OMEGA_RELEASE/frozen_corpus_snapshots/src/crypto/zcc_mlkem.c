/* ================================================================ */
/* ZCC CRYPTOGRAPHIC SUBSTRATE: NIST FIPS 203 ML-KEM-512/768/1024   */
/* ================================================================ */
/* File: src/crypto/zcc_mlkem.c                                     */
/* Reference Implementation: C99, FIPS 203 Compliant, Constant-Time */
/* ================================================================ */

#include "include/zcc_mlkem.h"
#include "include/zcc_pqc_util.h"
#include <string.h>

#define MLKEM_MAX_K 4
#define MLKEM_MAX_CTBYTES 1568

/* --- FIPS 202: Keccak-f[1600] and SHAKE/SHA-3 Functions --- */

static const uint64_t keccakf_rndc[24] = {
    0x0000000000000001ULL, 0x0000000000008082ULL, 0x800000000000808aULL,
    0x8000000080008000ULL, 0x000000000000808bULL, 0x0000000080000001ULL,
    0x8000000080008081ULL, 0x8000000000008009ULL, 0x000000000000008aULL,
    0x0000000000000088ULL, 0x0000000080008009ULL, 0x000000008000000aULL,
    0x000000008000808bULL, 0x800000000000008bULL, 0x8000000000008089ULL,
    0x8000000000008003ULL, 0x8000000000008002ULL, 0x8000000000000080ULL,
    0x000000000000800aULL, 0x800000008000000aULL, 0x8000000080008081ULL,
    0x8000000000008080ULL, 0x0000000080000001ULL, 0x8000000080008008ULL
};

static const unsigned int keccakf_rotc[24] = {
    1,  3,  6,  10, 15, 21, 28, 36, 45, 55, 2,  14,
    27, 41, 56, 8,  25, 43, 62, 18, 39, 61, 20, 44
};

static const unsigned int keccakf_piln[24] = {
    10, 7,  11, 17, 18, 3, 5,  16, 8,  21, 24, 4,
    15, 23, 19, 13, 12, 2, 20, 14, 22, 9,  6,  1
};

static inline uint64_t rotl64(uint64_t x, unsigned int n) {
    return (x << n) | (x >> (64 - n));
}

static void keccak_f1600(uint64_t s[25]) {
    for (int round = 0; round < 24; round++) {
        uint64_t bc[5], c[5], d[5];
        for (int i = 0; i < 5; i++)
            bc[i] = s[i] ^ s[i + 5] ^ s[i + 10] ^ s[i + 15] ^ s[i + 20];
        for (int i = 0; i < 5; i++)
            d[i] = bc[(i + 4) % 5] ^ rotl64(bc[(i + 1) % 5], 1);
        for (int i = 0; i < 25; i++)
            s[i] ^= d[i % 5];

        uint64_t cur = s[1];
        for (int i = 0; i < 24; i++) {
            unsigned int j = keccakf_piln[i];
            uint64_t tmp = s[j];
            s[j] = rotl64(cur, keccakf_rotc[i]);
            cur = tmp;
        }

        for (int j = 0; j < 25; j += 5) {
            for (int i = 0; i < 5; i++) c[i] = s[j + i];
            for (int i = 0; i < 5; i++)
                s[j + i] ^= (~c[(i + 1) % 5]) & c[(i + 2) % 5];
        }

        s[0] ^= keccakf_rndc[round];
    }
}

static void keccak_init(zcc_keccak_state *state, size_t rate) {
    memset(state->s, 0, sizeof(state->s));
    state->pos = 0;
    state->rate = rate;
}

static void keccak_absorb(zcc_keccak_state *state, const uint8_t *in, size_t inlen) {
    while (inlen > 0) {
        size_t take = state->rate - state->pos;
        if (take > inlen) take = inlen;
        uint8_t *s8 = (uint8_t *)state->s;
        for (size_t i = 0; i < take; i++) s8[state->pos + i] ^= in[i];
        state->pos += take;
        in += take;
        inlen -= take;
        if (state->pos == state->rate) {
            keccak_f1600(state->s);
            state->pos = 0;
        }
    }
}

static void keccak_finalize(zcc_keccak_state *state, uint8_t domain) {
    uint8_t *s8 = (uint8_t *)state->s;
    s8[state->pos] ^= domain;
    s8[state->rate - 1] ^= 0x80;
    keccak_f1600(state->s);
    state->pos = 0;
}

static void keccak_squeeze(zcc_keccak_state *state, uint8_t *out, size_t outlen) {
    while (outlen > 0) {
        if (state->pos == state->rate) {
            keccak_f1600(state->s);
            state->pos = 0;
        }
        size_t take = state->rate - state->pos;
        if (take > outlen) take = outlen;
        uint8_t *s8 = (uint8_t *)state->s;
        memcpy(out, s8 + state->pos, take);
        state->pos += take;
        out += take;
        outlen -= take;
    }
}

void zcc_shake128_init(zcc_keccak_state *state) { keccak_init(state, 168); }
void zcc_shake128_absorb(zcc_keccak_state *state, const uint8_t *in, size_t inlen) { keccak_absorb(state, in, inlen); }
void zcc_shake128_finalize(zcc_keccak_state *state) { keccak_finalize(state, 0x1F); }
void zcc_shake128_squeeze(zcc_keccak_state *state, uint8_t *out, size_t outlen) { keccak_squeeze(state, out, outlen); }

void zcc_shake256_init(zcc_keccak_state *state) { keccak_init(state, 136); }
void zcc_shake256_absorb(zcc_keccak_state *state, const uint8_t *in, size_t inlen) { keccak_absorb(state, in, inlen); }
void zcc_shake256_finalize(zcc_keccak_state *state) { keccak_finalize(state, 0x1F); }
void zcc_shake256_squeeze(zcc_keccak_state *state, uint8_t *out, size_t outlen) { keccak_squeeze(state, out, outlen); }

void zcc_shake256(uint8_t *out, size_t outlen, const uint8_t *in, size_t inlen) {
    zcc_keccak_state s;
    zcc_shake256_init(&s);
    zcc_shake256_absorb(&s, in, inlen);
    zcc_shake256_finalize(&s);
    zcc_shake256_squeeze(&s, out, outlen);
    zcc_pqc_secure_zero(&s, sizeof(s));
}

void zcc_sha3_256(uint8_t out[32], const uint8_t *in, size_t inlen) {
    zcc_keccak_state s;
    keccak_init(&s, 136);
    keccak_absorb(&s, in, inlen);
    keccak_finalize(&s, 0x06);
    keccak_squeeze(&s, out, 32);
    zcc_pqc_secure_zero(&s, sizeof(s));
}

void zcc_sha3_512(uint8_t out[64], const uint8_t *in, size_t inlen) {
    zcc_keccak_state s;
    keccak_init(&s, 72);
    keccak_absorb(&s, in, inlen);
    keccak_finalize(&s, 0x06);
    keccak_squeeze(&s, out, 64);
    zcc_pqc_secure_zero(&s, sizeof(s));
}

/* --- Modular Arithmetic and Number Theoretic Transform (NTT) --- */

#define MONT 2285  /* 2^16 mod 3329 */
#define QINV -3327 /* q^-1 mod 2^16 */

int16_t zcc_montgomery_reduce(int32_t a) {
    int16_t t = (int16_t)((uint32_t)a * (uint32_t)(int32_t)QINV);
    int32_t u = (a - (int32_t)t * MLKEM_Q) >> 16;
    return (int16_t)u;
}

int16_t zcc_barrett_reduce(int16_t a) {
    int32_t t = ((int32_t)a * 20159 + (1L << 25)) >> 26;
    t *= MLKEM_Q;
    return (int16_t)(a - t);
}

static const int16_t zetas[128] = {
    -1044,  -758,  -359, -1517,  1493,  1422,   287,   202,
     -171,   622,  1577,   182,   962, -1202, -1474,  1468,
      573, -1325,   264,   383,  -829,  1458, -1602,  -130,
     -681,  1017,   732,   608, -1542,   411,  -205, -1571,
     1223,   652,  -552,  1015, -1293,  1491,  -282, -1544,
      516,    -8,  -320,  -666, -1618, -1162,   126,  1469,
     -853,   -90,  -271,   830,   107, -1421,  -247,  -951,
     -398,   961, -1508,  -725,   448, -1065,   677, -1275,
    -1103,   430,   555,   843, -1251,   871,  1550,   105,
      422,   587,   177,  -235,  -291,  -460,  1574,  1653,
     -246,   778,  1159,  -147,  -777,  1483,  -602,  1119,
    -1590,   644,  -872,   349,   418,   329,  -156,   -75,
      817,  1097,   603,   610,  1322, -1285, -1465,   384,
    -1215,  -136,  1218, -1335,  -874,   220, -1187, -1659,
    -1185, -1530, -1278,   794, -1510,  -854,  -870,   478,
     -108,  -308,   996,   991,   958, -1460,  1522,  1628
};

void zcc_ntt(int16_t r[256]) {
    int k = 1;
    for (int len = 128; len >= 2; len >>= 1) {
        for (int start = 0; start < 256; start += (len << 1)) {
            int16_t zeta = zetas[k++];
            for (int j = start; j < start + len; j++) {
                int16_t t = zcc_montgomery_reduce((int32_t)zeta * r[j + len]);
                r[j + len] = r[j] - t;
                r[j] = r[j] + t;
            }
        }
    }
}

void zcc_invntt(int16_t r[256]) {
    int k = 127;
    for (int len = 2; len <= 128; len <<= 1) {
        for (int start = 0; start < 256; start += (len << 1)) {
            int16_t zeta = zetas[k--];
            for (int j = start; j < start + len; j++) {
                int16_t t = r[j];
                r[j] = zcc_barrett_reduce(t + r[j + len]);
                r[j + len] = zcc_montgomery_reduce((int32_t)zeta * (r[j + len] - t));
            }
        }
    }
    for (int j = 0; j < 256; j++) {
        r[j] = zcc_montgomery_reduce((int32_t)r[j] * 1441);
    }
}

static void poly_tomont(zcc_poly *r) {
    const int16_t f = 1353;
    for (int i = 0; i < MLKEM_N; i++) {
        r->coeffs[i] = zcc_montgomery_reduce((int32_t)r->coeffs[i] * f);
    }
}

void zcc_poly_basemul_montgomery(int16_t r[2], const int16_t a[2], const int16_t b[2], int16_t zeta) {
    int16_t t0 = zcc_montgomery_reduce((int32_t)a[1] * b[1]);
    t0 = zcc_montgomery_reduce((int32_t)t0 * zeta);
    t0 += zcc_montgomery_reduce((int32_t)a[0] * b[0]);

    int16_t t1 = zcc_montgomery_reduce((int32_t)a[0] * b[1]);
    t1 += zcc_montgomery_reduce((int32_t)a[1] * b[0]);

    r[0] = t0;
    r[1] = t1;
}

static void poly_basemul(zcc_poly *r, const zcc_poly *a, const zcc_poly *b) {
    for (int i = 0; i < MLKEM_N / 4; i++) {
        zcc_poly_basemul_montgomery(&r->coeffs[4 * i],
                                    &a->coeffs[4 * i],
                                    &b->coeffs[4 * i],
                                    zetas[64 + i]);
        zcc_poly_basemul_montgomery(&r->coeffs[4 * i + 2],
                                    &a->coeffs[4 * i + 2],
                                    &b->coeffs[4 * i + 2],
                                    (int16_t)(-zetas[64 + i]));
    }
}

static void poly_reduce(zcc_poly *r) {
    for (int i = 0; i < MLKEM_N; i++)
        r->coeffs[i] = zcc_barrett_reduce(r->coeffs[i]);
}

static void poly_add(zcc_poly *r, const zcc_poly *a, const zcc_poly *b) {
    for (int i = 0; i < MLKEM_N; i++)
        r->coeffs[i] = a->coeffs[i] + b->coeffs[i];
}

static void poly_sub(zcc_poly *r, const zcc_poly *a, const zcc_poly *b) {
    for (int i = 0; i < MLKEM_N; i++)
        r->coeffs[i] = a->coeffs[i] - b->coeffs[i];
}

/* --- Sampling: PRF & Centered Binomial Distribution (CBD2 & CBD3) --- */

static uint32_t load32_littleendian(const uint8_t x[4]) {
    return (uint32_t)x[0] | ((uint32_t)x[1] << 8) | ((uint32_t)x[2] << 16) | ((uint32_t)x[3] << 24);
}

static uint32_t load24_littleendian(const uint8_t x[3]) {
    return (uint32_t)x[0] | ((uint32_t)x[1] << 8) | ((uint32_t)x[2] << 16);
}

static void cbd2(zcc_poly *r, const uint8_t buf[128]) {
    for (int i = 0; i < MLKEM_N / 8; i++) {
        uint32_t t = load32_littleendian(buf + 4 * i);
        uint32_t d = t & 0x55555555U;
        d += (t >> 1) & 0x55555555U;
        for (int j = 0; j < 8; j++) {
            int16_t a = (int16_t)((d >> (4 * j)) & 0x3U);
            int16_t b = (int16_t)((d >> (4 * j + 2)) & 0x3U);
            r->coeffs[8 * i + j] = a - b;
        }
    }
}

static void cbd3(zcc_poly *r, const uint8_t buf[192]) {
    for (int i = 0; i < MLKEM_N / 4; i++) {
        uint32_t t = load24_littleendian(buf + 3 * i);
        uint32_t d = t & 0x00249249U;
        d += (t >> 1) & 0x00249249U;
        d += (t >> 2) & 0x00249249U;
        for (int j = 0; j < 4; j++) {
            int16_t a = (int16_t)((d >> (6 * j)) & 0x7U);
            int16_t b = (int16_t)((d >> (6 * j + 3)) & 0x7U);
            r->coeffs[4 * i + j] = a - b;
        }
    }
}

static void prf_cbd(zcc_poly *r, int eta, const uint8_t seed[32], uint8_t nonce) {
    uint8_t extseed[33];
    memcpy(extseed, seed, 32);
    extseed[32] = nonce;
    if (eta == 3) {
        uint8_t buf[192];
        zcc_shake256(buf, sizeof(buf), extseed, sizeof(extseed));
        cbd3(r, buf);
        zcc_pqc_secure_zero(buf, sizeof(buf));
    } else {
        uint8_t buf[128];
        zcc_shake256(buf, sizeof(buf), extseed, sizeof(extseed));
        cbd2(r, buf);
        zcc_pqc_secure_zero(buf, sizeof(buf));
    }
    zcc_pqc_secure_zero(extseed, sizeof(extseed));
}

/* --- Matrix Generation A from Seed rho via Rejection Sampling --- */

static void gen_matrix_entry(zcc_poly *a, const uint8_t rho[32], uint8_t i, uint8_t j) {
    uint8_t extseed[34];
    memcpy(extseed, rho, 32);
    extseed[32] = j;
    extseed[33] = i;

    zcc_keccak_state state;
    zcc_shake128_init(&state);
    zcc_shake128_absorb(&state, extseed, 34);
    zcc_shake128_finalize(&state);

    uint8_t buf[504];
    zcc_shake128_squeeze(&state, buf, sizeof(buf));

    int count = 0;
    int pos = 0;
    while (count < MLKEM_N) {
        if (pos + 3 > (int)sizeof(buf)) {
            zcc_shake128_squeeze(&state, buf, sizeof(buf));
            pos = 0;
        }
        uint16_t val0 = ((buf[pos + 0] >> 0) | ((uint16_t)buf[pos + 1] << 8)) & 0x0FFFU;
        uint16_t val1 = ((buf[pos + 1] >> 4) | ((uint16_t)buf[pos + 2] << 4)) & 0x0FFFU;
        pos += 3;

        if (val0 < MLKEM_Q) a->coeffs[count++] = (int16_t)val0;
        if (count < MLKEM_N && val1 < MLKEM_Q) a->coeffs[count++] = (int16_t)val1;
    }
}

/* --- Serialization: ByteEncode / ByteDecode / Compress / Decompress --- */

static inline int16_t zcc_csubq(int16_t a) {
    a -= MLKEM_Q;
    a += (a >> 15) & MLKEM_Q;
    return a;
}

static inline uint16_t zcc_poly_canon(int16_t a) {
    a = zcc_barrett_reduce(a);
    a += (a >> 15) & MLKEM_Q;
    a = zcc_csubq(a);
    return (uint16_t)a;
}

static void poly_tobytes(uint8_t r[384], const zcc_poly *a) {
    for (int i = 0; i < MLKEM_N / 2; i++) {
        uint16_t t0 = zcc_poly_canon(a->coeffs[2 * i]);
        uint16_t t1 = zcc_poly_canon(a->coeffs[2 * i + 1]);
        r[3 * i + 0] = (uint8_t)(t0 >> 0);
        r[3 * i + 1] = (uint8_t)((t0 >> 8) | (t1 << 4));
        r[3 * i + 2] = (uint8_t)(t1 >> 4);
    }
}

static void poly_frombytes(zcc_poly *r, const uint8_t a[384]) {
    for (int i = 0; i < MLKEM_N / 2; i++) {
        r->coeffs[2 * i + 0] = (int16_t)((a[3 * i + 0] >> 0) | ((uint16_t)a[3 * i + 1] << 8)) & 0xFFF;
        r->coeffs[2 * i + 1] = (int16_t)((a[3 * i + 1] >> 4) | ((uint16_t)a[3 * i + 2] << 4)) & 0xFFF;
    }
}

static void poly_compress_du10(uint8_t r[320], const zcc_poly *a) {
    uint16_t t[8];
    for (int i = 0; i < MLKEM_N / 8; i++) {
        for (int j = 0; j < 8; j++) {
            uint64_t val = zcc_poly_canon(a->coeffs[8 * i + j]);
            t[j] = (uint16_t)((((val << 10) + 1665ULL) * 1290167ULL) >> 32) & 0x3FFU;
        }
        r[10 * i + 0] = (uint8_t)(t[0] >> 0);
        r[10 * i + 1] = (uint8_t)((t[0] >> 8) | (t[1] << 2));
        r[10 * i + 2] = (uint8_t)((t[1] >> 6) | (t[2] << 4));
        r[10 * i + 3] = (uint8_t)((t[2] >> 4) | (t[3] << 6));
        r[10 * i + 4] = (uint8_t)(t[3] >> 2);
        r[10 * i + 5] = (uint8_t)(t[4] >> 0);
        r[10 * i + 6] = (uint8_t)((t[4] >> 8) | (t[5] << 2));
        r[10 * i + 7] = (uint8_t)((t[5] >> 6) | (t[6] << 4));
        r[10 * i + 8] = (uint8_t)((t[6] >> 4) | (t[7] << 6));
        r[10 * i + 9] = (uint8_t)(t[7] >> 2);
    }
}

static void poly_decompress_du10(zcc_poly *r, const uint8_t a[320]) {
    for (int i = 0; i < MLKEM_N / 8; i++) {
        uint16_t t[8];
        const uint8_t *p = a + 10 * i;
        t[0] = (p[0] >> 0) | ((uint16_t)(p[1] & 0x03U) << 8);
        t[1] = (p[1] >> 2) | ((uint16_t)(p[2] & 0x0FU) << 6);
        t[2] = (p[2] >> 4) | ((uint16_t)(p[3] & 0x3FU) << 4);
        t[3] = (p[3] >> 6) | ((uint16_t)p[4] << 2);
        t[4] = (p[5] >> 0) | ((uint16_t)(p[6] & 0x03U) << 8);
        t[5] = (p[6] >> 2) | ((uint16_t)(p[7] & 0x0FU) << 6);
        t[6] = (p[7] >> 4) | ((uint16_t)(p[8] & 0x3FU) << 4);
        t[7] = (p[8] >> 6) | ((uint16_t)p[9] << 2);
        for (int j = 0; j < 8; j++)
            r->coeffs[8 * i + j] = (int16_t)((((uint32_t)t[j] * MLKEM_Q) + 512U) >> 10);
    }
}

static void poly_compress_du11(uint8_t r[352], const zcc_poly *a) {
    uint16_t t[8];
    for (int i = 0; i < MLKEM_N / 8; i++) {
        for (int j = 0; j < 8; j++) {
            uint64_t val = zcc_poly_canon(a->coeffs[8 * i + j]);
            t[j] = (uint16_t)((((val << 11) + 1664ULL) * 2580335ULL) >> 33) & 0x7FFU;
        }
        r[11 * i + 0]  = (uint8_t)(t[0] >> 0);
        r[11 * i + 1]  = (uint8_t)((t[0] >> 8) | (t[1] << 3));
        r[11 * i + 2]  = (uint8_t)((t[1] >> 5) | (t[2] << 6));
        r[11 * i + 3]  = (uint8_t)(t[2] >> 2);
        r[11 * i + 4]  = (uint8_t)((t[2] >> 10) | (t[3] << 1));
        r[11 * i + 5]  = (uint8_t)((t[3] >> 7) | (t[4] << 4));
        r[11 * i + 6]  = (uint8_t)((t[4] >> 4) | (t[5] << 7));
        r[11 * i + 7]  = (uint8_t)(t[5] >> 1);
        r[11 * i + 8]  = (uint8_t)((t[5] >> 9) | (t[6] << 2));
        r[11 * i + 9]  = (uint8_t)((t[6] >> 6) | (t[7] << 5));
        r[11 * i + 10] = (uint8_t)(t[7] >> 3);
    }
}

static void poly_decompress_du11(zcc_poly *r, const uint8_t a[352]) {
    for (int i = 0; i < MLKEM_N / 8; i++) {
        uint16_t t[8];
        const uint8_t *p = a + 11 * i;
        t[0] = (p[0] >> 0) | ((uint16_t)(p[1] & 0x07U) << 8);
        t[1] = (p[1] >> 3) | ((uint16_t)(p[2] & 0x3FU) << 5);
        t[2] = (p[2] >> 6) | ((uint16_t)p[3] << 2) | ((uint16_t)(p[4] & 0x01U) << 10);
        t[3] = (p[4] >> 1) | ((uint16_t)(p[5] & 0x0FU) << 7);
        t[4] = (p[5] >> 4) | ((uint16_t)(p[6] & 0x7FU) << 4);
        t[5] = (p[6] >> 7) | ((uint16_t)p[7] << 1) | ((uint16_t)(p[8] & 0x03U) << 9);
        t[6] = (p[8] >> 2) | ((uint16_t)(p[9] & 0x1FU) << 6);
        t[7] = (p[9] >> 5) | ((uint16_t)p[10] << 3);
        for (int j = 0; j < 8; j++)
            r->coeffs[8 * i + j] = (int16_t)((((uint32_t)t[j] * MLKEM_Q) + 1024U) >> 11);
    }
}

static void poly_compress_dv4(uint8_t r[128], const zcc_poly *a) {
    for (int i = 0; i < MLKEM_N / 2; i++) {
        uint32_t v0 = zcc_poly_canon(a->coeffs[2 * i]);
        uint32_t v1 = zcc_poly_canon(a->coeffs[2 * i + 1]);
        uint8_t t0 = (uint8_t)((((v0 << 4) + 1665U) * 80635U) >> 28) & 0x0FU;
        uint8_t t1 = (uint8_t)((((v1 << 4) + 1665U) * 80635U) >> 28) & 0x0FU;
        r[i] = t0 | (uint8_t)(t1 << 4);
    }
}

static void poly_decompress_dv4(zcc_poly *r, const uint8_t a[128]) {
    for (int i = 0; i < MLKEM_N / 2; i++) {
        uint8_t t0 = a[i] & 0x0FU;
        uint8_t t1 = a[i] >> 4;
        r->coeffs[2 * i + 0] = (int16_t)((((uint32_t)t0 * MLKEM_Q) + 8U) >> 4);
        r->coeffs[2 * i + 1] = (int16_t)((((uint32_t)t1 * MLKEM_Q) + 8U) >> 4);
    }
}

static void poly_compress_dv5(uint8_t r[160], const zcc_poly *a) {
    uint8_t t[8];
    for (int i = 0; i < MLKEM_N / 8; i++) {
        for (int j = 0; j < 8; j++) {
            uint64_t v = zcc_poly_canon(a->coeffs[8 * i + j]);
            t[j] = (uint8_t)((((v << 5) + 1665ULL) * 80635ULL) >> 28) & 0x1FU;
        }
        r[5 * i + 0] = (uint8_t)(t[0] | (t[1] << 5));
        r[5 * i + 1] = (uint8_t)((t[1] >> 3) | (t[2] << 2) | (t[3] << 7));
        r[5 * i + 2] = (uint8_t)((t[3] >> 1) | (t[4] << 4));
        r[5 * i + 3] = (uint8_t)((t[4] >> 4) | (t[5] << 1) | (t[6] << 6));
        r[5 * i + 4] = (uint8_t)((t[6] >> 2) | (t[7] << 3));
    }
}

static void poly_decompress_dv5(zcc_poly *r, const uint8_t a[160]) {
    for (int i = 0; i < MLKEM_N / 8; i++) {
        const uint8_t *p = a + 5 * i;
        uint8_t t[8];
        t[0] = p[0] & 0x1FU;
        t[1] = ((p[0] >> 5) | (p[1] << 3)) & 0x1FU;
        t[2] = (p[1] >> 2) & 0x1FU;
        t[3] = ((p[1] >> 7) | (p[2] << 1)) & 0x1FU;
        t[4] = ((p[2] >> 4) | (p[3] << 4)) & 0x1FU;
        t[5] = (p[3] >> 1) & 0x1FU;
        t[6] = ((p[3] >> 6) | (p[4] << 2)) & 0x1FU;
        t[7] = (p[4] >> 3) & 0x1FU;
        for (int j = 0; j < 8; j++)
            r->coeffs[8 * i + j] = (int16_t)((((uint32_t)t[j] * MLKEM_Q) + 16U) >> 5);
    }
}

static void poly_frommsg(zcc_poly *r, const uint8_t msg[32]) {
    for (int i = 0; i < 32; i++) {
        for (int j = 0; j < 8; j++) {
            uint16_t mask = (uint16_t)(-((int16_t)((msg[i] >> j) & 1)));
            r->coeffs[8 * i + j] = (int16_t)(mask & ((MLKEM_Q + 1) / 2));
        }
    }
}

static void poly_tomsg(uint8_t msg[32], const zcc_poly *a) {
    for (int i = 0; i < 32; i++) {
        msg[i] = 0;
        for (int j = 0; j < 8; j++) {
            uint32_t t = zcc_poly_canon(a->coeffs[8 * i + j]);
            t <<= 1;
            t += 1665;
            t *= 80635;
            t >>= 28;
            t &= 1;
            msg[i] |= (uint8_t)(t << j);
        }
    }
}

int zcc_ct_memcmp(const uint8_t *a, const uint8_t *b, size_t len) {
    uint8_t r = 0;
    for (size_t i = 0; i < len; i++) r |= a[i] ^ b[i];
    return -(int)(r != 0);
}

void zcc_ct_cmov(uint8_t *r, const uint8_t *x, size_t len, uint8_t b) {
    uint8_t mask = (uint8_t)(0U - (unsigned int)(b != 0));
    for (size_t i = 0; i < len; i++)
        r[i] ^= mask & (x[i] ^ r[i]);
}

typedef struct {
    int k;
    int eta1;
    int du_bytes;
    int dv_bytes;
    size_t pk_bytes;
    size_t sk_bytes;
    size_t ct_bytes;
} mlkem_cfg_t;

static int mlkem_get_cfg(zcc_mlkem_param_t param, mlkem_cfg_t *cfg) {
    if (!cfg) return -1;
    switch (param) {
        case ZCC_MLKEM_512:
            cfg->k = 2; cfg->eta1 = 3; cfg->du_bytes = 320; cfg->dv_bytes = 128;
            cfg->pk_bytes = MLKEM512_PUBLICKEYBYTES;
            cfg->sk_bytes = MLKEM512_SECRETKEYBYTES;
            cfg->ct_bytes = MLKEM512_CIPHERTEXTBYTES;
            return 0;
        case ZCC_MLKEM_768:
            cfg->k = 3; cfg->eta1 = 2; cfg->du_bytes = 320; cfg->dv_bytes = 128;
            cfg->pk_bytes = MLKEM768_PUBLICKEYBYTES;
            cfg->sk_bytes = MLKEM768_SECRETKEYBYTES;
            cfg->ct_bytes = MLKEM768_CIPHERTEXTBYTES;
            return 0;
        case ZCC_MLKEM_1024:
            cfg->k = 4; cfg->eta1 = 2; cfg->du_bytes = 352; cfg->dv_bytes = 160;
            cfg->pk_bytes = MLKEM1024_PUBLICKEYBYTES;
            cfg->sk_bytes = MLKEM1024_SECRETKEYBYTES;
            cfg->ct_bytes = MLKEM1024_CIPHERTEXTBYTES;
            return 0;
        default:
            return -1;
    }
}

static int pk_check_modulus_k(const uint8_t *pk, int k) {
    for (int idx = 0; idx < k; idx++) {
        const uint8_t *a = pk + 384 * idx;
        for (int i = 0; i < MLKEM_N / 2; i++) {
            uint16_t c0 = (uint16_t)((a[3 * i + 0] >> 0) | ((uint16_t)a[3 * i + 1] << 8)) & 0x0FFFU;
            uint16_t c1 = (uint16_t)((a[3 * i + 1] >> 4) | ((uint16_t)a[3 * i + 2] << 4)) & 0x0FFFU;
            if (c0 >= MLKEM_Q || c1 >= MLKEM_Q) return -1;
        }
    }
    return 0;
}

static void kpke_encrypt_cfg(const mlkem_cfg_t *cfg,
                             uint8_t *ct,
                             const uint8_t *pk,
                             const uint8_t m[32],
                             const uint8_t r_seed[32]) {
    const int k = cfg->k;
    const uint8_t *rho = pk + 384 * k;
    zcc_poly a[MLKEM_MAX_K][MLKEM_MAX_K];
    for (int i = 0; i < k; i++)
        for (int j = 0; j < k; j++)
            gen_matrix_entry(&a[i][j], rho, (uint8_t)i, (uint8_t)j);

    zcc_poly sp[MLKEM_MAX_K], ep[MLKEM_MAX_K], epp;
    uint8_t nonce = 0;
    for (int i = 0; i < k; i++) prf_cbd(&sp[i], cfg->eta1, r_seed, nonce++);
    for (int i = 0; i < k; i++) prf_cbd(&ep[i], 2, r_seed, nonce++);
    prf_cbd(&epp, 2, r_seed, nonce++);

    for (int i = 0; i < k; i++) {
        zcc_ntt(sp[i].coeffs);
        poly_reduce(&sp[i]);
    }

    zcc_poly u[MLKEM_MAX_K];
    for (int i = 0; i < k; i++) {
        zcc_poly tmp;
        memset(&u[i], 0, sizeof(zcc_poly));
        for (int j = 0; j < k; j++) {
            poly_basemul(&tmp, &a[j][i], &sp[j]);
            poly_add(&u[i], &u[i], &tmp);
        }
        poly_reduce(&u[i]);
        zcc_invntt(u[i].coeffs);
        poly_add(&u[i], &u[i], &ep[i]);
        poly_reduce(&u[i]);
    }

    zcc_poly t_vec, v, mp;
    memset(&v, 0, sizeof(zcc_poly));
    for (int i = 0; i < k; i++) {
        poly_frombytes(&t_vec, pk + 384 * i);
        zcc_poly tmp;
        poly_basemul(&tmp, &t_vec, &sp[i]);
        poly_add(&v, &v, &tmp);
    }
    poly_reduce(&v);
    zcc_invntt(v.coeffs);
    poly_frommsg(&mp, m);
    poly_add(&v, &v, &epp);
    poly_add(&v, &v, &mp);
    poly_reduce(&v);

    for (int i = 0; i < k; i++) {
        if (cfg->du_bytes == 352) poly_compress_du11(ct + 352 * i, &u[i]);
        else poly_compress_du10(ct + 320 * i, &u[i]);
    }
    if (cfg->dv_bytes == 160) poly_compress_dv5(ct + cfg->du_bytes * k, &v);
    else poly_compress_dv4(ct + cfg->du_bytes * k, &v);

    zcc_pqc_secure_zero(sp, sizeof(sp));
    zcc_pqc_secure_zero(ep, sizeof(ep));
    zcc_pqc_secure_zero(&epp, sizeof(epp));
    zcc_pqc_secure_zero(&mp, sizeof(mp));
}

int zcc_mlkem_validate_pk(zcc_mlkem_param_t param, const uint8_t *pk, size_t pk_len) {
    mlkem_cfg_t cfg;
    if (!pk || mlkem_get_cfg(param, &cfg) != 0) return -1;
    if (pk_len != cfg.pk_bytes) return -1;
    return pk_check_modulus_k(pk, cfg.k);
}

int zcc_mlkem_validate_sk(zcc_mlkem_param_t param, const uint8_t *sk, size_t sk_len) {
    mlkem_cfg_t cfg;
    if (!sk || mlkem_get_cfg(param, &cfg) != 0) return -1;
    if (sk_len != cfg.sk_bytes) return -1;

    const uint8_t *pk = sk + 384 * cfg.k;
    const uint8_t *h = pk + cfg.pk_bytes;
    if (pk_check_modulus_k(pk, cfg.k) != 0) return -1;

    uint8_t h_check[32];
    zcc_sha3_256(h_check, pk, cfg.pk_bytes);
    int rc = zcc_ct_memcmp(h_check, h, 32);
    zcc_pqc_secure_zero(h_check, sizeof(h_check));
    return (rc == 0) ? 0 : -1;
}

int zcc_mlkem_keygen_derand(zcc_mlkem_param_t param,
                            uint8_t *pk,
                            uint8_t *sk,
                            const uint8_t d[32],
                            const uint8_t z[32]) {
    mlkem_cfg_t cfg;
    if (!pk || !sk || !d || !z || mlkem_get_cfg(param, &cfg) != 0) return -1;
    const int k = cfg.k;

    uint8_t buf[64];
    uint8_t d_k[33];
    memcpy(d_k, d, 32);
    d_k[32] = (uint8_t)k;
    zcc_sha3_512(buf, d_k, 33);
    const uint8_t *rho = buf;
    const uint8_t *sigma = buf + 32;

    zcc_poly a[MLKEM_MAX_K][MLKEM_MAX_K];
    for (int i = 0; i < k; i++)
        for (int j = 0; j < k; j++)
            gen_matrix_entry(&a[i][j], rho, (uint8_t)i, (uint8_t)j);

    uint8_t nonce = 0;
    zcc_poly s[MLKEM_MAX_K], e[MLKEM_MAX_K];
    for (int i = 0; i < k; i++) prf_cbd(&s[i], cfg.eta1, sigma, nonce++);
    for (int i = 0; i < k; i++) prf_cbd(&e[i], cfg.eta1, sigma, nonce++);

    for (int i = 0; i < k; i++) {
        zcc_ntt(s[i].coeffs);
        poly_reduce(&s[i]);
        zcc_ntt(e[i].coeffs);
        poly_reduce(&e[i]);
    }

    zcc_poly t[MLKEM_MAX_K];
    for (int i = 0; i < k; i++) {
        zcc_poly tmp;
        memset(&t[i], 0, sizeof(zcc_poly));
        for (int j = 0; j < k; j++) {
            poly_basemul(&tmp, &a[i][j], &s[j]);
            poly_add(&t[i], &t[i], &tmp);
        }
        poly_reduce(&t[i]);
        poly_tomont(&t[i]);
        poly_add(&t[i], &t[i], &e[i]);
        poly_reduce(&t[i]);
    }

    for (int i = 0; i < k; i++)
        poly_tobytes(pk + 384 * i, &t[i]);
    memcpy(pk + 384 * k, rho, 32);

    for (int i = 0; i < k; i++)
        poly_tobytes(sk + 384 * i, &s[i]);
    memcpy(sk + 384 * k, pk, cfg.pk_bytes);
    zcc_sha3_256(sk + 384 * k + cfg.pk_bytes, pk, cfg.pk_bytes);
    memcpy(sk + cfg.sk_bytes - 32, z, 32);

    zcc_pqc_secure_zero(buf, sizeof(buf));
    zcc_pqc_secure_zero(d_k, sizeof(d_k));
    zcc_pqc_secure_zero(s, sizeof(s));
    zcc_pqc_secure_zero(e, sizeof(e));
    return 0;
}

int zcc_mlkem_keygen(zcc_mlkem_param_t param, uint8_t *pk, uint8_t *sk) {
    mlkem_cfg_t cfg;
    if (!pk || !sk || mlkem_get_cfg(param, &cfg) != 0) return -1;
    uint8_t d[32], z[32];
    if (zcc_pqc_os_random(d, sizeof(d)) != 0 || zcc_pqc_os_random(z, sizeof(z)) != 0) {
        zcc_pqc_secure_zero(d, sizeof(d));
        zcc_pqc_secure_zero(z, sizeof(z));
        memset(pk, 0, cfg.pk_bytes);
        zcc_pqc_secure_zero(sk, cfg.sk_bytes);
        return -1;
    }
    int rc = zcc_mlkem_keygen_derand(param, pk, sk, d, z);
    zcc_pqc_secure_zero(d, sizeof(d));
    zcc_pqc_secure_zero(z, sizeof(z));
    return rc;
}

int zcc_mlkem_encaps_derand(zcc_mlkem_param_t param,
                            uint8_t *ct,
                            uint8_t ss[32],
                            const uint8_t *pk,
                            const uint8_t m[32]) {
    mlkem_cfg_t cfg;
    if (!ct || !ss || !pk || !m || mlkem_get_cfg(param, &cfg) != 0) return -1;
    if (pk_check_modulus_k(pk, cfg.k) != 0) return -1;

    uint8_t buf[64], kr[64];
    memcpy(buf, m, 32);
    zcc_sha3_256(buf + 32, pk, cfg.pk_bytes);
    zcc_sha3_512(kr, buf, 64);

    kpke_encrypt_cfg(&cfg, ct, pk, m, kr + 32);
    memcpy(ss, kr, 32);

    zcc_pqc_secure_zero(buf, sizeof(buf));
    zcc_pqc_secure_zero(kr, sizeof(kr));
    return 0;
}

int zcc_mlkem_encaps(zcc_mlkem_param_t param, uint8_t *ct, uint8_t ss[32], const uint8_t *pk) {
    mlkem_cfg_t cfg;
    if (!ct || !ss || !pk || mlkem_get_cfg(param, &cfg) != 0) return -1;
    uint8_t m[32];
    if (zcc_pqc_os_random(m, sizeof(m)) != 0) {
        zcc_pqc_secure_zero(m, sizeof(m));
        zcc_pqc_secure_zero(ss, 32);
        return -1;
    }
    int rc = zcc_mlkem_encaps_derand(param, ct, ss, pk, m);
    zcc_pqc_secure_zero(m, sizeof(m));
    return rc;
}

int zcc_mlkem_decaps(zcc_mlkem_param_t param, uint8_t ss[32], const uint8_t *ct, const uint8_t *sk) {
    mlkem_cfg_t cfg;
    if (!ss || !ct || !sk || mlkem_get_cfg(param, &cfg) != 0) return -1;
    const int k = cfg.k;

    const uint8_t *pk = sk + 384 * k;
    const uint8_t *h = pk + cfg.pk_bytes;
    const uint8_t *z = sk + cfg.sk_bytes - 32;

    uint8_t h_check[32];
    zcc_sha3_256(h_check, pk, cfg.pk_bytes);
    if (zcc_ct_memcmp(h_check, h, 32) != 0) {
        zcc_pqc_secure_zero(h_check, sizeof(h_check));
        return -1;
    }

    zcc_poly u[MLKEM_MAX_K], v;
    for (int i = 0; i < k; i++) {
        if (cfg.du_bytes == 352) poly_decompress_du11(&u[i], ct + 352 * i);
        else poly_decompress_du10(&u[i], ct + 320 * i);
    }
    if (cfg.dv_bytes == 160) poly_decompress_dv5(&v, ct + cfg.du_bytes * k);
    else poly_decompress_dv4(&v, ct + cfg.du_bytes * k);

    zcc_poly s[MLKEM_MAX_K];
    for (int i = 0; i < k; i++)
        poly_frombytes(&s[i], sk + 384 * i);

    for (int i = 0; i < k; i++) {
        zcc_ntt(u[i].coeffs);
        poly_reduce(&u[i]);
    }

    zcc_poly su;
    memset(&su, 0, sizeof(zcc_poly));
    for (int i = 0; i < k; i++) {
        zcc_poly tmp;
        poly_basemul(&tmp, &s[i], &u[i]);
        poly_add(&su, &su, &tmp);
    }
    poly_reduce(&su);
    zcc_invntt(su.coeffs);

    zcc_poly mp;
    poly_sub(&mp, &v, &su);
    poly_reduce(&mp);

    uint8_t m_prime[32];
    poly_tomsg(m_prime, &mp);

    uint8_t buf[64], kr_prime[64];
    memcpy(buf, m_prime, 32);
    memcpy(buf + 32, h, 32);
    zcc_sha3_512(kr_prime, buf, 64);

    uint8_t ct_prime[MLKEM_MAX_CTBYTES];
    kpke_encrypt_cfg(&cfg, ct_prime, pk, m_prime, kr_prime + 32);

    int fail = zcc_ct_memcmp(ct, ct_prime, cfg.ct_bytes);

    uint8_t j_in[32 + MLKEM_MAX_CTBYTES];
    memcpy(j_in, z, 32);
    memcpy(j_in + 32, ct, cfg.ct_bytes);
    uint8_t k_fail[32];
    zcc_shake256(k_fail, 32, j_in, 32U + cfg.ct_bytes);

    memcpy(ss, kr_prime, 32);
    zcc_ct_cmov(ss, k_fail, 32, (uint8_t)(fail != 0));

    zcc_pqc_secure_zero(h_check, sizeof(h_check));
    zcc_pqc_secure_zero(s, sizeof(s));
    zcc_pqc_secure_zero(&su, sizeof(su));
    zcc_pqc_secure_zero(&mp, sizeof(mp));
    zcc_pqc_secure_zero(m_prime, sizeof(m_prime));
    zcc_pqc_secure_zero(buf, sizeof(buf));
    zcc_pqc_secure_zero(kr_prime, sizeof(kr_prime));
    zcc_pqc_secure_zero(j_in, sizeof(j_in));
    zcc_pqc_secure_zero(k_fail, sizeof(k_fail));
    return 0;
}

/* --- Explicit Parameter Wrappers (512, 768, 1024) --- */

int zcc_mlkem512_keypair_derand(uint8_t pk[MLKEM512_PUBLICKEYBYTES],
                                uint8_t sk[MLKEM512_SECRETKEYBYTES],
                                const uint8_t d[32],
                                const uint8_t z[32]) {
    return zcc_mlkem_keygen_derand(ZCC_MLKEM_512, pk, sk, d, z);
}
int zcc_mlkem512_keypair(uint8_t pk[MLKEM512_PUBLICKEYBYTES],
                         uint8_t sk[MLKEM512_SECRETKEYBYTES]) {
    return zcc_mlkem_keygen(ZCC_MLKEM_512, pk, sk);
}
int zcc_mlkem512_encaps_derand(uint8_t ct[MLKEM512_CIPHERTEXTBYTES],
                               uint8_t ss[MLKEM512_BYTES],
                               const uint8_t pk[MLKEM512_PUBLICKEYBYTES],
                               const uint8_t m[32]) {
    return zcc_mlkem_encaps_derand(ZCC_MLKEM_512, ct, ss, pk, m);
}
int zcc_mlkem512_encaps(uint8_t ct[MLKEM512_CIPHERTEXTBYTES],
                        uint8_t ss[MLKEM512_BYTES],
                        const uint8_t pk[MLKEM512_PUBLICKEYBYTES]) {
    return zcc_mlkem_encaps(ZCC_MLKEM_512, ct, ss, pk);
}
int zcc_mlkem512_decaps(uint8_t ss[MLKEM512_BYTES],
                        const uint8_t ct[MLKEM512_CIPHERTEXTBYTES],
                        const uint8_t sk[MLKEM512_SECRETKEYBYTES]) {
    return zcc_mlkem_decaps(ZCC_MLKEM_512, ss, ct, sk);
}

int zcc_mlkem768_keypair_derand(uint8_t pk[MLKEM768_PUBLICKEYBYTES],
                                uint8_t sk[MLKEM768_SECRETKEYBYTES],
                                const uint8_t d[32],
                                const uint8_t z[32]) {
    return zcc_mlkem_keygen_derand(ZCC_MLKEM_768, pk, sk, d, z);
}
int zcc_mlkem768_keypair(uint8_t pk[MLKEM768_PUBLICKEYBYTES],
                         uint8_t sk[MLKEM768_SECRETKEYBYTES]) {
    return zcc_mlkem_keygen(ZCC_MLKEM_768, pk, sk);
}
int zcc_mlkem768_encaps_derand(uint8_t ct[MLKEM768_CIPHERTEXTBYTES],
                               uint8_t ss[MLKEM768_BYTES],
                               const uint8_t pk[MLKEM768_PUBLICKEYBYTES],
                               const uint8_t m[32]) {
    return zcc_mlkem_encaps_derand(ZCC_MLKEM_768, ct, ss, pk, m);
}
int zcc_mlkem768_encaps(uint8_t ct[MLKEM768_CIPHERTEXTBYTES],
                        uint8_t ss[MLKEM768_BYTES],
                        const uint8_t pk[MLKEM768_PUBLICKEYBYTES]) {
    return zcc_mlkem_encaps(ZCC_MLKEM_768, ct, ss, pk);
}
int zcc_mlkem768_decaps(uint8_t ss[MLKEM768_BYTES],
                        const uint8_t ct[MLKEM768_CIPHERTEXTBYTES],
                        const uint8_t sk[MLKEM768_SECRETKEYBYTES]) {
    return zcc_mlkem_decaps(ZCC_MLKEM_768, ss, ct, sk);
}

int zcc_mlkem1024_keypair_derand(uint8_t pk[MLKEM1024_PUBLICKEYBYTES],
                                 uint8_t sk[MLKEM1024_SECRETKEYBYTES],
                                 const uint8_t d[32],
                                 const uint8_t z[32]) {
    return zcc_mlkem_keygen_derand(ZCC_MLKEM_1024, pk, sk, d, z);
}
int zcc_mlkem1024_keypair(uint8_t pk[MLKEM1024_PUBLICKEYBYTES],
                          uint8_t sk[MLKEM1024_SECRETKEYBYTES]) {
    return zcc_mlkem_keygen(ZCC_MLKEM_1024, pk, sk);
}
int zcc_mlkem1024_encaps_derand(uint8_t ct[MLKEM1024_CIPHERTEXTBYTES],
                                uint8_t ss[MLKEM1024_BYTES],
                                const uint8_t pk[MLKEM1024_PUBLICKEYBYTES],
                                const uint8_t m[32]) {
    return zcc_mlkem_encaps_derand(ZCC_MLKEM_1024, ct, ss, pk, m);
}
int zcc_mlkem1024_encaps(uint8_t ct[MLKEM1024_CIPHERTEXTBYTES],
                         uint8_t ss[MLKEM1024_BYTES],
                         const uint8_t pk[MLKEM1024_PUBLICKEYBYTES]) {
    return zcc_mlkem_encaps(ZCC_MLKEM_1024, ct, ss, pk);
}
int zcc_mlkem1024_decaps(uint8_t ss[MLKEM1024_BYTES],
                         const uint8_t ct[MLKEM1024_CIPHERTEXTBYTES],
                         const uint8_t sk[MLKEM1024_SECRETKEYBYTES]) {
    return zcc_mlkem_decaps(ZCC_MLKEM_1024, ss, ct, sk);
}
