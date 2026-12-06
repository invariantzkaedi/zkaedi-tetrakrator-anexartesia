/* ========================================================================= */
/* ZCC DEAD STORE ELIMINATION (DSE) PASS                                     */
/* ========================================================================= */
/* File: src/opt/dse_pass.c                                                 */
/* Description: Inter-block backward data-flow liveness analysis for        */
/*              non-escaping local alloca slots. Eliminates dead stores     */
/*              that are overwritten or never read before function return.  */
/* ========================================================================= */

#include "src/opt/dse_pass.h"
#include "prelude.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdbool.h>

#define MAX_DSE_SLOTS 128

typedef struct {
    RegID base;
    int64_t offset;
    int64_t access_size;
} DSESlot;

typedef struct {
    uint64_t w[2];
} DSESlotMask;

static inline void mask_zero(DSESlotMask *m) {
    m->w[0] = 0;
    m->w[1] = 0;
}

static inline void mask_set(DSESlotMask *m, int idx) {
    if (idx < 64) m->w[0] |= (1ULL << idx);
    else if (idx < 128) m->w[1] |= (1ULL << (idx - 64));
}

static inline void mask_clear(DSESlotMask *m, int idx) {
    if (idx < 64) m->w[0] &= ~(1ULL << idx);
    else if (idx < 128) m->w[1] &= ~(1ULL << (idx - 64));
}

static inline bool mask_test(const DSESlotMask *m, int idx) {
    if (idx < 64) return (m->w[0] & (1ULL << idx)) != 0;
    if (idx < 128) return (m->w[1] & (1ULL << (idx - 64))) != 0;
    return false;
}

static inline void mask_or(DSESlotMask *dst, const DSESlotMask *src) {
    dst->w[0] |= src->w[0];
    dst->w[1] |= src->w[1];
}

static inline void mask_and_not(DSESlotMask *dst, const DSESlotMask *src) {
    dst->w[0] &= ~src->w[0];
    dst->w[1] &= ~src->w[1];
}

static inline bool mask_equal(const DSESlotMask *a, const DSESlotMask *b) {
    return a->w[0] == b->w[0] && a->w[1] == b->w[1];
}

static bool intervals_overlap(int64_t off1, int64_t sz1, int64_t off2, int64_t sz2) {
    int64_t end1 = off1 + sz1;
    int64_t end2 = off2 + sz2;
    return !(end1 <= off2 || end2 <= off1);
}

static bool interval_covers(int64_t store_off, int64_t store_sz, int64_t target_off, int64_t target_sz) {
    return (store_off <= target_off) && (store_off + store_sz >= target_off + target_sz);
}

/* Trace pointer arithmetic back to root OP_ALLOCA */
static bool resolve_alloca_target(Function *fn, RegID addr_reg, int64_t disp, RegID *out_base, int64_t *out_offset) {
    if (!addr_reg || addr_reg >= MAX_INSTRS) return false;

    RegID curr = addr_reg;
    int64_t total_off = disp;
    int depth = 0;

    while (curr && curr < MAX_INSTRS && depth++ < 32) {
        Instr *def = fn->def_of[curr];
        if (!def) break;

        if (def->op == OP_ALLOCA) {
            *out_base = curr;
            *out_offset = total_off;
            return true;
        }

        if (def->op == OP_COPY && def->n_src >= 1) {
            curr = def->src[0];
            continue;
        }

        if (def->op == OP_GEP && def->n_src >= 2) {
            RegID idx_reg = def->src[1];
            if (idx_reg < MAX_INSTRS && fn->def_of[idx_reg] && fn->def_of[idx_reg]->op == OP_CONST) {
                total_off += fn->def_of[idx_reg]->imm;
                curr = def->src[0];
                continue;
            }
            break;
        }

        if (def->op == OP_ADD && def->n_src >= 2) {
            RegID s0 = def->src[0];
            RegID s1 = def->src[1];
            if (s1 < MAX_INSTRS && fn->def_of[s1] && fn->def_of[s1]->op == OP_CONST) {
                total_off += fn->def_of[s1]->imm;
                curr = s0;
                continue;
            } else if (s0 < MAX_INSTRS && fn->def_of[s0] && fn->def_of[s0]->op == OP_CONST) {
                total_off += fn->def_of[s0]->imm;
                curr = s1;
                continue;
            }
            break;
        }

        break;
    }

    return false;
}

/* Determine which allocas have escaped to calls, returns, or memory stores */
static void compute_escaped_allocas(Function *fn, bool *escaped) {
    memset(escaped, 0, sizeof(bool) * MAX_INSTRS);

    for (uint32_t bi = 0; bi < fn->n_blocks; bi++) {
        Block *blk = fn->blocks[bi];
        if (!blk || !blk->reachable) continue;

        for (Instr *ins = blk->head; ins; ins = ins->next) {
            if (ins->op == OP_CALL) {
                for (uint32_t a = 0; a < ins->n_call_args; a++) {
                    RegID base = 0; int64_t off = 0;
                    if (resolve_alloca_target(fn, ins->call_args[a], 0, &base, &off)) {
                        escaped[base] = true;
                    }
                }
                for (uint32_t s = 0; s < ins->n_src; s++) {
                    RegID base = 0; int64_t off = 0;
                    if (resolve_alloca_target(fn, ins->src[s], 0, &base, &off)) {
                        escaped[base] = true;
                    }
                }
            } else if (ins->op == OP_RET && ins->n_src >= 1) {
                RegID base = 0; int64_t off = 0;
                if (resolve_alloca_target(fn, ins->src[0], 0, &base, &off)) {
                    escaped[base] = true;
                }
            } else if (ins->op == OP_STORE && ins->n_src >= 2) {
                RegID val = ins->src[0];
                RegID val_base = 0; int64_t val_off = 0;
                if (resolve_alloca_target(fn, val, 0, &val_base, &val_off)) {
                    escaped[val_base] = true;
                }
            }
        }
    }
}

/* Extract slot for load/store */
static int find_or_add_slot(DSESlot *slots, int *n_slots, RegID base, int64_t offset, int64_t size, bool allow_add) {
    if (size <= 0) size = 8;
    for (int i = 0; i < *n_slots; i++) {
        if (slots[i].base == base && slots[i].offset == offset && slots[i].access_size == size) {
            return i;
        }
    }
    if (allow_add && *n_slots < MAX_DSE_SLOTS) {
        int idx = (*n_slots)++;
        slots[idx].base = base;
        slots[idx].offset = offset;
        slots[idx].access_size = size;
        return idx;
    }
    return -1;
}

uint32_t opt_dead_store_elimination_pass(Function *fn) {
    if (!fn || fn->n_blocks == 0) return 0;

    bool escaped[MAX_INSTRS];
    compute_escaped_allocas(fn, escaped);

    DSESlot slots[MAX_DSE_SLOTS];
    int n_slots = 0;

    /* Collect all non-escaping alloca memory slots accessed in function */
    for (uint32_t bi = 0; bi < fn->n_blocks; bi++) {
        Block *blk = fn->blocks[bi];
        if (!blk || !blk->reachable) continue;

        for (Instr *ins = blk->head; ins; ins = ins->next) {
            if (ins->op == OP_STORE && ins->n_src >= 2) {
                RegID base = 0; int64_t off = 0;
                int64_t disp = ins->amf.folded ? ins->amf.disp : 0;
                if (resolve_alloca_target(fn, ins->src[1], disp, &base, &off)) {
                    if (!escaped[base]) {
                        int64_t sz = ins->dst_size > 0 ? ins->dst_size : (ins->src_size > 0 ? ins->src_size : 8);
                        find_or_add_slot(slots, &n_slots, base, off, sz, true);
                    }
                }
            } else if (ins->op == OP_LOAD && ins->n_src >= 1) {
                RegID base = 0; int64_t off = 0;
                int64_t disp = ins->amf.folded ? ins->amf.disp : 0;
                if (resolve_alloca_target(fn, ins->src[0], disp, &base, &off)) {
                    if (!escaped[base]) {
                        int64_t sz = ins->dst_size > 0 ? ins->dst_size : (ins->src_size > 0 ? ins->src_size : 8);
                        find_or_add_slot(slots, &n_slots, base, off, sz, true);
                    }
                }
            }
        }
    }

    if (n_slots == 0) {
        return 0;
    }

    /* Precompute overlap and coverage masks for fast bitwise queries */
    DSESlotMask overlaps_mask[MAX_DSE_SLOTS];
    DSESlotMask covered_by_mask[MAX_DSE_SLOTS];

    for (int i = 0; i < n_slots; i++) {
        mask_zero(&overlaps_mask[i]);
        mask_zero(&covered_by_mask[i]);

        for (int j = 0; j < n_slots; j++) {
            if (slots[i].base == slots[j].base) {
                if (intervals_overlap(slots[i].offset, slots[i].access_size, slots[j].offset, slots[j].access_size)) {
                    mask_set(&overlaps_mask[i], j);
                }
                if (interval_covers(slots[i].offset, slots[i].access_size, slots[j].offset, slots[j].access_size)) {
                    mask_set(&covered_by_mask[i], j);
                }
            }
        }
    }

    /* Compute Gen and Kill masks per block */
    DSESlotMask *use_mask = calloc(fn->n_blocks, sizeof(DSESlotMask));
    DSESlotMask *def_mask = calloc(fn->n_blocks, sizeof(DSESlotMask));
    DSESlotMask *live_in  = calloc(fn->n_blocks, sizeof(DSESlotMask));
    DSESlotMask *live_out = calloc(fn->n_blocks, sizeof(DSESlotMask));

    if (!use_mask || !def_mask || !live_in || !live_out) {
        free(use_mask); free(def_mask); free(live_in); free(live_out);
        return 0;
    }

    for (uint32_t bi = 0; bi < fn->n_blocks; bi++) {
        Block *blk = fn->blocks[bi];
        if (!blk || !blk->reachable) continue;

        DSESlotMask blk_written;
        mask_zero(&blk_written);

        for (Instr *ins = blk->head; ins; ins = ins->next) {
            if (ins->op == OP_LOAD && ins->n_src >= 1) {
                RegID base = 0; int64_t off = 0;
                int64_t disp = ins->amf.folded ? ins->amf.disp : 0;
                if (resolve_alloca_target(fn, ins->src[0], disp, &base, &off)) {
                    int64_t sz = ins->dst_size > 0 ? ins->dst_size : (ins->src_size > 0 ? ins->src_size : 8);
                    int s_idx = find_or_add_slot(slots, &n_slots, base, off, sz, false);
                    if (s_idx >= 0) {
                        for (int j = 0; j < n_slots; j++) {
                            if (mask_test(&overlaps_mask[s_idx], j)) {
                                if (!mask_test(&blk_written, j)) {
                                    mask_set(&use_mask[bi], j);
                                }
                            }
                        }
                    }
                }
            } else if (ins->op == OP_STORE && ins->n_src >= 2) {
                RegID base = 0; int64_t off = 0;
                int64_t disp = ins->amf.folded ? ins->amf.disp : 0;
                if (resolve_alloca_target(fn, ins->src[1], disp, &base, &off)) {
                    int64_t sz = ins->dst_size > 0 ? ins->dst_size : (ins->src_size > 0 ? ins->src_size : 8);
                    int s_idx = find_or_add_slot(slots, &n_slots, base, off, sz, false);
                    if (s_idx >= 0) {
                        for (int j = 0; j < n_slots; j++) {
                            if (mask_test(&covered_by_mask[s_idx], j)) {
                                mask_set(&blk_written, j);
                                if (!mask_test(&use_mask[bi], j)) {
                                    mask_set(&def_mask[bi], j);
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    /* Fixed-point backward liveness iteration */
    bool progress = true;
    int max_iters = 100;
    while (progress && max_iters-- > 0) {
        progress = false;
        for (int bi = (int)fn->n_blocks - 1; bi >= 0; bi--) {
            Block *b = fn->blocks[bi];
            if (!b || !b->reachable) continue;

            DSESlotMask new_out;
            mask_zero(&new_out);

            bool ends_in_ret = (b->tail && b->tail->op == OP_RET);
            if (!ends_in_ret) {
                for (uint32_t si = 0; si < b->n_succs; si++) {
                    BlockID succ = b->succs[si];
                    if (succ < fn->n_blocks && fn->blocks[succ]) {
                        mask_or(&new_out, &live_in[succ]);
                    }
                }
            }

            live_out[bi] = new_out;

            /* LiveIn = Use | (LiveOut & ~Def) */
            DSESlotMask new_in = new_out;
            mask_and_not(&new_in, &def_mask[bi]);
            mask_or(&new_in, &use_mask[bi]);

            if (!mask_equal(&new_in, &live_in[bi])) {
                live_in[bi] = new_in;
                progress = true;
            }
        }
    }

    /* Elimination phase: backward pass per block */
    uint32_t eliminated = 0;

    for (uint32_t bi = 0; bi < fn->n_blocks; bi++) {
        Block *b = fn->blocks[bi];
        if (!b || !b->reachable) continue;

        DSESlotMask cur_live = live_out[bi];

        Instr *ins = b->tail;
        while (ins) {
            Instr *prev = ins->prev;

            if (ins->op == OP_STORE && ins->n_src >= 2) {
                RegID base = 0; int64_t off = 0;
                int64_t disp = ins->amf.folded ? ins->amf.disp : 0;
                if (resolve_alloca_target(fn, ins->src[1], disp, &base, &off)) {
                    if (!escaped[base]) {
                        int64_t sz = ins->dst_size > 0 ? ins->dst_size : (ins->src_size > 0 ? ins->src_size : 8);
                        int s_idx = find_or_add_slot(slots, &n_slots, base, off, sz, false);
                        if (s_idx >= 0) {
                            bool needed = false;
                            for (int j = 0; j < n_slots; j++) {
                                if (mask_test(&covered_by_mask[s_idx], j)) {
                                    if (mask_test(&cur_live, j)) {
                                        needed = true;
                                        break;
                                    }
                                }
                            }

                            if (!needed) {
                                /* Dead store: convert to NOP */
                                ins->op = OP_NOP;
                                ins->n_src = 0;
                                ins->src[0] = 0;
                                ins->src[1] = 0;
                                eliminated++;
                            } else {
                                /* Store satisfies the liveness: clear covered slots */
                                for (int j = 0; j < n_slots; j++) {
                                    if (mask_test(&covered_by_mask[s_idx], j)) {
                                        mask_clear(&cur_live, j);
                                    }
                                }
                            }
                        }
                    }
                }
            } else if (ins->op == OP_LOAD && ins->n_src >= 1) {
                RegID base = 0; int64_t off = 0;
                int64_t disp = ins->amf.folded ? ins->amf.disp : 0;
                if (resolve_alloca_target(fn, ins->src[0], disp, &base, &off)) {
                    if (!escaped[base]) {
                        int64_t sz = ins->dst_size > 0 ? ins->dst_size : (ins->src_size > 0 ? ins->src_size : 8);
                        int s_idx = find_or_add_slot(slots, &n_slots, base, off, sz, false);
                        if (s_idx >= 0) {
                            for (int j = 0; j < n_slots; j++) {
                                if (mask_test(&overlaps_mask[s_idx], j)) {
                                    mask_set(&cur_live, j);
                                }
                            }
                        }
                    }
                }
            }

            ins = prev;
        }
    }

    free(use_mask);
    free(def_mask);
    free(live_in);
    free(live_out);

    return eliminated;
}
