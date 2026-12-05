/* Freestanding C99 Hyperknowledge Kernel for ZKAEDI EPISTEMOKRATOR X / PANTOGNOSIS OMEGA (v10.0.0).
 * Compiles cleanly under ZCC (--target=wasm32), GCC -std=c99 -O2 -Wall -Wextra -Werror, and UBSan.
 *
 * Security & Arithmetic Hardening (KAIROS X / ALETHEIA X):
 *   - Overflow-free routing comparison: cancels common positive ig_milli factor cleanly and computes
 *     cost sums in unsigned 64-bit arithmetic (max sum ~4.3e9 << UINT64_MAX), making signed 64-bit
 *     integer overflow mathematically impossible for ANY 32-bit int inputs (passes UBSan at INT32_MAX).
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

    /* Cancel common positive ig_milli factor cleanly:
     * When ig_milli < 550, 7B receives a 3/2 gain boost over 1.5B:
     *   2 / cost15 >= 3 / cost7  <=>  2ULL * cost7 >= 3ULL * cost15.
     * When ig_milli >= 550, equal effective gain:
     *   1 / cost15 >= 1 / cost7  <=>  cost7 >= cost15.
     * Both sums fit easily within 33 bits in unsigned long long (max 3 * 4.3e9 < 2^34 << 2^64).
     */
    unsigned long long cost15 = (unsigned long long)(unsigned int)j15_milli
                              + (unsigned long long)(unsigned int)t15_ms + 1ULL;
    unsigned long long cost7  = (unsigned long long)(unsigned int)j7_milli
                              + (unsigned long long)(unsigned int)t7_ms + 1ULL;

    if (ig_milli < 550) {
        if (2ULL * cost7 >= 3ULL * cost15) {
            return ZCC_ROUTE_LLM_1_5B;
        }
        return ZCC_ROUTE_LLM_7B;
    }
    if (cost7 >= cost15) {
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
