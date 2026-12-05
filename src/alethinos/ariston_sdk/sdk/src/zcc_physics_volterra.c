/* zcc_physics_volterra.c — ZCC ARISTON OMEGA: Physics & Reservoir Implementation */
#include "zcc_physics_volterra.h"
#include "zcc_math_compat.h"

zcc_status zcc_state_norm_sq(const double *psi_re, const double *psi_im, int n_sites, double *out_norm_sq) {
    int j;
    double s = 0.0;
    if (!psi_re || !psi_im || !out_norm_sq) return ZCC_ERR_NULL_PTR;
    if (n_sites <= 0 || n_sites > 65536) return ZCC_ERR_INVALID_DIM;
    for (j = 0; j < n_sites; j++) {
        if (!ZCC_ALL2_FINITE(psi_re[j], psi_im[j])) return ZCC_ERR_NONFINITE_INPUT;
        s += psi_re[j] * psi_re[j] + psi_im[j] * psi_im[j];
    }
    if (!ZCC_ISFINITE_FAST(s)) return ZCC_ERR_OVERFLOW;
    *out_norm_sq = s;
    return ZCC_OK;
}

zcc_status zcc_schrodinger_cayley_step(double *psi_re, double *psi_im, const double *V, int n_sites, double J, double dt) {
    double A_re[ZCC_SCHROD_MAX_N][ZCC_SCHROD_MAX_N];
    double A_im[ZCC_SCHROD_MAX_N][ZCC_SCHROD_MAX_N];
    double rhs_re[ZCC_SCHROD_MAX_N], rhs_im[ZCC_SCHROD_MAX_N], a;
    int i, j, k, piv;

    if (!psi_re || !psi_im || !V) return ZCC_ERR_NULL_PTR;
    if (psi_re == psi_im) return ZCC_ERR_DOMAIN;
    if (n_sites < 3 || n_sites > ZCC_SCHROD_MAX_N) return ZCC_ERR_INVALID_DIM;
    if (!ZCC_ALL2_FINITE(J, dt)) return ZCC_ERR_NONFINITE_INPUT;
    a = 0.5 * dt;

    for (i = 0; i < n_sites; i++) {
        int prev = (i + n_sites - 1) % n_sites, next = (i + 1) % n_sites;
        double h_re_psi, h_im_psi;
        if (!ZCC_ALL2_FINITE(psi_re[i], psi_im[i]) || !ZCC_ISFINITE_FAST(V[i])) return ZCC_ERR_NONFINITE_INPUT;
        h_re_psi = (V[i] + 2.0 * J) * psi_re[i] - J * (psi_re[prev] + psi_re[next]);
        h_im_psi = (V[i] + 2.0 * J) * psi_im[i] - J * (psi_im[prev] + psi_im[next]);
        rhs_re[i] = psi_re[i] + a * h_im_psi;
        rhs_im[i] = psi_im[i] - a * h_re_psi;
        for (j = 0; j < n_sites; j++) { A_re[i][j] = 0.0; A_im[i][j] = 0.0; }
        A_re[i][i] = 1.0;
        A_im[i][i] = a * (V[i] + 2.0 * J);
        A_im[i][prev] += -a * J;
        A_im[i][next] += -a * J;
    }

    for (k = 0; k < n_sites; k++) {
        double best = A_re[k][k] * A_re[k][k] + A_im[k][k] * A_im[k][k];
        piv = k;
        for (i = k + 1; i < n_sites; i++) {
            double mag2 = A_re[i][k] * A_re[i][k] + A_im[i][k] * A_im[i][k];
            if (mag2 > best) { best = mag2; piv = i; }
        }
        if (best < 1e-30) return ZCC_ERR_SINGULAR_MATRIX;
        if (piv != k) {
            double tr, ti;
            for (j = k; j < n_sites; j++) {
                tr = A_re[k][j]; A_re[k][j] = A_re[piv][j]; A_re[piv][j] = tr;
                ti = A_im[k][j]; A_im[k][j] = A_im[piv][j]; A_im[piv][j] = ti;
            }
            tr = rhs_re[k]; rhs_re[k] = rhs_re[piv]; rhs_re[piv] = tr;
            ti = rhs_im[k]; rhs_im[k] = rhs_im[piv]; rhs_im[piv] = ti;
        }
        {
            double pr = A_re[k][k], pi = A_im[k][k], inv = 1.0 / (pr * pr + pi * pi), nr, ni;
            for (j = k; j < n_sites; j++) {
                nr = (A_re[k][j] * pr + A_im[k][j] * pi) * inv;
                ni = (A_im[k][j] * pr - A_re[k][j] * pi) * inv;
                A_re[k][j] = nr; A_im[k][j] = ni;
            }
            nr = (rhs_re[k] * pr + rhs_im[k] * pi) * inv;
            ni = (rhs_im[k] * pr - rhs_re[k] * pi) * inv;
            rhs_re[k] = nr; rhs_im[k] = ni;
        }
        for (i = 0; i < n_sites; i++) {
            double fr, fi;
            if (i == k) continue;
            fr = A_re[i][k]; fi = A_im[i][k];
            if (fr == 0.0 && fi == 0.0) continue;
            for (j = k; j < n_sites; j++) {
                A_re[i][j] -= fr * A_re[k][j] - fi * A_im[k][j];
                A_im[i][j] -= fr * A_im[k][j] + fi * A_re[k][j];
            }
            rhs_re[i] -= fr * rhs_re[k] - fi * rhs_im[k];
            rhs_im[i] -= fr * rhs_im[k] + fi * rhs_re[k];
        }
    }
    for (i = 0; i < n_sites; i++) { psi_re[i] = rhs_re[i]; psi_im[i] = rhs_im[i]; }
    return ZCC_OK;
}

zcc_status zcc_volterra_deg2_dim(int n_taps, int *out_dim) {
    if (!out_dim) return ZCC_ERR_NULL_PTR;
    if (n_taps <= 0 || n_taps > 10) return ZCC_ERR_INVALID_DIM;
    *out_dim = 1 + n_taps + (n_taps * (n_taps + 1)) / 2;
    return ZCC_OK;
}

zcc_status zcc_volterra_deg2_features(const double *taps, int n_taps, double *out_feat, int out_cap) {
    int i, j, idx = 0, need = 0;
    double local_taps[10];
    zcc_status st;
    if (!taps || !out_feat) return ZCC_ERR_NULL_PTR;
    if ((st = zcc_volterra_deg2_dim(n_taps, &need)) != ZCC_OK) return st;
    if (out_cap < need) return ZCC_ERR_INVALID_DIM;
    for (i = 0; i < n_taps; i++) {
        if (!ZCC_ISFINITE_FAST(taps[i])) return ZCC_ERR_NONFINITE_INPUT;
        local_taps[i] = taps[i];
    }
    out_feat[idx++] = 1.0;
    for (i = 0; i < n_taps; i++) out_feat[idx++] = local_taps[i];
    for (i = 0; i < n_taps; i++) {
        for (j = i; j < n_taps; j++) out_feat[idx++] = local_taps[i] * local_taps[j];
    }
    return ZCC_OK;
}

zcc_status zcc_ridge_fit(const double *X, const double *y, int n_samples, int feat_dim, double lam, double *out_w) {
    double A[ZCC_VOLTERRA_MAX_FEAT][ZCC_VOLTERRA_MAX_FEAT], b[ZCC_VOLTERRA_MAX_FEAT];
    int i, j, s, k, piv;
    if (!X || !y || !out_w) return ZCC_ERR_NULL_PTR;
    if (feat_dim <= 0 || feat_dim > ZCC_VOLTERRA_MAX_FEAT || n_samples <= 0) return ZCC_ERR_INVALID_DIM;
    if (!ZCC_ISFINITE_FAST(lam) || lam < 0.0) return ZCC_ERR_DOMAIN;

    for (i = 0; i < feat_dim; i++) { b[i] = 0.0; for (j = 0; j < feat_dim; j++) A[i][j] = 0.0; }
    for (s = 0; s < n_samples; s++) {
        const double *row = X + s * feat_dim;
        double ys = y[s];
        if (!ZCC_ISFINITE_FAST(ys)) return ZCC_ERR_NONFINITE_INPUT;
        for (i = 0; i < feat_dim; i++) {
            double xi = row[i];
            if (!ZCC_ISFINITE_FAST(xi)) return ZCC_ERR_NONFINITE_INPUT;
            b[i] += xi * ys;
            for (j = 0; j < feat_dim; j++) A[i][j] += xi * row[j];
        }
    }
    if (lam > 0.0) { A[0][0] += 1e-8; for (i = 1; i < feat_dim; i++) A[i][i] += lam; }

    for (k = 0; k < feat_dim; k++) {
        double best = ZCC_FABS_FAST(A[k][k]);
        piv = k;
        for (i = k + 1; i < feat_dim; i++) {
            double v = ZCC_FABS_FAST(A[i][k]);
            if (v > best) { best = v; piv = i; }
        }
        if (best < 1e-16) return ZCC_ERR_SINGULAR_MATRIX;
        if (piv != k) {
            double tmp;
            for (j = k; j < feat_dim; j++) { tmp = A[k][j]; A[k][j] = A[piv][j]; A[piv][j] = tmp; }
            tmp = b[k]; b[k] = b[piv]; b[piv] = tmp;
        }
        {
            double inv = 1.0 / A[k][k];
            for (j = k; j < feat_dim; j++) A[k][j] *= inv;
            b[k] *= inv;
        }
        for (i = 0; i < feat_dim; i++) {
            double f;
            if (i == k) continue;
            f = A[i][k];
            if (f == 0.0) continue;
            for (j = k; j < feat_dim; j++) A[i][j] -= f * A[k][j];
            b[i] -= f * b[k];
        }
    }
    for (i = 0; i < feat_dim; i++) out_w[i] = b[i];
    return ZCC_OK;
}

zcc_status zcc_ridge_predict(const double *x_row, const double *w, int feat_dim, double *out_pred) {
    int i;
    double acc = 0.0;
    if (!x_row || !w || !out_pred) return ZCC_ERR_NULL_PTR;
    if (feat_dim <= 0 || feat_dim > ZCC_VOLTERRA_MAX_FEAT) return ZCC_ERR_INVALID_DIM;
    for (i = 0; i < feat_dim; i++) {
        if (!ZCC_ALL2_FINITE(x_row[i], w[i])) return ZCC_ERR_NONFINITE_INPUT;
        acc += x_row[i] * w[i];
    }
    if (!ZCC_ISFINITE_FAST(acc)) return ZCC_ERR_OVERFLOW;
    *out_pred = acc;
    return ZCC_OK;
}
