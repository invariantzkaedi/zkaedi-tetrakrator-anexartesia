/* zcc_linalg_ode_autodiff.h — ZCC ARISTON OMEGA: Linear Algebra, Quadrature, ODE & Autodiff */
#ifndef ZCC_LINALG_ODE_AUTODIFF_H
#define ZCC_LINALG_ODE_AUTODIFF_H

#include "zcc_status.h"

#define ZCC_LU_MAX_N 32
#define ZCC_ODE_MAX_DIM 16

typedef zcc_status (*zcc_real_fn)(double x, const void *ctx, double *out_y);
typedef zcc_status (*zcc_ode_rhs_fn)(double t, const double *y, const void *ctx, double *out_dydt);

zcc_status zcc_mat_mul(const double *A, const double *B, double *C, int m, int k, int n);
zcc_status zcc_lu_solve(const double *A, const double *b, int n, double *out_x);
zcc_status zcc_csr_matvec(
    int n_rows, int n_cols, const int *row_ptr, const int *col_idx, const double *vals,
    const double *x, double *out_y
);
zcc_status zcc_quad_adaptive_simpson(
    zcc_real_fn fn, const void *ctx, double a, double b,
    double tol, int max_depth, double *out_integral, double *out_err_est
);
zcc_status zcc_rk4_step(
    zcc_ode_rhs_fn rhs, const void *ctx, double t, double dt,
    const double *y_in, int dim, double *y_out
);
zcc_status zcc_rk4_adaptive(
    zcc_ode_rhs_fn rhs, const void *ctx, double t0, double t1,
    const double *y0, int dim, double tol, int max_steps,
    double *y_out, int *out_steps_used
);

typedef struct {
    double val;
    double deriv;
} zcc_dual;

zcc_status zcc_dual_add(const zcc_dual *a, const zcc_dual *b, zcc_dual *out);
zcc_status zcc_dual_sub(const zcc_dual *a, const zcc_dual *b, zcc_dual *out);
zcc_status zcc_dual_mul(const zcc_dual *a, const zcc_dual *b, zcc_dual *out);
zcc_status zcc_dual_div(const zcc_dual *a, const zcc_dual *b, zcc_dual *out);
zcc_status zcc_dual_sin(const zcc_dual *a, zcc_dual *out);
zcc_status zcc_dual_cos(const zcc_dual *a, zcc_dual *out);
zcc_status zcc_dual_exp(const zcc_dual *a, zcc_dual *out);
zcc_status zcc_dual_log(const zcc_dual *a, zcc_dual *out);

#endif /* ZCC_LINALG_ODE_AUTODIFF_H */
