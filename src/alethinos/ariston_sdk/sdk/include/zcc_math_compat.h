/* zcc_math_compat.h — Zero-Call Fast IEEE-754 Macros + Dual-Mode Math Compatibility
 * ZCC ARISTON OMEGA: eliminates static helper call overhead in ZCC x86_64/WASM32 codegen
 * while preserving full IEEE-754 NaN, Inf, subnormal, and signed-zero semantics.
 */
#ifndef ZCC_MATH_COMPAT_H
#define ZCC_MATH_COMPAT_H

#define ZCC_PI       3.14159265358979323846
#define ZCC_TWO_PI   6.28318530717958647692
#define ZCC_HALF_PI  1.57079632679489661923
#define ZCC_LN2      0.69314718055994530942
#define ZCC_PHI      1.61803398874989484820

/* Zero-call IEEE-754 classifiers:
 * For any finite x, (x - x) == 0.0. For NaN or +/-Inf, (x - x) is NaN, so == 0.0 is false. */
#define ZCC_ISFINITE_FAST(x)   (((x) - (x)) == 0.0)
#define ZCC_ALL2_FINITE(a, b)  ((((a) - (a)) + ((b) - (b))) == 0.0)
#define ZCC_ALL4_FINITE(a, b, c, d) (((((a) - (a)) + ((b) - (b))) + (((c) - (c)) + ((d) - (d)))) == 0.0)
#define ZCC_FABS_FAST(x)       ((x) < 0.0 ? -(x) : (x))

typedef union {
    double d;
    unsigned long long u;
} zcc_f64_bits;

static unsigned long long zcc_to_bits(double x) {
    zcc_f64_bits b;
    b.d = x;
    return b.u;
}

static double zcc_from_bits(unsigned long long u) {
    zcc_f64_bits b;
    b.u = u;
    return b.d;
}

static int zcc_isnan(double x) {
    unsigned long long u = zcc_to_bits(x);
    return (((u >> 52) & 0x7FFULL) == 0x7FFULL) && ((u & 0xFFFFFFFFFFFFFULL) != 0ULL);
}

static int zcc_isinf(double x) {
    unsigned long long u = zcc_to_bits(x);
    return (((u >> 52) & 0x7FFULL) == 0x7FFULL) && ((u & 0xFFFFFFFFFFFFFULL) == 0ULL);
}

static int zcc_isfinite(double x) {
    return ZCC_ISFINITE_FAST(x);
}

static int zcc_signbit_neg(double x) {
    return (int)((zcc_to_bits(x) >> 63) & 1ULL);
}

static double zcc_make_nan(void)      { return zcc_from_bits(0x7FF8000000000000ULL); }
static double zcc_make_pos_inf(void)  { return zcc_from_bits(0x7FF0000000000000ULL); }
static double zcc_make_neg_inf(void)  { return zcc_from_bits(0xFFF0000000000000ULL); }
static double zcc_make_neg_zero(void) { return zcc_from_bits(0x8000000000000000ULL); }

static double zcc_fabs(double x) {
    return zcc_from_bits(zcc_to_bits(x) & 0x7FFFFFFFFFFFFFFFULL);
}

static double zcc_copysign(double mag, double sgn) {
    unsigned long long um = zcc_to_bits(mag) & 0x7FFFFFFFFFFFFFFFULL;
    unsigned long long us = zcc_to_bits(sgn) & 0x8000000000000000ULL;
    return zcc_from_bits(um | us);
}

#ifndef ZCC_FREESTANDING
#include <math.h>
static double zcc_sqrt(double x) { return sqrt(x); }
static double zcc_sin(double x)  { return sin(x); }
static double zcc_cos(double x)  { return cos(x); }
static double zcc_exp(double x)  { return exp(x); }
static double zcc_log(double x)  { return log(x); }
static double zcc_atan2(double y, double x) { return atan2(y, x); }
static double zcc_sinh(double x) { return sinh(x); }
static double zcc_cosh(double x) { return cosh(x); }
static double zcc_tanh(double x) { return tanh(x); }
#else
static double zcc_sqrt(double x) {
    double scale = 1.0, g;
    int i;
    if (zcc_isnan(x)) return x;
    if (x < 0.0) return zcc_make_nan();
    if (x == 0.0 || zcc_isinf(x)) return x;
    while (x >= 1.8446744073709552e19) { x *= 5.421010862427522e-20; scale *= 4294967296.0; }
    while (x < 5.421010862427522e-20)  { x *= 1.8446744073709552e19; scale *= 2.3283064365386963e-10; }
    while (x >= 4.0) { x *= 0.25; scale *= 2.0; }
    while (x < 0.25) { x *= 4.0;  scale *= 0.5; }
    g = 0.5 * (x + 1.0);
    for (i = 0; i < 14; i++) g = 0.5 * (g + x / g);
    return g * scale;
}

static double zcc_reduce_angle(double x) {
    long long k;
    if (!ZCC_ISFINITE_FAST(x)) return zcc_make_nan();
    k = (long long)(x / ZCC_TWO_PI);
    x -= (double)k * ZCC_TWO_PI;
    while (x > ZCC_PI) x -= ZCC_TWO_PI;
    while (x < -ZCC_PI) x += ZCC_TWO_PI;
    return x;
}

static double zcc_sin(double x) {
    double x2, term, sum;
    int n;
    if (!ZCC_ISFINITE_FAST(x)) return zcc_make_nan();
    if (x == 0.0) return x;
    x = zcc_reduce_angle(x);
    x2 = x * x; term = x; sum = x;
    for (n = 1; n <= 14; n++) {
        term *= -x2 / ((double)(2 * n) * (double)(2 * n + 1));
        sum += term;
    }
    return sum;
}

static double zcc_cos(double x) {
    double x2, term, sum;
    int n;
    if (!ZCC_ISFINITE_FAST(x)) return zcc_make_nan();
    x = zcc_reduce_angle(x);
    x2 = x * x; term = 1.0; sum = 1.0;
    for (n = 1; n <= 14; n++) {
        term *= -x2 / ((double)(2 * n - 1) * (double)(2 * n));
        sum += term;
    }
    return sum;
}

static double zcc_exp(double x) {
    int k, n;
    double r, term, sum, pow2;
    if (zcc_isnan(x)) return x;
    if (zcc_isinf(x)) return (x > 0.0) ? zcc_make_pos_inf() : 0.0;
    if (x > 709.782712893384) return zcc_make_pos_inf();
    if (x < -745.1332191019412) return 0.0;
    k = (int)(x / ZCC_LN2 + (x >= 0.0 ? 0.5 : -0.5));
    r = x - (double)k * ZCC_LN2;
    term = 1.0; sum = 1.0;
    for (n = 1; n <= 22; n++) { term *= r / (double)n; sum += term; }
    if (k >= -1022 && k <= 1023) {
        return sum * zcc_from_bits(((unsigned long long)(k + 1023)) << 52);
    }
    pow2 = 1.0;
    if (k > 0) { for (n = 0; n < k; n++) pow2 *= 2.0; }
    else { for (n = 0; n < -k; n++) pow2 *= 0.5; }
    return sum * pow2;
}

static double zcc_log(double x) {
    int k = 0, n;
    double y, y2, term, sum;
    if (zcc_isnan(x)) return x;
    if (x < 0.0) return zcc_make_nan();
    if (x == 0.0) return zcc_make_neg_inf();
    if (zcc_isinf(x)) return zcc_make_pos_inf();
    while (x >= 4294967296.0) { x *= 2.3283064365386963e-10; k += 32; }
    while (x < 2.3283064365386963e-10) { x *= 4294967296.0; k -= 32; }
    while (x >= 2.0) { x *= 0.5; k++; }
    while (x < 1.0)  { x *= 2.0; k--; }
    y = (x - 1.0) / (x + 1.0);
    y2 = y * y; term = y; sum = 0.0;
    for (n = 1; n <= 27; n += 2) { sum += term / (double)n; term *= y2; }
    return 2.0 * sum + (double)k * ZCC_LN2;
}

static double zcc_atan_unit(double z) {
    double z2, term, sum;
    int n;
    if (z > 0.2679491924311227) {
        double a = (z * 1.7320508075688772 - 1.0) / (z + 1.7320508075688772);
        return 0.5235987755982989 + zcc_atan_unit(a);
    }
    z2 = z * z; term = z; sum = 0.0;
    for (n = 0; n < 20; n++) {
        sum += (n % 2 == 0 ? 1.0 : -1.0) * term / (double)(2 * n + 1);
        term *= z2;
    }
    return sum;
}

static double zcc_atan2(double y, double x) {
    double ax, ay, ang;
    int yneg = zcc_signbit_neg(y), xneg = zcc_signbit_neg(x);
    if (zcc_isnan(x) || zcc_isnan(y)) return zcc_make_nan();
    if (zcc_isinf(y)) {
        if (zcc_isinf(x)) {
            double a = xneg ? (3.0 * ZCC_PI / 4.0) : (ZCC_PI / 4.0);
            return yneg ? -a : a;
        }
        return yneg ? -ZCC_HALF_PI : ZCC_HALF_PI;
    }
    if (zcc_isinf(x)) {
        double a = xneg ? ZCC_PI : 0.0;
        return yneg ? -a : a;
    }
    if (y == 0.0) {
        if (xneg) return yneg ? -ZCC_PI : ZCC_PI;
        return yneg ? zcc_make_neg_zero() : 0.0;
    }
    if (x == 0.0) return yneg ? -ZCC_HALF_PI : ZCC_HALF_PI;
    ax = ZCC_FABS_FAST(x); ay = ZCC_FABS_FAST(y);
    ang = (ax >= ay) ? zcc_atan_unit(ay / ax) : (ZCC_HALF_PI - zcc_atan_unit(ax / ay));
    if (xneg) ang = ZCC_PI - ang;
    if (yneg) ang = -ang;
    return ang;
}

static double zcc_sinh(double x) {
    if (zcc_isnan(x) || zcc_isinf(x)) return x;
    if (x > 709.782712893384) return zcc_make_pos_inf();
    if (x < -709.782712893384) return zcc_make_neg_inf();
    if (ZCC_FABS_FAST(x) < 1e-5) { double x2 = x * x; return x * (1.0 + x2 / 6.0 + (x2 * x2) / 120.0); }
    return 0.5 * (zcc_exp(x) - zcc_exp(-x));
}

static double zcc_cosh(double x) {
    double ax = ZCC_FABS_FAST(x);
    if (zcc_isnan(x)) return x;
    if (zcc_isinf(x) || ax > 709.782712893384) return zcc_make_pos_inf();
    return 0.5 * (zcc_exp(ax) + zcc_exp(-ax));
}

static double zcc_tanh(double x) {
    double e2;
    if (zcc_isnan(x)) return x;
    if (x > 22.0) return 1.0;
    if (x < -22.0) return -1.0;
    if (ZCC_FABS_FAST(x) < 1e-5) { double x2 = x * x; return x * (1.0 - x2 / 3.0 + (2.0 * x2 * x2) / 15.0); }
    e2 = zcc_exp(2.0 * x);
    return (e2 - 1.0) / (e2 + 1.0);
}
#endif

static double zcc_hypot_safe(double x, double y) {
    double ax, ay, mx, mn, r;
    if (zcc_isinf(x) || zcc_isinf(y)) return zcc_make_pos_inf();
    if (zcc_isnan(x) || zcc_isnan(y)) return zcc_make_nan();
    ax = ZCC_FABS_FAST(x); ay = ZCC_FABS_FAST(y);
    mx = (ax > ay) ? ax : ay;
    mn = (ax > ay) ? ay : ax;
    if (mx == 0.0) return 0.0;
    r = mn / mx;
    return mx * zcc_sqrt(1.0 + r * r);
}

#endif /* ZCC_MATH_COMPAT_H */
