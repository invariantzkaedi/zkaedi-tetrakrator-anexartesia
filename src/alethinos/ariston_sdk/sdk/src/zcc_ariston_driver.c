/* zcc_ariston_driver.c — Full Native Qualification, Stress, Convergence, Benchmark & 7-App Driver
 * Pure C99 (GCC, Clang, ZCC x86_64 compatible).
 */
#include <stdio.h>
#include <time.h>
#include "zcc_ariston.h"
#include "zcc_math_compat.h"

static volatile double g_sink = 0.0;

static zcc_status fn_abs_sq(const zcc_c64 *z, const void *ctx, zcc_c64 *out) {
    (void)ctx; out->re = z->re*z->re + z->im*z->im; out->im = 0.0; return ZCC_OK;
}
static zcc_status fn_trust(const zcc_c64 *z, const void *ctx, zcc_c64 *out) {
    (void)ctx; return zcc_c_trust_poly(z, out);
}
static zcc_status fn_hyper_cx(const zcc_c64 *z, const void *ctx, zcc_c64 *out) {
    return zcc_hyper_signal_complex((const zcc_hyper_params *)ctx, z, out);
}
static zcc_status fn_inv_pole(const zcc_c64 *z, const void *ctx, zcc_c64 *out) {
    const zcc_c64 *p = (const zcc_c64 *)ctx;
    zcc_c64 diff, one = {1.0, 0.0};
    zcc_status st = zcc_c_sub(z, p, &diff);
    return (st != ZCC_OK) ? st : zcc_c_div(&one, &diff, out);
}
static zcc_status fn_mero_3z_1p(const zcc_c64 *z, const void *ctx, zcc_c64 *out) {
    zcc_c64 a={z->re-0.1,z->im}, b={z->re+0.1,z->im}, c={z->re,z->im-0.2}, d={z->re-0.05,z->im}, num, tmp;
    zcc_status st; (void)ctx;
    if ((st = zcc_c_mul(&a, &b, &tmp)) != ZCC_OK) return st;
    if ((st = zcc_c_mul(&tmp, &c, &num)) != ZCC_OK) return st;
    return zcc_c_div(&num, &d, out);
}
static zcc_status fn_simple_pole_res(const zcc_c64 *z, const void *ctx, zcc_c64 *out) {
    zcc_c64 z2, num, den={z->re-0.5, z->im}; zcc_status st; (void)ctx;
    if ((st = zcc_c_mul(z, z, &z2)) != ZCC_OK) return st;
    num.re = z2.re + 3.0; num.im = z2.im;
    return zcc_c_div(&num, &den, out);
}
static zcc_status real_sin_exp(double x, const void *ctx, double *out_y) {
    (void)ctx; *out_y = zcc_exp(-x) * zcc_sin(3.0 * x); return ZCC_OK;
}
static zcc_status ode_harmonic(double t, const double *y, const void *ctx, double *dydt) {
    (void)t; (void)ctx; dydt[0] = y[1]; dydt[1] = -y[0]; return ZCC_OK;
}
static zcc_status ode_stiff(double t, const double *y, const void *ctx, double *dydt) {
    (void)ctx; dydt[0] = -50.0 * (y[0] - zcc_cos(t)); return ZCC_OK;
}
static zcc_status ode_lotka_volterra(double t, const double *y, const void *ctx, double *dydt) {
    (void)t; (void)ctx;
    /* alpha=1.5, beta=1.0, delta=1.0, gamma=3.0 */
    dydt[0] = 1.5 * y[0] - 1.0 * y[0] * y[1];
    dydt[1] = 1.0 * y[0] * y[1] - 3.0 * y[1];
    return ZCC_OK;
}

static void sort_doubles(double *arr, int n) {
    int i, j;
    for (i = 0; i < n; i++) {
        for (j = i + 1; j < n; j++) {
            if (arr[j] < arr[i]) { double t = arr[i]; arr[i] = arr[j]; arr[j] = t; }
        }
    }
}

int main(void) {
    zcc_c64 a = {1.25, -0.75}, b = {-0.6, 2.1};
    zcc_c64 r_add, r_sub, r_mul, r_div, r_conj, r_exp, r_sin, r_cos, r_log;
    zcc_c64 r_trust, r_trust_d, r_sqrt, r_pow, r_sinh, r_cosh, r_tanh;
    double r_abs = 0.0, r_arg = 0.0;

    /* P0 extremes */
    zcc_c64 big={1e200,1e200}, tiny={1e-200,1e-200}, subn={1e-315,1e-315}, huge={1.5e308,1.5e308}, zero={0.0,0.0};
    zcc_c64 div_big, div_tiny, div_subn, div_zero, log_huge, log_subn;
    double abs_big=0, abs_tiny=0, abs_subn=0;
    zcc_status st_div_big, st_div_tiny, st_div_subn, st_div_zero, st_abs_big, st_abs_tiny, st_abs_subn, st_log_huge, st_log_subn;
    zcc_c64 z_neg_x_pos0={-2.0, 0.0}, z_neg_x_neg0={-2.0, zcc_make_neg_zero()}, r_log_p0, r_log_n0;
    zcc_c64 nan_in={zcc_make_nan(), 1.0}, inf_in={zcc_make_pos_inf(), 1.0}, nan_out;
    zcc_status st_nan_div, st_inf_exp;

    /* 16-op Aliasing ledger */
    zcc_c64 al_sep[16], al_in[16];

    /* C-R, Contour, Winding */
    zcc_c64 orig={0,0}, pole={0.5,0.25}, ext_c={4.0,4.0}, c_pole, c_ext, c_res, c_zero={0,0};
    double cr_abssq_local=0, cr_abssq_nbhd=0, cr_trust_nbhd=0, cr_hyper_nbhd=0, c_err=0, w_cerr=0;
    zcc_analyticity_verdict v_abssq=0, v_trust=0, v_hyper=0;
    int c_steps=0, w_mero=0, w_grid_ok=0, w_grid_sing=0, w_grid_coarse=0;
    zcc_status st_c_sing, st_w_sing, st_w_coarse;

    /* Dynamics */
    double amps[3]={1.0,0.6,0.35}, freqs[3]={1.2,2.5,0.7}, phases[3]={0.1,-0.4,0.8}, expc[3]={0.5,0.25,0.15}, decs[3]={0.15,0.3,0.05};
    zcc_hyper_params hp = {3, amps, freqs, phases, expc, decs, 0.05, 0.12, 0.08, 0.4, 1.1};
    double h_real=0, golden=0;
    zcc_c64 h_cx;

    /* Spectral */
    double fft_re[1024], fft_im[1024], fft_o_re[1024], fft_o_im[1024], dummy6[6];
    double e_time16=0, spec_anom16=0, fft_rt16=0;
    zcc_status st_fft_np2;

    /* Physics & Volterra */
    double psi_r[16], psi_i[16], V[16], norm0=0, norm1=0;
    double u_seq[120], X_volt[80*28], y_volt[80], w_volt[28], taps[6], feat_row[28];
    double sse_v=0, ym_v=0, yv_v=0, r2_volt=0;
    int v_dim=0;
    double X_sing[4]={1,1,1,1}, y_sing[2]={1,2}, w_sing[2];
    zcc_status st_ridge_sing;

    /* P2 */
    zcc_c64 pcoeffs[4]={{-6,0},{11,0},{-6,0},{1,0}}, pval, pderiv, nroot_init={2.7,0.3}, nroot;
    int nroot_it=0;
    double A2[4]={1,2,3,4}, B2[4]={5,6,7,8}, C2[4];
    double lu_A[9]={2,1,-1, -3,-1,2, -2,1,2}, lu_b[3]={8,-11,-3}, lu_x[3];
    double lu_sing[4]={1,2,2,4}, lu_sb[2]={3,6}, lu_sx[2];
    zcc_status st_lu_sing;
    int csr_rp[4]={0,2,4,5}, csr_ci[5]={0,2,1,2,0};
    double csr_v[5]={2,-1,3,4,5}, csr_x[3]={1,2,3}, csr_y[3];
    double quad_val=0, quad_err=0, ode_y0[2]={1,0}, ode_y1[2];
    int ode_steps=0;
    zcc_dual dx={1.2,1.0}, d_sin, d_exp, d_mul;
    int mandel_in=0, mandel_out=0, julia_it=0;

    /* Stress suite arrays */
    double gre[1024], gim[1024];
    int i, j, ix, iy;

    /* Core 47 evaluations */
    zcc_c_add(&a,&b,&r_add); zcc_c_sub(&a,&b,&r_sub); zcc_c_mul(&a,&b,&r_mul); zcc_c_div(&a,&b,&r_div);
    zcc_c_conj(&a,&r_conj); zcc_c_abs(&a,&r_abs); zcc_c_arg(&a,&r_arg);
    zcc_c_exp(&a,&r_exp); zcc_c_sin(&a,&r_sin); zcc_c_cos(&a,&r_cos); zcc_c_log(&a,&r_log);
    zcc_c_trust_poly(&a,&r_trust); zcc_c_trust_poly_deriv(&a,&r_trust_d);
    zcc_c_sqrt(&a,&r_sqrt); zcc_c_pow(&a,&b,&r_pow);
    zcc_c_sinh(&a,&r_sinh); zcc_c_cosh(&a,&r_cosh); zcc_c_tanh(&a,&r_tanh);

    zcc_c_log(&z_neg_x_pos0,&r_log_p0); zcc_c_log(&z_neg_x_neg0,&r_log_n0);
    st_div_big = zcc_c_div(&big,&big,&div_big);
    st_div_tiny = zcc_c_div(&tiny,&tiny,&div_tiny);
    st_div_subn = zcc_c_div(&subn,&subn,&div_subn);
    st_div_zero = zcc_c_div(&a,&zero,&div_zero);
    st_abs_big = zcc_c_abs(&big,&abs_big);
    st_abs_tiny = zcc_c_abs(&tiny,&abs_tiny);
    st_abs_subn = zcc_c_abs(&subn,&abs_subn);
    st_nan_div = zcc_c_div(&nan_in,&b,&nan_out);
    st_inf_exp = zcc_c_exp(&inf_in,&nan_out);
    st_log_huge = zcc_c_log(&huge,&log_huge);
    st_log_subn = zcc_c_log(&subn,&log_subn);

    /* 16-op Aliasing Ledger: separate vs in-place out == a */
    zcc_c_add(&a,&b,&al_sep[0]); zcc_c_sub(&a,&b,&al_sep[1]); zcc_c_mul(&a,&b,&al_sep[2]); zcc_c_div(&a,&b,&al_sep[3]);
    zcc_c_conj(&a,&al_sep[4]); zcc_c_exp(&a,&al_sep[5]); zcc_c_sin(&a,&al_sep[6]); zcc_c_cos(&a,&al_sep[7]);
    zcc_c_log(&a,&al_sep[8]); zcc_c_sqrt(&a,&al_sep[9]); zcc_c_pow(&a,&b,&al_sep[10]); zcc_c_sinh(&a,&al_sep[11]);
    zcc_c_cosh(&a,&al_sep[12]); zcc_c_tanh(&a,&al_sep[13]); zcc_c_trust_poly(&a,&al_sep[14]); zcc_c_trust_poly_deriv(&a,&al_sep[15]);
    for (i = 0; i < 16; i++) al_in[i] = a;
    zcc_c_add(&al_in[0],&b,&al_in[0]); zcc_c_sub(&al_in[1],&b,&al_in[1]); zcc_c_mul(&al_in[2],&b,&al_in[2]); zcc_c_div(&al_in[3],&b,&al_in[3]);
    zcc_c_conj(&al_in[4],&al_in[4]); zcc_c_exp(&al_in[5],&al_in[5]); zcc_c_sin(&al_in[6],&al_in[6]); zcc_c_cos(&al_in[7],&al_in[7]);
    zcc_c_log(&al_in[8],&al_in[8]); zcc_c_sqrt(&al_in[9],&al_in[9]); zcc_c_pow(&al_in[10],&b,&al_in[10]); zcc_c_sinh(&al_in[11],&al_in[11]);
    zcc_c_cosh(&al_in[12],&al_in[12]); zcc_c_tanh(&al_in[13],&al_in[13]); zcc_c_trust_poly(&al_in[14],&al_in[14]); zcc_c_trust_poly_deriv(&al_in[15],&al_in[15]);

    /* C-R, Contour, Winding */
    zcc_cauchy_riemann_residual(fn_abs_sq, NULL, &orig, 1e-6, &cr_abssq_local);
    zcc_cauchy_riemann_neighborhood_probe(fn_abs_sq, NULL, &orig, 0.25, 1e-6, 1e-7, &cr_abssq_nbhd, &v_abssq);
    zcc_cauchy_riemann_neighborhood_probe(fn_trust, NULL, &a, 0.25, 1e-6, 1e-7, &cr_trust_nbhd, &v_trust);
    zcc_cauchy_riemann_neighborhood_probe(fn_hyper_cx, &hp, &a, 0.25, 1e-6, 1e-7, &cr_hyper_nbhd, &v_hyper);
    zcc_contour_integral_adaptive(fn_inv_pole, &pole, &pole, 0.5, 1e-12, 1024, 1e12, &c_pole, &c_err, &c_steps);
    zcc_contour_integral_adaptive(fn_inv_pole, &pole, &ext_c, 0.5, 1e-12, 1024, 1e12, &c_ext, &c_err, &c_steps);
    st_c_sing = zcc_contour_integral_circle(fn_inv_pole, &pole, &(zcc_c64){0.0,0.25}, 0.5, 16, 1e12, &c_res);
    zcc_c_residue_simple_pole(fn_simple_pole_res, NULL, &(zcc_c64){0.5,0.0}, 0.25, 1e-12, &c_res);
    zcc_winding_number_contour_adaptive(fn_mero_3z_1p, NULL, &c_zero, 0.6, 1e-9, 2048, &w_mero, &w_cerr);

    for (iy = 0; iy < 32; iy++) {
        double y = -1.5 + 3.0 * (double)iy / 31.0;
        for (ix = 0; ix < 32; ix++) {
            double x = -1.5 + 3.0 * (double)ix / 31.0;
            double ar = x - 0.4, ai = y - 0.3, br = x + 0.4, bi = y + 0.3;
            gre[iy*32+ix] = ar*br - ai*bi; gim[iy*32+ix] = ar*bi + ai*br;
        }
    }
    zcc_winding_number_grid(gre, gim, 32, 1e-9, &w_grid_ok);
    gre[10] = 0.0; gim[10] = 0.0;
    st_w_sing = zcc_winding_number_grid(gre, gim, 32, 1e-9, &w_grid_sing);
    for (iy = 0; iy < 4; iy++) {
        double y = -1.0 + 2.0 * (double)iy / 3.0;
        for (ix = 0; ix < 4; ix++) {
            double x = -1.0 + 2.0 * (double)ix / 3.0;
            zcc_c64 zz={x,y}, zp; zcc_c_pow(&zz, &(zcc_c64){5.0,0.0}, &zp);
            gre[iy*4+ix] = zp.re; gim[iy*4+ix] = zp.im;
        }
    }
    st_w_coarse = zcc_winding_number_grid(gre, gim, 4, 1e-9, &w_grid_coarse);

    /* Dynamics */
    zcc_hyper_signal_real(&hp, 1.37, 0.82, &h_real);
    zcc_hyper_signal_complex(&hp, &a, &h_cx);
    zcc_golden_harmonic_eval(3, 1.0, amps, phases, decs, 0.75, &golden);

    /* Spectral 16-pt */
    for (j = 0; j < 16; j++) {
        fft_re[j] = zcc_sin(ZCC_TWO_PI * 2.0 * (double)j / 16.0) + 0.3 * zcc_cos(ZCC_TWO_PI * 5.0 * (double)j / 16.0);
        fft_im[j] = 0.2 * zcc_sin((double)j * 0.5);
        fft_o_re[j] = fft_re[j]; fft_o_im[j] = fft_im[j];
    }
    zcc_spectral_energy(fft_re, fft_im, 16, &e_time16);
    zcc_fft_radix2(fft_re, fft_im, 16, 0);
    zcc_spectral_anomaly_score(fft_re, fft_im, 16, &spec_anom16);
    zcc_fft_radix2(fft_re, fft_im, 16, 1);
    for (j = 0; j < 16; j++) {
        double d = ZCC_FABS_FAST(fft_re[j]-fft_o_re[j]) + ZCC_FABS_FAST(fft_im[j]-fft_o_im[j]);
        if (d > fft_rt16) fft_rt16 = d;
    }
    st_fft_np2 = zcc_fft_radix2(dummy6, dummy6+1, 6, 0);

    /* Physics & Volterra */
    for (j = 0; j < 16; j++) {
        double dx_p = (double)j - 8.0;
        psi_r[j] = zcc_exp(-0.2 * dx_p * dx_p); psi_i[j] = 0.0;
        V[j] = 0.5 * zcc_sin(ZCC_TWO_PI * (double)j / 16.0);
    }
    zcc_state_norm_sq(psi_r, psi_i, 16, &norm0);
    for (j = 0; j < 16; j++) psi_r[j] /= zcc_sqrt(norm0);
    zcc_state_norm_sq(psi_r, psi_i, 16, &norm0);
    for (j = 0; j < 50; j++) zcc_schrodinger_cayley_step(psi_r, psi_i, V, 16, 1.0, 0.01);
    zcc_state_norm_sq(psi_r, psi_i, 16, &norm1);

    zcc_volterra_deg2_dim(6, &v_dim);
    for (j = 0; j < 120; j++) u_seq[j] = zcc_sin(0.7 * (double)j) + 0.5 * zcc_cos(1.3 * (double)j);
    for (j = 0; j < 80; j++) {
        int t = j + 10, k;
        for (k = 0; k < 6; k++) taps[k] = u_seq[t - k];
        zcc_volterra_deg2_features(taps, 6, X_volt + j*28, 28);
        y_volt[j] = 1.5 * u_seq[t-2] * u_seq[t-4] - 0.5 * u_seq[t-1] + 0.25;
        ym_v += y_volt[j];
    }
    ym_v /= 80.0;
    zcc_ridge_fit(X_volt, y_volt, 80, 28, 1e-8, w_volt);
    for (j = 0; j < 20; j++) {
        int t = j + 95, k; double y_true = 1.5*u_seq[t-2]*u_seq[t-4] - 0.5*u_seq[t-1] + 0.25, pred=0;
        for (k = 0; k < 6; k++) taps[k] = u_seq[t - k];
        zcc_volterra_deg2_features(taps, 6, feat_row, 28);
        zcc_ridge_predict(feat_row, w_volt, 28, &pred);
        sse_v += (y_true - pred)*(y_true - pred);
        yv_v += (y_true - ym_v)*(y_true - ym_v);
    }
    r2_volt = 1.0 - sse_v / yv_v;
    st_ridge_sing = zcc_ridge_fit(X_sing, y_sing, 2, 2, 0.0, w_sing);

    /* P2 */
    zcc_c_poly_eval_and_deriv(pcoeffs, 3, &a, &pval, &pderiv);
    zcc_c_newton_root(pcoeffs, 3, &nroot_init, 1e-13, 30, &nroot, &nroot_it);
    zcc_mat_mul(A2, B2, C2, 2, 2, 2);
    zcc_lu_solve(lu_A, lu_b, 3, lu_x);
    st_lu_sing = zcc_lu_solve(lu_sing, lu_sb, 2, lu_sx);
    zcc_csr_matvec(3, 3, csr_rp, csr_ci, csr_v, csr_x, csr_y);
    zcc_quad_adaptive_simpson(real_sin_exp, NULL, 0.0, 2.0, 1e-12, 20, &quad_val, &quad_err);
    zcc_rk4_adaptive(ode_harmonic, NULL, 0.0, 2.0 * ZCC_PI, ode_y0, 2, 1e-10, 5000, ode_y1, &ode_steps);
    zcc_dual_sin(&dx, &d_sin); zcc_dual_exp(&dx, &d_exp); zcc_dual_mul(&d_sin, &d_exp, &d_mul);
    zcc_mandelbrot_escape(-0.5, 0.0, 100, 2.0, &mandel_in);
    zcc_mandelbrot_escape(1.0, 1.0, 100, 2.0, &mandel_out);
    zcc_julia_escape(0.1, 0.2, -0.7, 0.27015, 100, 2.0, &julia_it);

    /* === PRINT CORE JSON START === */
    printf("{\n");
    printf("  \"c_add\": [%.17g, %.17g], \"c_sub\": [%.17g, %.17g], \"c_mul\": [%.17g, %.17g], \"c_div\": [%.17g, %.17g],\n",
           r_add.re, r_add.im, r_sub.re, r_sub.im, r_mul.re, r_mul.im, r_div.re, r_div.im);
    printf("  \"c_conj\": [%.17g, %.17g], \"c_abs\": %.17g, \"c_arg\": %.17g,\n", r_conj.re, r_conj.im, r_abs, r_arg);
    printf("  \"c_exp\": [%.17g, %.17g], \"c_sin\": [%.17g, %.17g], \"c_cos\": [%.17g, %.17g], \"c_log\": [%.17g, %.17g],\n",
           r_exp.re, r_exp.im, r_sin.re, r_sin.im, r_cos.re, r_cos.im, r_log.re, r_log.im);
    printf("  \"c_trust_poly\": [%.17g, %.17g], \"c_trust_poly_deriv\": [%.17g, %.17g],\n", r_trust.re, r_trust.im, r_trust_d.re, r_trust_d.im);
    printf("  \"c_sqrt\": [%.17g, %.17g], \"c_pow\": [%.17g, %.17g], \"c_sinh\": [%.17g, %.17g], \"c_cosh\": [%.17g, %.17g], \"c_tanh\": [%.17g, %.17g],\n",
           r_sqrt.re, r_sqrt.im, r_pow.re, r_pow.im, r_sinh.re, r_sinh.im, r_cosh.re, r_cosh.im, r_tanh.re, r_tanh.im);
    printf("  \"p0_div_big\": [%.17g, %.17g, %d], \"p0_div_tiny\": [%.17g, %.17g, %d], \"p0_div_subn\": [%.17g, %.17g, %d], \"p0_div_zero_st\": %d,\n",
           div_big.re, div_big.im, (int)st_div_big, div_tiny.re, div_tiny.im, (int)st_div_tiny, div_subn.re, div_subn.im, (int)st_div_subn, (int)st_div_zero);
    printf("  \"p0_abs_big\": [%.17g, %d], \"p0_abs_tiny\": [%.17g, %d], \"p0_abs_subn\": [%.17g, %d],\n",
           abs_big, (int)st_abs_big, abs_tiny, (int)st_abs_tiny, abs_subn, (int)st_abs_subn);
    printf("  \"p0_nan_div_st\": %d, \"p0_inf_exp_st\": %d,\n", (int)st_nan_div, (int)st_inf_exp);
    printf("  \"p0_log_huge\": [%.17g, %.17g, %d], \"p0_log_subn\": [%.17g, %.17g, %d],\n",
           log_huge.re, log_huge.im, (int)st_log_huge, log_subn.re, log_subn.im, (int)st_log_subn);
    printf("  \"p0_log_negzero_p\": [%.17g, %.17g], \"p0_log_negzero_n\": [%.17g, %.17g],\n",
           r_log_p0.re, r_log_p0.im, r_log_n0.re, r_log_n0.im);

    printf("  \"aliasing_16_sep\": [");
    for (i = 0; i < 16; i++) printf("[%.17g,%.17g]%s", al_sep[i].re, al_sep[i].im, i<15?",":"");
    printf("],\n  \"aliasing_16_in\": [");
    for (i = 0; i < 16; i++) printf("[%.17g,%.17g]%s", al_in[i].re, al_in[i].im, i<15?",":"");
    printf("],\n");

    printf("  \"cr_abssq_origin_local\": %.17g, \"cr_abssq_origin_nbhd\": [%.17g, %d], \"cr_trust_nbhd\": [%.17g, %d], \"cr_hyper_nbhd\": [%.17g, %d],\n",
           cr_abssq_local, cr_abssq_nbhd, (int)v_abssq, cr_trust_nbhd, (int)v_trust, cr_hyper_nbhd, (int)v_hyper);
    printf("  \"contour_pole\": [%.17g, %.17g], \"contour_ext\": [%.17g, %.17g], \"contour_sing_st\": %d, \"residue_simple_pole\": [%.17g, %.17g],\n",
           c_pole.re, c_pole.im, c_ext.re, c_ext.im, (int)st_c_sing, c_res.re, c_res.im);
    printf("  \"winding_mero_3z_1p\": %d, \"winding_grid_ok\": %d, \"winding_grid_sing_st\": %d, \"winding_grid_coarse_st\": %d,\n",
           w_mero, w_grid_ok, (int)st_w_sing, (int)st_w_coarse);
    printf("  \"hyper_real\": %.17g, \"hyper_complex\": [%.17g, %.17g], \"golden_harmonic\": %.17g,\n", h_real, h_cx.re, h_cx.im, golden);
    printf("  \"fft_roundtrip_err\": %.17g, \"spectral_energy\": %.17g, \"spectral_anomaly\": %.17g, \"fft_np2_st\": %d,\n",
           fft_rt16, e_time16, spec_anom16, (int)st_fft_np2);
    printf("  \"schrodinger_norm_init\": %.17g, \"schrodinger_norm_drift\": %.17g, \"volterra_dim\": %d, \"volterra_r2\": %.17g, \"ridge_sing_st\": %d,\n",
           norm0, ZCC_FABS_FAST(norm1-norm0), v_dim, r2_volt, (int)st_ridge_sing);
    printf("  \"poly_val\": [%.17g, %.17g], \"newton_root\": [%.17g, %.17g, %d], \"mat_mul\": [%.17g,%.17g,%.17g,%.17g],\n",
           pval.re, pval.im, nroot.re, nroot.im, nroot_it, C2[0], C2[1], C2[2], C2[3]);
    printf("  \"lu_solve\": [%.17g, %.17g, %.17g], \"lu_sing_st\": %d, \"csr_matvec\": [%.17g, %.17g, %.17g],\n",
           lu_x[0], lu_x[1], lu_x[2], (int)st_lu_sing, csr_y[0], csr_y[1], csr_y[2]);
    printf("  \"quad_simpson\": [%.17g, %.17g], \"ode_rk4_2pi\": [%.17g, %.17g, %d], \"dual_sin_exp\": [%.17g, %.17g],\n",
           quad_val, quad_err, ode_y1[0], ode_y1[1], ode_steps, d_mul.val, d_mul.deriv);
    printf("  \"mandelbrot\": [%d, %d], \"julia_iters\": %d,\n", mandel_in, mandel_out, julia_it);

    /* === EXPONENT-STRATIFIED & CANCELLATION STRESS SUITE (24 points) === */
    {
        static const double exps[10] = {1e-300, 1e-200, 1e-100, 1e-12, 1.0, 1e12, 1e100, 1e200, 1e300, 1e-315};
        printf("  \"stratified_stress\": [");
        for (i = 0; i < 10; i++) {
            double s = exps[i];
            zcc_c64 za = {s * 1.25, -s * 0.75}, zb = {s * 0.5, s * 1.5};
            zcc_c64 od, osq; double oabs = 0.0;
            zcc_c_div(&za, &zb, &od);
            zcc_c_abs(&za, &oabs);
            zcc_c_sqrt(&za, &osq);
            printf("{\"scale\":%.17g,\"div\":[%.17g,%.17g],\"abs\":%.17g,\"sqrt\":[%.17g,%.17g]}%s",
                   s, od.re, od.im, oabs, osq.re, osq.im, i < 9 ? "," : "");
        }
        printf("],\n");
        /* Cancellation pair */
        {
            zcc_c64 zc1 = {1.0 + 1e-12, 1e-12}, zc2 = {1.0, 0.0}, ddiff;
            zcc_c_div(&zc1, &zc2, &ddiff);
            printf("  \"cancellation_div\": [%.17g, %.17g],\n", ddiff.re, ddiff.im);
        }
    }

    /* === CONVERGENCE SUITES === */
    /* 1. Contour convergence N = 16, 32, 64, 128, 256 for 1/(z-pole) with off-center contour */
    {
        static const int ns[5] = {16, 32, 64, 128, 256};
        zcc_c64 off_c = {0.75, 0.45};
        printf("  \"contour_convergence\": [");
        for (i = 0; i < 5; i++) {
            zcc_c64 co;
            zcc_contour_integral_circle(fn_inv_pole, &pole, &off_c, 0.65, ns[i], 1e12, &co);
            printf("{\"n\":%d,\"re\":%.17g,\"im\":%.17g}%s", ns[i], co.re, co.im, i<4?",":"");
        }
        printf("],\n");
    }

    /* 2. FFT scaling N = 16, 64, 256, 1024 */
    {
        static const int fns[4] = {16, 64, 256, 1024};
        printf("  \"fft_scaling\": [");
        for (i = 0; i < 4; i++) {
            int nn = fns[i];
            double et=0, ef=0, rt=0, cksum=0;
            for (j = 0; j < nn; j++) {
                fft_re[j] = zcc_sin(ZCC_TWO_PI * 3.0 * (double)j / (double)nn) + 0.4 * zcc_cos(ZCC_TWO_PI * 7.0 * (double)j / (double)nn);
                fft_im[j] = 0.15 * zcc_sin((double)j * 0.25);
                fft_o_re[j] = fft_re[j]; fft_o_im[j] = fft_im[j];
            }
            zcc_spectral_energy(fft_re, fft_im, nn, &et);
            zcc_fft_radix2(fft_re, fft_im, nn, 0);
            zcc_spectral_energy(fft_re, fft_im, nn, &ef); ef /= (double)nn;
            for (j = 0; j < nn; j++) cksum += (double)(j + 1) * (fft_re[j]*fft_re[j] + fft_im[j]*fft_im[j]);
            zcc_fft_radix2(fft_re, fft_im, nn, 1);
            for (j = 0; j < nn; j++) {
                double d = ZCC_FABS_FAST(fft_re[j]-fft_o_re[j]) + ZCC_FABS_FAST(fft_im[j]-fft_o_im[j]);
                if (d > rt) rt = d;
            }
            printf("{\"n\":%d,\"parseval_diff\":%.17g,\"roundtrip_err\":%.17g,\"spectrum_cksum\":%.17g}%s",
                   nn, ZCC_FABS_FAST(et-ef), rt, cksum, i<3?",":"");
        }
        printf("],\n");
    }

    /* 3. Ill-conditioned Hilbert matrix LU solve (4x4 & 6x6) */
    {
        int dims[2] = {4, 6};
        printf("  \"hilbert_lu\": [");
        for (i = 0; i < 2; i++) {
            int d = dims[i], r, c;
            double HA[36], Hb[6], Hx[6], res_inf = 0.0, err_x = 0.0;
            for (r = 0; r < d; r++) {
                double s = 0.0;
                for (c = 0; c < d; c++) {
                    double v = 1.0 / (double)(r + c + 1);
                    HA[r*d + c] = v;
                    s += v; /* true x = [1, 1, ..., 1] */
                }
                Hb[r] = s;
            }
            zcc_lu_solve(HA, Hb, d, Hx);
            for (r = 0; r < d; r++) {
                double ax = 0.0, dx;
                for (c = 0; c < d; c++) ax += HA[r*d + c] * Hx[c];
                if (ZCC_FABS_FAST(ax - Hb[r]) > res_inf) res_inf = ZCC_FABS_FAST(ax - Hb[r]);
                dx = ZCC_FABS_FAST(Hx[r] - 1.0);
                if (dx > err_x) err_x = dx;
            }
            printf("{\"n\":%d,\"backward_res_inf\":%.17g,\"solution_err_inf\":%.17g}%s", d, res_inf, err_x, i<1?",":"");
        }
        printf("],\n");
    }

    /* 4. ODE convergence + Stiff ODE */
    {
        static const double tols[4] = {1e-4, 1e-6, 1e-8, 1e-10};
        double ys0[1] = {0.0}, ys1[1] = {0.0}; int st_steps = 0;
        printf("  \"ode_convergence\": [");
        for (i = 0; i < 4; i++) {
            double yo[2]; int su = 0;
            zcc_rk4_adaptive(ode_harmonic, NULL, 0.0, 2.0 * ZCC_PI, ode_y0, 2, tols[i], 10000, yo, &su);
            printf("{\"tol\":%.1e,\"err\":%.17g,\"steps\":%d}%s", tols[i], ZCC_FABS_FAST(yo[0]-1.0) + ZCC_FABS_FAST(yo[1]), su, i<3?",":"");
        }
        printf("],\n");
        zcc_rk4_adaptive(ode_stiff, NULL, 0.0, 1.0, ys0, 1, 1e-7, 10000, ys1, &st_steps);
        printf("  \"ode_stiff\": {\"y1\":%.17g,\"steps\":%d},\n", ys1[0], st_steps);
    }

    /* 5. Dual chain-rule composition + domain error check */
    {
        /* f(x) = log(exp(sin(x)) + x^2) / (1 + cos(x)) at x = 0.8 */
        zcc_dual x = {0.8, 1.0}, one = {1.0, 0.0}, s, es, x2, num, lnum, c, den, q;
        zcc_dual neg_x = {-1.0, 1.0}, zero_d = {0.0, 1.0}, d_tmp;
        zcc_status st_log_dom, st_div_dom;
        zcc_dual_sin(&x, &s); zcc_dual_exp(&s, &es);
        zcc_dual_mul(&x, &x, &x2); zcc_dual_add(&es, &x2, &num);
        zcc_dual_log(&num, &lnum);
        zcc_dual_cos(&x, &c); zcc_dual_add(&one, &c, &den);
        zcc_dual_div(&lnum, &den, &q);
        st_log_dom = zcc_dual_log(&neg_x, &d_tmp);
        st_div_dom = zcc_dual_div(&x, &zero_d, &d_tmp);
        printf("  \"dual_chain\": {\"val\":%.17g,\"deriv\":%.17g,\"log_dom_st\":%d,\"div_dom_st\":%d},\n",
               q.val, q.deriv, (int)st_log_dom, (int)st_div_dom);
    }

    /* === WARM REPEATED BENCHMARKS (median of 5 trials of 200,000 ops, reported as us per 10k ops) === */
    {
        double t_single[5], t_batch[5];
        static zcc_c64 ba[1024], bb[1024], bout[1024];
        for (i = 0; i < 1024; i++) {
            ba[i].re = 1.25 + 0.001*(double)i; ba[i].im = -0.75 + 0.0005*(double)i;
            bb[i].re = -0.6 + 0.001*(double)i; bb[i].im = 2.1 - 0.0003*(double)i;
        }
        /* Warmup */
        {
            zcc_c64 acc = a;
            for (j = 0; j < 20000; j++) { zcc_c_div(&acc, &b, &acc); zcc_c_mul(&acc, &b, &acc); }
            g_sink += acc.re;
        }
        for (i = 0; i < 5; i++) {
            zcc_c64 acc = a;
            clock_t t0 = clock(), t1;
            for (j = 0; j < 200000; j++) { zcc_c_div(&acc, &b, &acc); zcc_c_mul(&acc, &b, &acc); }
            t1 = clock();
            g_sink += acc.re;
            /* 200k div+mul pairs -> divide by 20 for us per 10k pairs */
            t_single[i] = ((double)(t1 - t0) / (double)CLOCKS_PER_SEC) * 1e6 / 20.0;
        }
        for (i = 0; i < 5; i++) {
            clock_t t0 = clock(), t1;
            for (j = 0; j < 200; j++) {
                zcc_c_div_batch(ba, bb, bout, 1024);
                zcc_c_mul_batch(bout, bb, bout, 1024);
            }
            t1 = clock();
            g_sink += bout[0].re;
            /* 200 * 1024 = 204,800 pairs -> divide by 20.48 for us per 10k pairs */
            t_batch[i] = ((double)(t1 - t0) / (double)CLOCKS_PER_SEC) * 1e6 / 20.48;
        }
        sort_doubles(t_single, 5);
        sort_doubles(t_batch, 5);
        printf("  \"warm_bench_us_per_10k\": {\"single_median\":%.2f,\"batch_median\":%.2f},\n", t_single[2], t_batch[2]);
    }

    /* === 7 SCIENTIFIC APPLICATIONS === */
    /* App 1: Complex Polynomial Root Atlas for z^4 - 1 = 0 */
    {
        zcc_c64 c4[5] = {{-1,0},{0,0},{0,0},{0,0},{1,0}};
        zcc_c64 seeds[4] = {{1.4, 0.3}, {-0.3, 1.4}, {-1.4, -0.3}, {0.3, -1.4}};
        printf("  \"app1_root_atlas\": [");
        for (i = 0; i < 4; i++) {
            zcc_c64 rt; int it=0;
            zcc_c_newton_root(c4, 4, &seeds[i], 1e-13, 30, &rt, &it);
            printf("{\"re\":%.17g,\"im\":%.17g,\"iters\":%d}%s", rt.re, rt.im, it, i<3?",":"");
        }
        printf("],\n");
    }
    /* App 2: Spectral Signal Analyzer (256-pt multi-tone + anomaly burst) */
    {
        double re256[256], im256[256], anom256=0, en256=0;
        for (i = 0; i < 256; i++) {
            re256[i] = 1.2 * zcc_sin(ZCC_TWO_PI * 5.0 * (double)i / 256.0)
                     + 0.4 * zcc_sin(ZCC_TWO_PI * 80.0 * (double)i / 256.0);
            im256[i] = 0.0;
        }
        zcc_fft_radix2(re256, im256, 256, 0);
        zcc_spectral_energy(re256, im256, 256, &en256);
        zcc_spectral_anomaly_score(re256, im256, 256, &anom256);
        printf("  \"app2_spectral\": {\"n\":256,\"energy\":%.17g,\"anomaly_score\":%.17g},\n", en256, anom256);
    }
    /* App 3: Sparse CSR Laplacian + Schrodinger Cayley Density */
    {
        int rp[17], ci[48], nz=0; double cv[48], x_in[16], y_out[16];
        for (i = 0; i < 16; i++) {
            int prev=(i+15)%16, next=(i+1)%16;
            rp[i] = nz;
            ci[nz]=prev; cv[nz]=-1.0; nz++;
            ci[nz]=i;    cv[nz]= 2.0; nz++;
            ci[nz]=next; cv[nz]=-1.0; nz++;
            x_in[i] = psi_r[i]*psi_r[i] + psi_i[i]*psi_i[i];
        }
        rp[16] = nz;
        zcc_csr_matvec(16, 16, rp, ci, cv, x_in, y_out);
        printf("  \"app3_sparse_schrod\": {\"norm_final\":%.17g,\"laplacian_peak_density\":%.17g},\n", norm1, y_out[8]);
    }
    /* App 4: Lotka-Volterra Adaptive ODE Phase Space */
    {
        double lv_y[2] = {1.0, 1.0}, lv_next[2]; int st_lv=0;
        double inv0 = 1.0*lv_y[1] - 3.0*zcc_log(lv_y[0]) + 1.0*lv_y[0] - 1.5*zcc_log(lv_y[1]), inv1=0;
        printf("  \"app4_lotka_volterra\": {\"traj\": [[%.6f,%.6f],", lv_y[0], lv_y[1]);
        for (i = 0; i < 20; i++) {
            zcc_rk4_adaptive(ode_lotka_volterra, NULL, (double)i * 0.2, (double)(i+1)*0.2, lv_y, 2, 1e-9, 2000, lv_next, &st_lv);
            lv_y[0] = lv_next[0]; lv_y[1] = lv_next[1];
            printf("[%.6f,%.6f]%s", lv_y[0], lv_y[1], i<19?",":"");
        }
        inv1 = 1.0*lv_y[1] - 3.0*zcc_log(lv_y[0]) + 1.0*lv_y[0] - 1.5*zcc_log(lv_y[1]);
        printf("],\"invariant_drift\":%.17g},\n", ZCC_FABS_FAST(inv1 - inv0));
    }
    /* App 5: Dual-Number Gradient Optimizer */
    {
        double x_opt = -1.5, g_last = 0.0, f_init = 0.0, f_final = 0.0;
        printf("  \"app5_dual_optimizer\": {\"history\": [");
        for (i = 0; i < 25; i++) {
            zcc_dual x={x_opt, 1.0}, c1={1.75,0.0}, c3={3.0,0.0}, cp3={0.3,0.0}, ch={0.5,0.0}, cp1={0.1,0.0};
            zcc_dual dx1, sq, sx, ssx, t2, ex, t3, sum, L;
            zcc_dual_sub(&x, &c1, &dx1); zcc_dual_mul(&dx1, &dx1, &sq);
            zcc_dual_mul(&c3, &x, &sx); zcc_dual_sin(&sx, &ssx); zcc_dual_mul(&cp3, &ssx, &t2);
            zcc_dual_mul(&ch, &x, &ex); zcc_dual_exp(&ex, &t3); zcc_dual_mul(&cp1, &t3, &t3);
            zcc_dual_add(&sq, &t2, &sum); zcc_dual_add(&sum, &t3, &L);
            if (i == 0) f_init = L.val;
            f_final = L.val; g_last = L.deriv;
            printf("[%.6f,%.6f]%s", x_opt, L.val, i<24?",":"");
            x_opt -= 0.25 * L.deriv;
        }
        printf("],\"x_opt\":%.17g,\"f_init\":%.17g,\"f_final\":%.17g,\"grad_norm\":%.17g},\n",
               x_opt, f_init, f_final, ZCC_FABS_FAST(g_last));
    }
    /* App 6: 48x48 Fractal Grid Checksum (for 0-pixel diff vs WASM32) */
    {
        long long m_sum = 0, j_sum = 0;
        for (iy = 0; iy < 48; iy++) {
            double y0 = -1.4 + 2.8 * (double)iy / 47.0;
            for (ix = 0; ix < 48; ix++) {
                double xm = -2.0 + 2.8 * (double)ix / 47.0;
                double xj = -1.5 + 3.0 * (double)ix / 47.0;
                int im_it = 0, ij_it = 0;
                zcc_mandelbrot_escape(xm, y0, 64, 2.0, &im_it);
                zcc_julia_escape(xj, y0, -0.7, 0.27015, 64, 2.0, &ij_it);
                m_sum += (long long)(iy * 48 + ix + 1) * (long long)im_it;
                j_sum += (long long)(iy * 48 + ix + 1) * (long long)ij_it;
            }
        }
        printf("  \"app6_fractal_48x48\": {\"mandel_cksum\":%lld,\"julia_cksum\":%lld},\n", m_sum, j_sum);
    }
    /* App 7: Hyper-Signal Parameter-Fitting Demonstrator via Dual Gradient Descent */
    {
        /* Target signal at t=0.5, 1.0, 1.5, 2.0: A_true*sin(1.5*t) + C_true*exp(-0.4*t) */
        static const double ts[4] = {0.5, 1.0, 1.5, 2.0};
        double A_fit = 0.2, C_fit = 0.2, mse_init = 0.0, mse_final = 0.0;
        double A_true = 1.4, C_true = 0.85;
        for (i = 0; i < 60; i++) {
            double gA = 0.0, gC = 0.0, mse = 0.0;
            for (j = 0; j < 4; j++) {
                double target = A_true * zcc_sin(1.5 * ts[j]) + C_true * zcc_exp(-0.4 * ts[j]);
                double s = zcc_sin(1.5 * ts[j]), e = zcc_exp(-0.4 * ts[j]);
                double pred = A_fit * s + C_fit * e, err = pred - target;
                mse += 0.25 * err * err;
                gA += 0.5 * err * s;
                gC += 0.5 * err * e;
            }
            if (i == 0) mse_init = mse;
            mse_final = mse;
            A_fit -= 0.4 * gA;
            C_fit -= 0.4 * gC;
        }
        printf("  \"app7_hypersignal_fit\": {\"A_fit\":%.17g,\"C_fit\":%.17g,\"mse_init\":%.17g,\"mse_final\":%.17g}\n",
               A_fit, C_fit, mse_init, mse_final);
    }
    printf("}\n");
    return 0;
}
