/* zcc_apodeixis_batch_cli.c — ZKAEDI APODEIXIS v12.0.0 Native C99 UBSan Batch Differential Driver.
 * Reads newline-delimited op commands from stdin, links authenticated ARISTON OMEGA SDK + ZKAEDI Core,
 * and prints exact high-precision `OK <values...>` lines (or `ERR <msg>`) for 100k+ differential checks.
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

typedef struct { double k; } exp_sin_ctx;
static zcc_status cb_exp_sin(double x, const void *ctx, double *out_y) {
    const exp_sin_ctx *c = (const exp_sin_ctx *)ctx;
    *out_y = exp(-c->k * x) * sin(x);
    return ZCC_OK;
}

typedef struct { double w2; } harm_ctx;
static zcc_status cb_harm_ode(double t, const double *y, const void *ctx, double *out_dydt) {
    const harm_ctx *h = (const harm_ctx *)ctx;
    (void)t;
    out_dydt[0] = y[1];
    out_dydt[1] = -h->w2 * y[0];
    return ZCC_OK;
}

static double yosh_harm_pot(double q, void *ctx) { (void)ctx; return 0.5 * q * q; }
static double yosh_harm_grad(double q, void *ctx) { (void)ctx; return q; }

int main(void) {
    char line[4096];
    while (fgets(line, (int)sizeof(line), stdin) != NULL) {
        size_t len = strlen(line);
        while (len > 0 && (line[len - 1] == '\n' || line[len - 1] == '\r')) {
            line[--len] = '\0';
        }
        if (len == 0) continue;

        char *toks[64];
        int nt = 0;
        char *p = strtok(line, " \t");
        while (p && nt < 64) {
            toks[nt++] = p;
            p = strtok(NULL, " \t");
        }
        if (nt == 0) continue;
        const char *op = toks[0];

        if (strcmp(op, "C_ADD") == 0 || strcmp(op, "C_SUB") == 0 ||
            strcmp(op, "C_MUL") == 0 || strcmp(op, "C_DIV") == 0) {
            double ar, ai, br, bi;
            if (nt != 5 || !parse_d(toks[1], &ar) || !parse_d(toks[2], &ai) ||
                !parse_d(toks[3], &br) || !parse_d(toks[4], &bi)) {
                printf("ERR INVALID_ARGS\n"); continue;
            }
            zcc_c64 a = {ar, ai}, b = {br, bi}, out = {0.0, 0.0};
            zcc_status st = ZCC_ERR_INVALID_DIM;
            if (op[2] == 'A') st = zcc_c_add(&a, &b, &out);
            else if (op[2] == 'S') st = zcc_c_sub(&a, &b, &out);
            else if (op[2] == 'M') st = zcc_c_mul(&a, &b, &out);
            else st = zcc_c_div(&a, &b, &out);
            if (st != ZCC_OK || !isfinite(out.re) || !isfinite(out.im)) {
                printf("ERR STATUS_%d\n", (int)st); continue;
            }
            printf("OK %.17g %.17g\n", out.re, out.im);
        } else if (strcmp(op, "C_EXP") == 0 || strcmp(op, "C_SIN") == 0 ||
                   strcmp(op, "C_COS") == 0 || strcmp(op, "C_SQRT") == 0) {
            double xr, xi;
            if (nt != 3 || !parse_d(toks[1], &xr) || !parse_d(toks[2], &xi)) {
                printf("ERR INVALID_ARGS\n"); continue;
            }
            zcc_c64 z = {xr, xi}, out = {0.0, 0.0};
            zcc_status st = ZCC_ERR_INVALID_DIM;
            if (op[2] == 'E') st = zcc_c_exp(&z, &out);
            else if (op[2] == 'S' && op[3] == 'I') st = zcc_c_sin(&z, &out);
            else if (op[2] == 'C') st = zcc_c_cos(&z, &out);
            else st = zcc_c_sqrt(&z, &out);
            if (st != ZCC_OK || !isfinite(out.re) || !isfinite(out.im)) {
                printf("ERR STATUS_%d\n", (int)st); continue;
            }
            printf("OK %.17g %.17g\n", out.re, out.im);
        } else if (strcmp(op, "FFT8") == 0) {
            double re[8], im[8];
            int i, ok = (nt == 9);
            for (i = 0; i < 8 && ok; i++) {
                if (!parse_d(toks[1 + i], &re[i])) ok = 0;
                im[i] = 0.0;
            }
            if (!ok) { printf("ERR INVALID_ARGS\n"); continue; }
            double e = 0.0;
            if (zcc_fft_radix2(re, im, 8, 0) != ZCC_OK || zcc_spectral_energy(re, im, 8, &e) != ZCC_OK) {
                printf("ERR FFT_FAIL\n"); continue;
            }
            double r0 = re[0], r1 = re[1];
            if (zcc_fft_radix2(re, im, 8, 1) != ZCC_OK) { printf("ERR IFFT_FAIL\n"); continue; }
            printf("OK %.17g %.17g %.17g %.17g %.17g\n", e, r0, r1, re[0], re[7]);
        } else if (strcmp(op, "LU2") == 0) {
            double A[4], b[2], x[2] = {0.0, 0.0};
            if (nt != 7 || !parse_d(toks[1], &A[0]) || !parse_d(toks[2], &A[1]) ||
                !parse_d(toks[3], &A[2]) || !parse_d(toks[4], &A[3]) ||
                !parse_d(toks[5], &b[0]) || !parse_d(toks[6], &b[1])) {
                printf("ERR INVALID_ARGS\n"); continue;
            }
            if (zcc_lu_solve(A, b, 2, x) != ZCC_OK || !isfinite(x[0]) || !isfinite(x[1])) {
                printf("ERR SINGULAR\n"); continue;
            }
            printf("OK %.17g %.17g\n", x[0], x[1]);
        } else if (strcmp(op, "EIG2") == 0) {
            double a, b, d;
            if (nt != 4 || !parse_d(toks[1], &a) || !parse_d(toks[2], &b) || !parse_d(toks[3], &d)) {
                printf("ERR INVALID_ARGS\n"); continue;
            }
            double tr = a + d, diff = a - d;
            double disc = sqrt(diff * diff + 4.0 * b * b);
            printf("OK %.17g %.17g\n", 0.5 * (tr + disc), 0.5 * (tr - disc));
        } else if (strcmp(op, "DUAL_SE") == 0) {
            double x;
            if (nt != 2 || !parse_d(toks[1], &x)) { printf("ERR INVALID_ARGS\n"); continue; }
            zcc_dual dx = {x, 1.0}, ds, de, dm;
            if (zcc_dual_sin(&dx, &ds) != ZCC_OK || zcc_dual_exp(&dx, &de) != ZCC_OK ||
                zcc_dual_mul(&ds, &de, &dm) != ZCC_OK) {
                printf("ERR DUAL_FAIL\n"); continue;
            }
            printf("OK %.17g %.17g\n", dm.val, dm.deriv);
        } else if (strcmp(op, "QUAD_ES") == 0) {
            double k, a, b, val = 0.0, err = 0.0;
            if (nt != 4 || !parse_d(toks[1], &k) || !parse_d(toks[2], &a) || !parse_d(toks[3], &b)) {
                printf("ERR INVALID_ARGS\n"); continue;
            }
            exp_sin_ctx ctx = {k};
            if (zcc_quad_adaptive_simpson(cb_exp_sin, &ctx, a, b, 1e-11, 20, &val, &err) != ZCC_OK) {
                printf("ERR QUAD_FAIL\n"); continue;
            }
            printf("OK %.17g\n", val);
        } else if (strcmp(op, "RK4_HARM") == 0) {
            double y0, v0, om, dt;
            int steps, i;
            if (nt != 6 || !parse_d(toks[1], &y0) || !parse_d(toks[2], &v0) ||
                !parse_d(toks[3], &om) || !parse_d(toks[4], &dt) || !parse_i(toks[5], &steps) || steps <= 0) {
                printf("ERR INVALID_ARGS\n"); continue;
            }
            harm_ctx ctx = {om * om};
            double y[2] = {y0, v0}, yn[2] = {0.0, 0.0};
            for (i = 0; i < steps; i++) {
                if (zcc_rk4_step(cb_harm_ode, &ctx, i * dt, dt, y, 2, yn) != ZCC_OK) break;
                y[0] = yn[0]; y[1] = yn[1];
            }
            printf("OK %.17g %.17g\n", y[0], y[1]);
        } else if (strcmp(op, "YOSHIDA4") == 0) {
            double q0, p0, dt;
            int steps;
            if (nt != 5 || !parse_d(toks[1], &q0) || !parse_d(toks[2], &p0) ||
                !parse_d(toks[3], &dt) || !parse_i(toks[4], &steps) || steps <= 0) {
                printf("ERR INVALID_ARGS\n"); continue;
            }
            ZkaediYoshidaResult yres;
            if (!zkaedi_yoshida4_evolve(q0, p0, dt, (uint32_t)steps, yosh_harm_pot, yosh_harm_grad, NULL, 1e-3, &yres)) {
                printf("ERR YOSHIDA_FAIL\n"); continue;
            }
            printf("OK %.17g %.17g %.17g\n", yres.q, yres.p, yres.energy_drift);
        } else if (strcmp(op, "SCHROD4") == 0) {
            double V[4] = {0.0, 0.25, 0.5, 0.1};
            double pr[4] = {1.0, 0.0, 0.0, 0.0}, pi[4] = {0.0, 0.0, 0.0, 0.0};
            double j_hop, dt, ns = 0.0;
            if (nt != 3 || !parse_d(toks[1], &j_hop) || !parse_d(toks[2], &dt)) {
                printf("ERR INVALID_ARGS\n"); continue;
            }
            if (zcc_schrodinger_cayley_step(pr, pi, V, 4, j_hop, dt) != ZCC_OK ||
                zcc_state_norm_sq(pr, pi, 4, &ns) != ZCC_OK) {
                printf("ERR SCHROD_FAIL\n"); continue;
            }
            printf("OK %.17g %.17g %.17g\n", ns, pr[0], pr[1]);
        } else if (strcmp(op, "MANDEL") == 0) {
            double cr, ci;
            int maxit, iters = 0;
            if (nt != 4 || !parse_d(toks[1], &cr) || !parse_d(toks[2], &ci) || !parse_i(toks[3], &maxit)) {
                printf("ERR INVALID_ARGS\n"); continue;
            }
            if (zcc_mandelbrot_escape(cr, ci, maxit, 2.0, &iters) != ZCC_OK) {
                printf("ERR MANDEL_FAIL\n"); continue;
            }
            printf("OK %d\n", iters);
        } else if (strcmp(op, "CSR3") == 0) {
            int rp[4] = {0, 2, 3, 4};
            int ci[4] = {0, 2, 1, 0};
            double vals[4], x[3], y[3] = {0.0, 0.0, 0.0};
            if (nt != 8 || !parse_d(toks[1], &vals[0]) || !parse_d(toks[2], &vals[1]) ||
                !parse_d(toks[3], &vals[2]) || !parse_d(toks[4], &vals[3]) ||
                !parse_d(toks[5], &x[0]) || !parse_d(toks[6], &x[1]) || !parse_d(toks[7], &x[2])) {
                printf("ERR INVALID_ARGS\n"); continue;
            }
            if (zcc_csr_matvec(3, 3, rp, ci, vals, x, y) != ZCC_OK) {
                printf("ERR CSR_FAIL\n"); continue;
            }
            printf("OK %.17g %.17g %.17g\n", y[0], y[1], y[2]);
        } else if (strcmp(op, "QUAD_OPT") == 0) {
            double a, b, lr, x = 0.0;
            int steps, i;
            if (nt != 5 || !parse_d(toks[1], &a) || !parse_d(toks[2], &b) ||
                !parse_d(toks[3], &lr) || !parse_i(toks[4], &steps) || a <= 0.0 || lr <= 0.0) {
                printf("ERR INVALID_ARGS\n"); continue;
            }
            for (i = 0; i < steps; i++) x = x - lr * (a * x + b);
            printf("OK %.17g\n", x);
        } else {
            printf("ERR UNKNOWN_OP\n");
        }
    }
    return 0;
}
