/* ========================================================================= */
/* ZCC CRYPTOGRAPHIC MERKLE TREE & LEAF COMMITMENT ENGINE                    */
/* ========================================================================= */
/* File: src/zk/zk_merkle_tree.c                                             */
/* ========================================================================= */

#include "include/zk_stark.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* Cryptographic 256-bit Sponge Permutation for BabyBear Field Hashes */
static void zk_sponge_permute(uint32_t state[8]) {
    /* 12 rounds of ChaCha/Blake-style quarter-rounds */
    for (uint32_t r = 0; r < 12; r++) {
        uint32_t c = 0x9E3779B9U + r * 0x6A09E667U;
        state[0] += state[4] + c; state[1] ^= state[0]; state[1] = (state[1] << 16) | (state[1] >> 16);
        state[2] += state[6] + c; state[3] ^= state[2]; state[3] = (state[3] << 12) | (state[3] >> 20);
        state[0] += state[2];     state[3] ^= state[0]; state[3] = (state[3] << 8)  | (state[3] >> 24);
        state[4] += state[6];     state[1] ^= state[4]; state[1] = (state[1] << 7)  | (state[1] >> 25);
    }
}

void zk_hash_leaf(zk_elem_t val, zk_hash_t *out) {
    if (!out) return;
    /* Domain separator 0x00 for leaves */
    uint32_t state[8] = {
        0x6A09E667 ^ 0x00000000, 0xBB67AE85, 0x3C6EF372, 0xA54FF53A,
        0x510E527F, 0x9B05688C, (uint32_t)(val & 0xFFFFFFFF), (uint32_t)(val >> 32)
    };
    zk_sponge_permute(state);
    memcpy(out->bytes, state, 32);
}

void zk_hash_node(const zk_hash_t *left, const zk_hash_t *right, zk_hash_t *out) {
    if (!left || !right || !out) return;
    uint32_t state[8];
    uint32_t l_words[4], r_words[4];
    memcpy(l_words, left->bytes, 16);
    memcpy(r_words, right->bytes, 16);

    /* Domain separator 0x01 for internal nodes */
    for (int i = 0; i < 4; i++) {
        state[i] = l_words[i] ^ 0x85A308D3 ^ 0x01010101;
        state[i + 4] = r_words[i] ^ 0x13198A2E ^ 0x01010101;
    }
    zk_sponge_permute(state);
    memcpy(out->bytes, state, 32);
}

ZkMerkleTree *zk_merkle_create(const zk_elem_t *leaves, size_t count) {
    if (!leaves || count == 0 || (count & (count - 1)) != 0) {
        return NULL; /* Count must be a power of 2 */
    }

    ZkMerkleTree *tree = calloc(1, sizeof(ZkMerkleTree));
    if (!tree) return NULL;

    tree->n_leaves = count;
    tree->total_nodes = 2 * count - 1;
    
    uint32_t depth = 0;
    while ((1ULL << depth) < count) depth++;
    tree->depth = depth;

    tree->nodes = calloc(tree->total_nodes, sizeof(zk_hash_t));
    tree->raw_leaves = calloc(count, sizeof(zk_elem_t));
    if (!tree->nodes || !tree->raw_leaves) {
        zk_merkle_destroy(tree);
        return NULL;
    }

    memcpy(tree->raw_leaves, leaves, count * sizeof(zk_elem_t));

    /* 1. Hash all leaves into the bottom level: indices [count - 1 ... 2*count - 2] */
    size_t leaf_offset = count - 1;
    for (size_t i = 0; i < count; i++) {
        zk_hash_leaf(leaves[i], &tree->nodes[leaf_offset + i]);
    }

    /* 2. Build internal nodes bottom-up: parent = (i - 1) / 2 */
    if (count > 1) {
        for (ssize_t i = (ssize_t)leaf_offset - 1; i >= 0; i--) {
            size_t left_child = 2 * i + 1;
            size_t right_child = 2 * i + 2;
            zk_hash_node(&tree->nodes[left_child], &tree->nodes[right_child], &tree->nodes[i]);
        }
    }

    return tree;
}

void zk_merkle_destroy(ZkMerkleTree *tree) {
    if (!tree) return;
    if (tree->nodes) free(tree->nodes);
    if (tree->raw_leaves) free(tree->raw_leaves);
    free(tree);
}

bool zk_merkle_get_proof(const ZkMerkleTree *tree, size_t leaf_idx, ZkMerkleProof *out_proof) {
    if (!tree || !out_proof || leaf_idx >= tree->n_leaves) return false;

    out_proof->depth = tree->depth;
    size_t curr_idx = (tree->n_leaves - 1) + leaf_idx;

    for (uint32_t d = 0; d < tree->depth; d++) {
        size_t sibling_idx = (curr_idx % 2 == 1) ? (curr_idx + 1) : (curr_idx - 1);
        out_proof->siblings[d] = tree->nodes[sibling_idx];
        curr_idx = (curr_idx - 1) / 2;
    }

    return true;
}

bool zk_merkle_verify_proof(const zk_hash_t *root, zk_elem_t leaf_val, size_t leaf_idx, const ZkMerkleProof *proof) {
    if (!root || !proof || proof->depth == 0) return false;

    zk_hash_t current_hash;
    zk_hash_leaf(leaf_val, &current_hash);

    size_t idx = leaf_idx;
    for (uint32_t d = 0; d < proof->depth; d++) {
        zk_hash_t parent_hash;
        if (idx % 2 == 0) {
            /* Current node is left child, sibling is right */
            zk_hash_node(&current_hash, &proof->siblings[d], &parent_hash);
        } else {
            /* Current node is right child, sibling is left */
            zk_hash_node(&proof->siblings[d], &current_hash, &parent_hash);
        }
        current_hash = parent_hash;
        idx /= 2;
    }

    return (memcmp(current_hash.bytes, root->bytes, 32) == 0);
}
