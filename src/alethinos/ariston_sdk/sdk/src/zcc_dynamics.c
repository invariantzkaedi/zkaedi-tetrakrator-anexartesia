/* zcc_dynamics.c — ZCC ARISTON OMEGA: Dynamics & Golden Harmonic Implementation */
#include "zcc_dynamics.h"
#include "zcc_math_compat.h"

static double zcc_softplus_safe(double x) {
    if (x > 35.0) return x;
    if (x < -35.0) return zcc_exp(x);
    return zcc_log(1.0 + zcc_exp(x));
}

static double zcc_sigmoid_safe(double x) {
    if (x > 35.0) return 1.0;
    if (x < -35.0) return 0.0;
    return 1.0 / (1.0 + zcc_exp(-x));
}

static zcc_status zcc_validate_hyper_params(const zcc_hyper_params *p) {
    int i;
    if (!p || !p->amplitudes || !p->frequencies || !p->phases || !p->exp_coeffs || !p->decay_rates) {
        return ZCC_ERR_NULL_PTR;
    }
    if (p->n_components <= 0 || p->n_components > 4096) return ZCC_ERR_INVALID_DIM;
    if (!ZCC_ALL4_FINITE(p->alpha0, p->alpha1, p->alpha2, p->eta) || !ZCC_ISFINITE_FAST(p->gamma)) {
        return ZCC_ERR_NONFINITE_INPUT;
    }
    for (i = 0; i < p->n_components; i++) {
        if (!ZCC_ALL4_FINITE(p->amplitudes[i], p->frequencies[i], p->phases[i], p->exp_coeffs[i])
            || !ZCC_ISFINITE_FAST(p->decay_rates[i])) {
            return ZCC_ERR_NONFINITE_INPUT;
        }
    }
    return ZCC_OK;
}

zcc_status zcc_hyper_signal_real(
    const zcc_hyper_params *p, double t, double delayed_h, double *out_val
) {
    int i;
    double total = 0.0, poly_base, integ_mod, feedback, res;
    zcc_status st;
    if (!out_val) return ZCC_ERR_NULL_PTR;
    if ((st = zcc_validate_hyper_params(p)) != ZCC_OK) return st;
    if (!ZCC_ALL2_FINITE(t, delayed_h)) return ZCC_ERR_NONFINITE_INPUT;
    if (t < 0.0) return ZCC_ERR_DOMAIN;

    for (i = 0; i < p->n_components; i++) {
        double a_t = p->amplitudes[i] * (1.0 + 0.1 * zcc_sin(t));
        double b_t = p->frequencies[i] * (1.0 + 0.1 * zcc_cos(t));
        total += a_t * zcc_sin(b_t * t + p->phases[i]);
        total += p->exp_coeffs[i] * zcc_exp(-p->decay_rates[i] * t);
    }
    poly_base = p->alpha0 * t * t + p->alpha1 * zcc_sin(ZCC_TWO_PI * t) + p->alpha2 * zcc_log(1.0 + t);
    integ_mod = zcc_softplus_safe(t * t) * 0.05;
    feedback = p->eta * delayed_h * zcc_sigmoid_safe(p->gamma * delayed_h);
    res = total + poly_base + integ_mod + feedback;
    if (!ZCC_ISFINITE_FAST(res)) return ZCC_ERR_OVERFLOW;
    *out_val = res;
    return ZCC_OK;
}

zcc_status zcc_hyper_signal_complex(
    const zcc_hyper_params *p, const zcc_c64 *z, zcc_c64 *out
) {
    int i;
    double acc_re = 0.0, acc_im = 0.0, zr, zi;
    zcc_status st;
    if (!z || !out) return ZCC_ERR_NULL_PTR;
    if ((st = zcc_validate_hyper_params(p)) != ZCC_OK) return st;
    zr = z->re; zi = z->im;
    if (!ZCC_ALL2_FINITE(zr, zi)) return ZCC_ERR_NONFINITE_INPUT;
    for (i = 0; i < p->n_components; i++) {
        zcc_c64 arg, s_val, e_arg, e_val;
        arg.re = p->frequencies[i] * zr + p->phases[i]; arg.im = p->frequencies[i] * zi;
        if ((st = zcc_c_sin(&arg, &s_val)) != ZCC_OK) return st;
        e_arg.re = -p->decay_rates[i] * zr; e_arg.im = -p->decay_rates[i] * zi;
        if ((st = zcc_c_exp(&e_arg, &e_val)) != ZCC_OK) return st;
        acc_re += p->amplitudes[i] * s_val.re + p->exp_coeffs[i] * e_val.re;
        acc_im += p->amplitudes[i] * s_val.im + p->exp_coeffs[i] * e_val.im;
    }
    if (!ZCC_ALL2_FINITE(acc_re, acc_im)) return ZCC_ERR_OVERFLOW;
    out->re = acc_re; out->im = acc_im;
    return ZCC_OK;
}

zcc_status zcc_golden_harmonic_eval(
    int n_modes, double f0, const double *amps, const double *phases,
    const double *decays, double t, double *out_val
) {
    int k;
    double phi_pow = 1.0, sum = 0.0;
    if (!amps || !phases || !decays || !out_val) return ZCC_ERR_NULL_PTR;
    if (n_modes <= 0 || n_modes > 1024) return ZCC_ERR_INVALID_DIM;
    if (!ZCC_ALL2_FINITE(f0, t)) return ZCC_ERR_NONFINITE_INPUT;
    for (k = 0; k < n_modes; k++) {
        double omega;
        if (!ZCC_ALL2_FINITE(amps[k], phases[k]) || !ZCC_ISFINITE_FAST(decays[k])) return ZCC_ERR_NONFINITE_INPUT;
        omega = ZCC_TWO_PI * f0 * phi_pow;
        sum += amps[k] * zcc_sin(omega * t + phases[k]) * zcc_exp(-decays[k] * t);
        phi_pow *= ZCC_PHI;
    }
    if (!ZCC_ISFINITE_FAST(sum)) return ZCC_ERR_OVERFLOW;
    *out_val = sum;
    return ZCC_OK;
}
