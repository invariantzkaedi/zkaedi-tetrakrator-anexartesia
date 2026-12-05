/* Freestanding C99 Hyperknowledge Kernel for ZKAEDI EPISTEMOKRATOR IX / ULTRAINSTINCT OMEGA.
 * Compiles cleanly with ZCC (--target=wasm32 and --target=win64) and GCC -O2 without libc.
 *
 * Exports:
 *   1. zcc_fnv1a64_step(state, byte_val) / zcc_fnv1a64_mix4(a, b, c, d)
 *      - MNEMOSYNE OMEGA deterministic 64-bit FNV-1a mixer for content-addressed L0 keys & DAGs.
 *   2. zcc_kairos_route(cache_hit, logos_compilable, ig_milli, j15_milli, j7_milli, t15_ms, t7_ms, budget_milli)
 *      - KAIROS HYPER OMEGA fixed-point information-gain router:
 *          0 = L0_CACHE
 *          1 = L1_LOGOS_AST
 *          2 = LLM_1_5B_STRUCTURED
 *          3 = LLM_7B_ESCALATION
 *          4 = ABSTAIN
 *   3. zcc_aletheia_unit_check(scaled_val, min_scaled, max_scaled, flags)
 *      - ATARAXIA/ALETHEIA IX fail-closed fixed-point boundary & malformed-flag validator (1=PASS, 0=REJECT).
 *   4. zcc_polymorphia_select_cost(c0, c1, c2, c3, valid_mask)
 *      - POLYMORPHIA OMEGA bounded E-graph minimum-cost equivalent plan selector (returns 0..3 or -1).
 */

#define ZCC_ROUTE_L0_CACHE 0
#define ZCC_ROUTE_L1_LOGOS 1
#define ZCC_ROUTE_LLM_1_5B 2
#define ZCC_ROUTE_LLM_7B   3
#define ZCC_ROUTE_ABSTAIN  4

#define ZCC_FNV64_OFFSET 14695981039346656037ULL
#define ZCC_FNV64_PRIME  1099511628211ULL

unsigned long long zcc_fnv1a64_step(unsigned long long state, unsigned long long byte_val) {
    unsigned long long h = state ^ (byte_val & 0xFFULL);
    return h * ZCC_FNV64_PRIME;
}

unsigned long long zcc_fnv1a64_mix4(
    unsigned long long a,
    unsigned long long b,
    unsigned long long c,
    unsigned long long d
) {
    unsigned long long h = ZCC_FNV64_OFFSET;
    unsigned int i = 0u;
    unsigned long long vals[4];
    vals[0] = a;
    vals[1] = b;
    vals[2] = c;
    vals[3] = d;
    for (i = 0u; i < 4u; i = i + 1u) {
        unsigned long long v = vals[i];
        unsigned int k = 0u;
        for (k = 0u; k < 8u; k = k + 1u) {
            h = zcc_fnv1a64_step(h, (v >> (k * 8u)) & 0xFFULL);
        }
    }
    return h;
}

int zcc_aletheia_unit_check(int scaled_val, int min_scaled, int max_scaled, int flags) {
    if (flags != 0) {
        return 0;
    }
    if (min_scaled > max_scaled) {
        return 0;
    }
    if (scaled_val < min_scaled || scaled_val > max_scaled) {
        return 0;
    }
    return 1;
}

int zcc_kairos_route(
    int cache_hit,
    int logos_compilable,
    int ig_milli,
    int j15_milli,
    int j7_milli,
    int t15_ms,
    int t7_ms,
    int budget_milli
) {
    if (cache_hit != 0) {
        return ZCC_ROUTE_L0_CACHE;
    }
    if (logos_compilable != 0) {
        return ZCC_ROUTE_L1_LOGOS;
    }
    if (ig_milli <= 0 || budget_milli <= 0) {
        return ZCC_ROUTE_ABSTAIN;
    }

    int can_15 = (j15_milli > 0 && j15_milli <= budget_milli && t15_ms >= 0) ? 1 : 0;
    int can_7b = (j7_milli > 0 && j7_milli <= budget_milli && t7_ms >= 0) ? 1 : 0;
    if (can_15 == 0 && can_7b == 0) {
        return ZCC_ROUTE_ABSTAIN;
    }
    if (can_15 != 0 && can_7b == 0) {
        return ZCC_ROUTE_LLM_1_5B;
    }
    if (can_15 == 0 && can_7b != 0) {
        return ZCC_ROUTE_LLM_7B;
    }

    /* Compare U(1.5B) vs U(7B) where U = IG / (J + T + 1), avoiding division via cross-multiplication:
     * U_15 >= U_7 <=> cost_7 * IG_15 >= cost_15 * IG_7, with IG_7 boosted only if IG_15 is insufficient
     * (caller passes net expected IG; here if ig_milli < 550 and budget permits, 7B gets 3/2 gain boost).
     */
    long long cost15 = (long long)j15_milli + (long long)t15_ms + 1LL;
    long long cost7b = (long long)j7_milli + (long long)t7_ms + 1LL;
    long long eff_ig15 = (long long)ig_milli * 2LL;
    long long eff_ig7b = (ig_milli < 550) ? ((long long)ig_milli * 3LL) : ((long long)ig_milli * 2LL);

    if (eff_ig15 * cost7b >= eff_ig7b * cost15) {
        return ZCC_ROUTE_LLM_1_5B;
    }
    return ZCC_ROUTE_LLM_7B;
}

int zcc_polymorphia_select_cost(int c0, int c1, int c2, int c3, int valid_mask) {
    int costs[4];
    int best_idx = -1;
    int best_cost = 2147483647;
    int i = 0;

    costs[0] = c0;
    costs[1] = c1;
    costs[2] = c2;
    costs[3] = c3;

    for (i = 0; i < 4; i = i + 1) {
        if ((valid_mask & (1 << i)) != 0) {
            if (costs[i] >= 0 && (best_idx < 0 || costs[i] < best_cost)) {
                best_cost = costs[i];
                best_idx = i;
            }
        }
    }
    return best_idx;
}
