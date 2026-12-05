/* zcc_physics_volterra.h — ZCC ARISTON OMEGA: Physics & Reservoir Module */
#ifndef ZCC_PHYSICS_VOLTERRA_H
#define ZCC_PHYSICS_VOLTERRA_H

#include "zcc_status.h"

#define ZCC_SCHROD_MAX_N 64
#define ZCC_VOLTERRA_MAX_FEAT 64

zcc_status zcc_state_norm_sq(const double *psi_re, const double *psi_im, int n_sites, double *out_norm_sq);
zcc_status zcc_schrodinger_cayley_step(double *psi_re, double *psi_im, const double *V, int n_sites, double J, double dt);
zcc_status zcc_volterra_deg2_dim(int n_taps, int *out_dim);
zcc_status zcc_volterra_deg2_features(const double *taps, int n_taps, double *out_feat, int out_cap);
zcc_status zcc_ridge_fit(const double *X, const double *y, int n_samples, int feat_dim, double lam, double *out_w);
zcc_status zcc_ridge_predict(const double *x_row, const double *w, int feat_dim, double *out_pred);

#endif /* ZCC_PHYSICS_VOLTERRA_H */
