#include <errno.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "zcc_pantognosis_kernel.c"

static int parse_strict_i32(const char *s, int *out_val) {
    char *end = NULL;
    long v;
    if (s == NULL || *s == '\0') {
        return 0;
    }
    /* Reject leading whitespace to guarantee canonical integer tokens */
    if (*s == ' ' || *s == '\t' || *s == '\n' || *s == '\r') {
        return 0;
    }
    errno = 0;
    v = strtol(s, &end, 10);
    if (errno != 0 || end == s || *end != '\0') {
        return 0;
    }
    if (v < (long)INT_MIN || v > (long)INT_MAX) {
        return 0;
    }
    *out_val = (int)v;
    return 1;
}

static int parse_strict_u64(const char *s, unsigned long long *out_val) {
    char *end = NULL;
    unsigned long long v;
    if (s == NULL || *s == '\0' || *s == '-') {
        return 0;
    }
    if (*s == ' ' || *s == '\t' || *s == '\n' || *s == '\r') {
        return 0;
    }
    errno = 0;
    v = strtoull(s, &end, 10);
    if (errno != 0 || end == s || *end != '\0') {
        return 0;
    }
    *out_val = v;
    return 1;
}

int main(int argc, char **argv) {
    if (argc < 2) {
        return 2;
    }
    if (strcmp(argv[1], "fnv4") == 0 && argc == 6) {
        unsigned long long a = 0ULL, b = 0ULL, c = 0ULL, d = 0ULL;
        if (!parse_strict_u64(argv[2], &a) || !parse_strict_u64(argv[3], &b) ||
            !parse_strict_u64(argv[4], &c) || !parse_strict_u64(argv[5], &d)) {
            fprintf(stderr, "invalid_u64_arg\n");
            return 4;
        }
        printf("%llu\n", zcc_fnv1a64_mix4(a, b, c, d));
        return 0;
    }
    if (strcmp(argv[1], "kairos") == 0 && argc == 10) {
        int args[8];
        int i;
        for (i = 0; i < 8; i++) {
            if (!parse_strict_i32(argv[2 + i], &args[i])) {
                fprintf(stderr, "invalid_i32_arg:%d\n", i);
                return 4;
            }
        }
        printf("%d\n", zcc_kairos_route(args[0], args[1], args[2], args[3], args[4], args[5], args[6], args[7]));
        return 0;
    }
    if (strcmp(argv[1], "aletheia") == 0 && argc == 6) {
        int args[4];
        int i;
        for (i = 0; i < 4; i++) {
            if (!parse_strict_i32(argv[2 + i], &args[i])) {
                fprintf(stderr, "invalid_i32_arg:%d\n", i);
                return 4;
            }
        }
        printf("%d\n", zcc_aletheia_unit_check(args[0], args[1], args[2], args[3]));
        return 0;
    }
    if (strcmp(argv[1], "poly") == 0 && argc == 7) {
        int args[5];
        int i;
        for (i = 0; i < 5; i++) {
            if (!parse_strict_i32(argv[2 + i], &args[i])) {
                fprintf(stderr, "invalid_i32_arg:%d\n", i);
                return 4;
            }
        }
        printf("%d\n", zcc_polymorphia_select_cost(args[0], args[1], args[2], args[3], args[4]));
        return 0;
    }
    return 3;
}
