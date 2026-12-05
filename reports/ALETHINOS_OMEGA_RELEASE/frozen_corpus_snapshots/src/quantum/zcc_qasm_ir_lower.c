/*
 * src/quantum/zcc_qasm_ir_lower.c — Direct OpenQASM AST to Native ZCC IR Lowering
 * ==============================================================================
 * Translates ZCCQasmCircuit AST directly into a ZCC 3-Address SSA IR Module (ir_module_t)
 * without generating or reparsing intermediate C text.
 *
 * Supported QASM gates in minimal slice:
 *   - ID (Identity)
 *   - H (Hadamard)
 *   - X (Pauli-X / NOT)
 *   - CX (Controlled-NOT)
 *
 * Semantic Invariants:
 *   - Fail-Closed Policy: Any unsupported gate, invalid/negative qubit index, or unindexed
 *     register reference immediately returns error (-1).
 *   - Bound Compile-Time Unrolling: Minimal slice bounds qubit count to 1 <= n <= 6.
 *   - Statevector Initialization: Explicitly emits IR initialization for all 2^n real and
 *     imaginary amplitudes (state_re[0]=1.0, all other state_re[i]=0.0, state_im[i]=0.0).
 *   - Explicit Pointer Arithmetic: Computes element addresses with IR_CONST + IR_ADD for
 *     all buffer loads and stores.
 *   - Aliasing Invariant: Reads all old amplitudes before writing updated values.
 */

#include "include/zcc_qasm_ir.h"
#include "include/zcc_qasm.h"
#include "ir.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>

#ifndef M_SQRT1_2
#define M_SQRT1_2 0.70710678118654752440
#endif

#ifdef ZCC_MUT_INVERT_H_SIGN
/* MUT-QSIMD-001: Invert Hadamard subtraction to addition */
#define H_DIFF_OP IR_FADD
#else
#define H_DIFF_OP IR_FSUB
#endif

#ifdef ZCC_DISABLE_SIMD_LOWERING
#define SIMD_ENABLED 0
#else
#define SIMD_ENABLED 1
#endif

#define MAX_SCALAR_UNROLLED_QUBITS 10

static int resolve_qubit_linear_idx(const ZCCQasmCircuit *circ, const ZCCQasmQubitRef *ref) {
    if (!circ || !ref) return -1;
    /* QSIMD-G2-012: Explicitly reject unindexed/negative qubit references */
    if (ref->index < 0) return -1;

    for (int i = 0; i < circ->num_registers; i++) {
        if (circ->registers[i].type == QASM_REG_QUANTUM && strcmp(circ->registers[i].name, ref->reg_name) == 0) {
            if (ref->index >= circ->registers[i].size) return -1;
            return circ->registers[i].base_offset + ref->index;
        }
    }
    return -1;
}

int zcc_qasm_lower_to_ir(const ZCCQasmCircuit *circ,
                         ZCCQasmIRLowerResult *out_result,
                         char *err_buf,
                         size_t err_buf_size) {
    if (!circ || !out_result) {
        if (err_buf && err_buf_size > 0) {
            snprintf(err_buf, err_buf_size, "Null circuit or output result pointer in zcc_qasm_lower_to_ir");
        }
        return -1;
    }

    memset(out_result, 0, sizeof(*out_result));

    size_t num_qubits = (size_t)circ->total_qubits;
    /* QSIMD-G2-011: Strict bounded compile-time unrolling ceiling */
    if (num_qubits == 0 || num_qubits > MAX_SCALAR_UNROLLED_QUBITS) {
        if (err_buf && err_buf_size > 0) {
            snprintf(err_buf, err_buf_size,
                     "Qubit count %zu exceeds minimal scalar unrolling ceiling (%d)",
                     num_qubits, MAX_SCALAR_UNROLLED_QUBITS);
        }
        return -1;
    }

    size_t num_amplitudes = (size_t)1 << num_qubits;
    out_result->num_qubits = num_qubits;
    out_result->num_amplitudes = num_amplitudes;

    /* 1. Create native IR module and function */
    ir_module_t *mod = ir_module_create();
    if (!mod) {
        if (err_buf && err_buf_size > 0) {
            snprintf(err_buf, err_buf_size, "Failed to allocate ir_module_t");
        }
        return -1;
    }

    /* qasm_circuit_kernel(double *out_re, double *out_im) */
    ir_func_t *fn = ir_func_create(mod, "qasm_circuit_kernel", IR_TY_VOID, 2);
    if (!fn) {
        ir_module_free(mod);
        if (err_buf && err_buf_size > 0) {
            snprintf(err_buf, err_buf_size, "Failed to create ir_func_t in module");
        }
        return -1;
    }
    fn->param_types[0] = IR_TY_PTR;
    fn->param_types[1] = IR_TY_PTR;
    strncpy(fn->param_names[0], "%stack_-8", IR_NAME_MAX - 1);
    strncpy(fn->param_names[1], "%stack_-16", IR_NAME_MAX - 1);

    out_result->ir_mod = mod;
    out_result->exec_func = fn;

    /* 2. Allocate statevector buffers on stack in IR */
    char buf_re[IR_NAME_MAX], buf_im[IR_NAME_MAX];
    ir_fresh_tmp(fn, buf_re);
    ir_fresh_tmp(fn, buf_im);
    ir_emit(fn, IR_ALLOCA, IR_TY_PTR, buf_re, "", "", "", (long)(num_amplitudes * sizeof(double)), 1);
    ir_emit(fn, IR_ALLOCA, IR_TY_PTR, buf_im, "", "", "", (long)(num_amplitudes * sizeof(double)), 2);

    /* 3. Explicitly initialize all 2^n amplitudes to zero and state_re[0] = 1.0 */
    char tmp_zero[IR_NAME_MAX];
    ir_fresh_tmp(fn, tmp_zero);
    union { double d; long l; } u_zero;
    u_zero.d = 0.0;
    ir_emit(fn, IR_FCONST, IR_TY_F64, tmp_zero, "", "", "", u_zero.l, 3);

    for (size_t i = 0; i < num_amplitudes; i++) {
        char t_off[IR_NAME_MAX], p_re[IR_NAME_MAX], p_im[IR_NAME_MAX];
        ir_fresh_tmp(fn, t_off); ir_fresh_tmp(fn, p_re); ir_fresh_tmp(fn, p_im);
        ir_emit(fn, IR_CONST, IR_TY_I64, t_off, "", "", "", (long)(i * sizeof(double)), 4);
        ir_emit(fn, IR_ADD, IR_TY_PTR, p_re, buf_re, t_off, "", 0, 4);
        ir_emit(fn, IR_ADD, IR_TY_PTR, p_im, buf_im, t_off, "", 0, 4);
        ir_emit(fn, IR_STORE, IR_TY_F64, p_re, tmp_zero, "", "", 0, 4);
        ir_emit(fn, IR_STORE, IR_TY_F64, p_im, tmp_zero, "", "", 0, 4);
    }

    char tmp_one[IR_NAME_MAX];
    ir_fresh_tmp(fn, tmp_one);
    union { double d; long l; } u_one;
    u_one.d = 1.0;
    ir_emit(fn, IR_FCONST, IR_TY_F64, tmp_one, "", "", "", u_one.l, 5);
    ir_emit(fn, IR_STORE, IR_TY_F64, buf_re, tmp_one, "", "", 0, 6);

    size_t gates_lowered = 0;

    /* 4. Lower each quantum gate instruction */
    for (const ZCCQasmOp *op = circ->head_op; op; op = op->next) {
        if (op->kind == QASM_OP_HEADER || op->kind == QASM_OP_INCLUDE || op->kind == QASM_OP_BARRIER) {
            continue;
        }

        if (op->kind == QASM_OP_ID) {
            int q = resolve_qubit_linear_idx(circ, &op->qubits[0]);
            if (q < 0 || (size_t)q >= num_qubits) {
                if (err_buf && err_buf_size > 0) snprintf(err_buf, err_buf_size, "Invalid or unindexed qubit in ID gate at line %d", op->line);
                zcc_qasm_ir_lower_result_free(out_result);
                return -1;
            }
            gates_lowered++;
            continue;
        }

        if (op->kind == QASM_OP_H) {
            int q = resolve_qubit_linear_idx(circ, &op->qubits[0]);
            if (q < 0 || (size_t)q >= num_qubits) {
                if (err_buf && err_buf_size > 0) snprintf(err_buf, err_buf_size, "Invalid or unindexed qubit in H gate at line %d", op->line);
                zcc_qasm_ir_lower_result_free(out_result);
                return -1;
            }

            size_t stride = (size_t)1 << q;
            size_t period = stride << 1;

            char tmp_inv_sqrt2[IR_NAME_MAX];
            ir_fresh_tmp(fn, tmp_inv_sqrt2);
            union { double d; long l; } u_inv;
            u_inv.d = M_SQRT1_2;
            ir_emit(fn, IR_FCONST, IR_TY_F64, tmp_inv_sqrt2, "", "", "", u_inv.l, op->line);

            if (SIMD_ENABLED && stride >= 8) {
                /* 512-bit AVX-512 8-Lane Vector Path for Stride >= 8 */
                char c_inv_buf[IR_NAME_MAX], c_inv_vec[IR_NAME_MAX];
                ir_fresh_tmp(fn, c_inv_buf);
                ir_fresh_tmp(fn, c_inv_vec);
                ir_emit(fn, IR_ALLOCA, IR_TY_PTR, c_inv_buf, "", "", "", 64, op->line);
                for (int lane = 0; lane < 8; lane++) {
                    char l_off[IR_NAME_MAX], l_ptr[IR_NAME_MAX];
                    ir_fresh_tmp(fn, l_off); ir_fresh_tmp(fn, l_ptr);
                    ir_emit(fn, IR_CONST, IR_TY_I64, l_off, "", "", "", (long)(lane * sizeof(double)), op->line);
                    ir_emit(fn, IR_ADD, IR_TY_PTR, l_ptr, c_inv_buf, l_off, "", 0, op->line);
                    ir_emit(fn, IR_STORE, IR_TY_F64, l_ptr, tmp_inv_sqrt2, "", "", 0, op->line);
                }
                ir_emit(fn, IR_VLOAD8, IR_TY_V8F64, c_inv_vec, c_inv_buf, "", "", 0, op->line);

                for (size_t base = 0; base < num_amplitudes; base += period) {
                    for (size_t j = 0; j < stride; j += 8) {
                        size_t i0 = base + j;
                        size_t i1 = i0 + stride;

                        char off0[IR_NAME_MAX], off1[IR_NAME_MAX];
                        char ptr_re0[IR_NAME_MAX], ptr_re1[IR_NAME_MAX];
                        char ptr_im0[IR_NAME_MAX], ptr_im1[IR_NAME_MAX];
                        ir_fresh_tmp(fn, off0); ir_fresh_tmp(fn, off1);
                        ir_fresh_tmp(fn, ptr_re0); ir_fresh_tmp(fn, ptr_re1);
                        ir_fresh_tmp(fn, ptr_im0); ir_fresh_tmp(fn, ptr_im1);

                        ir_emit(fn, IR_CONST, IR_TY_I64, off0, "", "", "", (long)(i0 * sizeof(double)), op->line);
                        ir_emit(fn, IR_CONST, IR_TY_I64, off1, "", "", "", (long)(i1 * sizeof(double)), op->line);

                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_re0, buf_re, off0, "", 0, op->line);
                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_re1, buf_re, off1, "", 0, op->line);
                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_im0, buf_im, off0, "", 0, op->line);
                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_im1, buf_im, off1, "", 0, op->line);

                        char v_old_re0[IR_NAME_MAX], v_old_re1[IR_NAME_MAX];
                        char v_old_im0[IR_NAME_MAX], v_old_im1[IR_NAME_MAX];
                        char v_sum_re[IR_NAME_MAX], v_diff_re[IR_NAME_MAX];
                        char v_sum_im[IR_NAME_MAX], v_diff_im[IR_NAME_MAX];
                        char v_new_re0[IR_NAME_MAX], v_new_re1[IR_NAME_MAX];
                        char v_new_im0[IR_NAME_MAX], v_new_im1[IR_NAME_MAX];

                        ir_fresh_tmp(fn, v_old_re0); ir_fresh_tmp(fn, v_old_re1);
                        ir_fresh_tmp(fn, v_old_im0); ir_fresh_tmp(fn, v_old_im1);
                        ir_fresh_tmp(fn, v_sum_re); ir_fresh_tmp(fn, v_diff_re);
                        ir_fresh_tmp(fn, v_sum_im); ir_fresh_tmp(fn, v_diff_im);
                        ir_fresh_tmp(fn, v_new_re0); ir_fresh_tmp(fn, v_new_re1);
                        ir_fresh_tmp(fn, v_new_im0); ir_fresh_tmp(fn, v_new_im1);

                        /* 8-lane vector loads */
                        ir_emit(fn, IR_VLOAD8, IR_TY_V8F64, v_old_re0, ptr_re0, "", "", 0, op->line);
                        ir_emit(fn, IR_VLOAD8, IR_TY_V8F64, v_old_re1, ptr_re1, "", "", 0, op->line);
                        ir_emit(fn, IR_VLOAD8, IR_TY_V8F64, v_old_im0, ptr_im0, "", "", 0, op->line);
                        ir_emit(fn, IR_VLOAD8, IR_TY_V8F64, v_old_im1, ptr_im1, "", "", 0, op->line);

                        /* 8-lane vector arithmetic */
                        ir_emit(fn, IR_VFADD, IR_TY_V8F64, v_sum_re, v_old_re0, v_old_re1, "", 0, op->line);
#ifdef ZCC_MUT_INVERT_H_SIGN
                        ir_emit(fn, IR_VFADD, IR_TY_V8F64, v_diff_re, v_old_re0, v_old_re1, "", 0, op->line);
#else
                        ir_emit(fn, IR_VFSUB, IR_TY_V8F64, v_diff_re, v_old_re0, v_old_re1, "", 0, op->line);
#endif
                        ir_emit(fn, IR_VFMUL, IR_TY_V8F64, v_new_re0, v_sum_re, c_inv_vec, "", 0, op->line);
                        ir_emit(fn, IR_VFMUL, IR_TY_V8F64, v_new_re1, v_diff_re, c_inv_vec, "", 0, op->line);

                        ir_emit(fn, IR_VFADD, IR_TY_V8F64, v_sum_im, v_old_im0, v_old_im1, "", 0, op->line);
#ifdef ZCC_MUT_INVERT_H_SIGN
                        ir_emit(fn, IR_VFADD, IR_TY_V8F64, v_diff_im, v_old_im0, v_old_im1, "", 0, op->line);
#else
                        ir_emit(fn, IR_VFSUB, IR_TY_V8F64, v_diff_im, v_old_im0, v_old_im1, "", 0, op->line);
#endif
                        ir_emit(fn, IR_VFMUL, IR_TY_V8F64, v_new_im0, v_sum_im, c_inv_vec, "", 0, op->line);
                        ir_emit(fn, IR_VFMUL, IR_TY_V8F64, v_new_im1, v_diff_im, c_inv_vec, "", 0, op->line);

                        /* 8-lane vector stores */
                        ir_emit(fn, IR_VSTORE8, IR_TY_V8F64, ptr_re0, v_new_re0, "", "", 0, op->line);
                        ir_emit(fn, IR_VSTORE8, IR_TY_V8F64, ptr_re1, v_new_re1, "", "", 0, op->line);
                        ir_emit(fn, IR_VSTORE8, IR_TY_V8F64, ptr_im0, v_new_im0, "", "", 0, op->line);
                        ir_emit(fn, IR_VSTORE8, IR_TY_V8F64, ptr_im1, v_new_im1, "", "", 0, op->line);
                    }
                }
            } else if (SIMD_ENABLED && stride >= 4) {
                /* 256-bit AVX 4-Lane Vector Path for Stride >= 4 */
                char c_inv_buf[IR_NAME_MAX], c_inv_vec[IR_NAME_MAX];
                ir_fresh_tmp(fn, c_inv_buf);
                ir_fresh_tmp(fn, c_inv_vec);
                ir_emit(fn, IR_ALLOCA, IR_TY_PTR, c_inv_buf, "", "", "", 32, op->line);
                for (int lane = 0; lane < 4; lane++) {
                    char l_off[IR_NAME_MAX], l_ptr[IR_NAME_MAX];
                    ir_fresh_tmp(fn, l_off); ir_fresh_tmp(fn, l_ptr);
                    ir_emit(fn, IR_CONST, IR_TY_I64, l_off, "", "", "", (long)(lane * sizeof(double)), op->line);
                    ir_emit(fn, IR_ADD, IR_TY_PTR, l_ptr, c_inv_buf, l_off, "", 0, op->line);
                    ir_emit(fn, IR_STORE, IR_TY_F64, l_ptr, tmp_inv_sqrt2, "", "", 0, op->line);
                }
                ir_emit(fn, IR_VLOAD4, IR_TY_V4F64, c_inv_vec, c_inv_buf, "", "", 0, op->line);

                for (size_t base = 0; base < num_amplitudes; base += period) {
                    for (size_t j = 0; j < stride; j += 4) {
                        size_t i0 = base + j;
                        size_t i1 = i0 + stride;

                        char off0[IR_NAME_MAX], off1[IR_NAME_MAX];
                        char ptr_re0[IR_NAME_MAX], ptr_re1[IR_NAME_MAX];
                        char ptr_im0[IR_NAME_MAX], ptr_im1[IR_NAME_MAX];
                        ir_fresh_tmp(fn, off0); ir_fresh_tmp(fn, off1);
                        ir_fresh_tmp(fn, ptr_re0); ir_fresh_tmp(fn, ptr_re1);
                        ir_fresh_tmp(fn, ptr_im0); ir_fresh_tmp(fn, ptr_im1);

                        ir_emit(fn, IR_CONST, IR_TY_I64, off0, "", "", "", (long)(i0 * sizeof(double)), op->line);
                        ir_emit(fn, IR_CONST, IR_TY_I64, off1, "", "", "", (long)(i1 * sizeof(double)), op->line);

                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_re0, buf_re, off0, "", 0, op->line);
                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_re1, buf_re, off1, "", 0, op->line);
                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_im0, buf_im, off0, "", 0, op->line);
                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_im1, buf_im, off1, "", 0, op->line);

                        char v_old_re0[IR_NAME_MAX], v_old_re1[IR_NAME_MAX];
                        char v_old_im0[IR_NAME_MAX], v_old_im1[IR_NAME_MAX];
                        char v_sum_re[IR_NAME_MAX], v_diff_re[IR_NAME_MAX];
                        char v_sum_im[IR_NAME_MAX], v_diff_im[IR_NAME_MAX];
                        char v_new_re0[IR_NAME_MAX], v_new_re1[IR_NAME_MAX];
                        char v_new_im0[IR_NAME_MAX], v_new_im1[IR_NAME_MAX];

                        ir_fresh_tmp(fn, v_old_re0); ir_fresh_tmp(fn, v_old_re1);
                        ir_fresh_tmp(fn, v_old_im0); ir_fresh_tmp(fn, v_old_im1);
                        ir_fresh_tmp(fn, v_sum_re); ir_fresh_tmp(fn, v_diff_re);
                        ir_fresh_tmp(fn, v_sum_im); ir_fresh_tmp(fn, v_diff_im);
                        ir_fresh_tmp(fn, v_new_re0); ir_fresh_tmp(fn, v_new_re1);
                        ir_fresh_tmp(fn, v_new_im0); ir_fresh_tmp(fn, v_new_im1);

                        /* 4-lane vector loads */
                        ir_emit(fn, IR_VLOAD4, IR_TY_V4F64, v_old_re0, ptr_re0, "", "", 0, op->line);
                        ir_emit(fn, IR_VLOAD4, IR_TY_V4F64, v_old_re1, ptr_re1, "", "", 0, op->line);
                        ir_emit(fn, IR_VLOAD4, IR_TY_V4F64, v_old_im0, ptr_im0, "", "", 0, op->line);
                        ir_emit(fn, IR_VLOAD4, IR_TY_V4F64, v_old_im1, ptr_im1, "", "", 0, op->line);

                        /* 4-lane vector arithmetic */
                        ir_emit(fn, IR_VFADD, IR_TY_V4F64, v_sum_re, v_old_re0, v_old_re1, "", 0, op->line);
#ifdef ZCC_MUT_INVERT_H_SIGN
                        ir_emit(fn, IR_VFADD, IR_TY_V4F64, v_diff_re, v_old_re0, v_old_re1, "", 0, op->line);
#else
                        ir_emit(fn, IR_VFSUB, IR_TY_V4F64, v_diff_re, v_old_re0, v_old_re1, "", 0, op->line);
#endif
                        ir_emit(fn, IR_VFMUL, IR_TY_V4F64, v_new_re0, v_sum_re, c_inv_vec, "", 0, op->line);
                        ir_emit(fn, IR_VFMUL, IR_TY_V4F64, v_new_re1, v_diff_re, c_inv_vec, "", 0, op->line);

                        ir_emit(fn, IR_VFADD, IR_TY_V4F64, v_sum_im, v_old_im0, v_old_im1, "", 0, op->line);
#ifdef ZCC_MUT_INVERT_H_SIGN
                        ir_emit(fn, IR_VFADD, IR_TY_V4F64, v_diff_im, v_old_im0, v_old_im1, "", 0, op->line);
#else
                        ir_emit(fn, IR_VFSUB, IR_TY_V4F64, v_diff_im, v_old_im0, v_old_im1, "", 0, op->line);
#endif
                        ir_emit(fn, IR_VFMUL, IR_TY_V4F64, v_new_im0, v_sum_im, c_inv_vec, "", 0, op->line);
                        ir_emit(fn, IR_VFMUL, IR_TY_V4F64, v_new_im1, v_diff_im, c_inv_vec, "", 0, op->line);

                        /* 4-lane vector stores */
                        ir_emit(fn, IR_VSTORE4, IR_TY_V4F64, ptr_re0, v_new_re0, "", "", 0, op->line);
                        ir_emit(fn, IR_VSTORE4, IR_TY_V4F64, ptr_re1, v_new_re1, "", "", 0, op->line);
                        ir_emit(fn, IR_VSTORE4, IR_TY_V4F64, ptr_im0, v_new_im0, "", "", 0, op->line);
                        ir_emit(fn, IR_VSTORE4, IR_TY_V4F64, ptr_im1, v_new_im1, "", "", 0, op->line);
                    }
                }
            } else {
                /* Stride < 4 scalar path */
                for (size_t base = 0; base < num_amplitudes; base += period) {
                    for (size_t j = 0; j < stride; j++) {
                        size_t i0 = base + j;
                        size_t i1 = i0 + stride;

                        char off0[IR_NAME_MAX], off1[IR_NAME_MAX];
                        char ptr_re0[IR_NAME_MAX], ptr_re1[IR_NAME_MAX];
                        char ptr_im0[IR_NAME_MAX], ptr_im1[IR_NAME_MAX];
                        ir_fresh_tmp(fn, off0); ir_fresh_tmp(fn, off1);
                        ir_fresh_tmp(fn, ptr_re0); ir_fresh_tmp(fn, ptr_re1);
                        ir_fresh_tmp(fn, ptr_im0); ir_fresh_tmp(fn, ptr_im1);

                        ir_emit(fn, IR_CONST, IR_TY_I64, off0, "", "", "", (long)(i0 * sizeof(double)), op->line);
                        ir_emit(fn, IR_CONST, IR_TY_I64, off1, "", "", "", (long)(i1 * sizeof(double)), op->line);

                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_re0, buf_re, off0, "", 0, op->line);
                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_re1, buf_re, off1, "", 0, op->line);
                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_im0, buf_im, off0, "", 0, op->line);
                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_im1, buf_im, off1, "", 0, op->line);

                        char t_old_re0[IR_NAME_MAX], t_old_re1[IR_NAME_MAX];
                        char t_old_im0[IR_NAME_MAX], t_old_im1[IR_NAME_MAX];
                        char t_sum_re[IR_NAME_MAX], t_diff_re[IR_NAME_MAX];
                        char t_sum_im[IR_NAME_MAX], t_diff_im[IR_NAME_MAX];
                        char t_new_re0[IR_NAME_MAX], t_new_re1[IR_NAME_MAX];
                        char t_new_im0[IR_NAME_MAX], t_new_im1[IR_NAME_MAX];

                        ir_fresh_tmp(fn, t_old_re0); ir_fresh_tmp(fn, t_old_re1);
                        ir_fresh_tmp(fn, t_old_im0); ir_fresh_tmp(fn, t_old_im1);
                        ir_fresh_tmp(fn, t_sum_re); ir_fresh_tmp(fn, t_diff_re);
                        ir_fresh_tmp(fn, t_sum_im); ir_fresh_tmp(fn, t_diff_im);
                        ir_fresh_tmp(fn, t_new_re0); ir_fresh_tmp(fn, t_new_re1);
                        ir_fresh_tmp(fn, t_new_im0); ir_fresh_tmp(fn, t_new_im1);

                        /* Read old amplitudes */
                        ir_emit(fn, IR_LOAD, IR_TY_F64, t_old_re0, ptr_re0, "", "", 0, op->line);
                        ir_emit(fn, IR_LOAD, IR_TY_F64, t_old_re1, ptr_re1, "", "", 0, op->line);
                        ir_emit(fn, IR_LOAD, IR_TY_F64, t_old_im0, ptr_im0, "", "", 0, op->line);
                        ir_emit(fn, IR_LOAD, IR_TY_F64, t_old_im1, ptr_im1, "", "", 0, op->line);

                        /* Compute arithmetic */
                        ir_emit(fn, IR_FADD, IR_TY_F64, t_sum_re, t_old_re0, t_old_re1, "", 0, op->line);
                        ir_emit(fn, H_DIFF_OP, IR_TY_F64, t_diff_re, t_old_re0, t_old_re1, "", 0, op->line);
                        ir_emit(fn, IR_FMUL, IR_TY_F64, t_new_re0, t_sum_re, tmp_inv_sqrt2, "", 0, op->line);
                        ir_emit(fn, IR_FMUL, IR_TY_F64, t_new_re1, t_diff_re, tmp_inv_sqrt2, "", 0, op->line);

                        ir_emit(fn, IR_FADD, IR_TY_F64, t_sum_im, t_old_im0, t_old_im1, "", 0, op->line);
                        ir_emit(fn, H_DIFF_OP, IR_TY_F64, t_diff_im, t_old_im0, t_old_im1, "", 0, op->line);
                        ir_emit(fn, IR_FMUL, IR_TY_F64, t_new_im0, t_sum_im, tmp_inv_sqrt2, "", 0, op->line);
                        ir_emit(fn, IR_FMUL, IR_TY_F64, t_new_im1, t_diff_im, tmp_inv_sqrt2, "", 0, op->line);

                        /* Write new amplitudes */
                        ir_emit(fn, IR_STORE, IR_TY_F64, ptr_re0, t_new_re0, "", "", 0, op->line);
                        ir_emit(fn, IR_STORE, IR_TY_F64, ptr_re1, t_new_re1, "", "", 0, op->line);
                        ir_emit(fn, IR_STORE, IR_TY_F64, ptr_im0, t_new_im0, "", "", 0, op->line);
                        ir_emit(fn, IR_STORE, IR_TY_F64, ptr_im1, t_new_im1, "", "", 0, op->line);
                    }
                }
            }
            gates_lowered++;
            continue;
        }

        if (op->kind == QASM_OP_X) {
            int q = resolve_qubit_linear_idx(circ, &op->qubits[0]);
            if (q < 0 || (size_t)q >= num_qubits) {
                if (err_buf && err_buf_size > 0) snprintf(err_buf, err_buf_size, "Invalid or unindexed qubit in X gate at line %d", op->line);
                zcc_qasm_ir_lower_result_free(out_result);
                return -1;
            }

            size_t stride = (size_t)1 << q;
            size_t period = stride << 1;

            if (SIMD_ENABLED && stride >= 8) {
                /* 512-bit AVX-512 Vector Path for Stride >= 8 */
                for (size_t base = 0; base < num_amplitudes; base += period) {
                    for (size_t j = 0; j < stride; j += 8) {
                        size_t i0 = base + j;
                        size_t i1 = i0 + stride;

                        char off0[IR_NAME_MAX], off1[IR_NAME_MAX];
                        char ptr_re0[IR_NAME_MAX], ptr_re1[IR_NAME_MAX];
                        char ptr_im0[IR_NAME_MAX], ptr_im1[IR_NAME_MAX];
                        ir_fresh_tmp(fn, off0); ir_fresh_tmp(fn, off1);
                        ir_fresh_tmp(fn, ptr_re0); ir_fresh_tmp(fn, ptr_re1);
                        ir_fresh_tmp(fn, ptr_im0); ir_fresh_tmp(fn, ptr_im1);

                        ir_emit(fn, IR_CONST, IR_TY_I64, off0, "", "", "", (long)(i0 * sizeof(double)), op->line);
                        ir_emit(fn, IR_CONST, IR_TY_I64, off1, "", "", "", (long)(i1 * sizeof(double)), op->line);

                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_re0, buf_re, off0, "", 0, op->line);
                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_re1, buf_re, off1, "", 0, op->line);
                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_im0, buf_im, off0, "", 0, op->line);
                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_im1, buf_im, off1, "", 0, op->line);

                        char v_old_re0[IR_NAME_MAX], v_old_re1[IR_NAME_MAX];
                        char v_old_im0[IR_NAME_MAX], v_old_im1[IR_NAME_MAX];
                        ir_fresh_tmp(fn, v_old_re0); ir_fresh_tmp(fn, v_old_re1);
                        ir_fresh_tmp(fn, v_old_im0); ir_fresh_tmp(fn, v_old_im1);

                        ir_emit(fn, IR_VLOAD8, IR_TY_V8F64, v_old_re0, ptr_re0, "", "", 0, op->line);
                        ir_emit(fn, IR_VLOAD8, IR_TY_V8F64, v_old_re1, ptr_re1, "", "", 0, op->line);
                        ir_emit(fn, IR_VLOAD8, IR_TY_V8F64, v_old_im0, ptr_im0, "", "", 0, op->line);
                        ir_emit(fn, IR_VLOAD8, IR_TY_V8F64, v_old_im1, ptr_im1, "", "", 0, op->line);

                        /* Swap 8-lane vectors */
                        ir_emit(fn, IR_VSTORE8, IR_TY_V8F64, ptr_re0, v_old_re1, "", "", 0, op->line);
                        ir_emit(fn, IR_VSTORE8, IR_TY_V8F64, ptr_re1, v_old_re0, "", "", 0, op->line);
                        ir_emit(fn, IR_VSTORE8, IR_TY_V8F64, ptr_im0, v_old_im1, "", "", 0, op->line);
                        ir_emit(fn, IR_VSTORE8, IR_TY_V8F64, ptr_im1, v_old_im0, "", "", 0, op->line);
                    }
                }
            } else if (SIMD_ENABLED && stride >= 4) {
                /* 256-bit AVX Vector Path for Stride >= 4 */
                for (size_t base = 0; base < num_amplitudes; base += period) {
                    for (size_t j = 0; j < stride; j += 4) {
                        size_t i0 = base + j;
                        size_t i1 = i0 + stride;

                        char off0[IR_NAME_MAX], off1[IR_NAME_MAX];
                        char ptr_re0[IR_NAME_MAX], ptr_re1[IR_NAME_MAX];
                        char ptr_im0[IR_NAME_MAX], ptr_im1[IR_NAME_MAX];
                        ir_fresh_tmp(fn, off0); ir_fresh_tmp(fn, off1);
                        ir_fresh_tmp(fn, ptr_re0); ir_fresh_tmp(fn, ptr_re1);
                        ir_fresh_tmp(fn, ptr_im0); ir_fresh_tmp(fn, ptr_im1);

                        ir_emit(fn, IR_CONST, IR_TY_I64, off0, "", "", "", (long)(i0 * sizeof(double)), op->line);
                        ir_emit(fn, IR_CONST, IR_TY_I64, off1, "", "", "", (long)(i1 * sizeof(double)), op->line);

                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_re0, buf_re, off0, "", 0, op->line);
                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_re1, buf_re, off1, "", 0, op->line);
                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_im0, buf_im, off0, "", 0, op->line);
                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_im1, buf_im, off1, "", 0, op->line);

                        char v_old_re0[IR_NAME_MAX], v_old_re1[IR_NAME_MAX];
                        char v_old_im0[IR_NAME_MAX], v_old_im1[IR_NAME_MAX];
                        ir_fresh_tmp(fn, v_old_re0); ir_fresh_tmp(fn, v_old_re1);
                        ir_fresh_tmp(fn, v_old_im0); ir_fresh_tmp(fn, v_old_im1);

                        ir_emit(fn, IR_VLOAD4, IR_TY_V4F64, v_old_re0, ptr_re0, "", "", 0, op->line);
                        ir_emit(fn, IR_VLOAD4, IR_TY_V4F64, v_old_re1, ptr_re1, "", "", 0, op->line);
                        ir_emit(fn, IR_VLOAD4, IR_TY_V4F64, v_old_im0, ptr_im0, "", "", 0, op->line);
                        ir_emit(fn, IR_VLOAD4, IR_TY_V4F64, v_old_im1, ptr_im1, "", "", 0, op->line);

                        /* Swap 4-lane vectors */
                        ir_emit(fn, IR_VSTORE4, IR_TY_V4F64, ptr_re0, v_old_re1, "", "", 0, op->line);
                        ir_emit(fn, IR_VSTORE4, IR_TY_V4F64, ptr_re1, v_old_re0, "", "", 0, op->line);
                        ir_emit(fn, IR_VSTORE4, IR_TY_V4F64, ptr_im0, v_old_im1, "", "", 0, op->line);
                        ir_emit(fn, IR_VSTORE4, IR_TY_V4F64, ptr_im1, v_old_im0, "", "", 0, op->line);
                    }
                }
            } else {
                for (size_t base = 0; base < num_amplitudes; base += period) {
                    for (size_t j = 0; j < stride; j++) {
                        size_t i0 = base + j;
                        size_t i1 = i0 + stride;

                        char off0[IR_NAME_MAX], off1[IR_NAME_MAX];
                        char ptr_re0[IR_NAME_MAX], ptr_re1[IR_NAME_MAX];
                        char ptr_im0[IR_NAME_MAX], ptr_im1[IR_NAME_MAX];
                        ir_fresh_tmp(fn, off0); ir_fresh_tmp(fn, off1);
                        ir_fresh_tmp(fn, ptr_re0); ir_fresh_tmp(fn, ptr_re1);
                        ir_fresh_tmp(fn, ptr_im0); ir_fresh_tmp(fn, ptr_im1);

                        ir_emit(fn, IR_CONST, IR_TY_I64, off0, "", "", "", (long)(i0 * sizeof(double)), op->line);
                        ir_emit(fn, IR_CONST, IR_TY_I64, off1, "", "", "", (long)(i1 * sizeof(double)), op->line);

                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_re0, buf_re, off0, "", 0, op->line);
                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_re1, buf_re, off1, "", 0, op->line);
                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_im0, buf_im, off0, "", 0, op->line);
                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_im1, buf_im, off1, "", 0, op->line);

                        char t_old_re0[IR_NAME_MAX], t_old_re1[IR_NAME_MAX];
                        char t_old_im0[IR_NAME_MAX], t_old_im1[IR_NAME_MAX];
                        ir_fresh_tmp(fn, t_old_re0); ir_fresh_tmp(fn, t_old_re1);
                        ir_fresh_tmp(fn, t_old_im0); ir_fresh_tmp(fn, t_old_im1);

                        ir_emit(fn, IR_LOAD, IR_TY_F64, t_old_re0, ptr_re0, "", "", 0, op->line);
                        ir_emit(fn, IR_LOAD, IR_TY_F64, t_old_re1, ptr_re1, "", "", 0, op->line);
                        ir_emit(fn, IR_LOAD, IR_TY_F64, t_old_im0, ptr_im0, "", "", 0, op->line);
                        ir_emit(fn, IR_LOAD, IR_TY_F64, t_old_im1, ptr_im1, "", "", 0, op->line);

                        /* Swap amplitudes */
                        ir_emit(fn, IR_STORE, IR_TY_F64, ptr_re0, t_old_re1, "", "", 0, op->line);
                        ir_emit(fn, IR_STORE, IR_TY_F64, ptr_re1, t_old_re0, "", "", 0, op->line);
                        ir_emit(fn, IR_STORE, IR_TY_F64, ptr_im0, t_old_im1, "", "", 0, op->line);
                        ir_emit(fn, IR_STORE, IR_TY_F64, ptr_im1, t_old_im0, "", "", 0, op->line);
                    }
                }
            }
            gates_lowered++;
            continue;
        }

        if (op->kind == QASM_OP_CX) {
            int qc = resolve_qubit_linear_idx(circ, &op->qubits[0]);
            int qt = resolve_qubit_linear_idx(circ, &op->qubits[1]);
            if (qc < 0 || qt < 0 || (size_t)qc >= num_qubits || (size_t)qt >= num_qubits || qc == qt) {
                if (err_buf && err_buf_size > 0) snprintf(err_buf, err_buf_size, "Invalid or unindexed control/target qubit in CX gate at line %d", op->line);
                zcc_qasm_ir_lower_result_free(out_result);
                return -1;
            }

            size_t stride = (size_t)1 << qt;
            size_t period = stride << 1;
            size_t ctrl_mask = (size_t)1 << qc;

            for (size_t base = 0; base < num_amplitudes; base += period) {
                for (size_t j = 0; j < stride; j++) {
                    size_t i0 = base + j;
                    size_t i1 = i0 + stride;

                    if ((i0 & ctrl_mask) != 0) {
                        char off0[IR_NAME_MAX], off1[IR_NAME_MAX];
                        char ptr_re0[IR_NAME_MAX], ptr_re1[IR_NAME_MAX];
                        char ptr_im0[IR_NAME_MAX], ptr_im1[IR_NAME_MAX];
                        ir_fresh_tmp(fn, off0); ir_fresh_tmp(fn, off1);
                        ir_fresh_tmp(fn, ptr_re0); ir_fresh_tmp(fn, ptr_re1);
                        ir_fresh_tmp(fn, ptr_im0); ir_fresh_tmp(fn, ptr_im1);

                        ir_emit(fn, IR_CONST, IR_TY_I64, off0, "", "", "", (long)(i0 * sizeof(double)), op->line);
                        ir_emit(fn, IR_CONST, IR_TY_I64, off1, "", "", "", (long)(i1 * sizeof(double)), op->line);

                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_re0, buf_re, off0, "", 0, op->line);
                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_re1, buf_re, off1, "", 0, op->line);
                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_im0, buf_im, off0, "", 0, op->line);
                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_im1, buf_im, off1, "", 0, op->line);

                        char t_old_re0[IR_NAME_MAX], t_old_re1[IR_NAME_MAX];
                        char t_old_im0[IR_NAME_MAX], t_old_im1[IR_NAME_MAX];
                        ir_fresh_tmp(fn, t_old_re0); ir_fresh_tmp(fn, t_old_re1);
                        ir_fresh_tmp(fn, t_old_im0); ir_fresh_tmp(fn, t_old_im1);

                        ir_emit(fn, IR_LOAD, IR_TY_F64, t_old_re0, ptr_re0, "", "", 0, op->line);
                        ir_emit(fn, IR_LOAD, IR_TY_F64, t_old_re1, ptr_re1, "", "", 0, op->line);
                        ir_emit(fn, IR_LOAD, IR_TY_F64, t_old_im0, ptr_im0, "", "", 0, op->line);
                        ir_emit(fn, IR_LOAD, IR_TY_F64, t_old_im1, ptr_im1, "", "", 0, op->line);

                        /* Swap amplitudes when control bit is active */
                        ir_emit(fn, IR_STORE, IR_TY_F64, ptr_re0, t_old_re1, "", "", 0, op->line);
                        ir_emit(fn, IR_STORE, IR_TY_F64, ptr_re1, t_old_re0, "", "", 0, op->line);
                        ir_emit(fn, IR_STORE, IR_TY_F64, ptr_im0, t_old_im1, "", "", 0, op->line);
                        ir_emit(fn, IR_STORE, IR_TY_F64, ptr_im1, t_old_im0, "", "", 0, op->line);
                    }
                }
            }
            gates_lowered++;
            continue;
        }

        /* --- 4. Pauli-Z Gate --- */
        if (op->kind == QASM_OP_Z) {
            int q = resolve_qubit_linear_idx(circ, &op->qubits[0]);
            if (q < 0 || (size_t)q >= num_qubits) {
                if (err_buf && err_buf_size > 0) snprintf(err_buf, err_buf_size, "Invalid or unindexed qubit in Z gate at line %d", op->line);
                zcc_qasm_ir_lower_result_free(out_result);
                return -1;
            }

            size_t stride = (size_t)1 << q;
            size_t period = stride << 1;

            char tmp_zero[IR_NAME_MAX];
            ir_fresh_tmp(fn, tmp_zero);
            union { double d; long l; } u_zero; u_zero.d = 0.0;
            ir_emit(fn, IR_FCONST, IR_TY_F64, tmp_zero, "", "", "", u_zero.l, op->line);

            if (SIMD_ENABLED && stride >= 4) {
                char zero_buf[IR_NAME_MAX], zero_vec[IR_NAME_MAX];
                ir_fresh_tmp(fn, zero_buf); ir_fresh_tmp(fn, zero_vec);
                ir_emit(fn, IR_ALLOCA, IR_TY_PTR, zero_buf, "", "", "", 32, op->line);
                for (int lane = 0; lane < 4; lane++) {
                    char l_off[IR_NAME_MAX], l_ptr[IR_NAME_MAX];
                    ir_fresh_tmp(fn, l_off); ir_fresh_tmp(fn, l_ptr);
                    ir_emit(fn, IR_CONST, IR_TY_I64, l_off, "", "", "", (long)(lane * sizeof(double)), op->line);
                    ir_emit(fn, IR_ADD, IR_TY_PTR, l_ptr, zero_buf, l_off, "", 0, op->line);
                    ir_emit(fn, IR_STORE, IR_TY_F64, l_ptr, tmp_zero, "", "", 0, op->line);
                }
                ir_emit(fn, IR_VLOAD4, IR_TY_V4F64, zero_vec, zero_buf, "", "", 0, op->line);

                for (size_t base = 0; base < num_amplitudes; base += period) {
                    for (size_t j = 0; j < stride; j += 4) {
                        size_t i1 = base + j + stride;
                        char off1[IR_NAME_MAX], ptr_re1[IR_NAME_MAX], ptr_im1[IR_NAME_MAX];
                        char v_old_re1[IR_NAME_MAX], v_old_im1[IR_NAME_MAX];
                        char v_new_re1[IR_NAME_MAX], v_new_im1[IR_NAME_MAX];
                        ir_fresh_tmp(fn, off1); ir_fresh_tmp(fn, ptr_re1); ir_fresh_tmp(fn, ptr_im1);
                        ir_fresh_tmp(fn, v_old_re1); ir_fresh_tmp(fn, v_old_im1);
                        ir_fresh_tmp(fn, v_new_re1); ir_fresh_tmp(fn, v_new_im1);

                        ir_emit(fn, IR_CONST, IR_TY_I64, off1, "", "", "", (long)(i1 * sizeof(double)), op->line);
                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_re1, buf_re, off1, "", 0, op->line);
                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_im1, buf_im, off1, "", 0, op->line);

                        ir_emit(fn, IR_VLOAD4, IR_TY_V4F64, v_old_re1, ptr_re1, "", "", 0, op->line);
                        ir_emit(fn, IR_VLOAD4, IR_TY_V4F64, v_old_im1, ptr_im1, "", "", 0, op->line);

#ifdef ZCC_MUT_INVERT_Z_SIGN
                        ir_emit(fn, IR_VFADD, IR_TY_V4F64, v_new_re1, zero_vec, v_old_re1, "", 0, op->line);
                        ir_emit(fn, IR_VFADD, IR_TY_V4F64, v_new_im1, zero_vec, v_old_im1, "", 0, op->line);
#else
                        ir_emit(fn, IR_VFSUB, IR_TY_V4F64, v_new_re1, zero_vec, v_old_re1, "", 0, op->line);
                        ir_emit(fn, IR_VFSUB, IR_TY_V4F64, v_new_im1, zero_vec, v_old_im1, "", 0, op->line);
#endif
                        ir_emit(fn, IR_VSTORE4, IR_TY_V4F64, ptr_re1, v_new_re1, "", "", 0, op->line);
                        ir_emit(fn, IR_VSTORE4, IR_TY_V4F64, ptr_im1, v_new_im1, "", "", 0, op->line);
                    }
                }
            } else {
                for (size_t base = 0; base < num_amplitudes; base += period) {
                    for (size_t j = 0; j < stride; j++) {
                        size_t i1 = base + j + stride;
                        char off1[IR_NAME_MAX], ptr_re1[IR_NAME_MAX], ptr_im1[IR_NAME_MAX];
                        char t_old_re1[IR_NAME_MAX], t_old_im1[IR_NAME_MAX];
                        char t_new_re1[IR_NAME_MAX], t_new_im1[IR_NAME_MAX];
                        ir_fresh_tmp(fn, off1); ir_fresh_tmp(fn, ptr_re1); ir_fresh_tmp(fn, ptr_im1);
                        ir_fresh_tmp(fn, t_old_re1); ir_fresh_tmp(fn, t_old_im1);
                        ir_fresh_tmp(fn, t_new_re1); ir_fresh_tmp(fn, t_new_im1);

                        ir_emit(fn, IR_CONST, IR_TY_I64, off1, "", "", "", (long)(i1 * sizeof(double)), op->line);
                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_re1, buf_re, off1, "", 0, op->line);
                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_im1, buf_im, off1, "", 0, op->line);

                        ir_emit(fn, IR_LOAD, IR_TY_F64, t_old_re1, ptr_re1, "", "", 0, op->line);
                        ir_emit(fn, IR_LOAD, IR_TY_F64, t_old_im1, ptr_im1, "", "", 0, op->line);

#ifdef ZCC_MUT_INVERT_Z_SIGN
                        ir_emit(fn, IR_FADD, IR_TY_F64, t_new_re1, tmp_zero, t_old_re1, "", 0, op->line);
                        ir_emit(fn, IR_FADD, IR_TY_F64, t_new_im1, tmp_zero, t_old_im1, "", 0, op->line);
#else
                        ir_emit(fn, IR_FSUB, IR_TY_F64, t_new_re1, tmp_zero, t_old_re1, "", 0, op->line);
                        ir_emit(fn, IR_FSUB, IR_TY_F64, t_new_im1, tmp_zero, t_old_im1, "", 0, op->line);
#endif
                        ir_emit(fn, IR_STORE, IR_TY_F64, ptr_re1, t_new_re1, "", "", 0, op->line);
                        ir_emit(fn, IR_STORE, IR_TY_F64, ptr_im1, t_new_im1, "", "", 0, op->line);
                    }
                }
            }
            gates_lowered++;
            continue;
        }

        /* --- 5. Pauli-Y Gate --- */
        if (op->kind == QASM_OP_Y) {
            int q = resolve_qubit_linear_idx(circ, &op->qubits[0]);
            if (q < 0 || (size_t)q >= num_qubits) {
                if (err_buf && err_buf_size > 0) snprintf(err_buf, err_buf_size, "Invalid or unindexed qubit in Y gate at line %d", op->line);
                zcc_qasm_ir_lower_result_free(out_result);
                return -1;
            }

            size_t stride = (size_t)1 << q;
            size_t period = stride << 1;

            char tmp_zero[IR_NAME_MAX];
            ir_fresh_tmp(fn, tmp_zero);
            union { double d; long l; } u_zero; u_zero.d = 0.0;
            ir_emit(fn, IR_FCONST, IR_TY_F64, tmp_zero, "", "", "", u_zero.l, op->line);

            if (SIMD_ENABLED && stride >= 4) {
                char zero_buf[IR_NAME_MAX], zero_vec[IR_NAME_MAX];
                ir_fresh_tmp(fn, zero_buf); ir_fresh_tmp(fn, zero_vec);
                ir_emit(fn, IR_ALLOCA, IR_TY_PTR, zero_buf, "", "", "", 32, op->line);
                for (int lane = 0; lane < 4; lane++) {
                    char l_off[IR_NAME_MAX], l_ptr[IR_NAME_MAX];
                    ir_fresh_tmp(fn, l_off); ir_fresh_tmp(fn, l_ptr);
                    ir_emit(fn, IR_CONST, IR_TY_I64, l_off, "", "", "", (long)(lane * sizeof(double)), op->line);
                    ir_emit(fn, IR_ADD, IR_TY_PTR, l_ptr, zero_buf, l_off, "", 0, op->line);
                    ir_emit(fn, IR_STORE, IR_TY_F64, l_ptr, tmp_zero, "", "", 0, op->line);
                }
                ir_emit(fn, IR_VLOAD4, IR_TY_V4F64, zero_vec, zero_buf, "", "", 0, op->line);

                for (size_t base = 0; base < num_amplitudes; base += period) {
                    for (size_t j = 0; j < stride; j += 4) {
                        size_t i0 = base + j;
                        size_t i1 = i0 + stride;

                        char off0[IR_NAME_MAX], off1[IR_NAME_MAX];
                        char ptr_re0[IR_NAME_MAX], ptr_re1[IR_NAME_MAX];
                        char ptr_im0[IR_NAME_MAX], ptr_im1[IR_NAME_MAX];
                        ir_fresh_tmp(fn, off0); ir_fresh_tmp(fn, off1);
                        ir_fresh_tmp(fn, ptr_re0); ir_fresh_tmp(fn, ptr_re1);
                        ir_fresh_tmp(fn, ptr_im0); ir_fresh_tmp(fn, ptr_im1);

                        ir_emit(fn, IR_CONST, IR_TY_I64, off0, "", "", "", (long)(i0 * sizeof(double)), op->line);
                        ir_emit(fn, IR_CONST, IR_TY_I64, off1, "", "", "", (long)(i1 * sizeof(double)), op->line);

                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_re0, buf_re, off0, "", 0, op->line);
                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_re1, buf_re, off1, "", 0, op->line);
                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_im0, buf_im, off0, "", 0, op->line);
                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_im1, buf_im, off1, "", 0, op->line);

                        char v_old_re0[IR_NAME_MAX], v_old_re1[IR_NAME_MAX];
                        char v_old_im0[IR_NAME_MAX], v_old_im1[IR_NAME_MAX];
                        char v_new_re0[IR_NAME_MAX], v_new_re1[IR_NAME_MAX];
                        char v_new_im0[IR_NAME_MAX], v_new_im1[IR_NAME_MAX];
                        ir_fresh_tmp(fn, v_old_re0); ir_fresh_tmp(fn, v_old_re1);
                        ir_fresh_tmp(fn, v_old_im0); ir_fresh_tmp(fn, v_old_im1);
                        ir_fresh_tmp(fn, v_new_re0); ir_fresh_tmp(fn, v_new_re1);
                        ir_fresh_tmp(fn, v_new_im0); ir_fresh_tmp(fn, v_new_im1);

                        ir_emit(fn, IR_VLOAD4, IR_TY_V4F64, v_old_re0, ptr_re0, "", "", 0, op->line);
                        ir_emit(fn, IR_VLOAD4, IR_TY_V4F64, v_old_re1, ptr_re1, "", "", 0, op->line);
                        ir_emit(fn, IR_VLOAD4, IR_TY_V4F64, v_old_im0, ptr_im0, "", "", 0, op->line);
                        ir_emit(fn, IR_VLOAD4, IR_TY_V4F64, v_old_im1, ptr_im1, "", "", 0, op->line);

                        /* new_re0 = im1; new_im0 = -re1; new_re1 = -im0; new_im1 = re0 */
                        ir_emit(fn, IR_VFADD, IR_TY_V4F64, v_new_re0, zero_vec, v_old_im1, "", 0, op->line);
#ifdef ZCC_MUT_INVERT_Y_SIGN
                        ir_emit(fn, IR_VFADD, IR_TY_V4F64, v_new_im0, zero_vec, v_old_re1, "", 0, op->line);
#else
                        ir_emit(fn, IR_VFSUB, IR_TY_V4F64, v_new_im0, zero_vec, v_old_re1, "", 0, op->line);
#endif
                        ir_emit(fn, IR_VFSUB, IR_TY_V4F64, v_new_re1, zero_vec, v_old_im0, "", 0, op->line);
                        ir_emit(fn, IR_VFADD, IR_TY_V4F64, v_new_im1, zero_vec, v_old_re0, "", 0, op->line);

                        ir_emit(fn, IR_VSTORE4, IR_TY_V4F64, ptr_re0, v_new_re0, "", "", 0, op->line);
                        ir_emit(fn, IR_VSTORE4, IR_TY_V4F64, ptr_im0, v_new_im0, "", "", 0, op->line);
                        ir_emit(fn, IR_VSTORE4, IR_TY_V4F64, ptr_re1, v_new_re1, "", "", 0, op->line);
                        ir_emit(fn, IR_VSTORE4, IR_TY_V4F64, ptr_im1, v_new_im1, "", "", 0, op->line);
                    }
                }
            } else {
                for (size_t base = 0; base < num_amplitudes; base += period) {
                    for (size_t j = 0; j < stride; j++) {
                        size_t i0 = base + j;
                        size_t i1 = i0 + stride;

                        char off0[IR_NAME_MAX], off1[IR_NAME_MAX];
                        char ptr_re0[IR_NAME_MAX], ptr_re1[IR_NAME_MAX];
                        char ptr_im0[IR_NAME_MAX], ptr_im1[IR_NAME_MAX];
                        ir_fresh_tmp(fn, off0); ir_fresh_tmp(fn, off1);
                        ir_fresh_tmp(fn, ptr_re0); ir_fresh_tmp(fn, ptr_re1);
                        ir_fresh_tmp(fn, ptr_im0); ir_fresh_tmp(fn, ptr_im1);

                        ir_emit(fn, IR_CONST, IR_TY_I64, off0, "", "", "", (long)(i0 * sizeof(double)), op->line);
                        ir_emit(fn, IR_CONST, IR_TY_I64, off1, "", "", "", (long)(i1 * sizeof(double)), op->line);

                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_re0, buf_re, off0, "", 0, op->line);
                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_re1, buf_re, off1, "", 0, op->line);
                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_im0, buf_im, off0, "", 0, op->line);
                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_im1, buf_im, off1, "", 0, op->line);

                        char t_old_re0[IR_NAME_MAX], t_old_re1[IR_NAME_MAX];
                        char t_old_im0[IR_NAME_MAX], t_old_im1[IR_NAME_MAX];
                        char t_new_re0[IR_NAME_MAX], t_new_re1[IR_NAME_MAX];
                        char t_new_im0[IR_NAME_MAX], t_new_im1[IR_NAME_MAX];
                        ir_fresh_tmp(fn, t_old_re0); ir_fresh_tmp(fn, t_old_re1);
                        ir_fresh_tmp(fn, t_old_im0); ir_fresh_tmp(fn, t_old_im1);
                        ir_fresh_tmp(fn, t_new_re0); ir_fresh_tmp(fn, t_new_re1);
                        ir_fresh_tmp(fn, t_new_im0); ir_fresh_tmp(fn, t_new_im1);

                        ir_emit(fn, IR_LOAD, IR_TY_F64, t_old_re0, ptr_re0, "", "", 0, op->line);
                        ir_emit(fn, IR_LOAD, IR_TY_F64, t_old_re1, ptr_re1, "", "", 0, op->line);
                        ir_emit(fn, IR_LOAD, IR_TY_F64, t_old_im0, ptr_im0, "", "", 0, op->line);
                        ir_emit(fn, IR_LOAD, IR_TY_F64, t_old_im1, ptr_im1, "", "", 0, op->line);

                        ir_emit(fn, IR_FADD, IR_TY_F64, t_new_re0, tmp_zero, t_old_im1, "", 0, op->line);
#ifdef ZCC_MUT_INVERT_Y_SIGN
                        ir_emit(fn, IR_FADD, IR_TY_F64, t_new_im0, tmp_zero, t_old_re1, "", 0, op->line);
#else
                        ir_emit(fn, IR_FSUB, IR_TY_F64, t_new_im0, tmp_zero, t_old_re1, "", 0, op->line);
#endif
                        ir_emit(fn, IR_FSUB, IR_TY_F64, t_new_im0, tmp_zero, t_old_re1, "", 0, op->line);
                        ir_emit(fn, IR_FSUB, IR_TY_F64, t_new_re1, tmp_zero, t_old_im0, "", 0, op->line);
                        ir_emit(fn, IR_FADD, IR_TY_F64, t_new_im1, tmp_zero, t_old_re0, "", 0, op->line);

                        ir_emit(fn, IR_STORE, IR_TY_F64, ptr_re0, t_new_re0, "", "", 0, op->line);
                        ir_emit(fn, IR_STORE, IR_TY_F64, ptr_im0, t_new_im0, "", "", 0, op->line);
                        ir_emit(fn, IR_STORE, IR_TY_F64, ptr_re1, t_new_re1, "", "", 0, op->line);
                        ir_emit(fn, IR_STORE, IR_TY_F64, ptr_im1, t_new_im1, "", "", 0, op->line);
                    }
                }
            }
            gates_lowered++;
            continue;
        }

        /* --- 6. Phase Gate S / SDG --- */
        if (op->kind == QASM_OP_S || op->kind == QASM_OP_SDG) {
            int q = resolve_qubit_linear_idx(circ, &op->qubits[0]);
            if (q < 0 || (size_t)q >= num_qubits) {
                if (err_buf && err_buf_size > 0) snprintf(err_buf, err_buf_size, "Invalid or unindexed qubit in S/SDG gate at line %d", op->line);
                zcc_qasm_ir_lower_result_free(out_result);
                return -1;
            }

            size_t stride = (size_t)1 << q;
            size_t period = stride << 1;
            int is_sdg = (op->kind == QASM_OP_SDG);

            char tmp_zero[IR_NAME_MAX];
            ir_fresh_tmp(fn, tmp_zero);
            union { double d; long l; } u_zero; u_zero.d = 0.0;
            ir_emit(fn, IR_FCONST, IR_TY_F64, tmp_zero, "", "", "", u_zero.l, op->line);

            if (SIMD_ENABLED && stride >= 4) {
                char zero_buf[IR_NAME_MAX], zero_vec[IR_NAME_MAX];
                ir_fresh_tmp(fn, zero_buf); ir_fresh_tmp(fn, zero_vec);
                ir_emit(fn, IR_ALLOCA, IR_TY_PTR, zero_buf, "", "", "", 32, op->line);
                for (int lane = 0; lane < 4; lane++) {
                    char l_off[IR_NAME_MAX], l_ptr[IR_NAME_MAX];
                    ir_fresh_tmp(fn, l_off); ir_fresh_tmp(fn, l_ptr);
                    ir_emit(fn, IR_CONST, IR_TY_I64, l_off, "", "", "", (long)(lane * sizeof(double)), op->line);
                    ir_emit(fn, IR_ADD, IR_TY_PTR, l_ptr, zero_buf, l_off, "", 0, op->line);
                    ir_emit(fn, IR_STORE, IR_TY_F64, l_ptr, tmp_zero, "", "", 0, op->line);
                }
                ir_emit(fn, IR_VLOAD4, IR_TY_V4F64, zero_vec, zero_buf, "", "", 0, op->line);

                for (size_t base = 0; base < num_amplitudes; base += period) {
                    for (size_t j = 0; j < stride; j += 4) {
                        size_t i1 = base + j + stride;
                        char off1[IR_NAME_MAX], ptr_re1[IR_NAME_MAX], ptr_im1[IR_NAME_MAX];
                        char v_old_re1[IR_NAME_MAX], v_old_im1[IR_NAME_MAX];
                        char v_new_re1[IR_NAME_MAX], v_new_im1[IR_NAME_MAX];
                        ir_fresh_tmp(fn, off1); ir_fresh_tmp(fn, ptr_re1); ir_fresh_tmp(fn, ptr_im1);
                        ir_fresh_tmp(fn, v_old_re1); ir_fresh_tmp(fn, v_old_im1);
                        ir_fresh_tmp(fn, v_new_re1); ir_fresh_tmp(fn, v_new_im1);

                        ir_emit(fn, IR_CONST, IR_TY_I64, off1, "", "", "", (long)(i1 * sizeof(double)), op->line);
                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_re1, buf_re, off1, "", 0, op->line);
                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_im1, buf_im, off1, "", 0, op->line);

                        ir_emit(fn, IR_VLOAD4, IR_TY_V4F64, v_old_re1, ptr_re1, "", "", 0, op->line);
                        ir_emit(fn, IR_VLOAD4, IR_TY_V4F64, v_old_im1, ptr_im1, "", "", 0, op->line);

                        if (!is_sdg) {
                            /* S: new_re1 = -old_im1, new_im1 = old_re1 */
                            ir_emit(fn, IR_VFSUB, IR_TY_V4F64, v_new_re1, zero_vec, v_old_im1, "", 0, op->line);
                            ir_emit(fn, IR_VFADD, IR_TY_V4F64, v_new_im1, zero_vec, v_old_re1, "", 0, op->line);
                        } else {
                            /* SDG: new_re1 = old_im1, new_im1 = -old_re1 */
                            ir_emit(fn, IR_VFADD, IR_TY_V4F64, v_new_re1, zero_vec, v_old_im1, "", 0, op->line);
                            ir_emit(fn, IR_VFSUB, IR_TY_V4F64, v_new_im1, zero_vec, v_old_re1, "", 0, op->line);
                        }

                        ir_emit(fn, IR_VSTORE4, IR_TY_V4F64, ptr_re1, v_new_re1, "", "", 0, op->line);
                        ir_emit(fn, IR_VSTORE4, IR_TY_V4F64, ptr_im1, v_new_im1, "", "", 0, op->line);
                    }
                }
            } else {
                for (size_t base = 0; base < num_amplitudes; base += period) {
                    for (size_t j = 0; j < stride; j++) {
                        size_t i1 = base + j + stride;
                        char off1[IR_NAME_MAX], ptr_re1[IR_NAME_MAX], ptr_im1[IR_NAME_MAX];
                        char t_old_re1[IR_NAME_MAX], t_old_im1[IR_NAME_MAX];
                        char t_new_re1[IR_NAME_MAX], t_new_im1[IR_NAME_MAX];
                        ir_fresh_tmp(fn, off1); ir_fresh_tmp(fn, ptr_re1); ir_fresh_tmp(fn, ptr_im1);
                        ir_fresh_tmp(fn, t_old_re1); ir_fresh_tmp(fn, t_old_im1);
                        ir_fresh_tmp(fn, t_new_re1); ir_fresh_tmp(fn, t_new_im1);

                        ir_emit(fn, IR_CONST, IR_TY_I64, off1, "", "", "", (long)(i1 * sizeof(double)), op->line);
                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_re1, buf_re, off1, "", 0, op->line);
                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_im1, buf_im, off1, "", 0, op->line);

                        ir_emit(fn, IR_LOAD, IR_TY_F64, t_old_re1, ptr_re1, "", "", 0, op->line);
                        ir_emit(fn, IR_LOAD, IR_TY_F64, t_old_im1, ptr_im1, "", "", 0, op->line);

                        if (!is_sdg) {
                            ir_emit(fn, IR_FSUB, IR_TY_F64, t_new_re1, tmp_zero, t_old_im1, "", 0, op->line);
                            ir_emit(fn, IR_FADD, IR_TY_F64, t_new_im1, tmp_zero, t_old_re1, "", 0, op->line);
                        } else {
                            ir_emit(fn, IR_FADD, IR_TY_F64, t_new_re1, tmp_zero, t_old_im1, "", 0, op->line);
                            ir_emit(fn, IR_FSUB, IR_TY_F64, t_new_im1, tmp_zero, t_old_re1, "", 0, op->line);
                        }

                        ir_emit(fn, IR_STORE, IR_TY_F64, ptr_re1, t_new_re1, "", "", 0, op->line);
                        ir_emit(fn, IR_STORE, IR_TY_F64, ptr_im1, t_new_im1, "", "", 0, op->line);
                    }
                }
            }
            gates_lowered++;
            continue;
        }

        /* --- 7. T / TDG Gate --- */
        if (op->kind == QASM_OP_T || op->kind == QASM_OP_TDG) {
            int q = resolve_qubit_linear_idx(circ, &op->qubits[0]);
            if (q < 0 || (size_t)q >= num_qubits) {
                if (err_buf && err_buf_size > 0) snprintf(err_buf, err_buf_size, "Invalid or unindexed qubit in T/TDG gate at line %d", op->line);
                zcc_qasm_ir_lower_result_free(out_result);
                return -1;
            }

            size_t stride = (size_t)1 << q;
            size_t period = stride << 1;
            int is_tdg = (op->kind == QASM_OP_TDG);

            char tmp_inv_sqrt2[IR_NAME_MAX];
            ir_fresh_tmp(fn, tmp_inv_sqrt2);
            union { double d; long l; } u_inv; u_inv.d = M_SQRT1_2;
            ir_emit(fn, IR_FCONST, IR_TY_F64, tmp_inv_sqrt2, "", "", "", u_inv.l, op->line);

            if (SIMD_ENABLED && stride >= 4) {
                char c_inv_buf[IR_NAME_MAX], c_inv_vec[IR_NAME_MAX];
                ir_fresh_tmp(fn, c_inv_buf); ir_fresh_tmp(fn, c_inv_vec);
                ir_emit(fn, IR_ALLOCA, IR_TY_PTR, c_inv_buf, "", "", "", 32, op->line);
                for (int lane = 0; lane < 4; lane++) {
                    char l_off[IR_NAME_MAX], l_ptr[IR_NAME_MAX];
                    ir_fresh_tmp(fn, l_off); ir_fresh_tmp(fn, l_ptr);
                    ir_emit(fn, IR_CONST, IR_TY_I64, l_off, "", "", "", (long)(lane * sizeof(double)), op->line);
                    ir_emit(fn, IR_ADD, IR_TY_PTR, l_ptr, c_inv_buf, l_off, "", 0, op->line);
                    ir_emit(fn, IR_STORE, IR_TY_F64, l_ptr, tmp_inv_sqrt2, "", "", 0, op->line);
                }
                ir_emit(fn, IR_VLOAD4, IR_TY_V4F64, c_inv_vec, c_inv_buf, "", "", 0, op->line);

                for (size_t base = 0; base < num_amplitudes; base += period) {
                    for (size_t j = 0; j < stride; j += 4) {
                        size_t i1 = base + j + stride;
                        char off1[IR_NAME_MAX], ptr_re1[IR_NAME_MAX], ptr_im1[IR_NAME_MAX];
                        char v_old_re1[IR_NAME_MAX], v_old_im1[IR_NAME_MAX];
                        char v_sum[IR_NAME_MAX], v_diff[IR_NAME_MAX];
                        char v_new_re1[IR_NAME_MAX], v_new_im1[IR_NAME_MAX];
                        ir_fresh_tmp(fn, off1); ir_fresh_tmp(fn, ptr_re1); ir_fresh_tmp(fn, ptr_im1);
                        ir_fresh_tmp(fn, v_old_re1); ir_fresh_tmp(fn, v_old_im1);
                        ir_fresh_tmp(fn, v_sum); ir_fresh_tmp(fn, v_diff);
                        ir_fresh_tmp(fn, v_new_re1); ir_fresh_tmp(fn, v_new_im1);

                        ir_emit(fn, IR_CONST, IR_TY_I64, off1, "", "", "", (long)(i1 * sizeof(double)), op->line);
                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_re1, buf_re, off1, "", 0, op->line);
                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_im1, buf_im, off1, "", 0, op->line);

                        ir_emit(fn, IR_VLOAD4, IR_TY_V4F64, v_old_re1, ptr_re1, "", "", 0, op->line);
                        ir_emit(fn, IR_VLOAD4, IR_TY_V4F64, v_old_im1, ptr_im1, "", "", 0, op->line);

                        if (!is_tdg) {
                            /* T: re1' = (re1 - im1)*inv; im1' = (re1 + im1)*inv */
                            ir_emit(fn, IR_VFSUB, IR_TY_V4F64, v_diff, v_old_re1, v_old_im1, "", 0, op->line);
#ifdef ZCC_MUT_INVERT_T_SIGN
                            ir_emit(fn, IR_VFSUB, IR_TY_V4F64, v_sum, v_old_im1, v_old_re1, "", 0, op->line);
#else
                            ir_emit(fn, IR_VFADD, IR_TY_V4F64, v_sum, v_old_re1, v_old_im1, "", 0, op->line);
#endif
                            ir_emit(fn, IR_VFMUL, IR_TY_V4F64, v_new_re1, v_diff, c_inv_vec, "", 0, op->line);
                            ir_emit(fn, IR_VFMUL, IR_TY_V4F64, v_new_im1, v_sum, c_inv_vec, "", 0, op->line);
                        } else {
                            /* TDG: re1' = (re1 + im1)*inv; im1' = (im1 - re1)*inv */
                            ir_emit(fn, IR_VFADD, IR_TY_V4F64, v_sum, v_old_re1, v_old_im1, "", 0, op->line);
                            ir_emit(fn, IR_VFSUB, IR_TY_V4F64, v_diff, v_old_im1, v_old_re1, "", 0, op->line);
                            ir_emit(fn, IR_VFMUL, IR_TY_V4F64, v_new_re1, v_sum, c_inv_vec, "", 0, op->line);
                            ir_emit(fn, IR_VFMUL, IR_TY_V4F64, v_new_im1, v_diff, c_inv_vec, "", 0, op->line);
                        }

                        ir_emit(fn, IR_VSTORE4, IR_TY_V4F64, ptr_re1, v_new_re1, "", "", 0, op->line);
                        ir_emit(fn, IR_VSTORE4, IR_TY_V4F64, ptr_im1, v_new_im1, "", "", 0, op->line);
                    }
                }
            } else {
                for (size_t base = 0; base < num_amplitudes; base += period) {
                    for (size_t j = 0; j < stride; j++) {
                        size_t i1 = base + j + stride;
                        char off1[IR_NAME_MAX], ptr_re1[IR_NAME_MAX], ptr_im1[IR_NAME_MAX];
                        char t_old_re1[IR_NAME_MAX], t_old_im1[IR_NAME_MAX];
                        char t_sum[IR_NAME_MAX], t_diff[IR_NAME_MAX];
                        char t_new_re1[IR_NAME_MAX], t_new_im1[IR_NAME_MAX];
                        ir_fresh_tmp(fn, off1); ir_fresh_tmp(fn, ptr_re1); ir_fresh_tmp(fn, ptr_im1);
                        ir_fresh_tmp(fn, t_old_re1); ir_fresh_tmp(fn, t_old_im1);
                        ir_fresh_tmp(fn, t_sum); ir_fresh_tmp(fn, t_diff);
                        ir_fresh_tmp(fn, t_new_re1); ir_fresh_tmp(fn, t_new_im1);

                        ir_emit(fn, IR_CONST, IR_TY_I64, off1, "", "", "", (long)(i1 * sizeof(double)), op->line);
                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_re1, buf_re, off1, "", 0, op->line);
                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_im1, buf_im, off1, "", 0, op->line);

                        ir_emit(fn, IR_LOAD, IR_TY_F64, t_old_re1, ptr_re1, "", "", 0, op->line);
                        ir_emit(fn, IR_LOAD, IR_TY_F64, t_old_im1, ptr_im1, "", "", 0, op->line);

                        if (!is_tdg) {
                            ir_emit(fn, IR_FSUB, IR_TY_F64, t_diff, t_old_re1, t_old_im1, "", 0, op->line);
#ifdef ZCC_MUT_INVERT_T_SIGN
                            ir_emit(fn, IR_FSUB, IR_TY_F64, t_sum, t_old_im1, t_old_re1, "", 0, op->line);
#else
                            ir_emit(fn, IR_FADD, IR_TY_F64, t_sum, t_old_re1, t_old_im1, "", 0, op->line);
#endif
                            ir_emit(fn, IR_FADD, IR_TY_F64, t_sum, t_old_re1, t_old_im1, "", 0, op->line);
                            ir_emit(fn, IR_FMUL, IR_TY_F64, t_new_re1, t_diff, tmp_inv_sqrt2, "", 0, op->line);
                            ir_emit(fn, IR_FMUL, IR_TY_F64, t_new_im1, t_sum, tmp_inv_sqrt2, "", 0, op->line);
                        } else {
                            ir_emit(fn, IR_FADD, IR_TY_F64, t_sum, t_old_re1, t_old_im1, "", 0, op->line);
                            ir_emit(fn, IR_FSUB, IR_TY_F64, t_diff, t_old_im1, t_old_re1, "", 0, op->line);
                            ir_emit(fn, IR_FMUL, IR_TY_F64, t_new_re1, t_sum, tmp_inv_sqrt2, "", 0, op->line);
                            ir_emit(fn, IR_FMUL, IR_TY_F64, t_new_im1, t_diff, tmp_inv_sqrt2, "", 0, op->line);
                        }

                        ir_emit(fn, IR_STORE, IR_TY_F64, ptr_re1, t_new_re1, "", "", 0, op->line);
                        ir_emit(fn, IR_STORE, IR_TY_F64, ptr_im1, t_new_im1, "", "", 0, op->line);
                    }
                }
            }
            gates_lowered++;
            continue;
        }

        /* --- 8. Parameterized RZ Gate --- */
        if (op->kind == QASM_OP_RZ) {
            int q = resolve_qubit_linear_idx(circ, &op->qubits[0]);
            if (q < 0 || (size_t)q >= num_qubits) {
                if (err_buf && err_buf_size > 0) snprintf(err_buf, err_buf_size, "Invalid or unindexed qubit in RZ gate at line %d", op->line);
                zcc_qasm_ir_lower_result_free(out_result);
                return -1;
            }

            int ok = 0;
            double theta = 0.0;
            if (op->num_params > 0) {
                theta = zcc_qasm_expr_eval_const(op->params[0], &ok);
            }
            if (!ok) {
                if (err_buf && err_buf_size > 0) snprintf(err_buf, err_buf_size, "Could not evaluate constant parameter theta for RZ gate at line %d", op->line);
                zcc_qasm_ir_lower_result_free(out_result);
                return -1;
            }

            double half_theta = theta * 0.5;
            double c_val = cos(half_theta);
            double s_val = sin(half_theta);

            char tmp_c[IR_NAME_MAX], tmp_s[IR_NAME_MAX];
            ir_fresh_tmp(fn, tmp_c); ir_fresh_tmp(fn, tmp_s);
            union { double d; long l; } uc, us;
            uc.d = c_val; us.d = s_val;
            ir_emit(fn, IR_FCONST, IR_TY_F64, tmp_c, "", "", "", uc.l, op->line);
            ir_emit(fn, IR_FCONST, IR_TY_F64, tmp_s, "", "", "", us.l, op->line);

            size_t stride = (size_t)1 << q;
            size_t period = stride << 1;

            if (SIMD_ENABLED && stride >= 4) {
                char c_buf[IR_NAME_MAX], s_buf[IR_NAME_MAX];
                char c_vec[IR_NAME_MAX], s_vec[IR_NAME_MAX];
                ir_fresh_tmp(fn, c_buf); ir_fresh_tmp(fn, s_buf);
                ir_fresh_tmp(fn, c_vec); ir_fresh_tmp(fn, s_vec);
                ir_emit(fn, IR_ALLOCA, IR_TY_PTR, c_buf, "", "", "", 32, op->line);
                ir_emit(fn, IR_ALLOCA, IR_TY_PTR, s_buf, "", "", "", 32, op->line);

                for (int lane = 0; lane < 4; lane++) {
                    char l_off[IR_NAME_MAX], l_cptr[IR_NAME_MAX], l_sptr[IR_NAME_MAX];
                    ir_fresh_tmp(fn, l_off); ir_fresh_tmp(fn, l_cptr); ir_fresh_tmp(fn, l_sptr);
                    ir_emit(fn, IR_CONST, IR_TY_I64, l_off, "", "", "", (long)(lane * sizeof(double)), op->line);
                    ir_emit(fn, IR_ADD, IR_TY_PTR, l_cptr, c_buf, l_off, "", 0, op->line);
                    ir_emit(fn, IR_ADD, IR_TY_PTR, l_sptr, s_buf, l_off, "", 0, op->line);
                    ir_emit(fn, IR_STORE, IR_TY_F64, l_cptr, tmp_c, "", "", 0, op->line);
                    ir_emit(fn, IR_STORE, IR_TY_F64, l_sptr, tmp_s, "", "", 0, op->line);
                }
                ir_emit(fn, IR_VLOAD4, IR_TY_V4F64, c_vec, c_buf, "", "", 0, op->line);
                ir_emit(fn, IR_VLOAD4, IR_TY_V4F64, s_vec, s_buf, "", "", 0, op->line);

                for (size_t base = 0; base < num_amplitudes; base += period) {
                    for (size_t j = 0; j < stride; j += 4) {
                        size_t i0 = base + j;
                        size_t i1 = i0 + stride;

                        char off0[IR_NAME_MAX], off1[IR_NAME_MAX];
                        char ptr_re0[IR_NAME_MAX], ptr_re1[IR_NAME_MAX];
                        char ptr_im0[IR_NAME_MAX], ptr_im1[IR_NAME_MAX];
                        ir_fresh_tmp(fn, off0); ir_fresh_tmp(fn, off1);
                        ir_fresh_tmp(fn, ptr_re0); ir_fresh_tmp(fn, ptr_re1);
                        ir_fresh_tmp(fn, ptr_im0); ir_fresh_tmp(fn, ptr_im1);

                        ir_emit(fn, IR_CONST, IR_TY_I64, off0, "", "", "", (long)(i0 * sizeof(double)), op->line);
                        ir_emit(fn, IR_CONST, IR_TY_I64, off1, "", "", "", (long)(i1 * sizeof(double)), op->line);

                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_re0, buf_re, off0, "", 0, op->line);
                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_re1, buf_re, off1, "", 0, op->line);
                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_im0, buf_im, off0, "", 0, op->line);
                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_im1, buf_im, off1, "", 0, op->line);

                        char v_old_re0[IR_NAME_MAX], v_old_re1[IR_NAME_MAX];
                        char v_old_im0[IR_NAME_MAX], v_old_im1[IR_NAME_MAX];
                        ir_fresh_tmp(fn, v_old_re0); ir_fresh_tmp(fn, v_old_re1);
                        ir_fresh_tmp(fn, v_old_im0); ir_fresh_tmp(fn, v_old_im1);

                        ir_emit(fn, IR_VLOAD4, IR_TY_V4F64, v_old_re0, ptr_re0, "", "", 0, op->line);
                        ir_emit(fn, IR_VLOAD4, IR_TY_V4F64, v_old_re1, ptr_re1, "", "", 0, op->line);
                        ir_emit(fn, IR_VLOAD4, IR_TY_V4F64, v_old_im0, ptr_im0, "", "", 0, op->line);
                        ir_emit(fn, IR_VLOAD4, IR_TY_V4F64, v_old_im1, ptr_im1, "", "", 0, op->line);

                        /* i0 subspace: (c - i s)(re0 + i im0) = (c*re0 + s*im0) + i(c*im0 - s*re0) */
                        char v_c_re0[IR_NAME_MAX], v_s_im0[IR_NAME_MAX], v_new_re0[IR_NAME_MAX];
                        char v_c_im0[IR_NAME_MAX], v_s_re0[IR_NAME_MAX], v_new_im0[IR_NAME_MAX];
                        ir_fresh_tmp(fn, v_c_re0); ir_fresh_tmp(fn, v_s_im0); ir_fresh_tmp(fn, v_new_re0);
                        ir_fresh_tmp(fn, v_c_im0); ir_fresh_tmp(fn, v_s_re0); ir_fresh_tmp(fn, v_new_im0);

                        ir_emit(fn, IR_VFMUL, IR_TY_V4F64, v_c_re0, v_old_re0, c_vec, "", 0, op->line);
                        ir_emit(fn, IR_VFMUL, IR_TY_V4F64, v_s_im0, v_old_im0, s_vec, "", 0, op->line);
                        ir_emit(fn, IR_VFADD, IR_TY_V4F64, v_new_re0, v_c_re0, v_s_im0, "", 0, op->line);

                        ir_emit(fn, IR_VFMUL, IR_TY_V4F64, v_c_im0, v_old_im0, c_vec, "", 0, op->line);
                        ir_emit(fn, IR_VFMUL, IR_TY_V4F64, v_s_re0, v_old_re0, s_vec, "", 0, op->line);
                        ir_emit(fn, IR_VFSUB, IR_TY_V4F64, v_new_im0, v_c_im0, v_s_re0, "", 0, op->line);

                        /* i1 subspace: (c + i s)(re1 + i im1) = (c*re1 - s*im1) + i(c*im1 + s*re1) */
                        char v_c_re1[IR_NAME_MAX], v_s_im1[IR_NAME_MAX], v_new_re1[IR_NAME_MAX];
                        char v_c_im1[IR_NAME_MAX], v_s_re1[IR_NAME_MAX], v_new_im1[IR_NAME_MAX];
                        ir_fresh_tmp(fn, v_c_re1); ir_fresh_tmp(fn, v_s_im1); ir_fresh_tmp(fn, v_new_re1);
                        ir_fresh_tmp(fn, v_c_im1); ir_fresh_tmp(fn, v_s_re1); ir_fresh_tmp(fn, v_new_im1);

                        ir_emit(fn, IR_VFMUL, IR_TY_V4F64, v_c_re1, v_old_re1, c_vec, "", 0, op->line);
                        ir_emit(fn, IR_VFMUL, IR_TY_V4F64, v_s_im1, v_old_im1, s_vec, "", 0, op->line);
                        ir_emit(fn, IR_VFSUB, IR_TY_V4F64, v_new_re1, v_c_re1, v_s_im1, "", 0, op->line);

                        ir_emit(fn, IR_VFMUL, IR_TY_V4F64, v_c_im1, v_old_im1, c_vec, "", 0, op->line);
                        ir_emit(fn, IR_VFMUL, IR_TY_V4F64, v_s_re1, v_old_re1, s_vec, "", 0, op->line);
                        ir_emit(fn, IR_VFADD, IR_TY_V4F64, v_new_im1, v_c_im1, v_s_re1, "", 0, op->line);

                        ir_emit(fn, IR_VSTORE4, IR_TY_V4F64, ptr_re0, v_new_re0, "", "", 0, op->line);
                        ir_emit(fn, IR_VSTORE4, IR_TY_V4F64, ptr_im0, v_new_im0, "", "", 0, op->line);
                        ir_emit(fn, IR_VSTORE4, IR_TY_V4F64, ptr_re1, v_new_re1, "", "", 0, op->line);
                        ir_emit(fn, IR_VSTORE4, IR_TY_V4F64, ptr_im1, v_new_im1, "", "", 0, op->line);
                    }
                }
            } else {
                for (size_t base = 0; base < num_amplitudes; base += period) {
                    for (size_t j = 0; j < stride; j++) {
                        size_t i0 = base + j;
                        size_t i1 = i0 + stride;

                        char off0[IR_NAME_MAX], off1[IR_NAME_MAX];
                        char ptr_re0[IR_NAME_MAX], ptr_re1[IR_NAME_MAX];
                        char ptr_im0[IR_NAME_MAX], ptr_im1[IR_NAME_MAX];
                        ir_fresh_tmp(fn, off0); ir_fresh_tmp(fn, off1);
                        ir_fresh_tmp(fn, ptr_re0); ir_fresh_tmp(fn, ptr_re1);
                        ir_fresh_tmp(fn, ptr_im0); ir_fresh_tmp(fn, ptr_im1);

                        ir_emit(fn, IR_CONST, IR_TY_I64, off0, "", "", "", (long)(i0 * sizeof(double)), op->line);
                        ir_emit(fn, IR_CONST, IR_TY_I64, off1, "", "", "", (long)(i1 * sizeof(double)), op->line);

                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_re0, buf_re, off0, "", 0, op->line);
                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_re1, buf_re, off1, "", 0, op->line);
                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_im0, buf_im, off0, "", 0, op->line);
                        ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_im1, buf_im, off1, "", 0, op->line);

                        char t_old_re0[IR_NAME_MAX], t_old_re1[IR_NAME_MAX];
                        char t_old_im0[IR_NAME_MAX], t_old_im1[IR_NAME_MAX];
                        ir_fresh_tmp(fn, t_old_re0); ir_fresh_tmp(fn, t_old_re1);
                        ir_fresh_tmp(fn, t_old_im0); ir_fresh_tmp(fn, t_old_im1);

                        ir_emit(fn, IR_LOAD, IR_TY_F64, t_old_re0, ptr_re0, "", "", 0, op->line);
                        ir_emit(fn, IR_LOAD, IR_TY_F64, t_old_re1, ptr_re1, "", "", 0, op->line);
                        ir_emit(fn, IR_LOAD, IR_TY_F64, t_old_im0, ptr_im0, "", "", 0, op->line);
                        ir_emit(fn, IR_LOAD, IR_TY_F64, t_old_im1, ptr_im1, "", "", 0, op->line);

                        /* i0 subspace: (c - i s)(re0 + i im0) */
                        char t_c_re0[IR_NAME_MAX], t_s_im0[IR_NAME_MAX], t_new_re0[IR_NAME_MAX];
                        char t_c_im0[IR_NAME_MAX], t_s_re0[IR_NAME_MAX], t_new_im0[IR_NAME_MAX];
                        ir_fresh_tmp(fn, t_c_re0); ir_fresh_tmp(fn, t_s_im0); ir_fresh_tmp(fn, t_new_re0);
                        ir_fresh_tmp(fn, t_c_im0); ir_fresh_tmp(fn, t_s_re0); ir_fresh_tmp(fn, t_new_im0);

                        ir_emit(fn, IR_FMUL, IR_TY_F64, t_c_re0, t_old_re0, tmp_c, "", 0, op->line);
                        ir_emit(fn, IR_FMUL, IR_TY_F64, t_s_im0, t_old_im0, tmp_s, "", 0, op->line);
                        ir_emit(fn, IR_FADD, IR_TY_F64, t_new_re0, t_c_re0, t_s_im0, "", 0, op->line);

                        ir_emit(fn, IR_FMUL, IR_TY_F64, t_c_im0, t_old_im0, tmp_c, "", 0, op->line);
                        ir_emit(fn, IR_FMUL, IR_TY_F64, t_s_re0, t_old_re0, tmp_s, "", 0, op->line);
                        ir_emit(fn, IR_FSUB, IR_TY_F64, t_new_im0, t_c_im0, t_s_re0, "", 0, op->line);

                        /* i1 subspace: (c + i s)(re1 + i im1) */
                        char t_c_re1[IR_NAME_MAX], t_s_im1[IR_NAME_MAX], t_new_re1[IR_NAME_MAX];
                        char t_c_im1[IR_NAME_MAX], t_s_re1[IR_NAME_MAX], t_new_im1[IR_NAME_MAX];
                        ir_fresh_tmp(fn, t_c_re1); ir_fresh_tmp(fn, t_s_im1); ir_fresh_tmp(fn, t_new_re1);
                        ir_fresh_tmp(fn, t_c_im1); ir_fresh_tmp(fn, t_s_re1); ir_fresh_tmp(fn, t_new_im1);

                        ir_emit(fn, IR_FMUL, IR_TY_F64, t_c_re1, t_old_re1, tmp_c, "", 0, op->line);
                        ir_emit(fn, IR_FMUL, IR_TY_F64, t_s_im1, t_old_im1, tmp_s, "", 0, op->line);
                        ir_emit(fn, IR_FSUB, IR_TY_F64, t_new_re1, t_c_re1, t_s_im1, "", 0, op->line);

                        ir_emit(fn, IR_FMUL, IR_TY_F64, t_c_im1, t_old_im1, tmp_c, "", 0, op->line);
                        ir_emit(fn, IR_FMUL, IR_TY_F64, t_s_re1, t_old_re1, tmp_s, "", 0, op->line);
                        ir_emit(fn, IR_FADD, IR_TY_F64, t_new_im1, t_c_im1, t_s_re1, "", 0, op->line);

                        ir_emit(fn, IR_STORE, IR_TY_F64, ptr_re0, t_new_re0, "", "", 0, op->line);
                        ir_emit(fn, IR_STORE, IR_TY_F64, ptr_im0, t_new_im0, "", "", 0, op->line);
                        ir_emit(fn, IR_STORE, IR_TY_F64, ptr_re1, t_new_re1, "", "", 0, op->line);
                        ir_emit(fn, IR_STORE, IR_TY_F64, ptr_im1, t_new_im1, "", "", 0, op->line);
                    }
                }
            }
            gates_lowered++;
            continue;
        }

        /* --- 9. Controlled-Z Gate (CZ) --- */
        if (op->kind == QASM_OP_CZ) {
            int qc = resolve_qubit_linear_idx(circ, &op->qubits[0]);
            int qt = resolve_qubit_linear_idx(circ, &op->qubits[1]);
            if (qc < 0 || qt < 0 || (size_t)qc >= num_qubits || (size_t)qt >= num_qubits || qc == qt) {
                if (err_buf && err_buf_size > 0) snprintf(err_buf, err_buf_size, "Invalid or identical qubits in CZ gate at line %d", op->line);
                zcc_qasm_ir_lower_result_free(out_result);
                return -1;
            }

            size_t ctrl_mask = ((size_t)1 << qc) | ((size_t)1 << qt);

            char tmp_zero[IR_NAME_MAX];
            ir_fresh_tmp(fn, tmp_zero);
            union { double d; long l; } u_zero; u_zero.d = 0.0;
            ir_emit(fn, IR_FCONST, IR_TY_F64, tmp_zero, "", "", "", u_zero.l, op->line);

            for (size_t i = 0; i < num_amplitudes; i++) {
                if ((i & ctrl_mask) == ctrl_mask) {
                    char off[IR_NAME_MAX], ptr_re[IR_NAME_MAX], ptr_im[IR_NAME_MAX];
                    char t_old_re[IR_NAME_MAX], t_old_im[IR_NAME_MAX];
                    char t_new_re[IR_NAME_MAX], t_new_im[IR_NAME_MAX];
                    ir_fresh_tmp(fn, off); ir_fresh_tmp(fn, ptr_re); ir_fresh_tmp(fn, ptr_im);
                    ir_fresh_tmp(fn, t_old_re); ir_fresh_tmp(fn, t_old_im);
                    ir_fresh_tmp(fn, t_new_re); ir_fresh_tmp(fn, t_new_im);

                    ir_emit(fn, IR_CONST, IR_TY_I64, off, "", "", "", (long)(i * sizeof(double)), op->line);
                    ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_re, buf_re, off, "", 0, op->line);
                    ir_emit(fn, IR_ADD, IR_TY_PTR, ptr_im, buf_im, off, "", 0, op->line);

                    ir_emit(fn, IR_LOAD, IR_TY_F64, t_old_re, ptr_re, "", "", 0, op->line);
                    ir_emit(fn, IR_LOAD, IR_TY_F64, t_old_im, ptr_im, "", "", 0, op->line);

                    ir_emit(fn, IR_FSUB, IR_TY_F64, t_new_re, tmp_zero, t_old_re, "", 0, op->line);
                    ir_emit(fn, IR_FSUB, IR_TY_F64, t_new_im, tmp_zero, t_old_im, "", 0, op->line);

                    ir_emit(fn, IR_STORE, IR_TY_F64, ptr_re, t_new_re, "", "", 0, op->line);
                    ir_emit(fn, IR_STORE, IR_TY_F64, ptr_im, t_new_im, "", "", 0, op->line);
                }
            }
            gates_lowered++;
            continue;
        }

        /* FAIL-CLOSED POLICY: Any unsupported opcode is rejected */
        if (err_buf && err_buf_size > 0) {
            snprintf(err_buf, err_buf_size, "Unsupported QASM opcode %d in minimal slice at line %d", op->kind, op->line);
        }
        zcc_qasm_ir_lower_result_free(out_result);
        return -1;
    }

    /* 5. Copy internal statevector to caller parameters %stack_-8 and %stack_-16 */
    if (SIMD_ENABLED && num_amplitudes >= 4) {
        for (size_t i = 0; i < num_amplitudes; i += 4) {
            char off[IR_NAME_MAX], src_re[IR_NAME_MAX], src_im[IR_NAME_MAX];
            char dst_re[IR_NAME_MAX], dst_im[IR_NAME_MAX];
            char val_re[IR_NAME_MAX], val_im[IR_NAME_MAX];

            ir_fresh_tmp(fn, off);
            ir_fresh_tmp(fn, src_re); ir_fresh_tmp(fn, src_im);
            ir_fresh_tmp(fn, dst_re); ir_fresh_tmp(fn, dst_im);
            ir_fresh_tmp(fn, val_re); ir_fresh_tmp(fn, val_im);

            ir_emit(fn, IR_CONST, IR_TY_I64, off, "", "", "", (long)(i * sizeof(double)), 9000);

            ir_emit(fn, IR_ADD, IR_TY_PTR, src_re, buf_re, off, "", 0, 9000);
            ir_emit(fn, IR_ADD, IR_TY_PTR, src_im, buf_im, off, "", 0, 9000);

            ir_emit(fn, IR_VLOAD4, IR_TY_V4F64, val_re, src_re, "", "", 0, 9000);
            ir_emit(fn, IR_VLOAD4, IR_TY_V4F64, val_im, src_im, "", "", 0, 9000);

            ir_emit(fn, IR_ADD, IR_TY_PTR, dst_re, "%stack_-8", off, "", 0, 9000);
            ir_emit(fn, IR_ADD, IR_TY_PTR, dst_im, "%stack_-16", off, "", 0, 9000);

            ir_emit(fn, IR_VSTORE4, IR_TY_V4F64, dst_re, val_re, "", "", 0, 9000);
            ir_emit(fn, IR_VSTORE4, IR_TY_V4F64, dst_im, val_im, "", "", 0, 9000);
        }
    } else {
        for (size_t i = 0; i < num_amplitudes; i++) {
            char off[IR_NAME_MAX], src_re[IR_NAME_MAX], src_im[IR_NAME_MAX];
            char dst_re[IR_NAME_MAX], dst_im[IR_NAME_MAX];
            char val_re[IR_NAME_MAX], val_im[IR_NAME_MAX];

            ir_fresh_tmp(fn, off);
            ir_fresh_tmp(fn, src_re); ir_fresh_tmp(fn, src_im);
            ir_fresh_tmp(fn, dst_re); ir_fresh_tmp(fn, dst_im);
            ir_fresh_tmp(fn, val_re); ir_fresh_tmp(fn, val_im);

            ir_emit(fn, IR_CONST, IR_TY_I64, off, "", "", "", (long)(i * sizeof(double)), 9000);

            ir_emit(fn, IR_ADD, IR_TY_PTR, src_re, buf_re, off, "", 0, 9000);
            ir_emit(fn, IR_ADD, IR_TY_PTR, src_im, buf_im, off, "", 0, 9000);

            ir_emit(fn, IR_LOAD, IR_TY_F64, val_re, src_re, "", "", 0, 9000);
            ir_emit(fn, IR_LOAD, IR_TY_F64, val_im, src_im, "", "", 0, 9000);

            ir_emit(fn, IR_ADD, IR_TY_PTR, dst_re, "%stack_-8", off, "", 0, 9000);
            ir_emit(fn, IR_ADD, IR_TY_PTR, dst_im, "%stack_-16", off, "", 0, 9000);

            ir_emit(fn, IR_STORE, IR_TY_F64, dst_re, val_re, "", "", 0, 9000);
            ir_emit(fn, IR_STORE, IR_TY_F64, dst_im, val_im, "", "", 0, 9000);
        }
    }

    /* Terminate function */
    ir_emit(fn, IR_RET, IR_TY_VOID, "", "", "", "", 0, 9999);

    out_result->gates_lowered = gates_lowered;
    out_result->ir_instructions_emitted = (size_t)fn->node_count;

    return 0;
}

void zcc_qasm_ir_lower_result_free(ZCCQasmIRLowerResult *res) {
    if (!res) return;
    if (res->ir_mod) {
        ir_module_free(res->ir_mod);
        res->ir_mod = NULL;
    }
    res->exec_func = NULL;
    res->num_qubits = 0;
    res->num_amplitudes = 0;
}

/* Secondary validation interpreter over IR nodes (Strictly fail-closed) */
int zcc_qasm_ir_exec_statevector(const ZCCQasmIRLowerResult *lowered,
                                 ZCCComplex *out_amplitudes,
                                 size_t max_amplitudes,
                                 char *err_buf,
                                 size_t err_buf_size) {
    if (!lowered || !lowered->exec_func || !out_amplitudes) {
        if (err_buf && err_buf_size > 0) {
            snprintf(err_buf, err_buf_size, "Invalid lowered IR statevector execution context");
        }
        return -1;
    }

    if (lowered->num_amplitudes > max_amplitudes) {
        if (err_buf && err_buf_size > 0) {
            snprintf(err_buf, err_buf_size, "Output buffer size %zu smaller than required %zu", max_amplitudes, lowered->num_amplitudes);
        }
        return -1;
    }

    /* Memory simulated for stack buffers */
    #define SIM_MEM_SIZE 65536
    char sim_mem[SIM_MEM_SIZE];
    memset(sim_mem, 0, sizeof(sim_mem));
    uintptr_t mem_base = (uintptr_t)sim_mem;

    double *caller_re = (double *)calloc(lowered->num_amplitudes, sizeof(double));
    double *caller_im = (double *)calloc(lowered->num_amplitudes, sizeof(double));

    typedef struct {
        char name[IR_NAME_MAX];
        uint64_t val;
        double v[8];
    } IRValEntry;

    #define MAX_IR_VALS 32768
    IRValEntry *vals = (IRValEntry *)calloc(MAX_IR_VALS, sizeof(IRValEntry));
    if (!vals) {
        free(caller_re); free(caller_im);
        if (err_buf && err_buf_size > 0) snprintf(err_buf, err_buf_size, "Out of memory allocating interpreter temps");
        return -1;
    }
    size_t n_vals = 0;

    #define CLEANUP_AND_FAIL(_msg) do { \
        if (err_buf && err_buf_size > 0) snprintf(err_buf, err_buf_size, "%s", (_msg)); \
        free(caller_re); free(caller_im); free(vals); return -1; \
    } while(0)

    #define SET_U64(_vname, _u) do { \
        int found = 0; \
        for (size_t _k = 0; _k < n_vals; _k++) { \
            if (strcmp(vals[_k].name, (_vname)) == 0) { \
                vals[_k].val = (_u); \
                found = 1; \
                break; \
            } \
        } \
        if (!found) { \
            if (n_vals >= MAX_IR_VALS) { \
                CLEANUP_AND_FAIL("Interpreter temp table overflow"); \
            } \
            strncpy(vals[n_vals].name, (_vname), IR_NAME_MAX - 1); \
            vals[n_vals].name[IR_NAME_MAX - 1] = '\0'; \
            vals[n_vals].val = (_u); \
            memset(vals[n_vals].v, 0, sizeof(vals[n_vals].v)); \
            n_vals++; \
        } \
    } while(0)

    #define SET_VEC(_vname, _vptr, _lanes) do { \
        int found = 0; \
        for (size_t _k = 0; _k < n_vals; _k++) { \
            if (strcmp(vals[_k].name, (_vname)) == 0) { \
                memcpy(vals[_k].v, (_vptr), (_lanes) * sizeof(double)); \
                found = 1; \
                break; \
            } \
        } \
        if (!found) { \
            if (n_vals >= MAX_IR_VALS) { \
                CLEANUP_AND_FAIL("Interpreter temp table overflow"); \
            } \
            strncpy(vals[n_vals].name, (_vname), IR_NAME_MAX - 1); \
            vals[n_vals].name[IR_NAME_MAX - 1] = '\0'; \
            vals[n_vals].val = 0; \
            memcpy(vals[n_vals].v, (_vptr), (_lanes) * sizeof(double)); \
            n_vals++; \
        } \
    } while(0)

    #define GET_U64(_vname, _out_u) do { \
        int found = 0; \
        for (size_t _k = 0; _k < n_vals; _k++) { \
            if (strcmp(vals[_k].name, (_vname)) == 0) { \
                *(_out_u) = vals[_k].val; \
                found = 1; \
                break; \
            } \
        } \
        if (!found) { \
            char err_tmp[256]; \
            snprintf(err_tmp, sizeof(err_tmp), "Interpreter undefined read for temp '%s'", (_vname)); \
            CLEANUP_AND_FAIL(err_tmp); \
        } \
    } while(0)

    #define GET_VEC(_vname, _out_vptr, _lanes) do { \
        int found = 0; \
        for (size_t _k = 0; _k < n_vals; _k++) { \
            if (strcmp(vals[_k].name, (_vname)) == 0) { \
                memcpy((_out_vptr), vals[_k].v, (_lanes) * sizeof(double)); \
                found = 1; \
                break; \
            } \
        } \
        if (!found) { \
            char err_tmp[256]; \
            snprintf(err_tmp, sizeof(err_tmp), "Interpreter undefined read for vector temp '%s'", (_vname)); \
            CLEANUP_AND_FAIL(err_tmp); \
        } \
    } while(0)

    /* Seed %stack_-8 and %stack_-16 */
    SET_U64("%stack_-8", (uint64_t)(uintptr_t)caller_re);
    SET_U64("%stack_-16", (uint64_t)(uintptr_t)caller_im);

    uintptr_t stack_alloc_ptr = mem_base;

    for (ir_node_t *n = lowered->exec_func->head; n; n = n->next) {
        switch (n->op) {
            case IR_ALLOCA: {
                SET_U64(n->dst, (uint64_t)stack_alloc_ptr);
                stack_alloc_ptr += (uintptr_t)n->imm;
                break;
            }
            case IR_CONST: {
                SET_U64(n->dst, (uint64_t)n->imm);
                break;
            }
            case IR_FCONST: {
                SET_U64(n->dst, (uint64_t)n->imm);
                break;
            }
            case IR_ADD: {
                uint64_t u1, u2;
                GET_U64(n->src1, &u1);
                GET_U64(n->src2, &u2);
                SET_U64(n->dst, u1 + u2);
                break;
            }
            case IR_LOAD: {
                uint64_t addr;
                GET_U64(n->src1, &addr);
                double *ptr = (double *)(uintptr_t)addr;
                union { double d; uint64_t u; } u_val;
                u_val.d = *ptr;
                SET_U64(n->dst, u_val.u);
                break;
            }
            case IR_STORE: {
                uint64_t addr, val_u;
                GET_U64(n->dst, &addr);
                GET_U64(n->src1, &val_u);
                double *ptr = (double *)(uintptr_t)addr;
                union { double d; uint64_t u; } u_val;
                u_val.u = val_u;
                *ptr = u_val.d;
                break;
            }
            case IR_VLOAD4: {
                uint64_t addr;
                GET_U64(n->src1, &addr);
                double *ptr = (double *)(uintptr_t)addr;
                SET_VEC(n->dst, ptr, 4);
                break;
            }
            case IR_VSTORE4: {
                uint64_t addr;
                double v4[4];
                GET_U64(n->dst, &addr);
                GET_VEC(n->src1, v4, 4);
                double *ptr = (double *)(uintptr_t)addr;
                memcpy(ptr, v4, 4 * sizeof(double));
                break;
            }
            case IR_VLOAD8: {
                uint64_t addr;
                GET_U64(n->src1, &addr);
                double *ptr = (double *)(uintptr_t)addr;
                SET_VEC(n->dst, ptr, 8);
                break;
            }
            case IR_VSTORE8: {
                uint64_t addr;
                double v8[8];
                GET_U64(n->dst, &addr);
                GET_VEC(n->src1, v8, 8);
                double *ptr = (double *)(uintptr_t)addr;
                memcpy(ptr, v8, 8 * sizeof(double));
                break;
            }
            case IR_FADD: {
                uint64_t u1, u2;
                GET_U64(n->src1, &u1);
                GET_U64(n->src2, &u2);
                union { double d; uint64_t u; } val1, val2, res;
                val1.u = u1; val2.u = u2;
                res.d = val1.d + val2.d;
                SET_U64(n->dst, res.u);
                break;
            }
            case IR_FSUB: {
                uint64_t u1, u2;
                GET_U64(n->src1, &u1);
                GET_U64(n->src2, &u2);
                union { double d; uint64_t u; } val1, val2, res;
                val1.u = u1; val2.u = u2;
                res.d = val1.d - val2.d;
                SET_U64(n->dst, res.u);
                break;
            }
            case IR_FMUL: {
                uint64_t u1, u2;
                GET_U64(n->src1, &u1);
                GET_U64(n->src2, &u2);
                union { double d; uint64_t u; } val1, val2, res;
                val1.u = u1; val2.u = u2;
                res.d = val1.d * val2.d;
                SET_U64(n->dst, res.u);
                break;
            }
            case IR_VFADD: {
                int lanes = (n->type == IR_TY_V8F64) ? 8 : 4;
                double v1[8], v2[8], vres[8];
                GET_VEC(n->src1, v1, lanes);
                GET_VEC(n->src2, v2, lanes);
                for (int l = 0; l < lanes; l++) vres[l] = v1[l] + v2[l];
                SET_VEC(n->dst, vres, lanes);
                break;
            }
            case IR_VFSUB: {
                int lanes = (n->type == IR_TY_V8F64) ? 8 : 4;
                double v1[8], v2[8], vres[8];
                GET_VEC(n->src1, v1, lanes);
                GET_VEC(n->src2, v2, lanes);
                for (int l = 0; l < lanes; l++) vres[l] = v1[l] - v2[l];
                SET_VEC(n->dst, vres, lanes);
                break;
            }
            case IR_VFMUL: {
                int lanes = (n->type == IR_TY_V8F64) ? 8 : 4;
                double v1[8], v2[8], vres[8];
                GET_VEC(n->src1, v1, lanes);
                GET_VEC(n->src2, v2, lanes);
                for (int l = 0; l < lanes; l++) vres[l] = v1[l] * v2[l];
                SET_VEC(n->dst, vres, lanes);
                break;
            }
            case IR_RET:
                goto exec_done;
            default:
                break;
        }
    }

exec_done:
    for (size_t i = 0; i < lowered->num_amplitudes; i++) {
        out_amplitudes[i].real = caller_re[i];
        out_amplitudes[i].imag = caller_im[i];
    }

    free(caller_re);
    free(caller_im);
    free(vals);
    return 0;
}
