#ifndef ZKAEDI_HAMILTONIAN_H
#define ZKAEDI_HAMILTONIAN_H

#include <stdbool.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define ZKAEDI_HAM_MAX_LAG 256U

typedef struct {
    double h_base;
    double eta;
    double gamma;
    double beta;
    double sigma;
    uint32_t tau_steps;
    uint64_t seed;
} ZkaediHamiltonianParams;

typedef struct {
    double history[ZKAEDI_HAM_MAX_LAG];
    uint32_t head;
    uint32_t count;
    uint64_t step_index;
    uint64_t rng_state;
    double current_h;
    int has_spare_gauss;
    double spare_gauss;
} ZkaediHamiltonianState;

typedef struct {
    double q;
    double p;
    double initial_energy;
    double final_energy;
    double energy_drift;
    bool drift_ok;
} ZkaediYoshidaResult;

bool zkaedi_hamiltonian_init(
    ZkaediHamiltonianState *state,
    const ZkaediHamiltonianParams *params
);

bool zkaedi_hamiltonian_step(
    ZkaediHamiltonianState *state,
    const ZkaediHamiltonianParams *params,
    double *out_h
);

typedef double (*ZkaediPotentialFn)(double q, void *ctx);
typedef double (*ZkaediGradFn)(double q, void *ctx);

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
);

#ifdef __cplusplus
}
#endif

#endif /* ZKAEDI_HAMILTONIAN_H */
