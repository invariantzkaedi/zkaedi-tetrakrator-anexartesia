/* zcc_complex.h — ZCC ARISTON OMEGA: High-Speed Scaled Complex Analysis + Batch Kernels */
#ifndef ZCC_COMPLEX_H
#define ZCC_COMPLEX_H

#include "zcc_status.h"

typedef struct {
    double re;
    double im;
} zcc_c64;

typedef zcc_status (*zcc_c_fn)(const zcc_c64 *z, const void *ctx, zcc_c64 *out);

/* Core arithmetic (aliasing-safe, zero-call fast finite & normal-range paths) */
zcc_status zcc_c_add(const zcc_c64 *a, const zcc_c64 *b, zcc_c64 *out);
zcc_status zcc_c_sub(const zcc_c64 *a, const zcc_c64 *b, zcc_c64 *out);
zcc_status zcc_c_mul(const zcc_c64 *a, const zcc_c64 *b, zcc_c64 *out);
zcc_status zcc_c_div(const zcc_c64 *a, const zcc_c64 *b, zcc_c64 *out);
zcc_status zcc_c_conj(const zcc_c64 *a, zcc_c64 *out);

/* Batched vector complex kernels (aliasing-safe: out may alias a and/or b) */
zcc_status zcc_c_mul_batch(const zcc_c64 *a, const zcc_c64 *b, zcc_c64 *out, int n);
zcc_status zcc_c_div_batch(const zcc_c64 *a, const zcc_c64 *b, zcc_c64 *out, int n);

zcc_status zcc_c_abs(const zcc_c64 *a, double *out_abs);
zcc_status zcc_c_arg(const zcc_c64 *a, double *out_arg);

zcc_status zcc_c_exp(const zcc_c64 *z, zcc_c64 *out);
zcc_status zcc_c_sin(const zcc_c64 *z, zcc_c64 *out);
zcc_status zcc_c_cos(const zcc_c64 *z, zcc_c64 *out);
zcc_status zcc_c_log(const zcc_c64 *z, zcc_c64 *out);

zcc_status zcc_c_sqrt(const zcc_c64 *z, zcc_c64 *out);
zcc_status zcc_c_pow(const zcc_c64 *z, const zcc_c64 *w, zcc_c64 *out);
zcc_status zcc_c_sinh(const zcc_c64 *z, zcc_c64 *out);
zcc_status zcc_c_cosh(const zcc_c64 *z, zcc_c64 *out);
zcc_status zcc_c_tanh(const zcc_c64 *z, zcc_c64 *out);

zcc_status zcc_c_trust_poly(const zcc_c64 *z, zcc_c64 *out);
zcc_status zcc_c_trust_poly_deriv(const zcc_c64 *z, zcc_c64 *out);

zcc_status zcc_c_poly_eval_and_deriv(
    const zcc_c64 *coeffs, int degree, const zcc_c64 *z, zcc_c64 *out_val, zcc_c64 *out_deriv
);
zcc_status zcc_c_newton_root(
    const zcc_c64 *coeffs, int degree, const zcc_c64 *z_init,
    double tol, int max_iter, zcc_c64 *out_root, int *out_iters
);

zcc_status zcc_cauchy_riemann_residual(
    zcc_c_fn fn, const void *ctx, const zcc_c64 *z, double h, double *out_residual
);
zcc_status zcc_cauchy_riemann_neighborhood_probe(
    zcc_c_fn fn, const void *ctx, const zcc_c64 *center, double radius, double h,
    double tol, double *out_max_residual, zcc_analyticity_verdict *out_verdict
);

zcc_status zcc_contour_integral_circle(
    zcc_c_fn fn, const void *ctx,
    const zcc_c64 *center, double radius, int n_steps, double sing_thresh, zcc_c64 *out
);
zcc_status zcc_contour_integral_adaptive(
    zcc_c_fn fn, const void *ctx,
    const zcc_c64 *center, double radius, double tol, int max_steps,
    double sing_thresh, zcc_c64 *out, double *out_err_est, int *out_steps_used
);
zcc_status zcc_c_residue_simple_pole(
    zcc_c_fn fn, const void *ctx, const zcc_c64 *pole, double radius,
    double tol, zcc_c64 *out_residue
);

zcc_status zcc_winding_number_grid(
    const double *h_re, const double *h_im, int grid_n, double zero_tol, int *out_winding
);
zcc_status zcc_winding_number_contour_adaptive(
    zcc_c_fn fn, const void *ctx, const zcc_c64 *center, double radius,
    double zero_tol, int max_steps, int *out_winding, double *out_closure_err
);

zcc_status zcc_mandelbrot_escape(double cr, double ci, int max_iter, double bailout, int *out_iters);
zcc_status zcc_julia_escape(double zr, double zi, double cr, double ci, int max_iter, double bailout, int *out_iters);

#endif /* ZCC_COMPLEX_H */
