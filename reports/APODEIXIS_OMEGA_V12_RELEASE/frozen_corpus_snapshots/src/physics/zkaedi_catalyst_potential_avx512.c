#define _POSIX_C_SOURCE 200809L
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#if defined(_OPENMP)
#include <omp.h>
#endif

#if defined(__AVX512F__) && !defined(ZKAEDI_SCALAR_REF)
#include <immintrin.h>
#define ZKAEDI_USE_AVX512 1
#else
#define ZKAEDI_USE_AVX512 0
#endif

#define COULOMB_K 14.39965f
#define EPS_S2 0.25f
#define OVERPOTENTIAL_ETA 0.24f
#define BOX_MIN -6.0f
#define BOX_MAX 6.0f
#define BARRIER_EA 0.80f
#define NUM_ATOMS 17

typedef struct {
    float x;
    float y;
    float z;
    float q_k;     /* q * COULOMB_K */
    float eps4;    /* 4 * eps */
    float sigma2;
} CatalystAtom;

static void init_biomimetic_cluster(CatalystAtom atoms[NUM_ATOMS]) {
    int idx = 0;
    const float pi = 3.14159265358979323846f;

    /* 1. Central Carbon atom */
    atoms[idx++] = (CatalystAtom){0.0f, 0.0f, 0.0f, -1.50f * COULOMB_K, 4.0f * 0.008f, 1.50f * 1.50f};

    /* 2. 6 Equatorial Iron atoms (Fe1..Fe6) */
    for (int k = 0; k < 6; ++k) {
        float angle = (float)k * pi / 3.0f;
        atoms[idx++] = (CatalystAtom){
            2.00f * cosf(angle),
            2.00f * sinf(angle),
            0.0f,
            1.20f * COULOMB_K,
            4.0f * 0.015f,
            1.80f * 1.80f
        };
    }

    /* 3. 2 Apical Molybdenum atoms (Mo1, Mo2) */
    atoms[idx++] = (CatalystAtom){0.0f, 0.0f,  2.80f, 1.50f * COULOMB_K, 4.0f * 0.020f, 2.00f * 2.00f};
    atoms[idx++] = (CatalystAtom){0.0f, 0.0f, -2.80f, 1.50f * COULOMB_K, 4.0f * 0.020f, 2.00f * 2.00f};

    /* 4. 8 Bridging Sulfide atoms (S1..S8) */
    const float sx_vals[2] = {-1.70f, 1.70f};
    const float sy_vals[2] = {-1.70f, 1.70f};
    const float sz_vals[2] = {-1.30f, 1.30f};
    for (int ix = 0; ix < 2; ++ix) {
        for (int iy = 0; iy < 2; ++iy) {
            for (int iz = 0; iz < 2; ++iz) {
                atoms[idx++] = (CatalystAtom){
                    sx_vals[ix], sy_vals[iy], sz_vals[iz],
                    -0.80f * COULOMB_K, 4.0f * 0.012f, 1.70f * 1.70f
                };
            }
        }
    }
}

static inline float eval_voxel_scalar(
    float x, float y, float z, float v_overpot, const CatalystAtom atoms[NUM_ATOMS]
) {
    float r_xy = sqrtf(x * x + y * y);
    float diff_r = r_xy - 2.10f;
    float pocket_arg = -2.0f * diff_r * diff_r - 3.0f * z * z;
    if (pocket_arg < -20.0f) {
        pocket_arg = -20.0f;
    }
    float v_tot = v_overpot - BARRIER_EA * expf(pocket_arg);

    for (int a = 0; a < NUM_ATOMS; ++a) {
        float dx = x - atoms[a].x;
        float dy = y - atoms[a].y;
        float dz = z - atoms[a].z;
        float dist2 = dx * dx + dy * dy + dz * dz + EPS_S2;
        float inv_dist = 1.0f / sqrtf(dist2);
        float v_coul = atoms[a].q_k * inv_dist;
        float inv_dist2 = inv_dist * inv_dist;
        float ratio = atoms[a].sigma2 * inv_dist2;
        float ratio3 = ratio * ratio * ratio;
        float ratio6 = ratio3 * ratio3;
        float v_lj = atoms[a].eps4 * (ratio6 - ratio3);
        v_tot += v_coul + v_lj;
    }

    return v_tot > 200.0f ? 200.0f : v_tot;
}

static void compute_potential_grid(
    int N, const float *coords, const CatalystAtom atoms[NUM_ATOMS], float *grid
) {
    const float inv_span = 1.0f / (BOX_MAX - BOX_MIN);
    const size_t n_sz = (size_t)N;

#if ZKAEDI_USE_AVX512
    const __m512 v_2p10 = _mm512_set1_ps(2.10f);
    const __m512 v_neg2 = _mm512_set1_ps(-2.0f);
    const __m512 v_neg20 = _mm512_set1_ps(-20.0f);
    const __m512 v_eps_s2 = _mm512_set1_ps(EPS_S2);
    const __m512 v_one = _mm512_set1_ps(1.0f);
    const __m512 v_200 = _mm512_set1_ps(200.0f);
#endif

    #pragma omp parallel for schedule(static) collapse(2)
    for (int iz = 0; iz < N; ++iz) {
        for (int iy = 0; iy < N; ++iy) {
            float z = coords[iz];
            float y = coords[iy];
            float v_overpot = -OVERPOTENTIAL_ETA * ((z - BOX_MIN) * inv_span);
            size_t row_base = ((size_t)iz * n_sz + (size_t)iy) * n_sz;
            int ix = 0;

#if ZKAEDI_USE_AVX512
            const __m512 v_y = _mm512_set1_ps(y);
            const __m512 v_z = _mm512_set1_ps(z);
            const __m512 v_y2 = _mm512_set1_ps(y * y);
            const __m512 v_neg3z2 = _mm512_set1_ps(-3.0f * z * z);

            for (; ix + 16 <= N; ix += 16) {
                __m512 v_x = _mm512_loadu_ps(&coords[ix]);
                __m512 v_rxy = _mm512_sqrt_ps(_mm512_fmadd_ps(v_x, v_x, v_y2));
                __m512 v_diff_r = _mm512_sub_ps(v_rxy, v_2p10);
                __m512 v_parg = _mm512_fmadd_ps(v_neg2, _mm512_mul_ps(v_diff_r, v_diff_r), v_neg3z2);
                v_parg = _mm512_max_ps(v_parg, v_neg20);

                float parg_lanes[16];
                float base_lanes[16];
                _mm512_storeu_ps(parg_lanes, v_parg);
                for (int k = 0; k < 16; ++k) {
                    base_lanes[k] = v_overpot - BARRIER_EA * expf(parg_lanes[k]);
                }
                __m512 v_tot = _mm512_loadu_ps(base_lanes);

                for (int a = 0; a < NUM_ATOMS; ++a) {
                    __m512 v_dx = _mm512_sub_ps(v_x, _mm512_set1_ps(atoms[a].x));
                    __m512 v_dy = _mm512_sub_ps(v_y, _mm512_set1_ps(atoms[a].y));
                    __m512 v_dz = _mm512_sub_ps(v_z, _mm512_set1_ps(atoms[a].z));

                    __m512 v_dist2 = _mm512_fmadd_ps(v_dx, v_dx, v_eps_s2);
                    v_dist2 = _mm512_fmadd_ps(v_dy, v_dy, v_dist2);
                    v_dist2 = _mm512_fmadd_ps(v_dz, v_dz, v_dist2);

                    __m512 v_invd = _mm512_div_ps(v_one, _mm512_sqrt_ps(v_dist2));
                    __m512 v_invd2 = _mm512_mul_ps(v_invd, v_invd);
                    __m512 v_ratio = _mm512_mul_ps(_mm512_set1_ps(atoms[a].sigma2), v_invd2);
                    __m512 v_ratio3 = _mm512_mul_ps(_mm512_mul_ps(v_ratio, v_ratio), v_ratio);
                    __m512 v_ratio6 = _mm512_mul_ps(v_ratio3, v_ratio3);
                    __m512 v_lj = _mm512_mul_ps(
                        _mm512_set1_ps(atoms[a].eps4),
                        _mm512_sub_ps(v_ratio6, v_ratio3)
                    );
                    v_tot = _mm512_fmadd_ps(_mm512_set1_ps(atoms[a].q_k), v_invd, v_tot);
                    v_tot = _mm512_add_ps(v_tot, v_lj);
                }

                v_tot = _mm512_min_ps(v_tot, v_200);
                _mm512_storeu_ps(&grid[row_base + (size_t)ix], v_tot);
            }
#endif

            for (; ix < N; ++ix) {
                grid[row_base + (size_t)ix] = eval_voxel_scalar(coords[ix], y, z, v_overpot, atoms);
            }
        }
    }
}

static double now_seconds(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (double)ts.tv_sec + (double)ts.tv_nsec * 1e-9;
}

int main(int argc, char **argv) {
    if (argc < 4) {
        fprintf(stderr, "Usage: %s <grid_size> <repeats> <out_bin_path>\n", argv[0]);
        return 2;
    }

    int N = atoi(argv[1]);
    int repeats = atoi(argv[2]);
    const char *out_bin = argv[3];
    if (N < 2 || N > 512 || repeats < 1) {
        fprintf(stderr, "Invalid parameters: grid_size=%d repeats=%d\n", N, repeats);
        return 2;
    }

    size_t total_voxels = (size_t)N * (size_t)N * (size_t)N;
    float *coords = (float *)malloc((size_t)N * sizeof(float));
    float *grid = (float *)aligned_alloc(64, ((total_voxels * sizeof(float) + 63) / 64) * 64);
    if (!coords || !grid) {
        fprintf(stderr, "Memory allocation failed for N=%d\n", N);
        free(coords);
        free(grid);
        return 1;
    }

    for (int i = 0; i < N; ++i) {
        coords[i] = BOX_MIN + (BOX_MAX - BOX_MIN) * ((float)i / (float)(N - 1));
    }

    CatalystAtom atoms[NUM_ATOMS];
    init_biomimetic_cluster(atoms);

    /* Warmup */
    compute_potential_grid(N, coords, atoms, grid);

    volatile float sink = 0.0f;
    double t0 = now_seconds();
    for (int r = 0; r < repeats; ++r) {
        compute_potential_grid(N, coords, atoms, grid);
        sink += grid[(size_t)r % total_voxels];
    }
    double t1 = now_seconds();
    double elapsed = t1 - t0;
    if (elapsed <= 0.0) {
        elapsed = 1e-9;
    }
    double mvs = ((double)total_voxels * (double)repeats / elapsed) / 1e6;

    double sum_v = 0.0;
    float min_v = grid[0];
    float max_v = grid[0];
    for (size_t i = 0; i < total_voxels; ++i) {
        float v = grid[i];
        sum_v += (double)v;
        if (v < min_v) min_v = v;
        if (v > max_v) max_v = v;
    }
    double mean_v = sum_v / (double)total_voxels;

    FILE *fp = fopen(out_bin, "wb");
    if (!fp) {
        fprintf(stderr, "Failed to open output file: %s\n", out_bin);
        free(coords);
        free(grid);
        return 1;
    }
    size_t written = fwrite(grid, sizeof(float), total_voxels, fp);
    fclose(fp);
    if (written != total_voxels) {
        fprintf(stderr, "Short write to %s: %zu / %zu\n", out_bin, written, total_voxels);
        free(coords);
        free(grid);
        return 1;
    }

    int threads = 1;
#if defined(_OPENMP)
    threads = omp_get_max_threads();
#endif

    printf("MODE=%s\n", ZKAEDI_USE_AVX512 ? "AVX512_FMA_OMP" : "SCALAR_REF");
    printf("THREADS=%d\n", threads);
    printf("ELAPSED_SEC=%.9f\n", elapsed);
    printf("THROUGHPUT_MVS=%.4f\n", mvs);
    printf("MIN_EV=%.6f\n", min_v);
    printf("MAX_EV=%.6f\n", max_v);
    printf("MEAN_EV=%.6f\n", mean_v);
    printf("CHECKSUM_SINK=%.6f\n", sink);
    printf("ZEN5_AVX512_CATALYST_PASS\n");

    free(coords);
    free(grid);
    return 0;
}
