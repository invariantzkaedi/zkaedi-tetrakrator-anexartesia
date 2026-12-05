/*
 * x86_codegen_sse.c — SSE2 floating-point code generation
 * =======================================================
 * Emits double-precision scalar instructions (addsd, subsd, mulsd, divsd)
 * and type conversion instructions.
 */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../ir.h"
#include "../regalloc.h"

void sse_emit_float_binop(FILE *out, const char *op, const char *dst, const char *src1, const char *src2) {
    /* If src1 is the same as dst, we can do op src2, dst */
    if (strcmp(dst, src1) == 0) {
        fprintf(out, "    %s %s, %s\n", op, src2, dst);
    } else if (strcmp(dst, src2) == 0) {
        /* Since floating point subtraction/division are not commutative,
           if dst == src2, we must use a scratch register or swap.
           But usually regalloc ensures dst == src1 for binary ops if we enforce 2-address format,
           or we just move src1 to dst then op src2.
           ZCC usually does: mov src1, dst; op src2, dst. */
        fprintf(out, "    movsd %s, %%xmm7\n", src1);
        fprintf(out, "    %s %s, %%xmm7\n", op, src2);
        fprintf(out, "    movsd %%xmm7, %s\n", dst);
    } else {
        fprintf(out, "    movsd %s, %s\n", src1, dst);
        fprintf(out, "    %s %s, %s\n", op, src2, dst);
    }
}

void sse_emit_cvtsi2sd(FILE *out, const char *dst, const char *src) {
    fprintf(out, "    cvtsi2sd %s, %s\n", src, dst);
}

void sse_emit_cvttsd2si(FILE *out, const char *dst, const char *src) {
    fprintf(out, "    cvttsd2si %s, %s\n", src, dst);
}

typedef struct {
    char val_line[48];
    char label[32];
} FlitPoolEntry;

static int parse_imm_line(const char *line, const char *prefix, const char *suffix, long long *out) {
    size_t plen = strlen(prefix);
    if (!line || strncmp(line, prefix, plen) != 0) return 0;
    const char *p = line + plen;
    if (*p == ' ' || *p == '\t' || *p == '\0') return 0;
    char *endp = NULL;
    long long v = (*p == '-') ? strtoll(p, &endp, 0) : (long long)strtoull(p, &endp, 0);
    if (!endp || endp == p || strcmp(endp, suffix) != 0) return 0;
    if (out) *out = v;
    return 1;
}

static int is_loc_hoistable_prev(const char *m) {
    if (!m || strncmp(m, "    ", 4) != 0) return 0;
    if (m[4] == '.' || strncmp(m, "    call", 8) == 0 || strncmp(m, "    j", 5) == 0 ||
        strncmp(m, "    ret", 7) == 0 || strncmp(m, "    leave", 9) == 0 ||
        strncmp(m, "    rep", 7) == 0 || strncmp(m, "    set", 7) == 0) {
        return 0;
    }
    return 1;
}

static int is_rax_rsp_disjoint_rc_insn(const char *m) {
    if (!m || m[0] == 0) return 0;
    if (strstr(m, "%rax") || strstr(m, "%eax") || strstr(m, "%ax") ||
        strstr(m, "%al") || strstr(m, "%ah") || strstr(m, "%rsp")) {
        return 0;
    }
    if ((strncmp(m, "    movq $", 10) == 0 && strstr(m, ", %r11\n")) ||
        (strncmp(m, "    movq ", 9) == 0 && strstr(m, "(%rbp), %r11\n")) ||
        (strncmp(m, "    movslq ", 11) == 0 && strstr(m, "(%rbp), %r11\n")) ||
        (strncmp(m, "    leaq ", 9) == 0 && strstr(m, "(%rbp), %r11\n")) ||
        strcmp(m, "    xorq %r11, %r11\n") == 0 ||
        (strncmp(m, "    shlq $", 10) == 0 && strstr(m, ", %r11\n")) ||
        (strncmp(m, "    imulq $", 11) == 0 && strstr(m, ", %r11\n")) ||
        strcmp(m, "    addq %r11, %r11\n") == 0 ||
        (strncmp(m, "    movss ", 10) == 0 && strstr(m, "(%rbp), %xmm1\n")) ||
        (strncmp(m, "    movsd ", 10) == 0 && strstr(m, "(%rbp), %xmm1\n"))) {
        return 1;
    }
    return 0;
}

static int is_asm_meta_or_flit(const char *m) {
    if (!m || m[0] == 0 || m[0] == '#') return 1;
    if (strncmp(m, "    .loc ", 9) == 0 || strncmp(m, "    .file ", 10) == 0 ||
        strncmp(m, "    .cfi_", 9) == 0 || strcmp(m, "    .section .rodata\n") == 0 ||
        strncmp(m, "    .p2align", 12) == 0 || strncmp(m, "    .quad ", 10) == 0 ||
        strncmp(m, "    .long ", 10) == 0 || strcmp(m, "    .text\n") == 0 ||
        strncmp(m, ".LS_flit_", 9) == 0 ||
        (strncmp(m, ".LC", 3) == 0 && m[3] >= '0' && m[3] <= '9')) {
        return 1;
    }
    return 0;
}

static int reads_or_partial_rax(const char *m) {
    if (!m) return 0;
    return strstr(m, "%rax") != NULL || strstr(m, "%eax") != NULL ||
           strstr(m, "%ax") != NULL || strstr(m, "%al") != NULL ||
           strstr(m, "%ah") != NULL;
}

static int is_uncond_full_rax_write(const char *nl) {
    if (!nl) return 0;
    if (strcmp(nl, "    movq %xmm0, %rax\n") == 0 ||
        strcmp(nl, "    movd %xmm0, %eax\n") == 0 ||
        strcmp(nl, "    xorl %eax, %eax\n") == 0 ||
        strcmp(nl, "    xorq %rax, %rax\n") == 0 ||
        strcmp(nl, "    popq %rax\n") == 0) {
        return 1;
    }
    int nlen = (int)strlen(nl);
    if (nlen < 12) return 0;
    if (strcmp(nl + nlen - 7, ", %rax\n") != 0 &&
        strcmp(nl + nlen - 7, ", %eax\n") != 0) {
        return 0;
    }
    if (strncmp(nl, "    movq ", 9) != 0 && strncmp(nl, "    movl ", 9) != 0 &&
        strncmp(nl, "    movslq ", 11) != 0 && strncmp(nl, "    movzbq ", 11) != 0 &&
        strncmp(nl, "    movzbl ", 11) != 0 && strncmp(nl, "    movabsq ", 12) != 0 &&
        strncmp(nl, "    leaq ", 9) != 0 && strncmp(nl, "    cvttss2si ", 14) != 0 &&
        strncmp(nl, "    cvttsd2si ", 14) != 0 && strncmp(nl, "    cvttsd2siq ", 15) != 0) {
        return 0;
    }
    const char *comma = strrchr(nl, ',');
    if (!comma || (size_t)(comma - nl) >= 120) return 0;
    char pre[128];
    size_t plen = (size_t)(comma - nl);
    memcpy(pre, nl, plen);
    pre[plen] = '\0';
    return !reads_or_partial_rax(pre);
}

static int is_safe_no_rax_step(const char *m) {
    if (!m || reads_or_partial_rax(m)) return 0;
    if (strncmp(m, "    movaps ", 11) == 0 || strncmp(m, "    movss ", 10) == 0 ||
        strncmp(m, "    movsd ", 10) == 0 || strncmp(m, "    addss ", 10) == 0 ||
        strncmp(m, "    subss ", 10) == 0 || strncmp(m, "    mulss ", 10) == 0 ||
        strncmp(m, "    divss ", 10) == 0 || strncmp(m, "    addsd ", 10) == 0 ||
        strncmp(m, "    subsd ", 10) == 0 || strncmp(m, "    mulsd ", 10) == 0 ||
        strncmp(m, "    divsd ", 10) == 0 || strncmp(m, "    ucomiss ", 12) == 0 ||
        strncmp(m, "    ucomisd ", 12) == 0 || strncmp(m, "    cvtss2sd ", 13) == 0 ||
        strncmp(m, "    cvtsd2ss ", 13) == 0 || strncmp(m, "    pxor %xmm", 13) == 0 ||
        strcmp(m, "    subq $8, %rsp\n") == 0 || strcmp(m, "    addq $8, %rsp\n") == 0) {
        return 1;
    }
    if ((strncmp(m, "    movq ", 9) == 0 || strncmp(m, "    movslq ", 11) == 0 ||
         strncmp(m, "    leaq ", 9) == 0 || strncmp(m, "    addq $", 10) == 0 ||
         strncmp(m, "    shlq $", 10) == 0) && strstr(m, ", %r11\n")) {
        return 1;
    }
    if (strncmp(m, "    movl $", 10) == 0 &&
        (strstr(m, ", %edi\n") || strstr(m, ", %esi\n") || strstr(m, ", %edx\n"))) {
        return 1;
    }
    return 0;
}

static int is_rax_dead_forward(char **line_ptrs, int nlines, int start_idx, int allow_set_movzbl) {
    int steps = 0;
    for (int k = start_idx; k < nlines && k < start_idx + 80 && steps < 28; k++) {
        const char *m = line_ptrs[k];
        if (!m) break;
        if (is_asm_meta_or_flit(m)) continue;
        if (m[0] == '.') return 0;
        if (is_uncond_full_rax_write(m)) return 1;
        if (allow_set_movzbl && strncmp(m, "    set", 7) == 0 && strstr(m, " %al\n")) {
            int k2 = k + 1;
            const char *e_cego = getenv("ZCC_OPT_CEGO");
            int cego_on = (!e_cego || strcmp(e_cego, "0") != 0);
            while (k2 < nlines && is_asm_meta_or_flit(line_ptrs[k2])) k2++;
            if (cego_on && k2 < nlines &&
                (strcmp(line_ptrs[k2], "    setnp %r11b\n") == 0 || strcmp(line_ptrs[k2], "    setp %r11b\n") == 0)) {
                k2++;
                while (k2 < nlines && is_asm_meta_or_flit(line_ptrs[k2])) k2++;
                if (k2 < nlines &&
                    (strcmp(line_ptrs[k2], "    andb %r11b, %al\n") == 0 || strcmp(line_ptrs[k2], "    orb %r11b, %al\n") == 0)) {
                    k2++;
                    while (k2 < nlines && is_asm_meta_or_flit(line_ptrs[k2])) k2++;
                } else {
                    return 0;
                }
            }
            if (k2 < nlines && strcmp(line_ptrs[k2], "    movzbl %al, %eax\n") == 0) return 1;
            return 0;
        }
        if (!is_safe_no_rax_step(m)) return 0;
        steps++;
    }
    return 0;
}

static int is_uncond_full_r11_write(const char *nl) {
    if (!nl) return 0;
    if (strcmp(nl, "    xorq %r11, %r11\n") == 0 ||
        strcmp(nl, "    xorl %r11d, %r11d\n") == 0 ||
        strcmp(nl, "    popq %r11\n") == 0) {
        return 1;
    }
    int nlen = (int)strlen(nl);
    if (nlen < 12) return 0;
    if (strcmp(nl + nlen - 7, ", %r11\n") != 0 &&
        strcmp(nl + nlen - 8, ", %r11d\n") != 0) {
        return 0;
    }
    if (strncmp(nl, "    movq ", 9) != 0 && strncmp(nl, "    movl ", 9) != 0 &&
        strncmp(nl, "    movslq ", 11) != 0 && strncmp(nl, "    leaq ", 9) != 0 &&
        strncmp(nl, "    movabsq ", 12) != 0) {
        return 0;
    }
    const char *comma = strrchr(nl, ',');
    if (!comma || (size_t)(comma - nl) >= 120) return 0;
    char pre[128];
    size_t plen = (size_t)(comma - nl);
    memcpy(pre, nl, plen);
    pre[plen] = '\0';
    return strstr(pre, "%r11") == NULL;
}

static int is_r11_dead_forward(char **line_ptrs, int nlines, int start_idx) {
    int steps = 0;
    for (int k = start_idx; k < nlines && k < start_idx + 80 && steps < 28; k++) {
        const char *m = line_ptrs[k];
        if (!m) break;
        if (is_asm_meta_or_flit(m)) continue;
        if (is_uncond_full_r11_write(m)) return 1;
        if (strstr(m, "%r11") != NULL) return 0;
        if (strncmp(m, "    call ", 9) == 0 || strcmp(m, "    ret\n") == 0 ||
            strcmp(m, "    retq\n") == 0) {
            return 1;
        }
        if (m[0] != ' ' || m[0] == '.' || strncmp(m, "    j", 5) == 0) {
            return 0;
        }
        steps++;
    }
    return 0;
}

static const char *invert_cond_cc(const char *cc) {
    if (strcmp(cc, "e") == 0) return "ne";
    if (strcmp(cc, "ne") == 0) return "e";
    if (strcmp(cc, "l") == 0) return "ge";
    if (strcmp(cc, "ge") == 0) return "l";
    if (strcmp(cc, "le") == 0) return "g";
    if (strcmp(cc, "g") == 0) return "le";
    if (strcmp(cc, "b") == 0) return "ae";
    if (strcmp(cc, "ae") == 0) return "b";
    if (strcmp(cc, "be") == 0) return "a";
    if (strcmp(cc, "a") == 0) return "be";
    return NULL;
}

static int find_label_near(char **line_ptrs, int nlines, int pos, const char *lbl_name) {
    size_t llen = strlen(lbl_name);
    if (llen == 0 || llen > 60) return -1;
    int fn_lo = pos;
    while (fn_lo > 0 && strcmp(line_ptrs[fn_lo], "    .cfi_startproc\n") != 0 &&
           strcmp(line_ptrs[fn_lo], "    movq %rsp, %rbp\n") != 0) {
        fn_lo--;
    }
    int fn_hi = pos + 1;
    while (fn_hi < nlines && strcmp(line_ptrs[fn_hi], "    .cfi_startproc\n") != 0 &&
           strcmp(line_ptrs[fn_hi], "    movq %rsp, %rbp\n") != 0) {
        fn_hi++;
    }
    for (int k = fn_lo; k < fn_hi; k++) {
        const char *m = line_ptrs[k];
        if (m && strncmp(m, lbl_name, llen) == 0 && m[llen] == ':' && m[llen + 1] == '\n') {
            return k;
        }
    }
    return -1;
}

static int compact_peep_lines_ex(char **line_ptrs, int nlines, int hoist_loc) {
    int active = 0;
    for (int i = 0; i < nlines; i++) {
        if (line_ptrs[i][0] != 0) {
            int pos = active;
            line_ptrs[active++] = line_ptrs[i];
            if (hoist_loc && strncmp(line_ptrs[pos], "    .loc ", 9) == 0) {
                int steps = 0;
                while (pos > 0 && steps < 6 && is_loc_hoistable_prev(line_ptrs[pos - 1])) {
                    char *tmp = line_ptrs[pos - 1];
                    line_ptrs[pos - 1] = line_ptrs[pos];
                    line_ptrs[pos] = tmp;
                    pos--;
                    steps++;
                }
            }
        }
    }
    return active;
}

static int parse_callee_reg_to_rax(const char *s, char *reg_out) {
    if (!s) return 0;
    if (strcmp(s, "    movq %r12, %rax\n") == 0) { if (reg_out) strcpy(reg_out, "%r12"); return 1; }
    if (strcmp(s, "    movq %r13, %rax\n") == 0) { if (reg_out) strcpy(reg_out, "%r13"); return 1; }
    if (strcmp(s, "    movq %r14, %rax\n") == 0) { if (reg_out) strcpy(reg_out, "%r14"); return 1; }
    if (strcmp(s, "    movq %r15, %rax\n") == 0) { if (reg_out) strcpy(reg_out, "%r15"); return 1; }
    if (strcmp(s, "    movq %rbx, %rax\n") == 0) { if (reg_out) strcpy(reg_out, "%rbx"); return 1; }
    return 0;
}

static int replace_paren_rax_with_reg(char *ln, const char *creg) {
    char *p = strstr(ln, "(%rax)");
    if (!p || strlen(creg) != 4) return 0;
    p[1] = creg[0];
    p[2] = creg[1];
    p[3] = creg[2];
    p[4] = creg[3];
    return 1;
}

int zcc_x86_peephole_boost(char **line_ptrs, int *nlines_ptr) {
    int nlines = *nlines_ptr;
    int eliminated = 0;
    const char *zopt = getenv("ZCC_OPT");
    if (!zopt || zopt[0] != '1' || nlines < 100) return 0;
    const char *e_ptr_res = getenv("ZCC_OPT_PTR_RESIDENCY");
    int opt_ptr_res = (e_ptr_res && strcmp(e_ptr_res, "1") == 0);
    const char *e_cego = getenv("ZCC_OPT_CEGO");
    int opt_cego = (!e_cego || strcmp(e_cego, "0") != 0);
    int glvl = (zopt[1] >= '1' && zopt[1] <= '8') ? (zopt[1] - '0') : 8;
    unsigned int pmask = (1U << (glvl + 1)) - 1U;
    int hoist_loc = (zopt[1] == '9') ? 1 : 0;
    int max_bpass = (glvl >= 8) ? 5 : 4;
    FlitPoolEntry *flit_pool = (FlitPoolEntry *)calloc(256, sizeof(FlitPoolEntry));
    if (!flit_pool) return 0;
    int pool_count = 0;

    nlines = compact_peep_lines_ex(line_ptrs, nlines, hoist_loc);

    /* Pass 0a: Normalize 32-bit movabsq $imm, %rax -> movq $imm, %rax (and $0 -> xorl when EFLAGS not live) */
    if (pmask & 0x001U) {
        for (int i = 0; i < nlines; i++) {
            if (strncmp(line_ptrs[i], "    movabsq $", 13) == 0 && strcmp(line_ptrs[i] + strlen(line_ptrs[i]) - 7, ", %rax\n") == 0) {
                char *endp = NULL;
                const char *p = line_ptrs[i] + 13;
                long long imm = (*p == '-') ? strtoll(p, &endp, 0) : (long long)strtoull(p, &endp, 0);
                if (endp && endp > p && strcmp(endp, ", %rax\n") == 0 &&
                    imm >= -2147483648LL && imm <= 2147483647LL) {
                    if (imm == 0) {
                        int k = i + 1;
                        while (k < nlines && (line_ptrs[k][0] == 0 || strncmp(line_ptrs[k], "    .loc ", 9) == 0 || strncmp(line_ptrs[k], "    .file ", 10) == 0)) k++;
                        if (k >= nlines || (strncmp(line_ptrs[k], "    set", 7) != 0 && strncmp(line_ptrs[k], "    cmov", 8) != 0 &&
                            (strncmp(line_ptrs[k], "    j", 5) != 0 || strncmp(line_ptrs[k], "    jmp", 7) == 0))) {
                            sprintf(line_ptrs[i], "    xorl %%eax, %%eax\n");
                        } else {
                            sprintf(line_ptrs[i], "    movq $0, %%rax\n");
                        }
                    } else {
                        sprintf(line_ptrs[i], "    movq $%lld, %%rax\n", imm);
                    }
                }
            }
        }
    }

    /* Pass 0b: Float/Double .rodata Zero-Idiom (pxor) & Constant Pool Deduplication */
    for (int i = 0; (pmask & 0x001U) && i + 5 < nlines; i++) {
        if (strcmp(line_ptrs[i], "    .section .rodata\n") == 0 &&
            (strcmp(line_ptrs[i + 1], "    .p2align 2\n") == 0 || strcmp(line_ptrs[i + 1], "    .p2align 3\n") == 0) &&
            strncmp(line_ptrs[i + 2], ".LS_flit_", 9) == 0 &&
            (strncmp(line_ptrs[i + 3], "    .long ", 10) == 0 || strncmp(line_ptrs[i + 3], "    .quad ", 10) == 0) &&
            strcmp(line_ptrs[i + 4], "    .text\n") == 0 &&
            (strncmp(line_ptrs[i + 5], "    movss .LS_flit_", 19) == 0 || strncmp(line_ptrs[i + 5], "    movsd .LS_flit_", 19) == 0) &&
            strstr(line_ptrs[i + 5], "(%rip), %xmm0\n") != NULL) {

            char lbl_buf[32], ref_lbl[32], mop_buf[16];
            if (sscanf(line_ptrs[i + 2], "%31[^:]:", lbl_buf) != 1 ||
                sscanf(line_ptrs[i + 5], "    %15s %31[^(](%%rip), %%xmm0", mop_buf, ref_lbl) != 2 ||
                strcmp(lbl_buf, ref_lbl) != 0 ||
                (strcmp(mop_buf, "movss") == 0 && strncmp(line_ptrs[i + 3], "    .long ", 10) != 0) ||
                (strcmp(mop_buf, "movsd") == 0 && strncmp(line_ptrs[i + 3], "    .quad ", 10) != 0)) {
                continue;
            }

            if (strcmp(line_ptrs[i + 3], "    .long 0\n") == 0 || strcmp(line_ptrs[i + 3], "    .quad 0\n") == 0) {
                sprintf(line_ptrs[i], "    pxor %%xmm0, %%xmm0\n");
                line_ptrs[i + 1][0] = 0;
                line_ptrs[i + 2][0] = 0;
                line_ptrs[i + 3][0] = 0;
                line_ptrs[i + 4][0] = 0;
                line_ptrs[i + 5][0] = 0;
                eliminated += 5;
                i += 5;
                continue;
            }

            int found_idx = -1;
            for (int p = 0; p < pool_count; p++) {
                if (strcmp(flit_pool[p].val_line, line_ptrs[i + 3]) == 0) {
                    found_idx = p;
                    break;
                }
            }
            if (found_idx >= 0) {
                const char *mop = (strncmp(line_ptrs[i + 5], "    movss", 9) == 0) ? "movss" : "movsd";
                sprintf(line_ptrs[i], "    %s %s(%%rip), %%xmm0\n", mop, flit_pool[found_idx].label);
                line_ptrs[i + 1][0] = 0;
                line_ptrs[i + 2][0] = 0;
                line_ptrs[i + 3][0] = 0;
                line_ptrs[i + 4][0] = 0;
                line_ptrs[i + 5][0] = 0;
                eliminated += 5;
                i += 5;
                continue;
            } else if (pool_count < 256 && strlen(line_ptrs[i + 3]) < 47) {
                strcpy(flit_pool[pool_count].val_line, line_ptrs[i + 3]);
                strcpy(flit_pool[pool_count].label, lbl_buf);
                pool_count++;
            }
        }
    }

    /* Multi-pass fixed-point peephole optimization */
    for (int bpass = 0; bpass < max_bpass; bpass++) {
        nlines = compact_peep_lines_ex(line_ptrs, nlines, hoist_loc);
        for (int i = 0; i < nlines;) {
            char *l1 = line_ptrs[i];
            if (l1[0] == 0) {
                i++;
                continue;
            }

            /* 1a. Local int postfix increment/decrement (10 lines -> 3 lines) */
            if ((pmask & 0x001U) && strncmp(l1, "    leaq ", 9) == 0 && strstr(l1, "(%rbp), %rax\n") && i + 9 < nlines &&
                strcmp(line_ptrs[i + 1], "    pushq %rax\n") == 0 &&
                strcmp(line_ptrs[i + 2], "    movslq (%rax), %rax\n") == 0 &&
                strcmp(line_ptrs[i + 3], "    pushq %rax\n") == 0 &&
                (strcmp(line_ptrs[i + 4], "    addq $1, %rax\n") == 0 || strcmp(line_ptrs[i + 4], "    subq $1, %rax\n") == 0) &&
                strcmp(line_ptrs[i + 5], "    movq %rax, %r11\n") == 0 &&
                strcmp(line_ptrs[i + 6], "    popq %rdx\n") == 0 &&
                strcmp(line_ptrs[i + 7], "    popq %rax\n") == 0 &&
                strcmp(line_ptrs[i + 8], "    movl %r11d, (%rax)\n") == 0 &&
                strcmp(line_ptrs[i + 9], "    movq %rdx, %rax\n") == 0) {
                char disp[64];
                if (sscanf(l1, "    leaq %63[^(](%%rbp), %%rax", disp) == 1) {
                    int step = (strncmp(line_ptrs[i + 4], "    addq", 8) == 0) ? 1 : -1;
                    sprintf(line_ptrs[i], "    movslq %s(%%rbp), %%rax\n", disp);
                    sprintf(line_ptrs[i + 1], "    leaq %d(%%rax), %%r11\n", step);
                    sprintf(line_ptrs[i + 2], "    movl %%r11d, %s(%%rbp)\n", disp);
                    for (int k = 3; k <= 9; k++) line_ptrs[i + k][0] = 0;
                    eliminated += 7;
                    i += 10;
                    continue;
                }
            }

            /* 1b. General pointer/field/global int postfix increment/decrement (9 lines -> 4 lines) */
            if ((pmask & 0x001U) && strcmp(l1, "    pushq %rax\n") == 0 && i + 8 < nlines &&
                strcmp(line_ptrs[i + 1], "    movslq (%rax), %rax\n") == 0 &&
                strcmp(line_ptrs[i + 2], "    pushq %rax\n") == 0 &&
                (strcmp(line_ptrs[i + 3], "    addq $1, %rax\n") == 0 || strcmp(line_ptrs[i + 3], "    subq $1, %rax\n") == 0) &&
                strcmp(line_ptrs[i + 4], "    movq %rax, %r11\n") == 0 &&
                strcmp(line_ptrs[i + 5], "    popq %rdx\n") == 0 &&
                strcmp(line_ptrs[i + 6], "    popq %rax\n") == 0 &&
                strcmp(line_ptrs[i + 7], "    movl %r11d, (%rax)\n") == 0 &&
                strcmp(line_ptrs[i + 8], "    movq %rdx, %rax\n") == 0) {
                int step = (strncmp(line_ptrs[i + 3], "    addq", 8) == 0) ? 1 : -1;
                sprintf(line_ptrs[i], "    movq %%rax, %%rdx\n");
                sprintf(line_ptrs[i + 1], "    movslq (%%rdx), %%rax\n");
                sprintf(line_ptrs[i + 2], "    leaq %d(%%rax), %%r11\n", step);
                sprintf(line_ptrs[i + 3], "    movl %%r11d, (%%rdx)\n");
                for (int k = 4; k <= 8; k++) line_ptrs[i + k][0] = 0;
                eliminated += 5;
                i += 9;
                continue;
            }

            /* 1c. Identity multiplication by 1 after movabsq -> movq normalization */
            if ((pmask & 0x001U) && strcmp(l1, "    pushq %rax\n") == 0 && i + 3 < nlines &&
                strcmp(line_ptrs[i + 1], "    movq $1, %rax\n") == 0) {
                if (strcmp(line_ptrs[i + 2], "    popq %r11\n") == 0 &&
                    strcmp(line_ptrs[i + 3], "    imulq %r11, %rax\n") == 0) {
                    sprintf(line_ptrs[i], "    movq %%rax, %%r11\n");
                    line_ptrs[i + 1][0] = 0; line_ptrs[i + 2][0] = 0; line_ptrs[i + 3][0] = 0;
                    eliminated += 3; i += 4; continue;
                }
                if (i + 4 < nlines && strcmp(line_ptrs[i + 2], "    cltq\n") == 0 &&
                    strcmp(line_ptrs[i + 3], "    popq %r11\n") == 0 &&
                    strcmp(line_ptrs[i + 4], "    imulq %r11, %rax\n") == 0) {
                    sprintf(line_ptrs[i], "    movq %%rax, %%r11\n");
                    line_ptrs[i + 1][0] = 0; line_ptrs[i + 2][0] = 0; line_ptrs[i + 3][0] = 0; line_ptrs[i + 4][0] = 0;
                    eliminated += 4; i += 5; continue;
                }
            }

            /* 2. Push/Load/Pop Quads & Triads */
            if ((pmask & 0x002U) && strcmp(l1, "    pushq %rax\n") == 0) {
                if (i + 3 < nlines && strcmp(line_ptrs[i + 2], "    movq %rax, %r11\n") == 0 &&
                    strcmp(line_ptrs[i + 3], "    popq %rax\n") == 0) {
                    char *l2 = line_ptrs[i + 1];
                    int l2_len = (int)strlen(l2);
                    if (l2_len > 16 && strncmp(l2, "    movq $", 10) == 0 && strcmp(l2 + l2_len - 7, ", %rax\n") == 0) {
                        char imm[64];
                        if (sscanf(l2, "    movq %63[^,]", imm) == 1) {
                            sprintf(line_ptrs[i], "    movq %s, %%r11\n", imm);
                            line_ptrs[i + 1][0] = 0; line_ptrs[i + 2][0] = 0; line_ptrs[i + 3][0] = 0;
                            eliminated += 3; i += 4; continue;
                        }
                    } else if (strcmp(l2, "    xorl %eax, %eax\n") == 0) {
                        sprintf(line_ptrs[i], "    xorq %%r11, %%r11\n");
                        line_ptrs[i + 1][0] = 0; line_ptrs[i + 2][0] = 0; line_ptrs[i + 3][0] = 0;
                        eliminated += 3; i += 4; continue;
                    } else if (strstr(l2, "(%rbp), %rax\n") && (strncmp(l2, "    movslq ", 11) == 0 || strncmp(l2, "    movq ", 9) == 0)) {
                        char op[16], disp[64];
                        if (sscanf(l2, "    %15s %63[^,]", op, disp) == 2) {
                            sprintf(line_ptrs[i], "    %s %s, %%r11\n", op, disp);
                            line_ptrs[i + 1][0] = 0; line_ptrs[i + 2][0] = 0; line_ptrs[i + 3][0] = 0;
                            eliminated += 3; i += 4; continue;
                        }
                    } else if (opt_ptr_res) {
                        char creg[8];
                        if (parse_callee_reg_to_rax(l2, creg)) {
                            sprintf(line_ptrs[i], "    movq %s, %%r11\n", creg);
                            line_ptrs[i + 1][0] = 0; line_ptrs[i + 2][0] = 0; line_ptrs[i + 3][0] = 0;
                            eliminated += 3; i += 4; continue;
                        }
                    } else if (strstr(l2, "(%rbp), %eax\n") && strncmp(l2, "    movl ", 9) == 0) {
                        char disp[64];
                        if (sscanf(l2, "    movl %63[^,]", disp) == 1) {
                            sprintf(line_ptrs[i], "    movl %s, %%r11d\n", disp);
                            line_ptrs[i + 1][0] = 0; line_ptrs[i + 2][0] = 0; line_ptrs[i + 3][0] = 0;
                            eliminated += 3; i += 4; continue;
                        }
                    }
                }
                if (i + 3 < nlines && strncmp(line_ptrs[i + 1], "    movq $", 10) == 0 &&
                    strlen(line_ptrs[i + 1]) > 16 &&
                    strcmp(line_ptrs[i + 1] + strlen(line_ptrs[i + 1]) - 7, ", %rax\n") == 0 &&
                    strcmp(line_ptrs[i + 2], "    movq %rax, %rcx\n") == 0 &&
                    strcmp(line_ptrs[i + 3], "    popq %rax\n") == 0) {
                    char imm[64];
                    if (sscanf(line_ptrs[i + 1], "    movq %63[^,]", imm) == 1) {
                        sprintf(line_ptrs[i], "    movq %s, %%rcx\n", imm);
                        line_ptrs[i + 1][0] = 0; line_ptrs[i + 2][0] = 0; line_ptrs[i + 3][0] = 0;
                        eliminated += 3; i += 4; continue;
                    }
                }
                if (i + 1 < nlines && strncmp(line_ptrs[i + 1], "    popq ", 9) == 0) {
                    char preg[32];
                    if (sscanf(line_ptrs[i + 1], "    popq %31s", preg) == 1 && preg[0] == '%') {
                        if (strcmp(preg, "%rax") == 0) {
                            line_ptrs[i][0] = 0; line_ptrs[i + 1][0] = 0;
                            eliminated += 2; i += 2; continue;
                        } else {
                            sprintf(line_ptrs[i], "    movq %%rax, %s\n", preg);
                            line_ptrs[i + 1][0] = 0;
                            eliminated += 1; i += 2; continue;
                        }
                    }
                }
                if ((pmask & 0x100U) && i + 2 < nlines && strcmp(line_ptrs[i + 2], "    popq %rax\n") == 0 &&
                    is_rax_rsp_disjoint_rc_insn(line_ptrs[i + 1])) {
                    line_ptrs[i][0] = 0; line_ptrs[i + 2][0] = 0;
                    eliminated += 2; i += 1; continue;
                }
                if ((pmask & 0x100U) && i + 3 < nlines && strcmp(line_ptrs[i + 3], "    popq %rax\n") == 0 &&
                    is_rax_rsp_disjoint_rc_insn(line_ptrs[i + 1]) &&
                    is_rax_rsp_disjoint_rc_insn(line_ptrs[i + 2])) {
                    line_ptrs[i][0] = 0; line_ptrs[i + 3][0] = 0;
                    eliminated += 2; i += 1; continue;
                }
                if (i + 2 < nlines && strcmp(line_ptrs[i + 2], "    popq %r11\n") == 0) {
                    char *l2 = line_ptrs[i + 1];
                    if ((strstr(l2, "(%rbp), %rax\n") && (strncmp(l2, "    movq ", 9) == 0 || strncmp(l2, "    movslq ", 11) == 0 || strncmp(l2, "    leaq ", 9) == 0)) ||
                        ((pmask & 0x100U) && strstr(l2, "(%rip), %rax\n") && (strncmp(l2, "    movq ", 9) == 0 || strncmp(l2, "    movslq ", 11) == 0 || strncmp(l2, "    leaq ", 9) == 0)) ||
                        (opt_ptr_res && parse_callee_reg_to_rax(l2, NULL)) ||
                        (strncmp(l2, "    movq $", 10) == 0 && strstr(l2, ", %rax\n")) ||
                        strcmp(l2, "    xorl %eax, %eax\n") == 0) {
                        sprintf(line_ptrs[i], "    movq %%rax, %%r11\n");
                        line_ptrs[i + 2][0] = 0;
                        eliminated += 1; i += 2; continue;
                    }
                }
                if ((pmask & 0x100U) && i + 3 < nlines && strcmp(line_ptrs[i + 3], "    popq %r11\n") == 0) {
                    char *l2 = line_ptrs[i + 1];
                    char *l3 = line_ptrs[i + 2];
                    if ((((strstr(l2, "(%rbp), %rax\n") || strstr(l2, "(%rip), %rax\n")) &&
                          (strncmp(l2, "    movq ", 9) == 0 || strncmp(l2, "    movslq ", 11) == 0 || strncmp(l2, "    leaq ", 9) == 0)) ||
                         (opt_ptr_res && parse_callee_reg_to_rax(l2, NULL))) &&
                        strncmp(l3, "    addq $", 10) == 0 && strstr(l3, ", %rax\n")) {
                        sprintf(line_ptrs[i], "    movq %%rax, %%r11\n");
                        line_ptrs[i + 3][0] = 0;
                        eliminated += 1; i += 2; continue;
                    }
                }
            }
            if ((pmask & 0x002U) && strcmp(l1, "    cltq\n") == 0 && i + 1 < nlines &&
                (strcmp(line_ptrs[i + 1], "    cltq\n") == 0 ||
                 strcmp(line_ptrs[i + 1], "    movslq %eax, %rax\n") == 0)) {
                line_ptrs[i + 1][0] = 0; eliminated += 1; i += 2; continue;
            }
            if ((pmask & 0x100U) && strcmp(l1, "    xorl %eax, %eax\n") == 0 &&
                i + 1 < nlines && strcmp(line_ptrs[i + 1], "    cltq\n") == 0) {
                line_ptrs[i + 1][0] = 0; eliminated += 1; i += 2; continue;
            }
            if ((pmask & 0x100U) && strcmp(l1, "    cltq\n") == 0 && i + 3 < nlines &&
                strcmp(line_ptrs[i + 1], "    testl %eax, %eax\n") == 0 &&
                strncmp(line_ptrs[i + 2], "    set", 7) == 0 &&
                strcmp(line_ptrs[i + 3], "    movzbl %al, %eax\n") == 0) {
                line_ptrs[i][0] = 0; eliminated += 1; i += 1; continue;
            }
            if ((pmask & 0x100U) && i + 2 < nlines &&
                strcmp(line_ptrs[i + 1], "    cmpl %r11d, %eax\n") == 0 &&
                strncmp(line_ptrs[i + 2], "    set", 7) == 0) {
                long long cmp_imm = 0;
                int has_imm = (strcmp(l1, "    xorq %r11, %r11\n") == 0)
                              ? 1
                              : parse_imm_line(l1, "    movq $", ", %r11\n", &cmp_imm);
                if (has_imm && cmp_imm >= -2147483647LL && cmp_imm <= 2147483647LL) {
                    int r11_live = !is_r11_dead_forward(line_ptrs, nlines, i + 2);
                    if (!r11_live) {
                        sprintf(line_ptrs[i], "    cmpl $%lld, %%eax\n", cmp_imm);
                        line_ptrs[i + 1][0] = 0;
                        eliminated += 1;
                        i += 2;
                        continue;
                    }
                }
            }
            if ((pmask & 0x100U) && i + 3 < nlines &&
                strncmp(l1, "    set", 7) == 0 &&
                strcmp(line_ptrs[i + 1], "    movzbl %al, %eax\n") == 0 &&
                strcmp(line_ptrs[i + 2], "    testl %eax, %eax\n") == 0 &&
                (strncmp(line_ptrs[i + 3], "    je ", 7) == 0 || strncmp(line_ptrs[i + 3], "    jne ", 8) == 0)) {
                char cc[16], jmpop[8], tgt[64];
                size_t l1len = strlen(l1);
                if (l1len >= 13 && l1len < 20 && strcmp(l1 + l1len - 5, " %al\n") == 0 &&
                    sscanf(line_ptrs[i + 3], "    %7s %63s", jmpop, tgt) == 2 && tgt[0] == '.') {
                    size_t cclen = l1len - 12;
                    memcpy(cc, l1 + 7, cclen);
                    cc[cclen] = '\0';
                    const char *new_cc = (strcmp(jmpop, "jne") == 0) ? cc : invert_cond_cc(cc);
                    if (new_cc) {
                        int tidx = find_label_near(line_ptrs, nlines, i, tgt);
                        if (tidx >= 0 &&
                            is_rax_dead_forward(line_ptrs, nlines, i + 4, 0) &&
                            is_rax_dead_forward(line_ptrs, nlines, tidx + 1, 0)) {
                            sprintf(line_ptrs[i], "    j%s %s\n", new_cc, tgt);
                            line_ptrs[i + 1][0] = 0;
                            line_ptrs[i + 2][0] = 0;
                            line_ptrs[i + 3][0] = 0;
                            eliminated += 3;
                            i += 4;
                            continue;
                        }
                    }
                }
            }
            /* 2b. CEGO IEEE-754 Ordered/Unordered Float Compare + Branch Fusion */
            if (opt_cego && (pmask & 0x100U) && i + 5 < nlines &&
                strncmp(l1, "    set", 7) == 0 &&
                strcmp(line_ptrs[i + 3], "    movzbl %al, %eax\n") == 0 &&
                strcmp(line_ptrs[i + 4], "    testl %eax, %eax\n") == 0 &&
                (strncmp(line_ptrs[i + 5], "    je ", 7) == 0 || strncmp(line_ptrs[i + 5], "    jne ", 8) == 0)) {
                char jmpop[8], tgt[64];
                if (sscanf(line_ptrs[i + 5], "    %7s %63s", jmpop, tgt) == 2 && tgt[0] == '.') {
                    int is_np_and = (strcmp(line_ptrs[i + 1], "    setnp %r11b\n") == 0 &&
                                     strcmp(line_ptrs[i + 2], "    andb %r11b, %al\n") == 0);
                    int is_p_or = (strcmp(line_ptrs[i + 1], "    setp %r11b\n") == 0 &&
                                   strcmp(line_ptrs[i + 2], "    orb %r11b, %al\n") == 0);
                    const char *single_cc = NULL;
                    const char *two_b2 = NULL;
                    if (is_np_and) {
                        if (strcmp(l1, "    setae %al\n") == 0) {
                            single_cc = (strcmp(jmpop, "je") == 0) ? "b" : "ae";
                        } else if (strcmp(l1, "    seta %al\n") == 0) {
                            single_cc = (strcmp(jmpop, "je") == 0) ? "be" : "a";
                        } else if (strcmp(l1, "    setb %al\n") == 0 && strcmp(jmpop, "je") == 0) {
                            two_b2 = "ae";
                        } else if (strcmp(l1, "    setbe %al\n") == 0 && strcmp(jmpop, "je") == 0) {
                            two_b2 = "a";
                        } else if (strcmp(l1, "    sete %al\n") == 0 && strcmp(jmpop, "je") == 0) {
                            two_b2 = "ne";
                        }
                    } else if (is_p_or && strcmp(l1, "    setne %al\n") == 0 && strcmp(jmpop, "jne") == 0) {
                        two_b2 = "ne";
                    }
                    if (single_cc || two_b2) {
                        int tidx = find_label_near(line_ptrs, nlines, i, tgt);
                        if (tidx >= 0 &&
                            is_rax_dead_forward(line_ptrs, nlines, i + 6, 0) &&
                            is_rax_dead_forward(line_ptrs, nlines, tidx + 1, 0) &&
                            is_r11_dead_forward(line_ptrs, nlines, i + 6) &&
                            is_r11_dead_forward(line_ptrs, nlines, tidx + 1)) {
                            if (single_cc) {
                                sprintf(line_ptrs[i], "    j%s %s\n", single_cc, tgt);
                                for (int k = 1; k <= 5; k++) line_ptrs[i + k][0] = 0;
                                eliminated += 5;
                            } else {
                                sprintf(line_ptrs[i], "    jp %s\n", tgt);
                                sprintf(line_ptrs[i + 1], "    j%s %s\n", two_b2, tgt);
                                for (int k = 2; k <= 5; k++) line_ptrs[i + k][0] = 0;
                                eliminated += 4;
                            }
                            i += 6;
                            continue;
                        }
                    }
                }
            }

            /* 3. Constant %r11 Index & Offset Algebraic Folding */
            if ((pmask & 0x002U) && strcmp(l1, "    xorq %r11, %r11\n") == 0 && i + 1 < nlines) {
                char *l2 = line_ptrs[i + 1];
                if ((strncmp(l2, "    shlq $", 10) == 0 || strncmp(l2, "    imulq $", 11) == 0) && strstr(l2, ", %r11\n")) {
                    line_ptrs[i + 1][0] = 0; eliminated += 1; i += 2; continue;
                }
                if (strcmp(l2, "    addq %r11, %r11\n") == 0) {
                    line_ptrs[i + 1][0] = 0; eliminated += 1; i += 2; continue;
                }
                if (strcmp(l2, "    addq %r11, %rax\n") == 0 || strcmp(l2, "    subq %r11, %rax\n") == 0) {
                    line_ptrs[i][0] = 0; line_ptrs[i + 1][0] = 0; eliminated += 2; i += 2; continue;
                }
                if (strcmp(l2, "    movq %rax, %r11\n") == 0) {
                    line_ptrs[i][0] = 0; eliminated += 1; i += 1; continue;
                }
            }
            if ((pmask & 0x002U) && strncmp(l1, "    movq $", 10) == 0 && strstr(l1, ", %r11\n") && i + 1 < nlines) {
                long long c = 0, s = 0;
                char *l2 = line_ptrs[i + 1];
                if (parse_imm_line(l1, "    movq $", ", %r11\n", &c)) {
                    if (parse_imm_line(l2, "    shlq $", ", %r11\n", &s) && s >= 0 && s < 62) {
                        long long nc = c << s;
                        if (nc >= -2147483647LL && nc <= 2147483647LL) {
                            sprintf(line_ptrs[i], "    movq $%lld, %%r11\n", nc);
                            line_ptrs[i + 1][0] = 0; eliminated += 1; i += 2; continue;
                        }
                    } else if (strcmp(l2, "    addq %r11, %r11\n") == 0) {
                        long long nc = c * 2;
                        if (nc >= -2147483647LL && nc <= 2147483647LL) {
                            sprintf(line_ptrs[i], "    movq $%lld, %%r11\n", nc);
                            line_ptrs[i + 1][0] = 0; eliminated += 1; i += 2; continue;
                        }
                    } else if (parse_imm_line(l2, "    imulq $", ", %r11\n", &s)) {
                        long long nc = c * s;
                        if (nc >= -2147483647LL && nc <= 2147483647LL) {
                            sprintf(line_ptrs[i], "    movq $%lld, %%r11\n", nc);
                            line_ptrs[i + 1][0] = 0; eliminated += 1; i += 2; continue;
                        }
                    } else if ((strcmp(l2, "    addq %r11, %rax\n") == 0 || strcmp(l2, "    subq %r11, %rax\n") == 0) &&
                               c >= -2147483647LL && c <= 2147483647LL) {
                        const char *aop = (strncmp(l2, "    addq", 8) == 0) ? "addq" : "subq";
                        sprintf(line_ptrs[i], "    %s $%lld, %%rax\n", aop, c);
                        line_ptrs[i + 1][0] = 0; eliminated += 1; i += 2; continue;
                    }
                }
            }

            /* 4a. leaq disp(%rbp), %rax + addq $c, %rax -> leaq (disp+c)(%rbp), %rax */
            if ((pmask & 0x004U) && strncmp(l1, "    leaq ", 9) == 0 && strstr(l1, "(%rbp), %rax\n") && i + 1 < nlines) {
                long long d1 = 0, d2 = 0;
                if (parse_imm_line(l1, "    leaq ", "(%rbp), %rax\n", &d1) &&
                    parse_imm_line(line_ptrs[i + 1], "    addq $", ", %rax\n", &d2)) {
                    sprintf(line_ptrs[i], "    leaq %lld(%%rbp), %%rax\n", d1 + d2);
                    line_ptrs[i + 1][0] = 0; eliminated += 1; i += 2; continue;
                }
            }

            /* 4b. Base-Displacement Local Load & Store Folding */
            if ((pmask & 0x004U) && strncmp(l1, "    leaq ", 9) == 0 && strstr(l1, "(%rbp), %rax\n") && i + 1 < nlines) {
                char disp[64];
                if (sscanf(l1, "    leaq %63[^(](%%rbp), %%rax", disp) == 1) {
                    char *l2 = line_ptrs[i + 1];
                    const char *op = NULL;
                    const char *dest = "%rax";
                    if (strcmp(l2, "    movslq (%rax), %rax\n") == 0) { op = "movslq"; dest = "%rax"; }
                    else if (strcmp(l2, "    movq (%rax), %rax\n") == 0) { op = "movq"; dest = "%rax"; }
                    else if (strcmp(l2, "    movl (%rax), %eax\n") == 0) { op = "movl"; dest = "%eax"; }
                    else if (strcmp(l2, "    movzbl (%rax), %eax\n") == 0) { op = "movzbl"; dest = "%eax"; }
                    else if (strcmp(l2, "    movzwl (%rax), %eax\n") == 0) { op = "movzwl"; dest = "%eax"; }
                    else if (strcmp(l2, "    movsbq (%rax), %rax\n") == 0) { op = "movsbq"; dest = "%rax"; }
                    else if (strcmp(l2, "    movswq (%rax), %rax\n") == 0) { op = "movswq"; dest = "%rax"; }
                    else if (strcmp(l2, "    movss (%rax), %xmm0\n") == 0) { op = "movss"; dest = "%xmm0"; }
                    else if (strcmp(l2, "    movsd (%rax), %xmm0\n") == 0) { op = "movsd"; dest = "%xmm0"; }
                    if (op) {
                        sprintf(line_ptrs[i], "    %s %s(%%rbp), %s\n", op, disp, dest);
                        line_ptrs[i + 1][0] = 0; eliminated += 1; i += 2; continue;
                    }
                    {
                        const char *sop = NULL, *src = NULL;
                        if (strcmp(l2, "    movl %r11d, (%rax)\n") == 0) { sop = "movl"; src = "%r11d"; }
                        else if (strcmp(l2, "    movq %r11, (%rax)\n") == 0) { sop = "movq"; src = "%r11"; }
                        else if (strcmp(l2, "    movb %r11b, (%rax)\n") == 0) { sop = "movb"; src = "%r11b"; }
                        else if (strcmp(l2, "    movw %r11w, (%rax)\n") == 0) { sop = "movw"; src = "%r11w"; }
                        if (sop) {
                            sprintf(line_ptrs[i], "    %s %s, %s(%%rbp)\n", sop, src, disp);
                            line_ptrs[i + 1][0] = 0; eliminated += 1; i += 2; continue;
                        }
                    }
                }
            }

            /* 4c. Consecutive addq $c1, %rax + addq $c2, %rax & Struct-Member Offset Load/Store Folding */
            if ((pmask & 0x004U) && strncmp(l1, "    addq $", 10) == 0 && strstr(l1, ", %rax\n") && i + 1 < nlines) {
                long long d1 = 0, d2 = 0;
                char *l2 = line_ptrs[i + 1];
                if (parse_imm_line(l1, "    addq $", ", %rax\n", &d1) &&
                    parse_imm_line(l2, "    addq $", ", %rax\n", &d2)) {
                    long long sum = d1 + d2;
                    if (sum == 0) {
                        line_ptrs[i][0] = 0; line_ptrs[i + 1][0] = 0; eliminated += 2; i += 2; continue;
                    } else if (sum >= -2147483647LL && sum <= 2147483647LL) {
                        sprintf(line_ptrs[i], "    addq $%lld, %%rax\n", sum);
                        line_ptrs[i + 1][0] = 0; eliminated += 1; i += 2; continue;
                    }
                }
                char imm[64], op[16], dst[16];
                if (sscanf(l1, "    addq $%63[^,], %%rax", imm) == 1) {
                    if (strstr(l2, " (%rax), %") &&
                        (strncmp(l2, "    movq (", 10) == 0 || strncmp(l2, "    movslq (", 12) == 0 ||
                         strncmp(l2, "    movl (", 10) == 0 || strncmp(l2, "    movzbl (", 12) == 0 ||
                         strncmp(l2, "    movzwl (", 12) == 0 || strncmp(l2, "    movsbq (", 12) == 0 ||
                         strncmp(l2, "    movswq (", 12) == 0 || strncmp(l2, "    movss (", 11) == 0 ||
                         strncmp(l2, "    movsd (", 11) == 0) &&
                        sscanf(l2, "    %15s (%%rax), %15s", op, dst) == 2) {
                        sprintf(line_ptrs[i], "    %s %s(%%rax), %s\n", op, imm, dst);
                        line_ptrs[i + 1][0] = 0; eliminated += 1; i += 2; continue;
                    }
                    if (i + 2 < nlines && strcmp(l2, "    popq %r11\n") == 0) {
                        char *l3 = line_ptrs[i + 2];
                        const char *sop = NULL, *src = NULL;
                        if (strcmp(l3, "    movl %r11d, (%rax)\n") == 0) { sop = "movl"; src = "%r11d"; }
                        else if (strcmp(l3, "    movq %r11, (%rax)\n") == 0) { sop = "movq"; src = "%r11"; }
                        else if (strcmp(l3, "    movb %r11b, (%rax)\n") == 0) { sop = "movb"; src = "%r11b"; }
                        else if (strcmp(l3, "    movw %r11w, (%rax)\n") == 0) { sop = "movw"; src = "%r11w"; }
                        if (sop) {
                            sprintf(line_ptrs[i], "    popq %%r11\n");
                            sprintf(line_ptrs[i + 1], "    %s %s, %s(%%rax)\n", sop, src, imm);
                            line_ptrs[i + 2][0] = 0; eliminated += 1; i += 2; continue;
                        }
                    }
                }
            }

            /* 4d. Opt-In Tier-2 Callee-Saved Pointer Base-Register Displacement Folding */
            if (opt_ptr_res && (pmask & 0x004U) && i + 1 < nlines) {
                char creg[8];
                if (parse_callee_reg_to_rax(l1, creg)) {
                    char *l2 = line_ptrs[i + 1];
                    size_t l2_len = strlen(l2);
                    if (strstr(l2, "(%rax), %rax\n") || strstr(l2, "(%rax), %eax\n")) {
                        if (strncmp(l2, "    movq ", 9) == 0 || strncmp(l2, "    movslq ", 11) == 0 ||
                            strncmp(l2, "    movl ", 9) == 0 || strncmp(l2, "    movzbl ", 11) == 0 ||
                            strncmp(l2, "    movzbq ", 11) == 0 || strncmp(l2, "    movzwl ", 11) == 0 ||
                            strncmp(l2, "    movzwq ", 11) == 0 || strncmp(l2, "    movsbq ", 11) == 0 ||
                            strncmp(l2, "    movswq ", 11) == 0) {
                            if (replace_paren_rax_with_reg(l2, creg)) {
                                line_ptrs[i][0] = 0; eliminated += 1; i += 2; continue;
                            }
                        }
                    }
                    if (((strncmp(l2, "    movsd ", 10) == 0 || strncmp(l2, "    movss ", 10) == 0) &&
                         strstr(l2, "(%rax), %xmm0\n") != NULL) ||
                        (l2_len > 10 && strcmp(l2 + l2_len - 7, "(%rax)\n") == 0 &&
                         (strncmp(l2, "    movsd %xmm0, ", 17) == 0 || strncmp(l2, "    movss %xmm0, ", 17) == 0 ||
                          strncmp(l2, "    movq %r11, ", 15) == 0 || strncmp(l2, "    movl %r11d, ", 16) == 0 ||
                          strncmp(l2, "    movw %r11w, ", 16) == 0 || strncmp(l2, "    movb %r11b, ", 16) == 0))) {
                        if (i + 2 < nlines && is_rax_dead_forward(line_ptrs, nlines, i + 2, 1) &&
                            replace_paren_rax_with_reg(l2, creg)) {
                            line_ptrs[i][0] = 0; eliminated += 1; i += 2; continue;
                        }
                    }
                    if (i + 3 < nlines && strcmp(l2, "    popq %r11\n") == 0) {
                        char *l3 = line_ptrs[i + 2];
                        size_t l3_len = strlen(l3);
                        if (l3_len > 10 && strcmp(l3 + l3_len - 7, "(%rax)\n") == 0 &&
                            (strncmp(l3, "    movq %r11, ", 15) == 0 || strncmp(l3, "    movl %r11d, ", 16) == 0 ||
                             strncmp(l3, "    movw %r11w, ", 16) == 0 || strncmp(l3, "    movb %r11b, ", 16) == 0) &&
                            is_rax_dead_forward(line_ptrs, nlines, i + 3, 1) &&
                            replace_paren_rax_with_reg(l3, creg)) {
                            line_ptrs[i][0] = 0; eliminated += 1; i += 3; continue;
                        }
                    }
                }
            }

            /* 5a. Redundant GPR<->XMM Roundtrip & Direct XMM Store */
            if ((pmask & 0x008U) && (strcmp(l1, "    movd %xmm0, %eax\n") == 0 || strcmp(l1, "    movq %xmm0, %rax\n") == 0) && i + 1 < nlines) {
                if (strcmp(line_ptrs[i + 1], "    movd %eax, %xmm0\n") == 0 || strcmp(line_ptrs[i + 1], "    movq %rax, %xmm0\n") == 0) {
                    line_ptrs[i + 1][0] = 0; eliminated += 1;
                    if (i + 2 < nlines && (strcmp(line_ptrs[i + 2], "    subq $8, %rsp\n") == 0 ||
                                           strcmp(line_ptrs[i + 2], "    movss (%rsp), %xmm1\n") == 0 ||
                                           strcmp(line_ptrs[i + 2], "    movsd (%rsp), %xmm1\n") == 0)) {
                        line_ptrs[i][0] = 0; eliminated += 1;
                    }
                    i += 2; continue;
                }
            }
            if ((pmask & 0x008U) && (strcmp(l1, "    movd %xmm0, %eax\n") == 0 || strcmp(l1, "    movq %xmm0, %rax\n") == 0) &&
                i + 2 < nlines && strcmp(line_ptrs[i + 1], "    movq %rax, %r11\n") == 0) {
                char *l3 = line_ptrs[i + 2];
                int is_f32_store = (strncmp(l3, "    movl %r11d, ", 16) == 0);
                int is_f64_store = (strncmp(l3, "    movq %r11, ", 15) == 0 && strncmp(l1, "    movq", 8) == 0);
                if ((is_f32_store || is_f64_store) && (strstr(l3, "(%rbp)\n") || strstr(l3, "(%rax)\n"))) {
                    const char *xop = is_f64_store ? "movsd" : "movss";
                    int mlen = is_f64_store ? 15 : 16;
                    int has_trailing = (i + 3 < nlines && strcmp(line_ptrs[i + 3], "    movq %r11, %rax\n") == 0);
                    int k_after = has_trailing ? (i + 4) : (i + 3);
                    char mem[64];
                    if (is_r11_dead_forward(line_ptrs, nlines, k_after) && sscanf(l3 + mlen, "%63s", mem) == 1) {
                        char orig_l1[32];
                        strcpy(orig_l1, l1);
                        sprintf(line_ptrs[i], "    %s %%xmm0, %s\n", xop, mem);
                        strcpy(line_ptrs[i + 1], orig_l1);
                        line_ptrs[i + 2][0] = 0; eliminated += 1;
                        if (has_trailing) {
                            line_ptrs[i + 3][0] = 0; eliminated += 1;
                        }
                        i += 1; continue;
                    }
                } else if (i + 3 < nlines &&
                           ((strncmp(l3, "    movq ", 9) == 0 && strstr(l3, "(%rbp), %rax\n")) ||
                            (opt_ptr_res && parse_callee_reg_to_rax(l3, NULL)))) {
                    char *l4 = line_ptrs[i + 3];
                    int is_f32_ind = (strncmp(l4, "    movl %r11d, ", 16) == 0);
                    int is_f64_ind = (strncmp(l4, "    movq %r11, ", 15) == 0 && strncmp(l1, "    movq", 8) == 0);
                    long long field_disp = 0;
                    if ((is_f32_ind || is_f64_ind) && strstr(l4, "(%rax)\n")) {
                        const char *xop = is_f64_ind ? "movsd" : "movss";
                        int mlen = is_f64_ind ? 15 : 16;
                        int has_trailing = (i + 4 < nlines && strcmp(line_ptrs[i + 4], "    movq %r11, %rax\n") == 0);
                        int k_after = has_trailing ? (i + 5) : (i + 4);
                        char load_ln[64], mem[64], orig_l1[32];
                        if (is_r11_dead_forward(line_ptrs, nlines, k_after) &&
                            (has_trailing || is_rax_dead_forward(line_ptrs, nlines, k_after, 1)) &&
                            strlen(l3) < 63 && sscanf(l4 + mlen, "%63s", mem) == 1) {
                            strcpy(orig_l1, l1);
                            strcpy(load_ln, l3);
                            strcpy(line_ptrs[i], load_ln);
                            sprintf(line_ptrs[i + 1], "    %s %%xmm0, %s\n", xop, mem);
                            strcpy(line_ptrs[i + 2], orig_l1);
                            line_ptrs[i + 3][0] = 0; eliminated += 1;
                            if (has_trailing) {
                                line_ptrs[i + 4][0] = 0; eliminated += 1;
                            }
                            i += 2; continue;
                        }
                    } else if ((pmask & 0x100U) && i + 4 < nlines &&
                               parse_imm_line(l4, "    addq $", ", %rax\n", &field_disp) &&
                               field_disp >= -2147483647LL && field_disp <= 2147483647LL) {
                        char *l5 = line_ptrs[i + 4];
                        int is_f32_f = (strcmp(l5, "    movl %r11d, (%rax)\n") == 0);
                        int is_f64_f = (strcmp(l5, "    movq %r11, (%rax)\n") == 0 && strncmp(l1, "    movq", 8) == 0);
                        int has_trailing = (i + 5 < nlines && strcmp(line_ptrs[i + 5], "    movq %r11, %rax\n") == 0);
                        int k_after = has_trailing ? (i + 6) : (i + 5);
                        if ((is_f32_f || is_f64_f) && strlen(l3) < 63 &&
                            is_r11_dead_forward(line_ptrs, nlines, k_after) &&
                            (has_trailing || is_rax_dead_forward(line_ptrs, nlines, k_after, 1))) {
                            const char *xop = is_f64_f ? "movsd" : "movss";
                            char load_ln[64], orig_l1[32];
                            strcpy(orig_l1, l1);
                            strcpy(load_ln, l3);
                            strcpy(line_ptrs[i], load_ln);
                            sprintf(line_ptrs[i + 1], "    %s %%xmm0, %lld(%%rax)\n", xop, field_disp);
                            strcpy(line_ptrs[i + 2], orig_l1);
                            line_ptrs[i + 3][0] = 0;
                            line_ptrs[i + 4][0] = 0;
                            eliminated += 2;
                            if (has_trailing) {
                                line_ptrs[i + 5][0] = 0;
                                eliminated += 1;
                            }
                            i += 2; continue;
                        }
                    }
                } else if (i + 4 < nlines && strcmp(l1, "    movq %xmm0, %rax\n") == 0 &&
                           strcmp(l3, "    popq %rax\n") == 0 &&
                           strcmp(line_ptrs[i + 3], "    movq %rax, %xmm0\n") == 0 &&
                           strcmp(line_ptrs[i + 4], "    movq %r11, %xmm1\n") == 0) {
                    if (is_r11_dead_forward(line_ptrs, nlines, i + 5)) {
                        sprintf(line_ptrs[i], "    movaps %%xmm0, %%xmm1\n");
                        sprintf(line_ptrs[i + 1], "    popq %%rax\n");
                        sprintf(line_ptrs[i + 2], "    movq %%rax, %%xmm0\n");
                        line_ptrs[i + 3][0] = 0;
                        line_ptrs[i + 4][0] = 0;
                        eliminated += 2;
                        i += 3; continue;
                    }
                }
            }

            /* 5b. Bounded-Window SSE Stack Spill Elision */
            if ((pmask & 0x008U) && strcmp(l1, "    subq $8, %rsp\n") == 0 && i + 3 < nlines &&
                (strcmp(line_ptrs[i + 1], "    movss %xmm0, (%rsp)\n") == 0 || strcmp(line_ptrs[i + 1], "    movsd %xmm0, (%rsp)\n") == 0)) {
                int matched_spill = 0;
                int limit = (i + 22 < nlines - 1) ? (i + 22) : (nlines - 2);
                for (int j = i + 2; j <= limit; j++) {
                    char *mj = line_ptrs[j];
                    if (mj[0] == 0 || is_asm_meta_or_flit(mj)) continue;
                    if ((strcmp(mj, "    movss (%rsp), %xmm1\n") == 0 || strcmp(mj, "    movsd (%rsp), %xmm1\n") == 0) &&
                        strcmp(line_ptrs[j + 1], "    addq $8, %rsp\n") == 0) {
                        if (j > i + 2) {
                            sprintf(line_ptrs[i], "    movaps %%xmm0, %%xmm1\n");
                            line_ptrs[i + 1][0] = 0;
                            line_ptrs[j][0] = 0;
                            line_ptrs[j + 1][0] = 0;
                            eliminated += 3;
                            matched_spill = 1;
                        }
                        break;
                    }
                    if (strstr(mj, "%rsp") || strstr(mj, "%xmm1") ||
                        strncmp(mj, "    call", 8) == 0 || strncmp(mj, "    j", 5) == 0 ||
                        strncmp(mj, "    push", 8) == 0 || strncmp(mj, "    pop", 7) == 0 ||
                        strncmp(mj, "    ret", 7) == 0 || mj[0] != ' ') {
                        break;
                    }
                }
                if (matched_spill) {
                    i += 2; continue;
                }
            }

            /* 5c. Dead GPR Mirror before SSE Operation, Direct Float Store & XMM Call Argument Stack Bypass */
            if ((pmask & 0x008U) && (strcmp(l1, "    movq %xmm0, %rax\n") == 0 || strcmp(l1, "    movd %xmm0, %eax\n") == 0) && i + 3 < nlines &&
                strcmp(line_ptrs[i + 1], "    movq %rax, %r11\n") == 0 &&
                strcmp(line_ptrs[i + 2], "    popq %rax\n") == 0 &&
                (strcmp(line_ptrs[i + 3], "    movl %r11d, (%rax)\n") == 0 || strcmp(line_ptrs[i + 3], "    movq %r11, (%rax)\n") == 0)) {
                const char *xst = (strcmp(line_ptrs[i + 3], "    movl %r11d, (%rax)\n") == 0) ? "movss" : "movsd";
                char orig_l1[32];
                strcpy(orig_l1, l1);
                sprintf(line_ptrs[i], "    popq %%rax\n");
                sprintf(line_ptrs[i + 1], "    %s %%xmm0, (%%rax)\n", xst);
                strcpy(line_ptrs[i + 2], orig_l1);
                line_ptrs[i + 3][0] = 0; eliminated += 1;
                if (i + 4 < nlines && strcmp(line_ptrs[i + 4], "    movq %r11, %rax\n") == 0) {
                    line_ptrs[i + 4][0] = 0; eliminated += 1;
                }
                i += 2; continue;
            }
            if ((pmask & 0x008U) && (strcmp(l1, "    movq %xmm0, %rax\n") == 0 || strcmp(l1, "    movd %xmm0, %eax\n") == 0) && i + 3 < nlines &&
                strcmp(line_ptrs[i + 1], "    pushq %rax\n") == 0) {
                int sdepth = 0, found_j = -1;
                char txmm[16] = {0};
                int limit = (i + 28 < nlines - 1) ? (i + 28) : (nlines - 2);
                for (int j = i + 2; j <= limit; j++) {
                    char *mj = line_ptrs[j];
                    if (mj[0] == 0 || strncmp(mj, "    .loc ", 9) == 0 || strncmp(mj, "    .file ", 10) == 0) continue;
                    if (sdepth == 0 && strcmp(mj, "    popq %rax\n") == 0 &&
                        (strncmp(line_ptrs[j + 1], "    movq %rax, %xmm", 19) == 0 || strncmp(line_ptrs[j + 1], "    movd %eax, %xmm", 19) == 0)) {
                        if (sscanf(line_ptrs[j + 1] + 15, "%15s", txmm) == 1) {
                            int touched = 0;
                            for (int k = i + 2; k < j; k++) {
                                if (line_ptrs[k][0] != 0 && strstr(line_ptrs[k], txmm)) { touched = 1; break; }
                            }
                            if (!touched) {
                                int nk = j + 2;
                                while (nk < nlines && (line_ptrs[nk][0] == 0 || strncmp(line_ptrs[nk], "    .loc ", 9) == 0 || strncmp(line_ptrs[nk], "    .file ", 10) == 0 || strncmp(line_ptrs[nk], "    movaps ", 11) == 0)) nk++;
                                if (nk < nlines) {
                                    int nk_len = (int)strlen(line_ptrs[nk]);
                                    if (strcmp(line_ptrs[nk], "    popq %rax\n") == 0 || strcmp(line_ptrs[nk], "    xorl %eax, %eax\n") == 0 ||
                                        (nk_len > 16 && strncmp(line_ptrs[nk], "    movl $", 10) == 0 && strcmp(line_ptrs[nk] + nk_len - 7, ", %eax\n") == 0)) {
                                        found_j = j;
                                    }
                                }
                            }
                        }
                        break;
                    }
                    if (strncmp(mj, "    pushq ", 10) == 0 || strcmp(mj, "    subq $8, %rsp\n") == 0) sdepth++;
                    else if (strncmp(mj, "    popq ", 9) == 0 || strcmp(mj, "    addq $8, %rsp\n") == 0) { if (sdepth == 0) break; sdepth--; }
                    else if (strstr(mj, "%rsp") || strncmp(mj, "    call", 8) == 0 || strncmp(mj, "    j", 5) == 0 || strncmp(mj, "    ret", 7) == 0 || (mj[0] != ' ' && strncmp(mj, ".LS_flit_", 9) != 0 && strncmp(mj, ".LC", 3) != 0)) break;
                }
                if (found_j != -1) {
                    if (strcmp(txmm, "%xmm0") == 0) {
                        line_ptrs[i][0] = 0; line_ptrs[i + 1][0] = 0;
                        line_ptrs[found_j][0] = 0; line_ptrs[found_j + 1][0] = 0;
                        eliminated += 4; i += 2; continue;
                    } else {
                        sprintf(line_ptrs[i], "    movaps %%xmm0, %s\n", txmm);
                        line_ptrs[i + 1][0] = 0;
                        line_ptrs[found_j][0] = 0; line_ptrs[found_j + 1][0] = 0;
                        eliminated += 3; i += 2; continue;
                    }
                }
            }
            if ((pmask & 0x008U) && (strcmp(l1, "    movq %xmm0, %rax\n") == 0 || strcmp(l1, "    movd %xmm0, %eax\n") == 0) &&
                i + 1 < nlines && is_rax_dead_forward(line_ptrs, nlines, i + 1, 1)) {
                line_ptrs[i][0] = 0; eliminated += 1; i += 1; continue;
            }
            /* 5d. CEGO Redundant Immediate Frame Store-Reload Elision */
            if (opt_cego && (pmask & 0x008U) &&
                (strncmp(l1, "    movsd %xmm0, ", 17) == 0 || strncmp(l1, "    movss %xmm0, ", 17) == 0) &&
                strstr(l1, "(%rbp)\n") != NULL) {
                char mem[64];
                if (sscanf(l1 + 17, "%63s", mem) == 1 && (mem[0] == '-' || (mem[0] >= '0' && mem[0] <= '9'))) {
                    const char *mop = (strncmp(l1, "    movsd", 9) == 0) ? "movsd" : "movss";
                    char expected[96];
                    snprintf(expected, sizeof(expected), "    %s %s, %%xmm0\n", mop, mem);
                    int k = i + 1;
                    while (k < nlines &&
                           (line_ptrs[k][0] == 0 || line_ptrs[k][0] == '#' ||
                            strncmp(line_ptrs[k], "    .loc ", 9) == 0 ||
                            strncmp(line_ptrs[k], "    .file ", 10) == 0)) {
                        k++;
                    }
                    if (k < nlines && strcmp(line_ptrs[k], expected) == 0) {
                        line_ptrs[k][0] = 0;
                        eliminated += 1;
                    }
                }
            }

            /* 6. DPO-Evolved Reverse-Coupled Register Back-Propagation & Commutative Pop Fusion */
            if ((pmask & 0x080U) && (strncmp(l1, "    movss ", 10) == 0 || strncmp(l1, "    movsd ", 10) == 0) &&
                strstr(l1, "(%rbp), %xmm0\n") && i + 2 < nlines &&
                strcmp(line_ptrs[i + 1], "    movaps %xmm0, %xmm1\n") == 0) {
                int k = i + 2;
                while (k < nlines && (line_ptrs[k][0] == 0 || strncmp(line_ptrs[k], "    .loc ", 9) == 0 || strncmp(line_ptrs[k], "    .file ", 10) == 0)) k++;
                if (k < nlines) {
                    char *nl = line_ptrs[k];
                    if (((strncmp(nl, "    movss ", 10) == 0 || strncmp(nl, "    movsd ", 10) == 0) &&
                         (strstr(nl, "(%rbp), %xmm0\n") || strstr(nl, "(%rip), %xmm0\n"))) ||
                        strcmp(nl, "    pxor %xmm0, %xmm0\n") == 0) {
                        int l1_len = (int)strlen(l1);
                        if (l1_len > 14) {
                            l1[l1_len - 2] = '1';
                            line_ptrs[i + 1][0] = 0;
                            eliminated += 1; i += 2; continue;
                        }
                    }
                }
            }
            if ((pmask & 0x080U) && i + 1 < nlines && strcmp(line_ptrs[i + 1], "    movl %eax, %eax\n") == 0) {
                int l1_len = (int)strlen(l1);
                long long imm = -1;
                if (strcmp(l1, "    xorl %eax, %eax\n") == 0 || strcmp(l1, "    movzbl %al, %eax\n") == 0 ||
                    (l1_len > 16 && strncmp(l1, "    movl $", 10) == 0 && strcmp(l1 + l1_len - 7, ", %eax\n") == 0) ||
                    (parse_imm_line(l1, "    movq $", ", %rax\n", &imm) && imm >= 0 && imm <= 2147483647LL)) {
                    line_ptrs[i + 1][0] = 0;
                    eliminated += 1;
                }
            }
            if (pmask & 0x100U) {
                int l1_len = (int)strlen(l1);
                if (l1_len > 12 && strcmp(l1 + l1_len - 7, ", %rax\n") == 0 &&
                    ((strncmp(l1, "    leaq ", 9) == 0 && (strstr(l1, "(%rbp), %rax\n") || strstr(l1, "(%rip), %rax\n"))) ||
                     (strncmp(l1, "    movq ", 9) == 0 && (strstr(l1, "(%rbp), %rax\n") || strstr(l1, "(%rip), %rax\n"))) ||
                     (strncmp(l1, "    movslq ", 11) == 0 && (strstr(l1, "(%rbp), %rax\n") || strstr(l1, "(%rip), %rax\n"))) ||
                     strncmp(l1, "    movq $", 10) == 0)) {
                    int k1 = i + 1;
                    while (k1 < nlines && (line_ptrs[k1][0] == 0 || strncmp(line_ptrs[k1], "    .loc ", 9) == 0 || strncmp(line_ptrs[k1], "    .file ", 10) == 0)) k1++;
                    if (k1 < nlines && strcmp(line_ptrs[k1], "    movq %rax, %r11\n") == 0) {
                        int k2 = k1 + 1;
                        while (k2 < nlines && (line_ptrs[k2][0] == 0 || strncmp(line_ptrs[k2], "    .loc ", 9) == 0 || strncmp(line_ptrs[k2], "    .file ", 10) == 0)) k2++;
                        if (k2 < nlines) {
                            char *nl = line_ptrs[k2];
                            int nlen = (int)strlen(nl);
                            if ((strncmp(nl, "    leaq ", 9) == 0 && (strstr(nl, "(%rbp), %rax\n") || strstr(nl, "(%rip), %rax\n"))) ||
                                (strncmp(nl, "    movq ", 9) == 0 && (strstr(nl, "(%rbp), %rax\n") || strstr(nl, "(%rip), %rax\n"))) ||
                                (strncmp(nl, "    movslq ", 11) == 0 && (strstr(nl, "(%rbp), %rax\n") || strstr(nl, "(%rip), %rax\n"))) ||
                                (nlen > 16 && strncmp(nl, "    movq $", 10) == 0 && strcmp(nl + nlen - 7, ", %rax\n") == 0) ||
                                strcmp(nl, "    xorl %eax, %eax\n") == 0 ||
                                strcmp(nl, "    popq %rax\n") == 0) {
                                memcpy(l1 + l1_len - 7, ", %r11\n", 7);
                                line_ptrs[k1][0] = 0;
                                eliminated += 1; i = k2; continue;
                            }
                        }
                    } else if (k1 < nlines && strcmp(line_ptrs[k1], "    pushq %rax\n") == 0) {
                        int k2 = k1 + 1;
                        while (k2 < nlines && (line_ptrs[k2][0] == 0 || strncmp(line_ptrs[k2], "    .loc ", 9) == 0 || strncmp(line_ptrs[k2], "    .file ", 10) == 0)) k2++;
                        if (k2 < nlines) {
                            char *nl = line_ptrs[k2];
                            int nlen = (int)strlen(nl);
                            if ((strncmp(nl, "    leaq ", 9) == 0 && (strstr(nl, "(%rbp), %rax\n") || strstr(nl, "(%rip), %rax\n"))) ||
                                (strncmp(nl, "    movq ", 9) == 0 && (strstr(nl, "(%rbp), %rax\n") || strstr(nl, "(%rip), %rax\n"))) ||
                                (strncmp(nl, "    movslq ", 11) == 0 && (strstr(nl, "(%rbp), %rax\n") || strstr(nl, "(%rip), %rax\n"))) ||
                                (nlen > 16 && strncmp(nl, "    movq $", 10) == 0 && strcmp(nl + nlen - 7, ", %rax\n") == 0) ||
                                strcmp(nl, "    xorl %eax, %eax\n") == 0) {
                                int k3 = k2 + 1;
                                while (k3 < nlines && (line_ptrs[k3][0] == 0 || strncmp(line_ptrs[k3], "    .loc ", 9) == 0 || strncmp(line_ptrs[k3], "    .file ", 10) == 0)) k3++;
                                if (k3 < nlines && strncmp(line_ptrs[k3], "    addq $", 10) == 0 && strstr(line_ptrs[k3], ", %rax\n")) {
                                    k3++;
                                    while (k3 < nlines && (line_ptrs[k3][0] == 0 || strncmp(line_ptrs[k3], "    .loc ", 9) == 0 || strncmp(line_ptrs[k3], "    .file ", 10) == 0)) k3++;
                                }
                                if (k3 < nlines && strcmp(line_ptrs[k3], "    popq %r11\n") == 0) {
                                    memcpy(l1 + l1_len - 7, ", %r11\n", 7);
                                    line_ptrs[k1][0] = 0;
                                    line_ptrs[k3][0] = 0;
                                    eliminated += 2; i = k2; continue;
                                }
                            }
                        }
                    }
                }
            }
            if ((pmask & 0x010U) && bpass == (max_bpass - 1) && strcmp(l1, "    movq %rax, %r11\n") == 0 && i + 2 < nlines &&
                strcmp(line_ptrs[i + 1], "    popq %rax\n") == 0) {
                char *l3 = line_ptrs[i + 2];
                if (strcmp(l3, "    addq %r11, %rax\n") == 0 ||
                    strcmp(l3, "    imulq %r11, %rax\n") == 0 ||
                    strcmp(l3, "    andq %r11, %rax\n") == 0 ||
                    strcmp(l3, "    orq %r11, %rax\n") == 0 ||
                    strcmp(l3, "    xorq %r11, %rax\n") == 0) {
                    sprintf(line_ptrs[i], "    popq %%r11\n");
                    line_ptrs[i + 1][0] = 0;
                    eliminated += 1;
                    i += 1; continue;
                }
            }

            /* 7. Dead %rax/%eax Write Before Immediate Overwrite & Ping-Pong Moves */
            if ((pmask & 0x020U) && strcmp(l1, "    movq %rax, %r11\n") == 0 && i + 1 < nlines) {
                if (strcmp(line_ptrs[i + 1], "    movq %r11, %rax\n") == 0) {
                    line_ptrs[i + 1][0] = 0; eliminated += 1; i += 2; continue;
                }
                if (strcmp(line_ptrs[i + 1], "    movq %rax, %r11\n") == 0) {
                    line_ptrs[i][0] = 0; eliminated += 1; i += 1; continue;
                }
            }
            if ((pmask & 0x020U) && (strcmp(l1, "    movq %r11, %rax\n") == 0 || strcmp(l1, "    movd %xmm0, %eax\n") == 0 ||
                strcmp(l1, "    movq %xmm0, %rax\n") == 0 || strcmp(l1, "    movq %rdx, %rax\n") == 0) &&
                i + 1 < nlines && is_rax_dead_forward(line_ptrs, nlines, i + 1, 1)) {
                line_ptrs[i][0] = 0; eliminated += 1; i += 1; continue;
            }

            i++;
        }
    }

    /* 8. Intra-Function Sound Dataflow %rsp 16-Byte Call Alignment Elision */
    nlines = compact_peep_lines_ex(line_ptrs, nlines, hoist_loc);
    if ((pmask & 0x040U) && nlines >= 20) {
        typedef struct {
            char name[96];
            int entry_parity;
            int used;
        } RspLblEntry;
        int lbl_cap = 32768; /* power-of-2 open-address hash table (O(1) per label) */
        RspLblEntry *lbl_map = (RspLblEntry *)calloc((size_t)lbl_cap, sizeof(RspLblEntry));
        if (lbl_map) {
            int fn_i = 0;
            int fn_epoch = 0;
            while (fn_i < nlines) {
                if (strcmp(line_ptrs[fn_i], "    movq %rsp, %rbp\n") != 0) {
                    fn_i++;
                    continue;
                }
                fn_epoch++;
                int fn_end = fn_i + 1;
                while (fn_end < nlines && strcmp(line_ptrs[fn_end], "    .cfi_startproc\n") != 0 &&
                       strcmp(line_ptrs[fn_end], "    movq %rsp, %rbp\n") != 0) {
                    fn_end++;
                }
                int pass_idx, changed = 1;
                for (pass_idx = 0; pass_idx < 5 && changed; pass_idx++) {
                    int p = 0;
                    changed = 0;
                    int k = fn_i + 1;
                    while (k < fn_end) {
                        char *l = line_ptrs[k];
                        if (!l || l[0] == 0) { k++; continue; }
                        if (strncmp(l, "    .loc ", 9) == 0 || strncmp(l, "    .file ", 10) == 0 ||
                            strncmp(l, "    .section ", 13) == 0 || strncmp(l, "    .p2align", 12) == 0 ||
                            strncmp(l, "    .quad ", 10) == 0 || strncmp(l, "    .long ", 10) == 0 ||
                            strcmp(l, "    .text\n") == 0 || strncmp(l, "    .cfi_", 9) == 0 ||
                            strncmp(l, ".LS_flit_", 9) == 0 || strncmp(l, ".LC", 3) == 0 ||
                            l[0] == '#') {
                            k++; continue;
                        }
                        if (strcmp(l, "    movq %rsp, %r11\n") == 0 && k + 10 < fn_end &&
                            strcmp(line_ptrs[k + 1], "    andq $15, %r11\n") == 0 &&
                            strcmp(line_ptrs[k + 2], "    testq %r11, %r11\n") == 0 &&
                            (strncmp(line_ptrs[k + 3], "    je .Lcall_aligned_", 22) == 0 ||
                             strncmp(line_ptrs[k + 3], "    je .Lcall_ind_aligned_", 26) == 0) &&
                            strcmp(line_ptrs[k + 4], "    subq $8, %rsp\n") == 0 &&
                            strncmp(line_ptrs[k + 5], "    call ", 9) == 0 &&
                            strcmp(line_ptrs[k + 6], "    addq $8, %rsp\n") == 0 &&
                            (strncmp(line_ptrs[k + 7], "    jmp .Lcall_end_", 19) == 0 ||
                             strncmp(line_ptrs[k + 7], "    jmp .Lcall_ind_end_", 23) == 0) &&
                            (strncmp(line_ptrs[k + 8], ".Lcall_aligned_", 15) == 0 ||
                             strncmp(line_ptrs[k + 8], ".Lcall_ind_aligned_", 19) == 0) &&
                            strcmp(line_ptrs[k + 9], line_ptrs[k + 5]) == 0 &&
                            (strncmp(line_ptrs[k + 10], ".Lcall_end_", 11) == 0 ||
                             strncmp(line_ptrs[k + 10], ".Lcall_ind_end_", 15) == 0)) {
                            k += 11; continue;
                        }
                        if (l[0] == '.') {
                            const char *col = strchr(l, ':');
                            if (col && (size_t)(col - l) < 95) {
                                int nlen = (int)(col - l);
                                unsigned int h = 2166136261U;
                                for (int hi = 0; hi < nlen; hi++) h = (h ^ (unsigned char)l[hi]) * 16777619U;
                                int mask = lbl_cap - 1, slot = (int)(h & (unsigned int)mask), probes = 0, found = -1;
                                while (probes < 128) {
                                    if (lbl_map[slot].used != fn_epoch) {
                                        lbl_map[slot].used = fn_epoch;
                                        memcpy(lbl_map[slot].name, l, (size_t)nlen);
                                        lbl_map[slot].name[nlen] = '\0';
                                        lbl_map[slot].entry_parity = -2;
                                        found = slot; break;
                                    }
                                    if (strncmp(lbl_map[slot].name, l, (size_t)nlen) == 0 && lbl_map[slot].name[nlen] == '\0') {
                                        found = slot; break;
                                    }
                                    slot = (slot + 1) & mask; probes++;
                                }
                                if (found >= 0) {
                                    int old_p = lbl_map[found].entry_parity;
                                    int next_p = old_p;
                                    if (p != -2) {
                                        if (old_p == -2) next_p = p;
                                        else if (old_p != p) next_p = -1;
                                    }
                                    if (next_p != old_p) { lbl_map[found].entry_parity = next_p; changed = 1; }
                                    p = next_p;
                                } else {
                                    p = -1;
                                }
                                k++; continue;
                            }
                        }
                        if (strncmp(l, "    jmp ", 8) == 0 || strncmp(l, "    j", 5) == 0) {
                            int is_uncond = (strncmp(l, "    jmp ", 8) == 0);
                            char tgt[96];
                            if (sscanf(l + 4, "%*s %95s", tgt) == 1 && tgt[0] == '.') {
                                int nlen = (int)strlen(tgt);
                                unsigned int h = 2166136261U;
                                for (int hi = 0; hi < nlen; hi++) h = (h ^ (unsigned char)tgt[hi]) * 16777619U;
                                int mask = lbl_cap - 1, slot = (int)(h & (unsigned int)mask), probes = 0, found = -1;
                                while (probes < 128) {
                                    if (lbl_map[slot].used != fn_epoch) {
                                        lbl_map[slot].used = fn_epoch;
                                        strcpy(lbl_map[slot].name, tgt);
                                        lbl_map[slot].entry_parity = -2;
                                        found = slot; break;
                                    }
                                    if (strcmp(lbl_map[slot].name, tgt) == 0) { found = slot; break; }
                                    slot = (slot + 1) & mask; probes++;
                                }
                                if (found >= 0 && p != -2) {
                                    int old_p = lbl_map[found].entry_parity;
                                    int next_p = (old_p == -2) ? p : ((old_p == p) ? p : -1);
                                    if (next_p != old_p) { lbl_map[found].entry_parity = next_p; changed = 1; }
                                }
                            }
                            if (is_uncond) p = -2;
                            k++; continue;
                        }
                        if (strcmp(l, "    leave\n") == 0 || strcmp(l, "    ret\n") == 0 || strcmp(l, "    retq\n") == 0) {
                            p = -2; k++; continue;
                        }
                        if (p >= 0) {
                            long long val = 0;
                            if (parse_imm_line(l, "    subq $", ", %rsp\n", &val)) {
                                if ((val % 16) == 8 || (val % 16) == -8) p ^= 1;
                                else if ((val % 16) != 0) p = -1;
                            } else if (parse_imm_line(l, "    addq $", ", %rsp\n", &val)) {
                                if ((val % 16) == 8 || (val % 16) == -8) p ^= 1;
                                else if ((val % 16) != 0) p = -1;
                            } else if (strncmp(l, "    pushq ", 10) == 0 && strcmp(l, "    pushq %rbp\n") != 0) {
                                p ^= 1;
                            } else if (strncmp(l, "    popq ", 9) == 0 && strcmp(l, "    popq %rbp\n") != 0) {
                                p ^= 1;
                            } else if (strstr(l, "%rsp") && !strstr(l, "(%rsp)") &&
                                       strcmp(l, "    movq %rsp, %r11\n") != 0 &&
                                       strcmp(l, "    cmpq %r11, %rsp\n") != 0) {
                                p = -1;
                            }
                        }
                        k++;
                    }
                }
                /* Final elimination pass once parity map has converged */
                int cur_p = 0;
                int k = fn_i + 1;
                while (k < fn_end) {
                    char *l = line_ptrs[k];
                    if (!l || l[0] == 0) { k++; continue; }
                    if (strncmp(l, "    .loc ", 9) == 0 || strncmp(l, "    .file ", 10) == 0 ||
                        strncmp(l, "    .section ", 13) == 0 || strncmp(l, "    .p2align", 12) == 0 ||
                        strncmp(l, "    .quad ", 10) == 0 || strncmp(l, "    .long ", 10) == 0 ||
                        strcmp(l, "    .text\n") == 0 || strncmp(l, "    .cfi_", 9) == 0 ||
                        strncmp(l, ".LS_flit_", 9) == 0 || strncmp(l, ".LC", 3) == 0 ||
                        l[0] == '#') {
                        k++; continue;
                    }
                    if (strcmp(l, "    movq %rsp, %r11\n") == 0 && k + 10 < fn_end &&
                        strcmp(line_ptrs[k + 1], "    andq $15, %r11\n") == 0 &&
                        strcmp(line_ptrs[k + 2], "    testq %r11, %r11\n") == 0 &&
                        (strncmp(line_ptrs[k + 3], "    je .Lcall_aligned_", 22) == 0 ||
                         strncmp(line_ptrs[k + 3], "    je .Lcall_ind_aligned_", 26) == 0) &&
                        strcmp(line_ptrs[k + 4], "    subq $8, %rsp\n") == 0 &&
                        strncmp(line_ptrs[k + 5], "    call ", 9) == 0 &&
                        strcmp(line_ptrs[k + 6], "    addq $8, %rsp\n") == 0 &&
                        (strncmp(line_ptrs[k + 7], "    jmp .Lcall_end_", 19) == 0 ||
                         strncmp(line_ptrs[k + 7], "    jmp .Lcall_ind_end_", 23) == 0) &&
                        (strncmp(line_ptrs[k + 8], ".Lcall_aligned_", 15) == 0 ||
                         strncmp(line_ptrs[k + 8], ".Lcall_ind_aligned_", 19) == 0) &&
                        strcmp(line_ptrs[k + 9], line_ptrs[k + 5]) == 0 &&
                        (strncmp(line_ptrs[k + 10], ".Lcall_end_", 11) == 0 ||
                         strncmp(line_ptrs[k + 10], ".Lcall_ind_end_", 15) == 0)) {
                        if (cur_p == 0) {
                            line_ptrs[k][0] = 0; line_ptrs[k + 1][0] = 0; line_ptrs[k + 2][0] = 0;
                            line_ptrs[k + 3][0] = 0; line_ptrs[k + 4][0] = 0;
                            line_ptrs[k + 6][0] = 0; line_ptrs[k + 7][0] = 0;
                            line_ptrs[k + 8][0] = 0; line_ptrs[k + 9][0] = 0; line_ptrs[k + 10][0] = 0;
                            eliminated += 10;
                        } else if (cur_p == 1) {
                            line_ptrs[k][0] = 0; line_ptrs[k + 1][0] = 0; line_ptrs[k + 2][0] = 0;
                            line_ptrs[k + 3][0] = 0;
                            line_ptrs[k + 7][0] = 0; line_ptrs[k + 8][0] = 0;
                            line_ptrs[k + 9][0] = 0; line_ptrs[k + 10][0] = 0;
                            eliminated += 8;
                        }
                        k += 11; continue;
                    }
                    if (l[0] == '.') {
                        const char *col = strchr(l, ':');
                        if (col && (size_t)(col - l) < 95) {
                            int nlen = (int)(col - l);
                            unsigned int h = 2166136261U;
                            for (int hi = 0; hi < nlen; hi++) h = (h ^ (unsigned char)l[hi]) * 16777619U;
                            int mask = lbl_cap - 1, slot = (int)(h & (unsigned int)mask), probes = 0;
                            cur_p = -1;
                            while (probes < 128 && lbl_map[slot].used == fn_epoch) {
                                if (strncmp(lbl_map[slot].name, l, (size_t)nlen) == 0 && lbl_map[slot].name[nlen] == '\0') {
                                    cur_p = lbl_map[slot].entry_parity; break;
                                }
                                slot = (slot + 1) & mask; probes++;
                            }
                            k++; continue;
                        }
                    }
                    if (strncmp(l, "    jmp ", 8) == 0 || strcmp(l, "    leave\n") == 0 ||
                        strcmp(l, "    ret\n") == 0 || strcmp(l, "    retq\n") == 0) {
                        cur_p = -2; k++; continue;
                    }
                    if (cur_p >= 0) {
                        long long val = 0;
                        if (parse_imm_line(l, "    subq $", ", %rsp\n", &val)) {
                            if ((val % 16) == 8 || (val % 16) == -8) cur_p ^= 1;
                            else if ((val % 16) != 0) cur_p = -1;
                        } else if (parse_imm_line(l, "    addq $", ", %rsp\n", &val)) {
                            if ((val % 16) == 8 || (val % 16) == -8) cur_p ^= 1;
                            else if ((val % 16) != 0) cur_p = -1;
                        } else if (strncmp(l, "    pushq ", 10) == 0 && strcmp(l, "    pushq %rbp\n") != 0) {
                            cur_p ^= 1;
                        } else if (strncmp(l, "    popq ", 9) == 0 && strcmp(l, "    popq %rbp\n") != 0) {
                            cur_p ^= 1;
                        } else if (strstr(l, "%rsp") && !strstr(l, "(%rsp)") &&
                                   strcmp(l, "    movq %rsp, %r11\n") != 0 &&
                                   strcmp(l, "    cmpq %r11, %rsp\n") != 0) {
                            cur_p = -1;
                        }
                    }
                    k++;
                }
                fn_i = fn_end;
            }
            free(lbl_map);
        }
    }

    *nlines_ptr = compact_peep_lines_ex(line_ptrs, nlines, 0);
    free(flit_pool);
    return eliminated;
}

