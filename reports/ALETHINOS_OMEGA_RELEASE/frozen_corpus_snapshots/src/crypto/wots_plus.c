/* SPDX-License-Identifier: MIT */
/**
 * @file wots_plus.c
 * @brief RFC 8391 Winternitz One-Time Signatures (WOTS+) Freestanding Implementation
 */

#include "include/zcc_wots.h"
#include "include/zcc_pqc_util.h"
#include <stdio.h>
#include <string.h>

/* ── Pure Freestanding SHA-256 Implementation (FIPS 180-4) ── */

static const uint32_t K256[64] = {
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
    0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
    0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
    0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
    0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
    0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
    0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2
};

#define ROR(x, n) (((x) >> (n)) | ((x) << (32 - (n))))
#define CH(x, y, z)  (((x) & (y)) ^ (~(x) & (z)))
#define MAJ(x, y, z) (((x) & (y)) ^ ((x) & (z)) ^ ((y) & (z)))
#define EP0(x) (ROR(x, 2) ^ ROR(x, 13) ^ ROR(x, 22))
#define EP1(x) (ROR(x, 6) ^ ROR(x, 11) ^ ROR(x, 25))
#define SIG0(x) (ROR(x, 7) ^ ROR(x, 18) ^ ((x) >> 3))
#define SIG1(x) (ROR(x, 17) ^ ROR(x, 19) ^ ((x) >> 10))

static void sha256_transform(uint32_t state[8], const uint8_t block[64]) {
    uint32_t W[64];
    for (int i = 0; i < 16; i++) {
        W[i] = ((uint32_t)block[i*4] << 24) |
               ((uint32_t)block[i*4 + 1] << 16) |
               ((uint32_t)block[i*4 + 2] << 8) |
               ((uint32_t)block[i*4 + 3]);
    }
    for (int i = 16; i < 64; i++) {
        W[i] = SIG1(W[i-2]) + W[i-7] + SIG0(W[i-15]) + W[i-16];
    }

    uint32_t a = state[0], b = state[1], c = state[2], d = state[3];
    uint32_t e = state[4], f = state[5], g = state[6], h = state[7];

    for (int i = 0; i < 64; i++) {
        uint32_t t1 = h + EP1(e) + CH(e, f, g) + K256[i] + W[i];
        uint32_t t2 = EP0(a) + MAJ(a, b, c);
        h = g; g = f; f = e; e = d + t1;
        d = c; c = b; b = a; a = t1 + t2;
    }

    state[0] += a; state[1] += b; state[2] += c; state[3] += d;
    state[4] += e; state[5] += f; state[6] += g; state[7] += h;
}

void zcc_sha256(const uint8_t *data, size_t len, uint8_t out[32]) {
    uint32_t state[8] = {
        0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a,
        0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19
    };
    uint8_t block[64];
    size_t rem = len;
    const uint8_t *p = data;

    while (rem >= 64) {
        sha256_transform(state, p);
        p += 64;
        rem -= 64;
    }

    memset(block, 0, 64);
    memcpy(block, p, rem);
    block[rem] = 0x80;
    if (rem >= 56) {
        sha256_transform(state, block);
        memset(block, 0, 64);
    }
    uint64_t bit_len = (uint64_t)len * 8;
    for (int i = 0; i < 8; i++) {
        block[63 - i] = (uint8_t)(bit_len >> (i * 8));
    }
    sha256_transform(state, block);

    for (int i = 0; i < 8; i++) {
        out[i*4]     = (uint8_t)(state[i] >> 24);
        out[i*4 + 1] = (uint8_t)(state[i] >> 16);
        out[i*4 + 2] = (uint8_t)(state[i] >> 8);
        out[i*4 + 3] = (uint8_t)(state[i]);
    }
}

/* ── WOTS+ Logic ── */

void zcc_wots_hash_chain(const uint8_t in[32], int steps, uint8_t out[32]) {
    uint8_t curr[32];
    memcpy(curr, in, 32);
    for (int s = 0; s < steps; s++) {
        zcc_sha256(curr, 32, curr);
    }
    memcpy(out, curr, 32);
}

void zcc_wots_digest_to_chunks(const uint8_t digest[32], uint8_t chunks[67]) {
    int csum = 0;
    for (int i = 0; i < 32; i++) {
        uint8_t hi = (digest[i] >> 4) & 0x0F;
        uint8_t lo = digest[i] & 0x0F;
        chunks[i * 2]     = hi;
        chunks[i * 2 + 1] = lo;
        csum += (WOTS_W - 1 - hi);
        csum += (WOTS_W - 1 - lo);
    }
    // Checksum: 3 chunks (base-16)
    chunks[64] = (uint8_t)((csum >> 8) & 0x0F);
    chunks[65] = (uint8_t)((csum >> 4) & 0x0F);
    chunks[66] = (uint8_t)(csum & 0x0F);
}

void zcc_wots_generate_keypair(const uint8_t seed[32], wots_keypair_t *kp) {
    if (!seed || !kp) return;
    uint8_t buf[36];
    memcpy(buf, seed, 32);

    for (int i = 0; i < WOTS_LEN; i++) {
        buf[32] = (uint8_t)((i >> 24) & 0xFF);
        buf[33] = (uint8_t)((i >> 16) & 0xFF);
        buf[34] = (uint8_t)((i >> 8) & 0xFF);
        buf[35] = (uint8_t)(i & 0xFF);
        zcc_sha256(buf, 36, kp->sk[i]);
        zcc_wots_hash_chain(kp->sk[i], WOTS_W - 1, kp->pk_chains[i]);
    }

    // pk_root = SHA-256( pk_chains[0] || ... || pk_chains[66] )
    uint8_t all_chains[WOTS_LEN * WOTS_HASH_SZ];
    for (int i = 0; i < WOTS_LEN; i++) {
        memcpy(all_chains + i * 32, kp->pk_chains[i], 32);
    }
    zcc_sha256(all_chains, sizeof(all_chains), kp->pk_root);

    zcc_pqc_secure_zero(buf, sizeof(buf));
}

void zcc_wots_sign(const wots_keypair_t *kp, const uint8_t digest[32], wots_signature_t *sig) {
    if (!kp || !digest || !sig) return;
    uint8_t chunks[WOTS_LEN];
    zcc_wots_digest_to_chunks(digest, chunks);

    for (int i = 0; i < WOTS_LEN; i++) {
        zcc_wots_hash_chain(kp->sk[i], chunks[i], sig->sig[i]);
    }

    zcc_pqc_secure_zero(chunks, sizeof(chunks));
}

bool zcc_wots_verify(const wots_signature_t *sig, const uint8_t digest[32], const uint8_t pk_root[32]) {
    if (!sig || !digest || !pk_root) return false;
    uint8_t chunks[WOTS_LEN];
    zcc_wots_digest_to_chunks(digest, chunks);

    uint8_t cand_chains[WOTS_LEN * WOTS_HASH_SZ];
    for (int i = 0; i < WOTS_LEN; i++) {
        int steps_remaining = (WOTS_W - 1) - chunks[i];
        zcc_wots_hash_chain(sig->sig[i], steps_remaining, cand_chains + i * 32);
    }

    uint8_t candidate_pk_root[32];
    zcc_sha256(cand_chains, sizeof(cand_chains), candidate_pk_root);

    // Constant-time comparison (Side-Channel Timing Attack Hardening)
    uint8_t diff = 0;
    for (int i = 0; i < 32; i++) {
        diff |= (candidate_pk_root[i] ^ pk_root[i]);
    }
    zcc_pqc_secure_zero(chunks, sizeof(chunks));
    return (diff == 0);
}

/* ── RFC 8391 Keyed WOTS+ (SHA2-256, n=32, w=16, len=67) ── */

static void wots_set_be32(uint8_t dst[4], uint32_t v) {
    dst[0] = (uint8_t)((v >> 24) & 0xFF);
    dst[1] = (uint8_t)((v >> 16) & 0xFF);
    dst[2] = (uint8_t)((v >> 8) & 0xFF);
    dst[3] = (uint8_t)(v & 0xFF);
}

static void wots_core_hash(uint8_t domain_tag,
                           const uint8_t key[32],
                           const uint8_t in[32],
                           uint8_t out[32]) {
    uint8_t buf[96];
    memset(buf, 0, 32);
    buf[31] = domain_tag; /* toByte(domain_tag, 32) */
    memcpy(buf + 32, key, 32);
    memcpy(buf + 64, in, 32);
    zcc_sha256(buf, sizeof(buf), out);
    zcc_pqc_secure_zero(buf, sizeof(buf));
}

static void wots_plus_chain(const uint8_t in[32],
                            uint32_t start,
                            uint32_t steps,
                            const uint8_t pub_seed[32],
                            uint8_t adrs[32],
                            uint8_t out[32]) {
    uint8_t tmp[32];
    uint8_t key[32];
    uint8_t bitmask[32];
    memcpy(tmp, in, 32);

    for (uint32_t k = start; k < start + steps; k++) {
        wots_set_be32(adrs + 24, k);
        wots_set_be32(adrs + 28, 0U);
        wots_core_hash(3, pub_seed, adrs, key);     /* PRF(pub_seed, adrs) */
        wots_set_be32(adrs + 28, 1U);
        wots_core_hash(3, pub_seed, adrs, bitmask); /* PRF(pub_seed, adrs) */
        for (int b = 0; b < 32; b++) {
            tmp[b] ^= bitmask[b];
        }
        wots_core_hash(0, key, tmp, tmp);           /* F(key, tmp ^ bm) */
    }
    memcpy(out, tmp, 32);
    zcc_pqc_secure_zero(tmp, sizeof(tmp));
    zcc_pqc_secure_zero(key, sizeof(key));
    zcc_pqc_secure_zero(bitmask, sizeof(bitmask));
}

static void wots_plus_derive_sk(const uint8_t sk_seed[32],
                                const uint8_t base_adrs[32],
                                uint32_t chain_idx,
                                uint8_t sk_out[32]) {
    uint8_t adrs[32];
    memcpy(adrs, base_adrs, 32);
    wots_set_be32(adrs + 20, chain_idx);
    wots_set_be32(adrs + 24, 0U);
    wots_set_be32(adrs + 28, 0U);
    wots_core_hash(3, sk_seed, adrs, sk_out);
}

bool zcc_wots_adrs_is_valid_ots(const uint8_t adrs[32]) {
    if (!adrs) return false;
    /* RFC 8391 Section 2.5: bytes 12..15 encode Type = 0 for OTS hash address */
    return (adrs[12] | adrs[13] | adrs[14] | adrs[15]) == 0U;
}

void zcc_wots_adrs_init_ots(uint8_t adrs[32], uint32_t layer, uint64_t tree, uint32_t ots_index) {
    if (!adrs) return;
    memset(adrs, 0, 32);
    wots_set_be32(adrs + 0, layer);
    wots_set_be32(adrs + 4, (uint32_t)(tree >> 32));
    wots_set_be32(adrs + 8, (uint32_t)(tree & 0xFFFFFFFFULL));
    /* bytes 12..15 = 0 (Type = OTS) */
    wots_set_be32(adrs + 16, ots_index);
}

void zcc_wots_plus_gen_pk(const uint8_t sk_seed[32],
                          const uint8_t pub_seed[32],
                          const uint8_t adrs[32],
                          uint8_t pk_out[WOTS_LEN * WOTS_HASH_SZ]) {
    if (!sk_seed || !pub_seed || !adrs || !pk_out) return;
    if (!zcc_wots_adrs_is_valid_ots(adrs)) {
        memset(pk_out, 0, WOTS_LEN * WOTS_HASH_SZ);
        return;
    }
    uint8_t work_adrs[32];
    uint8_t sk_i[32];
    memcpy(work_adrs, adrs, 32);

    for (uint32_t i = 0; i < WOTS_LEN; i++) {
        wots_plus_derive_sk(sk_seed, adrs, i, sk_i);
        wots_set_be32(work_adrs + 20, i);
        wots_plus_chain(sk_i, 0U, WOTS_W - 1U, pub_seed, work_adrs, pk_out + i * WOTS_HASH_SZ);
    }
    zcc_pqc_secure_zero(sk_i, sizeof(sk_i));
}

void zcc_wots_plus_sign(const uint8_t sk_seed[32],
                        const uint8_t pub_seed[32],
                        const uint8_t adrs[32],
                        const uint8_t digest[32],
                        wots_signature_t *sig) {
    if (!sk_seed || !pub_seed || !adrs || !digest || !sig) return;
    if (!zcc_wots_adrs_is_valid_ots(adrs)) {
        memset(sig, 0, sizeof(*sig));
        return;
    }
    uint8_t chunks[WOTS_LEN];
    uint8_t work_adrs[32];
    uint8_t sk_i[32];
    memcpy(work_adrs, adrs, 32);
    zcc_wots_digest_to_chunks(digest, chunks);

    for (uint32_t i = 0; i < WOTS_LEN; i++) {
        wots_plus_derive_sk(sk_seed, adrs, i, sk_i);
        wots_set_be32(work_adrs + 20, i);
        wots_plus_chain(sk_i, 0U, chunks[i], pub_seed, work_adrs, sig->sig[i]);
    }
    zcc_pqc_secure_zero(chunks, sizeof(chunks));
    zcc_pqc_secure_zero(sk_i, sizeof(sk_i));
}

bool zcc_wots_plus_verify(const wots_signature_t *sig,
                          const uint8_t pub_seed[32],
                          const uint8_t adrs[32],
                          const uint8_t digest[32],
                          const uint8_t pk[WOTS_LEN * WOTS_HASH_SZ]) {
    if (!sig || !pub_seed || !adrs || !digest || !pk) return false;
    if (!zcc_wots_adrs_is_valid_ots(adrs)) return false;
    uint8_t chunks[WOTS_LEN];
    uint8_t work_adrs[32];
    uint8_t cand_pk[WOTS_LEN * WOTS_HASH_SZ];
    memcpy(work_adrs, adrs, 32);
    zcc_wots_digest_to_chunks(digest, chunks);

    for (uint32_t i = 0; i < WOTS_LEN; i++) {
        uint32_t steps_rem = (uint32_t)(WOTS_W - 1) - (uint32_t)chunks[i];
        wots_set_be32(work_adrs + 20, i);
        wots_plus_chain(sig->sig[i], chunks[i], steps_rem, pub_seed, work_adrs, cand_pk + i * WOTS_HASH_SZ);
    }

    uint8_t diff = 0;
    for (size_t i = 0; i < sizeof(cand_pk); i++) {
        diff |= (cand_pk[i] ^ pk[i]);
    }
    zcc_pqc_secure_zero(chunks, sizeof(chunks));
    return (diff == 0);
}

/* ── MNEMOSYNE PQ: Persistent Atomic Single-Use State Guard ── */

#define WOTS_STATE_MAGIC 0x574F5453U /* 'WOTS' */
#define WOTS_STATE_RECORD_LEN 44U

static uint32_t wots_get_be32(const uint8_t src[4]) {
    return ((uint32_t)src[0] << 24) |
           ((uint32_t)src[1] << 16) |
           ((uint32_t)src[2] << 8) |
           ((uint32_t)src[3]);
}

static void wots_state_mac(uint32_t max_slots,
                           uint32_t next_index,
                           const uint8_t pub_seed[32],
                           uint8_t mac_out[32]) {
    uint8_t msg[44];
    wots_set_be32(msg + 0, WOTS_STATE_MAGIC);
    wots_set_be32(msg + 4, max_slots);
    wots_set_be32(msg + 8, next_index);
    memcpy(msg + 12, pub_seed, 32);
    zcc_sha256(msg, sizeof(msg), mac_out);
}

static int wots_state_read_record(const char *path,
                                  uint32_t *out_max_slots,
                                  uint32_t *out_next_index,
                                  const uint8_t pub_seed[32]) {
    FILE *fp = fopen(path, "rb");
    if (!fp) return -1;
    uint8_t rec[WOTS_STATE_RECORD_LEN];
    size_t n = fread(rec, 1, sizeof(rec), fp);
    int extra = fgetc(fp);
    fclose(fp);
    if (n != sizeof(rec) || extra != EOF) return -2;

    if (wots_get_be32(rec + 0) != WOTS_STATE_MAGIC) return -2;
    uint32_t max_slots = wots_get_be32(rec + 4);
    uint32_t next_index = wots_get_be32(rec + 8);
    uint8_t expected_mac[32];
    wots_state_mac(max_slots, next_index, pub_seed, expected_mac);

    uint8_t diff = 0;
    for (int i = 0; i < 32; i++) {
        diff |= (uint8_t)(rec[12 + i] ^ expected_mac[i]);
    }
    if (diff != 0 || next_index > max_slots || max_slots == 0U) return -2;

    *out_max_slots = max_slots;
    *out_next_index = next_index;
    return 0;
}

static int wots_state_write_atomic(const char *path,
                                   uint32_t max_slots,
                                   uint32_t next_index,
                                   const uint8_t pub_seed[32]) {
    char tmp_path[272];
    snprintf(tmp_path, sizeof(tmp_path), "%s.tmp", path);

    uint8_t rec[WOTS_STATE_RECORD_LEN];
    wots_set_be32(rec + 0, WOTS_STATE_MAGIC);
    wots_set_be32(rec + 4, max_slots);
    wots_set_be32(rec + 8, next_index);
    wots_state_mac(max_slots, next_index, pub_seed, rec + 12);

#if defined(_WIN32)
    HANDLE h = CreateFileA(tmp_path, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS,
                           FILE_ATTRIBUTE_NORMAL | FILE_FLAG_WRITE_THROUGH, NULL);
    if (h == INVALID_HANDLE_VALUE) return -1;
    DWORD written = 0;
    BOOL ok = WriteFile(h, rec, (DWORD)sizeof(rec), &written, NULL);
    if (ok && written == sizeof(rec)) ok = FlushFileBuffers(h);
    CloseHandle(h);
    if (!ok || written != sizeof(rec)) {
        DeleteFileA(tmp_path);
        return -1;
    }
    if (!MoveFileExA(tmp_path, path, MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH)) {
        DeleteFileA(tmp_path);
        return -1;
    }
    return 0;
#else
    int fd = open(tmp_path, O_WRONLY | O_CREAT | O_TRUNC | O_CLOEXEC, 0600);
    if (fd < 0) return -1;
    size_t off = 0;
    while (off < sizeof(rec)) {
        ssize_t w = write(fd, rec + off, sizeof(rec) - off);
        if (w <= 0) {
            close(fd);
            unlink(tmp_path);
            return -1;
        }
        off += (size_t)w;
    }
    if (fsync(fd) != 0) {
        close(fd);
        unlink(tmp_path);
        return -1;
    }
    close(fd);
    if (rename(tmp_path, path) != 0) {
        unlink(tmp_path);
        return -1;
    }
    return 0;
#endif
}

static int wots_acquire_lock(const char *state_path, char *lock_path, size_t lock_cap) {
    snprintf(lock_path, lock_cap, "%s.lock", state_path);
#if defined(_WIN32)
    HANDLE h = CreateFileA(lock_path, GENERIC_WRITE, 0, NULL, CREATE_NEW, FILE_ATTRIBUTE_NORMAL, NULL);
    if (h == INVALID_HANDLE_VALUE) return -1;
    CloseHandle(h);
    return 0;
#else
    int fd = open(lock_path, O_CREAT | O_EXCL | O_WRONLY | O_CLOEXEC, 0600);
    if (fd < 0) return -1;
    close(fd);
    return 0;
#endif
}

static void wots_release_lock(const char *lock_path) {
#if defined(_WIN32)
    DeleteFileA(lock_path);
#else
    unlink(lock_path);
#endif
}

int zcc_wots_state_init(wots_stateful_signer_t *st,
                        const char *state_path,
                        uint32_t max_slots,
                        uint32_t layer,
                        uint64_t tree,
                        const uint8_t sk_seed[32],
                        const uint8_t pub_seed[32]) {
    if (!st || !state_path || max_slots == 0U || !sk_seed || !pub_seed) return -1;
    size_t plen = strlen(state_path);
    if (plen == 0U || plen >= sizeof(st->state_path) - 16U) return -1;

    memset(st, 0, sizeof(*st));
    memcpy(st->state_path, state_path, plen + 1U);
    st->max_slots = max_slots;
    st->layer = layer;
    st->tree = tree;
    memcpy(st->sk_seed, sk_seed, 32);
    memcpy(st->pub_seed, pub_seed, 32);

    char lock_path[272];
    if (wots_acquire_lock(st->state_path, lock_path, sizeof(lock_path)) != 0) {
        zcc_pqc_secure_zero(st->sk_seed, sizeof(st->sk_seed));
        return -1;
    }

    FILE *probe = fopen(st->state_path, "rb");
    if (probe) {
        fclose(probe);
        uint32_t disk_max = 0, disk_next = 0;
        if (wots_state_read_record(st->state_path, &disk_max, &disk_next, st->pub_seed) != 0 ||
            disk_max != max_slots) {
            wots_release_lock(lock_path);
            zcc_pqc_secure_zero(st->sk_seed, sizeof(st->sk_seed));
            return -2; /* Corrupted or mismatched state file: fail closed */
        }
        st->next_index = disk_next;
    } else {
        st->next_index = 0;
        if (wots_state_write_atomic(st->state_path, st->max_slots, st->next_index, st->pub_seed) != 0) {
            wots_release_lock(lock_path);
            zcc_pqc_secure_zero(st->sk_seed, sizeof(st->sk_seed));
            return -3;
        }
    }

    wots_release_lock(lock_path);
    if (st->next_index >= st->max_slots) {
        zcc_pqc_secure_zero(st->sk_seed, sizeof(st->sk_seed));
    }
    st->initialized = true;
    return 0;
}

int zcc_wots_state_sign_once(wots_stateful_signer_t *st,
                             const uint8_t digest[32],
                             uint32_t *out_ots_index,
                             wots_signature_t *out_sig) {
    if (!st || !st->initialized || !digest || !out_ots_index || !out_sig) return -1;
    if (st->next_index >= st->max_slots) {
        zcc_pqc_secure_zero(st->sk_seed, sizeof(st->sk_seed));
        return -4; /* Exhausted */
    }

    char lock_path[272];
    if (wots_acquire_lock(st->state_path, lock_path, sizeof(lock_path)) != 0) {
        return -5; /* Concurrent signer lock contention */
    }

    uint32_t disk_max = 0, disk_next = 0;
    if (wots_state_read_record(st->state_path, &disk_max, &disk_next, st->pub_seed) != 0 ||
        disk_max != st->max_slots ||
        disk_next != st->next_index ||
        disk_next >= st->max_slots) {
        wots_release_lock(lock_path);
        zcc_pqc_secure_zero(st->sk_seed, sizeof(st->sk_seed));
        st->initialized = false;
        return -6; /* Rollback/corruption/exhaustion detected */
    }

    uint32_t idx = disk_next;
    uint32_t next = idx + 1U;
    /* Persist state advancement BEFORE releasing signature (crash-safe anti-reuse) */
    if (wots_state_write_atomic(st->state_path, st->max_slots, next, st->pub_seed) != 0) {
        wots_release_lock(lock_path);
        return -7;
    }

    st->next_index = next;
    wots_release_lock(lock_path);

    uint8_t adrs[32];
    zcc_wots_adrs_init_ots(adrs, st->layer, st->tree, idx);
    zcc_wots_plus_sign(st->sk_seed, st->pub_seed, adrs, digest, out_sig);
    *out_ots_index = idx;

    if (st->next_index >= st->max_slots) {
        zcc_pqc_secure_zero(st->sk_seed, sizeof(st->sk_seed));
    }
    return 0;
}

void zcc_wots_state_destroy(wots_stateful_signer_t *st) {
    if (!st) return;
    zcc_pqc_secure_zero(st->sk_seed, sizeof(st->sk_seed));
    zcc_pqc_secure_zero(st->pub_seed, sizeof(st->pub_seed));
    st->initialized = false;
}
