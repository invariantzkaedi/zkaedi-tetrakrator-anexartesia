/* ================================================================ */
/* ZCC CRYPTOGRAPHIC SUBSTRATE: NIST FIPS 204 ML-DSA-65             */
/* ================================================================ */
/* File: src/crypto/zcc_mldsa.c                                     */
/* Reference Implementation: C99, FIPS 204 Compliant                */
/* ================================================================ */

#include "include/zcc_mldsa.h"
#include "include/zcc_mlkem.h"
#include "include/zcc_pqc_util.h"
#include <string.h>

#define MLDSA_QINV 58728449U /* Q^-1 mod 2^32 */
#define POLYT1_PACKEDBYTES 320
#define POLYT0_PACKEDBYTES 416
#define POLYETA_PACKEDBYTES 128
#define POLYZ_PACKEDBYTES 640
#define POLYW1_PACKEDBYTES 128
#define POLYVECH_PACKEDBYTES (MLDSA65_OMEGA + MLDSA65_K)

typedef struct {
    int32_t coeffs[MLDSA65_N];
} mldsa_poly;

/* --- Modular Reduction & FIPS 204 Rounding / Hint Arithmetic --- */

static inline int32_t mldsa_montgomery_reduce(int64_t a) {
    int32_t t = (int32_t)((uint32_t)a * MLDSA_QINV);
    return (int32_t)((a - (int64_t)t * MLDSA65_Q) >> 32);
}

static inline int32_t mldsa_reduce32(int32_t a) {
    int32_t t = (a + (1 << 22)) >> 23;
    return a - t * MLDSA65_Q;
}

static inline int32_t mldsa_caddq(int32_t a) {
    a += (a >> 31) & MLDSA65_Q;
    return a;
}

static inline int32_t mldsa_power2round(int32_t *a0, int32_t a) {
    int32_t a1 = (a + (1 << (MLDSA65_D - 1)) - 1) >> MLDSA65_D;
    *a0 = a - (a1 << MLDSA65_D);
    return a1;
}

/* FIPS 204 Algorithm 36 Decompose for GAMMA2 = (Q - 1) / 32 = 261888 */
static inline int32_t mldsa_decompose(int32_t *a0, int32_t a) {
    int32_t a1 = (a + 127) >> 7;
    a1 = (a1 * 1025 + (1 << 21)) >> 22;
    a1 &= 15;

    *a0 = a - a1 * 2 * MLDSA65_GAMMA2;
    *a0 -= (((MLDSA65_Q - 1) / 2 - *a0) >> 31) & MLDSA65_Q;
    return a1;
}

static inline unsigned int mldsa_make_hint(int32_t a0, int32_t a1) {
    if (a0 > MLDSA65_GAMMA2 || a0 < -MLDSA65_GAMMA2 || (a0 == -MLDSA65_GAMMA2 && a1 != 0))
        return 1U;
    return 0U;
}

static inline int32_t mldsa_use_hint(int32_t a, unsigned int hint) {
    int32_t a0;
    int32_t a1 = mldsa_decompose(&a0, a);
    if (hint == 0U) return a1;
    if (a0 > 0) return (a1 + 1) & 15;
    return (a1 - 1) & 15;
}

/* --- FIPS 204 256-Point NTT (zetas in Montgomery form: 1753^br8(i) * 2^32 mod Q) --- */

static const int32_t mldsa_zetas[MLDSA65_N] = {
           0,    25847, -2608894,  -518909,   237124,  -777960,  -876248,   466468,
     1826347,  2353451,  -359251, -2091905,  3119733, -2884855,  3111497,  2680103,
     2725464,  1024112, -1079900,  3585928,  -549488, -1119584,  2619752, -2108549,
    -2118186, -3859737, -1399561, -3277672,  1757237,   -19422,  4010497,   280005,
     2706023,    95776,  3077325,  3530437, -1661693, -3592148, -2537516,  3915439,
    -3861115, -3043716,  3574422, -2867647,  3539968,  -300467,  2348700,  -539299,
    -1699267, -1643818,  3505694, -3821735,  3507263, -2140649, -1600420,  3699596,
      811944,   531354,   954230,  3881043,  3900724, -2556880,  2071892, -2797779,
    -3930395, -1528703, -3677745, -3041255, -1452451,  3475950,  2176455, -1585221,
    -1257611,  1939314, -4083598, -1000202, -3190144, -3157330, -3632928,   126922,
     3412210,  -983419,  2147896,  2715295, -2967645, -3693493,  -411027, -2477047,
     -671102, -1228525,   -22981, -1308169,  -381987,  1349076,  1852771, -1430430,
    -3343383,   264944,   508951,  3097992,    44288, -1100098,   904516,  3958618,
    -3724342,    -8578,  1653064, -3249728,  2389356,  -210977,   759969, -1316856,
      189548, -3553272,  3159746, -1851402, -2409325,  -177440,  1315589,  1341330,
     1285669, -1584928,  -812732, -1439742, -3019102, -3881060, -3628969,  3839961,
     2091667,  3407706,  2316500,  3817976, -3342478,  2244091, -2446433, -3562462,
      266997,  2434439, -1235728,  3513181, -3520352, -3759364, -1197226, -3193378,
      900702,  1859098,   909542,   819034,   495491, -1613174,   -43260,  -522500,
     -655327, -3122442,  2031748,  3207046, -3556995,  -525098,  -768622, -3595838,
      342297,   286988, -2437823,  4108315,  3437287, -3342277,  1735879,   203044,
     2842341,  2691481, -2590150,  1265009,  4055324,  1247620,  2486353,  1595974,
    -3767016,  1250494,  2635921, -3548272, -2994039,  1869119,  1903435, -1050970,
    -1333058,  1237275, -3318210, -1430225,  -451100,  1312455,  3306115, -1962642,
    -1279661,  1917081, -2546312, -1374803,  1500165,   777191,  2235880,  3406031,
     -542412, -2831860, -1671176, -1846953, -2584293, -3724270,   594136, -3776993,
    -2013608,  2432395,  2454455,  -164721,  1957272,  3369112,   185531, -1207385,
    -3183426,   162844,  1616392,  3014001,   810149,  1652634, -3694233, -1799107,
    -3038916,  3523897,  3866901,   269760,  2213111,  -975884,  1717735,   472078,
     -426683,  1723600, -1803090,  1910376, -1667432, -1104333,  -260646, -3833893,
    -2939036, -2235985,  -420899, -2286327,   183443,  -976891,  1612842, -3545687,
     -554416,  3919660,   -48306, -1362209,  3937738,  1400424,  -846154,  1976782
};

static void mldsa_ntt(int32_t a[MLDSA65_N]) {
    unsigned int k = 0U;
    for (unsigned int len = 128U; len > 0U; len >>= 1) {
        for (unsigned int start = 0U; start < MLDSA65_N; start = start + (len << 1)) {
            int32_t zeta = mldsa_zetas[++k];
            for (unsigned int j = start; j < start + len; ++j) {
                int32_t t = mldsa_montgomery_reduce((int64_t)zeta * a[j + len]);
                a[j + len] = a[j] - t;
                a[j] = a[j] + t;
            }
        }
    }
}

static void mldsa_invntt_tomont(int32_t a[MLDSA65_N]) {
    const int32_t f = 41978; /* 256^-1 * 2^64 mod Q */
    unsigned int k = 256U;
    for (unsigned int len = 1U; len < MLDSA65_N; len <<= 1) {
        for (unsigned int start = 0U; start < MLDSA65_N; start = start + (len << 1)) {
            int32_t zeta = -mldsa_zetas[--k];
            for (unsigned int j = start; j < start + len; ++j) {
                int32_t t = a[j];
                a[j] = t + a[j + len];
                a[j + len] = t - a[j + len];
                a[j + len] = mldsa_montgomery_reduce((int64_t)zeta * a[j + len]);
            }
        }
    }
    for (unsigned int j = 0U; j < MLDSA65_N; ++j) {
        a[j] = mldsa_montgomery_reduce((int64_t)f * a[j]);
    }
}

static void poly_reduce(mldsa_poly *a) {
    for (int i = 0; i < MLDSA65_N; i++) a->coeffs[i] = mldsa_reduce32(a->coeffs[i]);
}

static void poly_caddq(mldsa_poly *a) {
    for (int i = 0; i < MLDSA65_N; i++) a->coeffs[i] = mldsa_caddq(a->coeffs[i]);
}

static void poly_add(mldsa_poly *c, const mldsa_poly *a, const mldsa_poly *b) {
    for (int i = 0; i < MLDSA65_N; i++) c->coeffs[i] = a->coeffs[i] + b->coeffs[i];
}

static void poly_sub(mldsa_poly *c, const mldsa_poly *a, const mldsa_poly *b) {
    for (int i = 0; i < MLDSA65_N; i++) c->coeffs[i] = a->coeffs[i] - b->coeffs[i];
}

static void poly_shiftl(mldsa_poly *a) {
    for (int i = 0; i < MLDSA65_N; i++) a->coeffs[i] <<= MLDSA65_D;
}

static void poly_pointwise_montgomery(mldsa_poly *c, const mldsa_poly *a, const mldsa_poly *b) {
    for (int i = 0; i < MLDSA65_N; i++)
        c->coeffs[i] = mldsa_montgomery_reduce((int64_t)a->coeffs[i] * b->coeffs[i]);
}

static int poly_chknorm(const mldsa_poly *a, int32_t bound) {
    if (bound > (MLDSA65_Q - 1) / 8) return 1;
    for (int i = 0; i < MLDSA65_N; i++) {
        int32_t t = a->coeffs[i] >> 31;
        t = a->coeffs[i] - (t & (2 * a->coeffs[i]));
        if (t >= bound) return 1;
    }
    return 0;
}

/* --- FIPS 204 Sampling Functions --- */

static void poly_uniform(mldsa_poly *a, const uint8_t seed[32], uint16_t nonce) {
    uint8_t ext[34];
    memcpy(ext, seed, 32);
    ext[32] = (uint8_t)(nonce & 0xFFU);
    ext[33] = (uint8_t)((nonce >> 8) & 0xFFU);

    zcc_keccak_state st;
    zcc_shake128_init(&st);
    zcc_shake128_absorb(&st, ext, sizeof(ext));
    zcc_shake128_finalize(&st);

    uint8_t buf[168 * 5];
    zcc_shake128_squeeze(&st, buf, sizeof(buf));
    size_t pos = 0;
    size_t ctr = 0;
    while (ctr < MLDSA65_N) {
        if (pos + 3U > sizeof(buf)) {
            zcc_shake128_squeeze(&st, buf, sizeof(buf));
            pos = 0;
        }
        uint32_t t = (uint32_t)buf[pos] | ((uint32_t)buf[pos + 1] << 8) | ((uint32_t)buf[pos + 2] << 16);
        t &= 0x7FFFFFU;
        pos += 3U;
        if (t < (uint32_t)MLDSA65_Q) {
            a->coeffs[ctr++] = (int32_t)t;
        }
    }
}

static void poly_uniform_eta4(mldsa_poly *a, const uint8_t seed[64], uint16_t nonce) {
    uint8_t ext[66];
    memcpy(ext, seed, 64);
    ext[64] = (uint8_t)(nonce & 0xFFU);
    ext[65] = (uint8_t)((nonce >> 8) & 0xFFU);

    zcc_keccak_state st;
    zcc_shake256_init(&st);
    zcc_shake256_absorb(&st, ext, sizeof(ext));
    zcc_shake256_finalize(&st);

    uint8_t buf[136 * 2];
    size_t ctr = 0;
    while (ctr < MLDSA65_N) {
        zcc_shake256_squeeze(&st, buf, sizeof(buf));
        for (size_t i = 0; i < sizeof(buf) && ctr < MLDSA65_N; i++) {
            uint32_t t0 = buf[i] & 0x0FU;
            uint32_t t1 = buf[i] >> 4;
            if (t0 < 9U) a->coeffs[ctr++] = 4 - (int32_t)t0;
            if (t1 < 9U && ctr < MLDSA65_N) a->coeffs[ctr++] = 4 - (int32_t)t1;
        }
    }
    zcc_pqc_secure_zero(ext, sizeof(ext));
    zcc_pqc_secure_zero(buf, sizeof(buf));
    zcc_pqc_secure_zero(&st, sizeof(st));
}

static void poly_uniform_gamma1(mldsa_poly *a, const uint8_t seed[64], uint16_t nonce) {
    uint8_t ext[66];
    memcpy(ext, seed, 64);
    ext[64] = (uint8_t)(nonce & 0xFFU);
    ext[65] = (uint8_t)((nonce >> 8) & 0xFFU);

    uint8_t buf[POLYZ_PACKEDBYTES];
    zcc_shake256(buf, sizeof(buf), ext, sizeof(ext));
    for (int i = 0; i < MLDSA65_N / 2; i++) {
        uint32_t t0 = (uint32_t)buf[5 * i + 0] |
                      ((uint32_t)buf[5 * i + 1] << 8) |
                      (((uint32_t)buf[5 * i + 2] & 0x0FU) << 16);
        uint32_t t1 = ((uint32_t)buf[5 * i + 2] >> 4) |
                      ((uint32_t)buf[5 * i + 3] << 4) |
                      ((uint32_t)buf[5 * i + 4] << 12);
        a->coeffs[2 * i + 0] = MLDSA65_GAMMA1 - (int32_t)t0;
        a->coeffs[2 * i + 1] = MLDSA65_GAMMA1 - (int32_t)t1;
    }
    zcc_pqc_secure_zero(ext, sizeof(ext));
    zcc_pqc_secure_zero(buf, sizeof(buf));
}

static void poly_challenge(mldsa_poly *c, const uint8_t seed[MLDSA65_CTILDEBYTES]) {
    zcc_keccak_state st;
    zcc_shake256_init(&st);
    zcc_shake256_absorb(&st, seed, MLDSA65_CTILDEBYTES);
    zcc_shake256_finalize(&st);

    uint8_t buf[136];
    zcc_shake256_squeeze(&st, buf, sizeof(buf));
    uint64_t signs = 0;
    for (int i = 0; i < 8; i++) {
        signs |= (uint64_t)buf[i] << (8 * i);
    }

    memset(c->coeffs, 0, sizeof(c->coeffs));
    size_t pos = 8;
    for (int i = MLDSA65_N - MLDSA65_TAU; i < MLDSA65_N; i++) {
        uint8_t b;
        do {
            if (pos >= sizeof(buf)) {
                zcc_shake256_squeeze(&st, buf, sizeof(buf));
                pos = 0;
            }
            b = buf[pos++];
        } while ((int)b > i);

        c->coeffs[i] = c->coeffs[b];
        c->coeffs[b] = 1 - 2 * (int32_t)(signs & 1ULL);
        signs >>= 1;
    }
}

/* --- FIPS 204 Bit-Packing & Unpacking --- */

static void polyt1_pack(uint8_t *r, const mldsa_poly *a) {
    for (int i = 0; i < MLDSA65_N / 4; i++) {
        r[5 * i + 0] = (uint8_t)(a->coeffs[4 * i + 0] >> 0);
        r[5 * i + 1] = (uint8_t)((a->coeffs[4 * i + 0] >> 8) | (a->coeffs[4 * i + 1] << 2));
        r[5 * i + 2] = (uint8_t)((a->coeffs[4 * i + 1] >> 6) | (a->coeffs[4 * i + 2] << 4));
        r[5 * i + 3] = (uint8_t)((a->coeffs[4 * i + 2] >> 4) | (a->coeffs[4 * i + 3] << 6));
        r[5 * i + 4] = (uint8_t)(a->coeffs[4 * i + 3] >> 2);
    }
}

static void polyt1_unpack(mldsa_poly *r, const uint8_t *a) {
    for (int i = 0; i < MLDSA65_N / 4; i++) {
        r->coeffs[4 * i + 0] = (int32_t)(((uint32_t)a[5 * i + 0] >> 0) | ((uint32_t)a[5 * i + 1] << 8)) & 0x3FF;
        r->coeffs[4 * i + 1] = (int32_t)(((uint32_t)a[5 * i + 1] >> 2) | ((uint32_t)a[5 * i + 2] << 6)) & 0x3FF;
        r->coeffs[4 * i + 2] = (int32_t)(((uint32_t)a[5 * i + 2] >> 4) | ((uint32_t)a[5 * i + 3] << 4)) & 0x3FF;
        r->coeffs[4 * i + 3] = (int32_t)(((uint32_t)a[5 * i + 3] >> 6) | ((uint32_t)a[5 * i + 4] << 2)) & 0x3FF;
    }
}

static void polyt0_pack(uint8_t *r, const mldsa_poly *a) {
    uint32_t t[8];
    for (int i = 0; i < MLDSA65_N / 8; i++) {
        for (int j = 0; j < 8; j++)
            t[j] = (uint32_t)((1 << (MLDSA65_D - 1)) - a->coeffs[8 * i + j]);
        r[13 * i + 0]  = (uint8_t)(t[0]);
        r[13 * i + 1]  = (uint8_t)((t[0] >> 8) | (t[1] << 5));
        r[13 * i + 2]  = (uint8_t)(t[1] >> 3);
        r[13 * i + 3]  = (uint8_t)((t[1] >> 11) | (t[2] << 2));
        r[13 * i + 4]  = (uint8_t)((t[2] >> 6) | (t[3] << 7));
        r[13 * i + 5]  = (uint8_t)(t[3] >> 1);
        r[13 * i + 6]  = (uint8_t)((t[3] >> 9) | (t[4] << 4));
        r[13 * i + 7]  = (uint8_t)(t[4] >> 4);
        r[13 * i + 8]  = (uint8_t)((t[4] >> 12) | (t[5] << 1));
        r[13 * i + 9]  = (uint8_t)((t[5] >> 7) | (t[6] << 6));
        r[13 * i + 10] = (uint8_t)(t[6] >> 2);
        r[13 * i + 11] = (uint8_t)((t[6] >> 10) | (t[7] << 3));
        r[13 * i + 12] = (uint8_t)(t[7] >> 5);
    }
}

static void polyt0_unpack(mldsa_poly *r, const uint8_t *a) {
    for (int i = 0; i < MLDSA65_N / 8; i++) {
        const uint8_t *p = a + 13 * i;
        uint32_t t[8];
        t[0] = ((uint32_t)p[0] | ((uint32_t)p[1] << 8)) & 0x1FFFU;
        t[1] = (((uint32_t)p[1] >> 5) | ((uint32_t)p[2] << 3) | ((uint32_t)p[3] << 11)) & 0x1FFFU;
        t[2] = (((uint32_t)p[3] >> 2) | ((uint32_t)p[4] << 6)) & 0x1FFFU;
        t[3] = (((uint32_t)p[4] >> 7) | ((uint32_t)p[5] << 1) | ((uint32_t)p[6] << 9)) & 0x1FFFU;
        t[4] = (((uint32_t)p[6] >> 4) | ((uint32_t)p[7] << 4) | ((uint32_t)p[8] << 12)) & 0x1FFFU;
        t[5] = (((uint32_t)p[8] >> 1) | ((uint32_t)p[9] << 7)) & 0x1FFFU;
        t[6] = (((uint32_t)p[9] >> 6) | ((uint32_t)p[10] << 2) | ((uint32_t)p[11] << 10)) & 0x1FFFU;
        t[7] = (((uint32_t)p[11] >> 3) | ((uint32_t)p[12] << 5)) & 0x1FFFU;
        for (int j = 0; j < 8; j++)
            r->coeffs[8 * i + j] = (1 << (MLDSA65_D - 1)) - (int32_t)t[j];
    }
}

static void polyeta_pack(uint8_t *r, const mldsa_poly *a) {
    for (int i = 0; i < MLDSA65_N / 2; i++) {
        uint8_t t0 = (uint8_t)(MLDSA65_ETA - a->coeffs[2 * i + 0]);
        uint8_t t1 = (uint8_t)(MLDSA65_ETA - a->coeffs[2 * i + 1]);
        r[i] = (uint8_t)(t0 | (t1 << 4));
    }
}

static void polyeta_unpack(mldsa_poly *r, const uint8_t *a) {
    for (int i = 0; i < MLDSA65_N / 2; i++) {
        uint8_t t0 = a[i] & 0x0FU;
        uint8_t t1 = a[i] >> 4;
        r->coeffs[2 * i + 0] = MLDSA65_ETA - (int32_t)t0;
        r->coeffs[2 * i + 1] = MLDSA65_ETA - (int32_t)t1;
    }
}

static void polyz_pack(uint8_t *r, const mldsa_poly *a) {
    for (int i = 0; i < MLDSA65_N / 2; i++) {
        uint32_t t0 = (uint32_t)(MLDSA65_GAMMA1 - a->coeffs[2 * i + 0]);
        uint32_t t1 = (uint32_t)(MLDSA65_GAMMA1 - a->coeffs[2 * i + 1]);
        r[5 * i + 0] = (uint8_t)(t0);
        r[5 * i + 1] = (uint8_t)(t0 >> 8);
        r[5 * i + 2] = (uint8_t)((t0 >> 16) | (t1 << 4));
        r[5 * i + 3] = (uint8_t)(t1 >> 4);
        r[5 * i + 4] = (uint8_t)(t1 >> 12);
    }
}

static void polyz_unpack(mldsa_poly *r, const uint8_t *a) {
    for (int i = 0; i < MLDSA65_N / 2; i++) {
        uint32_t t0 = (uint32_t)a[5 * i + 0] |
                      ((uint32_t)a[5 * i + 1] << 8) |
                      (((uint32_t)a[5 * i + 2] & 0x0FU) << 16);
        uint32_t t1 = ((uint32_t)a[5 * i + 2] >> 4) |
                      ((uint32_t)a[5 * i + 3] << 4) |
                      ((uint32_t)a[5 * i + 4] << 12);
        r->coeffs[2 * i + 0] = MLDSA65_GAMMA1 - (int32_t)t0;
        r->coeffs[2 * i + 1] = MLDSA65_GAMMA1 - (int32_t)t1;
    }
}

static void polyw1_pack(uint8_t *r, const mldsa_poly *a) {
    for (int i = 0; i < MLDSA65_N / 2; i++) {
        r[i] = (uint8_t)(a->coeffs[2 * i + 0] | (a->coeffs[2 * i + 1] << 4));
    }
}

static void pack_pk(uint8_t pk[MLDSA65_PUBLICKEYBYTES], const uint8_t rho[32], const mldsa_poly t1[MLDSA65_K]) {
    memcpy(pk, rho, 32);
    for (int i = 0; i < MLDSA65_K; i++)
        polyt1_pack(pk + 32 + i * POLYT1_PACKEDBYTES, &t1[i]);
}

static void unpack_pk(uint8_t rho[32], mldsa_poly t1[MLDSA65_K], const uint8_t pk[MLDSA65_PUBLICKEYBYTES]) {
    memcpy(rho, pk, 32);
    for (int i = 0; i < MLDSA65_K; i++)
        polyt1_unpack(&t1[i], pk + 32 + i * POLYT1_PACKEDBYTES);
}

static void pack_sk(uint8_t sk[MLDSA65_SECRETKEYBYTES],
                    const uint8_t rho[32],
                    const uint8_t tr[MLDSA65_TRBYTES],
                    const uint8_t key[32],
                    const mldsa_poly t0[MLDSA65_K],
                    const mldsa_poly s1[MLDSA65_L],
                    const mldsa_poly s2[MLDSA65_K]) {
    size_t off = 0;
    memcpy(sk + off, rho, 32); off += 32;
    memcpy(sk + off, key, 32); off += 32;
    memcpy(sk + off, tr, MLDSA65_TRBYTES); off += MLDSA65_TRBYTES;
    for (int i = 0; i < MLDSA65_L; i++) { polyeta_pack(sk + off, &s1[i]); off += POLYETA_PACKEDBYTES; }
    for (int i = 0; i < MLDSA65_K; i++) { polyeta_pack(sk + off, &s2[i]); off += POLYETA_PACKEDBYTES; }
    for (int i = 0; i < MLDSA65_K; i++) { polyt0_pack(sk + off, &t0[i]); off += POLYT0_PACKEDBYTES; }
}

static void unpack_sk(uint8_t rho[32],
                      uint8_t tr[MLDSA65_TRBYTES],
                      uint8_t key[32],
                      mldsa_poly t0[MLDSA65_K],
                      mldsa_poly s1[MLDSA65_L],
                      mldsa_poly s2[MLDSA65_K],
                      const uint8_t sk[MLDSA65_SECRETKEYBYTES]) {
    size_t off = 0;
    memcpy(rho, sk + off, 32); off += 32;
    memcpy(key, sk + off, 32); off += 32;
    memcpy(tr, sk + off, MLDSA65_TRBYTES); off += MLDSA65_TRBYTES;
    for (int i = 0; i < MLDSA65_L; i++) { polyeta_unpack(&s1[i], sk + off); off += POLYETA_PACKEDBYTES; }
    for (int i = 0; i < MLDSA65_K; i++) { polyeta_unpack(&s2[i], sk + off); off += POLYETA_PACKEDBYTES; }
    for (int i = 0; i < MLDSA65_K; i++) { polyt0_unpack(&t0[i], sk + off); off += POLYT0_PACKEDBYTES; }
}

static void pack_sig(uint8_t sig[MLDSA65_SIGBYTES],
                     const uint8_t c_tilde[MLDSA65_CTILDEBYTES],
                     const mldsa_poly z[MLDSA65_L],
                     const mldsa_poly h[MLDSA65_K]) {
    memcpy(sig, c_tilde, MLDSA65_CTILDEBYTES);
    size_t off = MLDSA65_CTILDEBYTES;
    for (int i = 0; i < MLDSA65_L; i++) {
        polyz_pack(sig + off, &z[i]);
        off += POLYZ_PACKEDBYTES;
    }
    memset(sig + off, 0, POLYVECH_PACKEDBYTES);
    unsigned int k = 0;
    for (int i = 0; i < MLDSA65_K; i++) {
        for (int j = 0; j < MLDSA65_N; j++) {
            if (h[i].coeffs[j] != 0) {
                sig[off + k++] = (uint8_t)j;
            }
        }
        sig[off + MLDSA65_OMEGA + (size_t)i] = (uint8_t)k;
    }
}

static int unpack_sig(uint8_t c_tilde[MLDSA65_CTILDEBYTES],
                      mldsa_poly z[MLDSA65_L],
                      mldsa_poly h[MLDSA65_K],
                      const uint8_t sig[MLDSA65_SIGBYTES]) {
    memcpy(c_tilde, sig, MLDSA65_CTILDEBYTES);
    size_t off = MLDSA65_CTILDEBYTES;
    for (int i = 0; i < MLDSA65_L; i++) {
        polyz_unpack(&z[i], sig + off);
        off += POLYZ_PACKEDBYTES;
    }
    const uint8_t *hp = sig + off;
    unsigned int k = 0;
    for (int i = 0; i < MLDSA65_K; i++) {
        memset(h[i].coeffs, 0, sizeof(h[i].coeffs));
        unsigned int limit = hp[MLDSA65_OMEGA + (size_t)i];
        if (limit < k || limit > MLDSA65_OMEGA) return -1;
        for (unsigned int j = k; j < limit; j++) {
            if (j > k && hp[j] <= hp[j - 1]) return -1; /* Strict ascending order check */
            h[i].coeffs[hp[j]] = 1;
        }
        k = limit;
    }
    /* Strict zero-padding check per FIPS 204 Algorithm 27 */
    for (unsigned int j = k; j < MLDSA65_OMEGA; j++) {
        if (hp[j] != 0) return -1;
    }
    return 0;
}

static void expand_matrix(mldsa_poly mat[MLDSA65_K][MLDSA65_L], const uint8_t rho[32]) {
    for (int i = 0; i < MLDSA65_K; i++) {
        for (int j = 0; j < MLDSA65_L; j++) {
            poly_uniform(&mat[i][j], rho, (uint16_t)(((unsigned int)i << 8) + (unsigned int)j));
        }
    }
}

/* --- FIPS 204 KeyGen / Sign / Verify --- */

int zcc_mldsa65_keygen_derand(uint8_t pk[MLDSA65_PUBLICKEYBYTES],
                              uint8_t sk[MLDSA65_SECRETKEYBYTES],
                              const uint8_t xi[MLDSA65_SEEDBYTES]) {
    if (!pk || !sk || !xi) return -1;

    uint8_t seed_in[34];
    uint8_t seedbuf[128];
    memcpy(seed_in, xi, 32);
    seed_in[32] = MLDSA65_K;
    seed_in[33] = MLDSA65_L;
    zcc_shake256(seedbuf, sizeof(seedbuf), seed_in, sizeof(seed_in));

    const uint8_t *rho = seedbuf;
    const uint8_t *rhoprime = seedbuf + 32;
    const uint8_t *key = seedbuf + 96;

    mldsa_poly mat[MLDSA65_K][MLDSA65_L];
    expand_matrix(mat, rho);

    mldsa_poly s1[MLDSA65_L], s1hat[MLDSA65_L], s2[MLDSA65_K];
    for (int i = 0; i < MLDSA65_L; i++)
        poly_uniform_eta4(&s1[i], rhoprime, (uint16_t)i);
    for (int i = 0; i < MLDSA65_K; i++)
        poly_uniform_eta4(&s2[i], rhoprime, (uint16_t)(MLDSA65_L + i));

    memcpy(s1hat, s1, sizeof(s1));
    for (int i = 0; i < MLDSA65_L; i++) mldsa_ntt(s1hat[i].coeffs);

    mldsa_poly t0[MLDSA65_K], t1[MLDSA65_K];
    for (int i = 0; i < MLDSA65_K; i++) {
        mldsa_poly t, tmp;
        memset(&t, 0, sizeof(t));
        for (int j = 0; j < MLDSA65_L; j++) {
            poly_pointwise_montgomery(&tmp, &mat[i][j], &s1hat[j]);
            poly_add(&t, &t, &tmp);
        }
        poly_reduce(&t);
        mldsa_invntt_tomont(t.coeffs);
        poly_add(&t, &t, &s2[i]);
        poly_reduce(&t);
        poly_caddq(&t);
        for (int j = 0; j < MLDSA65_N; j++) {
            t1[i].coeffs[j] = mldsa_power2round(&t0[i].coeffs[j], t.coeffs[j]);
        }
    }

    pack_pk(pk, rho, t1);
    uint8_t tr[MLDSA65_TRBYTES];
    zcc_shake256(tr, sizeof(tr), pk, MLDSA65_PUBLICKEYBYTES);
    pack_sk(sk, rho, tr, key, t0, s1, s2);

    zcc_pqc_secure_zero(seed_in, sizeof(seed_in));
    zcc_pqc_secure_zero(seedbuf, sizeof(seedbuf));
    zcc_pqc_secure_zero(s1, sizeof(s1));
    zcc_pqc_secure_zero(s1hat, sizeof(s1hat));
    zcc_pqc_secure_zero(s2, sizeof(s2));
    zcc_pqc_secure_zero(t0, sizeof(t0));
    return 0;
}

int zcc_mldsa65_keygen(uint8_t pk[MLDSA65_PUBLICKEYBYTES],
                       uint8_t sk[MLDSA65_SECRETKEYBYTES]) {
    if (!pk || !sk) return -1;
    uint8_t xi[32];
    if (zcc_pqc_os_random(xi, sizeof(xi)) != 0) {
        zcc_pqc_secure_zero(xi, sizeof(xi));
        memset(pk, 0, MLDSA65_PUBLICKEYBYTES);
        zcc_pqc_secure_zero(sk, MLDSA65_SECRETKEYBYTES);
        return -1;
    }
    int rc = zcc_mldsa65_keygen_derand(pk, sk, xi);
    zcc_pqc_secure_zero(xi, sizeof(xi));
    return rc;
}

int zcc_mldsa65_sign_extmu(uint8_t sig[MLDSA65_SIGBYTES],
                           const uint8_t mu[MLDSA65_CRHBYTES],
                           const uint8_t sk[MLDSA65_SECRETKEYBYTES],
                           const uint8_t rnd[MLDSA65_RNDBYTES]) {
    if (!sig || !mu || !sk || !rnd) return -1;

    uint8_t rho[32], tr[MLDSA65_TRBYTES], key[32];
    mldsa_poly t0[MLDSA65_K], s1[MLDSA65_L], s2[MLDSA65_K];
    unpack_sk(rho, tr, key, t0, s1, s2, sk);

    uint8_t rhoprime_in[32 + 32 + 64];
    uint8_t rhoprime[64];
    memcpy(rhoprime_in, key, 32);
    memcpy(rhoprime_in + 32, rnd, 32);
    memcpy(rhoprime_in + 64, mu, 64);
    zcc_shake256(rhoprime, sizeof(rhoprime), rhoprime_in, sizeof(rhoprime_in));

    mldsa_poly mat[MLDSA65_K][MLDSA65_L];
    expand_matrix(mat, rho);

    for (int i = 0; i < MLDSA65_L; i++) mldsa_ntt(s1[i].coeffs);
    for (int i = 0; i < MLDSA65_K; i++) {
        mldsa_ntt(s2[i].coeffs);
        mldsa_ntt(t0[i].coeffs);
    }

    uint16_t nonce = 0;
    mldsa_poly y[MLDSA65_L], z[MLDSA65_L], w1[MLDSA65_K], w0[MLDSA65_K], h[MLDSA65_K];
    uint8_t w1_packed[MLDSA65_K * POLYW1_PACKEDBYTES];
    uint8_t c_in[64 + MLDSA65_K * POLYW1_PACKEDBYTES];
    uint8_t c_tilde[MLDSA65_CTILDEBYTES];
    memcpy(c_in, mu, 64);

    for (;;) {
        for (int i = 0; i < MLDSA65_L; i++)
            poly_uniform_gamma1(&y[i], rhoprime, nonce++);

        mldsa_poly yhat[MLDSA65_L];
        memcpy(yhat, y, sizeof(y));
        for (int i = 0; i < MLDSA65_L; i++) mldsa_ntt(yhat[i].coeffs);

        for (int i = 0; i < MLDSA65_K; i++) {
            mldsa_poly w, tmp;
            memset(&w, 0, sizeof(w));
            for (int j = 0; j < MLDSA65_L; j++) {
                poly_pointwise_montgomery(&tmp, &mat[i][j], &yhat[j]);
                poly_add(&w, &w, &tmp);
            }
            poly_reduce(&w);
            mldsa_invntt_tomont(w.coeffs);
            poly_caddq(&w);
            for (int j = 0; j < MLDSA65_N; j++) {
                w1[i].coeffs[j] = mldsa_decompose(&w0[i].coeffs[j], w.coeffs[j]);
            }
            polyw1_pack(w1_packed + i * POLYW1_PACKEDBYTES, &w1[i]);
        }

        memcpy(c_in + 64, w1_packed, sizeof(w1_packed));
        zcc_shake256(c_tilde, sizeof(c_tilde), c_in, sizeof(c_in));

        mldsa_poly cp;
        poly_challenge(&cp, c_tilde);
        mldsa_ntt(cp.coeffs);

        int rejected = 0;
        for (int i = 0; i < MLDSA65_L; i++) {
            poly_pointwise_montgomery(&z[i], &cp, &s1[i]);
            mldsa_invntt_tomont(z[i].coeffs);
            poly_add(&z[i], &z[i], &y[i]);
            poly_reduce(&z[i]);
            if (poly_chknorm(&z[i], MLDSA65_GAMMA1 - MLDSA65_BETA)) {
                rejected = 1;
                break;
            }
        }
        if (rejected) continue;

        for (int i = 0; i < MLDSA65_K; i++) {
            mldsa_poly cs2;
            poly_pointwise_montgomery(&cs2, &cp, &s2[i]);
            mldsa_invntt_tomont(cs2.coeffs);
            poly_sub(&w0[i], &w0[i], &cs2);
            poly_reduce(&w0[i]);
            if (poly_chknorm(&w0[i], MLDSA65_GAMMA2 - MLDSA65_BETA)) {
                rejected = 1;
                break;
            }
        }
        if (rejected) continue;

        unsigned int hint_weight = 0;
        for (int i = 0; i < MLDSA65_K; i++) {
            mldsa_poly ct0;
            poly_pointwise_montgomery(&ct0, &cp, &t0[i]);
            mldsa_invntt_tomont(ct0.coeffs);
            poly_reduce(&ct0);
            if (poly_chknorm(&ct0, MLDSA65_GAMMA2)) {
                rejected = 1;
                break;
            }
            poly_add(&w0[i], &w0[i], &ct0);
            for (int j = 0; j < MLDSA65_N; j++) {
                h[i].coeffs[j] = (int32_t)mldsa_make_hint(w0[i].coeffs[j], w1[i].coeffs[j]);
                hint_weight += (unsigned int)h[i].coeffs[j];
            }
        }
        if (rejected || hint_weight > MLDSA65_OMEGA) continue;

        pack_sig(sig, c_tilde, z, h);
        break;
    }

    zcc_pqc_secure_zero(key, sizeof(key));
    zcc_pqc_secure_zero(rhoprime_in, sizeof(rhoprime_in));
    zcc_pqc_secure_zero(rhoprime, sizeof(rhoprime));
    zcc_pqc_secure_zero(s1, sizeof(s1));
    zcc_pqc_secure_zero(s2, sizeof(s2));
    zcc_pqc_secure_zero(t0, sizeof(t0));
    zcc_pqc_secure_zero(y, sizeof(y));
    return 0;
}

int zcc_mldsa65_sign_internal(uint8_t sig[MLDSA65_SIGBYTES],
                              const uint8_t *msg,
                              size_t msg_len,
                              const uint8_t sk[MLDSA65_SECRETKEYBYTES],
                              const uint8_t rnd[MLDSA65_RNDBYTES]) {
    if (!sig || (!msg && msg_len > 0) || !sk || !rnd) return -1;
    uint8_t mu[MLDSA65_CRHBYTES];
    zcc_keccak_state st;
    zcc_shake256_init(&st);
    zcc_shake256_absorb(&st, sk + 64, MLDSA65_TRBYTES);
    if (msg_len > 0) zcc_shake256_absorb(&st, msg, msg_len);
    zcc_shake256_finalize(&st);
    zcc_shake256_squeeze(&st, mu, sizeof(mu));
    int rc = zcc_mldsa65_sign_extmu(sig, mu, sk, rnd);
    zcc_pqc_secure_zero(mu, sizeof(mu));
    zcc_pqc_secure_zero(&st, sizeof(st));
    return rc;
}

int zcc_mldsa65_sign_context_rnd(uint8_t sig[MLDSA65_SIGBYTES],
                                 const uint8_t *msg,
                                 size_t msg_len,
                                 const uint8_t *ctx,
                                 size_t ctx_len,
                                 const uint8_t sk[MLDSA65_SECRETKEYBYTES],
                                 const uint8_t rnd[MLDSA65_RNDBYTES]) {
    if (!sig || (!msg && msg_len > 0) || (!ctx && ctx_len > 0) || !sk || !rnd) return -1;
    if (ctx_len > MLDSA65_MAX_CTX_LEN) return -1;

    uint8_t prefix[2];
    prefix[0] = 0x00U; /* Pure ML-DSA */
    prefix[1] = (uint8_t)ctx_len;

    uint8_t mu[MLDSA65_CRHBYTES];
    zcc_keccak_state st;
    zcc_shake256_init(&st);
    zcc_shake256_absorb(&st, sk + 64, MLDSA65_TRBYTES);
    zcc_shake256_absorb(&st, prefix, sizeof(prefix));
    if (ctx_len > 0) zcc_shake256_absorb(&st, ctx, ctx_len);
    if (msg_len > 0) zcc_shake256_absorb(&st, msg, msg_len);
    zcc_shake256_finalize(&st);
    zcc_shake256_squeeze(&st, mu, sizeof(mu));

    int rc = zcc_mldsa65_sign_extmu(sig, mu, sk, rnd);
    zcc_pqc_secure_zero(mu, sizeof(mu));
    zcc_pqc_secure_zero(&st, sizeof(st));
    return rc;
}

int zcc_mldsa65_sign_context(uint8_t sig[MLDSA65_SIGBYTES],
                             const uint8_t *msg,
                             size_t msg_len,
                             const uint8_t *ctx,
                             size_t ctx_len,
                             const uint8_t sk[MLDSA65_SECRETKEYBYTES],
                             int deterministic) {
    if (!sig || (!msg && msg_len > 0) || (!ctx && ctx_len > 0) || !sk) return -1;
    if (ctx_len > MLDSA65_MAX_CTX_LEN) return -1;
    uint8_t rnd[MLDSA65_RNDBYTES];
    if (deterministic) {
        memset(rnd, 0, sizeof(rnd));
    } else if (zcc_pqc_os_random(rnd, sizeof(rnd)) != 0) {
        zcc_pqc_secure_zero(rnd, sizeof(rnd));
        memset(sig, 0, MLDSA65_SIGBYTES);
        return -1;
    }
    int rc = zcc_mldsa65_sign_context_rnd(sig, msg, msg_len, ctx, ctx_len, sk, rnd);
    zcc_pqc_secure_zero(rnd, sizeof(rnd));
    return rc;
}

int zcc_mldsa65_sign(uint8_t sig[MLDSA65_SIGBYTES],
                     const uint8_t *msg,
                     size_t msg_len,
                     const uint8_t sk[MLDSA65_SECRETKEYBYTES],
                     int deterministic) {
    return zcc_mldsa65_sign_context(sig, msg, msg_len, NULL, 0, sk, deterministic);
}

int zcc_mldsa65_verify_extmu(const uint8_t sig[MLDSA65_SIGBYTES],
                             const uint8_t mu[MLDSA65_CRHBYTES],
                             const uint8_t pk[MLDSA65_PUBLICKEYBYTES]) {
    if (!sig || !mu || !pk) return -1;

    uint8_t c_tilde[MLDSA65_CTILDEBYTES];
    mldsa_poly z[MLDSA65_L], h[MLDSA65_K];
    if (unpack_sig(c_tilde, z, h, sig) != 0) return -1;

    for (int i = 0; i < MLDSA65_L; i++) {
        if (poly_chknorm(&z[i], MLDSA65_GAMMA1 - MLDSA65_BETA)) return -1;
    }

    uint8_t rho[32];
    mldsa_poly t1[MLDSA65_K];
    unpack_pk(rho, t1, pk);

    mldsa_poly mat[MLDSA65_K][MLDSA65_L];
    expand_matrix(mat, rho);

    mldsa_poly cp;
    poly_challenge(&cp, c_tilde);
    mldsa_ntt(cp.coeffs);

    for (int i = 0; i < MLDSA65_L; i++) mldsa_ntt(z[i].coeffs);

    uint8_t c_in[64 + MLDSA65_K * POLYW1_PACKEDBYTES];
    memcpy(c_in, mu, 64);

    for (int i = 0; i < MLDSA65_K; i++) {
        mldsa_poly w, tmp;
        memset(&w, 0, sizeof(w));
        for (int j = 0; j < MLDSA65_L; j++) {
            poly_pointwise_montgomery(&tmp, &mat[i][j], &z[j]);
            poly_add(&w, &w, &tmp);
        }
        poly_shiftl(&t1[i]);
        mldsa_ntt(t1[i].coeffs);
        poly_pointwise_montgomery(&tmp, &cp, &t1[i]);
        poly_sub(&w, &w, &tmp);
        poly_reduce(&w);
        mldsa_invntt_tomont(w.coeffs);
        poly_caddq(&w);

        mldsa_poly w1;
        for (int j = 0; j < MLDSA65_N; j++) {
            w1.coeffs[j] = mldsa_use_hint(w.coeffs[j], (unsigned int)h[i].coeffs[j]);
        }
        polyw1_pack(c_in + 64 + i * POLYW1_PACKEDBYTES, &w1);
    }

    uint8_t c_tilde_prime[MLDSA65_CTILDEBYTES];
    zcc_shake256(c_tilde_prime, sizeof(c_tilde_prime), c_in, sizeof(c_in));
    return (zcc_ct_memcmp(c_tilde, c_tilde_prime, MLDSA65_CTILDEBYTES) == 0) ? 0 : -1;
}

int zcc_mldsa65_verify_internal(const uint8_t sig[MLDSA65_SIGBYTES],
                                const uint8_t *msg,
                                size_t msg_len,
                                const uint8_t pk[MLDSA65_PUBLICKEYBYTES]) {
    if (!sig || (!msg && msg_len > 0) || !pk) return -1;
    uint8_t tr[MLDSA65_TRBYTES], mu[MLDSA65_CRHBYTES];
    zcc_shake256(tr, sizeof(tr), pk, MLDSA65_PUBLICKEYBYTES);

    zcc_keccak_state st;
    zcc_shake256_init(&st);
    zcc_shake256_absorb(&st, tr, sizeof(tr));
    if (msg_len > 0) zcc_shake256_absorb(&st, msg, msg_len);
    zcc_shake256_finalize(&st);
    zcc_shake256_squeeze(&st, mu, sizeof(mu));
    return zcc_mldsa65_verify_extmu(sig, mu, pk);
}

int zcc_mldsa65_verify_context(const uint8_t sig[MLDSA65_SIGBYTES],
                               const uint8_t *msg,
                               size_t msg_len,
                               const uint8_t *ctx,
                               size_t ctx_len,
                               const uint8_t pk[MLDSA65_PUBLICKEYBYTES]) {
    if (!sig || (!msg && msg_len > 0) || (!ctx && ctx_len > 0) || !pk) return -1;
    if (ctx_len > MLDSA65_MAX_CTX_LEN) return -1;

    uint8_t tr[MLDSA65_TRBYTES], mu[MLDSA65_CRHBYTES];
    uint8_t prefix[2] = { 0x00U, (uint8_t)ctx_len };
    zcc_shake256(tr, sizeof(tr), pk, MLDSA65_PUBLICKEYBYTES);

    zcc_keccak_state st;
    zcc_shake256_init(&st);
    zcc_shake256_absorb(&st, tr, sizeof(tr));
    zcc_shake256_absorb(&st, prefix, sizeof(prefix));
    if (ctx_len > 0) zcc_shake256_absorb(&st, ctx, ctx_len);
    if (msg_len > 0) zcc_shake256_absorb(&st, msg, msg_len);
    zcc_shake256_finalize(&st);
    zcc_shake256_squeeze(&st, mu, sizeof(mu));
    return zcc_mldsa65_verify_extmu(sig, mu, pk);
}

int zcc_mldsa65_verify(const uint8_t sig[MLDSA65_SIGBYTES],
                       const uint8_t *msg,
                       size_t msg_len,
                       const uint8_t pk[MLDSA65_PUBLICKEYBYTES]) {
    return zcc_mldsa65_verify_context(sig, msg, msg_len, NULL, 0, pk);
}
