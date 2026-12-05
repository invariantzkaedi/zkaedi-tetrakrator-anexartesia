/* zcc_spectral.c — ZCC ARISTON OMEGA: Spectral FFT Implementation */
#include "zcc_spectral.h"
#include "zcc_math_compat.h"

zcc_status zcc_fft_radix2(double *re, double *im, int n, int inverse) {
    int i, j, len, half;
    if (!re || !im) return ZCC_ERR_NULL_PTR;
    if (re == im) return ZCC_ERR_DOMAIN;
    if (n <= 0 || n > (1 << 20)) return ZCC_ERR_INVALID_DIM;
    if ((n & (n - 1)) != 0) return ZCC_ERR_NON_POWER_OF_TWO;

    for (i = 0; i < n; i++) {
        if (!ZCC_ALL2_FINITE(re[i], im[i])) return ZCC_ERR_NONFINITE_INPUT;
    }

    j = 0;
    for (i = 1; i < n; i++) {
        int bit = n >> 1;
        while (j & bit) { j ^= bit; bit >>= 1; }
        j ^= bit;
        if (i < j) {
            double tr = re[i]; re[i] = re[j]; re[j] = tr;
            double ti = im[i]; im[i] = im[j]; im[j] = ti;
        }
    }

    for (len = 2; len <= n; len <<= 1) {
        double ang = (inverse ? ZCC_TWO_PI : -ZCC_TWO_PI) / (double)len;
        double wlen_re = zcc_cos(ang), wlen_im = zcc_sin(ang);
        half = len >> 1;
        for (i = 0; i < n; i += len) {
            double w_re = 1.0, w_im = 0.0;
            for (j = 0; j < half; j++) {
                int u_idx = i + j, v_idx = u_idx + half;
                double vr = re[v_idx] * w_re - im[v_idx] * w_im;
                double vi = re[v_idx] * w_im + im[v_idx] * w_re;
                double ur = re[u_idx], ui = im[u_idx], nw_re;
                re[u_idx] = ur + vr; im[u_idx] = ui + vi;
                re[v_idx] = ur - vr; im[v_idx] = ui - vi;
                nw_re = w_re * wlen_re - w_im * wlen_im;
                w_im = w_re * wlen_im + w_im * wlen_re;
                w_re = nw_re;
            }
        }
    }

    if (inverse) {
        double inv_n = 1.0 / (double)n;
        for (i = 0; i < n; i++) { re[i] *= inv_n; im[i] *= inv_n; }
    }
    return ZCC_OK;
}

zcc_status zcc_spectral_energy(const double *re, const double *im, int n, double *out_energy) {
    int i;
    double e = 0.0;
    if (!re || !im || !out_energy) return ZCC_ERR_NULL_PTR;
    if (n <= 0 || n > (1 << 20)) return ZCC_ERR_INVALID_DIM;
    for (i = 0; i < n; i++) {
        if (!ZCC_ALL2_FINITE(re[i], im[i])) return ZCC_ERR_NONFINITE_INPUT;
        e += re[i] * re[i] + im[i] * im[i];
    }
    if (!ZCC_ISFINITE_FAST(e)) return ZCC_ERR_OVERFLOW;
    *out_energy = e;
    return ZCC_OK;
}

zcc_status zcc_spectral_anomaly_score(const double *re, const double *im, int n, double *out_score) {
    int k, half, cutoff;
    double tot = 0.0, hi = 0.0;
    if (!re || !im || !out_score) return ZCC_ERR_NULL_PTR;
    if (n < 4 || n > (1 << 20)) return ZCC_ERR_INVALID_DIM;
    half = n / 2; cutoff = n / 4;
    for (k = 1; k <= half; k++) {
        double mag2;
        if (!ZCC_ALL2_FINITE(re[k], im[k])) return ZCC_ERR_NONFINITE_INPUT;
        mag2 = re[k] * re[k] + im[k] * im[k];
        tot += mag2;
        if (k >= cutoff) hi += mag2;
    }
    if (!ZCC_ISFINITE_FAST(tot)) return ZCC_ERR_OVERFLOW;
    *out_score = (tot <= 1e-30) ? 0.0 : (hi / tot);
    return ZCC_OK;
}
