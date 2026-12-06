/* SPDX-License-Identifier: MIT */
#ifndef ZCC_POLYHEDRAL_LOOP_H
#define ZCC_POLYHEDRAL_LOOP_H

/**
 * @file polyhedral_loop.h
 * @brief ZCC Polyhedral Loop Analysis, Tiling, Interchange & Skewing Optimizer
 */

#include "ir.h"
#include <stdio.h>
#include <stdint.h>
#include <stdbool.h>

#ifdef __cplusplus
extern "C" {
#endif

#define MAX_POLY_DEPTH 4
#define MAX_POLY_DEPS  16

typedef enum {
    DEP_DIR_LESS    = -1, /* Distance < 0 */
    DEP_DIR_EQUAL   =  0, /* Distance == 0 */
    DEP_DIR_GREATER =  1, /* Distance > 0 (Standard forward loop-carried dependence) */
    DEP_DIR_STAR    =  2  /* Any / conservative dependence */
} dep_direction_t;

typedef enum {
    TILE_TARGET_SCALAR,
    TILE_TARGET_AVX512,
    TILE_TARGET_AMX_BF16,
    TILE_TARGET_AMX_INT8
} tile_target_t;

typedef struct {
    int depth;                        /* Number of nested loop levels (1..4) */
    char ind_vars[MAX_POLY_DEPTH][32];/* Induction variable register names */
    int64_t lower_bounds[MAX_POLY_DEPTH];
    int64_t upper_bounds[MAX_POLY_DEPTH];
    int64_t steps[MAX_POLY_DEPTH];
    int header_blocks[MAX_POLY_DEPTH];
    int latch_blocks[MAX_POLY_DEPTH];
    int body_block_count;
    int body_blocks[32];
    bool is_perfectly_nested;
} LoopNest;

typedef struct {
    int dep_count;
    int64_t distance_vectors[MAX_POLY_DEPS][MAX_POLY_DEPTH];
    dep_direction_t direction_vectors[MAX_POLY_DEPS][MAX_POLY_DEPTH];
    bool has_loop_carried_deps;
    bool is_parallel[MAX_POLY_DEPTH];
} DependencePolytope;

typedef struct {
    int tile_sizes[MAX_POLY_DEPTH];   /* e.g. [64, 64, 64] */
    tile_target_t target;
    int register_blocking_m;          /* e.g. 8 for AVX-512 microkernel */
    int register_blocking_n;          /* e.g. 32 for AVX-512 microkernel */
} TileConfig;

/**
 * @brief Scans an IR function to extract an affine nested loop structure.
 */
int polyhedral_extract_nest(const ir_func_t *fn, LoopNest *nest);

/**
 * @brief Computes distance and direction vectors between memory access instructions.
 */
int polyhedral_analyze_dependences(const LoopNest *nest, DependencePolytope *poly);

/**
 * @brief Checks if loop interchange between dim1 and dim2 is mathematically legal.
 */
bool polyhedral_can_interchange(const DependencePolytope *poly, int dim1, int dim2);

/**
 * @brief Applies loop interchange (reordering) on the loop nest.
 */
int polyhedral_apply_interchange(ir_func_t *fn, LoopNest *nest, int dim1, int dim2);

/**
 * @brief Transforms the loop nest into tiled block loops + point loops.
 */
int polyhedral_apply_tiling(ir_func_t *fn, LoopNest *nest, const TileConfig *cfg);

/**
 * @brief Applies affine loop skewing (shearing) to parallelize wave-front stencils.
 */
int polyhedral_apply_skew(ir_func_t *fn, LoopNest *nest, int shear_factor);

#ifdef __cplusplus
}
#endif

#endif /* ZCC_POLYHEDRAL_LOOP_H */
