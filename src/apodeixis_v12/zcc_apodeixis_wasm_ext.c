/* zcc_apodeixis_wasm_ext.c — ZKAEDI APODEIXIS v12.0.0 Freestanding C99 -> WASM32 Kernels.
 * Zero external imports; pure scalar IEEE-754 double kernels compiled directly with zcc.exe --target=wasm32.
 */

static double v12_fabs(double x) { return x < 0.0 ? -x : x; }

static double v12_sqrt(double x) {
    double g;
    int i;
    if (x <= 0.0) return 0.0;
    g = x > 1.0 ? x * 0.5 : 1.0;
    for (i = 0; i < 40; i = i + 1) {
        g = 0.5 * (g + x / g);
    }
    return g;
}

static double v12_exp(double x) {
    double term = 1.0;
    double sum = 1.0;
    double absx = v12_fabs(x);
    int k;
    for (k = 1; k <= 36; k = k + 1) {
        term = term * absx / (double)k;
        sum = sum + term;
    }
    return x < 0.0 ? (1.0 / sum) : sum;
}

static double v12_sin(double x) {
    double pi2 = 6.28318530717958647692;
    double term;
    double sum;
    double x2;
    int k;
    while (x > 3.14159265358979323846) x = x - pi2;
    while (x < -3.14159265358979323846) x = x + pi2;
    term = x;
    sum = x;
    x2 = x * x;
    for (k = 1; k <= 16; k = k + 1) {
        term = -term * x2 / ((double)(2 * k) * (double)(2 * k + 1));
        sum = sum + term;
    }
    return sum;
}

/* 1. Composite Simpson quadrature of exp(-k*x) * sin(x) over [a, b] with 128 subintervals */
double v12_quad_exp_sin(double k, double a, double b) {
    int n = 128;
    double h = (b - a) / (double)n;
    double s = v12_exp(-k * a) * v12_sin(a) + v12_exp(-k * b) * v12_sin(b);
    int i;
    for (i = 1; i < n; i = i + 1) {
        double x = a + h * (double)i;
        double fx = v12_exp(-k * x) * v12_sin(x);
        double w = (i % 2 == 1) ? 4.0 : 2.0;
        s = s + w * fx;
    }
    return s * (h / 3.0);
}

/* 2. 2x2 symmetric Jacobi eigenvalues for [[a, b], [b, d]] */
double v12_eig2_l1(double a, double b, double d) {
    double tr = a + d;
    double diff = a - d;
    double disc = v12_sqrt(diff * diff + 4.0 * b * b);
    return 0.5 * (tr + disc);
}

double v12_eig2_l2(double a, double b, double d) {
    double tr = a + d;
    double diff = a - d;
    double disc = v12_sqrt(diff * diff + 4.0 * b * b);
    return 0.5 * (tr - disc);
}

/* 3. Parameterized RK4 step loop for y'' = -omega^2 * y */
double v12_rk4_harm_y(double y0, double v0, double omega, double dt, int steps) {
    double y = y0;
    double v = v0;
    double w2 = omega * omega;
    int i;
    for (i = 0; i < steps; i = i + 1) {
        double k1y = v;
        double k1v = -w2 * y;
        double k2y = v + 0.5 * dt * k1v;
        double k2v = -w2 * (y + 0.5 * dt * k1y);
        double k3y = v + 0.5 * dt * k2v;
        double k3v = -w2 * (y + 0.5 * dt * k2y);
        double k4y = v + dt * k3v;
        double k4v = -w2 * (y + dt * k3y);
        y = y + (dt / 6.0) * (k1y + 2.0 * k2y + 2.0 * k3y + k4y);
        v = v + (dt / 6.0) * (k1v + 2.0 * k2v + 2.0 * k3v + k4v);
    }
    return y;
}

double v12_rk4_harm_v(double y0, double v0, double omega, double dt, int steps) {
    double y = y0;
    double v = v0;
    double w2 = omega * omega;
    int i;
    for (i = 0; i < steps; i = i + 1) {
        double k1y = v;
        double k1v = -w2 * y;
        double k2y = v + 0.5 * dt * k1v;
        double k2v = -w2 * (y + 0.5 * dt * k1y);
        double k3y = v + 0.5 * dt * k2v;
        double k3v = -w2 * (y + 0.5 * dt * k2y);
        double k4y = v + dt * k3v;
        double k4v = -w2 * (y + dt * k3y);
        y = y + (dt / 6.0) * (k1y + 2.0 * k2y + 2.0 * k3y + k4y);
        v = v + (dt / 6.0) * (k1v + 2.0 * k2v + 2.0 * k3v + k4v);
    }
    return v;
}

/* 4. Yoshida 4th-order symplectic harmonic oscillator */
double v12_yoshida4_q(double q0, double p0, double dt, int steps) {
    double cbrt2 = 1.25992104989487316477;
    double w1 = 1.0 / (2.0 - cbrt2);
    double w0 = -cbrt2 * w1;
    double c1 = 0.5 * w1;
    double c2 = 0.5 * (w0 + w1);
    double d1 = w1;
    double d2 = w0;
    double q = q0;
    double p = p0;
    int i;
    for (i = 0; i < steps; i = i + 1) {
        q = q + c1 * dt * p;
        p = p - d1 * dt * q;
        q = q + c2 * dt * p;
        p = p - d2 * dt * q;
        q = q + c2 * dt * p;
        p = p - d1 * dt * q;
        q = q + c1 * dt * p;
    }
    return q;
}

double v12_yoshida4_p(double q0, double p0, double dt, int steps) {
    double cbrt2 = 1.25992104989487316477;
    double w1 = 1.0 / (2.0 - cbrt2);
    double w0 = -cbrt2 * w1;
    double c1 = 0.5 * w1;
    double c2 = 0.5 * (w0 + w1);
    double d1 = w1;
    double d2 = w0;
    double q = q0;
    double p = p0;
    int i;
    for (i = 0; i < steps; i = i + 1) {
        q = q + c1 * dt * p;
        p = p - d1 * dt * q;
        q = q + c2 * dt * p;
        p = p - d2 * dt * q;
        q = q + c2 * dt * p;
        p = p - d1 * dt * q;
        q = q + c1 * dt * p;
    }
    return p;
}

/* 5. Quadratic gradient descent minimization for 0.5*a*x^2 + b*x + c */
double v12_quad_opt_x(double a, double b, double lr, int steps) {
    double x = 0.0;
    int i;
    for (i = 0; i < steps; i = i + 1) {
        x = x - lr * (a * x + b);
    }
    return x;
}
