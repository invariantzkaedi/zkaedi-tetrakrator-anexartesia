/* zcc_spectral.h — ZCC ARISTON OMEGA: Spectral Analysis Module */
#ifndef ZCC_SPECTRAL_H
#define ZCC_SPECTRAL_H

#include "zcc_status.h"

zcc_status zcc_fft_radix2(double *re, double *im, int n, int inverse);
zcc_status zcc_spectral_energy(const double *re, const double *im, int n, double *out_energy);
zcc_status zcc_spectral_anomaly_score(const double *re, const double *im, int n, double *out_score);

#endif /* ZCC_SPECTRAL_H */
