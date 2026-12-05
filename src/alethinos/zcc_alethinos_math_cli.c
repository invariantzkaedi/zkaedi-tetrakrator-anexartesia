/* zcc_alethinos_math_cli.c — ZKAEDI ALETHINOS OMEGA (v11.0.0) Native C99 UBSan Driver.
 * Links the authenticated ARISTON OMEGA SDK (47 operations) + ZKAEDI Core Hamiltonian / Yoshida-4.
 * Enforces strict strtod/strtol validation (returns rc=4 on any trailing junk, overflow, or invalid args).
 */

#include <errno.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "zcc_ariston.h"
#include "zcc_math_compat.h"
#include "include/zkaedi_hamiltonian.h"

static int parse_d(const char *s, double *out) {
    char *end = NULL;
    double v;
    if (!s || !s[0] || !out) return 0;
    errno = 0;
    v = strtod(s, &end);
    if (errno == ERANGE || end == s || *end != '\0' || !isfinite(v)) return 0;
    *out = v;
    return 1;
}

static int parse_i(const char *s, int *out) {
    char *end = NULL;
    long v;
    if (!s || !s[0] || !out) return 0;
    errno = 0;
    v = strtol(s, &end, 10);
    if (errno == ERANGE || end == s || *end != '\0' || v < -2147483647L || v > 2147483647L) return 0;
    *out = (int)v;
    return 1;
}

static zcc_status cb_abs_sq(const zcc_c64 *z, const void *ctx, zcc_c64 *out) {
    (void)ctx; out->re = z->re * z->re + z->im * z->im; out->im = 0.0; return ZCC_OK;
}
static zcc_status cb_inv_pole(const zcc_c64 *z, const void *ctx, zcc_c64 *out) {
    const zcc_c64 *p = (const zcc_c64 *)ctx;
    zcc_c64 d, one = {1.0, 0.0};
    zcc_status st = zcc_c_sub(z, p, &d);
    return (st != ZCC_OK) ? st : zcc_c_div(&one, &d, out);
}
static zcc_status cb_mero(const zcc_c64 *z, const void *ctx, zcc_c64 *out) {
    zcc_c64 a = {z->re - 0.1, z->im}, b = {z->re + 0.1, z->im}, c = {z->re, z->im - 0.2}, d = {z->re - 0.05, z->im}, t, num;
    zcc_status st; (void)ctx;
    if ((st = zcc_c_mul(&a, &b, &t)) != ZCC_OK) return st;
    if ((st = zcc_c_mul(&t, &c, &num)) != ZCC_OK) return st;
    return zcc_c_div(&num, &d, out);
}
static zcc_status cb_simple_pole(const zcc_c64 *z, const void *ctx, zcc_c64 *out) {
    zcc_c64 z2, num, den = {z->re - 0.5, z->im}; zcc_status st; (void)ctx;
    if ((st = zcc_c_mul(z, z, &z2)) != ZCC_OK) return st;
    num.re = z2.re + 3.0; num.im = z2.im;
    return zcc_c_div(&num, &den, out);
}
static zcc_status cb_real_sin_exp(double x, const void *ctx, double *y) {
    (void)ctx; *y = exp(-x) * sin(3.0 * x); return ZCC_OK;
}
static zcc_status cb_ode_harm(double t, const double *y, const void *ctx, double *dydt) {
    (void)t; (void)ctx; dydt[0] = y[1]; dydt[1] = -y[0]; return ZCC_OK;
}
static double yosh_pot(double q, void *ctx) { (void)ctx; return 0.5 * q * q; }
static double yosh_grad(double q, void *ctx) { (void)ctx; return q; }

int main(int argc, char **argv) {
    const char *op;
    if (argc < 2) return 4;
    op = argv[1];

    if (strcmp(op, "c_add") == 0 || strcmp(op, "c_sub") == 0 || strcmp(op, "c_mul") == 0 ||
        strcmp(op, "c_div") == 0 || strcmp(op, "c_pow") == 0) {
        zcc_c64 a, b, o; zcc_status st;
        if (argc != 6 || !parse_d(argv[2], &a.re) || !parse_d(argv[3], &a.im) ||
            !parse_d(argv[4], &b.re) || !parse_d(argv[5], &b.im)) return 4;
        if (strcmp(op, "c_add") == 0) st = zcc_c_add(&a, &b, &o);
        else if (strcmp(op, "c_sub") == 0) st = zcc_c_sub(&a, &b, &o);
        else if (strcmp(op, "c_mul") == 0) st = zcc_c_mul(&a, &b, &o);
        else if (strcmp(op, "c_div") == 0) st = zcc_c_div(&a, &b, &o);
        else st = zcc_c_pow(&a, &b, &o);
        if (st != ZCC_OK) return 4;
        printf("%.17g %.17g\n", o.re, o.im);
        return 0;
    }
    if (strcmp(op, "c_conj") == 0 || strcmp(op, "c_exp") == 0 || strcmp(op, "c_sin") == 0 ||
        strcmp(op, "c_cos") == 0 || strcmp(op, "c_log") == 0 || strcmp(op, "c_sqrt") == 0 ||
        strcmp(op, "c_sinh") == 0 || strcmp(op, "c_cosh") == 0 || strcmp(op, "c_tanh") == 0 ||
        strcmp(op, "c_trust_poly") == 0 || strcmp(op, "c_trust_poly_deriv") == 0) {
        zcc_c64 a, o; zcc_status st;
        if (argc != 4 || !parse_d(argv[2], &a.re) || !parse_d(argv[3], &a.im)) return 4;
        if (strcmp(op, "c_conj") == 0) st = zcc_c_conj(&a, &o);
        else if (strcmp(op, "c_exp") == 0) st = zcc_c_exp(&a, &o);
        else if (strcmp(op, "c_sin") == 0) st = zcc_c_sin(&a, &o);
        else if (strcmp(op, "c_cos") == 0) st = zcc_c_cos(&a, &o);
        else if (strcmp(op, "c_log") == 0) st = zcc_c_log(&a, &o);
        else if (strcmp(op, "c_sqrt") == 0) st = zcc_c_sqrt(&a, &o);
        else if (strcmp(op, "c_sinh") == 0) st = zcc_c_sinh(&a, &o);
        else if (strcmp(op, "c_cosh") == 0) st = zcc_c_cosh(&a, &o);
        else if (strcmp(op, "c_tanh") == 0) st = zcc_c_tanh(&a, &o);
        else if (strcmp(op, "c_trust_poly") == 0) st = zcc_c_trust_poly(&a, &o);
        else st = zcc_c_trust_poly_deriv(&a, &o);
        if (st != ZCC_OK) return 4;
        printf("%.17g %.17g\n", o.re, o.im);
        return 0;
    }
    if (strcmp(op, "c_abs") == 0 || strcmp(op, "c_arg") == 0) {
        zcc_c64 a; double r = 0.0; zcc_status st;
        if (argc != 4 || !parse_d(argv[2], &a.re) || !parse_d(argv[3], &a.im)) return 4;
        st = (strcmp(op, "c_abs") == 0) ? zcc_c_abs(&a, &r) : zcc_c_arg(&a, &r);
        if (st != ZCC_OK) return 4;
        printf("%.17g\n", r);
        return 0;
    }
    if (strcmp(op, "cr_abssq_local") == 0) {
        zcc_c64 orig = {0.0, 0.0}; double r = -1.0;
        if (zcc_cauchy_riemann_residual(cb_abs_sq, NULL, &orig, 1e-6, &r) != ZCC_OK) return 4;
        printf("%.17g\n", r);
        return 0;
    }
    if (strcmp(op, "cr_abssq_origin_verdict") == 0) {
        zcc_c64 orig = {0.0, 0.0}; double mx = 0.0; zcc_analyticity_verdict v = ZCC_ANALYTIC_CR_REJECTED;
        if (zcc_cauchy_riemann_neighborhood_probe(cb_abs_sq, NULL, &orig, 0.25, 1e-6, 1e-7, &mx, &v) != ZCC_OK) return 4;
        printf("%d\n", (int)v);
        return 0;
    }
    if (strcmp(op, "contour_circle_pole") == 0) {
        double cx, cy, px, py, r; int steps; zcc_c64 c, p, o;
        if (argc != 8 || !parse_d(argv[2], &cx) || !parse_d(argv[3], &cy) ||
            !parse_d(argv[4], &px) || !parse_d(argv[5], &py) || !parse_d(argv[6], &r) || !parse_i(argv[7], &steps)) return 4;
        c.re = cx; c.im = cy; p.re = px; p.im = py;
        if (zcc_contour_integral_circle(cb_inv_pole, &p, &c, r, steps, 1e12, &o) != ZCC_OK) return 4;
        printf("%.17g %.17g\n", o.re, o.im);
        return 0;
    }
    if (strcmp(op, "contour_adaptive_pole") == 0) {
        zcc_c64 c = {0.0, 0.0}, p = {0.1, 0.0}, o = {0.0, 0.0};
        if (zcc_contour_integral_adaptive(cb_inv_pole, &p, &c, 0.5, 1e-12, 1024, 1e12, &o, NULL, NULL) != ZCC_OK) return 4;
        printf("%.17g %.17g\n", o.re, o.im);
        return 0;
    }
    if (strcmp(op, "winding_grid_unit") == 0) {
        double re[16], im[16]; int r, col, w = 0;
        for (r = 0; r < 4; r++) {
            for (col = 0; col < 4; col++) {
                re[r * 4 + col] = -1.5 + 1.0 * (double)col;
                im[r * 4 + col] = -1.5 + 1.0 * (double)r;
            }
        }
        if (zcc_winding_number_grid(re, im, 4, 1e-9, &w) != ZCC_OK) return 4;
        printf("%d\n", w);
        return 0;
    }
    if (strcmp(op, "winding_contour_mero") == 0) {
        zcc_c64 c = {0.0, 0.0}; int w = 0; double cerr = 0.0;
        if (zcc_winding_number_contour_adaptive(cb_mero, NULL, &c, 0.6, 1e-9, 2048, &w, &cerr) != ZCC_OK) return 4;
        printf("%d\n", w);
        return 0;
    }
    if (strcmp(op, "residue_simple_pole") == 0) {
        zcc_c64 p = {0.5, 0.0}, o = {0.0, 0.0};
        if (zcc_c_residue_simple_pole(cb_simple_pole, NULL, &p, 0.25, 1e-12, &o) != ZCC_OK) return 4;
        printf("%.17g %.17g\n", o.re, o.im);
        return 0;
    }
    if (strcmp(op, "poly_eval_demo") == 0 || strcmp(op, "newton_root_demo") == 0) {
        zcc_c64 cs[4] = {{-6, 0}, {11, 0}, {-6, 0}, {1, 0}}, z0, v, dv, rt; int it = 0;
        if (argc != 4 || !parse_d(argv[2], &z0.re) || !parse_d(argv[3], &z0.im)) return 4;
        if (strcmp(op, "poly_eval_demo") == 0) {
            if (zcc_c_poly_eval_and_deriv(cs, 3, &z0, &v, &dv) != ZCC_OK) return 4;
            printf("%.17g %.17g\n", v.re, v.im);
        } else {
            if (zcc_c_newton_root(cs, 3, &z0, 1e-13, 30, &rt, &it) != ZCC_OK) return 4;
            printf("%.17g %.17g\n", rt.re, rt.im);
        }
        return 0;
    }
    if (strcmp(op, "mandelbrot") == 0) {
        double cr, ci; int mit, it = 0;
        if (argc != 5 || !parse_d(argv[2], &cr) || !parse_d(argv[3], &ci) || !parse_i(argv[4], &mit)) return 4;
        if (zcc_mandelbrot_escape(cr, ci, mit, 2.0, &it) != ZCC_OK) return 4;
        printf("%d\n", it);
        return 0;
    }
    if (strcmp(op, "julia") == 0) {
        double zr, zi, cr, ci; int mit, it = 0;
        if (argc != 7 || !parse_d(argv[2], &zr) || !parse_d(argv[3], &zi) ||
            !parse_d(argv[4], &cr) || !parse_d(argv[5], &ci) || !parse_i(argv[6], &mit)) return 4;
        if (zcc_julia_escape(zr, zi, cr, ci, mit, 2.0, &it) != ZCC_OK) return 4;
        printf("%d\n", it);
        return 0;
    }
    if (strcmp(op, "hyper_real") == 0) {
        double amps[3] = {1.0, 0.6, 0.35}, freqs[3] = {1.2, 2.5, 0.7}, phases[3] = {0.1, -0.4, 0.8};
        double expc[3] = {0.5, 0.25, 0.15}, decs[3] = {0.15, 0.3, 0.05};
        zcc_hyper_params hp = {3, amps, freqs, phases, expc, decs, 0.05, 0.12, 0.08, 0.4, 1.1};
        double t, dh, o = 0.0;
        if (argc != 4 || !parse_d(argv[2], &t) || !parse_d(argv[3], &dh)) return 4;
        if (zcc_hyper_signal_real(&hp, t, dh, &o) != ZCC_OK) return 4;
        printf("%.17g\n", o);
        return 0;
    }
    if (strcmp(op, "hyper_cx") == 0) {
        double amps[3] = {1.0, 0.6, 0.35}, freqs[3] = {1.2, 2.5, 0.7}, phases[3] = {0.1, -0.4, 0.8};
        double expc[3] = {0.5, 0.25, 0.15}, decs[3] = {0.15, 0.3, 0.05};
        zcc_hyper_params hp = {3, amps, freqs, phases, expc, decs, 0.05, 0.12, 0.08, 0.4, 1.1};
        zcc_c64 z, o;
        if (argc != 4 || !parse_d(argv[2], &z.re) || !parse_d(argv[3], &z.im)) return 4;
        if (zcc_hyper_signal_complex(&hp, &z, &o) != ZCC_OK) return 4;
        printf("%.17g %.17g\n", o.re, o.im);
        return 0;
    }
    if (strcmp(op, "golden") == 0) {
        double amps[3] = {1.0, 0.6, 0.35}, phases[3] = {0.1, -0.4, 0.8}, decs[3] = {0.15, 0.3, 0.05};
        double t, o = 0.0;
        if (argc != 3 || !parse_d(argv[2], &t)) return 4;
        if (zcc_golden_harmonic_eval(3, 1.0, amps, phases, decs, t, &o) != ZCC_OK) return 4;
        printf("%.17g\n", o);
        return 0;
    }
    if (strcmp(op, "fft_radix2_8") == 0 || strcmp(op, "spectral_energy_8") == 0 || strcmp(op, "spectral_anomaly_8") == 0) {
        double re[8], im[8] = {0, 0, 0, 0, 0, 0, 0, 0}, val = 0.0; int i;
        if (argc != 10) return 4;
        for (i = 0; i < 8; i++) if (!parse_d(argv[2 + i], &re[i])) return 4;
        if (zcc_fft_radix2(re, im, 8, 0) != ZCC_OK) return 4;
        if (strcmp(op, "fft_radix2_8") == 0) {
            for (i = 0; i < 8; i++) printf("%.17g ", re[i]);
            for (i = 0; i < 8; i++) printf("%.17g%c", im[i], i == 7 ? '\n' : ' ');
        } else if (strcmp(op, "spectral_energy_8") == 0) {
            if (zcc_spectral_energy(re, im, 8, &val) != ZCC_OK) return 4;
            printf("%.17g\n", val);
        } else {
            if (zcc_spectral_anomaly_score(re, im, 8, &val) != ZCC_OK) return 4;
            printf("%.17g\n", val);
        }
        return 0;
    }
    if (strcmp(op, "state_norm_sq") == 0) {
        double pr[4], pi[4] = {0, 0, 0, 0}, ns = 0.0; int i;
        if (argc != 6) return 4;
        for (i = 0; i < 4; i++) if (!parse_d(argv[2 + i], &pr[i])) return 4;
        if (zcc_state_norm_sq(pr, pi, 4, &ns) != ZCC_OK) return 4;
        printf("%.17g\n", ns);
        return 0;
    }
    if (strcmp(op, "schrodinger_step_4") == 0) {
        double pr[4] = {0.5, 0.5, -0.5, 0.5}, pi[4] = {0, 0, 0, 0}, V[4] = {0.0, 0.5, 1.0, 0.25}; int i;
        if (zcc_schrodinger_cayley_step(pr, pi, V, 4, 1.0, 0.05) != ZCC_OK) return 4;
        for (i = 0; i < 4; i++) printf("%.17g ", pr[i]);
        for (i = 0; i < 4; i++) printf("%.17g%c", pi[i], i == 3 ? '\n' : ' ');
        return 0;
    }
    if (strcmp(op, "volterra_dim") == 0) {
        int nt, d = 0;
        if (argc != 3 || !parse_i(argv[2], &nt)) return 4;
        if (zcc_volterra_deg2_dim(nt, &d) != ZCC_OK) return 4;
        printf("%d\n", d);
        return 0;
    }
    if (strcmp(op, "volterra_feat_3") == 0) {
        double taps[3], feat[10]; int i;
        if (argc != 5) return 4;
        for (i = 0; i < 3; i++) if (!parse_d(argv[2 + i], &taps[i])) return 4;
        if (zcc_volterra_deg2_features(taps, 3, feat, 10) != ZCC_OK) return 4;
        for (i = 0; i < 10; i++) printf("%.17g%c", feat[i], i == 9 ? '\n' : ' ');
        return 0;
    }
    if (strcmp(op, "ridge_fit_4x2") == 0) {
        double X[8] = {1.0, 0.0, 1.0, 1.0, 1.0, 2.0, 1.0, 3.0}, y[4] = {2.0, 5.0, 8.0, 11.0}, w[2] = {0, 0};
        if (zcc_ridge_fit(X, y, 4, 2, 0.001, w) != ZCC_OK) return 4;
        printf("%.17g %.17g\n", w[0], w[1]);
        return 0;
    }
    if (strcmp(op, "ridge_pred_2") == 0) {
        double x[2], w[2], p = 0.0;
        if (argc != 6 || !parse_d(argv[2], &x[0]) || !parse_d(argv[3], &x[1]) ||
            !parse_d(argv[4], &w[0]) || !parse_d(argv[5], &w[1])) return 4;
        if (zcc_ridge_predict(x, w, 2, &p) != ZCC_OK) return 4;
        printf("%.17g\n", p);
        return 0;
    }
    if (strcmp(op, "mat_mul_2x2") == 0) {
        double A[4], B[4], C[4]; int i;
        if (argc != 10) return 4;
        for (i = 0; i < 4; i++) if (!parse_d(argv[2 + i], &A[i]) || !parse_d(argv[6 + i], &B[i])) return 4;
        if (zcc_mat_mul(A, B, C, 2, 2, 2) != ZCC_OK) return 4;
        printf("%.17g %.17g %.17g %.17g\n", C[0], C[1], C[2], C[3]);
        return 0;
    }
    if (strcmp(op, "lu_solve_2") == 0) {
        double A[4], b[2], x[2]; int i;
        if (argc != 8) return 4;
        for (i = 0; i < 4; i++) if (!parse_d(argv[2 + i], &A[i])) return 4;
        for (i = 0; i < 2; i++) if (!parse_d(argv[6 + i], &b[i])) return 4;
        if (zcc_lu_solve(A, b, 2, x) != ZCC_OK) return 4;
        printf("%.17g %.17g\n", x[0], x[1]);
        return 0;
    }
    if (strcmp(op, "csr_matvec_3") == 0) {
        int rp[4] = {0, 2, 3, 5}, ci[5] = {0, 2, 1, 0, 2};
        double vals[5] = {2.0, -1.0, 3.0, 1.0, 4.0}, x[3] = {1.0, 2.0, 3.0}, y[3];
        if (zcc_csr_matvec(3, 3, rp, ci, vals, x, y) != ZCC_OK) return 4;
        printf("%.17g %.17g %.17g\n", y[0], y[1], y[2]);
        return 0;
    }
    if (strcmp(op, "quad_sin_exp") == 0) {
        double val = 0.0, err = 0.0;
        if (zcc_quad_adaptive_simpson(cb_real_sin_exp, NULL, 0.0, 2.0, 1e-12, 20, &val, &err) != ZCC_OK) return 4;
        printf("%.17g\n", val);
        return 0;
    }
    if (strcmp(op, "rk4_harmonic_2pi") == 0) {
        double y0[2] = {1.0, 0.0}, y1[2] = {0.0, 0.0};
        if (zcc_rk4_adaptive(cb_ode_harm, NULL, 0.0, 2.0 * ZCC_PI, y0, 2, 1e-10, 5000, y1, NULL) != ZCC_OK) return 4;
        printf("%.17g %.17g\n", y1[0], y1[1]);
        return 0;
    }
    if (strcmp(op, "dual_sin_exp") == 0) {
        double x; zcc_dual dx, ds, de, dm;
        if (argc != 3 || !parse_d(argv[2], &x)) return 4;
        dx.val = x; dx.deriv = 1.0;
        if (zcc_dual_sin(&dx, &ds) != ZCC_OK || zcc_dual_exp(&dx, &de) != ZCC_OK || zcc_dual_mul(&ds, &de, &dm) != ZCC_OK) return 4;
        printf("%.17g %.17g\n", dm.val, dm.deriv);
        return 0;
    }
    if (strcmp(op, "hamiltonian_evolve") == 0) {
        double hb, eta, gam, beta, sig, out_h = 0.0; int steps, tau, i;
        ZkaediHamiltonianParams p; ZkaediHamiltonianState st;
        if (argc != 9 || !parse_d(argv[2], &hb) || !parse_i(argv[3], &steps) || !parse_d(argv[4], &eta) ||
            !parse_d(argv[5], &gam) || !parse_d(argv[6], &beta) || !parse_d(argv[7], &sig) || !parse_i(argv[8], &tau)) return 4;
        p.h_base = hb; p.eta = eta; p.gamma = gam; p.beta = beta; p.sigma = sig; p.tau_steps = (uint32_t)tau; p.seed = 42ULL;
        if (!zkaedi_hamiltonian_init(&st, &p)) return 4;
        out_h = hb;
        for (i = 0; i < steps; i++) {
            if (!zkaedi_hamiltonian_step(&st, &p, &out_h)) return 4;
        }
        printf("%.17g\n", out_h);
        return 0;
    }
    if (strcmp(op, "yoshida4_harmonic") == 0) {
        double q0, p0, dt; int steps; ZkaediYoshidaResult res;
        if (argc != 6 || !parse_d(argv[2], &q0) || !parse_d(argv[3], &p0) || !parse_d(argv[4], &dt) || !parse_i(argv[5], &steps)) return 4;
        if (!zkaedi_yoshida4_evolve(q0, p0, dt, (uint32_t)steps, yosh_pot, yosh_grad, NULL, 1e-7, &res)) return 4;
        printf("%.17g %.17g %.17g\n", res.q, res.p, res.energy_drift);
        return 0;
    }
    return 4;
}
