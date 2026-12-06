#include "include/zkaedi_hamiltonian.h"

#include <math.h>
#include <stddef.h>

#ifndef M_PI
#define M_PI 3.14159265358979323846
#endif

static uint64_t splitmix64_next(uint64_t *state) {
    uint64_t z = (*state += 0x9E3779B97F4A7C15ULL);
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
    return z ^ (z >> 31);
}

static double uniform01_open(uint64_t *state) {
    /* Map 53 random bits into (0, 1] so log() in Box-Muller never sees 0.0 */
    uint64_t u = splitmix64_next(state) >> 11;
    return ((double)u + 0.5) / 9007199254740992.0;
}

static double sample_standard_normal(ZkaediHamiltonianState *st) {
    if (st->has_spare_gauss) {
        st->has_spare_gauss = 0;
        return st->spare_gauss;
    }
    double u1 = uniform01_open(&st->rng_state);
    double u2 = uniform01_open(&st->rng_state);
    double mag = sqrt(-2.0 * log(u1));
    double angle = 2.0 * M_PI * u2;
    st->spare_gauss = mag * sin(angle);
    st->has_spare_gauss = 1;
    return mag * cos(angle);
}

static double safe_sigmoid(double x, double gamma) {
    double z = -gamma * x;
    if (z > 500.0) {
        return 0.0;
    }
    if (z < -500.0) {
        return 1.0;
    }
    return 1.0 / (1.0 + exp(z));
}

bool zkaedi_hamiltonian_init(
    ZkaediHamiltonianState *state,
    const ZkaediHamiltonianParams *params
) {
    if (!state || !params) {
        return false;
    }
    if (!isfinite(params->h_base) || !isfinite(params->eta) ||
        !isfinite(params->gamma) || !isfinite(params->beta) ||
        !isfinite(params->sigma) || params->beta < 0.0 || params->sigma < 0.0) {
        return false;
    }
    if (params->tau_steps >= ZKAEDI_HAM_MAX_LAG) {
        return false;
    }

    for (uint32_t i = 0; i < ZKAEDI_HAM_MAX_LAG; i++) {
        state->history[i] = params->h_base;
    }
    state->head = 0;
    state->count = 1;
    state->step_index = 0;
    state->rng_state = params->seed ? params->seed : 0x5A4B414544493031ULL;
    state->current_h = params->h_base;
    state->has_spare_gauss = 0;
    state->spare_gauss = 0.0;
    return true;
}

bool zkaedi_hamiltonian_step(
    ZkaediHamiltonianState *state,
    const ZkaediHamiltonianParams *params,
    double *out_h
) {
    if (!state || !params) {
        return false;
    }
    if (params->tau_steps >= ZKAEDI_HAM_MAX_LAG || state->count == 0) {
        return false;
    }

    /* Ring-buffered delayed lookup: tau_steps == 0 uses H_{t-1}, tau > 0 uses H(t - tau) */
    uint32_t lag = params->tau_steps;
    uint32_t effective_lag = (lag < state->count) ? lag : (state->count - 1U);
    uint32_t idx = (state->head + ZKAEDI_HAM_MAX_LAG - effective_lag) % ZKAEDI_HAM_MAX_LAG;
    double h_delayed = state->history[idx];
    double h_prev = state->history[state->head];

    if (!isfinite(h_delayed) || !isfinite(h_prev)) {
        return false;
    }

    double sig = safe_sigmoid(h_delayed, params->gamma);
    double noise = 0.0;
    if (params->sigma > 0.0) {
        /* Standardized linear-variance scaling: sigma * sqrt(1 + beta * |H|) */
        double std_scale = params->sigma * sqrt(1.0 + params->beta * fabs(h_delayed));
        noise = std_scale * sample_standard_normal(state);
    }

    double h_next = params->h_base + params->eta * h_delayed * sig + noise;
    if (!isfinite(h_next)) {
        return false;
    }

    state->head = (state->head + 1U) % ZKAEDI_HAM_MAX_LAG;
    state->history[state->head] = h_next;
    if (state->count < ZKAEDI_HAM_MAX_LAG) {
        state->count++;
    }
    state->step_index++;
    state->current_h = h_next;

    if (out_h) {
        *out_h = h_next;
    }
    return true;
}

bool zkaedi_yoshida4_evolve(
    double q0,
    double p0,
    double dt,
    uint32_t steps,
    ZkaediPotentialFn potential_fn,
    ZkaediGradFn grad_fn,
    void *ctx,
    double max_drift,
    ZkaediYoshidaResult *out_result
) {
    if (!potential_fn || !grad_fn || !out_result) {
        return false;
    }
    if (!isfinite(q0) || !isfinite(p0) || !isfinite(dt) || !isfinite(max_drift) || max_drift < 0.0) {
        return false;
    }

    const double c_third = cbrt(2.0);
    const double w1 = 1.0 / (2.0 - c_third);
    const double w0 = -c_third / (2.0 - c_third);

    const double c[4] = {
        w1 * 0.5,
        (w1 + w0) * 0.5,
        (w1 + w0) * 0.5,
        w1 * 0.5
    };
    const double d[4] = { w1, w0, w1, 0.0 };

    double q = q0;
    double p = p0;
    double e0 = 0.5 * p * p + potential_fn(q, ctx);
    if (!isfinite(e0)) {
        return false;
    }

    for (uint32_t s = 0; s < steps; s++) {
        for (int k = 0; k < 4; k++) {
            q += c[k] * p * dt;
            if (!isfinite(q)) {
                return false;
            }
            if (d[k] != 0.0) {
                double grad = grad_fn(q, ctx);
                if (!isfinite(grad)) {
                    return false;
                }
                p += d[k] * (-grad) * dt;
                if (!isfinite(p)) {
                    return false;
                }
            }
        }
    }

    double ef = 0.5 * p * p + potential_fn(q, ctx);
    double drift = fabs(ef - e0);
    out_result->q = q;
    out_result->p = p;
    out_result->initial_energy = e0;
    out_result->final_energy = ef;
    out_result->energy_drift = drift;
    out_result->drift_ok = isfinite(ef) && isfinite(drift) && (drift <= max_drift);
    return isfinite(ef) && isfinite(drift);
}
