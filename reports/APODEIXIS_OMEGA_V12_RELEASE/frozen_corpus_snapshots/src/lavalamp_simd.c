#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <math.h>

#define WIDTH 480
#define HEIGHT 600
#define NUM_BLOBS 7

typedef struct {
    double cx[NUM_BLOBS];
    double cy[NUM_BLOBS];
    double cz[NUM_BLOBS];
    double r[NUM_BLOBS];
    double r2[NUM_BLOBS];
    double temp[NUM_BLOBS];
    double col_r[NUM_BLOBS];
    double col_g[NUM_BLOBS];
    double col_b[NUM_BLOBS];
} BlobSOA;

static BlobSOA g_blobs;

static void init_simd_blobs(double time_sec) {
    /* Blob 0: Base Molten Reservoir */
    g_blobs.cx[0] = 0.0;
    g_blobs.cy[0] = -1.35 + 0.05 * sin(time_sec * 0.8);
    g_blobs.cz[0] = 0.0;
    g_blobs.r[0] = 0.76;
    g_blobs.temp[0] = 0.95;
    g_blobs.col_r[0] = 1.0; g_blobs.col_g[0] = 0.35; g_blobs.col_b[0] = 0.05;

    /* Blob 1: Rising Bubble */
    double b1_cycle = sin(time_sec * 0.65);
    g_blobs.cx[1] = 0.12 * cos(time_sec * 0.5);
    g_blobs.cy[1] = -0.60 + 0.35 * b1_cycle;
    g_blobs.cz[1] = 0.10 * sin(time_sec * 0.5);
    g_blobs.r[1] = 0.52;
    g_blobs.temp[1] = 0.85;
    g_blobs.col_r[1] = 1.0; g_blobs.col_g[1] = 0.42; g_blobs.col_b[1] = 0.08;

    /* Blob 2: Mid Ascending */
    double b2_cycle = sin(time_sec * 0.75 + 1.2);
    g_blobs.cx[2] = -0.18 * cos(time_sec * 0.6);
    g_blobs.cy[2] = 0.15 + 0.45 * b2_cycle;
    g_blobs.cz[2] = -0.12 * sin(time_sec * 0.6);
    g_blobs.r[2] = 0.42;
    g_blobs.temp[2] = 0.70;
    g_blobs.col_r[2] = 1.0; g_blobs.col_g[2] = 0.30; g_blobs.col_b[2] = 0.10;

    /* Blob 3: Upper Bloom */
    double b3_cycle = sin(time_sec * 0.55 + 2.4);
    g_blobs.cx[3] = 0.15 * sin(time_sec * 0.4);
    g_blobs.cy[3] = 0.90 + 0.30 * b3_cycle;
    g_blobs.cz[3] = 0.08 * cos(time_sec * 0.4);
    g_blobs.r[3] = 0.45;
    g_blobs.temp[3] = 0.50;
    g_blobs.col_r[3] = 0.98; g_blobs.col_g[3] = 0.22; g_blobs.col_b[3] = 0.18;

    /* Blob 4: Top Cooled Pool */
    g_blobs.cx[4] = 0.0;
    g_blobs.cy[4] = 1.70 - 0.06 * cos(time_sec * 0.7);
    g_blobs.cz[4] = 0.0;
    g_blobs.r[4] = 0.62;
    g_blobs.temp[4] = 0.30;
    g_blobs.col_r[4] = 0.92; g_blobs.col_g[4] = 0.12; g_blobs.col_b[4] = 0.25;

    /* Blob 5: Sinking Droplet */
    double b5_cycle = sin(time_sec * 0.70 + 3.8);
    g_blobs.cx[5] = 0.32 * cos(time_sec * 0.45);
    g_blobs.cy[5] = 0.40 - 0.50 * b5_cycle;
    g_blobs.cz[5] = -0.25 * sin(time_sec * 0.45);
    g_blobs.r[5] = 0.32;
    g_blobs.temp[5] = 0.40;
    g_blobs.col_r[5] = 0.90; g_blobs.col_g[5] = 0.15; g_blobs.col_b[5] = 0.22;

    /* Blob 6: Micro Bubble */
    double b6_cycle = sin(time_sec * 0.90 + 0.5);
    g_blobs.cx[6] = -0.22 * sin(time_sec * 0.8);
    g_blobs.cy[6] = -0.05 + 0.28 * b6_cycle;
    g_blobs.cz[6] = 0.20 * cos(time_sec * 0.8);
    g_blobs.r[6] = 0.22;
    g_blobs.temp[6] = 0.75;
    g_blobs.col_r[6] = 1.0; g_blobs.col_g[6] = 0.55; g_blobs.col_b[6] = 0.12;

    for (int i = 0; i < NUM_BLOBS; i++) {
        g_blobs.r2[i] = g_blobs.r[i] * g_blobs.r[i];
    }
}

static inline uint64_t rdtsc_fence(void) {
    uint32_t lo, hi;
    __asm__ volatile("rdtsc" : "=a"(lo), "=d"(hi));
    return ((uint64_t)hi << 32) | lo;
}

/* ========================================================================= */
/* 1. SCALAR REFERENCE RAYTRACER                                             */
/* ========================================================================= */

static void render_scalar_ray(double ox, double oy, double oz,
                              double dx, double dy, double dz,
                              unsigned char* rgb_out) {
    double nearest_t = 1e9;
    int hit_idx = -1;

    for (int i = 0; i < NUM_BLOBS; i++) {
        double oc_x = ox - g_blobs.cx[i];
        double oc_y = oy - g_blobs.cy[i];
        double oc_z = oz - g_blobs.cz[i];

        double a = dx * dx + dy * dy + dz * dz;
        double b = 2.0 * (oc_x * dx + oc_y * dy + oc_z * dz);
        double c = (oc_x * oc_x + oc_y * oc_y + oc_z * oc_z) - g_blobs.r2[i];

        double disc = b * b - 4.0 * a * c;
        if (disc >= 0.0) {
            double sq = sqrt(disc);
            double t0 = (-b - sq) / (2.0 * a);
            if (t0 > 0.001 && t0 < nearest_t) {
                nearest_t = t0;
                hit_idx = i;
            }
        }
    }

    double r, g, b;
    if (hit_idx >= 0) {
        /* Molten wax core shading with bottom halogen bulb */
        double px = ox + dx * nearest_t;
        double py = oy + dy * nearest_t;
        double pz = oz + dz * nearest_t;

        double nx = (px - g_blobs.cx[hit_idx]) / g_blobs.r[hit_idx];
        double ny = (py - g_blobs.cy[hit_idx]) / g_blobs.r[hit_idx];
        double nz = (pz - g_blobs.cz[hit_idx]) / g_blobs.r[hit_idx];

        double bulb_x = 0.0 - px;
        double bulb_y = -1.8 - py;
        double bulb_z = 0.0 - pz;
        double bulb_d = sqrt(bulb_x * bulb_x + bulb_y * bulb_y + bulb_z * bulb_z);
        double inv_bd = 1.0 / (bulb_d + 1e-4);
        bulb_x *= inv_bd; bulb_y *= inv_bd; bulb_z *= inv_bd;

        double diff = nx * bulb_x + ny * bulb_y + nz * bulb_z;
        if (diff < 0.0) diff = -diff * 0.4; // Forward scattering glow

        double atten = 1.8 / (bulb_d * bulb_d * 0.3 + 0.5);
        r = g_blobs.col_r[hit_idx] * (0.2 + diff * atten);
        g = g_blobs.col_g[hit_idx] * (0.2 + diff * atten);
        b = g_blobs.col_b[hit_idx] * (0.2 + diff * atten);
    } else {
        /* Fluid absorption backdrop */
        double t = 0.5 * (dy + 1.0);
        r = 0.03 * (1.0 - t) + 0.08 * t;
        g = 0.05 * (1.0 - t) + 0.12 * t;
        b = 0.12 * (1.0 - t) + 0.28 * t;
    }

    if (r > 1.0) r = 1.0;
    if (g > 1.0) g = 1.0;
    if (b > 1.0) b = 1.0;

    rgb_out[0] = (unsigned char)(r * 255.0 + 0.5);
    rgb_out[1] = (unsigned char)(g * 255.0 + 0.5);
    rgb_out[2] = (unsigned char)(b * 255.0 + 0.5);
}

/* ========================================================================= */
/* 2. 4-WIDE SIMD RAY PACKET TRAVERSAL (AVX2 + FMA HARDWARE VECTORIZATION)   */
/* ========================================================================= */

typedef struct {
    double ox[4], oy[4], oz[4];
    double dx[4], dy[4], dz[4];
} Ray4;

#if defined(__AVX2__)
#include <immintrin.h>

static void render_packet_4(const Ray4* packet, unsigned char* rgb_out_12b) {
    __m256d r_ox = _mm256_loadu_pd(packet->ox);
    __m256d r_oy = _mm256_loadu_pd(packet->oy);
    __m256d r_oz = _mm256_loadu_pd(packet->oz);

    __m256d r_dx = _mm256_loadu_pd(packet->dx);
    __m256d r_dy = _mm256_loadu_pd(packet->dy);
    __m256d r_dz = _mm256_loadu_pd(packet->dz);

    __m256d nearest_t = _mm256_set1_pd(1e9);
    __m256d hit_idx = _mm256_set1_pd(-1.0);

    __m256d a = _mm256_fmadd_pd(r_dz, r_dz, _mm256_fmadd_pd(r_dy, r_dy, _mm256_mul_pd(r_dx, r_dx)));
    __m256d two_a = _mm256_add_pd(a, a);
    __m256d four_a = _mm256_add_pd(two_a, two_a);

    for (int i = 0; i < NUM_BLOBS; i++) {
        __m256d scx = _mm256_set1_pd(g_blobs.cx[i]);
        __m256d scy = _mm256_set1_pd(g_blobs.cy[i]);
        __m256d scz = _mm256_set1_pd(g_blobs.cz[i]);
        __m256d sr2 = _mm256_set1_pd(g_blobs.r2[i]);
        __m256d cur_idx = _mm256_set1_pd((double)i);

        __m256d oc_x = _mm256_sub_pd(r_ox, scx);
        __m256d oc_y = _mm256_sub_pd(r_oy, scy);
        __m256d oc_z = _mm256_sub_pd(r_oz, scz);

        __m256d dot_oc_rd = _mm256_fmadd_pd(oc_z, r_dz, _mm256_fmadd_pd(oc_y, r_dy, _mm256_mul_pd(oc_x, r_dx)));
        __m256d b = _mm256_add_pd(dot_oc_rd, dot_oc_rd);

        __m256d dot_oc_oc = _mm256_fmadd_pd(oc_z, oc_z, _mm256_fmadd_pd(oc_y, oc_y, _mm256_mul_pd(oc_x, oc_x)));
        __m256d c = _mm256_sub_pd(dot_oc_oc, sr2);

        __m256d four_a_c = _mm256_mul_pd(four_a, c);
        __m256d disc = _mm256_fmsub_pd(b, b, four_a_c);

        __m256d mask_pos = _mm256_cmp_pd(disc, _mm256_setzero_pd(), _CMP_GE_OQ);
        __m256d safe_disc = _mm256_and_pd(mask_pos, disc);
        __m256d sq = _mm256_sqrt_pd(safe_disc);
        __m256d neg_b = _mm256_sub_pd(_mm256_setzero_pd(), b);
        __m256d t0 = _mm256_div_pd(_mm256_sub_pd(neg_b, sq), two_a);

        __m256d mask_gt0 = _mm256_cmp_pd(t0, _mm256_set1_pd(0.001), _CMP_GT_OQ);
        __m256d mask_near = _mm256_cmp_pd(t0, nearest_t, _CMP_LT_OQ);
        __m256d mask_hit = _mm256_and_pd(mask_pos, _mm256_and_pd(mask_gt0, mask_near));

        nearest_t = _mm256_blendv_pd(nearest_t, t0, mask_hit);
        hit_idx = _mm256_blendv_pd(hit_idx, cur_idx, mask_hit);
    }

    double t_arr[4];
    double idx_arr[4];
    _mm256_storeu_pd(t_arr, nearest_t);
    _mm256_storeu_pd(idx_arr, hit_idx);

    for (int lane = 0; lane < 4; lane++) {
        double r, g, b;
        int idx = (int)idx_arr[lane];
        if (idx >= 0) {
            double px = packet->ox[lane] + packet->dx[lane] * t_arr[lane];
            double py = packet->oy[lane] + packet->dy[lane] * t_arr[lane];
            double pz = packet->oz[lane] + packet->dz[lane] * t_arr[lane];

            double nx = (px - g_blobs.cx[idx]) / g_blobs.r[idx];
            double ny = (py - g_blobs.cy[idx]) / g_blobs.r[idx];
            double nz = (pz - g_blobs.cz[idx]) / g_blobs.r[idx];

            double bulb_x = 0.0 - px;
            double bulb_y = -1.8 - py;
            double bulb_z = 0.0 - pz;
            double bulb_d = sqrt(bulb_x * bulb_x + bulb_y * bulb_y + bulb_z * bulb_z);
            double inv_bd = 1.0 / (bulb_d + 1e-4);
            bulb_x *= inv_bd; bulb_y *= inv_bd; bulb_z *= inv_bd;

            double diff = nx * bulb_x + ny * bulb_y + nz * bulb_z;
            if (diff < 0.0) diff = -diff * 0.4;

            double atten = 1.8 / (bulb_d * bulb_d * 0.3 + 0.5);
            r = g_blobs.col_r[idx] * (0.2 + diff * atten);
            g = g_blobs.col_g[idx] * (0.2 + diff * atten);
            b = g_blobs.col_b[idx] * (0.2 + diff * atten);
        } else {
            double t = 0.5 * (packet->dy[lane] + 1.0);
            r = 0.03 * (1.0 - t) + 0.08 * t;
            g = 0.05 * (1.0 - t) + 0.12 * t;
            b = 0.12 * (1.0 - t) + 0.28 * t;
        }

        if (r > 1.0) r = 1.0;
        if (g > 1.0) g = 1.0;
        if (b > 1.0) b = 1.0;

        rgb_out_12b[lane * 3 + 0] = (unsigned char)(r * 255.0 + 0.5);
        rgb_out_12b[lane * 3 + 1] = (unsigned char)(g * 255.0 + 0.5);
        rgb_out_12b[lane * 3 + 2] = (unsigned char)(b * 255.0 + 0.5);
    }
}
#else
/* Fallback pure C unrolled 4-lane packet */
static void render_packet_4(const Ray4* packet, unsigned char* rgb_out_12b) {
    double nearest_t[4] = {1e9, 1e9, 1e9, 1e9};
    int hit_idx[4] = {-1, -1, -1, -1};

    for (int i = 0; i < NUM_BLOBS; i++) {
        double cx = g_blobs.cx[i];
        double cy = g_blobs.cy[i];
        double cz = g_blobs.cz[i];
        double r2 = g_blobs.r2[i];

        for (int lane = 0; lane < 4; lane++) {
            double oc_x = packet->ox[lane] - cx;
            double oc_y = packet->oy[lane] - cy;
            double oc_z = packet->oz[lane] - cz;

            double dx = packet->dx[lane];
            double dy = packet->dy[lane];
            double dz = packet->dz[lane];

            double a = dx * dx + dy * dy + dz * dz;
            double b = 2.0 * (oc_x * dx + oc_y * dy + oc_z * dz);
            double c = (oc_x * oc_x + oc_y * oc_y + oc_z * oc_z) - r2;

            double disc = b * b - 4.0 * a * c;
            if (disc >= 0.0) {
                double sq = sqrt(disc);
                double t0 = (-b - sq) / (2.0 * a);
                if (t0 > 0.001 && t0 < nearest_t[lane]) {
                    nearest_t[lane] = t0;
                    hit_idx[lane] = i;
                }
            }
        }
    }

    for (int lane = 0; lane < 4; lane++) {
        double r, g, b;
        int idx = hit_idx[lane];
        if (idx >= 0) {
            double px = packet->ox[lane] + packet->dx[lane] * nearest_t[lane];
            double py = packet->oy[lane] + packet->dy[lane] * nearest_t[lane];
            double pz = packet->oz[lane] + packet->dz[lane] * nearest_t[lane];

            double nx = (px - g_blobs.cx[idx]) / g_blobs.r[idx];
            double ny = (py - g_blobs.cy[idx]) / g_blobs.r[idx];
            double nz = (pz - g_blobs.cz[idx]) / g_blobs.r[idx];

            double bulb_x = 0.0 - px;
            double bulb_y = -1.8 - py;
            double bulb_z = 0.0 - pz;
            double bulb_d = sqrt(bulb_x * bulb_x + bulb_y * bulb_y + bulb_z * bulb_z);
            double inv_bd = 1.0 / (bulb_d + 1e-4);
            bulb_x *= inv_bd; bulb_y *= inv_bd; bulb_z *= inv_bd;

            double diff = nx * bulb_x + ny * bulb_y + nz * bulb_z;
            if (diff < 0.0) diff = -diff * 0.4;

            double atten = 1.8 / (bulb_d * bulb_d * 0.3 + 0.5);
            r = g_blobs.col_r[idx] * (0.2 + diff * atten);
            g = g_blobs.col_g[idx] * (0.2 + diff * atten);
            b = g_blobs.col_b[idx] * (0.2 + diff * atten);
        } else {
            double t = 0.5 * (packet->dy[lane] + 1.0);
            r = 0.03 * (1.0 - t) + 0.08 * t;
            g = 0.05 * (1.0 - t) + 0.12 * t;
            b = 0.12 * (1.0 - t) + 0.28 * t;
        }

        if (r > 1.0) r = 1.0;
        if (g > 1.0) g = 1.0;
        if (b > 1.0) b = 1.0;

        rgb_out_12b[lane * 3 + 0] = (unsigned char)(r * 255.0 + 0.5);
        rgb_out_12b[lane * 3 + 1] = (unsigned char)(g * 255.0 + 0.5);
        rgb_out_12b[lane * 3 + 2] = (unsigned char)(b * 255.0 + 0.5);
    }
}
#endif

/* ========================================================================= */
/* BENCHMARK HARNESS & VERIFICATION                                          */
/* ========================================================================= */

int main(int argc, char** argv) {
    int total_pixels = WIDTH * HEIGHT;
    printf("========================================================================\n");
    printf("   ⚡ ZCC 4-WIDE SIMD RAY PACKET BENCHMARK & BIT-PARITY AUDIT\n");
    printf("========================================================================\n");
    printf("  • Frame Resolution: %dx%d (%d primary rays)\n", WIDTH, HEIGHT, total_pixels);
    printf("  • Scene Complexity: %d dynamic convective wax blobs\n", NUM_BLOBS);

    init_simd_blobs(3.2);

    unsigned char* scalar_buf = (unsigned char*)malloc(total_pixels * 3);
    unsigned char* packet_buf = (unsigned char*)malloc(total_pixels * 3);

    double* dir_x = (double*)malloc(total_pixels * sizeof(double));
    double* dir_y = (double*)malloc(total_pixels * sizeof(double));
    double* dir_z = (double*)malloc(total_pixels * sizeof(double));

    /* Precompute camera rays */
    double aspect = (double)WIDTH / (double)HEIGHT;
    double fov_scale = 0.58;
    for (int y = 0; y < HEIGHT; y++) {
        for (int x = 0; x < WIDTH; x++) {
            int idx = y * WIDTH + x;
            double u = (2.0 * ((double)x + 0.5) / (double)WIDTH - 1.0) * aspect * fov_scale;
            double v = (1.0 - 2.0 * ((double)y + 0.5) / (double)HEIGHT) * fov_scale;
            double len = sqrt(u * u + v * v + 1.0);
            dir_x[idx] = u / len;
            dir_y[idx] = v / len;
            dir_z[idx] = -1.0 / len;
        }
    }

    /* 1. SCALAR TIMED BENCHMARK */
    uint64_t c0_scalar = rdtsc_fence();
    for (int i = 0; i < total_pixels; i++) {
        render_scalar_ray(0.0, 0.2, 5.0, dir_x[i], dir_y[i], dir_z[i], &scalar_buf[i * 3]);
    }
    uint64_t c1_scalar = rdtsc_fence();
    uint64_t cycles_scalar = c1_scalar - c0_scalar;

    /* 2. 4-WIDE SIMD PACKET TIMED BENCHMARK */
    uint64_t c0_packet = rdtsc_fence();
    for (int i = 0; i < total_pixels; i += 4) {
        Ray4 r4;
        for (int l = 0; l < 4; l++) {
            r4.ox[l] = 0.0;
            r4.oy[l] = 0.2;
            r4.oz[l] = 5.0;
            r4.dx[l] = dir_x[i + l];
            r4.dy[l] = dir_y[i + l];
            r4.dz[l] = dir_z[i + l];
        }
        render_packet_4(&r4, &packet_buf[i * 3]);
    }
    uint64_t c1_packet = rdtsc_fence();
    uint64_t cycles_packet = c1_packet - c0_packet;

    /* 3. PARITY VERIFICATION (Rule NV-1 / EF-2) */
    int mismatches = 0;
    for (int i = 0; i < total_pixels * 3; i++) {
        if (scalar_buf[i] != packet_buf[i]) mismatches++;
    }

    double speedup = (double)cycles_scalar / (double)cycles_packet;
    double cyc_per_ray_scalar = (double)cycles_scalar / (double)total_pixels;
    double cyc_per_ray_packet = (double)cycles_packet / (double)total_pixels;

    printf("  • Scalar Path:   %lu cycles (%.2f cyc/ray)\n", cycles_scalar, cyc_per_ray_scalar);
    printf("  • Packet Path:   %lu cycles (%.2f cyc/ray)\n", cycles_packet, cyc_per_ray_packet);
    printf("  • Speedup:       %.2fx wall speedup\n", speedup);
    printf("  • Parity Check:  %d mismatches out of %d bytes [%s]\n",
           mismatches, total_pixels * 3, (mismatches == 0) ? "PASS: BIT-EXACT MATCH" : "FAIL");

    /* Export verification receipt */
    FILE* fp = fopen("/tmp/lavalamp_simd_receipt.txt", "w");
    if (fp) {
        fprintf(fp, "WORKLOAD: 480x600 7 BLOBS\n");
        fprintf(fp, "SCALAR_CYCLES: %lu\n", cycles_scalar);
        fprintf(fp, "PACKET_CYCLES: %lu\n", cycles_packet);
        fprintf(fp, "SPEEDUP: %.3fx\n", speedup);
        fprintf(fp, "MISMATCHES: %d\n", mismatches);
        fprintf(fp, "VERDICT: %s\n", (mismatches == 0) ? "PASS" : "FAIL");
        fclose(fp);
    }

    free(scalar_buf);
    free(packet_buf);
    free(dir_x);
    free(dir_y);
    free(dir_z);

    if (mismatches > 0) return 1;
    printf("========================================================================\n");
    return 0;
}
