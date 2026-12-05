/* zcc_dynamics.h — ZCC ARISTON OMEGA: Dynamics & Golden Harmonic Module */
#ifndef ZCC_DYNAMICS_H
#define ZCC_DYNAMICS_H

#include "zcc_complex.h"

typedef struct {
    int n_components;
    const double *amplitudes;
    const double *frequencies;
    const double *phases;
    const double *exp_coeffs;
    const double *decay_rates;
    double alpha0;
    double alpha1;
    double alpha2;
    double eta;
    double gamma;
} zcc_hyper_params;

zcc_status zcc_hyper_signal_real(
    const zcc_hyper_params *p, double t, double delayed_h, double *out_val
);
zcc_status zcc_hyper_signal_complex(
    const zcc_hyper_params *p, const zcc_c64 *z, zcc_c64 *out
);
zcc_status zcc_golden_harmonic_eval(
    int n_modes, double f0, const double *amps, const double *phases,
    const double *decays, double t, double *out_val
);

#endif /* ZCC_DYNAMICS_H */
