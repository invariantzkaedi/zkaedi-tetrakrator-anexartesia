/* SPDX-License-Identifier: MIT */
#ifndef ZTA_CORE_H
#define ZTA_CORE_H

/**
 * @file zta_core.h
 * @brief Sovereign Zero-Trust Anchor (ZTA-1) Core Engine
 * @details Freestanding, malloc-free C99 post-quantum monotonic epoch verification.
 *          Protects wireless doorbells, access cards, and remotes against Flipper Zero
 *          cloning, replay attacks, amplifier boosting, and RF sniffing.
 *          Integrates IEEE 802.15.4z UWB ToF Distance Bounding, Physical-Layer
 *          Specific Emitter Identification (SEI), IEEE 802.11w PMF BIP MIC,
 *          and Cryptographic FHSS channel hopping.
 */

#include <stdint.h>
#include <stddef.h>
#include <stdbool.h>

#ifdef __cplusplus
extern "C" {
#endif

#define ZTA_HASH_SZ          32
#define ZTA_PREAMBLE         0x5A45  /* 'Z' 'E' in little-endian */
#define ZTA_MAX_REPLAY_GAP   64      /* Max allowable forward epoch skip */

/* Verification Verdicts */
#define ZTA_OK                          0
#define ZTA_ERR_REPLAY_DETECTED         1  /* Candidate epoch <= last_accepted_epoch */
#define ZTA_ERR_HASH_MISMATCH           2  /* H^delta(token) != last_verified_token */
#define ZTA_ERR_GAP_EXCEEDED            3  /* Skipped too many epochs (de-sync) */
#define ZTA_ERR_BAD_PREAMBLE            4  /* Frame sync corrupted */
#define ZTA_ERR_BAD_CRC                 5  /* Packet transmission bit error */
#define ZTA_ERR_TOF_DISTANCE_EXCEEDED   6  /* IEEE 802.15.4z ToF: Relay attack detected (d > max_d) */
#define ZTA_ERR_STS_CORRELATION_FAIL    7  /* IEEE 802.15.4z: Scrambled Timestamp Sequence guess fail */
#define ZTA_ERR_SEI_FINGERPRINT_MISMATCH 8 /* Silicon RF Fingerprint mismatch (CFO/Rise/IQ error) */
#define ZTA_ERR_PMF_MIC_INVALID         9  /* IEEE 802.11w: Management MIC CMAC invalid */
#define ZTA_ERR_PMF_REPLAY_DETECTED     10 /* IEEE 802.11w: Stale IPN packet counter */
#define ZTA_ERR_AOA_SPATIAL_VIOLATION   11 /* PDoA/AoA: Incident wave outside front azimuth corridor */

/* Monotonic Hash Ladder Transmitter State */
typedef struct {
    uint8_t  seed[ZTA_HASH_SZ];      /* Secret entropy root (fused with RF noise) */
    uint8_t  root_anchor[ZTA_HASH_SZ];/* H^K(Seed) anchor known to receiver */
    uint32_t current_epoch;          /* Monotonically increasing counter */
    uint32_t max_depth;              /* Total lifetime epochs (e.g. 50,000) */
} zta_ladder_t;

/* Receiver / Doorbell Chime State */
typedef struct {
    uint32_t device_uuid;            /* Unique hardware pair ID */
    uint32_t last_accepted_epoch;    /* Must advance strictly > last */
    uint8_t  last_verified_token[ZTA_HASH_SZ]; /* Ground truth H^{K - epoch} */
    uint64_t total_verified_count;   /* Count of valid rings/unlocks */
    uint64_t replay_attacks_blocked; /* Intercepted Flipper Zero attempts */
    uint64_t tampering_detected;     /* Invalid hash attempts */
} zta_receiver_state_t;

/* Over-The-Air Wire Frame (Sub-GHz 433.92 MHz / 915 MHz Packet) */
#pragma pack(push, 1)
typedef struct {
    uint16_t preamble;               /* ZTA_PREAMBLE (0x5A45) */
    uint32_t device_uuid;            /* Doorbell / Clicker UUID */
    uint32_t epoch;                  /* Monotonic counter */
    uint8_t  token[ZTA_HASH_SZ];     /* Preimage: H^{K - epoch}(seed) */
    uint16_t action_code;            /* 0x0001 = Ring, 0x0002 = Unlock, 0x0003 = Heartbeat */
    uint16_t crc16;                  /* Frame integrity check */
} zta_wire_packet_t;
#pragma pack(pop)

/* =========================================================================
 * IEEE 802.15.4z Ultra-Wideband (UWB) Time-of-Flight (ToF) Distance Bounding
 * ========================================================================= */
typedef struct {
    uint64_t round_trip_ps;          /* Total round-trip time in picoseconds */
    uint64_t reply_processing_ps;    /* Hardware turnaround delay in picoseconds */
    uint32_t max_allowed_distance_cm;/* Maximum boundary distance (e.g. 200 cm = 2.0 m) */
    uint32_t sts_pulse_matches;      /* Scrambled Timestamp Sequence matching pulses */
    uint32_t sts_pulse_total;        /* Total STS pulses (e.g. 64 or 128) */
} zta_tof_distance_bound_t;

/* =========================================================================
 * Physical-Layer RF Fingerprinting: Specific Emitter Identification (SEI)
 * ========================================================================= */
typedef struct {
    double nominal_freq_hz;          /* Base carrier frequency (e.g. 433920000.0) */
    double measured_cfo_hz;          /* Measured Carrier Frequency Offset */
    double expected_cfo_hz;          /* Profiled hardware crystal offset of paired remote */
    double max_cfo_tolerance_hz;     /* 3-sigma tolerance window (e.g. 150.0 Hz) */

    double measured_rise_time_ns;    /* PA transient ramp envelope (10% to 90%) in ns */
    double expected_rise_time_ns;    /* Profiled hardware PA RC rise time */
    double max_rise_tolerance_ns;    /* Tolerance window (e.g. 25.0 ns) */

    double iq_phase_imbalance_deg;   /* Measured quadrature phase orthogonality error */
    double expected_iq_phase_deg;    /* Profiled hardware I/Q phase error */
    double max_phase_tolerance_deg;  /* Tolerance (e.g. 1.2 deg) */
} zta_sei_fingerprint_t;

/* =========================================================================
 * IEEE 802.11w Protected Management Frames (PMF) BIP Deauth Authenticator
 * ========================================================================= */
#pragma pack(push, 1)
typedef struct {
    uint16_t frame_control;          /* 0x00C0 = Deauthentication Frame */
    uint16_t duration;
    uint8_t  dest_addr[6];           /* Victim client MAC address */
    uint8_t  src_bssid[6];           /* AP BSSID MAC address */
    uint8_t  bssid[6];
    uint16_t seq_ctrl;
    uint16_t reason_code;            /* e.g. 0x0006 = Class 2 frame received */
    /* Management MIC Information Element (MMIE) */
    uint8_t  element_id;             /* 0x4C = MMIE */
    uint8_t  length;                 /* 0x10 = 16 bytes */
    uint16_t key_id;                 /* IGTK Key Identifier */
    uint8_t  ipn[6];                 /* Monotonic Integrity Packet Number (48-bit) */
    uint8_t  mic[8];                 /* AES-128-CMAC 64-bit truncated MIC */
} zta_pmf_deauth_frame_t;
#pragma pack(pop)

/* Standalone SHA-256 (0 libc dependencies, constant time) */
void zta_sha256(const uint8_t *data, size_t len, uint8_t out[ZTA_HASH_SZ]);

/* Constant-time memory comparison to thwart side-channel timing attacks */
int zta_constant_time_memcmp(const void *a, const void *b, size_t len);

/* Compute CRC-16-CCITT across packet body */
uint16_t zta_compute_crc16(const uint8_t *data, size_t len);

/* Initialize a transmitter hash ladder from physical entropy */
void zta_ladder_init(
    zta_ladder_t *ladder,
    const uint8_t initial_seed[ZTA_HASH_SZ],
    uint32_t max_depth
);

/* Absorb physical RF microsecond timing jitter into the ladder seed */
void zta_ladder_absorb_rf_jitter(
    zta_ladder_t *ladder,
    const uint8_t *rf_jitter,
    size_t rf_len
);

/* Compute the one-time token for epoch t: Token = H^{K - t}(Seed) */
void zta_ladder_emit_token(
    const zta_ladder_t *ladder,
    uint32_t epoch,
    uint8_t token_out[ZTA_HASH_SZ]
);

/* Initialize a receiver with an initial anchor token */
void zta_receiver_init(
    zta_receiver_state_t *receiver,
    uint32_t device_uuid,
    uint32_t anchor_epoch,
    const uint8_t anchor_token[ZTA_HASH_SZ]
);

/* Construct a signed wire frame ready for Sub-GHz broadcast */
void zta_packet_seal(
    zta_wire_packet_t *pkt,
    uint32_t device_uuid,
    uint32_t epoch,
    const uint8_t token[ZTA_HASH_SZ],
    uint16_t action_code
);

/**
 * @brief High-assurance Anti-Replay Packet Verifier.
 * @details Verifies that candidate token satisfies:
 *          H^{delta}(candidate_token) == last_verified_token
 *          where delta = (candidate_epoch - last_accepted_epoch).
 * @return ZTA_OK on valid one-time token, or specific error code.
 */
int zta_verify_packet(
    zta_receiver_state_t *receiver,
    const zta_wire_packet_t *pkt
);

/**
 * @brief IEEE 802.15.4z Nanosecond Ultra-Wideband Time-of-Flight Distance Bounding.
 * @details Enforces relativistic physical distance limit using speed of light
 *          c = 299,792,458 m/s. Relays adding > 10 ns processing delay are blocked.
 * @param tof Input parameters (round trip picoseconds, hardware turnaround, max distance).
 * @param out_dist_meters Out parameter for computed distance in meters.
 * @return ZTA_OK if within boundary and STS verified, ZTA_ERR_TOF_DISTANCE_EXCEEDED if relayed.
 */
int zta_tof_verify(
    const zta_tof_distance_bound_t *tof,
    double *out_dist_meters
);

/**
 * @brief Specific Emitter Identification (SEI) Silicon RF Fingerprint Verifier.
 * @details Compares microscopic analog crystal offset, PA rise time, and I/Q imbalance
 *          against the genuine hardware silicon profile. Defeats SDR clones & boosters.
 * @param fp Fingerprint parameters.
 * @return ZTA_OK if silicon signature matches, ZTA_ERR_SEI_FINGERPRINT_MISMATCH if foreign chip.
 */
int zta_sei_verify(
    const zta_sei_fingerprint_t *fp
);

/**
 * @brief Cryptographic Frequency Hopping Spread Spectrum (FHSS) Channel Derivation.
 * @details Keyed epoch hopping: Channel = SHA256(UUID || Epoch || Seed) % NumChannels.
 *          Diverts transmissions across 79 channels; single-frequency jammers fail.
 */
uint32_t zta_fhss_channel_derive(
    uint32_t device_uuid,
    uint32_t epoch,
    const uint8_t seed[ZTA_HASH_SZ],
    uint32_t num_channels
);

/**
 * @brief IEEE 802.11w Protected Management Frame (PMF) Deauthentication Validator.
 * @details Verifies 48-bit monotonic IPN counter and AES-128-CMAC Management MIC.
 *          Rogue Flipper / Deauther frames without valid MIC are discarded immediately.
 */
int zta_pmf_verify_deauth(
    const zta_pmf_deauth_frame_t *frame,
    uint64_t last_ipn,
    const uint8_t igtk[16]
);

/**
 * @brief Phase Difference of Arrival (PDoA) Angle-of-Arrival (AoA) Spatial Barrier.
 * @details Measures incident wavefront phase angle across dual antennas. Rejects
 *          amplifier relay attacks arriving from street or side angles.
 */
int zta_aoa_spatial_verify(
    double measured_phase_diff_rad,
    double max_allowed_azimuth_deg,
    double *out_azimuth_deg
);

#ifdef __cplusplus
}
#endif

#endif /* ZTA_CORE_H */
