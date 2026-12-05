# ZCC ARISTON Ω Portable Scientific SDK

A freestanding C99 scientific computing SDK covering complex analysis, nonlinear dynamics, spectral FFT, unitary Schrödinger propagation, Volterra reservoir learning, dense/CSR linear algebra, adaptive quadrature, adaptive RK4 ODE integration, and forward-mode dual-number automatic differentiation.

## Directory Layout
- `sdk/include/` — Public C99 headers (`zcc_ariston.h` umbrella + per-module headers)
- `sdk/src/` — C99 implementations + native qualification driver + freestanding WASM32 wrapper

## Native Build (GCC / Clang / ZCC)
```sh
gcc -O2 -std=c99 -Isdk/include sdk/src/zcc_complex.c sdk/src/zcc_dynamics.c \
    sdk/src/zcc_spectral.c sdk/src/zcc_physics_volterra.c \
    sdk/src/zcc_linalg_ode_autodiff.c sdk/src/zcc_ariston_driver.c -o ariston_bin -lm
```

## Freestanding WASM32 Build (`0` external imports)
```sh
zcc.exe --target=wasm32 -Isdk/include sdk/src/zcc_ariston_wasm.c -o sdk/zcc_ariston.wasm
```
