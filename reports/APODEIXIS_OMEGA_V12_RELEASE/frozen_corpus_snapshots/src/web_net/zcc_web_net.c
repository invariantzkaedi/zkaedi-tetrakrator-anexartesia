#include "../../include/zcc_web_net.h"

#ifdef ZCC_WASM_SIMD128
void __zcc_wasm_i32x4_splat_mem(void *dst, int val);
void __zcc_wasm_v128_xor_mem(void *dst, const void *a, const void *b);
#endif

/* ================================================================
 * Freestanding Memory & String Primitives (zero libc dependency)
 * ================================================================ */

static void znet_memcpy(void *dst, const void *src, znet_u32 n) {
    znet_u8 *d = (znet_u8 *)dst;
    const znet_u8 *s = (const znet_u8 *)src;
    znet_u32 i;
    for (i = 0; i < n; i++) d[i] = s[i];
}

static void znet_memset(void *dst, int c, znet_u32 n) {
    znet_u8 *d = (znet_u8 *)dst;
    znet_u32 i;
    for (i = 0; i < n; i++) d[i] = (znet_u8)c;
}

static znet_u32 znet_strlen(const char *s) {
    znet_u32 n = 0;
    if (!s) return 0;
    while (s[n] != '\0') n++;
    return n;
}

static char znet_tolower(char c) {
    if (c >= 'A' && c <= 'Z') return (char)(c + ('a' - 'A'));
    return c;
}

static int znet_eq_ci_n(const char *a, znet_u32 alen, const char *b_lit) {
    znet_u32 blen = znet_strlen(b_lit);
    znet_u32 i;
    if (alen != blen) return 0;
    for (i = 0; i < alen; i++) {
        if (znet_tolower(a[i]) != znet_tolower(b_lit[i])) return 0;
    }
    return 1;
}

static int znet_eq_n(const char *a, znet_u32 alen, const char *b_lit) {
    znet_u32 blen = znet_strlen(b_lit);
    znet_u32 i;
    if (alen != blen) return 0;
    for (i = 0; i < alen; i++) {
        if (a[i] != b_lit[i]) return 0;
    }
    return 1;
}

static int znet_contains_ci_n(const char *hay, znet_u32 hlen, const char *needle) {
    znet_u32 nlen = znet_strlen(needle);
    znet_u32 i, j;
    if (nlen == 0U) return 1;
    if (hlen < nlen) return 0;
    for (i = 0; i <= hlen - nlen; i++) {
        int match = 1;
        for (j = 0; j < nlen; j++) {
            if (znet_tolower(hay[i + j]) != znet_tolower(needle[j])) {
                match = 0;
                break;
            }
        }
        if (match) return 1;
    }
    return 0;
}

static znet_u16 znet_rd_u16_le(const znet_u8 *p) {
    return (znet_u16)((znet_u16)p[0] | ((znet_u16)p[1] << 8));
}

static void znet_wr_u16_le(znet_u8 *p, znet_u16 v) {
    p[0] = (znet_u8)(v & 0xFFU);
    p[1] = (znet_u8)((v >> 8) & 0xFFU);
}

static znet_u32 znet_rd_u32_le(const znet_u8 *p) {
    return ((znet_u32)p[0]) | ((znet_u32)p[1] << 8) |
           ((znet_u32)p[2] << 16) | ((znet_u32)p[3] << 24);
}

static void znet_wr_u32_le(znet_u8 *p, znet_u32 v) {
    p[0] = (znet_u8)(v & 0xFFU);
    p[1] = (znet_u8)((v >> 8) & 0xFFU);
    p[2] = (znet_u8)((v >> 16) & 0xFFU);
    p[3] = (znet_u8)((v >> 24) & 0xFFU);
}

static znet_u64 znet_rd_u64_le(const znet_u8 *p) {
    znet_u64 lo = (znet_u64)znet_rd_u32_le(p);
    znet_u64 hi = (znet_u64)znet_rd_u32_le(p + 4);
    return lo | (hi << 32);
}

static void znet_wr_u64_le(znet_u8 *p, znet_u64 v) {
    znet_wr_u32_le(p, (znet_u32)(v & 0xFFFFFFFFULL));
    znet_wr_u32_le(p + 4, (znet_u32)((v >> 32) & 0xFFFFFFFFULL));
}

static znet_u16 znet_rd_u16_be(const znet_u8 *p) {
    return (znet_u16)(((znet_u16)p[0] << 8) | (znet_u16)p[1]);
}

static void znet_wr_u16_be(znet_u8 *p, znet_u16 v) {
    p[0] = (znet_u8)((v >> 8) & 0xFFU);
    p[1] = (znet_u8)(v & 0xFFU);
}

static znet_u64 znet_rd_u64_be(const znet_u8 *p) {
    znet_u64 hi = ((znet_u64)p[0] << 24) | ((znet_u64)p[1] << 16) |
                  ((znet_u64)p[2] << 8)  | ((znet_u64)p[3]);
    znet_u64 lo = ((znet_u64)p[4] << 24) | ((znet_u64)p[5] << 16) |
                  ((znet_u64)p[6] << 8)  | ((znet_u64)p[7]);
    return (hi << 32) | lo;
}

static znet_u64 znet_fnv1a64_bytes(znet_u64 h, const znet_u8 *data, znet_u32 len) {
    znet_u32 i;
    for (i = 0; i < len; i++) {
        h ^= (znet_u64)data[i];
        h *= 1099511628211ULL;
    }
    return h;
}

static int znet_parse_u32_dec(const char *s, znet_u32 len, znet_u32 *out) {
    znet_u32 val = 0;
    znet_u32 i;
    if (!s || len == 0U || !out) return ZNET_ERR_INVAL;
    for (i = 0; i < len; i++) {
        char c = s[i];
        znet_u32 d;
        if (c < '0' || c > '9') return ZNET_ERR_INVAL;
        d = (znet_u32)(c - '0');
        if (val > (0xFFFFFFFFU - d) / 10U) return ZNET_ERR_TOOBIG;
        val = val * 10U + d;
    }
    *out = val;
    return ZNET_OK;
}

static int znet_fmt_u32(znet_u32 v, char *dst, znet_u32 cap, znet_u32 *out_len) {
    char tmp[16];
    znet_u32 n = 0;
    znet_u32 i;
    if (v == 0U) {
        if (cap < 1U) return ZNET_ERR_NOBUFS;
        dst[0] = '0';
        *out_len = 1U;
        return ZNET_OK;
    }
    while (v > 0U && n < 16U) {
        tmp[n++] = (char)('0' + (v % 10U));
        v /= 10U;
    }
    if (cap < n) return ZNET_ERR_NOBUFS;
    for (i = 0; i < n; i++) dst[i] = tmp[n - 1U - i];
    *out_len = n;
    return ZNET_OK;
}

static int znet_append_bytes(char *dst, znet_u32 cap, znet_u32 *pos, const void *src, znet_u32 len) {
    if (*pos > cap || len > cap - *pos) return ZNET_ERR_NOBUFS;
    if (len > 0U) znet_memcpy(dst + *pos, src, len);
    *pos += len;
    return ZNET_OK;
}

static int znet_append_str(char *dst, znet_u32 cap, znet_u32 *pos, const char *s) {
    return znet_append_bytes(dst, cap, pos, s, znet_strlen(s));
}

/* ================================================================
 * 1. Zero-Copy Shared Linear Memory Ring Bridge
 * ================================================================ */

static void znet_ring_write_wrapped(znet_u8 *ring, znet_u32 cap, znet_u32 cursor,
                                    const znet_u8 *src, znet_u32 len) {
    znet_u32 mask = cap - 1U;
    znet_u32 off = cursor & mask;
    znet_u32 first = cap - off;
    if (first >= len) {
        znet_memcpy(ring + off, src, len);
    } else {
        znet_memcpy(ring + off, src, first);
        znet_memcpy(ring, src + first, len - first);
    }
}

static void znet_ring_read_wrapped(const znet_u8 *ring, znet_u32 cap, znet_u32 cursor,
                                   znet_u8 *dst, znet_u32 len) {
    znet_u32 mask = cap - 1U;
    znet_u32 off = cursor & mask;
    znet_u32 first = cap - off;
    if (first >= len) {
        znet_memcpy(dst, ring + off, len);
    } else {
        znet_memcpy(dst, ring + off, first);
        znet_memcpy(dst + first, ring, len - first);
    }
}

int znet_ring_init(znet_shm_ring_hdr_t *hdr, znet_u32 cap_pow2) {
    if (!hdr || cap_pow2 < 16U || (cap_pow2 & (cap_pow2 - 1U)) != 0U) {
        return ZNET_ERR_INVAL;
    }
    hdr->magic = ZNET_RING_MAGIC;
    hdr->version = ZNET_RING_VERSION;
    hdr->capacity = cap_pow2;
    hdr->head = 0U;
    hdr->tail = 0U;
    hdr->seq = 0U;
    hdr->dropped = 0U;
    hdr->flags = znet_ws_using_simd128() ? 2U : 0U;
    znet_memset((znet_u8 *)hdr + 32, 0, cap_pow2);
    return ZNET_OK;
}

znet_u32 znet_ring_avail_read(const znet_shm_ring_hdr_t *hdr) {
    if (!hdr || hdr->magic != ZNET_RING_MAGIC || hdr->capacity < 16U) return 0U;
    return hdr->head - hdr->tail;
}

znet_u32 znet_ring_avail_write(const znet_shm_ring_hdr_t *hdr) {
    znet_u32 used;
    if (!hdr || hdr->magic != ZNET_RING_MAGIC || hdr->capacity < 16U) return 0U;
    used = hdr->head - hdr->tail;
    if (used > hdr->capacity) return 0U;
    return hdr->capacity - used;
}

int znet_ring_push_record(znet_shm_ring_hdr_t *hdr, znet_u16 msg_type, znet_u16 msg_flags,
                          znet_u32 req_id, const void *data, znet_u32 len) {
    znet_u8 rec_hdr[ZNET_RING_REC_HDR_SZ];
    znet_u32 cap;
    znet_u32 used;
    znet_u32 total;
    znet_u8 *ring_buf;
    if (!hdr || hdr->magic != ZNET_RING_MAGIC || hdr->capacity < 16U) return ZNET_ERR_INVAL;
    if (len > 0U && !data) return ZNET_ERR_INVAL;
    cap = hdr->capacity;
    if ((cap & (cap - 1U)) != 0U) return ZNET_ERR_CORRUPT;
    if (len > cap - ZNET_RING_REC_HDR_SZ) {
        hdr->dropped++;
        return ZNET_ERR_TOOBIG;
    }
    total = ZNET_RING_REC_HDR_SZ + len;
    used = hdr->head - hdr->tail;
    if (used > cap || cap - used < total) {
        hdr->dropped++;
        return ZNET_ERR_NOBUFS;
    }
    znet_wr_u16_le(rec_hdr + 0, msg_type);
    znet_wr_u16_le(rec_hdr + 2, msg_flags);
    znet_wr_u32_le(rec_hdr + 4, req_id);
    znet_wr_u32_le(rec_hdr + 8, len);
    ring_buf = (znet_u8 *)hdr + 32;
    znet_ring_write_wrapped(ring_buf, cap, hdr->head, rec_hdr, ZNET_RING_REC_HDR_SZ);
    if (len > 0U) {
        znet_ring_write_wrapped(ring_buf, cap, hdr->head + ZNET_RING_REC_HDR_SZ, (const znet_u8 *)data, len);
    }
    hdr->head += total;
    hdr->seq += 1U;
    return ZNET_OK;
}

int znet_ring_pop_record(znet_shm_ring_hdr_t *hdr, znet_u16 *out_type, znet_u16 *out_flags,
                         znet_u32 *out_req_id, void *out_buf, znet_u32 max_len, znet_u32 *out_len) {
    znet_u8 rec_hdr[ZNET_RING_REC_HDR_SZ];
    znet_u32 cap;
    znet_u32 used;
    znet_u32 rec_len;
    const znet_u8 *ring_buf;
    if (!hdr || hdr->magic != ZNET_RING_MAGIC || hdr->capacity < 16U) return ZNET_ERR_INVAL;
    cap = hdr->capacity;
    if ((cap & (cap - 1U)) != 0U) return ZNET_ERR_CORRUPT;
    used = hdr->head - hdr->tail;
    if (used == 0U) return ZNET_ERR_EMPTY;
    if (used > cap || used < ZNET_RING_REC_HDR_SZ) return ZNET_ERR_CORRUPT;
    ring_buf = (const znet_u8 *)hdr + 32;
    znet_ring_read_wrapped(ring_buf, cap, hdr->tail, rec_hdr, ZNET_RING_REC_HDR_SZ);
    rec_len = znet_rd_u32_le(rec_hdr + 8);
    if (rec_len > used - ZNET_RING_REC_HDR_SZ) return ZNET_ERR_CORRUPT;
    if (rec_len > max_len) return ZNET_ERR_TOOBIG;
    if (rec_len > 0U) {
        if (!out_buf) return ZNET_ERR_INVAL;
        znet_ring_read_wrapped(ring_buf, cap, hdr->tail + ZNET_RING_REC_HDR_SZ, (znet_u8 *)out_buf, rec_len);
    }
    if (out_type) *out_type = znet_rd_u16_le(rec_hdr + 0);
    if (out_flags) *out_flags = znet_rd_u16_le(rec_hdr + 2);
    if (out_req_id) *out_req_id = znet_rd_u32_le(rec_hdr + 4);
    if (out_len) *out_len = rec_len;
    hdr->tail += ZNET_RING_REC_HDR_SZ + rec_len;
    return ZNET_OK;
}

/* ================================================================
 * 3. HTTP/1.1 Protocol Engine (RFC 9112)
 * ================================================================ */

static int znet_http_is_tchar(char c) {
    if ((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9')) return 1;
    switch (c) {
        case '!': case '#': case '$': case '%': case '&': case '\'': case '*':
        case '+': case '-': case '.': case '^': case '_': case '`': case '|': case '~':
            return 1;
        default:
            return 0;
    }
}

static int znet_http_parse_method(const char *s, znet_u32 len) {
    if (znet_eq_n(s, len, "GET")) return ZNET_HTTP_GET;
    if (znet_eq_n(s, len, "POST")) return ZNET_HTTP_POST;
    if (znet_eq_n(s, len, "PUT")) return ZNET_HTTP_PUT;
    if (znet_eq_n(s, len, "DELETE")) return ZNET_HTTP_DELETE;
    if (znet_eq_n(s, len, "HEAD")) return ZNET_HTTP_HEAD;
    if (znet_eq_n(s, len, "OPTIONS")) return ZNET_HTTP_OPTIONS;
    if (znet_eq_n(s, len, "PATCH")) return ZNET_HTTP_PATCH;
    return 0;
}

static int znet_http_find_crlf(const char *buf, znet_u32 start, znet_u32 len, znet_u32 *out_line_end) {
    znet_u32 i;
    for (i = start; i < len; i++) {
        char c = buf[i];
        if (c == '\0') return ZNET_ERR_PROTO;
        if (c == '\r') {
            if (i + 1U >= len) return ZNET_ERR_INCOMPLETE;
            if (buf[i + 1U] != '\n') return ZNET_ERR_SMUGGLING;
            *out_line_end = i;
            return ZNET_OK;
        }
        if (c == '\n') {
            /* Reject bare LF line endings to block HTTP/1.1 desync smuggling */
            return ZNET_ERR_SMUGGLING;
        }
    }
    return ZNET_ERR_INCOMPLETE;
}

static int znet_http_parse_common(const char *buf, znet_u32 len, int expect_response, znet_http_msg_t *out) {
    znet_u32 line_end = 0;
    znet_u32 pos;
    int rc;
    if (!buf || !out) return ZNET_ERR_INVAL;
    znet_memset(out, 0, (znet_u32)sizeof(znet_http_msg_t));
    out->is_response = expect_response ? 1 : 0;

    rc = znet_http_find_crlf(buf, 0U, len, &line_end);
    if (rc != ZNET_OK) return rc;

    if (!expect_response) {
        /* Request-line: METHOD SP target SP HTTP/1.x */
        znet_u32 sp1 = 0U, sp2 = 0U, i;
        while (sp1 < line_end && buf[sp1] != ' ') sp1++;
        if (sp1 == 0U || sp1 >= line_end) return ZNET_ERR_PROTO;
        out->method = znet_http_parse_method(buf, sp1);
        if (out->method == 0) return ZNET_ERR_PROTO;
        sp2 = sp1 + 1U;
        while (sp2 < line_end && buf[sp2] != ' ') {
            unsigned char uc = (unsigned char)buf[sp2];
            if (uc < 0x21U || uc == 0x7FU) return ZNET_ERR_PROTO;
            sp2++;
        }
        if (sp2 <= sp1 + 1U || sp2 >= line_end) return ZNET_ERR_PROTO;
        out->target_off = sp1 + 1U;
        out->target_len = sp2 - out->target_off;
        out->path_len = out->target_len;
        for (i = 0; i < out->target_len; i++) {
            if (buf[out->target_off + i] == '?') {
                out->path_len = i;
                out->query_off = out->target_off + i + 1U;
                out->query_len = out->target_len - i - 1U;
                break;
            }
        }
        if (line_end - (sp2 + 1U) != 8U ||
            !znet_eq_n(buf + sp2 + 1U, 7U, "HTTP/1.") ||
            (buf[line_end - 1U] != '0' && buf[line_end - 1U] != '1')) {
            return ZNET_ERR_PROTO;
        }
        out->minor_version = (int)(buf[line_end - 1U] - '0');
    } else {
        /* Status-line: HTTP/1.x SP 3DIGIT [SP reason] */
        znet_u32 st = 0U;
        if (line_end < 12U || !znet_eq_n(buf, 7U, "HTTP/1.") ||
            (buf[7] != '0' && buf[7] != '1') || buf[8] != ' ') {
            return ZNET_ERR_PROTO;
        }
        out->minor_version = (int)(buf[7] - '0');
        if (znet_parse_u32_dec(buf + 9, 3U, &st) != ZNET_OK || st < 100U || st > 599U) {
            return ZNET_ERR_PROTO;
        }
        out->status_code = (int)st;
        if (line_end > 12U) {
            if (buf[12] != ' ') return ZNET_ERR_PROTO;
            out->reason_off = 13U;
            out->reason_len = line_end - 13U;
        }
    }

    pos = line_end + 2U;
    for (;;) {
        znet_u32 h_end = 0U;
        znet_u32 colon = 0U;
        znet_u32 val_start, val_end, i;
        znet_http_header_t *hdr;
        rc = znet_http_find_crlf(buf, pos, len, &h_end);
        if (rc != ZNET_OK) return rc;
        if (h_end == pos) {
            pos = h_end + 2U;
            break;
        }
        if (out->num_headers >= ZNET_HTTP_MAX_HEADERS) return ZNET_ERR_TOOBIG;
        colon = pos;
        while (colon < h_end && buf[colon] != ':') colon++;
        if (colon == pos || colon >= h_end) return ZNET_ERR_PROTO;
        for (i = pos; i < colon; i++) {
            if (!znet_http_is_tchar(buf[i])) return ZNET_ERR_SMUGGLING;
        }
        val_start = colon + 1U;
        while (val_start < h_end && (buf[val_start] == ' ' || buf[val_start] == '\t')) val_start++;
        val_end = h_end;
        while (val_end > val_start && (buf[val_end - 1U] == ' ' || buf[val_end - 1U] == '\t')) val_end--;

        hdr = &out->headers[out->num_headers++];
        hdr->name_off = pos;
        hdr->name_len = colon - pos;
        hdr->val_off = val_start;
        hdr->val_len = val_end - val_start;

        if (znet_eq_ci_n(buf + hdr->name_off, hdr->name_len, "Content-Length")) {
            znet_u32 parsed_cl = 0U;
            if (out->is_chunked) return ZNET_ERR_SMUGGLING;
            if (znet_parse_u32_dec(buf + hdr->val_off, hdr->val_len, &parsed_cl) != ZNET_OK) {
                return ZNET_ERR_SMUGGLING;
            }
            if (out->has_content_length && out->content_length != parsed_cl) {
                return ZNET_ERR_SMUGGLING;
            }
            out->has_content_length = 1;
            out->content_length = parsed_cl;
        } else if (znet_eq_ci_n(buf + hdr->name_off, hdr->name_len, "Transfer-Encoding")) {
            if (znet_contains_ci_n(buf + hdr->val_off, hdr->val_len, "chunked")) {
                if (out->has_content_length) return ZNET_ERR_SMUGGLING;
                out->is_chunked = 1;
            }
        } else if (znet_eq_ci_n(buf + hdr->name_off, hdr->name_len, "Connection")) {
            if (znet_contains_ci_n(buf + hdr->val_off, hdr->val_len, "close")) {
                out->connection_close = 1;
            }
        }
        pos = h_end + 2U;
    }

    out->header_bytes = pos;
    out->body_off = pos;
    if (out->has_content_length) {
        if (len - pos < out->content_length) return ZNET_ERR_INCOMPLETE;
        out->body_len = out->content_length;
    } else {
        out->body_len = len - pos;
    }
    return ZNET_OK;
}

int znet_http_parse_request(const char *buf, znet_u32 len, znet_http_msg_t *out) {
    return znet_http_parse_common(buf, len, 0, out);
}

int znet_http_parse_response(const char *buf, znet_u32 len, znet_http_msg_t *out) {
    return znet_http_parse_common(buf, len, 1, out);
}

int znet_http_find_header(const char *raw_buf, const znet_http_msg_t *msg,
                          const char *name, const char **out_val, znet_u32 *out_len) {
    znet_u32 nlen;
    int i;
    if (!raw_buf || !msg || !name) return ZNET_ERR_INVAL;
    nlen = znet_strlen(name);
    for (i = 0; i < msg->num_headers; i++) {
        const znet_http_header_t *h = &msg->headers[i];
        znet_u32 j;
        int match = 1;
        if (h->name_len != nlen) continue;
        for (j = 0; j < nlen; j++) {
            if (znet_tolower(raw_buf[h->name_off + j]) != znet_tolower(name[j])) {
                match = 0;
                break;
            }
        }
        if (match) {
            if (out_val) *out_val = raw_buf + h->val_off;
            if (out_len) *out_len = h->val_len;
            return ZNET_OK;
        }
    }
    return ZNET_ERR_NOTFOUND;
}

int znet_http_decode_chunked(const char *chunk_buf, znet_u32 chunk_len,
                             char *out_buf, znet_u32 out_cap, znet_u32 *out_written,
                             znet_u32 *out_consumed) {
    znet_u32 pos = 0U;
    znet_u32 written = 0U;
    if (!chunk_buf || !out_written) return ZNET_ERR_INVAL;
    for (;;) {
        znet_u32 line_end = 0U;
        znet_u32 csize = 0U;
        znet_u32 i;
        int saw_digit = 0;
        int rc = znet_http_find_crlf(chunk_buf, pos, chunk_len, &line_end);
        if (rc != ZNET_OK) return rc;
        for (i = pos; i < line_end; i++) {
            char c = chunk_buf[i];
            znet_u32 d = 0U;
            if (c == ';') break;
            if (c >= '0' && c <= '9') d = (znet_u32)(c - '0');
            else if (c >= 'a' && c <= 'f') d = (znet_u32)(c - 'a' + 10);
            else if (c >= 'A' && c <= 'F') d = (znet_u32)(c - 'A' + 10);
            else return ZNET_ERR_PROTO;
            saw_digit = 1;
            if (csize > (0xFFFFFFFFU - d) >> 4) return ZNET_ERR_TOOBIG;
            csize = (csize << 4) | d;
        }
        if (!saw_digit) return ZNET_ERR_PROTO;
        pos = line_end + 2U;
        if (csize == 0U) {
            /* Consume optional trailers until terminating empty CRLF */
            for (;;) {
                znet_u32 t_start = pos;
                znet_u32 t_end = 0U;
                rc = znet_http_find_crlf(chunk_buf, t_start, chunk_len, &t_end);
                if (rc != ZNET_OK) return rc;
                pos = t_end + 2U;
                if (t_end == t_start) break;
            }
            break;
        }
        if (chunk_len - pos < csize + 2U) return ZNET_ERR_INCOMPLETE;
        if (out_cap - written < csize) return ZNET_ERR_NOBUFS;
        if (out_buf && csize > 0U) znet_memcpy(out_buf + written, chunk_buf + pos, csize);
        written += csize;
        pos += csize;
        if (chunk_buf[pos] != '\r' || chunk_buf[pos + 1U] != '\n') return ZNET_ERR_PROTO;
        pos += 2U;
    }
    *out_written = written;
    if (out_consumed) *out_consumed = pos;
    return ZNET_OK;
}

int znet_http_build_request(char *out_buf, znet_u32 out_cap,
                            const char *method, const char *target, const char *host,
                            const char *extra_headers, const void *body, znet_u32 body_len,
                            znet_u32 *out_len) {
    znet_u32 pos = 0U;
    char cl_buf[16];
    znet_u32 cl_len = 0U;
    if (!out_buf || !method || !target || !out_len) return ZNET_ERR_INVAL;
    if (znet_append_str(out_buf, out_cap, &pos, method) != ZNET_OK) return ZNET_ERR_NOBUFS;
    if (znet_append_str(out_buf, out_cap, &pos, " ") != ZNET_OK) return ZNET_ERR_NOBUFS;
    if (znet_append_str(out_buf, out_cap, &pos, target) != ZNET_OK) return ZNET_ERR_NOBUFS;
    if (znet_append_str(out_buf, out_cap, &pos, " HTTP/1.1\r\n") != ZNET_OK) return ZNET_ERR_NOBUFS;
    if (host && host[0]) {
        if (znet_append_str(out_buf, out_cap, &pos, "Host: ") != ZNET_OK) return ZNET_ERR_NOBUFS;
        if (znet_append_str(out_buf, out_cap, &pos, host) != ZNET_OK) return ZNET_ERR_NOBUFS;
        if (znet_append_str(out_buf, out_cap, &pos, "\r\n") != ZNET_OK) return ZNET_ERR_NOBUFS;
    }
    if (extra_headers && extra_headers[0]) {
        if (znet_append_str(out_buf, out_cap, &pos, extra_headers) != ZNET_OK) return ZNET_ERR_NOBUFS;
    }
    if (body_len > 0U || znet_eq_ci_n(method, znet_strlen(method), "POST") ||
        znet_eq_ci_n(method, znet_strlen(method), "PUT") ||
        znet_eq_ci_n(method, znet_strlen(method), "PATCH")) {
        if (znet_fmt_u32(body_len, cl_buf, (znet_u32)sizeof(cl_buf), &cl_len) != ZNET_OK) return ZNET_ERR_NOBUFS;
        if (znet_append_str(out_buf, out_cap, &pos, "Content-Length: ") != ZNET_OK) return ZNET_ERR_NOBUFS;
        if (znet_append_bytes(out_buf, out_cap, &pos, cl_buf, cl_len) != ZNET_OK) return ZNET_ERR_NOBUFS;
        if (znet_append_str(out_buf, out_cap, &pos, "\r\n") != ZNET_OK) return ZNET_ERR_NOBUFS;
    }
    if (znet_append_str(out_buf, out_cap, &pos, "\r\n") != ZNET_OK) return ZNET_ERR_NOBUFS;
    if (body_len > 0U) {
        if (!body) return ZNET_ERR_INVAL;
        if (znet_append_bytes(out_buf, out_cap, &pos, body, body_len) != ZNET_OK) return ZNET_ERR_NOBUFS;
    }
    if (pos < out_cap) out_buf[pos] = '\0';
    *out_len = pos;
    return ZNET_OK;
}

int znet_http_build_response(char *out_buf, znet_u32 out_cap,
                             int status_code, const char *reason,
                             const char *content_type, const char *extra_headers,
                             const void *body, znet_u32 body_len, znet_u32 *out_len) {
    znet_u32 pos = 0U;
    char st_buf[16];
    char cl_buf[16];
    znet_u32 st_len = 0U, cl_len = 0U;
    if (!out_buf || !out_len || status_code < 100 || status_code > 599) return ZNET_ERR_INVAL;
    if (znet_fmt_u32((znet_u32)status_code, st_buf, (znet_u32)sizeof(st_buf), &st_len) != ZNET_OK) return ZNET_ERR_INVAL;
    if (znet_fmt_u32(body_len, cl_buf, (znet_u32)sizeof(cl_buf), &cl_len) != ZNET_OK) return ZNET_ERR_INVAL;

    if (znet_append_str(out_buf, out_cap, &pos, "HTTP/1.1 ") != ZNET_OK) return ZNET_ERR_NOBUFS;
    if (znet_append_bytes(out_buf, out_cap, &pos, st_buf, st_len) != ZNET_OK) return ZNET_ERR_NOBUFS;
    if (znet_append_str(out_buf, out_cap, &pos, " ") != ZNET_OK) return ZNET_ERR_NOBUFS;
    if (znet_append_str(out_buf, out_cap, &pos, (reason && reason[0]) ? reason : "OK") != ZNET_OK) return ZNET_ERR_NOBUFS;
    if (znet_append_str(out_buf, out_cap, &pos, "\r\n") != ZNET_OK) return ZNET_ERR_NOBUFS;
    if (content_type && content_type[0]) {
        if (znet_append_str(out_buf, out_cap, &pos, "Content-Type: ") != ZNET_OK) return ZNET_ERR_NOBUFS;
        if (znet_append_str(out_buf, out_cap, &pos, content_type) != ZNET_OK) return ZNET_ERR_NOBUFS;
        if (znet_append_str(out_buf, out_cap, &pos, "\r\n") != ZNET_OK) return ZNET_ERR_NOBUFS;
    }
    if (extra_headers && extra_headers[0]) {
        if (znet_append_str(out_buf, out_cap, &pos, extra_headers) != ZNET_OK) return ZNET_ERR_NOBUFS;
    }
    if (status_code != 101 && status_code != 204 && status_code != 304) {
        if (znet_append_str(out_buf, out_cap, &pos, "Content-Length: ") != ZNET_OK) return ZNET_ERR_NOBUFS;
        if (znet_append_bytes(out_buf, out_cap, &pos, cl_buf, cl_len) != ZNET_OK) return ZNET_ERR_NOBUFS;
        if (znet_append_str(out_buf, out_cap, &pos, "\r\n") != ZNET_OK) return ZNET_ERR_NOBUFS;
    }
    if (znet_append_str(out_buf, out_cap, &pos, "\r\n") != ZNET_OK) return ZNET_ERR_NOBUFS;
    if (body_len > 0U) {
        if (!body) return ZNET_ERR_INVAL;
        if (znet_append_bytes(out_buf, out_cap, &pos, body, body_len) != ZNET_OK) return ZNET_ERR_NOBUFS;
    }
    if (pos < out_cap) out_buf[pos] = '\0';
    *out_len = pos;
    return ZNET_OK;
}

int znet_http_build_error_json(char *out_buf, znet_u32 out_cap,
                               int status_code, const char *code_str, const char *message,
                               znet_u32 *out_len) {
    char json_body[256];
    znet_u32 jpos = 0U;
    char st_buf[16];
    znet_u32 st_len = 0U;
    const char *reason = (status_code == 400) ? "Bad Request" :
                         (status_code == 404) ? "Not Found" :
                         (status_code == 405) ? "Method Not Allowed" : "Error";
    if (!out_buf || !out_len || status_code < 400 || status_code > 599) return ZNET_ERR_INVAL;
    if (znet_fmt_u32((znet_u32)status_code, st_buf, (znet_u32)sizeof(st_buf), &st_len) != ZNET_OK) return ZNET_ERR_INVAL;
    if (znet_append_str(json_body, 256U, &jpos, "{\"error\":{\"status\":") != ZNET_OK) return ZNET_ERR_NOBUFS;
    if (znet_append_bytes(json_body, 256U, &jpos, st_buf, st_len) != ZNET_OK) return ZNET_ERR_NOBUFS;
    if (znet_append_str(json_body, 256U, &jpos, ",\"code\":\"") != ZNET_OK) return ZNET_ERR_NOBUFS;
    if (znet_append_str(json_body, 256U, &jpos, code_str ? code_str : "ERR") != ZNET_OK) return ZNET_ERR_NOBUFS;
    if (znet_append_str(json_body, 256U, &jpos, "\",\"message\":\"") != ZNET_OK) return ZNET_ERR_NOBUFS;
    if (znet_append_str(json_body, 256U, &jpos, message ? message : reason) != ZNET_OK) return ZNET_ERR_NOBUFS;
    if (znet_append_str(json_body, 256U, &jpos, "\"}}") != ZNET_OK) return ZNET_ERR_NOBUFS;
    return znet_http_build_response(out_buf, out_cap, status_code, reason,
                                    "application/json", "Connection: close\r\n",
                                    json_body, jpos, out_len);
}

int znet_http_match_route(const char *raw_buf, const znet_http_msg_t *req,
                          const znet_http_route_t *routes, int num_routes,
                          int *out_route_id, znet_u32 *out_param_off, znet_u32 *out_param_len) {
    int i;
    int path_matched_any_method = 0;
    if (!raw_buf || !req || !routes || num_routes < 0 || !out_route_id) return ZNET_ERR_INVAL;
    for (i = 0; i < num_routes; i++) {
        const znet_http_route_t *r = &routes[i];
        const char *pat = r->pattern;
        znet_u32 plen = znet_strlen(pat);
        const char *req_path = raw_buf + req->target_off;
        znet_u32 rlen = req->path_len;
        int matched = 0;
        znet_u32 p_off = 0U, p_len = 0U;
        if (!pat) continue;
        if (plen > 0U && pat[plen - 1U] == '*') {
            znet_u32 pre = plen - 1U;
            if (rlen >= pre) {
                znet_u32 j;
                int eq = 1;
                for (j = 0; j < pre; j++) {
                    if (req_path[j] != pat[j]) { eq = 0; break; }
                }
                if (eq) {
                    matched = 1;
                    p_off = req->target_off + pre;
                    p_len = rlen - pre;
                }
            }
        } else if (plen > 0U) {
            /* Segment-by-segment match supporting :param placeholders */
            znet_u32 pi = 0U, ri = 0U;
            int eq = 1;
            while (pi < plen && ri < rlen) {
                if (pat[pi] == ':') {
                    znet_u32 seg_start = ri;
                    while (pi < plen && pat[pi] != '/') pi++;
                    while (ri < rlen && req_path[ri] != '/') ri++;
                    if (ri == seg_start) { eq = 0; break; }
                    p_off = req->target_off + seg_start;
                    p_len = ri - seg_start;
                } else {
                    if (pat[pi] != req_path[ri]) { eq = 0; break; }
                    pi++;
                    ri++;
                }
            }
            if (eq && pi == plen && ri == rlen) matched = 1;
        } else if (rlen == plen) {
            matched = 1;
        }
        if (matched) {
            path_matched_any_method = 1;
            if (r->method == 0 || r->method == req->method) {
                *out_route_id = r->route_id;
                if (out_param_off) *out_param_off = p_off;
                if (out_param_len) *out_param_len = p_len;
                return ZNET_OK;
            }
        }
    }
    return path_matched_any_method ? 405 : 404;
}

/* ================================================================
 * 4. WebSocket RFC 6455 Engine (+ SHA-1, Base64, SIMD128 Masking)
 * ================================================================ */

int znet_ws_using_simd128(void) {
#ifdef ZCC_WASM_SIMD128
    return 1;
#else
    return 0;
#endif
}

static znet_u32 znet_rotl32(znet_u32 v, int n) {
    return (v << n) | (v >> (32 - n));
}

void znet_sha1(const znet_u8 *data, znet_u32 len, znet_u8 out_digest[20]) {
    znet_u32 h0 = 0x67452301U;
    znet_u32 h1 = 0xEFCDAB89U;
    znet_u32 h2 = 0x98BADCFEU;
    znet_u32 h3 = 0x10325476U;
    znet_u32 h4 = 0xC3D2E1F0U;
    znet_u64 total_bits = (znet_u64)len * 8ULL;
    znet_u32 full_blocks = len / 64U;
    znet_u32 rem = len % 64U;
    znet_u8 tail[128];
    znet_u32 tail_blocks;
    znet_u32 b_idx;

    for (b_idx = 0; b_idx < full_blocks + 2U; b_idx++) {
        const znet_u8 *blk = (const znet_u8 *)0;
        znet_u32 w[80];
        znet_u32 a, b, c, d, e, i;
        if (b_idx < full_blocks) {
            blk = data + b_idx * 64U;
        } else if (b_idx == full_blocks) {
            znet_memset(tail, 0, 128U);
            if (rem > 0U) znet_memcpy(tail, data + full_blocks * 64U, rem);
            tail[rem] = 0x80U;
            tail_blocks = (rem + 9U <= 64U) ? 1U : 2U;
            {
                znet_u32 len_off = tail_blocks * 64U - 8U;
                tail[len_off + 0] = (znet_u8)((total_bits >> 56) & 0xFFU);
                tail[len_off + 1] = (znet_u8)((total_bits >> 48) & 0xFFU);
                tail[len_off + 2] = (znet_u8)((total_bits >> 40) & 0xFFU);
                tail[len_off + 3] = (znet_u8)((total_bits >> 32) & 0xFFU);
                tail[len_off + 4] = (znet_u8)((total_bits >> 24) & 0xFFU);
                tail[len_off + 5] = (znet_u8)((total_bits >> 16) & 0xFFU);
                tail[len_off + 6] = (znet_u8)((total_bits >> 8) & 0xFFU);
                tail[len_off + 7] = (znet_u8)(total_bits & 0xFFU);
            }
            blk = tail;
        } else {
            if (rem + 9U <= 64U) break;
            blk = tail + 64U;
        }

        for (i = 0; i < 16U; i++) {
            w[i] = ((znet_u32)blk[i * 4U] << 24) | ((znet_u32)blk[i * 4U + 1U] << 16) |
                   ((znet_u32)blk[i * 4U + 2U] << 8) | ((znet_u32)blk[i * 4U + 3U]);
        }
        for (i = 16U; i < 80U; i++) {
            w[i] = znet_rotl32(w[i - 3U] ^ w[i - 8U] ^ w[i - 14U] ^ w[i - 16U], 1);
        }

        a = h0; b = h1; c = h2; d = h3; e = h4;
        for (i = 0; i < 80U; i++) {
            znet_u32 f = 0U, k = 0U, temp;
            if (i < 20U) {
                f = (b & c) | ((~b) & d);
                k = 0x5A827999U;
            } else if (i < 40U) {
                f = b ^ c ^ d;
                k = 0x6ED9EBA1U;
            } else if (i < 60U) {
                f = (b & c) | (b & d) | (c & d);
                k = 0x8F1BBCDCU;
            } else {
                f = b ^ c ^ d;
                k = 0xCA62C1D6U;
            }
            temp = znet_rotl32(a, 5) + f + e + k + w[i];
            e = d; d = c; c = znet_rotl32(b, 30); b = a; a = temp;
        }
        h0 += a; h1 += b; h2 += c; h3 += d; h4 += e;
    }

    out_digest[0]  = (znet_u8)(h0 >> 24); out_digest[1]  = (znet_u8)(h0 >> 16);
    out_digest[2]  = (znet_u8)(h0 >> 8);  out_digest[3]  = (znet_u8)(h0);
    out_digest[4]  = (znet_u8)(h1 >> 24); out_digest[5]  = (znet_u8)(h1 >> 16);
    out_digest[6]  = (znet_u8)(h1 >> 8);  out_digest[7]  = (znet_u8)(h1);
    out_digest[8]  = (znet_u8)(h2 >> 24); out_digest[9]  = (znet_u8)(h2 >> 16);
    out_digest[10] = (znet_u8)(h2 >> 8);  out_digest[11] = (znet_u8)(h2);
    out_digest[12] = (znet_u8)(h3 >> 24); out_digest[13] = (znet_u8)(h3 >> 16);
    out_digest[14] = (znet_u8)(h3 >> 8);  out_digest[15] = (znet_u8)(h3);
    out_digest[16] = (znet_u8)(h4 >> 24); out_digest[17] = (znet_u8)(h4 >> 16);
    out_digest[18] = (znet_u8)(h4 >> 8);  out_digest[19] = (znet_u8)(h4);
}

int znet_base64_encode(const znet_u8 *in, znet_u32 len, char *out, znet_u32 out_cap) {
    const char *b64 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    znet_u32 needed = ((len + 2U) / 3U) * 4U;
    znet_u32 i = 0U, o = 0U;
    if (!out || out_cap <= needed) return ZNET_ERR_NOBUFS;
    while (i < len) {
        znet_u32 b0 = in[i++];
        znet_u32 b1 = (i < len) ? in[i++] : 0U;
        znet_u32 b2 = (i < len) ? in[i++] : 0U;
        znet_u32 rem_in = (i - ((i - 1U) / 3U) * 3U);
        znet_u32 triple = (b0 << 16) | (b1 << 8) | b2;
        (void)rem_in;
        out[o++] = b64[(triple >> 18) & 0x3FU];
        out[o++] = b64[(triple >> 12) & 0x3FU];
        out[o++] = b64[(triple >> 6) & 0x3FU];
        out[o++] = b64[triple & 0x3FU];
    }
    if ((len % 3U) == 1U) {
        out[o - 1U] = '=';
        out[o - 2U] = '=';
    } else if ((len % 3U) == 2U) {
        out[o - 1U] = '=';
    }
    out[o] = '\0';
    return (int)o;
}

int znet_ws_compute_accept_key(const char *client_key, znet_u32 key_len, char *out_accept, znet_u32 out_cap) {
    const char *guid = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11";
    znet_u8 combined[128];
    znet_u8 digest[20];
    znet_u32 glen = 36U;
    if (!client_key || key_len == 0U || key_len + glen > (znet_u32)sizeof(combined)) return ZNET_ERR_INVAL;
    znet_memcpy(combined, client_key, key_len);
    znet_memcpy(combined + key_len, guid, glen);
    znet_sha1(combined, key_len + glen, digest);
    return znet_base64_encode(digest, 20U, out_accept, out_cap);
}

int znet_ws_build_handshake_response(const char *raw_req, znet_u32 req_len,
                                     char *out_buf, znet_u32 out_cap, znet_u32 *out_len) {
    znet_http_msg_t req;
    const char *ws_key = (const char *)0;
    const char *upg = (const char *)0;
    const char *conn = (const char *)0;
    znet_u32 klen = 0U, ulen = 0U, clen = 0U;
    char accept[32];
    char hdrs[160];
    znet_u32 hpos = 0U;
    int rc;
    rc = znet_http_parse_request(raw_req, req_len, &req);
    if (rc != ZNET_OK) return rc;
    if (req.method != ZNET_HTTP_GET) return ZNET_ERR_PROTO;
    if (znet_http_find_header(raw_req, &req, "Upgrade", &upg, &ulen) != ZNET_OK ||
        !znet_contains_ci_n(upg, ulen, "websocket")) return ZNET_ERR_PROTO;
    if (znet_http_find_header(raw_req, &req, "Connection", &conn, &clen) != ZNET_OK ||
        !znet_contains_ci_n(conn, clen, "upgrade")) return ZNET_ERR_PROTO;
    if (znet_http_find_header(raw_req, &req, "Sec-WebSocket-Key", &ws_key, &klen) != ZNET_OK) return ZNET_ERR_PROTO;
    if (znet_ws_compute_accept_key(ws_key, klen, accept, (znet_u32)sizeof(accept)) < 0) return ZNET_ERR_INVAL;

    if (znet_append_str(hdrs, (znet_u32)sizeof(hdrs), &hpos, "Upgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: ") != ZNET_OK)
        return ZNET_ERR_NOBUFS;
    if (znet_append_str(hdrs, (znet_u32)sizeof(hdrs), &hpos, accept) != ZNET_OK) return ZNET_ERR_NOBUFS;
    if (znet_append_str(hdrs, (znet_u32)sizeof(hdrs), &hpos, "\r\n") != ZNET_OK) return ZNET_ERR_NOBUFS;
    hdrs[hpos] = '\0';
    return znet_http_build_response(out_buf, out_cap, 101, "Switching Protocols",
                                    (const char *)0, hdrs, (const void *)0, 0U, out_len);
}

void znet_ws_xor_mask(znet_u8 *data, znet_u32 len, const znet_u8 mask[4], znet_u32 mask_offset) {
    znet_u32 off = mask_offset;
    if (!data || !mask || len == 0U) return;
    while (len > 0U && ((off & 3U) != 0U)) {
        *data++ ^= mask[off++ & 3U];
        len--;
    }
#ifdef ZCC_WASM_SIMD128
    if (len >= 16U) {
        znet_u8 mask16[16];
        int mask_word = (int)(((znet_u32)mask[0]) | ((znet_u32)mask[1] << 8) |
                              ((znet_u32)mask[2] << 16) | ((znet_u32)mask[3] << 24));
        __zcc_wasm_i32x4_splat_mem(mask16, mask_word);
        while (len >= 16U) {
            __zcc_wasm_v128_xor_mem(data, data, mask16);
            data += 16U;
            len -= 16U;
        }
    }
#endif
    {
        znet_u32 k = 0U;
        while (k < len) {
            data[k] ^= mask[(off + k) & 3U];
            k++;
        }
    }
}

static int znet_ws_is_valid_opcode(znet_u8 op) {
    return (op == ZNET_WS_OP_CONT || op == ZNET_WS_OP_TEXT || op == ZNET_WS_OP_BIN ||
            op == ZNET_WS_OP_CLOSE || op == ZNET_WS_OP_PING || op == ZNET_WS_OP_PONG);
}

int znet_ws_encode_frame(znet_u8 *out_buf, znet_u32 out_cap,
                         int fin, int opcode, int masked, const znet_u8 mask_key[4],
                         const void *payload, znet_u32 payload_len, znet_u32 *out_len) {
    znet_u32 hdr_sz = 2U;
    znet_u8 b0, b1;
    if (!out_buf || !out_len || !znet_ws_is_valid_opcode((znet_u8)opcode)) return ZNET_ERR_INVAL;
    if ((opcode & 0x8) != 0 && (!fin || payload_len > 125U)) return ZNET_ERR_PROTO;
    if (masked && !mask_key) return ZNET_ERR_INVAL;
    if (payload_len > 0U && !payload) return ZNET_ERR_INVAL;

    if (payload_len >= 65536U) hdr_sz += 8U;
    else if (payload_len >= 126U) hdr_sz += 2U;
    if (masked) hdr_sz += 4U;

    if (out_cap < hdr_sz || out_cap - hdr_sz < payload_len) return ZNET_ERR_NOBUFS;

    b0 = (znet_u8)((fin ? 0x80U : 0U) | ((znet_u32)opcode & 0x0FU));
    b1 = (znet_u8)(masked ? 0x80U : 0U);
    out_buf[0] = b0;

    {
        znet_u32 pos = 2U;
        if (payload_len < 126U) {
            out_buf[1] = (znet_u8)(b1 | payload_len);
        } else if (payload_len <= 0xFFFFU) {
            out_buf[1] = (znet_u8)(b1 | 126U);
            znet_wr_u16_be(out_buf + pos, (znet_u16)payload_len);
            pos += 2U;
        } else {
            out_buf[1] = (znet_u8)(b1 | 127U);
            out_buf[pos + 0] = 0U; out_buf[pos + 1] = 0U;
            out_buf[pos + 2] = 0U; out_buf[pos + 3] = 0U;
            out_buf[pos + 4] = (znet_u8)((payload_len >> 24) & 0xFFU);
            out_buf[pos + 5] = (znet_u8)((payload_len >> 16) & 0xFFU);
            out_buf[pos + 6] = (znet_u8)((payload_len >> 8) & 0xFFU);
            out_buf[pos + 7] = (znet_u8)(payload_len & 0xFFU);
            pos += 8U;
        }
        if (masked) {
            znet_memcpy(out_buf + pos, mask_key, 4U);
            pos += 4U;
        }
        if (payload_len > 0U) {
            znet_memcpy(out_buf + pos, payload, payload_len);
            if (masked) znet_ws_xor_mask(out_buf + pos, payload_len, mask_key, 0U);
        }
        *out_len = pos + payload_len;
    }
    return ZNET_OK;
}

int znet_ws_decode_frame(const znet_u8 *buf, znet_u32 buf_len,
                         znet_ws_frame_t *out_hdr, znet_u8 *out_payload, znet_u32 out_cap) {
    znet_u8 b0, b1, len7, opcode, rsv;
    znet_u32 pos = 2U;
    znet_u64 plen = 0ULL;
    if (!buf || !out_hdr) return ZNET_ERR_INVAL;
    if (buf_len < 2U) return ZNET_ERR_INCOMPLETE;
    znet_memset(out_hdr, 0, (znet_u32)sizeof(znet_ws_frame_t));

    b0 = buf[0];
    b1 = buf[1];
    out_hdr->fin = (znet_u8)((b0 >> 7) & 1U);
    rsv = (znet_u8)((b0 >> 4) & 0x7U);
    opcode = (znet_u8)(b0 & 0x0FU);
    if (rsv != 0U || !znet_ws_is_valid_opcode(opcode)) return ZNET_ERR_PROTO;
    out_hdr->rsv = rsv;
    out_hdr->opcode = opcode;
    out_hdr->masked = (znet_u8)((b1 >> 7) & 1U);
    len7 = (znet_u8)(b1 & 0x7FU);

    if ((opcode & 0x8U) != 0U && (!out_hdr->fin || len7 > 125U)) return ZNET_ERR_PROTO;

    if (len7 < 126U) {
        plen = (znet_u64)len7;
    } else if (len7 == 126U) {
        if (buf_len < 4U) return ZNET_ERR_INCOMPLETE;
        plen = (znet_u64)znet_rd_u16_be(buf + pos);
        if (plen < 126ULL) return ZNET_ERR_PROTO; /* non-minimal encoding */
        pos += 2U;
    } else {
        if (buf_len < 10U) return ZNET_ERR_INCOMPLETE;
        plen = znet_rd_u64_be(buf + pos);
        if ((plen >> 63) != 0ULL || plen < 65536ULL) return ZNET_ERR_PROTO;
        pos += 8U;
    }

    if (out_hdr->masked) {
        if (buf_len - pos < 4U) return ZNET_ERR_INCOMPLETE;
        znet_memcpy(out_hdr->mask_key, buf + pos, 4U);
        pos += 4U;
    }
    if (plen > 0x7FFF0000ULL) return ZNET_ERR_TOOBIG;
    if ((znet_u64)(buf_len - pos) < plen) return ZNET_ERR_INCOMPLETE;

    out_hdr->header_len = pos;
    out_hdr->payload_len = plen;
    out_hdr->total_len = pos + (znet_u32)plen;

    if (plen > 0ULL && out_payload) {
        if (out_cap < (znet_u32)plen) return ZNET_ERR_NOBUFS;
        znet_memcpy(out_payload, buf + pos, (znet_u32)plen);
        if (out_hdr->masked) {
            znet_ws_xor_mask(out_payload, (znet_u32)plen, out_hdr->mask_key, 0U);
        }
    }
    return ZNET_OK;
}

void znet_ws_conn_init(znet_ws_conn_t *conn, int is_server, znet_u32 frag_cap) {
    if (!conn) return;
    znet_memset(conn, 0, (znet_u32)sizeof(znet_ws_conn_t));
    conn->state = ZNET_WS_STATE_OPEN;
    conn->is_server = is_server ? 1 : 0;
    conn->frag_cap = frag_cap;
}

int znet_ws_conn_process_frame(znet_ws_conn_t *conn, const znet_u8 *in_buf, znet_u32 in_len,
                               znet_u8 *frag_buf, znet_u32 *out_consumed,
                               znet_u8 *out_reply_buf, znet_u32 out_reply_cap, znet_u32 *out_reply_len,
                               int *out_event_type, const znet_u8 **out_msg_ptr, znet_u32 *out_msg_len) {
    znet_ws_frame_t hdr;
    int rc;
    znet_u8 ctrl_tmp[128];
    znet_u8 client_mask[4];
    client_mask[0] = 0x5AU; client_mask[1] = 0x43U; client_mask[2] = 0x43U; client_mask[3] = 0x21U;
    if (!conn || !in_buf || !out_consumed || !out_event_type) return ZNET_ERR_INVAL;
    *out_consumed = 0U;
    *out_event_type = 0;
    if (out_reply_len) *out_reply_len = 0U;
    if (out_msg_ptr) *out_msg_ptr = (const znet_u8 *)0;
    if (out_msg_len) *out_msg_len = 0U;

    /* Peek header + decode directly into ctrl_tmp (for control) or frag_buf slot */
    rc = znet_ws_decode_frame(in_buf, in_len, &hdr, (znet_u8 *)0, 0U);
    if (rc != ZNET_OK) return rc;
    *out_consumed = hdr.total_len;

    if (conn->is_server && !hdr.masked) return ZNET_ERR_PROTO;

    if (hdr.opcode == ZNET_WS_OP_PING || hdr.opcode == ZNET_WS_OP_PONG || hdr.opcode == ZNET_WS_OP_CLOSE) {
        rc = znet_ws_decode_frame(in_buf, in_len, &hdr, ctrl_tmp, 125U);
        if (rc != ZNET_OK) return rc;
        if (hdr.opcode == ZNET_WS_OP_PING) {
            conn->ping_count++;
            *out_event_type = (int)ZNET_MSG_WS_PING;
            if (out_reply_buf && out_reply_len) {
                rc = znet_ws_encode_frame(out_reply_buf, out_reply_cap, 1, ZNET_WS_OP_PONG,
                                          conn->is_server ? 0 : 1, client_mask,
                                          ctrl_tmp, (znet_u32)hdr.payload_len, out_reply_len);
                if (rc != ZNET_OK) return rc;
            }
        } else if (hdr.opcode == ZNET_WS_OP_PONG) {
            conn->pong_count++;
            *out_event_type = (int)ZNET_MSG_WS_PONG;
        } else {
            if (hdr.payload_len == 1ULL) return ZNET_ERR_PROTO;
            conn->close_code = (hdr.payload_len >= 2ULL) ? znet_rd_u16_be(ctrl_tmp) : 1005U;
            *out_event_type = (int)ZNET_MSG_WS_CLOSE;
            if (conn->state == ZNET_WS_STATE_OPEN && out_reply_buf && out_reply_len) {
                znet_u8 close_payload[2];
                znet_u16 ccode = (hdr.payload_len >= 2ULL) ? conn->close_code : 1000U;
                znet_wr_u16_be(close_payload, ccode);
                rc = znet_ws_encode_frame(out_reply_buf, out_reply_cap, 1, ZNET_WS_OP_CLOSE,
                                          conn->is_server ? 0 : 1, client_mask,
                                          close_payload, 2U, out_reply_len);
                if (rc != ZNET_OK) return rc;
            }
            conn->state = ZNET_WS_STATE_CLOSED;
        }
        return ZNET_OK;
    }

    if (!frag_buf) return ZNET_ERR_INVAL;
    if (hdr.opcode == ZNET_WS_OP_CONT) {
        if (!conn->frag_active) return ZNET_ERR_PROTO;
    } else {
        if (conn->frag_active) return ZNET_ERR_PROTO;
        conn->frag_active = 1U;
        conn->frag_opcode = hdr.opcode;
        conn->frag_len = 0U;
    }

    if ((znet_u32)hdr.payload_len > conn->frag_cap - conn->frag_len) return ZNET_ERR_NOBUFS;
    if (hdr.payload_len > 0ULL) {
        znet_memcpy(frag_buf + conn->frag_len, in_buf + hdr.header_len, (znet_u32)hdr.payload_len);
        if (hdr.masked) {
            znet_ws_xor_mask(frag_buf + conn->frag_len, (znet_u32)hdr.payload_len, hdr.mask_key, 0U);
        }
        conn->frag_len += (znet_u32)hdr.payload_len;
    }

    if (hdr.fin) {
        conn->frag_active = 0U;
        conn->msg_count++;
        *out_event_type = (conn->frag_opcode == ZNET_WS_OP_TEXT) ? (int)ZNET_MSG_WS_TEXT : (int)ZNET_MSG_WS_BIN;
        if (out_msg_ptr) *out_msg_ptr = frag_buf;
        if (out_msg_len) *out_msg_len = conn->frag_len;
    }
    return ZNET_OK;
}

/* ================================================================
 * 5. Deterministic Network Record/Replay Trace (nettrace_v1)
 * ================================================================ */

static void znet_trace_sync_hdr(znet_trace_t *tr) {
    znet_wr_u32_le(tr->buf + 0, ZNET_TRACE_MAGIC);
    znet_wr_u16_le(tr->buf + 4, ZNET_TRACE_VERSION);
    znet_wr_u16_le(tr->buf + 6, tr->event_count);
    znet_wr_u32_le(tr->buf + 8, 0U);
    znet_wr_u32_le(tr->buf + 12, tr->start_tick_ms);
    znet_wr_u64_le(tr->buf + 16, tr->rolling_fnv64);
}

int znet_trace_init(znet_trace_t *tr, void *backing_buf, znet_u32 cap, znet_u32 start_tick_ms) {
    if (!tr || !backing_buf || cap < ZNET_TRACE_HDR_SZ) return ZNET_ERR_INVAL;
    tr->buf = (znet_u8 *)backing_buf;
    tr->cap = cap;
    tr->write_pos = ZNET_TRACE_HDR_SZ;
    tr->read_pos = ZNET_TRACE_HDR_SZ;
    tr->event_count = 0U;
    tr->start_tick_ms = start_tick_ms;
    tr->rolling_fnv64 = 14695981039346656037ULL;
    znet_trace_sync_hdr(tr);
    return ZNET_OK;
}

int znet_trace_record_event(znet_trace_t *tr, znet_u32 tick_ms, znet_u8 kind, znet_u8 flags,
                            znet_u16 status_or_op, znet_u32 req_id, const void *payload, znet_u32 len) {
    znet_u8 rec_hdr[ZNET_TRACE_EVT_SZ];
    if (!tr || !tr->buf || tr->event_count == 0xFFFFU) return ZNET_ERR_INVAL;
    if (len > 0U && !payload) return ZNET_ERR_INVAL;
    if (len > tr->cap - tr->write_pos || tr->cap - tr->write_pos - len < ZNET_TRACE_EVT_SZ) {
        return ZNET_ERR_NOBUFS;
    }
    znet_wr_u32_le(rec_hdr + 0, tick_ms);
    rec_hdr[4] = kind;
    rec_hdr[5] = flags;
    znet_wr_u16_le(rec_hdr + 6, status_or_op);
    znet_wr_u32_le(rec_hdr + 8, req_id);
    znet_wr_u32_le(rec_hdr + 12, len);

    znet_memcpy(tr->buf + tr->write_pos, rec_hdr, ZNET_TRACE_EVT_SZ);
    tr->rolling_fnv64 = znet_fnv1a64_bytes(tr->rolling_fnv64, rec_hdr, ZNET_TRACE_EVT_SZ);
    tr->write_pos += ZNET_TRACE_EVT_SZ;
    if (len > 0U) {
        znet_memcpy(tr->buf + tr->write_pos, payload, len);
        tr->rolling_fnv64 = znet_fnv1a64_bytes(tr->rolling_fnv64, (const znet_u8 *)payload, len);
        tr->write_pos += len;
    }
    tr->event_count++;
    znet_trace_sync_hdr(tr);
    return ZNET_OK;
}

int znet_trace_attach(znet_trace_t *tr, const void *serialized_buf, znet_u32 len) {
    const znet_u8 *b = (const znet_u8 *)serialized_buf;
    znet_u32 pos = ZNET_TRACE_HDR_SZ;
    znet_u64 digest = 14695981039346656037ULL;
    znet_u16 cnt, i;
    if (!tr || !b || len < ZNET_TRACE_HDR_SZ) return ZNET_ERR_INVAL;
    if (znet_rd_u32_le(b + 0) != ZNET_TRACE_MAGIC || znet_rd_u16_le(b + 4) != ZNET_TRACE_VERSION) {
        return ZNET_ERR_CORRUPT;
    }
    cnt = znet_rd_u16_le(b + 6);
    for (i = 0U; i < cnt; i++) {
        znet_u32 plen;
        if (len - pos < ZNET_TRACE_EVT_SZ) return ZNET_ERR_CORRUPT;
        digest = znet_fnv1a64_bytes(digest, b + pos, ZNET_TRACE_EVT_SZ);
        plen = znet_rd_u32_le(b + pos + 12);
        pos += ZNET_TRACE_EVT_SZ;
        if (len - pos < plen) return ZNET_ERR_CORRUPT;
        if (plen > 0U) digest = znet_fnv1a64_bytes(digest, b + pos, plen);
        pos += plen;
    }
    if (digest != znet_rd_u64_le(b + 16)) return ZNET_ERR_CORRUPT;
    tr->buf = (znet_u8 *)(znet_u32 *)serialized_buf;
    tr->cap = pos;
    tr->write_pos = pos;
    tr->read_pos = ZNET_TRACE_HDR_SZ;
    tr->event_count = cnt;
    tr->start_tick_ms = znet_rd_u32_le(b + 12);
    tr->rolling_fnv64 = digest;
    return ZNET_OK;
}

int znet_trace_next_event(znet_trace_t *tr, znet_trace_evt_t *out_evt, const znet_u8 **out_payload) {
    const znet_u8 *p;
    znet_u32 plen;
    if (!tr || !tr->buf || !out_evt) return ZNET_ERR_INVAL;
    if (tr->read_pos >= tr->write_pos) return ZNET_ERR_EMPTY;
    if (tr->write_pos - tr->read_pos < ZNET_TRACE_EVT_SZ) return ZNET_ERR_CORRUPT;
    p = tr->buf + tr->read_pos;
    out_evt->tick_ms = znet_rd_u32_le(p + 0);
    out_evt->kind = p[4];
    out_evt->flags = p[5];
    out_evt->status_or_op = znet_rd_u16_le(p + 6);
    out_evt->req_id = znet_rd_u32_le(p + 8);
    plen = znet_rd_u32_le(p + 12);
    out_evt->payload_len = plen;
    tr->read_pos += ZNET_TRACE_EVT_SZ;
    if (tr->write_pos - tr->read_pos < plen) return ZNET_ERR_CORRUPT;
    if (out_payload) *out_payload = (plen > 0U) ? (tr->buf + tr->read_pos) : (const znet_u8 *)0;
    tr->read_pos += plen;
    return ZNET_OK;
}

/* ================================================================
 * 6. Sovereign Overlay Mesh & Internet Exit Tunnel (znet_mesh_v1)
 * ================================================================ */

static znet_u32 znet_fnv1a32_bytes(znet_u32 h, const znet_u8 *data, znet_u32 len) {
    znet_u32 i;
    for (i = 0U; i < len; i++) {
        h ^= (znet_u32)data[i];
        h *= 16777619U;
    }
    return h;
}

znet_u64 znet_mesh_node_id_from_vip(znet_u32 vip) {
    znet_u8 b[8];
    b[0] = (znet_u8)(vip >> 24);
    b[1] = (znet_u8)(vip >> 16);
    b[2] = (znet_u8)(vip >> 8);
    b[3] = (znet_u8)(vip);
    b[4] = 0x5AU; /* 'Z' */
    b[5] = 0x43U; /* 'C' */
    b[6] = 0x43U; /* 'C' */
    b[7] = 0x31U; /* '1' */
    return znet_fnv1a64_bytes(14695981039346656037ULL, b, 8U);
}

znet_u32 znet_mesh_xor_bucket(znet_u64 node_a, znet_u64 node_b) {
    znet_u64 d = node_a ^ node_b;
    znet_u32 bit = 64U;
    if (d == 0ULL) return 0U;
    while (bit > 0U && ((d >> (bit - 1U)) & 1ULL) == 0ULL) {
        bit--;
    }
    return bit;
}

int znet_vip_format(znet_u32 vip, char *out, znet_u32 cap, znet_u32 *out_len) {
    znet_u32 pos = 0U;
    int shift;
    if (!out || cap < 16U) return ZNET_ERR_NOBUFS;
    for (shift = 24; shift >= 0; shift -= 8) {
        char num[8];
        znet_u32 nlen = 0U;
        znet_u32 oct = (vip >> shift) & 0xFFU;
        if (znet_fmt_u32(oct, num, 8U, &nlen) != ZNET_OK) return ZNET_ERR_NOBUFS;
        if (znet_append_bytes(out, cap, &pos, num, nlen) != ZNET_OK) return ZNET_ERR_NOBUFS;
        if (shift > 0) {
            if (znet_append_str(out, cap, &pos, ".") != ZNET_OK) return ZNET_ERR_NOBUFS;
        }
    }
    out[pos] = '\0';
    if (out_len) *out_len = pos;
    return ZNET_OK;
}

int znet_vip_parse(const char *str, znet_u32 len, znet_u32 *out_vip) {
    znet_u32 i = 0U, oct = 0U, oct_idx = 0U, digits = 0U, acc = 0U;
    if (!str || len == 0U || !out_vip) return ZNET_ERR_INVAL;
    for (i = 0U; i <= len; i++) {
        char c = (i < len) ? str[i] : '.';
        if (c >= '0' && c <= '9') {
            oct = oct * 10U + (znet_u32)(c - '0');
            digits++;
            if (digits > 3U || oct > 255U) return ZNET_ERR_PROTO;
        } else if (c == '.') {
            if (digits == 0U || oct_idx >= 4U) return ZNET_ERR_PROTO;
            acc = (acc << 8) | (oct & 0xFFU);
            oct = 0U;
            digits = 0U;
            oct_idx++;
        } else {
            return ZNET_ERR_PROTO;
        }
    }
    if (oct_idx != 4U) return ZNET_ERR_PROTO;
    *out_vip = acc;
    return ZNET_OK;
}

void znet_mesh_init(znet_mesh_node_t *node, znet_u32 local_vip, znet_u32 gateway_vip) {
    if (!node) return;
    znet_memset(node, 0, (znet_u32)sizeof(*node));
    node->local_vip = local_vip ? local_vip : ZNET_VIP(10, 204, 1, 2);
    node->gateway_vip = gateway_vip ? gateway_vip : ZNET_VIP_EXIT_GATEWAY;
    node->local_node_id = znet_mesh_node_id_from_vip(node->local_vip);
    (void)znet_mesh_register_dns(node, "exit.zcc", 8U, node->gateway_vip, 3600U);
    (void)znet_mesh_register_dns(node, "dns.zcc", 7U, ZNET_VIP_DNS_CORE, 3600U);
    (void)znet_mesh_register_dns(node, "kernel.zcc", 10U, node->local_vip, 3600U);
    (void)znet_mesh_register_dns(node, "peer.zcc", 8U, ZNET_VIP(10, 204, 1, 3), 3600U);
    (void)znet_mesh_upsert_peer(node, node->gateway_vip, 0xFFFFFFFFU, node->gateway_vip, 1U);
}

int znet_mesh_upsert_peer(znet_mesh_node_t *node, znet_u32 vip, znet_u32 netmask,
                          znet_u32 next_hop_vip, znet_u16 rtt_ms) {
    int i;
    if (!node || vip == 0U) return ZNET_ERR_INVAL;
    if (netmask == 0U) netmask = 0xFFFFFFFFU;
    if (next_hop_vip == 0U) next_hop_vip = vip;
    for (i = 0; i < node->peer_count; i++) {
        if (node->peers[i].vip == vip && node->peers[i].netmask == netmask) {
            node->peers[i].next_hop_vip = next_hop_vip;
            node->peers[i].rtt_ms = rtt_ms;
            node->peers[i].alive = 1U;
            return ZNET_OK;
        }
    }
    if (node->peer_count >= ZNET_MESH_MAX_PEERS) return ZNET_ERR_NOBUFS;
    i = node->peer_count++;
    node->peers[i].vip = vip;
    node->peers[i].netmask = netmask;
    node->peers[i].next_hop_vip = next_hop_vip;
    node->peers[i].node_id = znet_mesh_node_id_from_vip(vip);
    node->peers[i].rtt_ms = rtt_ms;
    node->peers[i].alive = 1U;
    node->peers[i].reserved = 0U;
    return ZNET_OK;
}

int znet_mesh_register_dns(znet_mesh_node_t *node, const char *host, znet_u32 host_len,
                           znet_u32 vip, znet_u32 ttl_s) {
    int i;
    znet_u32 k;
    if (!node || !host || host_len == 0U || host_len >= 64U || vip == 0U) return ZNET_ERR_INVAL;
    for (i = 0; i < node->dns_count; i++) {
        if (znet_eq_ci_n(host, host_len, node->dns[i].host)) {
            node->dns[i].vip = vip;
            node->dns[i].ttl_s = ttl_s;
            return ZNET_OK;
        }
    }
    if (node->dns_count >= ZNET_MESH_MAX_DNS) return ZNET_ERR_NOBUFS;
    i = node->dns_count++;
    for (k = 0U; k < host_len; k++) {
        char c = host[k];
        if (c >= 'A' && c <= 'Z') c = (char)(c + ('a' - 'A'));
        node->dns[i].host[k] = c;
    }
    node->dns[i].host[host_len] = '\0';
    node->dns[i].vip = vip;
    node->dns[i].ttl_s = ttl_s;
    return ZNET_OK;
}

int znet_mesh_resolve_dns(const znet_mesh_node_t *node, const char *host, znet_u32 host_len,
                          znet_u32 *out_vip) {
    int i;
    znet_u32 parsed_ip = 0U;
    if (!node || !host || host_len == 0U || !out_vip) return ZNET_ERR_INVAL;
    if (znet_vip_parse(host, host_len, &parsed_ip) == ZNET_OK) {
        *out_vip = parsed_ip;
        return ZNET_OK;
    }
    for (i = 0; i < node->dns_count; i++) {
        if (znet_eq_ci_n(host, host_len, node->dns[i].host)) {
            *out_vip = node->dns[i].vip;
            return ZNET_OK;
        }
    }
    return ZNET_ERR_PROTO;
}

static znet_u32 znet_popcount_u32(znet_u32 v) {
    znet_u32 c = 0U;
    while (v != 0U) {
        c += (v & 1U);
        v >>= 1;
    }
    return c;
}

int znet_mesh_route_lookup(znet_mesh_node_t *node, znet_u32 dst_vip,
                           znet_u32 *out_next_hop, int *out_action) {
    int i;
    int best_idx = -1;
    znet_u32 best_plen = 0U;
    znet_u64 dst_id;
    znet_u64 best_xor = ~0ULL;

    if (!node || dst_vip == 0U) return ZNET_ERR_INVAL;
    if (dst_vip == node->local_vip) {
        if (out_next_hop) *out_next_hop = node->local_vip;
        if (out_action) *out_action = ZNET_ROUTE_LOCAL;
        return ZNET_OK;
    }
    if (dst_vip == node->gateway_vip) {
        if (out_next_hop) *out_next_hop = node->gateway_vip;
        if (out_action) *out_action = ZNET_ROUTE_EXIT_GATEWAY;
        return ZNET_OK;
    }

    dst_id = znet_mesh_node_id_from_vip(dst_vip);
    for (i = 0; i < node->peer_count; i++) {
        znet_u32 mask = node->peers[i].netmask;
        if (!node->peers[i].alive) continue;
        if (node->peers[i].vip == node->gateway_vip && mask == 0xFFFFFFFFU && dst_vip != node->gateway_vip) {
            continue;
        }
        if ((dst_vip & mask) == (node->peers[i].vip & mask)) {
            znet_u32 plen = znet_popcount_u32(mask);
            znet_u64 xdist = node->peers[i].node_id ^ dst_id;
            if (best_idx < 0 || plen > best_plen || (plen == best_plen && xdist < best_xor)) {
                best_idx = i;
                best_plen = plen;
                best_xor = xdist;
            }
        }
    }

    if (best_idx >= 0) {
        if (out_next_hop) *out_next_hop = node->peers[best_idx].next_hop_vip;
        if (out_action) *out_action = ZNET_ROUTE_PEER;
        return ZNET_OK;
    }

    if (node->gateway_vip != 0U) {
        if (out_next_hop) *out_next_hop = node->gateway_vip;
        if (out_action) *out_action = ZNET_ROUTE_EXIT_GATEWAY;
        return ZNET_OK;
    }

    if (out_next_hop) *out_next_hop = 0U;
    if (out_action) *out_action = ZNET_ROUTE_DROP;
    return ZNET_ERR_PROTO;
}

int znet_mesh_encode_packet(znet_u8 *out_buf, znet_u32 out_cap,
                            znet_u8 ttl, znet_u8 proto, znet_u8 flags,
                            znet_u32 src_vip, znet_u32 dst_vip, znet_u32 seq,
                            const void *payload, znet_u32 payload_len, znet_u32 *out_len) {
    znet_u32 csum;
    if (!out_buf || (payload_len > 0U && !payload)) return ZNET_ERR_INVAL;
    if (ttl == 0U) return ZNET_ERR_PROTO;
    if (payload_len > out_cap || out_cap - payload_len < ZNET_MESH_HDR_SZ) return ZNET_ERR_NOBUFS;

    znet_wr_u32_le(out_buf + 0, ZNET_MESH_MAGIC);
    out_buf[4] = ZNET_MESH_VERSION;
    out_buf[5] = ttl;
    out_buf[6] = proto;
    out_buf[7] = flags;
    znet_wr_u32_le(out_buf + 8, src_vip);
    znet_wr_u32_le(out_buf + 12, dst_vip);
    znet_wr_u32_le(out_buf + 16, seq);
    znet_wr_u32_le(out_buf + 20, payload_len);

    if (payload_len > 0U) {
        znet_memcpy(out_buf + ZNET_MESH_HDR_SZ, payload, payload_len);
    }
    csum = znet_fnv1a32_bytes(2166136261U, out_buf, 24U);
    if (payload_len > 0U) {
        csum = znet_fnv1a32_bytes(csum, out_buf + ZNET_MESH_HDR_SZ, payload_len);
    }
    znet_wr_u32_le(out_buf + 24, csum);
    if (out_len) *out_len = ZNET_MESH_HDR_SZ + payload_len;
    return ZNET_OK;
}

int znet_mesh_decode_packet(const znet_u8 *buf, znet_u32 buf_len,
                            znet_mesh_pkt_hdr_t *out_hdr, const znet_u8 **out_payload) {
    znet_u32 plen, expected_csum, actual_csum;
    if (!buf || !out_hdr) return ZNET_ERR_INVAL;
    if (buf_len < ZNET_MESH_HDR_SZ) return ZNET_ERR_INCOMPLETE;
    if (znet_rd_u32_le(buf + 0) != ZNET_MESH_MAGIC || buf[4] != ZNET_MESH_VERSION) {
        return ZNET_ERR_PROTO;
    }
    plen = znet_rd_u32_le(buf + 20);
    if (buf_len - ZNET_MESH_HDR_SZ < plen) return ZNET_ERR_INCOMPLETE;

    expected_csum = znet_rd_u32_le(buf + 24);
    actual_csum = znet_fnv1a32_bytes(2166136261U, buf, 24U);
    if (plen > 0U) {
        actual_csum = znet_fnv1a32_bytes(actual_csum, buf + ZNET_MESH_HDR_SZ, plen);
    }
    if (expected_csum != actual_csum) return ZNET_ERR_CORRUPT;
    if (buf[5] == 0U) return ZNET_ERR_PROTO;

    out_hdr->version = buf[4];
    out_hdr->ttl = buf[5];
    out_hdr->proto = buf[6];
    out_hdr->flags = buf[7];
    out_hdr->src_vip = znet_rd_u32_le(buf + 8);
    out_hdr->dst_vip = znet_rd_u32_le(buf + 12);
    out_hdr->seq = znet_rd_u32_le(buf + 16);
    out_hdr->payload_len = plen;
    out_hdr->checksum = expected_csum;
    if (out_payload) {
        *out_payload = (plen > 0U) ? (buf + ZNET_MESH_HDR_SZ) : (const znet_u8 *)0;
    }
    return ZNET_OK;
}

int znet_mesh_process_packet(znet_mesh_node_t *node, const znet_u8 *in_buf, znet_u32 in_len,
                             znet_u8 *out_reply_buf, znet_u32 out_reply_cap, znet_u32 *out_reply_len,
                             znet_u32 *out_next_hop_vip, int *out_action) {
    znet_mesh_pkt_hdr_t hdr;
    const znet_u8 *pay = (const znet_u8 *)0;
    znet_u32 next_hop = 0U;
    int action = ZNET_ROUTE_DROP;
    int rc;

    if (!node || !in_buf) return ZNET_ERR_INVAL;
    if (out_reply_len) *out_reply_len = 0U;
    if (out_next_hop_vip) *out_next_hop_vip = 0U;
    if (out_action) *out_action = ZNET_ROUTE_DROP;

    rc = znet_mesh_decode_packet(in_buf, in_len, &hdr, &pay);
    if (rc != ZNET_OK) {
        node->dropped_packets++;
        return rc;
    }

    /* Bogon / Multicast / Broadcast Source VIP Ingress Filter */
    if (hdr.src_vip == 0U || (hdr.src_vip >> 24) >= 224U || (hdr.src_vip & 0xFFU) == 255U) {
        node->dropped_packets++;
        return ZNET_ERR_POLICY;
    }

    /* RFC 6479 64-Packet Sliding Anti-Replay Window (when seq != 0) */
    if (hdr.seq != 0U) {
        if (!node->replay_init) {
            node->replay_init = 1U;
            node->replay_max_seq = hdr.seq;
            node->replay_bitmap = 1ULL;
        } else if (hdr.seq > node->replay_max_seq) {
            znet_u32 diff = hdr.seq - node->replay_max_seq;
            if (diff >= 64U) {
                node->replay_bitmap = 1ULL;
            } else {
                node->replay_bitmap = (node->replay_bitmap << diff) | 1ULL;
            }
            node->replay_max_seq = hdr.seq;
        } else {
            znet_u32 diff = node->replay_max_seq - hdr.seq;
            if (diff >= 64U || ((node->replay_bitmap >> diff) & 1ULL) != 0ULL) {
                node->replay_drops++;
                node->dropped_packets++;
                return ZNET_ERR_POLICY;
            }
            node->replay_bitmap |= (1ULL << diff);
        }
    }

    node->rx_packets++;

    /* Local DNS service interception */
    if (hdr.proto == ZNET_PROTO_DNS_QUERY &&
        (hdr.dst_vip == node->local_vip || hdr.dst_vip == ZNET_VIP_DNS_CORE)) {
        znet_u32 resolved = 0U;
        if (pay && hdr.payload_len > 0U &&
            znet_mesh_resolve_dns(node, (const char *)pay, hdr.payload_len, &resolved) == ZNET_OK) {
            znet_u8 ans_pay[24];
            char ip_txt[20];
            znet_u32 ip_len = 0U;
            znet_wr_u32_le(ans_pay + 0, resolved);
            (void)znet_vip_format(resolved, ip_txt, 20U, &ip_len);
            if (ip_len > 0U && ip_len <= 16U) {
                znet_memcpy(ans_pay + 4, ip_txt, ip_len);
            }
            if (out_reply_buf && out_reply_len) {
                rc = znet_mesh_encode_packet(out_reply_buf, out_reply_cap,
                                             ZNET_MESH_DEFAULT_TTL, ZNET_PROTO_DNS_ANSWER, 0U,
                                             hdr.dst_vip, hdr.src_vip, hdr.seq,
                                             ans_pay, 4U + ip_len, out_reply_len);
                if (rc == ZNET_OK) node->tx_packets++;
            }
            if (out_next_hop_vip) *out_next_hop_vip = hdr.src_vip;
            if (out_action) *out_action = ZNET_ROUTE_LOCAL;
            return ZNET_OK;
        }
    }

    if (hdr.dst_vip == node->local_vip ||
        (hdr.proto == ZNET_PROTO_AEAD_P2P && hdr.dst_vip == ZNET_VIP(10, 204, 255, 255))) {
        if (out_next_hop_vip) *out_next_hop_vip = node->local_vip;
        if (out_action) *out_action = ZNET_ROUTE_LOCAL;
        if (hdr.proto == ZNET_PROTO_ICMP_PING && out_reply_buf && out_reply_len) {
            rc = znet_mesh_encode_packet(out_reply_buf, out_reply_cap,
                                         ZNET_MESH_DEFAULT_TTL, ZNET_PROTO_ICMP_PONG, 0U,
                                         node->local_vip, hdr.src_vip, hdr.seq,
                                         pay, hdr.payload_len, out_reply_len);
            if (rc != ZNET_OK) return rc;
            node->tx_packets++;
            if (out_next_hop_vip) *out_next_hop_vip = hdr.src_vip;
        } else if (hdr.proto == ZNET_PROTO_AEAD_P2P && out_reply_buf && out_reply_len &&
                   pay && hdr.payload_len <= out_reply_cap) {
            znet_memcpy(out_reply_buf, pay, hdr.payload_len);
            *out_reply_len = hdr.payload_len;
        }
        return ZNET_OK;
    }

    /* Forwarding path: require TTL > 1 so decremented TTL >= 1 */
    if (hdr.ttl <= 1U) {
        node->dropped_packets++;
        return ZNET_ERR_PROTO;
    }

    rc = znet_mesh_route_lookup(node, hdr.dst_vip, &next_hop, &action);
    if (rc != ZNET_OK || action == ZNET_ROUTE_DROP) {
        node->dropped_packets++;
        return ZNET_ERR_PROTO;
    }

    if (out_reply_buf && out_reply_len) {
        znet_u8 new_flags = hdr.flags;
        if (action == ZNET_ROUTE_EXIT_GATEWAY) {
            new_flags = (znet_u8)(new_flags | ZNET_MESH_FLAG_EXIT_TUNNEL);
            node->exit_routed_packets++;
        }
        rc = znet_mesh_encode_packet(out_reply_buf, out_reply_cap,
                                     (znet_u8)(hdr.ttl - 1U), hdr.proto, new_flags,
                                     hdr.src_vip, hdr.dst_vip, hdr.seq,
                                     pay, hdr.payload_len, out_reply_len);
        if (rc != ZNET_OK) return rc;
        node->forwarded_packets++;
    }
    if (out_next_hop_vip) *out_next_hop_vip = next_hop;
    if (out_action) *out_action = action;
    return ZNET_OK;
}

/* ================================================================
 * 7. Memory-Growth-Safe Buffer Leasing (znet_lease_v1)
 * ================================================================ */
void znet_lease_init(znet_lease_table_t *tbl, znet_u32 initial_pages) {
    int i;
    if (!tbl) return;
    znet_memset(tbl, 0, sizeof(*tbl));
    tbl->wasm_pages = initial_pages ? initial_pages : 2U;
    tbl->grow_epoch = 1U;
    for (i = 0; i < ZNET_LEASE_MAX_SLOTS; i++) {
        tbl->slots[i].gen = 1U;
    }
}

znet_u32 znet_lease_acquire(znet_lease_table_t *tbl, znet_u32 offset, znet_u32 length, znet_u32 owner_tag) {
    int i;
    znet_u64 max_addr;
    if (!tbl || length == 0U) return 0U;
    /* Reserve WASI scratch region [0, ZNET_WASI_SCRATCH_END) (protects addresses 512, 540, etc.) */
    if (offset < ZNET_WASI_SCRATCH_END) {
        tbl->stale_rejects++;
        return 0U;
    }
    max_addr = (znet_u64)tbl->wasm_pages * 65536ULL;
    if ((znet_u64)offset + (znet_u64)length > max_addr) {
        tbl->stale_rejects++;
        return 0U;
    }

    /* Fail-closed overlap guard across all active in-use leases */
    for (i = 0; i < ZNET_LEASE_MAX_SLOTS; i++) {
        if (tbl->slots[i].in_use) {
            znet_u64 a0 = (znet_u64)offset;
            znet_u64 a1 = a0 + (znet_u64)length;
            znet_u64 b0 = (znet_u64)tbl->slots[i].offset;
            znet_u64 b1 = b0 + (znet_u64)tbl->slots[i].length;
            if (a0 < b1 && b0 < a1) {
                tbl->stale_rejects++;
                return 0U;
            }
        }
    }

    for (i = 0; i < ZNET_LEASE_MAX_SLOTS; i++) {
        if (!tbl->slots[i].in_use) {
            znet_u16 gen = tbl->slots[i].gen;
            if (gen == 0U) gen = 1U;
            tbl->slots[i].in_use = 1U;
            tbl->slots[i].offset = offset;
            tbl->slots[i].length = length;
            tbl->slots[i].owner_tag = owner_tag;
            tbl->slots[i].gen = gen;
            tbl->slots[i].grow_epoch = tbl->grow_epoch;
            tbl->active_count++;
            tbl->total_acquired++;
            return ((znet_u32)gen << 16) | (znet_u32)(i + 1);
        }
    }
    return 0U;
}

int znet_lease_validate(znet_lease_table_t *tbl, znet_u32 handle, znet_u32 *out_offset, znet_u32 *out_len) {
    znet_u32 slot_idx;
    znet_u16 gen;
    znet_lease_slot_t *s;
    if (!tbl || handle == 0U) return ZNET_ERR_INVAL;
    slot_idx = (handle & 0xFFFFU);
    gen = (znet_u16)((handle >> 16) & 0xFFFFU);
    if (slot_idx < 1U || slot_idx > (znet_u32)ZNET_LEASE_MAX_SLOTS) return ZNET_ERR_INVAL;
    s = &tbl->slots[slot_idx - 1U];
    if (!s->in_use || s->gen != gen) {
        tbl->stale_rejects++;
        return ZNET_ERR_STALE_LEASE;
    }
    if (s->grow_epoch != tbl->grow_epoch) {
        tbl->stale_rejects++;
        return ZNET_ERR_STALE_LEASE;
    }
    if (out_offset) *out_offset = s->offset;
    if (out_len) *out_len = s->length;
    return ZNET_OK;
}

int znet_lease_rebind(znet_lease_table_t *tbl, znet_u32 handle) {
    znet_u32 slot_idx;
    znet_u16 gen;
    znet_lease_slot_t *s;
    if (!tbl || handle == 0U) return ZNET_ERR_INVAL;
    slot_idx = (handle & 0xFFFFU);
    gen = (znet_u16)((handle >> 16) & 0xFFFFU);
    if (slot_idx < 1U || slot_idx > (znet_u32)ZNET_LEASE_MAX_SLOTS) return ZNET_ERR_INVAL;
    s = &tbl->slots[slot_idx - 1U];
    if (!s->in_use || s->gen != gen) return ZNET_ERR_STALE_LEASE;
    s->grow_epoch = tbl->grow_epoch;
    return ZNET_OK;
}

int znet_lease_release(znet_lease_table_t *tbl, znet_u32 handle) {
    znet_u32 slot_idx;
    znet_u16 gen;
    znet_lease_slot_t *s;
    if (!tbl || handle == 0U) return ZNET_ERR_INVAL;
    slot_idx = (handle & 0xFFFFU);
    gen = (znet_u16)((handle >> 16) & 0xFFFFU);
    if (slot_idx < 1U || slot_idx > (znet_u32)ZNET_LEASE_MAX_SLOTS) return ZNET_ERR_INVAL;
    s = &tbl->slots[slot_idx - 1U];
    if (!s->in_use || s->gen != gen) {
        tbl->stale_rejects++;
        return ZNET_ERR_STALE_LEASE;
    }
    s->in_use = 0U;
    s->gen = (znet_u16)((s->gen + 1U) & 0xFFFFU);
    if (s->gen == 0U) s->gen = 1U;
    if (tbl->active_count > 0U) tbl->active_count--;
    return ZNET_OK;
}

znet_u32 znet_lease_notify_grow(znet_lease_table_t *tbl, znet_u32 delta_pages) {
    if (!tbl) return 0U;
    if (delta_pages > 0U) {
        tbl->wasm_pages += delta_pages;
        tbl->grow_epoch = (znet_u16)((tbl->grow_epoch + 1U) & 0xFFFFU);
        if (tbl->grow_epoch == 0U) tbl->grow_epoch = 1U;
    }
    return tbl->wasm_pages;
}

/* ================================================================
 * 8. Adaptive WebSocket Backpressure Controller (znet_ws_bq_v1)
 * ================================================================ */
int znet_bq_init(znet_ws_bq_t *bq, znet_u32 low_water, znet_u32 high_water, znet_u32 max_bytes, int policy) {
    if (!bq || low_water == 0U || high_water < low_water || max_bytes < high_water) return ZNET_ERR_INVAL;
    if (policy < ZNET_BQ_POLICY_PAUSE || policy > ZNET_BQ_POLICY_DROP_HEAD) return ZNET_ERR_INVAL;
    znet_memset(bq, 0, sizeof(*bq));
    bq->low_water_bytes = low_water;
    bq->high_water_bytes = high_water;
    bq->max_bytes = max_bytes;
    bq->overflow_policy = policy;
    bq->state = ZNET_BQ_STATE_FLOWING;
    return ZNET_OK;
}

int znet_bq_enqueue(znet_ws_bq_t *bq, znet_u32 msg_bytes) {
    if (!bq || msg_bytes == 0U || msg_bytes > bq->max_bytes) return ZNET_ERR_INVAL;

    if (bq->count >= ZNET_BQ_MAX_SLOTS || bq->queued_bytes + msg_bytes > bq->max_bytes) {
        if (bq->overflow_policy == ZNET_BQ_POLICY_PAUSE) {
            bq->state = ZNET_BQ_STATE_HIGH_WATER;
            return ZNET_ERR_BACKPRESSURE;
        }
        if (bq->overflow_policy == ZNET_BQ_POLICY_DROP_TAIL) {
            bq->dropped_msgs++;
            bq->dropped_bytes += msg_bytes;
            bq->state = ZNET_BQ_STATE_DROPPING;
            return ZNET_ERR_NOBUFS;
        }
        /* ZNET_BQ_POLICY_DROP_HEAD: evict oldest until room */
        while (bq->count > 0 && (bq->count >= ZNET_BQ_MAX_SLOTS || bq->queued_bytes + msg_bytes > bq->max_bytes)) {
            znet_u32 old_b = bq->slot_bytes[bq->head];
            bq->head = (bq->head + 1) % ZNET_BQ_MAX_SLOTS;
            bq->count--;
            if (bq->queued_bytes >= old_b) bq->queued_bytes -= old_b;
            else bq->queued_bytes = 0U;
            bq->dropped_msgs++;
            bq->dropped_bytes += old_b;
        }
    }

    bq->slot_bytes[bq->tail] = msg_bytes;
    bq->tail = (bq->tail + 1) % ZNET_BQ_MAX_SLOTS;
    bq->count++;
    bq->queued_bytes += msg_bytes;

    if (bq->queued_bytes >= bq->high_water_bytes) {
        if (bq->state != ZNET_BQ_STATE_HIGH_WATER) bq->high_water_events++;
        bq->state = ZNET_BQ_STATE_HIGH_WATER;
    }
    return ZNET_OK;
}

int znet_bq_dequeue(znet_ws_bq_t *bq, znet_u32 *out_msg_bytes) {
    znet_u32 msg_b;
    if (!bq) return ZNET_ERR_INVAL;
    if (bq->count <= 0) return ZNET_ERR_EMPTY;
    msg_b = bq->slot_bytes[bq->head];
    bq->head = (bq->head + 1) % ZNET_BQ_MAX_SLOTS;
    bq->count--;
    if (bq->queued_bytes >= msg_b) bq->queued_bytes -= msg_b;
    else bq->queued_bytes = 0U;
    if (out_msg_bytes) *out_msg_bytes = msg_b;

    if (bq->queued_bytes <= bq->low_water_bytes) {
        bq->state = ZNET_BQ_STATE_FLOWING;
    }
    return ZNET_OK;
}

/* ================================================================
 * 9. Capability-Based Networking Permissions (znet_cap_policy_v1)
 * ================================================================ */
void znet_policy_init_default(znet_cap_policy_t *pol) {
    if (!pol) return;
    znet_memset(pol, 0, sizeof(*pol));
    pol->allowed_proto_mask = ZNET_CAP_PROTO_HTTP | ZNET_CAP_PROTO_HTTPS | ZNET_CAP_PROTO_WS | ZNET_CAP_PROTO_WSS | ZNET_CAP_PROTO_ZMSH;
    pol->allowed_methods_mask = (1U << ZNET_HTTP_GET) | (1U << ZNET_HTTP_POST) | (1U << ZNET_HTTP_HEAD) | (1U << ZNET_HTTP_OPTIONS);
    pol->max_response_bytes = 65536U;
    pol->max_connections = 8U;
    (void)znet_policy_add_origin(pol, "zcc.local", 9U);
    (void)znet_policy_add_origin(pol, "exit.zcc", 8U);
    (void)znet_policy_add_origin(pol, "dns.zcc", 7U);
    (void)znet_policy_add_origin(pol, "example.com", 11U);
    (void)znet_policy_add_origin(pol, "127.0.0.1", 9U);
}

int znet_policy_add_origin(znet_cap_policy_t *pol, const char *origin, znet_u32 len) {
    int i;
    if (!pol || !origin || len == 0U || len >= 64U) return ZNET_ERR_INVAL;
    for (i = 0; i < pol->origin_count; i++) {
        if (znet_eq_ci_n(origin, len, pol->origins[i])) return ZNET_OK;
    }
    if (pol->origin_count >= ZNET_CAP_MAX_ORIGINS) return ZNET_ERR_NOBUFS;
    znet_memcpy(pol->origins[pol->origin_count], origin, len);
    pol->origins[pol->origin_count][len] = '\0';
    pol->origin_count++;
    return ZNET_OK;
}

int znet_policy_check(znet_cap_policy_t *pol, znet_u32 proto_bit, int http_method,
                      const char *host, znet_u32 host_len, znet_u32 payload_bytes, znet_u32 active_conns) {
    int i;
    int origin_ok = 0;
    if (!pol || !host || host_len == 0U) return ZNET_ERR_INVAL;

    if ((pol->allowed_proto_mask & proto_bit) == 0U) {
        pol->denied_count++;
        pol->last_deny_reason = 1; /* proto denied */
        return ZNET_ERR_POLICY;
    }
    if (http_method > 0 && ((pol->allowed_methods_mask & (1U << (znet_u32)http_method)) == 0U)) {
        pol->denied_count++;
        pol->last_deny_reason = 2; /* method denied */
        return ZNET_ERR_POLICY;
    }
    if (payload_bytes > pol->max_response_bytes) {
        pol->denied_count++;
        pol->last_deny_reason = 3; /* quota exceeded */
        return ZNET_ERR_POLICY;
    }
    if (active_conns > pol->max_connections) {
        pol->denied_count++;
        pol->last_deny_reason = 4; /* connection limit */
        return ZNET_ERR_POLICY;
    }
    for (i = 0; i < pol->origin_count; i++) {
        if (znet_eq_ci_n(host, host_len, pol->origins[i])) {
            origin_ok = 1;
            break;
        }
    }
    if (!origin_ok) {
        pol->denied_count++;
        pol->last_deny_reason = 5; /* origin not allowlisted */
        return ZNET_ERR_POLICY;
    }
    pol->allowed_count++;
    pol->last_deny_reason = 0;
    return ZNET_OK;
}

/* ================================================================
 * 10. Protocol Adversary Laboratory (znet_adversary_v1)
 * ================================================================ */
void znet_adversary_init(znet_adversary_t *adv, znet_u64 seed) {
    if (!adv) return;
    znet_memset(adv, 0, sizeof(*adv));
    adv->prng_state = seed ? seed : 0x5A43434144563031ULL;
}

znet_u32 znet_adversary_next_u32(znet_adversary_t *adv) {
    znet_u64 x;
    if (!adv) return 0U;
    x = adv->prng_state;
    if (x == 0ULL) x = 0x5A43434144563031ULL;
    x ^= x >> 12;
    x ^= x << 25;
    x ^= x >> 27;
    adv->prng_state = x;
    return (znet_u32)((x * 0x2545F4914F6CDD1DULL) >> 32);
}

int znet_adversary_inject(znet_adversary_t *adv, int fault_mode,
                          const znet_u8 *in_buf, znet_u32 in_len,
                          znet_u8 *out_buf, znet_u32 out_cap,
                          znet_u32 *out_len, znet_u32 *out_split_off) {
    znet_u32 i;
    znet_u32 r;
    if (!adv || !in_buf || !out_buf || !out_len || in_len == 0U || in_len > out_cap) {
        return ZNET_ERR_INVAL;
    }
    znet_memcpy(out_buf, in_buf, in_len);
    *out_len = in_len;
    if (out_split_off) *out_split_off = in_len;
    adv->last_fault_mode = fault_mode;

    if (fault_mode == ZNET_FAULT_NONE) {
        return ZNET_OK;
    }
    adv->mutations_applied++;
    r = znet_adversary_next_u32(adv);

    if (fault_mode == ZNET_FAULT_TCP_SEGMENT_SPLIT) {
        znet_u32 split = 1U + (r % (in_len > 1U ? (in_len - 1U) : 1U));
        adv->last_split_offset = split;
        if (out_split_off) *out_split_off = split;
        return ZNET_OK;
    }
    if (fault_mode == ZNET_FAULT_HTTP_BARE_LF) {
        /* Replace first CRLF with bare LF + space to trigger RFC 9112 bare-LF smuggling detector */
        for (i = 0U; i + 1U < in_len; i++) {
            if (out_buf[i] == '\r' && out_buf[i + 1U] == '\n') {
                out_buf[i] = '\n';
                out_buf[i + 1U] = ' ';
                break;
            }
        }
        return ZNET_OK;
    }
    if (fault_mode == ZNET_FAULT_HTTP_CL_TE_CONFLICT) {
        const char *inj = "Content-Length: 4\r\nTransfer-Encoding: chunked\r\n\r\n";
        znet_u32 inj_len = znet_strlen(inj);
        if (in_len >= 4U && in_len + inj_len <= out_cap) {
            znet_memcpy(out_buf + in_len - 2U, inj, inj_len);
            *out_len = in_len - 2U + inj_len;
        }
        return ZNET_OK;
    }
    if (fault_mode == ZNET_FAULT_WS_RSV_BIT) {
        out_buf[0] = (znet_u8)(out_buf[0] | 0x40U); /* Set RSV1 without extension negotiation */
        return ZNET_OK;
    }
    if (fault_mode == ZNET_FAULT_WS_UNMASKED_CLIENT) {
        if (in_len >= 2U) out_buf[1] = (znet_u8)(out_buf[1] & 0x7FU); /* Clear MASK bit */
        return ZNET_OK;
    }
    if (fault_mode == ZNET_FAULT_BITFLIP_PAYLOAD) {
        znet_u32 idx = r % in_len;
        out_buf[idx] = (znet_u8)(out_buf[idx] ^ (1U << (r & 7U)));
        return ZNET_OK;
    }
    if (fault_mode == ZNET_FAULT_TRUNCATE_FRAME) {
        if (in_len > 2U) *out_len = in_len / 2U;
        else *out_len = 1U;
        return ZNET_OK;
    }
    return ZNET_ERR_INVAL;
}

/* ============================================================================
 * 11. Sovereign Hardening: WASI Scratch Guard & Boundary Fuzzer (znet_fuzz_v1)
 * ============================================================================ */

int znet_fuzz_boundary_sweep(znet_u64 seed, znet_u32 iterations) {
    znet_adversary_t adv;
    znet_lease_table_t ltbl;
    znet_http_msg_t hreq;
    znet_ws_frame_t wsf;
    znet_mesh_pkt_hdr_t mhdr;
    const znet_u8 *mpayload = (const znet_u8 *)0;
    znet_u8 ring_mem[256];
    znet_shm_ring_hdr_t *ring_hdr = (znet_shm_ring_hdr_t *)ring_mem;
    znet_u8 scratch[256];
    znet_u8 decoded[256];
    znet_u32 out_len = 0U;
    znet_u32 consumed = 0U;
    znet_u32 rejects = 0U;
    znet_u32 i;
    znet_u32 h1, h_wasi, h_overlap;
    int rc;

    if (iterations == 0U) iterations = 64U;
    if (iterations > 4096U) iterations = 4096U;
    znet_adversary_init(&adv, seed ? seed : 0x5A434346555A5A31ULL);

    /* 1. Deterministic invariant checks: WASI scratch [0..1023] & overlap guard */
    znet_lease_init(&ltbl, 2U);
    h_wasi = znet_lease_acquire(&ltbl, 512U, 64U, 0x01U); /* WASI scratch addr 512 MUST fail */
    if (h_wasi != 0U) return ZNET_ERR_CORRUPT;
    rejects++;

    h_wasi = znet_lease_acquire(&ltbl, 540U, 32U, 0x01U); /* WASI scratch addr 540 MUST fail */
    if (h_wasi != 0U) return ZNET_ERR_CORRUPT;
    rejects++;

    h1 = znet_lease_acquire(&ltbl, 2048U, 512U, 0x02U);
    if (h1 == 0U) return ZNET_ERR_CORRUPT;

    h_overlap = znet_lease_acquire(&ltbl, 2304U, 256U, 0x03U); /* Overlaps [2048, 2560) MUST fail */
    if (h_overlap != 0U) return ZNET_ERR_CORRUPT;
    rejects++;

    /* 2. Ring buffer non-power-of-two capacity & oversized record guard */
    rc = znet_ring_init(ring_hdr, 100U); /* 100 is not power of two */
    if (rc == ZNET_OK) return ZNET_ERR_CORRUPT;
    rejects++;

    rc = znet_ring_init(ring_hdr, 128U);
    if (rc != ZNET_OK) return ZNET_ERR_CORRUPT;
    rc = znet_ring_push_record(ring_hdr, 1U, 0U, 1U, scratch, 200U); /* > 128 cap MUST fail */
    if (rc == ZNET_OK) return ZNET_ERR_CORRUPT;
    rejects++;

    /* 3. Seeded PRNG boundary fuzzing across HTTP, Chunked, WS, and Mesh decoders */
    for (i = 0U; i < iterations; i++) {
        znet_u32 r = znet_adversary_next_u32(&adv);
        znet_u32 len = (r % 192U) + 1U;
        znet_u32 j;
        for (j = 0U; j < len; j++) {
            scratch[j] = (znet_u8)((znet_adversary_next_u32(&adv) >> (j & 7U)) & 0xFFU);
        }

        /* Inject targeted adversarial boundary vectors on specific mod steps */
        if ((i & 3U) == 0U && len >= 16U) {
            /* Conflicting Content-Length + Transfer-Encoding smuggling attempt */
            const char *smug = "POST / HTTP/1.1\r\nContent-Length: 4\r\nTransfer-Encoding: chunked\r\n\r\n";
            znet_u32 slen = (znet_u32)znet_strlen(smug);
            if (slen <= sizeof(scratch)) {
                znet_memcpy(scratch, smug, slen);
                len = slen;
            }
        } else if ((i & 3U) == 1U && len >= 10U) {
            /* WebSocket RSV bit or fragmented control frame */
            scratch[0] = (znet_u8)((i & 4U) ? 0xC1U : 0x09U); /* RSV1+RSV2 text OR FIN=0 PING */
            scratch[1] = 0x82U;
        } else if ((i & 3U) == 2U && len >= 8U) {
            /* Chunked hex overflow > 16MB */
            const char *ovf = "FFFFFFF\r\nABCD\r\n0\r\n\r\n";
            znet_u32 olen = (znet_u32)znet_strlen(ovf);
            znet_memcpy(scratch, ovf, olen);
            len = olen;
        }

        rc = znet_http_parse_request((const char *)scratch, len, &hreq);
        if (rc != ZNET_OK) rejects++;

        out_len = 0U;
        consumed = 0U;
        rc = znet_http_decode_chunked((const char *)scratch, len, (char *)decoded, sizeof(decoded), &out_len, &consumed);
        if (rc != ZNET_OK) rejects++;

        rc = znet_ws_decode_frame(scratch, len, &wsf, decoded, sizeof(decoded));
        if (rc != ZNET_OK) rejects++;

        rc = znet_mesh_decode_packet(scratch, len, &mhdr, &mpayload);
        if (rc != ZNET_OK) rejects++;
    }

    return (int)rejects;
}

/* ============================================================================
 * 12. Post-Quantum WOTS+ (RFC 8391 Winternitz w=16) Mesh Signatures (znet_wots_v1)
 * ============================================================================ */

static znet_u64 znet_wots_chain_step(znet_u64 val, znet_u32 chain_idx, znet_u32 step_idx) {
    znet_u8 buf[16];
    znet_u8 digest[20];
    znet_u32 lo = (znet_u32)(val & 0xFFFFFFFFULL);
    znet_u32 hi = (znet_u32)((val >> 32) & 0xFFFFFFFFULL);
    znet_wr_u32_le(buf + 0, lo);
    znet_wr_u32_le(buf + 4, hi);
    znet_wr_u32_le(buf + 8, chain_idx ^ 0x574F5453U);
    znet_wr_u32_le(buf + 12, step_idx ^ 0x83910010U);
    znet_sha1(buf, 16U, digest);
    return znet_rd_u64_le(digest);
}

static void znet_wots_msg_digits(const znet_u8 *msg, znet_u32 msg_len, znet_u8 digits[ZNET_WOTS_CHAINS]) {
    znet_u8 digest[20];
    znet_u32 d32;
    znet_u32 csum = 0U;
    znet_u32 i;
    znet_sha1(msg, msg_len, digest);
    d32 = znet_rd_u32_le(digest) ^ znet_rd_u32_le(digest + 4);
    for (i = 0U; i < 8U; i++) {
        znet_u8 nib = (znet_u8)((d32 >> (i * 4U)) & 0x0FU);
        digits[i] = nib;
        csum += (15U - (znet_u32)nib);
    }
    /* Winternitz w=16 checksum over 8 nibbles: max 8*15 = 120 (fits in 2 hex digits) */
    digits[8] = (znet_u8)((csum >> 4U) & 0x0FU);
    digits[9] = (znet_u8)(csum & 0x0FU);
}

void znet_wots_keygen(znet_u64 secret_seed, znet_u64 *out_pub_root) {
    znet_u8 root_buf[80];
    znet_u8 digest[20];
    znet_u32 i, s;
    if (!out_pub_root) return;
    for (i = 0U; i < ZNET_WOTS_CHAINS; i++) {
        znet_u64 node = znet_wots_chain_step(secret_seed, i, 0xA5A50000U + i);
        for (s = 0U; s < 15U; s++) {
            node = znet_wots_chain_step(node, i, s);
        }
        znet_wr_u32_le(root_buf + i * 8U, (znet_u32)(node & 0xFFFFFFFFULL));
        znet_wr_u32_le(root_buf + i * 8U + 4U, (znet_u32)((node >> 32) & 0xFFFFFFFFULL));
    }
    znet_sha1(root_buf, 80U, digest);
    *out_pub_root = znet_rd_u64_le(digest);
}

int znet_wots_sign(znet_u64 secret_seed, const znet_u8 *msg, znet_u32 msg_len,
                   znet_u8 out_sig[ZNET_WOTS_SIG_BYTES], znet_u64 *out_pub_root) {
    znet_u8 digits[ZNET_WOTS_CHAINS];
    znet_u32 i, s;
    if (!msg || !out_sig) return ZNET_ERR_INVAL;
    znet_wots_msg_digits(msg, msg_len, digits);
    for (i = 0U; i < ZNET_WOTS_CHAINS; i++) {
        znet_u64 node = znet_wots_chain_step(secret_seed, i, 0xA5A50000U + i);
        znet_u32 steps = (znet_u32)digits[i];
        for (s = 0U; s < steps; s++) {
            node = znet_wots_chain_step(node, i, s);
        }
        znet_wr_u32_le(out_sig + i * 8U, (znet_u32)(node & 0xFFFFFFFFULL));
        znet_wr_u32_le(out_sig + i * 8U + 4U, (znet_u32)((node >> 32) & 0xFFFFFFFFULL));
    }
    if (out_pub_root) {
        znet_wots_keygen(secret_seed, out_pub_root);
    }
    return ZNET_OK;
}

int znet_wots_verify(znet_u64 pub_root, const znet_u8 *msg, znet_u32 msg_len,
                     const znet_u8 sig[ZNET_WOTS_SIG_BYTES]) {
    znet_u8 digits[ZNET_WOTS_CHAINS];
    znet_u8 root_buf[80];
    znet_u64 recovered_root;
    znet_u32 i, s;
    if (!msg || !sig) return ZNET_ERR_INVAL;
    znet_wots_msg_digits(msg, msg_len, digits);
    for (i = 0U; i < ZNET_WOTS_CHAINS; i++) {
        znet_u32 lo = znet_rd_u32_le(sig + i * 8U);
        znet_u32 hi = znet_rd_u32_le(sig + i * 8U + 4U);
        znet_u64 node = ((znet_u64)lo) | (((znet_u64)hi) << 32);
        znet_u32 start_step = (znet_u32)digits[i];
        for (s = start_step; s < 15U; s++) {
            node = znet_wots_chain_step(node, i, s);
        }
        znet_wr_u32_le(root_buf + i * 8U, (znet_u32)(node & 0xFFFFFFFFULL));
        znet_wr_u32_le(root_buf + i * 8U + 4U, (znet_u32)((node >> 32) & 0xFFFFFFFFULL));
    }
    {
        znet_u8 digest[20];
        znet_sha1(root_buf, 80U, digest);
        recovered_root = znet_rd_u64_le(digest);
    }
    return (((recovered_root ^ pub_root) == 0ULL)) ? ZNET_OK : ZNET_ERR_CORRUPT;
}

/* ============================================================================
 * 13. Sovereign .zcc Microservice & Site Registry (znet_zcc_service_v1)
 * ============================================================================ */

static int znet_has_zcc_suffix(const char *domain, znet_u32 dlen) {
    znet_u32 i, label_len = 0U;
    if (!domain || dlen < 5U || dlen >= ZNET_SVC_DOMAIN_MAX) return 0;
    if (znet_tolower(domain[dlen - 4U]) != '.' ||
        znet_tolower(domain[dlen - 3U]) != 'z' ||
        znet_tolower(domain[dlen - 2U]) != 'c' ||
        znet_tolower(domain[dlen - 1U]) != 'c') {
        return 0;
    }
    for (i = 0U; i < dlen; i++) {
        char c = domain[i];
        int is_alnum = (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9');
        if (is_alnum) {
            label_len++;
        } else if (c == '-') {
            if (label_len == 0U || i + 1U >= dlen || domain[i + 1U] == '.') return 0;
            label_len++;
        } else if (c == '.') {
            if (label_len == 0U) return 0;
            label_len = 0U;
        } else {
            return 0;
        }
    }
    return label_len == 3U ? 1 : 0;
}

static int znet_is_safe_ctype(const char *ctype, znet_u32 clen) {
    znet_u32 i;
    if (!ctype || clen == 0U || clen >= ZNET_SVC_CTYPE_MAX) return 0;
    for (i = 0U; i < clen; i++) {
        unsigned char c = (unsigned char)ctype[i];
        if (c < 0x20U || c >= 0x7FU || c == '\r' || c == '\n' || c == ':') return 0;
    }
    return 1;
}

static int znet_is_allowed_svc_vip(znet_u32 vip) {
    znet_u32 host_oct = vip & 0xFFU;
    /* Must reside in Sovereign Overlay Subnet 10.204.0.0/16 */
    if ((vip & 0xFFFF0000U) != ZNET_VIP(10, 204, 0, 0)) return 0;
    if (host_oct == 0U || host_oct == 255U) return 0;
    /* Block hijacking core infrastructure VIPs (Exit Gateway, DNS Core, Local Kernel) */
    if (vip == ZNET_VIP_EXIT_GATEWAY || vip == ZNET_VIP_DNS_CORE || vip == ZNET_VIP(10, 204, 1, 2)) {
        return 0;
    }
    return 1;
}

static void znet_fmt_hex64(znet_u64 val, char out[19]) {
    const char *hex = "0123456789abcdef";
    int i;
    out[0] = '0';
    out[1] = 'x';
    for (i = 0; i < 16; i++) {
        unsigned int shift = (unsigned int)((15 - i) * 4);
        out[2 + i] = hex[(unsigned int)((val >> shift) & 0x0FULL)];
    }
    out[18] = '\0';
}

int znet_svc_register(znet_svc_table_t *tbl, znet_mesh_node_t *mesh,
                      const char *domain, znet_u32 vip,
                      const char *content_type,
                      const znet_u8 *body, znet_u32 body_len,
                      znet_u64 wots_seed) {
    znet_u32 dlen, clen, i;
    int slot = -1;
    znet_svc_entry_t *ent;
    znet_u64 eff_seed;
    znet_u64 candidate_pub = 0ULL;
    znet_u8  candidate_sig[ZNET_WOTS_SIG_BYTES];
    int rc;

    if (!tbl || !domain || !content_type || !body || vip == 0U) return ZNET_ERR_INVAL;
    dlen = znet_strlen(domain);
    clen = znet_strlen(content_type);
    if (!znet_has_zcc_suffix(domain, dlen)) return ZNET_ERR_INVAL;
    if (!znet_is_safe_ctype(content_type, clen)) return ZNET_ERR_SMUGGLING;
    if (!znet_is_allowed_svc_vip(vip)) return ZNET_ERR_POLICY;
    if (body_len == 0U || body_len > ZNET_SVC_BODY_MAX) return ZNET_ERR_TOOBIG;

    eff_seed = wots_seed ? wots_seed : 0x5A43435356433031ULL;
    {
        znet_u64 candidate_owner = znet_wots_chain_step(eff_seed, 0xFFFF0000U, 0U);
        znet_u32 next_epoch = 1U;
        znet_u64 ots_seed;

        for (i = 0U; i < ZNET_MAX_SERVICES; i++) {
            if (tbl->entries[i].active) {
                if (znet_eq_ci_n(domain, dlen, tbl->entries[i].domain)) {
                    /* Enforce Owner Pinning + Forward-Secure WOTS+ Epoch Ratchet (zero OTS key reuse) */
                    if ((tbl->entries[i].owner_id ^ candidate_owner) != 0ULL) {
                        return ZNET_ERR_POLICY;
                    }
                    slot = (int)i;
                    next_epoch = tbl->entries[i].epoch + 1U;
                    break;
                }
                if (tbl->entries[i].vip == vip) {
                    return ZNET_ERR_POLICY;
                }
            } else if (slot < 0) {
                slot = (int)i;
            }
        }
        if (slot < 0) return ZNET_ERR_NOBUFS;

        ots_seed = znet_wots_chain_step(eff_seed, 0xEEEE0000U, next_epoch);
        rc = znet_wots_sign(ots_seed, body, body_len, candidate_sig, &candidate_pub);
        if (rc != ZNET_OK) return rc;

        ent = &tbl->entries[slot];
        if (!ent->active) {
            tbl->count++;
            ent->hits = 0U;
        }
        for (i = 0U; i < dlen; i++) {
            ent->domain[i] = znet_tolower(domain[i]);
        }
        ent->domain[dlen] = '\0';
        znet_memcpy(ent->content_type, content_type, clen);
        ent->content_type[clen] = '\0';
        znet_memcpy(ent->body, body, body_len);
        ent->body_len = body_len;
        ent->vip = vip;
        ent->epoch = next_epoch;
        ent->active = 1U;
        ent->owner_id = candidate_owner;
        ent->wots_pub_root = candidate_pub;
        znet_memcpy(ent->wots_sig, candidate_sig, ZNET_WOTS_SIG_BYTES);
    }

    if (mesh) {
        (void)znet_mesh_register_dns(mesh, ent->domain, dlen, vip, 3600U);
        (void)znet_mesh_upsert_peer(mesh, vip, 0xFFFFFFFFU, vip, 1U);
    }
    return ZNET_OK;
}

void znet_svc_init(znet_svc_table_t *tbl, znet_mesh_node_t *mesh) {
    const char *home_json = "{\"site\":\"home.zcc\",\"vip\":\"10.204.8.1\",\"network\":\"10.204.0.0/16\",\"auth\":\"RFC-8391-WOTS+-w16\",\"status\":\"SOVEREIGN_MESH_ONLINE\"}";
    const char *vault_json = "{\"site\":\"vault.zcc\",\"vip\":\"10.204.8.2\",\"enclave\":\"WASM32_LINEAR_ISOLATION\",\"policy\":\"FAIL_CLOSED_ZERO_TRUST\"}";
    if (!tbl) return;
    znet_memset(tbl, 0, (znet_u32)sizeof(*tbl));
    (void)znet_svc_register(tbl, mesh, "home.zcc", ZNET_VIP(10, 204, 8, 1),
                            "application/json",
                            (const znet_u8 *)home_json, znet_strlen(home_json),
                            0x9E3779B97F4A7C15ULL);
    (void)znet_svc_register(tbl, mesh, "vault.zcc", ZNET_VIP(10, 204, 8, 2),
                            "application/json",
                            (const znet_u8 *)vault_json, znet_strlen(vault_json),
                            0xBF58476D1CE4E5B9ULL);
}

int znet_svc_serve_http(znet_svc_table_t *tbl, const char *domain,
                        char *out_http, znet_u32 out_cap, znet_u32 *out_len) {
    znet_u32 dlen, i;
    znet_svc_entry_t *ent = (znet_svc_entry_t *)0;
    char hdr_buf[256];
    znet_u32 hpos = 0U;
    char vip_str[24];
    znet_u32 vip_len = 0U;
    char root_hex[19];
    char hit_str[16];
    znet_u32 hit_len = 0U;
    char ep_str[16];
    znet_u32 ep_len = 0U;
    int rc;

    if (!tbl || !domain || !out_http || !out_len) return ZNET_ERR_INVAL;
    dlen = znet_strlen(domain);
    if (!znet_has_zcc_suffix(domain, dlen)) return ZNET_ERR_INVAL;

    for (i = 0U; i < ZNET_MAX_SERVICES; i++) {
        if (tbl->entries[i].active) {
            if (znet_eq_ci_n(domain, dlen, tbl->entries[i].domain)) {
                ent = &tbl->entries[i];
                break;
            }
        }
    }
    if (!ent) return ZNET_ERR_NOTFOUND;

    /* Fail-closed WOTS+ authenticity verification before serving */
    rc = znet_wots_verify(ent->wots_pub_root, ent->body, ent->body_len, ent->wots_sig);
    if (rc != ZNET_OK) return rc;

    ent->hits++;
    tbl->total_hits++;

    (void)znet_vip_format(ent->vip, vip_str, sizeof(vip_str), &vip_len);
    znet_fmt_hex64(ent->wots_pub_root, root_hex);
    (void)znet_fmt_u32(ent->hits, hit_str, sizeof(hit_str), &hit_len);
    (void)znet_fmt_u32(ent->epoch, ep_str, sizeof(ep_str), &ep_len);

    (void)znet_append_str(hdr_buf, sizeof(hdr_buf), &hpos, "X-ZCC-Domain: ");
    (void)znet_append_str(hdr_buf, sizeof(hdr_buf), &hpos, ent->domain);
    (void)znet_append_str(hdr_buf, sizeof(hdr_buf), &hpos, "\r\nX-ZCC-VIP: ");
    (void)znet_append_bytes(hdr_buf, sizeof(hdr_buf), &hpos, vip_str, vip_len);
    (void)znet_append_str(hdr_buf, sizeof(hdr_buf), &hpos, "\r\nX-ZCC-WOTS-Root: ");
    (void)znet_append_str(hdr_buf, sizeof(hdr_buf), &hpos, root_hex);
    (void)znet_append_str(hdr_buf, sizeof(hdr_buf), &hpos, "\r\nX-ZCC-Epoch: ");
    (void)znet_append_bytes(hdr_buf, sizeof(hdr_buf), &hpos, ep_str, ep_len);
    (void)znet_append_str(hdr_buf, sizeof(hdr_buf), &hpos, "\r\nX-ZCC-Hits: ");
    (void)znet_append_bytes(hdr_buf, sizeof(hdr_buf), &hpos, hit_str, hit_len);
    (void)znet_append_str(hdr_buf, sizeof(hdr_buf), &hpos, "\r\n");
    if (hpos >= sizeof(hdr_buf)) return ZNET_ERR_NOBUFS;
    hdr_buf[hpos] = '\0';

    return znet_http_build_response(out_http, out_cap, 200, "OK",
                                    ent->content_type, hdr_buf,
                                    (const char *)ent->body, ent->body_len, out_len);
}

/* ============================================================================
 * 14. Encrypted ChaCha20-HMAC-SHA1-128 AEAD Sovereign Tunnel (znet_aead_v1)
 * ============================================================================ */

static void znet_chacha_qr(znet_u32 s[16], int a, int b, int c, int d) {
    s[a] += s[b]; s[d] ^= s[a]; s[d] = znet_rotl32(s[d], 16);
    s[c] += s[d]; s[b] ^= s[c]; s[b] = znet_rotl32(s[b], 12);
    s[a] += s[b]; s[d] ^= s[a]; s[d] = znet_rotl32(s[d], 8);
    s[c] += s[d]; s[b] ^= s[c]; s[b] = znet_rotl32(s[b], 7);
}

void znet_chacha20_block(const znet_u8 key[32], znet_u32 counter,
                         const znet_u8 nonce[12], znet_u8 out_block[64]) {
    znet_u32 st[16];
    znet_u32 ws[16];
    int i;

    st[0] = 0x61707865U;
    st[1] = 0x3320646eU;
    st[2] = 0x79622d32U;
    st[3] = 0x6b206574U;
    for (i = 0; i < 8; i++) {
        st[4 + i] = znet_rd_u32_le(key + (znet_u32)(i * 4));
    }
    st[12] = counter;
    st[13] = znet_rd_u32_le(nonce + 0);
    st[14] = znet_rd_u32_le(nonce + 4);
    st[15] = znet_rd_u32_le(nonce + 8);

    for (i = 0; i < 16; i++) ws[i] = st[i];
    for (i = 0; i < 10; i++) {
        znet_chacha_qr(ws, 0, 4, 8,  12);
        znet_chacha_qr(ws, 1, 5, 9,  13);
        znet_chacha_qr(ws, 2, 6, 10, 14);
        znet_chacha_qr(ws, 3, 7, 11, 15);
        znet_chacha_qr(ws, 0, 5, 10, 15);
        znet_chacha_qr(ws, 1, 6, 11, 12);
        znet_chacha_qr(ws, 2, 7, 8,  13);
        znet_chacha_qr(ws, 3, 4, 9,  14);
    }
    for (i = 0; i < 16; i++) {
        znet_wr_u32_le(out_block + (znet_u32)(i * 4), ws[i] + st[i]);
    }
}

void znet_chacha20_xor(const znet_u8 key[32], znet_u32 counter,
                       const znet_u8 nonce[12],
                       const znet_u8 *in, znet_u32 len, znet_u8 *out) {
    znet_u8 block[64];
    znet_u32 off = 0U;
    znet_u32 blk = counter;
    znet_u32 i, take;
    if (!key || !nonce || (!in && len > 0U) || (!out && len > 0U)) return;
    while (off < len) {
        znet_chacha20_block(key, blk, nonce, block);
        blk++;
        take = (len - off > 64U) ? 64U : (len - off);
        for (i = 0U; i < take; i++) {
            out[off + i] = (znet_u8)(in[off + i] ^ block[i]);
        }
        off += take;
    }
}

void znet_hmac_sha1_128(const znet_u8 *key, znet_u32 key_len,
                        const znet_u8 *msg, znet_u32 msg_len,
                        znet_u8 out_tag[16]) {
    znet_u8 k_pad[64];
    znet_u8 inner_buf[64 + 4160];
    znet_u8 outer_buf[64 + 20];
    znet_u8 inner_dig[20];
    znet_u8 outer_dig[20];
    znet_u32 i, mcap;

    znet_memset(k_pad, 0, 64U);
    if (key_len > 64U) {
        znet_sha1(key, key_len, k_pad);
    } else if (key && key_len > 0U) {
        znet_memcpy(k_pad, key, key_len);
    }

    for (i = 0U; i < 64U; i++) {
        inner_buf[i] = (znet_u8)(k_pad[i] ^ 0x36U);
        outer_buf[i] = (znet_u8)(k_pad[i] ^ 0x5CU);
    }
    mcap = msg_len > 4160U ? 4160U : msg_len;
    if (msg && mcap > 0U) {
        znet_memcpy(inner_buf + 64U, msg, mcap);
    }
    znet_sha1(inner_buf, 64U + mcap, inner_dig);
    znet_memcpy(outer_buf + 64U, inner_dig, 20U);
    znet_sha1(outer_buf, 84U, outer_dig);
    znet_memcpy(out_tag, outer_dig, 16U);
}

static int znet_aead_compute_tag(const znet_u8 key[32], const znet_u8 nonce[12],
                                 const znet_u8 *aad, znet_u32 aad_len,
                                 const znet_u8 *ct, znet_u32 ct_len,
                                 znet_u8 out_tag[16]) {
    znet_u8 block0[64];
    znet_u8 auth_buf[4160];
    znet_u32 pos = 0U;
    if (8U + aad_len + ct_len > sizeof(auth_buf)) return ZNET_ERR_TOOBIG;
    znet_chacha20_block(key, 0U, nonce, block0);
    znet_wr_u32_le(auth_buf + pos, aad_len); pos += 4U;
    if (aad && aad_len > 0U) {
        znet_memcpy(auth_buf + pos, aad, aad_len);
        pos += aad_len;
    }
    znet_wr_u32_le(auth_buf + pos, ct_len); pos += 4U;
    if (ct && ct_len > 0U) {
        znet_memcpy(auth_buf + pos, ct, ct_len);
        pos += ct_len;
    }
    znet_hmac_sha1_128(block0, 32U, auth_buf, pos, out_tag);
    znet_memset(block0, 0, 64U);
    return ZNET_OK;
}

int znet_aead_seal(const znet_u8 key[32], const znet_u8 nonce[12],
                   const znet_u8 *aad, znet_u32 aad_len,
                   const znet_u8 *pt, znet_u32 pt_len,
                   znet_u8 *out_ct, znet_u8 out_tag[16]) {
    if (!key || !nonce || !out_tag) return ZNET_ERR_INVAL;
    if (pt_len > 4096U) return ZNET_ERR_TOOBIG;
    if (pt_len > 0U && (!pt || !out_ct)) return ZNET_ERR_INVAL;
    if (pt_len > 0U) {
        znet_chacha20_xor(key, 1U, nonce, pt, pt_len, out_ct);
    }
    return znet_aead_compute_tag(key, nonce, aad, aad_len, out_ct, pt_len, out_tag);
}

int znet_aead_open(const znet_u8 key[32], const znet_u8 nonce[12],
                   const znet_u8 *aad, znet_u32 aad_len,
                   const znet_u8 *ct, znet_u32 ct_len,
                   const znet_u8 tag[16], znet_u8 *out_pt) {
    znet_u8 expected[16];
    znet_u32 i;
    znet_u8 diff = 0U;
    int rc;

    if (!key || !nonce || !tag) return ZNET_ERR_INVAL;
    if (ct_len > 4096U) return ZNET_ERR_TOOBIG;
    if (ct_len > 0U && (!ct || !out_pt)) return ZNET_ERR_INVAL;

    rc = znet_aead_compute_tag(key, nonce, aad, aad_len, ct, ct_len, expected);
    if (rc != ZNET_OK) return rc;

    /* Constant-time 16-byte MAC comparison BEFORE decrypting (Encrypt-then-MAC) */
    for (i = 0U; i < 16U; i++) {
        diff |= (znet_u8)(expected[i] ^ tag[i]);
    }
    if (diff != 0U) {
        if (out_pt && ct_len > 0U) znet_memset(out_pt, 0, ct_len);
        return ZNET_ERR_CORRUPT;
    }
    if (ct_len > 0U) {
        znet_chacha20_xor(key, 1U, nonce, ct, ct_len, out_pt);
    }
    return ZNET_OK;
}

/* ============================================================================
 * 15. X25519 Ephemeral ECDH + WOTS+ Forward-Secret Key Exchange (znet_kex_v1)
 * ============================================================================ */

typedef znet_i64 znet_fe25519[16];

static void znet_fe25519_car(znet_fe25519 o) {
    int i;
    for (i = 0; i < 16; i++) {
        znet_i64 v = o[i] + (1LL << 16);
        znet_i64 c = v >> 16;
        if (i < 15) {
            o[i + 1] += c - 1LL;
        } else {
            o[0] += 38LL * (c - 1LL);
        }
        o[i] = v - (c << 16);
    }
}

static void znet_fe25519_sel(znet_fe25519 p, znet_fe25519 q, int b) {
    znet_i64 c = ~(znet_i64)(b - 1);
    int i;
    for (i = 0; i < 16; i++) {
        znet_i64 t = c & (p[i] ^ q[i]);
        p[i] ^= t;
        q[i] ^= t;
    }
}

static void znet_fe25519_unpack(znet_fe25519 o, const znet_u8 n[32]) {
    int i;
    for (i = 0; i < 16; i++) {
        o[i] = (znet_i64)n[2 * i] + (((znet_i64)n[2 * i + 1]) << 8);
    }
    o[15] &= 0x7FFFLL;
}

static void znet_fe25519_pack(znet_u8 o[32], const znet_fe25519 n) {
    int i, j, b;
    znet_fe25519 m, t;
    for (i = 0; i < 16; i++) t[i] = n[i];
    znet_fe25519_car(t);
    znet_fe25519_car(t);
    znet_fe25519_car(t);
    for (j = 0; j < 2; j++) {
        m[0] = t[0] - 0xFFEDLL;
        for (i = 1; i < 15; i++) {
            m[i] = t[i] - 0xFFFFLL - ((m[i - 1] >> 16) & 1LL);
            m[i - 1] &= 0xFFFFLL;
        }
        m[15] = t[15] - 0x7FFFLL - ((m[14] >> 16) & 1LL);
        b = (int)((m[15] >> 16) & 1LL);
        m[14] &= 0xFFFFLL;
        znet_fe25519_sel(t, m, 1 - b);
    }
    for (i = 0; i < 16; i++) {
        o[2 * i] = (znet_u8)(t[i] & 0xFFLL);
        o[2 * i + 1] = (znet_u8)((t[i] >> 8) & 0xFFLL);
    }
}

static void znet_fe25519_add(znet_fe25519 o, const znet_fe25519 a, const znet_fe25519 b) {
    int i;
    for (i = 0; i < 16; i++) o[i] = a[i] + b[i];
}

static void znet_fe25519_sub(znet_fe25519 o, const znet_fe25519 a, const znet_fe25519 b) {
    int i;
    for (i = 0; i < 16; i++) o[i] = a[i] - b[i];
}

static void znet_fe25519_mul(znet_fe25519 o, const znet_fe25519 a, const znet_fe25519 b) {
    znet_i64 t[31];
    int i, j;
    for (i = 0; i < 31; i++) t[i] = 0LL;
    for (i = 0; i < 16; i++) {
        for (j = 0; j < 16; j++) {
            t[i + j] += a[i] * b[j];
        }
    }
    for (i = 0; i < 15; i++) {
        t[i] += 38LL * t[i + 16];
    }
    for (i = 0; i < 16; i++) o[i] = t[i];
    znet_fe25519_car(o);
    znet_fe25519_car(o);
}

static void znet_fe25519_inv(znet_fe25519 o, const znet_fe25519 inp) {
    znet_fe25519 c;
    int i;
    for (i = 0; i < 16; i++) c[i] = inp[i];
    for (i = 253; i >= 0; i--) {
        znet_fe25519_mul(c, c, c);
        if (i != 2 && i != 4) {
            znet_fe25519_mul(c, c, inp);
        }
    }
    for (i = 0; i < 16; i++) o[i] = c[i];
}

int znet_x25519_scalarmult(znet_u8 out[32], const znet_u8 scalar[32], const znet_u8 point[32]) {
    znet_u8 z[32];
    znet_fe25519 x, a, b, c, d, e, f, a24;
    int i, r;
    znet_u8 diff = 0U;

    if (!out || !scalar || !point) return ZNET_ERR_INVAL;
    for (i = 0; i < 32; i++) z[i] = scalar[i];
    z[0] &= 248U;
    z[31] = (znet_u8)((z[31] & 127U) | 64U);

    znet_fe25519_unpack(x, point);
    for (i = 0; i < 16; i++) {
        b[i] = x[i];
        a[i] = 0LL;
        c[i] = 0LL;
        d[i] = 0LL;
        a24[i] = 0LL;
    }
    a[0] = 1LL;
    d[0] = 1LL;
    a24[0] = 0xDB41LL;
    a24[1] = 1LL;

    for (i = 254; i >= 0; i--) {
        r = (z[i >> 3] >> (i & 7)) & 1;
        znet_fe25519_sel(a, b, r);
        znet_fe25519_sel(c, d, r);
        znet_fe25519_add(e, a, c);
        znet_fe25519_sub(a, a, c);
        znet_fe25519_add(c, b, d);
        znet_fe25519_sub(b, b, d);
        znet_fe25519_mul(d, e, e);
        znet_fe25519_mul(f, a, a);
        znet_fe25519_mul(a, c, a);
        znet_fe25519_mul(c, b, e);
        znet_fe25519_add(e, a, c);
        znet_fe25519_sub(a, a, c);
        znet_fe25519_mul(b, a, a);
        znet_fe25519_sub(c, d, f);
        znet_fe25519_mul(a, c, a24);
        znet_fe25519_add(a, a, d);
        znet_fe25519_mul(c, c, a);
        znet_fe25519_mul(a, d, f);
        znet_fe25519_mul(d, b, x);
        znet_fe25519_mul(b, e, e);
        znet_fe25519_sel(a, b, r);
        znet_fe25519_sel(c, d, r);
    }
    znet_fe25519_inv(c, c);
    znet_fe25519_mul(a, a, c);
    znet_fe25519_pack(out, a);
    znet_memset(z, 0, 32U);

    for (i = 0; i < 32; i++) diff |= out[i];
    return diff == 0U ? ZNET_ERR_CORRUPT : ZNET_OK;
}

int znet_x25519_public_key(znet_u8 out_pub[32], const znet_u8 priv[32]) {
    znet_u8 basepoint[32];
    znet_memset(basepoint, 0, 32U);
    basepoint[0] = 9U;
    return znet_x25519_scalarmult(out_pub, priv, basepoint);
}

int znet_kex_derive_session_key(const znet_u8 shared_secret[32],
                                const znet_u8 client_pub[32],
                                const znet_u8 server_pub[32],
                                znet_u64 client_wots_root,
                                znet_u64 server_wots_root,
                                znet_u8 out_session_key[32]) {
    znet_u8 transcript[128];
    znet_u8 prk[16];
    znet_u8 t1[16], t2[16];
    znet_u8 info1[20], info2[36];
    znet_u32 pos = 0U;
    znet_u8 diff = 0U;
    int i;

    if (!shared_secret || !client_pub || !server_pub || !out_session_key) return ZNET_ERR_INVAL;
    for (i = 0; i < 32; i++) diff |= shared_secret[i];
    if (diff == 0U) return ZNET_ERR_CORRUPT;

    znet_memcpy(transcript + pos, client_pub, 32U); pos += 32U;
    znet_memcpy(transcript + pos, server_pub, 32U); pos += 32U;
    znet_wr_u32_le(transcript + pos, (znet_u32)(client_wots_root & 0xFFFFFFFFULL)); pos += 4U;
    znet_wr_u32_le(transcript + pos, (znet_u32)((client_wots_root >> 32) & 0xFFFFFFFFULL)); pos += 4U;
    znet_wr_u32_le(transcript + pos, (znet_u32)(server_wots_root & 0xFFFFFFFFULL)); pos += 4U;
    znet_wr_u32_le(transcript + pos, (znet_u32)((server_wots_root >> 32) & 0xFFFFFFFFULL)); pos += 4U;

    /* HKDF-style Extract + Expand using HMAC-SHA1-128 */
    znet_hmac_sha1_128(transcript, pos, shared_secret, 32U, prk);
    znet_memcpy(info1, "ZNET-KEX-V1-BLOCK-01", 20U);
    znet_hmac_sha1_128(prk, 16U, info1, 20U, t1);
    znet_memcpy(info2, t1, 16U);
    znet_memcpy(info2 + 16U, "ZNET-KEX-V1-BLOCK-02", 20U);
    znet_hmac_sha1_128(prk, 16U, info2, 36U, t2);

    znet_memcpy(out_session_key, t1, 16U);
    znet_memcpy(out_session_key + 16U, t2, 16U);
    znet_memset(prk, 0, 16U);
    return ZNET_OK;
}

/* ============================================================================
 * 16. Stateful .zcc KV Store & Binary SHA-1 Merkle State Root (znet_kv_v1)
 * ============================================================================ */

static int znet_kv_strcmp(const char *a, const char *b) {
    znet_u32 i = 0U;
    for (;;) {
        znet_u8 ca = (znet_u8)a[i];
        znet_u8 cb = (znet_u8)b[i];
        if (ca != cb) return (ca < cb) ? -1 : 1;
        if (ca == 0U) return 0;
        i++;
    }
}

void znet_kv_init(znet_kv_store_t *kv) {
    if (!kv) return;
    znet_memset(kv, 0, sizeof(*kv));
}

int znet_kv_put(znet_kv_store_t *kv, const char *domain, const char *key,
                const znet_u8 *val, znet_u32 val_len) {
    znet_u32 dlen, klen;
    int i, free_slot = -1;

    if (!kv || !domain || !key) return ZNET_ERR_INVAL;
    if (val_len > 0U && !val) return ZNET_ERR_INVAL;
    dlen = znet_strlen(domain);
    klen = znet_strlen(key);
    if (dlen == 0U || dlen >= (znet_u32)ZNET_KV_MAX_DOMAIN) return ZNET_ERR_INVAL;
    if (klen == 0U || klen >= (znet_u32)ZNET_KV_MAX_KEY) return ZNET_ERR_INVAL;
    if (val_len > (znet_u32)ZNET_KV_MAX_VAL) return ZNET_ERR_TOOBIG;

    for (i = 0; i < ZNET_KV_MAX_ENTRIES; i++) {
        if (kv->entries[i].in_use) {
            if (znet_kv_strcmp(kv->entries[i].domain, domain) == 0 &&
                znet_kv_strcmp(kv->entries[i].key, key) == 0) {
                if (val_len > 0U) znet_memcpy(kv->entries[i].val, val, val_len);
                kv->entries[i].val_len = val_len;
                kv->entries[i].version++;
                kv->total_writes++;
                return ZNET_OK;
            }
        } else if (free_slot < 0) {
            free_slot = i;
        }
    }
    if (free_slot < 0) return ZNET_ERR_NOBUFS;

    znet_memset(&kv->entries[free_slot], 0, sizeof(znet_kv_entry_t));
    kv->entries[free_slot].in_use = 1U;
    znet_memcpy(kv->entries[free_slot].domain, domain, dlen + 1U);
    znet_memcpy(kv->entries[free_slot].key, key, klen + 1U);
    if (val_len > 0U) znet_memcpy(kv->entries[free_slot].val, val, val_len);
    kv->entries[free_slot].val_len = val_len;
    kv->entries[free_slot].version = 1U;
    kv->active_count++;
    kv->total_writes++;
    return ZNET_OK;
}

int znet_kv_get(const znet_kv_store_t *kv, const char *domain, const char *key,
                znet_u8 *out_val, znet_u32 out_cap,
                znet_u32 *out_len, znet_u32 *out_version) {
    int i;
    if (!kv || !domain || !key) return ZNET_ERR_INVAL;
    for (i = 0; i < ZNET_KV_MAX_ENTRIES; i++) {
        if (kv->entries[i].in_use &&
            znet_kv_strcmp(kv->entries[i].domain, domain) == 0 &&
            znet_kv_strcmp(kv->entries[i].key, key) == 0) {
            if (out_len) *out_len = kv->entries[i].val_len;
            if (out_version) *out_version = kv->entries[i].version;
            if (out_val) {
                if (kv->entries[i].val_len > out_cap) return ZNET_ERR_TOOBIG;
                if (kv->entries[i].val_len > 0U) {
                    znet_memcpy(out_val, kv->entries[i].val, kv->entries[i].val_len);
                }
            }
            return ZNET_OK;
        }
    }
    return ZNET_ERR_NOTFOUND;
}

int znet_kv_merkle_root(const znet_kv_store_t *kv, const char *domain,
                        znet_u8 out_root20[20]) {
    int idxs[ZNET_KV_MAX_ENTRIES];
    znet_u8 layer[ZNET_KV_MAX_ENTRIES][20];
    znet_u8 next_layer[ZNET_KV_MAX_ENTRIES][20];
    int n = 0;
    int i, j;
    znet_u32 dlen;

    if (!kv || !domain || !out_root20) return ZNET_ERR_INVAL;
    dlen = znet_strlen(domain);
    if (dlen == 0U || dlen >= (znet_u32)ZNET_KV_MAX_DOMAIN) return ZNET_ERR_INVAL;

    for (i = 0; i < ZNET_KV_MAX_ENTRIES; i++) {
        if (kv->entries[i].in_use && znet_kv_strcmp(kv->entries[i].domain, domain) == 0) {
            idxs[n++] = i;
        }
    }

    if (n == 0) {
        znet_u8 empty_msg[17 + ZNET_KV_MAX_DOMAIN];
        znet_memcpy(empty_msg, "ZNET-KV-EMPTY-V1:", 17U);
        znet_memcpy(empty_msg + 17U, domain, dlen);
        znet_sha1(empty_msg, 17U + dlen, out_root20);
        return ZNET_OK;
    }

    /* Lexicographic sort by key for canonical order-independent Merkle root */
    for (i = 0; i < n - 1; i++) {
        for (j = i + 1; j < n; j++) {
            if (znet_kv_strcmp(kv->entries[idxs[i]].key, kv->entries[idxs[j]].key) > 0) {
                int tmp = idxs[i];
                idxs[i] = idxs[j];
                idxs[j] = tmp;
            }
        }
    }

    for (i = 0; i < n; i++) {
        const znet_kv_entry_t *e = &kv->entries[idxs[i]];
        znet_u32 klen = znet_strlen(e->key);
        znet_u8 leaf_buf[1 + 4 + ZNET_KV_MAX_KEY + 4 + ZNET_KV_MAX_VAL];
        znet_u32 pos = 0U;
        leaf_buf[pos++] = 0x00U;
        znet_wr_u32_le(leaf_buf + pos, klen); pos += 4U;
        znet_memcpy(leaf_buf + pos, e->key, klen); pos += klen;
        znet_wr_u32_le(leaf_buf + pos, e->val_len); pos += 4U;
        if (e->val_len > 0U) {
            znet_memcpy(leaf_buf + pos, e->val, e->val_len);
            pos += e->val_len;
        }
        znet_sha1(leaf_buf, pos, layer[i]);
    }

    while (n > 1) {
        int next_n = (n + 1) / 2;
        for (j = 0; j < next_n; j++) {
            znet_u8 node_buf[41];
            int r_idx = (2 * j + 1 < n) ? (2 * j + 1) : (2 * j);
            node_buf[0] = 0x01U;
            znet_memcpy(node_buf + 1U, layer[2 * j], 20U);
            znet_memcpy(node_buf + 21U, layer[r_idx], 20U);
            znet_sha1(node_buf, 41U, next_layer[j]);
        }
        for (j = 0; j < next_n; j++) {
            znet_memcpy(layer[j], next_layer[j], 20U);
        }
        n = next_n;
    }

    znet_memcpy(out_root20, layer[0], 20U);
    return ZNET_OK;
}






