/* zcc_linalg_ode_autodiff.c — ZCC ARISTON OMEGA: Linalg, Quadrature, ODE & Dual Autodiff */
#include "zcc_linalg_ode_autodiff.h"
#include "zcc_math_compat.h"

zcc_status zcc_mat_mul(const double *A, const double *B, double *C, int m, int k, int n) {
    int i, j, p;
    if (!A || !B || !C) return ZCC_ERR_NULL_PTR;
    if (C == A || C == B) return ZCC_ERR_DOMAIN;
    if (m <= 0 || k <= 0 || n <= 0 || m > 256 || k > 256 || n > 256) return ZCC_ERR_INVALID_DIM;
    for (i = 0; i < m * k; i++) { if (!ZCC_ISFINITE_FAST(A[i])) return ZCC_ERR_NONFINITE_INPUT; }
    for (i = 0; i < k * n; i++) { if (!ZCC_ISFINITE_FAST(B[i])) return ZCC_ERR_NONFINITE_INPUT; }
    for (i = 0; i < m; i++) {
        for (j = 0; j < n; j++) {
            double acc = 0.0;
            for (p = 0; p < k; p++) acc += A[i * k + p] * B[p * n + j];
            if (!ZCC_ISFINITE_FAST(acc)) return ZCC_ERR_OVERFLOW;
            C[i * n + j] = acc;
        }
    }
    return ZCC_OK;
}

zcc_status zcc_lu_solve(const double *A, const double *b, int n, double *out_x) {
    double M[ZCC_LU_MAX_N][ZCC_LU_MAX_N], rhs[ZCC_LU_MAX_N];
    int i, j, k, piv;
    if (!A || !b || !out_x) return ZCC_ERR_NULL_PTR;
    if (n <= 0 || n > ZCC_LU_MAX_N) return ZCC_ERR_INVALID_DIM;
    for (i = 0; i < n; i++) {
        if (!ZCC_ISFINITE_FAST(b[i])) return ZCC_ERR_NONFINITE_INPUT;
        rhs[i] = b[i];
        for (j = 0; j < n; j++) {
            double v = A[i * n + j];
            if (!ZCC_ISFINITE_FAST(v)) return ZCC_ERR_NONFINITE_INPUT;
            M[i][j] = v;
        }
    }
    for (k = 0; k < n; k++) {
        double best = ZCC_FABS_FAST(M[k][k]);
        piv = k;
        for (i = k + 1; i < n; i++) {
            double v = ZCC_FABS_FAST(M[i][k]);
            if (v > best) { best = v; piv = i; }
        }
        if (best < 1e-14) return ZCC_ERR_SINGULAR_MATRIX;
        if (piv != k) {
            double tmp;
            for (j = k; j < n; j++) { tmp = M[k][j]; M[k][j] = M[piv][j]; M[piv][j] = tmp; }
            tmp = rhs[k]; rhs[k] = rhs[piv]; rhs[piv] = tmp;
        }
        for (i = k + 1; i < n; i++) {
            double f = M[i][k] / M[k][k];
            M[i][k] = 0.0;
            for (j = k + 1; j < n; j++) M[i][j] -= f * M[k][j];
            rhs[i] -= f * rhs[k];
        }
    }
    for (i = n - 1; i >= 0; i--) {
        double s = rhs[i];
        for (j = i + 1; j < n; j++) s -= M[i][j] * out_x[j];
        out_x[i] = s / M[i][i];
        if (!ZCC_ISFINITE_FAST(out_x[i])) return ZCC_ERR_OVERFLOW;
    }
    return ZCC_OK;
}

zcc_status zcc_csr_matvec(
    int n_rows, int n_cols, const int *row_ptr, const int *col_idx, const double *vals,
    const double *x, double *out_y
) {
    int r, idx;
    if (!row_ptr || !col_idx || !vals || !x || !out_y) return ZCC_ERR_NULL_PTR;
    if (out_y == x) return ZCC_ERR_DOMAIN;
    if (n_rows <= 0 || n_cols <= 0 || n_rows > 65536 || n_cols > 65536) return ZCC_ERR_INVALID_DIM;
    for (r = 0; r < n_cols; r++) { if (!ZCC_ISFINITE_FAST(x[r])) return ZCC_ERR_NONFINITE_INPUT; }
    for (r = 0; r < n_rows; r++) {
        int start = row_ptr[r], end = row_ptr[r + 1];
        double sum = 0.0;
        if (start < 0 || end < start) return ZCC_ERR_INVALID_DIM;
        for (idx = start; idx < end; idx++) {
            int c = col_idx[idx];
            if (c < 0 || c >= n_cols) return ZCC_ERR_INVALID_DIM;
            if (!ZCC_ISFINITE_FAST(vals[idx])) return ZCC_ERR_NONFINITE_INPUT;
            sum += vals[idx] * x[c];
        }
        if (!ZCC_ISFINITE_FAST(sum)) return ZCC_ERR_OVERFLOW;
        out_y[r] = sum;
    }
    return ZCC_OK;
}

typedef struct {
    double a, b, fa, fm, fb, whole, tol;
    int depth;
} zcc_simp_frame;

zcc_status zcc_quad_adaptive_simpson(
    zcc_real_fn fn, const void *ctx, double a, double b,
    double tol, int max_depth, double *out_integral, double *out_err_est
) {
    zcc_simp_frame stack[128];
    int sp = 0;
    double fa, fm, fb, m, total = 0.0, err_acc = 0.0;
    zcc_status st;
    if (!fn || !out_integral) return ZCC_ERR_NULL_PTR;
    if (!ZCC_ALL2_FINITE(a, b) || !ZCC_ISFINITE_FAST(tol)) return ZCC_ERR_NONFINITE_INPUT;
    if (tol <= 0.0 || max_depth < 1 || max_depth > 24) return ZCC_ERR_INVALID_DIM;
    if (a == b) { *out_integral = 0.0; if (out_err_est) *out_err_est = 0.0; return ZCC_OK; }

    m = 0.5 * (a + b);
    if ((st = fn(a, ctx, &fa)) != ZCC_OK) return st;
    if ((st = fn(m, ctx, &fm)) != ZCC_OK) return st;
    if ((st = fn(b, ctx, &fb)) != ZCC_OK) return st;

    stack[sp].a = a; stack[sp].b = b;
    stack[sp].fa = fa; stack[sp].fm = fm; stack[sp].fb = fb;
    stack[sp].whole = ((b - a) / 6.0) * (fa + 4.0 * fm + fb);
    stack[sp].tol = tol; stack[sp].depth = max_depth;
    sp++;

    while (sp > 0) {
        zcc_simp_frame fr = stack[--sp];
        double mid = 0.5 * (fr.a + fr.b);
        double lm = 0.5 * (fr.a + mid), rm = 0.5 * (mid + fr.b);
        double flm, frm, left, right, delta;
        if ((st = fn(lm, ctx, &flm)) != ZCC_OK) return st;
        if ((st = fn(rm, ctx, &frm)) != ZCC_OK) return st;
        left = ((mid - fr.a) / 6.0) * (fr.fa + 4.0 * flm + fr.fm);
        right = ((fr.b - mid) / 6.0) * (fr.fm + 4.0 * frm + fr.fb);
        delta = left + right - fr.whole;
        if (ZCC_FABS_FAST(delta) <= 15.0 * fr.tol || fr.depth <= 0) {
            if (fr.depth <= 0 && ZCC_FABS_FAST(delta) > 15.0 * fr.tol) return ZCC_ERR_NOT_CONVERGED;
            total += left + right + delta / 15.0;
            err_acc += ZCC_FABS_FAST(delta) / 15.0;
        } else {
            if (sp + 2 > 128) return ZCC_ERR_NOT_CONVERGED;
            stack[sp].a = mid; stack[sp].b = fr.b; stack[sp].fa = fr.fm; stack[sp].fm = frm; stack[sp].fb = fr.fb;
            stack[sp].whole = right; stack[sp].tol = 0.5 * fr.tol; stack[sp].depth = fr.depth - 1; sp++;
            stack[sp].a = fr.a; stack[sp].b = mid; stack[sp].fa = fr.fa; stack[sp].fm = flm; stack[sp].fb = fr.fm;
            stack[sp].whole = left; stack[sp].tol = 0.5 * fr.tol; stack[sp].depth = fr.depth - 1; sp++;
        }
    }
    *out_integral = total;
    if (out_err_est) *out_err_est = err_acc;
    return ZCC_OK;
}

zcc_status zcc_rk4_step(
    zcc_ode_rhs_fn rhs, const void *ctx, double t, double dt,
    const double *y_in, int dim, double *y_out
) {
    double y0[ZCC_ODE_MAX_DIM], k1[ZCC_ODE_MAX_DIM], k2[ZCC_ODE_MAX_DIM], k3[ZCC_ODE_MAX_DIM], k4[ZCC_ODE_MAX_DIM], tmp[ZCC_ODE_MAX_DIM];
    int i;
    zcc_status st;
    if (!rhs || !y_in || !y_out) return ZCC_ERR_NULL_PTR;
    if (dim <= 0 || dim > ZCC_ODE_MAX_DIM) return ZCC_ERR_INVALID_DIM;
    if (!ZCC_ALL2_FINITE(t, dt)) return ZCC_ERR_NONFINITE_INPUT;
    for (i = 0; i < dim; i++) { if (!ZCC_ISFINITE_FAST(y_in[i])) return ZCC_ERR_NONFINITE_INPUT; y0[i] = y_in[i]; }
    if ((st = rhs(t, y0, ctx, k1)) != ZCC_OK) return st;
    for (i = 0; i < dim; i++) tmp[i] = y0[i] + 0.5 * dt * k1[i];
    if ((st = rhs(t + 0.5 * dt, tmp, ctx, k2)) != ZCC_OK) return st;
    for (i = 0; i < dim; i++) tmp[i] = y0[i] + 0.5 * dt * k2[i];
    if ((st = rhs(t + 0.5 * dt, tmp, ctx, k3)) != ZCC_OK) return st;
    for (i = 0; i < dim; i++) tmp[i] = y0[i] + dt * k3[i];
    if ((st = rhs(t + dt, tmp, ctx, k4)) != ZCC_OK) return st;
    for (i = 0; i < dim; i++) {
        double next_v = y0[i] + (dt / 6.0) * (k1[i] + 2.0 * k2[i] + 2.0 * k3[i] + k4[i]);
        if (!ZCC_ISFINITE_FAST(next_v)) return ZCC_ERR_OVERFLOW;
        y_out[i] = next_v;
    }
    return ZCC_OK;
}

zcc_status zcc_rk4_adaptive(
    zcc_ode_rhs_fn rhs, const void *ctx, double t0, double t1,
    const double *y0, int dim, double tol, int max_steps,
    double *y_out, int *out_steps_used
) {
    double y[ZCC_ODE_MAX_DIM], y_full[ZCC_ODE_MAX_DIM], y_half[ZCC_ODE_MAX_DIM];
    double t = t0, dt;
    int i, steps = 0;
    zcc_status st;
    if (!rhs || !y0 || !y_out) return ZCC_ERR_NULL_PTR;
    if (dim <= 0 || dim > ZCC_ODE_MAX_DIM || max_steps < 1) return ZCC_ERR_INVALID_DIM;
    if (tol <= 0.0 || t1 <= t0 || !ZCC_ALL2_FINITE(t0, t1) || !ZCC_ISFINITE_FAST(tol)) return ZCC_ERR_DOMAIN;
    for (i = 0; i < dim; i++) y[i] = y0[i];
    dt = (t1 - t0) * 0.05;
    if (dt > 0.1) dt = 0.1;

    while (t < t1 && steps < max_steps) {
        double max_err = 0.0;
        if (t + dt > t1) dt = t1 - t;
        if ((st = zcc_rk4_step(rhs, ctx, t, dt, y, dim, y_full)) != ZCC_OK) return st;
        if ((st = zcc_rk4_step(rhs, ctx, t, 0.5 * dt, y, dim, y_half)) != ZCC_OK) return st;
        if ((st = zcc_rk4_step(rhs, ctx, t + 0.5 * dt, 0.5 * dt, y_half, dim, y_half)) != ZCC_OK) return st;
        for (i = 0; i < dim; i++) {
            double e = ZCC_FABS_FAST(y_half[i] - y_full[i]) / 15.0;
            if (e > max_err) max_err = e;
        }
        if (max_err <= tol || dt <= 1e-12) {
            for (i = 0; i < dim; i++) y[i] = y_half[i] + (y_half[i] - y_full[i]) / 15.0;
            t += dt; steps++;
            if (max_err > 0.0) {
                double ratio = tol / max_err;
                if (ratio > 1.0) dt *= (ratio > 16.0 ? 2.0 : 1.25);
            } else {
                dt *= 2.0;
            }
        } else {
            dt *= 0.5;
        }
    }
    if (t < t1 - 1e-12) return ZCC_ERR_NOT_CONVERGED;
    for (i = 0; i < dim; i++) y_out[i] = y[i];
    if (out_steps_used) *out_steps_used = steps;
    return ZCC_OK;
}

zcc_status zcc_dual_add(const zcc_dual *a, const zcc_dual *b, zcc_dual *out) {
    double av, ad, bv, bd;
    if (!a || !b || !out) return ZCC_ERR_NULL_PTR;
    av = a->val; ad = a->deriv; bv = b->val; bd = b->deriv;
    if (!ZCC_ALL4_FINITE(av, ad, bv, bd)) return ZCC_ERR_NONFINITE_INPUT;
    out->val = av + bv; out->deriv = ad + bd;
    return ZCC_OK;
}

zcc_status zcc_dual_sub(const zcc_dual *a, const zcc_dual *b, zcc_dual *out) {
    double av, ad, bv, bd;
    if (!a || !b || !out) return ZCC_ERR_NULL_PTR;
    av = a->val; ad = a->deriv; bv = b->val; bd = b->deriv;
    if (!ZCC_ALL4_FINITE(av, ad, bv, bd)) return ZCC_ERR_NONFINITE_INPUT;
    out->val = av - bv; out->deriv = ad - bd;
    return ZCC_OK;
}

zcc_status zcc_dual_mul(const zcc_dual *a, const zcc_dual *b, zcc_dual *out) {
    double av, ad, bv, bd;
    if (!a || !b || !out) return ZCC_ERR_NULL_PTR;
    av = a->val; ad = a->deriv; bv = b->val; bd = b->deriv;
    if (!ZCC_ALL4_FINITE(av, ad, bv, bd)) return ZCC_ERR_NONFINITE_INPUT;
    out->val = av * bv; out->deriv = ad * bv + av * bd;
    return ZCC_OK;
}

zcc_status zcc_dual_div(const zcc_dual *a, const zcc_dual *b, zcc_dual *out) {
    double av, ad, bv, bd;
    if (!a || !b || !out) return ZCC_ERR_NULL_PTR;
    av = a->val; ad = a->deriv; bv = b->val; bd = b->deriv;
    if (!ZCC_ALL4_FINITE(av, ad, bv, bd)) return ZCC_ERR_NONFINITE_INPUT;
    if (bv == 0.0) return ZCC_ERR_DIV_BY_ZERO;
    out->val = av / bv; out->deriv = (ad * bv - av * bd) / (bv * bv);
    return ZCC_OK;
}

zcc_status zcc_dual_sin(const zcc_dual *a, zcc_dual *out) {
    double v, d;
    if (!a || !out) return ZCC_ERR_NULL_PTR;
    v = a->val; d = a->deriv;
    if (!ZCC_ALL2_FINITE(v, d)) return ZCC_ERR_NONFINITE_INPUT;
    out->val = zcc_sin(v); out->deriv = zcc_cos(v) * d;
    return ZCC_OK;
}

zcc_status zcc_dual_cos(const zcc_dual *a, zcc_dual *out) {
    double v, d;
    if (!a || !out) return ZCC_ERR_NULL_PTR;
    v = a->val; d = a->deriv;
    if (!ZCC_ALL2_FINITE(v, d)) return ZCC_ERR_NONFINITE_INPUT;
    out->val = zcc_cos(v); out->deriv = -zcc_sin(v) * d;
    return ZCC_OK;
}

zcc_status zcc_dual_exp(const zcc_dual *a, zcc_dual *out) {
    double v, d, ev;
    if (!a || !out) return ZCC_ERR_NULL_PTR;
    v = a->val; d = a->deriv;
    if (!ZCC_ALL2_FINITE(v, d)) return ZCC_ERR_NONFINITE_INPUT;
    if (v > 709.782712893384) return ZCC_ERR_OVERFLOW;
    ev = zcc_exp(v);
    out->val = ev; out->deriv = ev * d;
    return ZCC_OK;
}

zcc_status zcc_dual_log(const zcc_dual *a, zcc_dual *out) {
    double v, d;
    if (!a || !out) return ZCC_ERR_NULL_PTR;
    v = a->val; d = a->deriv;
    if (!ZCC_ALL2_FINITE(v, d)) return ZCC_ERR_NONFINITE_INPUT;
    if (v <= 0.0) return ZCC_ERR_DOMAIN;
    out->val = zcc_log(v); out->deriv = d / v;
    return ZCC_OK;
}
