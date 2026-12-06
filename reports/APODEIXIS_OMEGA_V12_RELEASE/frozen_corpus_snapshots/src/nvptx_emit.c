/*
 * 🔱 ZKAEDI COMPILER // NATIVE BLACKWELL PTX & SM 12.0 DIRECT TENSOR BACKEND
 * Implementation: src/nvptx_emit.c
 * Target: NVIDIA Blackwell SM 12.0 / SM 100 / SM 90
 * ISA: PTX ISA 8.5 / 8.6
 */

#include "zcc_nvptx.h"
#include <stdarg.h>

#define ZCC_PTX_INITIAL_CAP 16384

zcc_ptx_builder_t* zcc_ptx_create(const char *kernel_name, const char *target, double version) {
    zcc_ptx_builder_t *b = (zcc_ptx_builder_t*)calloc(1, sizeof(zcc_ptx_builder_t));
    if (!b) return NULL;

    b->capacity = ZCC_PTX_INITIAL_CAP;
    b->buf = (char*)malloc(b->capacity);
    if (!b->buf) {
        free(b);
        return NULL;
    }
    b->buf[0] = '\0';
    b->length = 0;

    strncpy(b->kernel_name, kernel_name ? kernel_name : "zcc_kernel", sizeof(b->kernel_name) - 1);
    strncpy(b->target, target ? target : "sm_90", sizeof(b->target) - 1);
    b->version = version > 0.0 ? version : 8.5;
    b->param_count = 0;
    b->param_block[0] = '\0';

    return b;
}

void zcc_ptx_add_param(zcc_ptx_builder_t *b, const char *ptx_type, const char *param_name) {
    if (!b || !ptx_type || !param_name) return;

    char entry[256];
    if (b->param_count > 0) {
        snprintf(entry, sizeof(entry), ",\n    .param %s %s", ptx_type, param_name);
    } else {
        snprintf(entry, sizeof(entry), "\n    .param %s %s", ptx_type, param_name);
    }

    size_t cur_len = strlen(b->param_block);
    size_t ent_len = strlen(entry);
    if (cur_len + ent_len < sizeof(b->param_block) - 1) {
        strcat(b->param_block, entry);
        b->param_count++;
    }
}

void zcc_ptx_emit_str(zcc_ptx_builder_t *b, const char *str) {
    if (!b || !str) return;

    size_t add_len = strlen(str);
    while (b->length + add_len + 1 >= b->capacity) {
        b->capacity *= 2;
        char *nb = (char*)realloc(b->buf, b->capacity);
        if (!nb) return;
        b->buf = nb;
    }

    memcpy(b->buf + b->length, str, add_len);
    b->length += add_len;
    b->buf[b->length] = '\0';
}

void zcc_ptx_emit_raw(zcc_ptx_builder_t *b, const char *fmt, ...) {
    if (!b || !fmt) return;

    va_list args, args_copy;
    va_start(args, fmt);
    va_copy(args_copy, args);
    int needed = vsnprintf(NULL, 0, fmt, args);
    va_end(args);

    if (needed > 0) {
        char *tmp = (char*)malloc(needed + 1);
        if (tmp) {
            vsnprintf(tmp, needed + 1, fmt, args_copy);
            zcc_ptx_emit_str(b, tmp);
            free(tmp);
        }
    }
    va_end(args_copy);
}

void zcc_ptx_emit_tensor_gemm_fp16(zcc_ptx_builder_t *b, int m_tile, int n_tile, int k_tile) {
    (void)m_tile; (void)n_tile; (void)k_tile;
    if (!b) return;

    /* Add parameters if not already added */
    if (b->param_count == 0) {
        zcc_ptx_add_param(b, ".u64", "a_ptr");
        zcc_ptx_add_param(b, ".u64", "b_ptr");
        zcc_ptx_add_param(b, ".u64", "c_ptr");
    }

    /* Register allocations at top of function */
    zcc_ptx_emit_str(b,
        "    .reg .b32 %t_id, %lane, %g, %t;\n"
        "    .reg .b32 %a0, %a1, %a2, %a3, %b0, %b1;\n"
        "    .reg .f32 %c0, %c1, %c2, %c3, %d0, %d1, %d2, %d3;\n"
        "    .reg .b64 %rd_a, %rd_b, %rd_c, %p_a0, %p_a1, %p_a2, %p_a3, %p_b0, %p_b1;\n"
        "    .reg .b64 %off_a0, %off_a1, %off_a2, %off_a3, %off_b0, %off_b1, %off_d0, %off_d1;\n"
        "    .reg .b32 %idx_a0, %idx_a1, %idx_a2, %idx_a3, %idx_b0, %idx_b1, %idx_d0, %idx_d1;\n"
        "\n"
        "    // Hardware Warp & Lane Indexing\n"
        "    mov.u32 %t_id, %tid.x;\n"
        "    and.b32 %lane, %t_id, 31;\n"
        "    shr.u32 %g, %lane, 2;\n"
        "    and.b32 %t, %lane, 3;\n"
        "\n"
        "    ld.param.u64 %rd_a, [a_ptr];\n"
        "    ld.param.u64 %rd_b, [b_ptr];\n"
        "    ld.param.u64 %rd_c, [c_ptr];\n"
        "\n"
        "    // Coalesced Matrix A Tile Indexing (Row-Major 16x16 FP16)\n"
        "    mad.lo.u32 %idx_a0, %g, 16, 0;\n"
        "    shl.b32 %idx_a1, %t, 1;\n"
        "    add.u32 %idx_a0, %idx_a0, %idx_a1;\n"
        "    add.u32 %idx_a1, %idx_a0, 128;\n"
        "    add.u32 %idx_a2, %idx_a0, 8;\n"
        "    add.u32 %idx_a3, %idx_a1, 8;\n"
        "\n"
        "    mul.wide.u32 %off_a0, %idx_a0, 2;\n"
        "    add.u64 %p_a0, %rd_a, %off_a0;\n"
        "    ld.global.u32 %a0, [%p_a0];\n"
        "\n"
        "    mul.wide.u32 %off_a1, %idx_a1, 2;\n"
        "    add.u64 %p_a1, %rd_a, %off_a1;\n"
        "    ld.global.u32 %a1, [%p_a1];\n"
        "\n"
        "    mul.wide.u32 %off_a2, %idx_a2, 2;\n"
        "    add.u64 %p_a2, %rd_a, %off_a2;\n"
        "    ld.global.u32 %a2, [%p_a2];\n"
        "\n"
        "    mul.wide.u32 %off_a3, %idx_a3, 2;\n"
        "    add.u64 %p_a3, %rd_a, %off_a3;\n"
        "    ld.global.u32 %a3, [%p_a3];\n"
        "\n"
        "    // Coalesced Matrix B Tile Indexing (Col-Major 16x8 FP16)\n"
        "    mad.lo.u32 %idx_b0, %g, 16, 0;\n"
        "    shl.b32 %idx_b1, %t, 1;\n"
        "    add.u32 %idx_b0, %idx_b0, %idx_b1;\n"
        "    add.u32 %idx_b1, %idx_b0, 8;\n"
        "\n"
        "    mul.wide.u32 %off_b0, %idx_b0, 2;\n"
        "    add.u64 %p_b0, %rd_b, %off_b0;\n"
        "    ld.global.u32 %b0, [%p_b0];\n"
        "\n"
        "    mul.wide.u32 %off_b1, %idx_b1, 2;\n"
        "    add.u64 %p_b1, %rd_b, %off_b1;\n"
        "    ld.global.u32 %b1, [%p_b1];\n"
        "\n"
        "    // Tensor Core Accumulator Initialization\n"
        "    mov.f32 %c0, 0.0;\n"
        "    mov.f32 %c1, 0.0;\n"
        "    mov.f32 %c2, 0.0;\n"
        "    mov.f32 %c3, 0.0;\n"
        "\n"
        "    // Native Blackwell SM 12.0 / SM 90 Hardware MMA Execution\n"
        "    mma.sync.aligned.m16n8k16.row.col.f32.f16.f16.f32\n"
        "        {%d0, %d1, %d2, %d3},\n"
        "        {%a0, %a1, %a2, %a3},\n"
        "        {%b0, %b1},\n"
        "        {%c0, %c1, %c2, %c3};\n"
        "\n"
        "    // Store Output Tile D (Row-Major 16x8 FP32)\n"
        "    mad.lo.u32 %idx_d0, %g, 8, 0;\n"
        "    shl.b32 %idx_d1, %t, 1;\n"
        "    add.u32 %idx_d0, %idx_d0, %idx_d1;\n"
        "    add.u32 %idx_d1, %idx_d0, 64;\n"
        "\n"
        "    mul.wide.u32 %off_d0, %idx_d0, 4;\n"
        "    add.u64 %p_a0, %rd_c, %off_d0;\n"
        "    st.global.v2.f32 [%p_a0], {%d0, %d1};\n"
        "\n"
        "    mul.wide.u32 %off_d1, %idx_d1, 4;\n"
        "    add.u64 %p_a1, %rd_c, %off_d1;\n"
        "    st.global.v2.f32 [%p_a1], {%d2, %d3};\n"
    );
}

void zcc_ptx_emit_tensor_gemm_int8(zcc_ptx_builder_t *b, int m_tile, int n_tile, int k_tile) {
    (void)m_tile; (void)n_tile; (void)k_tile;
    if (!b) return;

    if (b->param_count == 0) {
        zcc_ptx_add_param(b, ".u64", "a_ptr");
        zcc_ptx_add_param(b, ".u64", "b_ptr");
        zcc_ptx_add_param(b, ".u64", "c_ptr");
    }

    zcc_ptx_emit_str(b,
        "    .reg .b32 %t_id, %lane, %g, %t;\n"
        "    .reg .b32 %a0, %a1, %a2, %a3, %b0, %b1;\n"
        "    .reg .s32 %c0, %c1, %c2, %c3, %d0, %d1, %d2, %d3;\n"
        "    .reg .b64 %rd_a, %rd_b, %rd_c, %p_a0, %p_a1, %p_a2, %p_a3, %p_b0, %p_b1;\n"
        "    .reg .b64 %off_a0, %off_a1, %off_a2, %off_a3, %off_b0, %off_b1, %off_d0, %off_d1;\n"
        "    .reg .b32 %idx_a0, %idx_a1, %idx_a2, %idx_a3, %idx_b0, %idx_b1, %idx_d0, %idx_d1;\n"
        "\n"
        "    mov.u32 %t_id, %tid.x;\n"
        "    and.b32 %lane, %t_id, 31;\n"
        "    shr.u32 %g, %lane, 2;\n"
        "    and.b32 %t, %lane, 3;\n"
        "\n"
        "    ld.param.u64 %rd_a, [a_ptr];\n"
        "    ld.param.u64 %rd_b, [b_ptr];\n"
        "    ld.param.u64 %rd_c, [c_ptr];\n"
        "\n"
        "    // Matrix A INT8 16x32\n"
        "    mad.lo.u32 %idx_a0, %g, 32, 0;\n"
        "    shl.b32 %idx_a1, %t, 2;\n"
        "    add.u32 %idx_a0, %idx_a0, %idx_a1;\n"
        "    add.u32 %idx_a1, %idx_a0, 256;\n"
        "    add.u32 %idx_a2, %idx_a0, 16;\n"
        "    add.u32 %idx_a3, %idx_a1, 16;\n"
        "\n"
        "    mul.wide.u32 %off_a0, %idx_a0, 1;\n"
        "    add.u64 %p_a0, %rd_a, %off_a0;\n"
        "    ld.global.u32 %a0, [%p_a0];\n"
        "\n"
        "    mul.wide.u32 %off_a1, %idx_a1, 1;\n"
        "    add.u64 %p_a1, %rd_a, %off_a1;\n"
        "    ld.global.u32 %a1, [%p_a1];\n"
        "\n"
        "    mul.wide.u32 %off_a2, %idx_a2, 1;\n"
        "    add.u64 %p_a2, %rd_a, %off_a2;\n"
        "    ld.global.u32 %a2, [%p_a2];\n"
        "\n"
        "    mul.wide.u32 %off_a3, %idx_a3, 1;\n"
        "    add.u64 %p_a3, %rd_a, %off_a3;\n"
        "    ld.global.u32 %a3, [%p_a3];\n"
        "\n"
        "    // Matrix B INT8 Col-Major 32x8\n"
        "    mad.lo.u32 %idx_b0, %g, 32, 0;\n"
        "    shl.b32 %idx_b1, %t, 2;\n"
        "    add.u32 %idx_b0, %idx_b0, %idx_b1;\n"
        "    add.u32 %idx_b1, %idx_b0, 16;\n"
        "\n"
        "    mul.wide.u32 %off_b0, %idx_b0, 1;\n"
        "    add.u64 %p_b0, %rd_b, %off_b0;\n"
        "    ld.global.u32 %b0, [%p_b0];\n"
        "\n"
        "    mul.wide.u32 %off_b1, %idx_b1, 1;\n"
        "    add.u64 %p_b1, %rd_b, %off_b1;\n"
        "    ld.global.u32 %b1, [%p_b1];\n"
        "\n"
        "    mov.s32 %c0, 0;\n"
        "    mov.s32 %c1, 0;\n"
        "    mov.s32 %c2, 0;\n"
        "    mov.s32 %c3, 0;\n"
        "\n"
        "    mma.sync.aligned.m16n8k32.row.col.s32.s8.s8.s32\n"
        "        {%d0, %d1, %d2, %d3},\n"
        "        {%a0, %a1, %a2, %a3},\n"
        "        {%b0, %b1},\n"
        "        {%c0, %c1, %c2, %c3};\n"
        "\n"
        "    mad.lo.u32 %idx_d0, %g, 8, 0;\n"
        "    shl.b32 %idx_d1, %t, 1;\n"
        "    add.u32 %idx_d0, %idx_d0, %idx_d1;\n"
        "    add.u32 %idx_d1, %idx_d0, 64;\n"
        "\n"
        "    mul.wide.u32 %off_d0, %idx_d0, 4;\n"
        "    add.u64 %p_a0, %rd_c, %off_d0;\n"
        "    st.global.v2.s32 [%p_a0], {%d0, %d1};\n"
        "\n"
        "    mul.wide.u32 %off_d1, %idx_d1, 4;\n"
        "    add.u64 %p_a1, %rd_c, %off_d1;\n"
        "    st.global.v2.s32 [%p_a1], {%d2, %d3};\n"
    );
}

void zcc_ptx_emit_silu_activation(zcc_ptx_builder_t *b) {
    if (!b) return;

    if (b->param_count == 0) {
        zcc_ptx_add_param(b, ".u64", "in_ptr");
        zcc_ptx_add_param(b, ".u64", "out_ptr");
        zcc_ptx_add_param(b, ".u32", "n");
    }

    zcc_ptx_emit_str(b,
        "    .reg .pred %p;\n"
        "    .reg .b32 %idx, %n_val, %t_id, %b_id, %b_dim;\n"
        "    .reg .b64 %rd0, %rd1, %off, %p_in, %p_out;\n"
        "    .reg .f32 %x, %neg_x_log2e, %exp_val, %denom, %sig, %res;\n"
        "\n"
        "    mov.u32 %t_id, %tid.x;\n"
        "    mov.u32 %b_id, %ctaid.x;\n"
        "    mov.u32 %b_dim, %ntid.x;\n"
        "    mad.lo.u32 %idx, %b_id, %b_dim, %t_id;\n"
        "\n"
        "    ld.param.u32 %n_val, [n];\n"
        "    setp.ge.u32 %p, %idx, %n_val;\n"
        "    @%p bra DONE;\n"
        "\n"
        "    ld.param.u64 %rd0, [in_ptr];\n"
        "    ld.param.u64 %rd1, [out_ptr];\n"
        "\n"
        "    mul.wide.u32 %off, %idx, 4;\n"
        "    add.u64 %p_in, %rd0, %off;\n"
        "    add.u64 %p_out, %rd1, %off;\n"
        "\n"
        "    ld.global.f32 %x, [%p_in];\n"
        "\n"
        "    // Fast SFU Vectorized SiLU: x * sigmoid(x)\n"
        "    mul.f32 %neg_x_log2e, %x, -1.44269504;\n"
        "    ex2.approx.f32 %exp_val, %neg_x_log2e;\n"
        "    add.f32 %denom, %exp_val, 1.0;\n"
        "    rcp.approx.f32 %sig, %denom;\n"
        "    mul.f32 %res, %x, %sig;\n"
        "\n"
        "    st.global.f32 [%p_out], %res;\n"
        "DONE:\n"
    );
}

void zcc_ptx_emit_vector_fma(zcc_ptx_builder_t *b) {
    if (!b) return;

    if (b->param_count == 0) {
        zcc_ptx_add_param(b, ".u64", "a_ptr");
        zcc_ptx_add_param(b, ".u64", "b_ptr");
        zcc_ptx_add_param(b, ".u64", "c_ptr");
        zcc_ptx_add_param(b, ".u64", "d_ptr");
        zcc_ptx_add_param(b, ".u32", "n");
    }

    zcc_ptx_emit_str(b,
        "    .reg .pred %p;\n"
        "    .reg .b32 %idx, %n_val, %t_id, %b_id, %b_dim;\n"
        "    .reg .b64 %rd_a, %rd_b, %rd_c, %rd_d, %off;\n"
        "    .reg .b64 %pa, %pb, %pc, %pd;\n"
        "    .reg .f32 %va, %vb, %vc, %vd;\n"
        "\n"
        "    mov.u32 %t_id, %tid.x;\n"
        "    mov.u32 %b_id, %ctaid.x;\n"
        "    mov.u32 %b_dim, %ntid.x;\n"
        "    mad.lo.u32 %idx, %b_id, %b_dim, %t_id;\n"
        "\n"
        "    ld.param.u32 %n_val, [n];\n"
        "    setp.ge.u32 %p, %idx, %n_val;\n"
        "    @%p bra DONE;\n"
        "\n"
        "    ld.param.u64 %rd_a, [a_ptr];\n"
        "    ld.param.u64 %rd_b, [b_ptr];\n"
        "    ld.param.u64 %rd_c, [c_ptr];\n"
        "    ld.param.u64 %rd_d, [d_ptr];\n"
        "\n"
        "    mul.wide.u32 %off, %idx, 4;\n"
        "    add.u64 %pa, %rd_a, %off;\n"
        "    add.u64 %pb, %rd_b, %off;\n"
        "    add.u64 %pc, %rd_c, %off;\n"
        "    add.u64 %pd, %rd_d, %off;\n"
        "\n"
        "    ld.global.f32 %va, [%pa];\n"
        "    ld.global.f32 %vb, [%pb];\n"
        "    ld.global.f32 %vc, [%pc];\n"
        "\n"
        "    // Hardware Vector FMA: d = va * vb + vc\n"
        "    fma.rn.f32 %vd, %va, %vb, %vc;\n"
        "\n"
        "    st.global.f32 [%pd], %vd;\n"
        "DONE:\n"
    );
}

void zcc_ptx_emit_gelu_activation(zcc_ptx_builder_t *b) {
    if (!b) return;

    if (b->param_count == 0) {
        zcc_ptx_add_param(b, ".u64", "in_ptr");
        zcc_ptx_add_param(b, ".u64", "out_ptr");
        zcc_ptx_add_param(b, ".u32", "n");
    }

    zcc_ptx_emit_str(b,
        "    .reg .pred %p;\n"
        "    .reg .b32 %idx, %n_val, %t_id, %b_id, %b_dim;\n"
        "    .reg .b64 %rd0, %rd1, %off, %p_in, %p_out;\n"
        "    .reg .f32 %x, %scaled_x, %exp_val, %denom, %sig, %res;\n"
        "\n"
        "    mov.u32 %t_id, %tid.x;\n"
        "    mov.u32 %b_id, %ctaid.x;\n"
        "    mov.u32 %b_dim, %ntid.x;\n"
        "    mad.lo.u32 %idx, %b_id, %b_dim, %t_id;\n"
        "\n"
        "    ld.param.u32 %n_val, [n];\n"
        "    setp.ge.u32 %p, %idx, %n_val;\n"
        "    @%p bra DONE;\n"
        "\n"
        "    ld.param.u64 %rd0, [in_ptr];\n"
        "    ld.param.u64 %rd1, [out_ptr];\n"
        "\n"
        "    mul.wide.u32 %off, %idx, 4;\n"
        "    add.u64 %p_in, %rd0, %off;\n"
        "    add.u64 %p_out, %rd1, %off;\n"
        "\n"
        "    ld.global.f32 %x, [%p_in];\n"
        "\n"
        "    // Fast SFU Vectorized GELU: x * sigmoid(1.702 * x)\n"
        "    mul.f32 %scaled_x, %x, -2.455467;\n"
        "    ex2.approx.f32 %exp_val, %scaled_x;\n"
        "    add.f32 %denom, %exp_val, 1.0;\n"
        "    rcp.approx.f32 %sig, %denom;\n"
        "    mul.f32 %res, %x, %sig;\n"
        "\n"
        "    st.global.f32 [%p_out], %res;\n"
        "DONE:\n"
    );
}

void zcc_ptx_emit_tensor_gemm_fp16_fused_silu(zcc_ptx_builder_t *b, int m_tile, int n_tile, int k_tile) {
    (void)m_tile; (void)n_tile; (void)k_tile;
    if (!b) return;

    if (b->param_count == 0) {
        zcc_ptx_add_param(b, ".u64", "a_ptr");
        zcc_ptx_add_param(b, ".u64", "b_ptr");
        zcc_ptx_add_param(b, ".u64", "bias_ptr");
        zcc_ptx_add_param(b, ".u64", "c_ptr");
    }

    zcc_ptx_emit_str(b,
        "    .reg .b32 %t_id, %lane, %g, %t;\n"
        "    .reg .b32 %a0, %a1, %a2, %a3, %b0, %b1;\n"
        "    .reg .f32 %c0, %c1, %c2, %c3, %d0, %d1, %d2, %d3;\n"
        "    .reg .f32 %b_val0, %b_val1;\n"
        "    .reg .f32 %neg0, %neg1, %neg2, %neg3;\n"
        "    .reg .f32 %exp0, %exp1, %exp2, %exp3;\n"
        "    .reg .f32 %den0, %den1, %den2, %den3;\n"
        "    .reg .f32 %sig0, %sig1, %sig2, %sig3;\n"
        "    .reg .b64 %rd_a, %rd_b, %rd_bias, %rd_c, %p_a0, %p_a1, %p_a2, %p_a3, %p_b0, %p_b1, %p_bias;\n"
        "    .reg .b64 %off_a0, %off_a1, %off_a2, %off_a3, %off_b0, %off_b1, %off_d0, %off_d1, %bias_off0;\n"
        "    .reg .b32 %idx_a0, %idx_a1, %idx_a2, %idx_a3, %idx_b0, %idx_b1, %idx_d0, %idx_d1, %bias_idx0;\n"
        "\n"
        "    mov.u32 %t_id, %tid.x;\n"
        "    and.b32 %lane, %t_id, 31;\n"
        "    shr.u32 %g, %lane, 2;\n"
        "    and.b32 %t, %lane, 3;\n"
        "\n"
        "    ld.param.u64 %rd_a, [a_ptr];\n"
        "    ld.param.u64 %rd_b, [b_ptr];\n"
        "    ld.param.u64 %rd_bias, [bias_ptr];\n"
        "    ld.param.u64 %rd_c, [c_ptr];\n"
        "\n"
        "    mad.lo.u32 %idx_a0, %g, 16, 0;\n"
        "    shl.b32 %idx_a1, %t, 1;\n"
        "    add.u32 %idx_a0, %idx_a0, %idx_a1;\n"
        "    add.u32 %idx_a1, %idx_a0, 128;\n"
        "    add.u32 %idx_a2, %idx_a0, 8;\n"
        "    add.u32 %idx_a3, %idx_a1, 8;\n"
        "\n"
        "    mul.wide.u32 %off_a0, %idx_a0, 2;\n"
        "    add.u64 %p_a0, %rd_a, %off_a0;\n"
        "    ld.global.u32 %a0, [%p_a0];\n"
        "    mul.wide.u32 %off_a1, %idx_a1, 2;\n"
        "    add.u64 %p_a1, %rd_a, %off_a1;\n"
        "    ld.global.u32 %a1, [%p_a1];\n"
        "    mul.wide.u32 %off_a2, %idx_a2, 2;\n"
        "    add.u64 %p_a2, %rd_a, %off_a2;\n"
        "    ld.global.u32 %a2, [%p_a2];\n"
        "    mul.wide.u32 %off_a3, %idx_a3, 2;\n"
        "    add.u64 %p_a3, %rd_a, %off_a3;\n"
        "    ld.global.u32 %a3, [%p_a3];\n"
        "\n"
        "    mad.lo.u32 %idx_b0, %g, 16, 0;\n"
        "    shl.b32 %idx_b1, %t, 1;\n"
        "    add.u32 %idx_b0, %idx_b0, %idx_b1;\n"
        "    add.u32 %idx_b1, %idx_b0, 8;\n"
        "    mul.wide.u32 %off_b0, %idx_b0, 2;\n"
        "    add.u64 %p_b0, %rd_b, %off_b0;\n"
        "    ld.global.u32 %b0, [%p_b0];\n"
        "    mul.wide.u32 %off_b1, %idx_b1, 2;\n"
        "    add.u64 %p_b1, %rd_b, %off_b1;\n"
        "    ld.global.u32 %b1, [%p_b1];\n"
        "\n"
        "    mov.f32 %c0, 0.0;\n"
        "    mov.f32 %c1, 0.0;\n"
        "    mov.f32 %c2, 0.0;\n"
        "    mov.f32 %c3, 0.0;\n"
        "\n"
        "    mma.sync.aligned.m16n8k16.row.col.f32.f16.f16.f32\n"
        "        {%d0, %d1, %d2, %d3},\n"
        "        {%a0, %a1, %a2, %a3},\n"
        "        {%b0, %b1},\n"
        "        {%c0, %c1, %c2, %c3};\n"
        "\n"
        "    // In-Register Fused Epilogue: Bias Add + Fast SFU SiLU\n"
        "    shl.b32 %bias_idx0, %t, 1;\n"
        "    mul.wide.u32 %bias_off0, %bias_idx0, 4;\n"
        "    add.u64 %p_bias, %rd_bias, %bias_off0;\n"
        "    ld.global.v2.f32 {%b_val0, %b_val1}, [%p_bias];\n"
        "\n"
        "    add.f32 %d0, %d0, %b_val0;\n"
        "    add.f32 %d1, %d1, %b_val1;\n"
        "    add.f32 %d2, %d2, %b_val0;\n"
        "    add.f32 %d3, %d3, %b_val1;\n"
        "\n"
        "    mul.f32 %neg0, %d0, -1.44269504;\n"
        "    ex2.approx.f32 %exp0, %neg0;\n"
        "    add.f32 %den0, %exp0, 1.0;\n"
        "    rcp.approx.f32 %sig0, %den0;\n"
        "    mul.f32 %d0, %d0, %sig0;\n"
        "\n"
        "    mul.f32 %neg1, %d1, -1.44269504;\n"
        "    ex2.approx.f32 %exp1, %neg1;\n"
        "    add.f32 %den1, %exp1, 1.0;\n"
        "    rcp.approx.f32 %sig1, %den1;\n"
        "    mul.f32 %d1, %d1, %sig1;\n"
        "\n"
        "    mul.f32 %neg2, %d2, -1.44269504;\n"
        "    ex2.approx.f32 %exp2, %neg2;\n"
        "    add.f32 %den2, %exp2, 1.0;\n"
        "    rcp.approx.f32 %sig2, %den2;\n"
        "    mul.f32 %d2, %d2, %sig2;\n"
        "\n"
        "    mul.f32 %neg3, %d3, -1.44269504;\n"
        "    ex2.approx.f32 %exp3, %neg3;\n"
        "    add.f32 %den3, %exp3, 1.0;\n"
        "    rcp.approx.f32 %sig3, %den3;\n"
        "    mul.f32 %d3, %d3, %sig3;\n"
        "\n"
        "    mad.lo.u32 %idx_d0, %g, 8, 0;\n"
        "    shl.b32 %idx_d1, %t, 1;\n"
        "    add.u32 %idx_d0, %idx_d0, %idx_d1;\n"
        "    add.u32 %idx_d1, %idx_d0, 64;\n"
        "    mul.wide.u32 %off_d0, %idx_d0, 4;\n"
        "    add.u64 %p_a0, %rd_c, %off_d0;\n"
        "    st.global.v2.f32 [%p_a0], {%d0, %d1};\n"
        "    mul.wide.u32 %off_d1, %idx_d1, 4;\n"
        "    add.u64 %p_a1, %rd_c, %off_d1;\n"
        "    st.global.v2.f32 [%p_a1], {%d2, %d3};\n"
    );
}

void zcc_ptx_emit_smem_swizzle(zcc_ptx_builder_t *b) {
    if (!b) return;

    if (b->param_count == 0) {
        zcc_ptx_add_param(b, ".u64", "in_ptr");
        zcc_ptx_add_param(b, ".u64", "out_ptr");
        zcc_ptx_add_param(b, ".u32", "n");
    }

    zcc_ptx_emit_str(b,
        "    .shared .align 16 .b32 smem_bank[1024];\n"
        "    .reg .pred %p;\n"
        "    .reg .b32 %idx, %t_id, %lane, %g, %swiz_idx, %val, %out_val;\n"
        "    .reg .b64 %rd_in, %rd_out, %off, %p_in, %p_out, %off_swiz, %p_smem, %rd_smem;\n"
        "\n"
        "    mov.u32 %t_id, %tid.x;\n"
        "    and.b32 %lane, %t_id, 31;\n"
        "    shr.u32 %g, %lane, 2;\n"
        "    xor.b32 %swiz_idx, %lane, %g;\n"
        "\n"
        "    ld.param.u64 %rd_in, [in_ptr];\n"
        "    ld.param.u64 %rd_out, [out_ptr];\n"
        "\n"
        "    mul.wide.u32 %off, %t_id, 4;\n"
        "    add.u64 %p_in, %rd_in, %off;\n"
        "    add.u64 %p_out, %rd_out, %off;\n"
        "\n"
        "    ld.global.b32 %val, [%p_in];\n"
        "    mov.u64 %rd_smem, smem_bank;\n"
        "    mul.wide.u32 %off_swiz, %swiz_idx, 4;\n"
        "    add.u64 %p_smem, %rd_smem, %off_swiz;\n"
        "    st.shared.b32 [%p_smem], %val;\n"
        "    bar.sync 0;\n"
        "    ld.shared.b32 %out_val, [%p_smem];\n"
        "    st.global.b32 [%p_out], %out_val;\n"
    );
}

void zcc_ptx_emit_blackwell_bitops(zcc_ptx_builder_t *b) {
    if (!b) return;

    if (b->param_count == 0) {
        zcc_ptx_add_param(b, ".u64", "out_ptr");
        zcc_ptx_add_param(b, ".u32", "x");
        zcc_ptx_add_param(b, ".u32", "y");
        zcc_ptx_add_param(b, ".u32", "z");
    }

    zcc_ptx_emit_str(b,
        "    .reg .b32 %r_x, %r_y, %r_z, %r_ch, %r_maj, %r_xor, %r_rot;\n"
        "    .reg .b64 %p_out, %p_maj, %p_xor, %p_rot;\n"
        "\n"
        "    ld.param.u32 %r_x, [x];\n"
        "    ld.param.u32 %r_y, [y];\n"
        "    ld.param.u32 %r_z, [z];\n"
        "    ld.param.u64 %p_out, [out_ptr];\n"
        "\n"
        "    // Native Blackwell SM 12.0 LOP3: Ch(x, y, z) = (x & y) ^ (~x & z)\n"
        "    lop3.b32 %r_ch, %r_x, %r_y, %r_z, 0xCA;\n"
        "\n"
        "    // Native Blackwell SM 12.0 LOP3: Maj(x, y, z) = (x & y) ^ (x & z) ^ (y & z)\n"
        "    lop3.b32 %r_maj, %r_x, %r_y, %r_z, 0xE8;\n"
        "\n"
        "    // Native Blackwell SM 12.0 LOP3: 3-Way XOR = x ^ y ^ z\n"
        "    lop3.b32 %r_xor, %r_x, %r_y, %r_z, 0x96;\n"
        "\n"
        "    // Native Blackwell SM 12.0 Funnel Shift: Circular rotate right by 7\n"
        "    shf.r.wrap.b32 %r_rot, %r_x, %r_x, 7;\n"
        "\n"
        "    // Store quad-word results\n"
        "    st.global.u32 [%p_out], %r_ch;\n"
        "    add.u64 %p_maj, %p_out, 4;\n"
        "    st.global.u32 [%p_maj], %r_maj;\n"
        "    add.u64 %p_xor, %p_out, 8;\n"
        "    st.global.u32 [%p_xor], %r_xor;\n"
        "    add.u64 %p_rot, %p_out, 12;\n"
        "    st.global.u32 [%p_rot], %r_rot;\n"
    );
}

void zcc_ptx_emit_vector_cosine_similarity(zcc_ptx_builder_t *b) {
    if (!b) return;

    if (b->param_count == 0) {
        zcc_ptx_add_param(b, ".u64", "query_ptr");
        zcc_ptx_add_param(b, ".u64", "matrix_ptr");
        zcc_ptx_add_param(b, ".u64", "scores_ptr");
        zcc_ptx_add_param(b, ".u32", "dim");
        zcc_ptx_add_param(b, ".u32", "num_agents");
    }

    zcc_ptx_emit_str(b,
        "    .shared .align 16 .b8 s_q[8192];\n"
        "    .reg .pred %p_q, %p_oob, %p_loop, %p_lane0, %p_shfl;\n"
        "    .reg .b32 %t_id, %b_id, %b_dim, %d_val, %n_val, %vec_dim;\n"
        "    .reg .b32 %warp_id, %lane, %warps_per_blk, %row, %i, %k, %s_off, %r_sum, %r_shfl;\n"
        "    .reg .b64 %rd_q, %rd_m, %rd_s, %p_q_g, %p_a_g, %p_score, %row_off, %elem_off;\n"
        "    .reg .f32 %accum, %f_shfl, %aq0, %aq1, %aq2, %aq3, %am0, %am1, %am2, %am3;\n"
        "\n"
        "    mov.u32 %t_id, %tid.x;\n"
        "    mov.u32 %b_id, %ctaid.x;\n"
        "    mov.u32 %b_dim, %ntid.x;\n"
        "    ld.param.u64 %rd_q, [query_ptr];\n"
        "    ld.param.u64 %rd_m, [matrix_ptr];\n"
        "    ld.param.u64 %rd_s, [scores_ptr];\n"
        "    ld.param.u32 %d_val, [dim];\n"
        "    ld.param.u32 %n_val, [num_agents];\n"
        "    shr.u32 %vec_dim, %d_val, 2;\n"
        "\n"
        "    // 1. Cooperative float4 load of query vector into shared memory s_q\n"
        "    mov.u32 %i, %t_id;\n"
        "LOAD_Q_LOOP:\n"
        "    setp.ge.u32 %p_q, %i, %vec_dim;\n"
        "    @%p_q bra LOAD_Q_DONE;\n"
        "    mul.wide.u32 %elem_off, %i, 16;\n"
        "    add.u64 %p_q_g, %rd_q, %elem_off;\n"
        "    ld.global.nc.v4.f32 {%aq0, %aq1, %aq2, %aq3}, [%p_q_g];\n"
        "    shl.b32 %s_off, %i, 4;\n"
        "    st.shared.v4.f32 [s_q + %s_off], {%aq0, %aq1, %aq2, %aq3};\n"
        "    add.u32 %i, %i, %b_dim;\n"
        "    bra LOAD_Q_LOOP;\n"
        "LOAD_Q_DONE:\n"
        "    bar.sync 0;\n"
        "\n"
        "    // 2. Warp-per-row assignment (coalesced float4 loads across 32 lanes)\n"
        "    shr.u32 %warp_id, %t_id, 5;\n"
        "    and.b32 %lane, %t_id, 31;\n"
        "    shr.u32 %warps_per_blk, %b_dim, 5;\n"
        "    mad.lo.u32 %row, %b_id, %warps_per_blk, %warp_id;\n"
        "    setp.ge.u32 %p_oob, %row, %n_val;\n"
        "    @%p_oob bra ROUTER_DONE;\n"
        "\n"
        "    mul.wide.u32 %row_off, %row, %d_val;\n"
        "    shl.b64 %row_off, %row_off, 2;\n"
        "    add.u64 %rd_m, %rd_m, %row_off;\n"
        "    mov.f32 %accum, 0.0;\n"
        "    mov.u32 %k, %lane;\n"
        "\n"
        "LOOP_DIM:\n"
        "    setp.ge.u32 %p_loop, %k, %vec_dim;\n"
        "    @%p_loop bra REDUCE_WARP;\n"
        "    mul.wide.u32 %elem_off, %k, 16;\n"
        "    add.u64 %p_a_g, %rd_m, %elem_off;\n"
        "    ld.global.nc.v4.f32 {%am0, %am1, %am2, %am3}, [%p_a_g];\n"
        "    shl.b32 %s_off, %k, 4;\n"
        "    ld.shared.v4.f32 {%aq0, %aq1, %aq2, %aq3}, [s_q + %s_off];\n"
        "    fma.rn.f32 %accum, %am0, %aq0, %accum;\n"
        "    fma.rn.f32 %accum, %am1, %aq1, %accum;\n"
        "    fma.rn.f32 %accum, %am2, %aq2, %accum;\n"
        "    fma.rn.f32 %accum, %am3, %aq3, %accum;\n"
        "    add.u32 %k, %k, 32;\n"
        "    bra LOOP_DIM;\n"
        "\n"
        "REDUCE_WARP:\n"
        "    mov.b32 %r_sum, %accum;\n"
        "    shfl.sync.down.b32 %r_shfl|%p_shfl, %r_sum, 16, 31, 0xffffffff;\n"
        "    mov.b32 %f_shfl, %r_shfl; add.f32 %accum, %accum, %f_shfl;\n"
        "    mov.b32 %r_sum, %accum;\n"
        "    shfl.sync.down.b32 %r_shfl|%p_shfl, %r_sum, 8, 31, 0xffffffff;\n"
        "    mov.b32 %f_shfl, %r_shfl; add.f32 %accum, %accum, %f_shfl;\n"
        "    mov.b32 %r_sum, %accum;\n"
        "    shfl.sync.down.b32 %r_shfl|%p_shfl, %r_sum, 4, 31, 0xffffffff;\n"
        "    mov.b32 %f_shfl, %r_shfl; add.f32 %accum, %accum, %f_shfl;\n"
        "    mov.b32 %r_sum, %accum;\n"
        "    shfl.sync.down.b32 %r_shfl|%p_shfl, %r_sum, 2, 31, 0xffffffff;\n"
        "    mov.b32 %f_shfl, %r_shfl; add.f32 %accum, %accum, %f_shfl;\n"
        "    mov.b32 %r_sum, %accum;\n"
        "    shfl.sync.down.b32 %r_shfl|%p_shfl, %r_sum, 1, 31, 0xffffffff;\n"
        "    mov.b32 %f_shfl, %r_shfl; add.f32 %accum, %accum, %f_shfl;\n"
        "\n"
        "    setp.ne.u32 %p_lane0, %lane, 0;\n"
        "    @%p_lane0 bra ROUTER_DONE;\n"
        "    mul.wide.u32 %elem_off, %row, 4;\n"
        "    add.u64 %p_score, %rd_s, %elem_off;\n"
        "    st.global.f32 [%p_score], %accum;\n"
        "\n"
        "ROUTER_DONE:\n"
    );
}

void zcc_ptx_emit_crypto_primitives(zcc_ptx_builder_t *b) {
    if (!b) return;

    if (b->param_count == 0) {
        zcc_ptx_add_param(b, ".u64", "out_ptr");
        zcc_ptx_add_param(b, ".u32", "val_a");
        zcc_ptx_add_param(b, ".u32", "val_b");
        zcc_ptx_add_param(b, ".u32", "val_c");
    }

    zcc_ptx_emit_str(b,
        "    .reg .b32 %a, %b, %c;\n"
        "    .reg .b32 %r_bswap, %r_popc, %r_clz, %r_bfe, %r_bfi;\n"
        "    .reg .b32 %r_sig0_1, %r_sig0_2, %r_sig0_3, %r_sigma0;\n"
        "    .reg .b32 %r_sig1_1, %r_sig1_2, %r_sig1_3, %r_sigma1;\n"
        "    .reg .b64 %p_out, %p;\n"
        "\n"
        "    ld.param.u32 %a, [val_a];\n"
        "    ld.param.u32 %b, [val_b];\n"
        "    ld.param.u32 %c, [val_c];\n"
        "    ld.param.u64 %p_out, [out_ptr];\n"
        "\n"
        "    // 1. Hardware 32-bit Byte Permute / Endian Swap (prmt.b32)\n"
        "    prmt.b32 %r_bswap, %a, 0, 0x0123;\n"
        "\n"
        "    // 2. Hardware Population Count (popc.b32)\n"
        "    popc.b32 %r_popc, %a;\n"
        "\n"
        "    // 3. Hardware Count Leading Zeros (clz.b32)\n"
        "    clz.b32 %r_clz, %a;\n"
        "\n"
        "    // 4. Hardware Bit Field Extract (bfe.u32: extract 8 bits from bit 4)\n"
        "    bfe.u32 %r_bfe, %a, 4, 8;\n"
        "\n"
        "    // 5. Hardware Bit Field Insert (bfi.b32: insert 8 bits of %b into %a at bit 8)\n"
        "    bfi.b32 %r_bfi, %b, %a, 8, 8;\n"
        "\n"
        "    // 6. SHA-256 Sigma0: ROTR^2(a) ^ ROTR^13(a) ^ ROTR^22(a)\n"
        "    shf.r.wrap.b32 %r_sig0_1, %a, %a, 2;\n"
        "    shf.r.wrap.b32 %r_sig0_2, %a, %a, 13;\n"
        "    shf.r.wrap.b32 %r_sig0_3, %a, %a, 22;\n"
        "    lop3.b32 %r_sigma0, %r_sig0_1, %r_sig0_2, %r_sig0_3, 0x96;\n"
        "\n"
        "    // 7. SHA-256 Sigma1: ROTR^6(a) ^ ROTR^11(a) ^ ROTR^25(a)\n"
        "    shf.r.wrap.b32 %r_sig1_1, %a, %a, 6;\n"
        "    shf.r.wrap.b32 %r_sig1_2, %a, %a, 11;\n"
        "    shf.r.wrap.b32 %r_sig1_3, %a, %a, 25;\n"
        "    lop3.b32 %r_sigma1, %r_sig1_1, %r_sig1_2, %r_sig1_3, 0x96;\n"
        "\n"
        "    // Store 7 scalar results sequentially\n"
        "    st.global.u32 [%p_out], %r_bswap;\n"
        "    add.u64 %p, %p_out, 4;   st.global.u32 [%p], %r_popc;\n"
        "    add.u64 %p, %p_out, 8;   st.global.u32 [%p], %r_clz;\n"
        "    add.u64 %p, %p_out, 12;  st.global.u32 [%p], %r_bfe;\n"
        "    add.u64 %p, %p_out, 16;  st.global.u32 [%p], %r_bfi;\n"
        "    add.u64 %p, %p_out, 20;  st.global.u32 [%p], %r_sigma0;\n"
        "    add.u64 %p, %p_out, 24;  st.global.u32 [%p], %r_sigma1;\n"
    );
}

void zcc_ptx_emit_sha256_round(zcc_ptx_builder_t *b) {
    if (!b) return;

    if (b->param_count == 0) {
        zcc_ptx_add_param(b, ".u64", "state_ptr");
        zcc_ptx_add_param(b, ".u32", "k_t");
        zcc_ptx_add_param(b, ".u32", "w_t");
    }

    zcc_ptx_emit_str(b,
        "    .reg .b32 %a, %b, %c, %d, %e, %f, %g, %h;\n"
        "    .reg .b32 %kt, %wt, %t1, %t2;\n"
        "    .reg .b32 %s1_1, %s1_2, %s1_3, %sigma1;\n"
        "    .reg .b32 %ch, %s0_1, %s0_2, %s0_3, %sigma0, %maj;\n"
        "    .reg .b32 %new_a, %new_e;\n"
        "    .reg .b64 %p_state, %p;\n"
        "\n"
        "    ld.param.u64 %p_state, [state_ptr];\n"
        "    ld.param.u32 %kt, [k_t];\n"
        "    ld.param.u32 %wt, [w_t];\n"
        "\n"
        "    // Load 8-word SHA-256 state\n"
        "    ld.global.u32 %a, [%p_state];\n"
        "    add.u64 %p, %p_state, 4;  ld.global.u32 %b, [%p];\n"
        "    add.u64 %p, %p_state, 8;  ld.global.u32 %c, [%p];\n"
        "    add.u64 %p, %p_state, 12; ld.global.u32 %d, [%p];\n"
        "    add.u64 %p, %p_state, 16; ld.global.u32 %e, [%p];\n"
        "    add.u64 %p, %p_state, 20; ld.global.u32 %f, [%p];\n"
        "    add.u64 %p, %p_state, 24; ld.global.u32 %g, [%p];\n"
        "    add.u64 %p, %p_state, 28; ld.global.u32 %h, [%p];\n"
        "\n"
        "    // 1. Compute Sigma1(e) = ROTR^6(e) ^ ROTR^11(e) ^ ROTR^25(e)\n"
        "    shf.r.wrap.b32 %s1_1, %e, %e, 6;\n"
        "    shf.r.wrap.b32 %s1_2, %e, %e, 11;\n"
        "    shf.r.wrap.b32 %s1_3, %e, %e, 25;\n"
        "    lop3.b32 %sigma1, %s1_1, %s1_2, %s1_3, 0x96;\n"
        "\n"
        "    // 2. Compute Ch(e, f, g) = (e & f) ^ (~e & g) via LOP3\n"
        "    lop3.b32 %ch, %e, %f, %g, 0xCA;\n"
        "\n"
        "    // 3. Compute Sigma0(a) = ROTR^2(a) ^ ROTR^13(a) ^ ROTR^22(a)\n"
        "    shf.r.wrap.b32 %s0_1, %a, %a, 2;\n"
        "    shf.r.wrap.b32 %s0_2, %a, %a, 13;\n"
        "    shf.r.wrap.b32 %s0_3, %a, %a, 22;\n"
        "    lop3.b32 %sigma0, %s0_1, %s0_2, %s0_3, 0x96;\n"
        "\n"
        "    // 4. Compute Maj(a, b, c) = (a & b) ^ (a & c) ^ (b & c) via LOP3\n"
        "    lop3.b32 %maj, %a, %b, %c, 0xE8;\n"
        "\n"
        "    // 5. Compute T1 = h + Sigma1 + Ch + Kt + Wt\n"
        "    add.s32 %t1, %h, %sigma1;\n"
        "    add.s32 %t1, %t1, %ch;\n"
        "    add.s32 %t1, %t1, %kt;\n"
        "    add.s32 %t1, %t1, %wt;\n"
        "\n"
        "    // 6. Compute T2 = Sigma0 + Maj\n"
        "    add.s32 %t2, %sigma0, %maj;\n"
        "\n"
        "    // 7. Update working state\n"
        "    add.s32 %new_e, %d, %t1;\n"
        "    add.s32 %new_a, %t1, %t2;\n"
        "\n"
        "    // Store updated state: (new_a, a, b, c, new_e, e, f, g)\n"
        "    st.global.u32 [%p_state], %new_a;\n"
        "    add.u64 %p, %p_state, 4;  st.global.u32 [%p], %a;\n"
        "    add.u64 %p, %p_state, 8;  st.global.u32 [%p], %b;\n"
        "    add.u64 %p, %p_state, 12; st.global.u32 [%p], %c;\n"
        "    add.u64 %p, %p_state, 16; st.global.u32 [%p], %new_e;\n"
        "    add.u64 %p, %p_state, 20; st.global.u32 [%p], %e;\n"
        "    add.u64 %p, %p_state, 24; st.global.u32 [%p], %f;\n"
        "    add.u64 %p, %p_state, 28; st.global.u32 [%p], %g;\n"
    );
}

const char* zcc_ptx_finalize(zcc_ptx_builder_t *b) {
    if (!b) return NULL;

    /* Build header and wrap kernel */
    char header[4608];
    snprintf(header, sizeof(header),
        "// =========================================================================\n"
        "// ZKAEDI COMPILER // NATIVE BLACKWELL SM 12.0 DIRECT PTX BACKEND\n"
        "// Kernel: %s | Target: %s | PTX ISA: %.1f\n"
        "// =========================================================================\n"
        ".version %.1f\n"
        ".target %s\n"
        ".address_size 64\n"
        "\n"
        ".visible .entry %s(%s\n) {\n",
        b->kernel_name, b->target, b->version,
        b->version, b->target,
        b->kernel_name, b->param_block
    );

    size_t head_len = strlen(header);
    size_t footer_len = strlen("    ret;\n}\n");
    size_t total_needed = head_len + b->length + footer_len + 1;

    char *final_buf = (char*)malloc(total_needed);
    if (!final_buf) return NULL;

    memcpy(final_buf, header, head_len);
    memcpy(final_buf + head_len, b->buf, b->length);
    memcpy(final_buf + head_len + b->length, "    ret;\n}\n", footer_len);
    final_buf[total_needed - 1] = '\0';

    free(b->buf);
    b->buf = final_buf;
    b->capacity = total_needed;
    b->length = total_needed - 1;

    return b->buf;
}

void zcc_ptx_free(zcc_ptx_builder_t *b) {
    if (!b) return;
    if (b->buf) free(b->buf);
    free(b);
}
