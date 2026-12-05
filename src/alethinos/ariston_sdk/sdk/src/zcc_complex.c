/* zcc_complex.c — ZCC ARISTON OMEGA: Optimized Scaled Complex Analysis + Batch Kernels */
#include "zcc_complex.h"
#include "zcc_math_compat.h"

#define ZCC_SCALE_UP   1.3407807929942597e+154  /* 2^+512 */
#define ZCC_SCALE_DOWN 7.458340731200207e-155   /* 2^-512 */

zcc_status zcc_c_add(const zcc_c64 *a, const zcc_c64 *b, zcc_c64 *out) {
    double ar, ai, br, bi, rr, ri;
    if (!a || !b || !out) return ZCC_ERR_NULL_PTR;
    ar = a->re; ai = a->im;
    br = b->re; bi = b->im;
    if (!ZCC_ALL4_FINITE(ar, ai, br, bi)) {
        out->re = zcc_make_nan();
        out->im = zcc_make_nan();
        return ZCC_ERR_NONFINITE_INPUT;
    }
    rr = ar + br;
    ri = ai + bi;
    if (!ZCC_ALL2_FINITE(rr, ri)) {
        out->re = rr; out->im = ri;
        return ZCC_ERR_OVERFLOW;
    }
    out->re = rr;
    out->im = ri;
    return ZCC_OK;
}

zcc_status zcc_c_sub(const zcc_c64 *a, const zcc_c64 *b, zcc_c64 *out) {
    double ar, ai, br, bi, rr, ri;
    if (!a || !b || !out) return ZCC_ERR_NULL_PTR;
    ar = a->re; ai = a->im;
    br = b->re; bi = b->im;
    if (!ZCC_ALL4_FINITE(ar, ai, br, bi)) {
        out->re = zcc_make_nan();
        out->im = zcc_make_nan();
        return ZCC_ERR_NONFINITE_INPUT;
    }
    rr = ar - br;
    ri = ai - bi;
    if (!ZCC_ALL2_FINITE(rr, ri)) {
        out->re = rr; out->im = ri;
        return ZCC_ERR_OVERFLOW;
    }
    out->re = rr;
    out->im = ri;
    return ZCC_OK;
}

zcc_status zcc_c_mul(const zcc_c64 *a, const zcc_c64 *b, zcc_c64 *out) {
    double ar, ai, br, bi, rr, ri;
    if (!a || !b || !out) return ZCC_ERR_NULL_PTR;
    ar = a->re; ai = a->im;
    br = b->re; bi = b->im;
    if (!ZCC_ALL4_FINITE(ar, ai, br, bi)) {
        out->re = zcc_make_nan();
        out->im = zcc_make_nan();
        return ZCC_ERR_NONFINITE_INPUT;
    }
    rr = ar * br - ai * bi;
    ri = ar * bi + ai * br;
    if (!ZCC_ALL2_FINITE(rr, ri)) {
        out->re = rr; out->im = ri;
        return ZCC_ERR_OVERFLOW;
    }
    out->re = rr;
    out->im = ri;
    return ZCC_OK;
}

zcc_status zcc_c_div(const zcc_c64 *a, const zcc_c64 *b, zcc_c64 *out) {
    double ar, ai, br, bi;
    double abr, abi, aar, aai, amax, bmax, r, den, rr, ri;
    int scale_steps = 0;

    if (!a || !b || !out) return ZCC_ERR_NULL_PTR;
    ar = a->re; ai = a->im;
    br = b->re; bi = b->im;

    if (!ZCC_ALL4_FINITE(ar, ai, br, bi)) {
        out->re = zcc_make_nan();
        out->im = zcc_make_nan();
        return ZCC_ERR_NONFINITE_INPUT;
    }
    if (br == 0.0 && bi == 0.0) {
        out->re = zcc_make_nan();
        out->im = zcc_make_nan();
        return ZCC_ERR_DIV_BY_ZERO;
    }

    aar = ZCC_FABS_FAST(ar); aai = ZCC_FABS_FAST(ai);
    abr = ZCC_FABS_FAST(br); abi = ZCC_FABS_FAST(bi);
    amax = (aar > aai) ? aar : aai;
    bmax = (abr > abi) ? abr : abi;

    /* Fast unscaled Smith path for normal binary64 range [1e-150, 1e150] */
    if (bmax >= 1e-150 && bmax <= 1e150 && (amax == 0.0 || (amax >= 1e-150 && amax <= 1e150))) {
        if (abr >= abi) {
            r = bi / br;
            den = br + bi * r;
            rr = (ar + ai * r) / den;
            ri = (ai - ar * r) / den;
        } else {
            r = br / bi;
            den = bi + br * r;
            rr = (ar * r + ai) / den;
            ri = (ai * r - ar) / den;
        }
        if (!ZCC_ALL2_FINITE(rr, ri)) {
            out->re = rr; out->im = ri;
            return ZCC_ERR_OVERFLOW;
        }
        out->re = rr;
        out->im = ri;
        return ZCC_OK;
    }

    /* Power-of-2 exponent-scaled Smith path for extremes & subnormals */
    if (amax > 1e150) {
        ar *= ZCC_SCALE_DOWN; ai *= ZCC_SCALE_DOWN; scale_steps += 1;
    } else if (amax > 0.0 && amax < 1e-150) {
        ar *= ZCC_SCALE_UP;   ai *= ZCC_SCALE_UP;   scale_steps -= 1;
    }

    if (bmax > 1e150) {
        br *= ZCC_SCALE_DOWN; bi *= ZCC_SCALE_DOWN; scale_steps -= 1;
    } else if (bmax < 1e-150) {
        br *= ZCC_SCALE_UP;   bi *= ZCC_SCALE_UP;   scale_steps += 1;
    }

    if (ZCC_FABS_FAST(br) >= ZCC_FABS_FAST(bi)) {
        r = bi / br;
        den = br + bi * r;
        rr = (ar + ai * r) / den;
        ri = (ai - ar * r) / den;
    } else {
        r = br / bi;
        den = bi + br * r;
        rr = (ar * r + ai) / den;
        ri = (ai * r - ar) / den;
    }

    while (scale_steps > 0) {
        rr *= ZCC_SCALE_UP;
        ri *= ZCC_SCALE_UP;
        scale_steps--;
    }
    while (scale_steps < 0) {
        rr *= ZCC_SCALE_DOWN;
        ri *= ZCC_SCALE_DOWN;
        scale_steps++;
    }

    if (!ZCC_ALL2_FINITE(rr, ri)) {
        out->re = rr; out->im = ri;
        return ZCC_ERR_OVERFLOW;
    }
    out->re = rr;
    out->im = ri;
    return ZCC_OK;
}

zcc_status zcc_c_mul_batch(const zcc_c64 *a, const zcc_c64 *b, zcc_c64 *out, int n) {
    int i;
    if (!a || !b || !out) return ZCC_ERR_NULL_PTR;
    if (n <= 0 || n > (1 << 24)) return ZCC_ERR_INVALID_DIM;
    for (i = 0; i < n; i++) {
        double ar = a[i].re, ai = a[i].im;
        double br = b[i].re, bi = b[i].im;
        double rr, ri;
        if (!ZCC_ALL4_FINITE(ar, ai, br, bi)) return ZCC_ERR_NONFINITE_INPUT;
        rr = ar * br - ai * bi;
        ri = ar * bi + ai * br;
        if (!ZCC_ALL2_FINITE(rr, ri)) return ZCC_ERR_OVERFLOW;
        out[i].re = rr;
        out[i].im = ri;
    }
    return ZCC_OK;
}

zcc_status zcc_c_div_batch(const zcc_c64 *a, const zcc_c64 *b, zcc_c64 *out, int n) {
    int i;
    if (!a || !b || !out) return ZCC_ERR_NULL_PTR;
    if (n <= 0 || n > (1 << 24)) return ZCC_ERR_INVALID_DIM;
    for (i = 0; i < n; i++) {
        double ar = a[i].re, ai = a[i].im;
        double br = b[i].re, bi = b[i].im;
        double abr, abi, aar, aai, amax, bmax, r, den, rr, ri;
        if (!ZCC_ALL4_FINITE(ar, ai, br, bi)) return ZCC_ERR_NONFINITE_INPUT;
        if (br == 0.0 && bi == 0.0) return ZCC_ERR_DIV_BY_ZERO;
        aar = ZCC_FABS_FAST(ar); aai = ZCC_FABS_FAST(ai);
        abr = ZCC_FABS_FAST(br); abi = ZCC_FABS_FAST(bi);
        amax = (aar > aai) ? aar : aai;
        bmax = (abr > abi) ? abr : abi;
        if (bmax >= 1e-150 && bmax <= 1e150 && (amax == 0.0 || (amax >= 1e-150 && amax <= 1e150))) {
            if (abr >= abi) {
                r = bi / br;
                den = br + bi * r;
                rr = (ar + ai * r) / den;
                ri = (ai - ar * r) / den;
            } else {
                r = br / bi;
                den = bi + br * r;
                rr = (ar * r + ai) / den;
                ri = (ai * r - ar) / den;
            }
            if (!ZCC_ALL2_FINITE(rr, ri)) return ZCC_ERR_OVERFLOW;
            out[i].re = rr;
            out[i].im = ri;
        } else {
            zcc_c64 ta = {ar, ai}, tb = {br, bi}, to;
            zcc_status st = zcc_c_div(&ta, &tb, &to);
            if (st != ZCC_OK) return st;
            out[i] = to;
        }
    }
    return ZCC_OK;
}

zcc_status zcc_c_conj(const zcc_c64 *a, zcc_c64 *out) {
    double ar, ai;
    if (!a || !out) return ZCC_ERR_NULL_PTR;
    ar = a->re; ai = a->im;
    if (!ZCC_ALL2_FINITE(ar, ai)) {
        out->re = zcc_make_nan(); out->im = zcc_make_nan();
        return ZCC_ERR_NONFINITE_INPUT;
    }
    out->re = ar;
    out->im = -ai;
    return ZCC_OK;
}

zcc_status zcc_c_abs(const zcc_c64 *a, double *out_abs) {
    double ar, ai, ax, ay, mx, mn, r, mag;
    if (!a || !out_abs) return ZCC_ERR_NULL_PTR;
    ar = a->re; ai = a->im;
    if (!ZCC_ALL2_FINITE(ar, ai)) {
        *out_abs = zcc_make_nan();
        return ZCC_ERR_NONFINITE_INPUT;
    }
    ax = ZCC_FABS_FAST(ar); ay = ZCC_FABS_FAST(ai);
    mx = (ax > ay) ? ax : ay;
    mn = (ax > ay) ? ay : ax;
    if (mx == 0.0) { *out_abs = 0.0; return ZCC_OK; }
    r = mn / mx;
    mag = mx * zcc_sqrt(1.0 + r * r);
    if (!ZCC_ISFINITE_FAST(mag)) {
        *out_abs = mag;
        return ZCC_ERR_OVERFLOW;
    }
    *out_abs = mag;
    return ZCC_OK;
}

zcc_status zcc_c_arg(const zcc_c64 *a, double *out_arg) {
    double ar, ai;
    if (!a || !out_arg) return ZCC_ERR_NULL_PTR;
    ar = a->re; ai = a->im;
    if (!ZCC_ALL2_FINITE(ar, ai)) {
        *out_arg = zcc_make_nan();
        return ZCC_ERR_NONFINITE_INPUT;
    }
    *out_arg = zcc_atan2(ai, ar);
    return ZCC_OK;
}

zcc_status zcc_c_exp(const zcc_c64 *z, zcc_c64 *out) {
    double x, y, er, rr, ri;
    if (!z || !out) return ZCC_ERR_NULL_PTR;
    x = z->re; y = z->im;
    if (!ZCC_ALL2_FINITE(x, y)) {
        out->re = zcc_make_nan(); out->im = zcc_make_nan();
        return ZCC_ERR_NONFINITE_INPUT;
    }
    if (x > 709.782712893384) {
        out->re = zcc_make_pos_inf(); out->im = zcc_make_nan();
        return ZCC_ERR_OVERFLOW;
    }
    er = zcc_exp(x);
    rr = er * zcc_cos(y);
    ri = er * zcc_sin(y);
    if (!ZCC_ALL2_FINITE(rr, ri)) { out->re = rr; out->im = ri; return ZCC_ERR_OVERFLOW; }
    out->re = rr; out->im = ri;
    return ZCC_OK;
}

zcc_status zcc_c_sin(const zcc_c64 *z, zcc_c64 *out) {
    double x, y, rr, ri;
    if (!z || !out) return ZCC_ERR_NULL_PTR;
    x = z->re; y = z->im;
    if (!ZCC_ALL2_FINITE(x, y)) {
        out->re = zcc_make_nan(); out->im = zcc_make_nan();
        return ZCC_ERR_NONFINITE_INPUT;
    }
    if (ZCC_FABS_FAST(y) > 709.782712893384) {
        out->re = zcc_make_pos_inf(); out->im = zcc_make_pos_inf();
        return ZCC_ERR_OVERFLOW;
    }
    rr = zcc_sin(x) * zcc_cosh(y);
    ri = zcc_cos(x) * zcc_sinh(y);
    if (!ZCC_ALL2_FINITE(rr, ri)) { out->re = rr; out->im = ri; return ZCC_ERR_OVERFLOW; }
    out->re = rr; out->im = ri;
    return ZCC_OK;
}

zcc_status zcc_c_cos(const zcc_c64 *z, zcc_c64 *out) {
    double x, y, rr, ri;
    if (!z || !out) return ZCC_ERR_NULL_PTR;
    x = z->re; y = z->im;
    if (!ZCC_ALL2_FINITE(x, y)) {
        out->re = zcc_make_nan(); out->im = zcc_make_nan();
        return ZCC_ERR_NONFINITE_INPUT;
    }
    if (ZCC_FABS_FAST(y) > 709.782712893384) {
        out->re = zcc_make_pos_inf(); out->im = zcc_make_pos_inf();
        return ZCC_ERR_OVERFLOW;
    }
    rr = zcc_cos(x) * zcc_cosh(y);
    ri = -zcc_sin(x) * zcc_sinh(y);
    if (!ZCC_ALL2_FINITE(rr, ri)) { out->re = rr; out->im = ri; return ZCC_ERR_OVERFLOW; }
    out->re = rr; out->im = ri;
    return ZCC_OK;
}

zcc_status zcc_c_log(const zcc_c64 *z, zcc_c64 *out) {
    double x, y, ax, ay, mx, mn, r, rr, ri;
    if (!z || !out) return ZCC_ERR_NULL_PTR;
    x = z->re; y = z->im;
    if (!ZCC_ALL2_FINITE(x, y)) {
        out->re = zcc_make_nan(); out->im = zcc_make_nan();
        return ZCC_ERR_NONFINITE_INPUT;
    }
    if (x == 0.0 && y == 0.0) {
        out->re = zcc_make_neg_inf();
        out->im = zcc_atan2(y, x);
        return ZCC_ERR_DOMAIN;
    }
    ax = ZCC_FABS_FAST(x); ay = ZCC_FABS_FAST(y);
    mx = (ax > ay) ? ax : ay;
    mn = (ax > ay) ? ay : ax;
    r = mn / mx;
    rr = zcc_log(mx) + 0.5 * zcc_log(1.0 + r * r);
    ri = zcc_atan2(y, x);
    out->re = rr; out->im = ri;
    return ZCC_OK;
}

zcc_status zcc_c_sqrt(const zcc_c64 *z, zcc_c64 *out) {
    double x, y, ax, ay, mx, mn, mag, t, rr, ri;
    int scale = 0;
    if (!z || !out) return ZCC_ERR_NULL_PTR;
    x = z->re; y = z->im;
    if (!ZCC_ALL2_FINITE(x, y)) {
        out->re = zcc_make_nan(); out->im = zcc_make_nan();
        return ZCC_ERR_NONFINITE_INPUT;
    }
    if (x == 0.0 && y == 0.0) {
        out->re = 0.0;
        out->im = zcc_copysign(0.0, y);
        return ZCC_OK;
    }
    ax = ZCC_FABS_FAST(x); ay = ZCC_FABS_FAST(y);
    mx = (ax > ay) ? ax : ay;
    if (mx > 1e150) { x *= ZCC_SCALE_DOWN; y *= ZCC_SCALE_DOWN; scale = 1; }
    else if (mx < 1e-150) { x *= ZCC_SCALE_UP; y *= ZCC_SCALE_UP; scale = -1; }
    ax = ZCC_FABS_FAST(x); ay = ZCC_FABS_FAST(y);
    mx = (ax > ay) ? ax : ay; mn = (ax > ay) ? ay : ax;
    mag = mx * zcc_sqrt(1.0 + (mn / mx) * (mn / mx));
    if (x >= 0.0) {
        t = zcc_sqrt(0.5 * (mag + x));
        rr = t;
        ri = (t == 0.0) ? zcc_copysign(0.0, y) : (0.5 * y / t);
    } else {
        t = zcc_sqrt(0.5 * (mag - x));
        rr = (t == 0.0) ? 0.0 : (0.5 * ay / t);
        ri = zcc_signbit_neg(y) ? -t : t;
    }
    if (scale == 1) { rr *= 1.157920892373162e+77; ri *= 1.157920892373162e+77; }
    else if (scale == -1) { rr *= 8.636168555094445e-78; ri *= 8.636168555094445e-78; }
    out->re = rr; out->im = ri;
    return ZCC_OK;
}

zcc_status zcc_c_pow(const zcc_c64 *z, const zcc_c64 *w, zcc_c64 *out) {
    zcc_c64 lz, prod, zcopy, wcopy;
    zcc_status st;
    if (!z || !w || !out) return ZCC_ERR_NULL_PTR;
    zcopy = *z; wcopy = *w;
    if (!ZCC_ALL4_FINITE(zcopy.re, zcopy.im, wcopy.re, wcopy.im)) {
        out->re = zcc_make_nan(); out->im = zcc_make_nan();
        return ZCC_ERR_NONFINITE_INPUT;
    }
    if (zcopy.re == 0.0 && zcopy.im == 0.0) {
        if (wcopy.re > 0.0 && wcopy.im == 0.0) { out->re = 0.0; out->im = 0.0; return ZCC_OK; }
        if (wcopy.re == 0.0 && wcopy.im == 0.0) { out->re = 1.0; out->im = 0.0; return ZCC_OK; }
        return ZCC_ERR_DOMAIN;
    }
    st = zcc_c_log(&zcopy, &lz);
    if (st != ZCC_OK) return st;
    st = zcc_c_mul(&lz, &wcopy, &prod);
    if (st != ZCC_OK) return st;
    return zcc_c_exp(&prod, out);
}

zcc_status zcc_c_sinh(const zcc_c64 *z, zcc_c64 *out) {
    double x, y, rr, ri;
    if (!z || !out) return ZCC_ERR_NULL_PTR;
    x = z->re; y = z->im;
    if (!ZCC_ALL2_FINITE(x, y)) { out->re = zcc_make_nan(); out->im = zcc_make_nan(); return ZCC_ERR_NONFINITE_INPUT; }
    if (ZCC_FABS_FAST(x) > 709.782712893384) return ZCC_ERR_OVERFLOW;
    rr = zcc_sinh(x) * zcc_cos(y);
    ri = zcc_cosh(x) * zcc_sin(y);
    if (!ZCC_ALL2_FINITE(rr, ri)) return ZCC_ERR_OVERFLOW;
    out->re = rr; out->im = ri;
    return ZCC_OK;
}

zcc_status zcc_c_cosh(const zcc_c64 *z, zcc_c64 *out) {
    double x, y, rr, ri;
    if (!z || !out) return ZCC_ERR_NULL_PTR;
    x = z->re; y = z->im;
    if (!ZCC_ALL2_FINITE(x, y)) { out->re = zcc_make_nan(); out->im = zcc_make_nan(); return ZCC_ERR_NONFINITE_INPUT; }
    if (ZCC_FABS_FAST(x) > 709.782712893384) return ZCC_ERR_OVERFLOW;
    rr = zcc_cosh(x) * zcc_cos(y);
    ri = zcc_sinh(x) * zcc_sin(y);
    if (!ZCC_ALL2_FINITE(rr, ri)) return ZCC_ERR_OVERFLOW;
    out->re = rr; out->im = ri;
    return ZCC_OK;
}

zcc_status zcc_c_tanh(const zcc_c64 *z, zcc_c64 *out) {
    double x, y;
    zcc_c64 zc, s, c;
    zcc_status st;
    if (!z || !out) return ZCC_ERR_NULL_PTR;
    x = z->re; y = z->im;
    if (!ZCC_ALL2_FINITE(x, y)) { out->re = zcc_make_nan(); out->im = zcc_make_nan(); return ZCC_ERR_NONFINITE_INPUT; }
    if (x > 22.0)  { out->re = 1.0;  out->im = 0.0; return ZCC_OK; }
    if (x < -22.0) { out->re = -1.0; out->im = 0.0; return ZCC_OK; }
    zc.re = x; zc.im = y;
    if ((st = zcc_c_sinh(&zc, &s)) != ZCC_OK) return st;
    if ((st = zcc_c_cosh(&zc, &c)) != ZCC_OK) return st;
    return zcc_c_div(&s, &c, out);
}

zcc_status zcc_c_trust_poly(const zcc_c64 *z, zcc_c64 *out) {
    double x, y, rr, ri;
    if (!z || !out) return ZCC_ERR_NULL_PTR;
    x = z->re; y = z->im;
    if (!ZCC_ALL2_FINITE(x, y)) { out->re = zcc_make_nan(); out->im = zcc_make_nan(); return ZCC_ERR_NONFINITE_INPUT; }
    rr = x * x - y * y + 2.0 * x;
    ri = 2.0 * x * y + 2.0 * y;
    if (!ZCC_ALL2_FINITE(rr, ri)) return ZCC_ERR_OVERFLOW;
    out->re = rr; out->im = ri;
    return ZCC_OK;
}

zcc_status zcc_c_trust_poly_deriv(const zcc_c64 *z, zcc_c64 *out) {
    double x, y, rr, ri;
    if (!z || !out) return ZCC_ERR_NULL_PTR;
    x = z->re; y = z->im;
    if (!ZCC_ALL2_FINITE(x, y)) { out->re = zcc_make_nan(); out->im = zcc_make_nan(); return ZCC_ERR_NONFINITE_INPUT; }
    rr = 2.0 * x + 2.0;
    ri = 2.0 * y;
    if (!ZCC_ALL2_FINITE(rr, ri)) return ZCC_ERR_OVERFLOW;
    out->re = rr; out->im = ri;
    return ZCC_OK;
}

zcc_status zcc_c_poly_eval_and_deriv(
    const zcc_c64 *coeffs, int degree, const zcc_c64 *z, zcc_c64 *out_val, zcc_c64 *out_deriv
) {
    int i;
    zcc_c64 val, deriv, zv, tmp;
    zcc_status st;
    if (!coeffs || !z || !out_val) return ZCC_ERR_NULL_PTR;
    if (degree < 0) return ZCC_ERR_INVALID_DIM;
    zv = *z;
    if (!ZCC_ALL2_FINITE(zv.re, zv.im)) return ZCC_ERR_NONFINITE_INPUT;
    val = coeffs[degree];
    deriv.re = 0.0; deriv.im = 0.0;
    for (i = degree - 1; i >= 0; i--) {
        if ((st = zcc_c_mul(&deriv, &zv, &tmp)) != ZCC_OK) return st;
        if ((st = zcc_c_add(&tmp, &val, &deriv)) != ZCC_OK) return st;
        if ((st = zcc_c_mul(&val, &zv, &tmp)) != ZCC_OK) return st;
        if ((st = zcc_c_add(&tmp, &coeffs[i], &val)) != ZCC_OK) return st;
    }
    *out_val = val;
    if (out_deriv) *out_deriv = deriv;
    return ZCC_OK;
}

zcc_status zcc_c_newton_root(
    const zcc_c64 *coeffs, int degree, const zcc_c64 *z_init,
    double tol, int max_iter, zcc_c64 *out_root, int *out_iters
) {
    int it;
    zcc_c64 z, f, df, step;
    double abs_f;
    zcc_status st;
    if (!coeffs || !z_init || !out_root) return ZCC_ERR_NULL_PTR;
    if (degree < 1 || max_iter < 1 || tol <= 0.0 || !ZCC_ISFINITE_FAST(tol)) return ZCC_ERR_INVALID_DIM;
    z = *z_init;
    for (it = 0; it < max_iter; it++) {
        if ((st = zcc_c_poly_eval_and_deriv(coeffs, degree, &z, &f, &df)) != ZCC_OK) return st;
        if ((st = zcc_c_abs(&f, &abs_f)) != ZCC_OK) return st;
        if (abs_f <= tol) {
            *out_root = z;
            if (out_iters) *out_iters = it;
            return ZCC_OK;
        }
        if ((st = zcc_c_div(&f, &df, &step)) != ZCC_OK) return st;
        if ((st = zcc_c_sub(&z, &step, &z)) != ZCC_OK) return st;
    }
    if (out_iters) *out_iters = max_iter;
    return ZCC_ERR_NOT_CONVERGED;
}

zcc_status zcc_cauchy_riemann_residual(
    zcc_c_fn fn, const void *ctx, const zcc_c64 *z, double h, double *out_residual
) {
    zcc_c64 zp, zm, fp, fm;
    double du_dx, dv_dx, du_dy, dv_dy, r1, r2;
    zcc_status st;
    if (!fn || !z || !out_residual) return ZCC_ERR_NULL_PTR;
    if (h <= 0.0 || !ZCC_ISFINITE_FAST(h)) return ZCC_ERR_DOMAIN;
    if (!ZCC_ALL2_FINITE(z->re, z->im)) return ZCC_ERR_NONFINITE_INPUT;

    zp.re = z->re + h; zp.im = z->im; zm.re = z->re - h; zm.im = z->im;
    if ((st = fn(&zp, ctx, &fp)) != ZCC_OK) return st;
    if ((st = fn(&zm, ctx, &fm)) != ZCC_OK) return st;
    du_dx = (fp.re - fm.re) / (2.0 * h);
    dv_dx = (fp.im - fm.im) / (2.0 * h);

    zp.re = z->re; zp.im = z->im + h; zm.re = z->re; zm.im = z->im - h;
    if ((st = fn(&zp, ctx, &fp)) != ZCC_OK) return st;
    if ((st = fn(&zm, ctx, &fm)) != ZCC_OK) return st;
    du_dy = (fp.re - fm.re) / (2.0 * h);
    dv_dy = (fp.im - fm.im) / (2.0 * h);

    r1 = ZCC_FABS_FAST(du_dx - dv_dy);
    r2 = ZCC_FABS_FAST(du_dy + dv_dx);
    *out_residual = (r1 > r2) ? r1 : r2;
    return ZCC_OK;
}

zcc_status zcc_cauchy_riemann_neighborhood_probe(
    zcc_c_fn fn, const void *ctx, const zcc_c64 *center, double radius, double h,
    double tol, double *out_max_residual, zcc_analyticity_verdict *out_verdict
) {
    int k;
    double max_res = 0.0, res = 0.0;
    zcc_c64 pt;
    zcc_status st;
    static const double offs_cos[8] = {1.0, 0.7071067811865476, 0.0, -0.7071067811865476, -1.0, -0.7071067811865476, 0.0, 0.7071067811865476};
    static const double offs_sin[8] = {0.0, 0.7071067811865476, 1.0, 0.7071067811865476, 0.0, -0.7071067811865476, -1.0, -0.7071067811865476};
    if (!fn || !center || !out_max_residual || !out_verdict) return ZCC_ERR_NULL_PTR;
    if (radius <= 0.0 || h <= 0.0 || tol <= 0.0 || !ZCC_ALL4_FINITE(radius, h, tol, center->re)) return ZCC_ERR_DOMAIN;
    if ((st = zcc_cauchy_riemann_residual(fn, ctx, center, h, &res)) != ZCC_OK) return st;
    max_res = res;
    for (k = 0; k < 8; k++) {
        double r_ring = (k % 2 == 0) ? radius : (0.5 * radius);
        pt.re = center->re + r_ring * offs_cos[k];
        pt.im = center->im + r_ring * offs_sin[k];
        if ((st = zcc_cauchy_riemann_residual(fn, ctx, &pt, h, &res)) != ZCC_OK) return st;
        if (res > max_res) max_res = res;
    }
    *out_max_residual = max_res;
    *out_verdict = (max_res <= tol) ? ZCC_ANALYTIC_NEIGHBORHOOD_CR_PASS : ZCC_ANALYTIC_CR_REJECTED;
    return ZCC_OK;
}

zcc_status zcc_contour_integral_circle(
    zcc_c_fn fn, const void *ctx,
    const zcc_c64 *center, double radius, int n_steps, double sing_thresh, zcc_c64 *out
) {
    int k;
    double dtheta, sum_re = 0.0, sum_im = 0.0;
    zcc_status st;
    if (!fn || !center || !out) return ZCC_ERR_NULL_PTR;
    if (!ZCC_ALL4_FINITE(center->re, center->im, radius, sing_thresh)) return ZCC_ERR_NONFINITE_INPUT;
    if (radius <= 0.0 || sing_thresh <= 0.0) return ZCC_ERR_DOMAIN;
    if (n_steps < 8) return ZCC_ERR_INVALID_DIM;
    dtheta = ZCC_TWO_PI / (double)n_steps;
    for (k = 0; k < n_steps; k++) {
        double th = (double)k * dtheta, ct = zcc_cos(th), st_sin = zcc_sin(th), fmag;
        zcc_c64 zk, fz, dz, prod;
        zk.re = center->re + radius * ct; zk.im = center->im + radius * st_sin;
        st = fn(&zk, ctx, &fz);
        if (st == ZCC_ERR_DIV_BY_ZERO || st == ZCC_ERR_OVERFLOW || st == ZCC_ERR_DOMAIN) return ZCC_ERR_CONTOUR_SINGULARITY;
        if (st != ZCC_OK) return st;
        st = zcc_c_abs(&fz, &fmag);
        if (st != ZCC_OK || fmag > sing_thresh) return ZCC_ERR_CONTOUR_SINGULARITY;
        dz.re = -radius * st_sin * dtheta; dz.im = radius * ct * dtheta;
        if ((st = zcc_c_mul(&fz, &dz, &prod)) != ZCC_OK) return st;
        sum_re += prod.re; sum_im += prod.im;
    }
    if (!ZCC_ALL2_FINITE(sum_re, sum_im)) return ZCC_ERR_OVERFLOW;
    out->re = sum_re; out->im = sum_im;
    return ZCC_OK;
}

zcc_status zcc_contour_integral_adaptive(
    zcc_c_fn fn, const void *ctx,
    const zcc_c64 *center, double radius, double tol, int max_steps,
    double sing_thresh, zcc_c64 *out, double *out_err_est, int *out_steps_used
) {
    int n = 32;
    zcc_c64 prev = {0.0, 0.0}, cur = {0.0, 0.0}, diff;
    double err = 0.0;
    zcc_status st;
    if (!fn || !center || !out) return ZCC_ERR_NULL_PTR;
    if (tol <= 0.0 || max_steps < 64) return ZCC_ERR_INVALID_DIM;
    if ((st = zcc_contour_integral_circle(fn, ctx, center, radius, n, sing_thresh, &prev)) != ZCC_OK) return st;
    while (n * 2 <= max_steps) {
        n *= 2;
        if ((st = zcc_contour_integral_circle(fn, ctx, center, radius, n, sing_thresh, &cur)) != ZCC_OK) return st;
        if ((st = zcc_c_sub(&cur, &prev, &diff)) != ZCC_OK) return st;
        if ((st = zcc_c_abs(&diff, &err)) != ZCC_OK) return st;
        if (err <= tol) {
            *out = cur;
            if (out_err_est) *out_err_est = err;
            if (out_steps_used) *out_steps_used = n;
            return ZCC_OK;
        }
        prev = cur;
    }
    *out = cur;
    if (out_err_est) *out_err_est = err;
    if (out_steps_used) *out_steps_used = n;
    return ZCC_ERR_NOT_CONVERGED;
}

zcc_status zcc_c_residue_simple_pole(
    zcc_c_fn fn, const void *ctx, const zcc_c64 *pole, double radius,
    double tol, zcc_c64 *out_residue
) {
    zcc_c64 integral, two_pi_i = {0.0, ZCC_TWO_PI};
    zcc_status st;
    if (!fn || !pole || !out_residue) return ZCC_ERR_NULL_PTR;
    st = zcc_contour_integral_adaptive(fn, ctx, pole, radius, tol, 2048, 1e12, &integral, 0, 0);
    if (st != ZCC_OK) return st;
    return zcc_c_div(&integral, &two_pi_i, out_residue);
}

static double zcc_wrap_angle(double d) {
    while (d > ZCC_PI) d -= ZCC_TWO_PI;
    while (d < -ZCC_PI) d += ZCC_TWO_PI;
    return d;
}

static zcc_status zcc_step_winding_sample(
    double re, double im, double zero_tol, int *started,
    double *prev_arg, double *first_arg, double *total_darg
) {
    double mag, cur_arg, step_d;
    if (!ZCC_ALL2_FINITE(re, im)) return ZCC_ERR_NONFINITE_INPUT;
    mag = zcc_hypot_safe(re, im);
    if (!ZCC_ISFINITE_FAST(mag)) return ZCC_ERR_OVERFLOW;
    if (mag <= zero_tol) return ZCC_ERR_CONTOUR_SINGULARITY;
    cur_arg = zcc_atan2(im, re);
    if (!(*started)) { *first_arg = cur_arg; *prev_arg = cur_arg; *started = 1; return ZCC_OK; }
    step_d = zcc_wrap_angle(cur_arg - *prev_arg);
    if (ZCC_FABS_FAST(step_d) >= 2.5) return ZCC_ERR_AMBIGUOUS_PHASE;
    *total_darg += step_d;
    *prev_arg = cur_arg;
    return ZCC_OK;
}

zcc_status zcc_winding_number_grid(
    const double *h_re, const double *h_im, int grid_n, double zero_tol, int *out_winding
) {
    int i, idx, started = 0;
    double total_darg = 0.0, prev_arg = 0.0, first_arg = 0.0, close_step, w_exact, w_round;
    zcc_status st;
    if (!h_re || !h_im || !out_winding) return ZCC_ERR_NULL_PTR;
    if (grid_n < 4 || grid_n > 32768) return ZCC_ERR_INVALID_DIM;
    if (zero_tol <= 0.0 || !ZCC_ISFINITE_FAST(zero_tol)) return ZCC_ERR_DOMAIN;

    for (i = 0; i < grid_n; i++) {
        idx = i;
        if ((st = zcc_step_winding_sample(h_re[idx], h_im[idx], zero_tol, &started, &prev_arg, &first_arg, &total_darg)) != ZCC_OK) return st;
    }
    for (i = 1; i < grid_n; i++) {
        idx = i * grid_n + (grid_n - 1);
        if ((st = zcc_step_winding_sample(h_re[idx], h_im[idx], zero_tol, &started, &prev_arg, &first_arg, &total_darg)) != ZCC_OK) return st;
    }
    for (i = grid_n - 2; i >= 0; i--) {
        idx = (grid_n - 1) * grid_n + i;
        if ((st = zcc_step_winding_sample(h_re[idx], h_im[idx], zero_tol, &started, &prev_arg, &first_arg, &total_darg)) != ZCC_OK) return st;
    }
    for (i = grid_n - 2; i >= 1; i--) {
        idx = i * grid_n;
        if ((st = zcc_step_winding_sample(h_re[idx], h_im[idx], zero_tol, &started, &prev_arg, &first_arg, &total_darg)) != ZCC_OK) return st;
    }
    close_step = zcc_wrap_angle(first_arg - prev_arg);
    if (ZCC_FABS_FAST(close_step) >= 2.5) return ZCC_ERR_AMBIGUOUS_PHASE;
    total_darg += close_step;
    w_exact = total_darg / ZCC_TWO_PI;
    w_round = (double)(long long)(w_exact >= 0.0 ? (w_exact + 0.5) : (w_exact - 0.5));
    if (ZCC_FABS_FAST(w_exact - w_round) > 0.15) return ZCC_ERR_AMBIGUOUS_PHASE;
    *out_winding = (int)w_round;
    return ZCC_OK;
}

zcc_status zcc_winding_number_contour_adaptive(
    zcc_c_fn fn, const void *ctx, const zcc_c64 *center, double radius,
    double zero_tol, int max_steps, int *out_winding, double *out_closure_err
) {
    int n = 64;
    zcc_status st;
    if (!fn || !center || !out_winding) return ZCC_ERR_NULL_PTR;
    if (radius <= 0.0 || zero_tol <= 0.0 || max_steps < 64) return ZCC_ERR_INVALID_DIM;
    while (n <= max_steps) {
        int k, started = 0, ok_coarse = 1;
        double dth = ZCC_TWO_PI / (double)n, total_darg = 0.0, prev_arg = 0.0, first_arg = 0.0;
        for (k = 0; k < n; k++) {
            double th = (double)k * dth;
            zcc_c64 zk = {center->re + radius * zcc_cos(th), center->im + radius * zcc_sin(th)}, fz;
            st = fn(&zk, ctx, &fz);
            if (st == ZCC_ERR_DIV_BY_ZERO || st == ZCC_ERR_OVERFLOW || st == ZCC_ERR_DOMAIN) return ZCC_ERR_CONTOUR_SINGULARITY;
            if (st != ZCC_OK) return st;
            st = zcc_step_winding_sample(fz.re, fz.im, zero_tol, &started, &prev_arg, &first_arg, &total_darg);
            if (st == ZCC_ERR_CONTOUR_SINGULARITY) return ZCC_ERR_CONTOUR_SINGULARITY;
            if (st == ZCC_ERR_AMBIGUOUS_PHASE) { ok_coarse = 0; break; }
            if (st != ZCC_OK) return st;
        }
        if (ok_coarse) {
            double close_step = zcc_wrap_angle(first_arg - prev_arg);
            if (ZCC_FABS_FAST(close_step) < 2.5) {
                double w_exact, w_round, diff;
                total_darg += close_step;
                w_exact = total_darg / ZCC_TWO_PI;
                w_round = (double)(long long)(w_exact >= 0.0 ? (w_exact + 0.5) : (w_exact - 0.5));
                diff = ZCC_FABS_FAST(w_exact - w_round);
                if (diff <= 0.05) {
                    *out_winding = (int)w_round;
                    if (out_closure_err) *out_closure_err = diff;
                    return ZCC_OK;
                }
            }
        }
        n *= 2;
    }
    return ZCC_ERR_AMBIGUOUS_PHASE;
}

zcc_status zcc_mandelbrot_escape(double cr, double ci, int max_iter, double bailout, int *out_iters) {
    int it = 0;
    double zr = 0.0, zi = 0.0, b2;
    if (!out_iters) return ZCC_ERR_NULL_PTR;
    if (!ZCC_ALL2_FINITE(cr, ci) || !ZCC_ISFINITE_FAST(bailout)) return ZCC_ERR_NONFINITE_INPUT;
    if (max_iter < 1 || bailout <= 0.0) return ZCC_ERR_INVALID_DIM;
    b2 = bailout * bailout;
    while (it < max_iter) {
        double zr2 = zr * zr, zi2 = zi * zi;
        if (zr2 + zi2 > b2) break;
        zi = 2.0 * zr * zi + ci;
        zr = zr2 - zi2 + cr;
        it++;
    }
    *out_iters = it;
    return ZCC_OK;
}

zcc_status zcc_julia_escape(double zr, double zi, double cr, double ci, int max_iter, double bailout, int *out_iters) {
    int it = 0;
    double b2;
    if (!out_iters) return ZCC_ERR_NULL_PTR;
    if (!ZCC_ALL4_FINITE(zr, zi, cr, ci) || !ZCC_ISFINITE_FAST(bailout)) return ZCC_ERR_NONFINITE_INPUT;
    if (max_iter < 1 || bailout <= 0.0) return ZCC_ERR_INVALID_DIM;
    b2 = bailout * bailout;
    while (it < max_iter) {
        double zr2 = zr * zr, zi2 = zi * zi;
        if (zr2 + zi2 > b2) break;
        zi = 2.0 * zr * zi + ci;
        zr = zr2 - zi2 + cr;
        it++;
    }
    *out_iters = it;
    return ZCC_OK;
}
