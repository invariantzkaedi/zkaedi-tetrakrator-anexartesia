/* zcc_ariston_wasm.c — Freestanding C99 WASM32 exports (0 external imports)
 * Covers ALL 47/47 qualified functions + 16-op aliasing + stratified batch + fractal grid.
 */
#define ZCC_FREESTANDING 1
#include "zcc_complex.c"
#include "zcc_dynamics.c"
#include "zcc_spectral.c"
#include "zcc_physics_volterra.c"
#include "zcc_linalg_ode_autodiff.c"

/* --- 1. Core Complex (16/16) --- */
double wasm_c_add_re(double ar, double ai, double br, double bi) { zcc_c64 a={ar,ai},b={br,bi},o; zcc_c_add(&a,&b,&o); return o.re; }
double wasm_c_add_im(double ar, double ai, double br, double bi) { zcc_c64 a={ar,ai},b={br,bi},o; zcc_c_add(&a,&b,&o); return o.im; }
double wasm_c_sub_re(double ar, double ai, double br, double bi) { zcc_c64 a={ar,ai},b={br,bi},o; zcc_c_sub(&a,&b,&o); return o.re; }
double wasm_c_sub_im(double ar, double ai, double br, double bi) { zcc_c64 a={ar,ai},b={br,bi},o; zcc_c_sub(&a,&b,&o); return o.im; }
double wasm_c_mul_re(double ar, double ai, double br, double bi) { zcc_c64 a={ar,ai},b={br,bi},o; zcc_c_mul(&a,&b,&o); return o.re; }
double wasm_c_mul_im(double ar, double ai, double br, double bi) { zcc_c64 a={ar,ai},b={br,bi},o; zcc_c_mul(&a,&b,&o); return o.im; }
double wasm_c_div_re(double ar, double ai, double br, double bi) { zcc_c64 a={ar,ai},b={br,bi},o; zcc_c_div(&a,&b,&o); return o.re; }
double wasm_c_div_im(double ar, double ai, double br, double bi) { zcc_c64 a={ar,ai},b={br,bi},o; zcc_c_div(&a,&b,&o); return o.im; }
int    wasm_c_div_st(double ar, double ai, double br, double bi) { zcc_c64 a={ar,ai},b={br,bi},o; return (int)zcc_c_div(&a,&b,&o); }
double wasm_c_conj_re(double ar, double ai) { zcc_c64 a={ar,ai},o; zcc_c_conj(&a,&o); return o.re; }
double wasm_c_conj_im(double ar, double ai) { zcc_c64 a={ar,ai},o; zcc_c_conj(&a,&o); return o.im; }
double wasm_c_abs(double ar, double ai) { zcc_c64 a={ar,ai}; double r=0.0; zcc_c_abs(&a,&r); return r; }
double wasm_c_arg(double ar, double ai) { zcc_c64 a={ar,ai}; double r=0.0; zcc_c_arg(&a,&r); return r; }
double wasm_c_exp_re(double x, double y) { zcc_c64 z={x,y},o; zcc_c_exp(&z,&o); return o.re; }
double wasm_c_exp_im(double x, double y) { zcc_c64 z={x,y},o; zcc_c_exp(&z,&o); return o.im; }
double wasm_c_sin_re(double x, double y) { zcc_c64 z={x,y},o; zcc_c_sin(&z,&o); return o.re; }
double wasm_c_sin_im(double x, double y) { zcc_c64 z={x,y},o; zcc_c_sin(&z,&o); return o.im; }
double wasm_c_cos_re(double x, double y) { zcc_c64 z={x,y},o; zcc_c_cos(&z,&o); return o.re; }
double wasm_c_cos_im(double x, double y) { zcc_c64 z={x,y},o; zcc_c_cos(&z,&o); return o.im; }
double wasm_c_log_re(double x, double y) { zcc_c64 z={x,y},o; zcc_c_log(&z,&o); return o.re; }
double wasm_c_log_im(double x, double y) { zcc_c64 z={x,y},o; zcc_c_log(&z,&o); return o.im; }
double wasm_trust_poly_re(double x, double y) { zcc_c64 z={x,y},o; zcc_c_trust_poly(&z,&o); return o.re; }
double wasm_trust_poly_im(double x, double y) { zcc_c64 z={x,y},o; zcc_c_trust_poly(&z,&o); return o.im; }
double wasm_trust_deriv_re(double x, double y) { zcc_c64 z={x,y},o; zcc_c_trust_poly_deriv(&z,&o); return o.re; }
double wasm_trust_deriv_im(double x, double y) { zcc_c64 z={x,y},o; zcc_c_trust_poly_deriv(&z,&o); return o.im; }

static zcc_status wfn_abs_sq(const zcc_c64 *z, const void *ctx, zcc_c64 *out) {
    (void)ctx; out->re = z->re*z->re + z->im*z->im; out->im = 0.0; return ZCC_OK;
}
static zcc_status wfn_trust(const zcc_c64 *z, const void *ctx, zcc_c64 *out) {
    (void)ctx; return zcc_c_trust_poly(z, out);
}
static zcc_status wfn_inv_pole(const zcc_c64 *z, const void *ctx, zcc_c64 *out) {
    const zcc_c64 *p = (const zcc_c64 *)ctx;
    zcc_c64 diff, one = {1.0, 0.0};
    zcc_status st = zcc_c_sub(z, p, &diff);
    return (st != ZCC_OK) ? st : zcc_c_div(&one, &diff, out);
}
static zcc_status wfn_mero_3z_1p(const zcc_c64 *z, const void *ctx, zcc_c64 *out) {
    zcc_c64 a={z->re-0.1,z->im}, b={z->re+0.1,z->im}, c={z->re,z->im-0.2}, d={z->re-0.05,z->im}, num, tmp;
    zcc_status st; (void)ctx;
    if ((st = zcc_c_mul(&a, &b, &tmp)) != ZCC_OK) return st;
    if ((st = zcc_c_mul(&tmp, &c, &num)) != ZCC_OK) return st;
    return zcc_c_div(&num, &d, out);
}
static zcc_status wfn_simple_pole_res(const zcc_c64 *z, const void *ctx, zcc_c64 *out) {
    zcc_c64 z2, num, den={z->re-0.5, z->im}; zcc_status st; (void)ctx;
    if ((st = zcc_c_mul(z, z, &z2)) != ZCC_OK) return st;
    num.re = z2.re + 3.0; num.im = z2.im;
    return zcc_c_div(&num, &den, out);
}

double wasm_cr_abssq_local(void) {
    zcc_c64 orig = {0.0, 0.0}; double r = -1.0;
    zcc_cauchy_riemann_residual(wfn_abs_sq, 0, &orig, 1e-6, &r);
    return r;
}
double wasm_contour_circle_pole_re(double cx, double cy, double px, double py, double r, int steps) {
    zcc_c64 center={cx,cy}, pole={px,py}, out={0.0,0.0};
    zcc_contour_integral_circle(wfn_inv_pole, &pole, &center, r, steps, 1e12, &out);
    return out.re;
}
double wasm_contour_circle_pole_im(double cx, double cy, double px, double py, double r, int steps) {
    zcc_c64 center={cx,cy}, pole={px,py}, out={0.0,0.0};
    zcc_contour_integral_circle(wfn_inv_pole, &pole, &center, r, steps, 1e12, &out);
    return out.im;
}
int wasm_winding_grid_ptr(const double *re, const double *im, int n, int *out_w) {
    return (int)zcc_winding_number_grid(re, im, n, 1e-9, out_w);
}

/* --- 2. Advanced Complex P1/P2 (13/13) --- */
double wasm_cr_trust_nbhd_max(double x, double y) {
    zcc_c64 z = {x, y}; double mx = -1.0; zcc_analyticity_verdict v = ZCC_ANALYTIC_CR_REJECTED;
    zcc_cauchy_riemann_neighborhood_probe(wfn_trust, 0, &z, 0.25, 1e-6, 1e-7, &mx, &v);
    return mx;
}
int wasm_cr_abssq_origin_verdict(void) {
    zcc_c64 orig = {0.0, 0.0}; double mx = 0.0; zcc_analyticity_verdict v = ZCC_ANALYTIC_CR_REJECTED;
    zcc_cauchy_riemann_neighborhood_probe(wfn_abs_sq, 0, &orig, 0.25, 1e-6, 1e-7, &mx, &v);
    return (int)v;
}
double wasm_contour_adaptive_pole_re(double cx, double cy, double px, double py, double r) {
    zcc_c64 center={cx,cy}, pole={px,py}, out={0.0,0.0};
    zcc_contour_integral_adaptive(wfn_inv_pole, &pole, &center, r, 1e-12, 1024, 1e12, &out, 0, 0);
    return out.re;
}
double wasm_contour_adaptive_pole_im(double cx, double cy, double px, double py, double r) {
    zcc_c64 center={cx,cy}, pole={px,py}, out={0.0,0.0};
    zcc_contour_integral_adaptive(wfn_inv_pole, &pole, &center, r, 1e-12, 1024, 1e12, &out, 0, 0);
    return out.im;
}
int wasm_winding_contour_mero(void) {
    zcc_c64 c={0.0,0.0}; int w = -999; double cerr = 0.0;
    zcc_winding_number_contour_adaptive(wfn_mero_3z_1p, 0, &c, 0.6, 1e-9, 2048, &w, &cerr);
    return w;
}
double wasm_c_sqrt_re(double x, double y) { zcc_c64 z={x,y},o; zcc_c_sqrt(&z,&o); return o.re; }
double wasm_c_sqrt_im(double x, double y) { zcc_c64 z={x,y},o; zcc_c_sqrt(&z,&o); return o.im; }
double wasm_c_pow_re(double xr, double xi, double wr, double wi) { zcc_c64 z={xr,xi},w={wr,wi},o; zcc_c_pow(&z,&w,&o); return o.re; }
double wasm_c_pow_im(double xr, double xi, double wr, double wi) { zcc_c64 z={xr,xi},w={wr,wi},o; zcc_c_pow(&z,&w,&o); return o.im; }
double wasm_c_sinh_re(double x, double y) { zcc_c64 z={x,y},o; zcc_c_sinh(&z,&o); return o.re; }
double wasm_c_sinh_im(double x, double y) { zcc_c64 z={x,y},o; zcc_c_sinh(&z,&o); return o.im; }
double wasm_c_cosh_re(double x, double y) { zcc_c64 z={x,y},o; zcc_c_cosh(&z,&o); return o.re; }
double wasm_c_cosh_im(double x, double y) { zcc_c64 z={x,y},o; zcc_c_cosh(&z,&o); return o.im; }
double wasm_c_tanh_re(double x, double y) { zcc_c64 z={x,y},o; zcc_c_tanh(&z,&o); return o.re; }
double wasm_c_tanh_im(double x, double y) { zcc_c64 z={x,y},o; zcc_c_tanh(&z,&o); return o.im; }

double wasm_poly_eval_re(double x, double y) {
    zcc_c64 cs[4]={{-6,0},{11,0},{-6,0},{1,0}}, z={x,y}, v, dv;
    zcc_c_poly_eval_and_deriv(cs, 3, &z, &v, &dv); return v.re;
}
double wasm_poly_eval_im(double x, double y) {
    zcc_c64 cs[4]={{-6,0},{11,0},{-6,0},{1,0}}, z={x,y}, v, dv;
    zcc_c_poly_eval_and_deriv(cs, 3, &z, &v, &dv); return v.im;
}
double wasm_newton_root_re(double xr, double xi) {
    zcc_c64 cs[4]={{-6,0},{11,0},{-6,0},{1,0}}, z0={xr,xi}, rt={0,0}; int it=0;
    zcc_c_newton_root(cs, 3, &z0, 1e-13, 30, &rt, &it); return rt.re;
}
double wasm_newton_root_im(double xr, double xi) {
    zcc_c64 cs[4]={{-6,0},{11,0},{-6,0},{1,0}}, z0={xr,xi}, rt={0,0}; int it=0;
    zcc_c_newton_root(cs, 3, &z0, 1e-13, 30, &rt, &it); return rt.im;
}
double wasm_residue_simple_pole_re(void) {
    zcc_c64 pole={0.5,0.0}, res={0,0};
    zcc_c_residue_simple_pole(wfn_simple_pole_res, 0, &pole, 0.25, 1e-12, &res);
    return res.re;
}
double wasm_residue_simple_pole_im(void) {
    zcc_c64 pole={0.5,0.0}, res={0,0};
    zcc_c_residue_simple_pole(wfn_simple_pole_res, 0, &pole, 0.25, 1e-12, &res);
    return res.im;
}
int wasm_mandelbrot_escape(double cr, double ci, int max_it) {
    int it = 0; zcc_mandelbrot_escape(cr, ci, max_it, 2.0, &it); return it;
}
int wasm_julia_escape(double zr, double zi, double cr, double ci, int max_it) {
    int it = 0; zcc_julia_escape(zr, zi, cr, ci, max_it, 2.0, &it); return it;
}

/* --- 3. Dynamics (3/3) --- */
double wasm_hyper_real_demo(double t, double dh) {
    double amps[3]={1.0,0.6,0.35}, freqs[3]={1.2,2.5,0.7}, phases[3]={0.1,-0.4,0.8}, expc[3]={0.5,0.25,0.15}, decs[3]={0.15,0.3,0.05};
    zcc_hyper_params hp = {3, amps, freqs, phases, expc, decs, 0.05, 0.12, 0.08, 0.4, 1.1};
    double out = 0.0; zcc_hyper_signal_real(&hp, t, dh, &out); return out;
}
double wasm_hyper_cx_re(double x, double y) {
    double amps[3]={1.0,0.6,0.35}, freqs[3]={1.2,2.5,0.7}, phases[3]={0.1,-0.4,0.8}, expc[3]={0.5,0.25,0.15}, decs[3]={0.15,0.3,0.05};
    zcc_hyper_params hp = {3, amps, freqs, phases, expc, decs, 0.05, 0.12, 0.08, 0.4, 1.1};
    zcc_c64 z={x,y}, out; zcc_hyper_signal_complex(&hp, &z, &out); return out.re;
}
double wasm_hyper_cx_im(double x, double y) {
    double amps[3]={1.0,0.6,0.35}, freqs[3]={1.2,2.5,0.7}, phases[3]={0.1,-0.4,0.8}, expc[3]={0.5,0.25,0.15}, decs[3]={0.15,0.3,0.05};
    zcc_hyper_params hp = {3, amps, freqs, phases, expc, decs, 0.05, 0.12, 0.08, 0.4, 1.1};
    zcc_c64 z={x,y}, out; zcc_hyper_signal_complex(&hp, &z, &out); return out.im;
}
double wasm_golden_demo(double t) {
    double amps[3]={1.0,0.6,0.35}, phases[3]={0.1,-0.4,0.8}, decs[3]={0.15,0.3,0.05}, out=0.0;
    zcc_golden_harmonic_eval(3, 1.0, amps, phases, decs, t, &out); return out;
}

/* --- 4. Spectral (3/3) --- */
int wasm_fft_ptr(double *re, double *im, int n, int inv) { return (int)zcc_fft_radix2(re, im, n, inv); }
double wasm_spectral_energy_ptr(const double *re, const double *im, int n) {
    double e = 0.0; zcc_spectral_energy(re, im, n, &e); return e;
}
double wasm_spectral_anomaly_ptr(const double *re, const double *im, int n) {
    double s = 0.0; zcc_spectral_anomaly_score(re, im, n, &s); return s;
}

/* --- 5. Physics & Volterra (6/6) --- */
double wasm_state_norm_sq_ptr(const double *pr, const double *pi, int n) {
    double ns = 0.0; zcc_state_norm_sq(pr, pi, n, &ns); return ns;
}
int wasm_schrodinger_ptr(double *pr, double *pi, const double *V, int n, double J, double dt) {
    return (int)zcc_schrodinger_cayley_step(pr, pi, V, n, J, dt);
}
int wasm_volterra_dim(int n_taps) {
    int d = 0; zcc_volterra_deg2_dim(n_taps, &d); return d;
}
int wasm_volterra_features_ptr(const double *taps, int n_taps, double *out_feat, int cap) {
    return (int)zcc_volterra_deg2_features(taps, n_taps, out_feat, cap);
}
int wasm_ridge_fit_ptr(const double *X, const double *y, int n_samples, int feat_dim, double lam, double *out_w) {
    return (int)zcc_ridge_fit(X, y, n_samples, feat_dim, lam, out_w);
}
double wasm_ridge_predict_ptr(const double *x_row, const double *w, int feat_dim) {
    double p = 0.0; zcc_ridge_predict(x_row, w, feat_dim, &p); return p;
}

/* --- 6. Scientific P2 (6/6) --- */
int wasm_mat_mul_ptr(const double *A, const double *B, double *C, int m, int k, int n) {
    return (int)zcc_mat_mul(A, B, C, m, k, n);
}
int wasm_lu_solve_ptr(const double *A, const double *b, int n, double *x) {
    return (int)zcc_lu_solve(A, b, n, x);
}
int wasm_csr_matvec_ptr(int nr, int nc, const int *rp, const int *ci, const double *vals, const double *x, double *y) {
    return (int)zcc_csr_matvec(nr, nc, rp, ci, vals, x, y);
}
static zcc_status wasm_real_sin_exp(double x, const void *ctx, double *out_y) {
    (void)ctx; *out_y = zcc_exp(-x) * zcc_sin(3.0 * x); return ZCC_OK;
}
double wasm_quad_demo(void) {
    double val=0.0, err=0.0;
    zcc_quad_adaptive_simpson(wasm_real_sin_exp, 0, 0.0, 2.0, 1e-12, 20, &val, &err);
    return val;
}
static zcc_status wasm_ode_harm(double t, const double *y, const void *ctx, double *dydt) {
    (void)t; (void)ctx; dydt[0] = y[1]; dydt[1] = -y[0]; return ZCC_OK;
}
int wasm_rk4_demo_ptr(double *out_y2) {
    double y0[2] = {1.0, 0.0};
    return (int)zcc_rk4_adaptive(wasm_ode_harm, 0, 0.0, 2.0 * ZCC_PI, y0, 2, 1e-10, 5000, out_y2, 0);
}
double wasm_dual_sin_exp_val(double x) {
    zcc_dual dx={x,1.0}, ds, de, dm;
    zcc_dual_sin(&dx,&ds); zcc_dual_exp(&dx,&de); zcc_dual_mul(&ds,&de,&dm); return dm.val;
}
double wasm_dual_sin_exp_deriv(double x) {
    zcc_dual dx={x,1.0}, ds, de, dm;
    zcc_dual_sin(&dx,&ds); zcc_dual_exp(&dx,&de); zcc_dual_mul(&ds,&de,&dm); return dm.deriv;
}

/* --- Batch & 16-op Aliasing & Fractal Grid Helpers --- */
int wasm_mul_batch_ptr(const zcc_c64 *a, const zcc_c64 *b, zcc_c64 *out, int n) {
    return (int)zcc_c_mul_batch(a, b, out, n);
}
int wasm_div_batch_ptr(const zcc_c64 *a, const zcc_c64 *b, zcc_c64 *out, int n) {
    return (int)zcc_c_div_batch(a, b, out, n);
}
int wasm_alias_16_ledger_ptr(double ar, double ai, double br, double bi, double *out32) {
    zcc_c64 z;
    /* 0: add, 1: sub, 2: mul, 3: div, 4: conj, 5: exp, 6: sin, 7: cos,
     * 8: log, 9: sqrt, 10: pow, 11: sinh, 12: cosh, 13: tanh, 14: trust, 15: trust_deriv */
    zcc_c64 b = {br, bi};
    z.re=ar; z.im=ai; zcc_c_add(&z,&b,&z); out32[0]=z.re; out32[1]=z.im;
    z.re=ar; z.im=ai; zcc_c_sub(&z,&b,&z); out32[2]=z.re; out32[3]=z.im;
    z.re=ar; z.im=ai; zcc_c_mul(&z,&b,&z); out32[4]=z.re; out32[5]=z.im;
    z.re=ar; z.im=ai; zcc_c_div(&z,&b,&z); out32[6]=z.re; out32[7]=z.im;
    z.re=ar; z.im=ai; zcc_c_conj(&z,&z);   out32[8]=z.re; out32[9]=z.im;
    z.re=ar; z.im=ai; zcc_c_exp(&z,&z);    out32[10]=z.re; out32[11]=z.im;
    z.re=ar; z.im=ai; zcc_c_sin(&z,&z);    out32[12]=z.re; out32[13]=z.im;
    z.re=ar; z.im=ai; zcc_c_cos(&z,&z);    out32[14]=z.re; out32[15]=z.im;
    z.re=ar; z.im=ai; zcc_c_log(&z,&z);    out32[16]=z.re; out32[17]=z.im;
    z.re=ar; z.im=ai; zcc_c_sqrt(&z,&z);   out32[18]=z.re; out32[19]=z.im;
    z.re=ar; z.im=ai; zcc_c_pow(&z,&b,&z); out32[20]=z.re; out32[21]=z.im;
    z.re=ar; z.im=ai; zcc_c_sinh(&z,&z);   out32[22]=z.re; out32[23]=z.im;
    z.re=ar; z.im=ai; zcc_c_cosh(&z,&z);   out32[24]=z.re; out32[25]=z.im;
    z.re=ar; z.im=ai; zcc_c_tanh(&z,&z);   out32[26]=z.re; out32[27]=z.im;
    z.re=ar; z.im=ai; zcc_c_trust_poly(&z,&z); out32[28]=z.re; out32[29]=z.im;
    z.re=ar; z.im=ai; zcc_c_trust_poly_deriv(&z,&z); out32[30]=z.re; out32[31]=z.im;
    return 0;
}
int wasm_fractal_grid_ptr(int mode, int size_n, int max_iter, int *out_iters) {
    int iy, ix;
    for (iy = 0; iy < size_n; iy++) {
        double y0 = -1.4 + 2.8 * (double)iy / (double)(size_n - 1);
        for (ix = 0; ix < size_n; ix++) {
            double x0 = (mode == 0 ? -2.0 : -1.5) + (mode == 0 ? 2.8 : 3.0) * (double)ix / (double)(size_n - 1);
            int it = 0;
            if (mode == 0) zcc_mandelbrot_escape(x0, y0, max_iter, 2.0, &it);
            else zcc_julia_escape(x0, y0, -0.7, 0.27015, max_iter, 2.0, &it);
            out_iters[iy * size_n + ix] = it;
        }
    }
    return 0;
}
