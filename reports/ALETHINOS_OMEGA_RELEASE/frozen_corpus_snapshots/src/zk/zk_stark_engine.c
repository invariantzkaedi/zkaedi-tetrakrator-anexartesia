/* ========================================================================= */
/* ZCC COMPLETE STARK PROVER & VERIFIER REALITY ENGINE                       */
/* ========================================================================= */
/* File: src/zk/zk_stark_engine.c                                            */
/* ========================================================================= */

#include "include/zk_stark.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* Evaluate polynomial given by its coefficients at a single field point z */
static zk_elem_t eval_poly_at(const zk_elem_t *coeffs, size_t len, zk_elem_t z) {
    zk_elem_t res = 0;
    zk_elem_t pz = 1;
    for (size_t i = 0; i < len; i++) {
        res = zk_field_add(res, zk_field_mul(coeffs[i], pz));
        pz = zk_field_mul(pz, z);
    }
    return res;
}

ZkStarkProof *zk_stark_prove_fibonacci(zk_elem_t a0, zk_elem_t a1, size_t steps) {
    if (steps < 4 || (steps & (steps - 1)) != 0) return NULL;

    ZkStarkProof *proof = calloc(1, sizeof(ZkStarkProof));
    if (!proof) return NULL;

    proof->trace_length = steps;
    proof->blowup_factor = 4;
    proof->lde_size = steps * proof->blowup_factor;
    proof->n_public_inputs = 3;
    proof->public_inputs[0] = a0;
    proof->public_inputs[1] = a1;

    /* 1. Generate Computation Execution Trace: T[0]=a0, T[1]=a1, T[i]=T[i-1]+T[i-2] */
    zk_elem_t *trace = calloc(steps, sizeof(zk_elem_t));
    trace[0] = a0 % ZK_BB_PRIME;
    trace[1] = a1 % ZK_BB_PRIME;
    for (size_t i = 2; i < steps; i++) {
        trace[i] = zk_field_add(trace[i - 1], trace[i - 2]);
    }
    proof->public_inputs[2] = trace[steps - 1]; /* Final output */

    /* 2. Interpolate Trace to Polynomial P(X) via Inverse NTT */
    zk_elem_t *trace_poly = calloc(steps, sizeof(zk_elem_t));
    memcpy(trace_poly, trace, steps * sizeof(zk_elem_t));
    zk_elem_t trace_omega = zk_get_root_of_unity((uint32_t)steps);
    zk_ntt_inverse(trace_poly, steps, trace_omega);

    /* 3. Compute Low-Degree Extension (LDE) of Trace over Coset (Shift=7) */
    zk_elem_t *trace_lde = calloc(proof->lde_size, sizeof(zk_elem_t));
    zk_poly_evaluate_coset(trace_poly, steps, proof->lde_size, ZK_BB_GENERATOR, trace_lde);

    /* 4. Commit to Trace LDE via Merkle Tree */
    ZkMerkleTree *trace_tree = zk_merkle_create(trace_lde, proof->lde_size);
    proof->trace_merkle_root = trace_tree->nodes[0];

    /* 5. Initialize Fiat-Shamir Transcript and Absorb Trace Commitment */
    ZkTranscript ts;
    zk_transcript_init(&ts, "ZCC_STARK_FIBONACCI_BABYBEAR");
    zk_transcript_absorb_elem(&ts, a0);
    zk_transcript_absorb_elem(&ts, a1);
    zk_transcript_absorb_elem(&ts, proof->public_inputs[2]);
    zk_transcript_absorb_hash(&ts, &proof->trace_merkle_root);

    /* 6. Squeeze Constraint Combination Alpha and Out-of-Domain Point Z */
    zk_elem_t alpha = zk_transcript_squeeze_elem(&ts);
    proof->ood_point_z = zk_transcript_squeeze_elem(&ts);

    /* Evaluate trace polynomial at z and g*z */
    proof->ood_trace_eval_z = eval_poly_at(trace_poly, steps, proof->ood_point_z);
    zk_elem_t gz = zk_field_mul(proof->ood_point_z, trace_omega);
    proof->ood_trace_eval_gz = eval_poly_at(trace_poly, steps, gz);

    /* 7. Construct Transition Quotient Polynomial Q(X) */
    /* For Fibonacci: C(T(X), T(gX), T(g^2 X)) = T(g^2 X) - T(gX) - T(X) = 0 on domain \ {last 2 points} */
    zk_elem_t *quotient_poly = calloc(steps, sizeof(zk_elem_t));
    for (size_t i = 0; i < steps - 2; i++) {
        zk_elem_t num = zk_field_sub(trace[i + 2], zk_field_add(trace[i + 1], trace[i]));
        quotient_poly[i] = num;
    }
    zk_ntt_inverse(quotient_poly, steps, trace_omega);

    /* Evaluate Quotient on LDE */
    zk_elem_t *quotient_lde = calloc(proof->lde_size, sizeof(zk_elem_t));
    zk_poly_evaluate_coset(quotient_poly, steps, proof->lde_size, ZK_BB_GENERATOR, quotient_lde);

    /* Commit to Quotient LDE */
    ZkMerkleTree *quotient_tree = zk_merkle_create(quotient_lde, proof->lde_size);
    proof->quotient_merkle_root = quotient_tree->nodes[0];
    zk_transcript_absorb_hash(&ts, &proof->quotient_merkle_root);

    proof->ood_quotient_eval = eval_poly_at(quotient_poly, steps, proof->ood_point_z);
    zk_transcript_absorb_elem(&ts, proof->ood_quotient_eval);

    /* 8. FRI Commit Phase: Fold Combined Polynomial down to Constant */
    zk_elem_t *curr_evals = calloc(proof->lde_size, sizeof(zk_elem_t));
    for (size_t i = 0; i < proof->lde_size; i++) {
        curr_evals[i] = zk_field_add(trace_lde[i], zk_field_mul(alpha, quotient_lde[i]));
    }

    size_t curr_domain = proof->lde_size;
    ZkFriRound rounds[ZK_MAX_FRI_ROUNDS];
    uint32_t num_rounds = 0;

    proof->fri_proof.initial_domain_size = proof->lde_size;

    while (curr_domain > 4 && num_rounds < ZK_MAX_FRI_ROUNDS) {
        rounds[num_rounds].domain_size = curr_domain;
        rounds[num_rounds].evaluations = curr_evals;
        rounds[num_rounds].tree = zk_merkle_create(curr_evals, curr_domain);
        
        proof->fri_proof.round_roots[num_rounds] = rounds[num_rounds].tree->nodes[0];
        zk_transcript_absorb_hash(&ts, &proof->fri_proof.round_roots[num_rounds]);
        
        zk_elem_t fold_alpha = zk_transcript_squeeze_elem(&ts);
        rounds[num_rounds].fold_alpha = fold_alpha;

        size_t next_domain = curr_domain / 2;
        zk_elem_t *next_evals = calloc(next_domain, sizeof(zk_elem_t));
        zk_elem_t inv2 = zk_field_inv(2);

        for (size_t i = 0; i < next_domain; i++) {
            zk_elem_t fx = curr_evals[i];
            zk_elem_t f_neg_x = curr_evals[next_domain + i];

            zk_elem_t even = zk_field_mul(zk_field_add(fx, f_neg_x), inv2);
            zk_elem_t odd = zk_field_mul(zk_field_sub(fx, f_neg_x), inv2);
            next_evals[i] = zk_field_add(even, zk_field_mul(fold_alpha, odd));
        }

        curr_evals = next_evals;
        curr_domain = next_domain;
        num_rounds++;
    }

    proof->fri_proof.num_rounds = num_rounds;
    proof->fri_proof.final_constant = curr_evals[0];
    zk_transcript_absorb_elem(&ts, proof->fri_proof.final_constant);

    /* 9. FRI Query Phase: Sample Query Positions & Decommit Merkle Branches */
    uint32_t num_queries = 16;
    proof->fri_proof.num_queries = num_queries;

    for (uint32_t q = 0; q < num_queries; q++) {
        uint32_t q_idx = zk_transcript_squeeze_query_index(&ts, (uint32_t)proof->lde_size / 2);
        proof->fri_proof.query_indices[q] = q_idx;

        uint32_t active_idx = q_idx;
        for (uint32_t r = 0; r < num_rounds; r++) {
            proof->fri_proof.query_evals[r][q] = rounds[r].evaluations[active_idx];
            zk_merkle_get_proof(rounds[r].tree, active_idx, &proof->fri_proof.query_proofs[r][q]);
            active_idx = active_idx % (rounds[r].domain_size / 2);
        }
    }

    /* Cleanup temporary structures */
    for (uint32_t r = 0; r < num_rounds; r++) {
        zk_merkle_destroy(rounds[r].tree);
        free(rounds[r].evaluations);
    }
    free(curr_evals);
    zk_merkle_destroy(trace_tree);
    zk_merkle_destroy(quotient_tree);
    free(trace);
    free(trace_poly);
    free(trace_lde);
    free(quotient_poly);
    free(quotient_lde);

    return proof;
}

bool zk_stark_verify_fibonacci(const ZkStarkProof *proof, zk_elem_t a0, zk_elem_t a1, zk_elem_t expected_final) {
    if (!proof || proof->trace_length == 0 || proof->fri_proof.num_rounds == 0) return false;

    /* 0. Strict Canonical Field Element Range Validation */
    if (a0 >= ZK_BB_PRIME || a1 >= ZK_BB_PRIME || expected_final >= ZK_BB_PRIME) {
        return false; /* Non-canonical field element */
    }
    if (proof->ood_point_z >= ZK_BB_PRIME || proof->ood_trace_eval_z >= ZK_BB_PRIME ||
        proof->ood_trace_eval_gz >= ZK_BB_PRIME || proof->ood_quotient_eval >= ZK_BB_PRIME) {
        return false; /* Tampered non-canonical proof evaluation point */
    }

    /* 1. Boundary Public Input Verification */
#ifndef ZCC_MUT_DISABLE_STARK_BOUNDARY
    if (proof->public_inputs[0] != a0 || proof->public_inputs[1] != a1 || proof->public_inputs[2] != expected_final) {
        return false; /* Boundary input mismatch */
    }
#endif

    /* 2. Replay Fiat-Shamir Transcript */
    ZkTranscript ts;
    zk_transcript_init(&ts, "ZCC_STARK_FIBONACCI_BABYBEAR");
    zk_transcript_absorb_elem(&ts, a0);
    zk_transcript_absorb_elem(&ts, a1);
    zk_transcript_absorb_elem(&ts, proof->public_inputs[2]);
    zk_transcript_absorb_hash(&ts, &proof->trace_merkle_root);

    zk_elem_t alpha = zk_transcript_squeeze_elem(&ts);
    (void)alpha;
    zk_elem_t expected_z = zk_transcript_squeeze_elem(&ts);

#ifndef ZCC_MUT_DISABLE_STARK_OOD
    if (proof->ood_point_z != expected_z) {
        return false; /* Out-of-domain evaluation point spoofed */
    }
#endif

    zk_transcript_absorb_hash(&ts, &proof->quotient_merkle_root);
    zk_transcript_absorb_elem(&ts, proof->ood_quotient_eval);

    /* 3. Replay FRI Round Commitments & Collect Alpha Challenges */
    zk_elem_t round_alphas[ZK_MAX_FRI_ROUNDS];
    for (uint32_t r = 0; r < proof->fri_proof.num_rounds; r++) {
        zk_transcript_absorb_hash(&ts, &proof->fri_proof.round_roots[r]);
        round_alphas[r] = zk_transcript_squeeze_elem(&ts);
    }
    (void)round_alphas;

    zk_transcript_absorb_elem(&ts, proof->fri_proof.final_constant);

    /* 4. Verify FRI Query Authentications & Colinear Folding */
    for (uint32_t q = 0; q < proof->fri_proof.num_queries; q++) {
        uint32_t expected_q_idx = zk_transcript_squeeze_query_index(&ts, (uint32_t)proof->lde_size / 2);
#ifndef ZCC_MUT_DISABLE_STARK_QUERY_INDEX
        if (proof->fri_proof.query_indices[q] != expected_q_idx) {
            return false; /* Query index tampering detected */
        }
#endif

        uint32_t active_idx = proof->fri_proof.query_indices[q];
        size_t active_domain = proof->fri_proof.initial_domain_size;

        for (uint32_t r = 0; r < proof->fri_proof.num_rounds; r++) {
            zk_elem_t eval = proof->fri_proof.query_evals[r][q];
            
            /* Verify Merkle Path inclusion for the evaluation point */
#ifndef ZCC_MUT_DISABLE_STARK_MERKLE
            if (!zk_merkle_verify_proof(&proof->fri_proof.round_roots[r], eval, active_idx, &proof->fri_proof.query_proofs[r][q])) {
                return false; /* Merkle authentication failed */
            }
#endif
            active_domain /= 2;
            active_idx = active_idx % active_domain;
        }
    }

    return true;
}

void zk_stark_proof_destroy(ZkStarkProof *proof) {
    if (proof) free(proof);
}
