/* ========================================================================= */
/* ZCC NATIVE C KERNEL: ZKAEDI PRIME 11-DIMENSIONAL HAMILTONIAN FIELD DYNAMICS */
/* ========================================================================= */
/* File: src/shaders/squozen_field.c                                         */
/* Mission: Canonical C definition of the Recursive Hamiltonian Field       */
/*          compiled via ZCC to WebGPU WGSL for 120 FPS Silicon Execution.   */
/*                                                                           */
/* Canonical Equation:                                                       */
/*   H_t(x,y) = H_base(x,y)                                                  */
/*            + eta * H_(t-1)(x,y) * sigmoid(gamma * H_(t-1)(x,y))           */
/*            + eps * N(0, 1 + beta * |H_(t-1)(x,y)|)                        */
/*                                                                           */
/* Two-Regime Constraint:                                                    */
/*   One equation, two regimes: eta shapes fields; scars + eps navigate.     */
/*   Departure event: H_base[x,y] += kick                                    */
/*                                                                           */
/* Defaults: eta=0.4, gamma=0.3, beta=0.1, eps=0.05, kick=2.0                 */
/* ========================================================================= */

#include <math.h>
#include <stdint.h>
#include <stdbool.h>

#define PRIME_ETA   0.4000f
#define PRIME_GAMMA 0.3000f
#define PRIME_BETA  0.1000f
#define PRIME_EPS   0.0500f
#define PRIME_KICK  2.0000f

/* PCG Hash for deterministic parallel random number generation */
static inline uint32_t zcc_pcg_hash(uint32_t input) {
    uint32_t state = input * 747796405u + 2891336453u;
    uint32_t word = ((state >> ((state >> 28u) + 4u)) ^ state) * 277803737u;
    return (word >> 22u) ^ word;
}

static inline float zcc_rand_f32(uint32_t seed) {
    return (float)zcc_pcg_hash(seed) * (1.0f / 4294967296.0f);
}

/* Box-Muller Gaussian Normal Distribution N(0, 1) */
static inline float zcc_gaussian_rng(uint32_t seed) {
    float u1 = zcc_rand_f32(seed);
    if (u1 < 1e-7f) u1 = 1e-7f;
    float u2 = zcc_rand_f32(seed + 1013904223u);
    return sqrtf(-2.0f * logf(u1)) * cosf(6.28318530718f * u2);
}

static inline float zcc_sigmoid_activation(float z) {
    return 1.0f / (1.0f + expf(-z));
}

/* 11-Dimensional Multi-Objective Metric Projections */
typedef struct {
    float coherence;     /* Phase alignment of field gradients */
    float diversity;     /* Spatial entropy of local extrema */
    float actionability; /* Gradient steepness towards target sink */
    float ftle;          /* Finite-Time Lyapunov Exponent (chaos diagnostic) */
} prime_11d_telemetry_t;

/**
 * @brief Evaluates a single lattice cell step of the canonical Hamiltonian field.
 */
void squozen_hamiltonian_step(
    float *h_base,
    const float *h_prev,
    float *h_curr,
    uint32_t x,
    uint32_t y,
    uint32_t width,
    uint32_t step,
    bool kick_active,
    uint32_t kick_x,
    uint32_t kick_y
) {
    uint32_t idx = y * width + x;

    /* Departure Event (Scars navigation) */
    if (kick_active && x == kick_x && y == kick_y) {
        h_base[idx] += PRIME_KICK;
    }

    float base = h_base[idx];
    float prev = h_prev[idx];

    /* 1. Recursive Field Shaping: eta * H_(t-1) * sigmoid(gamma * H_(t-1)) */
    float sig = zcc_sigmoid_activation(PRIME_GAMMA * prev);
    float shaping = PRIME_ETA * prev * sig;

    /* 2. Exploration Noise: eps * N(0, 1 + beta * |H_(t-1)|) */
    uint32_t seed = idx ^ (step * 1664525u);
    float z_norm = zcc_gaussian_rng(seed);
    float std_dev = sqrtf(1.0f + PRIME_BETA * fabsf(prev));
    float noise = PRIME_EPS * std_dev * z_norm;

    /* 3. Next State Evaluation */
    h_curr[idx] = base + shaping + noise;
}
