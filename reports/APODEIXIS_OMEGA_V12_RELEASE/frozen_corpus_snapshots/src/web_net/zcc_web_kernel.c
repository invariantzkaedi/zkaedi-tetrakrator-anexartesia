#define ZCC_WEB_HOST_IMPORTS 1
#include "../../include/zcc_web_net.h"
#include "zcc_web_net.c"

/* Freestanding allocator hooks synthesized by ZCC WASM32 backend */
#if defined(__GNUC__) && defined(__SIZE_TYPE__)
typedef __SIZE_TYPE__ znet_alloc_sz_t;
#else
typedef unsigned int znet_alloc_sz_t;
#endif
extern void *malloc(znet_alloc_sz_t sz);
extern void *calloc(znet_alloc_sz_t n, znet_alloc_sz_t sz);
extern void *realloc(void *ptr, znet_alloc_sz_t sz);
extern void  free(void *ptr);
extern unsigned int zcc_heap_used(void);
extern unsigned int zcc_heap_capacity(void);

#define K_RING_CAP   4096U
#define K_BUF_CAP    8192U

static znet_u8 g_tx_ring_mem[32 + K_RING_CAP];
static znet_u8 g_rx_ring_mem[32 + K_RING_CAP];
static znet_u8 g_io_buf[K_BUF_CAP];
static znet_u8 g_out_buf[K_BUF_CAP];
static znet_u8 g_trace_buf[K_BUF_CAP];
static znet_u8 g_frag_buf[K_BUF_CAP];

static znet_trace_t  g_trace;
static znet_ws_conn_t g_ws_conn;
static znet_mesh_node_t g_mesh_node;
static znet_lease_table_t g_lease_tbl;
static znet_ws_bq_t g_ws_bq;
static znet_cap_policy_t g_cap_policy;
static znet_adversary_t g_adversary;
static znet_svc_table_t g_svc_table;
static znet_kv_store_t  g_kv_store;
static znet_u8          g_kex_priv[32];
static znet_u8          g_kex_pub[32];
static znet_u8          g_kex_session_key[32];
static znet_u64         g_kex_local_wots_root = 0ULL;
static znet_u32         g_kex_nonce_counter = 1U;
static int              g_kex_active = 0;
static znet_trace_evt_t g_last_evt;
static znet_u32      g_out_len = 0U;
static znet_u32      g_mesh_last_next_hop = 0U;
static int           g_mesh_last_action = 0;
static int           g_last_route_id = 0;
static int           g_last_ws_event = 0;
static int           g_initialized = 0;

znet_shm_ring_hdr_t *k_tx_ring_ptr(void) {
    return (znet_shm_ring_hdr_t *)g_tx_ring_mem;
}

znet_shm_ring_hdr_t *k_rx_ring_ptr(void) {
    return (znet_shm_ring_hdr_t *)g_rx_ring_mem;
}

znet_u8 *k_io_ptr(void) {
    return g_io_buf;
}

unsigned int k_io_cap(void) {
    return K_BUF_CAP;
}

znet_u8 *k_out_ptr(void) {
    return g_out_buf;
}

unsigned int k_out_len(void) {
    return g_out_len;
}

znet_u8 *k_trace_ptr(void) {
    return g_trace_buf;
}

znet_trace_evt_t *k_last_evt_ptr(void) {
    return &g_last_evt;
}

unsigned int k_trace_len(void) {
    return g_trace.write_pos;
}

unsigned int k_trace_count(void) {
    return (unsigned int)g_trace.event_count;
}

unsigned int k_heap_used(void) {
    return zcc_heap_used();
}

unsigned int k_heap_cap(void) {
    return zcc_heap_capacity();
}

int k_simd128_enabled(void) {
    return znet_ws_using_simd128();
}

int k_last_route_id(void) {
    return g_last_route_id;
}

int k_ws_last_event(void) {
    return g_last_ws_event;
}

unsigned int k_ws_ping_count(void) {
    return g_ws_conn.ping_count;
}

unsigned int k_ws_msg_count(void) {
    return g_ws_conn.msg_count;
}

int k_init(void) {
    znet_u32 t0 = zcc_host_now_ms();
    int rc;
    g_out_len = 0U;
    g_last_route_id = 0;
    g_last_ws_event = 0;
    rc = znet_ring_init(k_tx_ring_ptr(), K_RING_CAP);
    if (rc != ZNET_OK) return rc;
    rc = znet_ring_init(k_rx_ring_ptr(), K_RING_CAP);
    if (rc != ZNET_OK) return rc;
    znet_ws_conn_init(&g_ws_conn, 1, K_BUF_CAP);
    znet_mesh_init(&g_mesh_node, ZNET_VIP(10, 204, 1, 2), ZNET_VIP_EXIT_GATEWAY);
    znet_lease_init(&g_lease_tbl, 2U);
    (void)znet_bq_init(&g_ws_bq, 1024U, 3072U, 4096U, ZNET_BQ_POLICY_PAUSE);
    znet_policy_init_default(&g_cap_policy);
    znet_adversary_init(&g_adversary, 0x5A43434144563031ULL);
    znet_svc_init(&g_svc_table, &g_mesh_node);
    znet_kv_init(&g_kv_store);
    znet_memset(g_kex_priv, 0, 32U);
    znet_memset(g_kex_pub, 0, 32U);
    znet_memset(g_kex_session_key, 0, 32U);
    g_kex_local_wots_root = 0ULL;
    g_kex_active = 0;
    g_mesh_last_next_hop = 0U;
    g_mesh_last_action = 0;
    rc = znet_trace_init(&g_trace, g_trace_buf, K_BUF_CAP, t0);
    if (rc != ZNET_OK) return rc;
    g_initialized = 1;
    zcc_host_log(1, "zcc_web_kernel ready", 20);
    return ZNET_OK;
}

static void k_record_trace_auto(znet_u8 kind, znet_u16 status_or_op, znet_u32 req_id,
                                const void *payload, znet_u32 len) {
    znet_u32 now = zcc_host_now_ms();
    if (!g_initialized) return;
    if (znet_trace_record_event(&g_trace, now, kind, 0U, status_or_op, req_id, payload, len) == ZNET_ERR_NOBUFS) {
        (void)znet_trace_init(&g_trace, g_trace_buf, K_BUF_CAP, now);
        (void)znet_trace_record_event(&g_trace, now, kind, 0U, status_or_op, req_id, payload, len);
    }
}

int k_http_inspect_io(unsigned int len, unsigned int req_id) {
    znet_http_msg_t req;
    znet_http_route_t routes[4];
    int rc;
    int rid = 0;
    znet_u32 p_off = 0U, p_len = 0U;
    znet_u32 out_sz = 0U;
    char body[512];
    znet_u32 bpos = 0U;
    const char *raw = (const char *)g_io_buf;

    if (!g_initialized) {
        rc = k_init();
        if (rc != ZNET_OK) return rc;
    }
    if (len > K_BUF_CAP) return ZNET_ERR_TOOBIG;

    g_out_len = 0U;
    g_last_route_id = 0;
    rc = znet_http_parse_request(raw, len, &req);
    if (rc != ZNET_OK) {
        const char *ecode = (rc == ZNET_ERR_SMUGGLING) ? "HTTP_SMUGGLING" :
                            (rc == ZNET_ERR_INCOMPLETE) ? "HTTP_INCOMPLETE" : "HTTP_PROTO";
        const char *emsg = (rc == ZNET_ERR_SMUGGLING) ? "Rejected bare LF or conflicting CL/TE" :
                           "Malformed HTTP/1.1 request";
        (void)znet_http_build_error_json((char *)g_out_buf, K_BUF_CAP, 400, ecode, emsg, &out_sz);
        g_out_len = out_sz;
        k_record_trace_auto(ZNET_TR_HTTP_REQ, 0U, req_id, g_io_buf, len);
        k_record_trace_auto(ZNET_TR_HTTP_RESP, 400U, req_id, g_out_buf, g_out_len);
        (void)znet_ring_push_record(k_tx_ring_ptr(), ZNET_MSG_HTTP_RESP, 1U, req_id, g_out_buf, g_out_len);
        zcc_host_log(2, ecode, (int)znet_strlen(ecode));
        return rc;
    }

    routes[0].method = ZNET_HTTP_GET;  routes[0].pattern = "/health";         routes[0].route_id = 1;
    routes[1].method = 0;              routes[1].pattern = "/api/users/:id";  routes[1].route_id = 2;
    routes[2].method = 0;              routes[2].pattern = "/api/kv/*";       routes[2].route_id = 3;
    routes[3].method = ZNET_HTTP_GET;  routes[3].pattern = "/ws";             routes[3].route_id = 4;

    rc = znet_http_match_route(raw, &req, routes, 4, &rid, &p_off, &p_len);
    g_last_route_id = rid;
    k_record_trace_auto(ZNET_TR_HTTP_REQ, (znet_u16)req.method, req_id, g_io_buf, len);

    if (rc == 404 || rc == 405) {
        int st = rc;
        const char *code = (st == 405) ? "METHOD_NOT_ALLOWED" : "ROUTE_NOT_FOUND";
        const char *msg = (st == 405) ? "Route exists for different HTTP method" : "No route matched";
        (void)znet_http_build_error_json((char *)g_out_buf, K_BUF_CAP, st, code, msg, &out_sz);
        g_out_len = out_sz;
        k_record_trace_auto(ZNET_TR_HTTP_RESP, (znet_u16)st, req_id, g_out_buf, g_out_len);
        (void)znet_ring_push_record(k_tx_ring_ptr(), ZNET_MSG_HTTP_RESP, 0U, req_id, g_out_buf, g_out_len);
        return st;
    }

    (void)znet_append_str(body, 512U, &bpos, "{\"ok\":true,\"route_id\":");
    {
        char num[16];
        znet_u32 nlen = 0U;
        if (znet_fmt_u32((znet_u32)rid, num, 16U, &nlen) == ZNET_OK) {
            (void)znet_append_bytes(body, 512U, &bpos, num, nlen);
        }
    }
    (void)znet_append_str(body, 512U, &bpos, ",\"param\":\"");
    if (p_len > 0U && p_off + p_len <= len) {
        (void)znet_append_bytes(body, 512U, &bpos, raw + p_off, p_len);
    }
    (void)znet_append_str(body, 512U, &bpos, "\",\"body_len\":");
    {
        char bl[16];
        znet_u32 blen = 0U;
        if (znet_fmt_u32(req.body_len, bl, 16U, &blen) == ZNET_OK) {
            (void)znet_append_bytes(body, 512U, &bpos, bl, blen);
        }
    }
    (void)znet_append_str(body, 512U, &bpos, ",\"simd128\":");
    (void)znet_append_str(body, 512U, &bpos, znet_ws_using_simd128() ? "true}" : "false}");

    rc = znet_http_build_response((char *)g_out_buf, K_BUF_CAP, 200, "OK",
                                  "application/json", "X-Engine: ZCC-WASM32\r\n",
                                  body, bpos, &out_sz);
    if (rc != ZNET_OK) return rc;
    g_out_len = out_sz;
    k_record_trace_auto(ZNET_TR_HTTP_RESP, 200U, req_id, g_out_buf, g_out_len);
    (void)znet_ring_push_record(k_tx_ring_ptr(), ZNET_MSG_HTTP_RESP, 0U, req_id, g_out_buf, g_out_len);
    return ZNET_OK;
}

int k_http_decode_chunked_io(unsigned int len) {
    znet_u32 written = 0U, consumed = 0U;
    int rc;
    if (len > K_BUF_CAP) return ZNET_ERR_TOOBIG;
    rc = znet_http_decode_chunked((const char *)g_io_buf, len, (char *)g_out_buf, K_BUF_CAP, &written, &consumed);
    if (rc == ZNET_OK) {
        g_out_len = written;
    } else {
        g_out_len = 0U;
    }
    return rc;
}

int k_ws_handshake_io(unsigned int len, unsigned int req_id) {
    znet_u32 out_sz = 0U;
    int rc;
    if (!g_initialized) (void)k_init();
    if (len > K_BUF_CAP) return ZNET_ERR_TOOBIG;
    rc = znet_ws_build_handshake_response((const char *)g_io_buf, len, (char *)g_out_buf, K_BUF_CAP, &out_sz);
    g_out_len = (rc == ZNET_OK) ? out_sz : 0U;
    if (rc == ZNET_OK) {
        k_record_trace_auto(ZNET_TR_WS_OPEN, 101U, req_id, g_out_buf, g_out_len);
        (void)znet_ring_push_record(k_tx_ring_ptr(), ZNET_MSG_HTTP_RESP, 0U, req_id, g_out_buf, g_out_len);
    }
    return rc;
}

int k_ws_process_io(unsigned int len, int sock_id) {
    znet_u32 consumed = 0U, reply_len = 0U, msg_len = 0U;
    int ev_type = 0;
    const znet_u8 *msg_ptr = (const znet_u8 *)0;
    znet_u8 reply_tmp[256];
    int rc;

    if (!g_initialized) (void)k_init();
    if (len > K_BUF_CAP) return ZNET_ERR_TOOBIG;
    g_out_len = 0U;
    g_last_ws_event = 0;
    k_record_trace_auto(ZNET_TR_WS_RX, 0U, (znet_u32)sock_id, g_io_buf, len);

    rc = znet_ws_conn_process_frame(&g_ws_conn, g_io_buf, len, g_frag_buf, &consumed,
                                    reply_tmp, (znet_u32)sizeof(reply_tmp), &reply_len,
                                    &ev_type, &msg_ptr, &msg_len);
    g_last_ws_event = ev_type;
    if (rc != ZNET_OK) return rc;

    if (reply_len > 0U && reply_len <= K_BUF_CAP) {
        znet_memcpy(g_out_buf, reply_tmp, reply_len);
        g_out_len = reply_len;
        k_record_trace_auto(ZNET_TR_WS_TX, (znet_u16)ev_type, (znet_u32)sock_id, g_out_buf, reply_len);
        (void)znet_ring_push_record(k_tx_ring_ptr(), (znet_u16)ev_type, 0U, (znet_u32)sock_id, g_out_buf, reply_len);
        (void)zcc_host_ws_send_frame(sock_id, g_out_buf, (int)reply_len);
    } else if (msg_ptr && msg_len > 0U && msg_len <= K_BUF_CAP) {
        znet_memcpy(g_out_buf, msg_ptr, msg_len);
        g_out_len = msg_len;
        (void)znet_ring_push_record(k_tx_ring_ptr(), (znet_u16)ev_type, 0U, (znet_u32)sock_id, g_out_buf, msg_len);
    }
    return ZNET_OK;
}

unsigned int k_ws_mask_bench(unsigned int nbytes, unsigned int iter) {
    znet_u8 *buf;
    znet_u8 mask[4];
    znet_u32 i, acc = 2166136261U;
    if (nbytes == 0U || nbytes > 65536U) return 0U;
    buf = (znet_u8 *)calloc(nbytes, 1U);
    if (!buf) return 0U;
    for (i = 0U; i < nbytes; i++) buf[i] = (znet_u8)((i * 29U + 7U) & 0xFFU);
    mask[0] = 0xDE; mask[1] = 0xAD; mask[2] = 0xBE; mask[3] = 0xEF;
    for (i = 0U; i < iter; i++) {
        znet_ws_xor_mask(buf, nbytes, mask, 0U);
    }
    for (i = 0U; i < nbytes; i++) {
        acc ^= (znet_u32)buf[i];
        acc *= 16777619U;
    }
    free(buf);
    return acc;
}

int k_alloc_selfcheck(void) {
    znet_u32 used_before = zcc_heap_used();
    znet_u8 *a = (znet_u8 *)calloc(32U, 1U);
    znet_u8 *b = (znet_u8 *)malloc(24U);
    znet_u8 *c;
    znet_u32 i;
    if (!a || !b) return -1;
    for (i = 0U; i < 32U; i++) {
        if (a[i] != 0U) return -2;
        a[i] = (znet_u8)(i + 1U);
    }
    c = (znet_u8 *)realloc(a, 96U);
    if (!c) return -3;
    for (i = 0U; i < 32U; i++) {
        if (c[i] != (znet_u8)(i + 1U)) return -4;
    }
    if (zcc_heap_used() <= used_before || zcc_heap_capacity() < zcc_heap_used()) return -5;
    free(b);
    free(c);
    if (zcc_heap_used() != used_before) return -6;
    return 0;
}

int k_host_fetch_get(unsigned int req_id, unsigned int url_len) {
    if (url_len >= K_BUF_CAP) return ZNET_ERR_TOOBIG;
    return zcc_host_http_fetch((int)req_id, "GET", 3, (const char *)g_io_buf, (int)url_len, "", 0, "", 0);
}

int k_host_ws_dial(int sock_id, unsigned int url_len) {
    if (url_len >= K_BUF_CAP) return ZNET_ERR_TOOBIG;
    return zcc_host_ws_connect(sock_id, (const char *)g_io_buf, (int)url_len);
}

int k_host_ws_hangup(int sock_id, int code, unsigned int reason_len) {
    if (reason_len >= K_BUF_CAP) return ZNET_ERR_TOOBIG;
    return zcc_host_ws_close(sock_id, code, (const char *)g_io_buf, (int)reason_len);
}

int k_pump_rx_ring(void) {
    znet_u16 mtype = 0U, mflags = 0U;
    znet_u32 rid = 0U, mlen = 0U;
    int rc = znet_ring_pop_record(k_rx_ring_ptr(), &mtype, &mflags, &rid, g_out_buf, K_BUF_CAP, &mlen);
    (void)mflags;
    if (rc != ZNET_OK) return rc;
    g_out_len = mlen;
    k_record_trace_auto((znet_u8)mtype, mtype, rid, g_out_buf, mlen);
    return (int)mtype;
}

int k_trace_attach_len(unsigned int len) {
    if (len > K_BUF_CAP) return ZNET_ERR_TOOBIG;
    return znet_trace_attach(&g_trace, g_trace_buf, len);
}

int k_trace_step(void) {
    const znet_u8 *pay = (const znet_u8 *)0;
    int rc = znet_trace_next_event(&g_trace, &g_last_evt, &pay);
    if (rc != ZNET_OK) return rc;
    if (g_last_evt.payload_len > 0U && g_last_evt.payload_len <= K_BUF_CAP && pay) {
        znet_memcpy(g_out_buf, pay, g_last_evt.payload_len);
        g_out_len = g_last_evt.payload_len;
    } else {
        g_out_len = 0U;
    }
    return (int)g_last_evt.kind;
}

int k_http_parse_response_io(unsigned int len, unsigned int req_id) {
    znet_http_msg_t resp;
    int rc;
    if (!g_initialized) (void)k_init();
    if (len > K_BUF_CAP) return ZNET_ERR_TOOBIG;
    g_out_len = 0U;
    rc = znet_http_parse_response((const char *)g_io_buf, len, &resp);
    if (rc != ZNET_OK) return rc;
    k_record_trace_auto(ZNET_TR_HTTP_RESP, (znet_u16)resp.status_code, req_id, g_io_buf, len);
    if (resp.body_len > 0U && resp.body_off + resp.body_len <= len && resp.body_len <= K_BUF_CAP) {
        znet_memcpy(g_out_buf, g_io_buf + resp.body_off, resp.body_len);
        g_out_len = resp.body_len;
    }
    return resp.status_code;
}

unsigned int k_mesh_get_local_vip(void) {
    if (!g_initialized) (void)k_init();
    return g_mesh_node.local_vip;
}

void k_mesh_set_local_vip(unsigned int vip) {
    if (!g_initialized) (void)k_init();
    if (vip != 0U) {
        g_mesh_node.local_vip = vip;
        g_mesh_node.local_node_id = znet_mesh_node_id_from_vip(vip);
        (void)znet_mesh_register_dns(&g_mesh_node, "kernel.zcc", 10U, vip, 3600U);
    }
}

int k_mesh_upsert_peer(unsigned int vip, unsigned int netmask, unsigned int next_hop, unsigned int rtt_ms) {
    if (!g_initialized) (void)k_init();
    return znet_mesh_upsert_peer(&g_mesh_node, vip, netmask, next_hop, (znet_u16)rtt_ms);
}

int k_mesh_peer_count(void) {
    if (!g_initialized) (void)k_init();
    return g_mesh_node.peer_count;
}

int k_mesh_register_dns_io(unsigned int host_len, unsigned int vip, unsigned int ttl_s) {
    if (!g_initialized) (void)k_init();
    if (host_len == 0U || host_len >= 64U || host_len > K_BUF_CAP) return ZNET_ERR_INVAL;
    return znet_mesh_register_dns(&g_mesh_node, (const char *)g_io_buf, host_len, vip, ttl_s);
}

unsigned int k_mesh_resolve_dns_io(unsigned int host_len) {
    znet_u32 vip = 0U;
    znet_u32 out_sz = 0U;
    if (!g_initialized) (void)k_init();
    g_out_len = 0U;
    if (host_len == 0U || host_len > K_BUF_CAP) return 0U;
    if (znet_mesh_resolve_dns(&g_mesh_node, (const char *)g_io_buf, host_len, &vip) != ZNET_OK) {
        return 0U;
    }
    if (znet_vip_format(vip, (char *)g_out_buf, K_BUF_CAP, &out_sz) == ZNET_OK) {
        g_out_len = out_sz;
    }
    return vip;
}

int k_mesh_route_lookup_vip(unsigned int dst_vip) {
    znet_u32 nh = 0U;
    int act = ZNET_ROUTE_DROP;
    int rc;
    if (!g_initialized) (void)k_init();
    rc = znet_mesh_route_lookup(&g_mesh_node, dst_vip, &nh, &act);
    g_mesh_last_next_hop = nh;
    g_mesh_last_action = act;
    if (rc != ZNET_OK) return rc;
    return act;
}

int k_mesh_build_packet_io(unsigned int ttl, unsigned int proto, unsigned int flags,
                           unsigned int src_vip, unsigned int dst_vip, unsigned int seq,
                           unsigned int payload_len) {
    znet_u32 out_sz = 0U;
    int rc;
    if (!g_initialized) (void)k_init();
    if (payload_len > K_BUF_CAP) return ZNET_ERR_TOOBIG;
    g_out_len = 0U;
    rc = znet_mesh_encode_packet(g_out_buf, K_BUF_CAP,
                                 (znet_u8)ttl, (znet_u8)proto, (znet_u8)flags,
                                 src_vip ? src_vip : g_mesh_node.local_vip,
                                 dst_vip, seq, g_io_buf, payload_len, &out_sz);
    if (rc != ZNET_OK) return rc;
    g_out_len = out_sz;
    g_mesh_node.tx_packets++;
    (void)znet_ring_push_record(k_tx_ring_ptr(), ZNET_MSG_TRACE_EVT, (znet_u16)proto, seq, g_out_buf, g_out_len);
    return ZNET_OK;
}

int k_mesh_process_io(unsigned int len) {
    znet_u32 reply_sz = 0U;
    znet_u32 nh = 0U;
    int act = ZNET_ROUTE_DROP;
    int rc;
    if (!g_initialized) (void)k_init();
    if (len > K_BUF_CAP) return ZNET_ERR_TOOBIG;
    g_out_len = 0U;
    rc = znet_mesh_process_packet(&g_mesh_node, g_io_buf, len,
                                  g_out_buf, K_BUF_CAP, &reply_sz,
                                  &nh, &act);
    g_mesh_last_next_hop = nh;
    g_mesh_last_action = act;
    if (rc != ZNET_OK) return rc;
    g_out_len = reply_sz;
    if (reply_sz > 0U) {
        (void)znet_ring_push_record(k_tx_ring_ptr(), ZNET_MSG_TRACE_EVT, (znet_u16)act, nh, g_out_buf, reply_sz);
    }
    return act;
}

unsigned int k_mesh_last_next_hop(void) {
    return g_mesh_last_next_hop;
}

int k_mesh_last_action(void) {
    return g_mesh_last_action;
}

unsigned int k_mesh_exit_routed_count(void) {
    return g_mesh_node.exit_routed_packets;
}

unsigned int k_mesh_replay_drops(void) {
    if (!g_initialized) (void)k_init();
    return g_mesh_node.replay_drops;
}

/* ================================================================
 * Sections 7-10 WASM Exports: Leases, Backpressure, Policy, Adversary
 * ================================================================ */
unsigned int k_lease_acquire(unsigned int offset, unsigned int length, unsigned int owner_tag) {
    if (!g_initialized) (void)k_init();
    return znet_lease_acquire(&g_lease_tbl, offset, length, owner_tag);
}

int k_lease_validate(unsigned int handle) {
    znet_u32 off = 0U, len = 0U;
    if (!g_initialized) (void)k_init();
    return znet_lease_validate(&g_lease_tbl, handle, &off, &len);
}

int k_lease_rebind(unsigned int handle) {
    if (!g_initialized) (void)k_init();
    return znet_lease_rebind(&g_lease_tbl, handle);
}

int k_lease_release(unsigned int handle) {
    if (!g_initialized) (void)k_init();
    return znet_lease_release(&g_lease_tbl, handle);
}

unsigned int k_lease_notify_grow(unsigned int delta_pages) {
    if (!g_initialized) (void)k_init();
    return znet_lease_notify_grow(&g_lease_tbl, delta_pages);
}

unsigned int k_lease_grow_epoch(void) {
    if (!g_initialized) (void)k_init();
    return (unsigned int)g_lease_tbl.grow_epoch;
}

unsigned int k_lease_active_count(void) {
    if (!g_initialized) (void)k_init();
    return (unsigned int)g_lease_tbl.active_count;
}

unsigned int k_lease_stale_rejects(void) {
    if (!g_initialized) (void)k_init();
    return g_lease_tbl.stale_rejects;
}

int k_bq_configure(unsigned int low_w, unsigned int high_w, unsigned int max_b, int policy) {
    if (!g_initialized) (void)k_init();
    return znet_bq_init(&g_ws_bq, low_w, high_w, max_b, policy);
}

int k_bq_enqueue(unsigned int msg_bytes) {
    if (!g_initialized) (void)k_init();
    return znet_bq_enqueue(&g_ws_bq, msg_bytes);
}

int k_bq_dequeue(void) {
    znet_u32 msg_b = 0U;
    int rc;
    if (!g_initialized) (void)k_init();
    rc = znet_bq_dequeue(&g_ws_bq, &msg_b);
    if (rc != ZNET_OK) return rc;
    return (int)msg_b;
}

int k_bq_state(void) {
    if (!g_initialized) (void)k_init();
    return g_ws_bq.state;
}

unsigned int k_bq_queued_bytes(void) {
    if (!g_initialized) (void)k_init();
    return g_ws_bq.queued_bytes;
}

unsigned int k_bq_dropped_msgs(void) {
    if (!g_initialized) (void)k_init();
    return g_ws_bq.dropped_msgs;
}

int k_policy_add_origin_io(unsigned int len) {
    if (!g_initialized) (void)k_init();
    if (len == 0U || len >= 64U) return ZNET_ERR_INVAL;
    return znet_policy_add_origin(&g_cap_policy, (const char *)g_io_buf, len);
}

int k_policy_check_io(unsigned int proto_bit, int http_method, unsigned int host_len,
                      unsigned int payload_bytes, unsigned int active_conns) {
    if (!g_initialized) (void)k_init();
    if (host_len == 0U || host_len >= 64U) return ZNET_ERR_INVAL;
    return znet_policy_check(&g_cap_policy, proto_bit, http_method,
                             (const char *)g_io_buf, host_len, payload_bytes, active_conns);
}

unsigned int k_policy_allowed_count(void) {
    if (!g_initialized) (void)k_init();
    return g_cap_policy.allowed_count;
}

unsigned int k_policy_denied_count(void) {
    if (!g_initialized) (void)k_init();
    return g_cap_policy.denied_count;
}

int k_policy_last_reason(void) {
    if (!g_initialized) (void)k_init();
    return g_cap_policy.last_deny_reason;
}

int k_adversary_seed(unsigned int seed_lo, unsigned int seed_hi) {
    znet_u64 s = ((znet_u64)seed_hi << 32) | (znet_u64)seed_lo;
    if (!g_initialized) (void)k_init();
    znet_adversary_init(&g_adversary, s);
    return ZNET_OK;
}

int k_adversary_inject_io(int fault_mode, unsigned int in_len) {
    znet_u32 out_sz = 0U;
    znet_u32 split_off = 0U;
    int rc;
    if (!g_initialized) (void)k_init();
    if (in_len == 0U || in_len > K_BUF_CAP) return ZNET_ERR_INVAL;
    g_out_len = 0U;
    rc = znet_adversary_inject(&g_adversary, fault_mode, g_io_buf, in_len,
                               g_out_buf, K_BUF_CAP, &out_sz, &split_off);
    if (rc != ZNET_OK) return rc;
    g_out_len = out_sz;
    return (int)split_off;
}

unsigned int k_adversary_mutations(void) {
    if (!g_initialized) (void)k_init();
    return g_adversary.mutations_applied;
}

unsigned int k_adversary_last_split(void) {
    if (!g_initialized) (void)k_init();
    return g_adversary.last_split_offset;
}

int k_fuzz_boundary_sweep(unsigned int seed_lo, unsigned int iterations) {
    znet_u64 seed = ((znet_u64)seed_lo) ^ 0x5A4343484152444EU;
    if (!g_initialized) (void)k_init();
    return znet_fuzz_boundary_sweep(seed, (znet_u32)iterations);
}

/* ============================================================================
 * 12. Post-Quantum WOTS+ (RFC 8391 Winternitz w=16) Kernel Exports
 * ============================================================================ */
static znet_u64 g_wots_last_pub = 0ULL;
static znet_u8  g_wots_last_sig[ZNET_WOTS_SIG_BYTES];

int k_wots_sign_io(unsigned int seed_lo, unsigned int seed_hi, unsigned int msg_len) {
    znet_u64 seed = ((znet_u64)seed_lo) | (((znet_u64)seed_hi) << 32);
    int rc;
    if (!g_initialized) (void)k_init();
    if (msg_len == 0U || msg_len > K_BUF_CAP) return ZNET_ERR_INVAL;
    rc = znet_wots_sign(seed, g_io_buf, msg_len, g_wots_last_sig, &g_wots_last_pub);
    if (rc != ZNET_OK) return rc;
    znet_memcpy(g_out_buf, g_wots_last_sig, ZNET_WOTS_SIG_BYTES);
    znet_wr_u32_le(g_out_buf + ZNET_WOTS_SIG_BYTES, (znet_u32)(g_wots_last_pub & 0xFFFFFFFFULL));
    znet_wr_u32_le(g_out_buf + ZNET_WOTS_SIG_BYTES + 4U, (znet_u32)((g_wots_last_pub >> 32) & 0xFFFFFFFFULL));
    g_out_len = ZNET_WOTS_SIG_BYTES + 8U;
    return (int)g_out_len;
}

int k_wots_verify_io(unsigned int msg_len, int tamper_bit) {
    znet_u8 sig_copy[ZNET_WOTS_SIG_BYTES];
    if (!g_initialized) (void)k_init();
    if (msg_len == 0U || msg_len > K_BUF_CAP) return ZNET_ERR_INVAL;
    znet_memcpy(sig_copy, g_wots_last_sig, ZNET_WOTS_SIG_BYTES);
    if (tamper_bit) {
        sig_copy[0] ^= 0x01U;
    }
    return znet_wots_verify(g_wots_last_pub, g_io_buf, msg_len, sig_copy);
}

/* ============================================================================
 * 13. Sovereign .zcc Microservice & Site Registry Kernel Exports
 * ============================================================================ */

/* Input in g_io_buf: "<domain>\n<content_type>\n<body>" */
int k_svc_register_io(unsigned int vip, unsigned int seed_lo, unsigned int seed_hi, unsigned int total_len) {
    char domain[ZNET_SVC_DOMAIN_MAX];
    char ctype[ZNET_SVC_CTYPE_MAX];
    znet_u32 i = 0U, dpos = 0U, cpos = 0U;
    znet_u64 seed = ((znet_u64)seed_lo) | (((znet_u64)seed_hi) << 32);
    int rc;

    if (!g_initialized) (void)k_init();
    if (total_len == 0U || total_len > K_BUF_CAP) return ZNET_ERR_INVAL;

    while (i < total_len && g_io_buf[i] != '\n') {
        if (dpos + 1U >= ZNET_SVC_DOMAIN_MAX) return ZNET_ERR_INVAL;
        domain[dpos++] = (char)g_io_buf[i++];
    }
    domain[dpos] = '\0';
    if (i >= total_len || g_io_buf[i] != '\n') return ZNET_ERR_INVAL;
    i++;

    while (i < total_len && g_io_buf[i] != '\n') {
        if (cpos + 1U >= ZNET_SVC_CTYPE_MAX) return ZNET_ERR_INVAL;
        ctype[cpos++] = (char)g_io_buf[i++];
    }
    ctype[cpos] = '\0';
    if (i >= total_len || g_io_buf[i] != '\n') return ZNET_ERR_INVAL;
    i++;

    if (i >= total_len) return ZNET_ERR_INVAL;
    rc = znet_svc_register(&g_svc_table, &g_mesh_node, domain, (znet_u32)vip,
                           ctype, g_io_buf + i, total_len - i, seed);
    if (rc != ZNET_OK) return rc;
    return (int)g_svc_table.count;
}

/* Input in g_io_buf: "<domain>" -> writes WOTS+-verified HTTP/1.1 200 OK response to g_out_buf */
int k_svc_serve_io(unsigned int domain_len, int tamper_test) {
    char domain[ZNET_SVC_DOMAIN_MAX];
    znet_u32 out_sz = 0U;
    znet_u32 i;
    int rc;

    if (!g_initialized) (void)k_init();
    if (domain_len == 0U || domain_len >= ZNET_SVC_DOMAIN_MAX) return ZNET_ERR_INVAL;
    znet_memcpy(domain, g_io_buf, domain_len);
    domain[domain_len] = '\0';

    if (tamper_test) {
        for (i = 0U; i < ZNET_MAX_SERVICES; i++) {
            if (g_svc_table.entries[i].active && znet_eq_ci_n(domain, domain_len, g_svc_table.entries[i].domain)) {
                g_svc_table.entries[i].wots_sig[0] ^= 0x01U;
                rc = znet_svc_serve_http(&g_svc_table, domain, (char *)g_out_buf, K_BUF_CAP, &out_sz);
                g_svc_table.entries[i].wots_sig[0] ^= 0x01U;
                return rc;
            }
        }
        return ZNET_ERR_NOTFOUND;
    }

    g_out_len = 0U;
    rc = znet_svc_serve_http(&g_svc_table, domain, (char *)g_out_buf, K_BUF_CAP, &out_sz);
    if (rc != ZNET_OK) return rc;
    g_out_len = out_sz;
    k_record_trace_auto(ZNET_TR_HTTP_RESP, 200U, 700U, g_out_buf, g_out_len);
    (void)znet_ring_push_record(k_rx_ring_ptr(), ZNET_MSG_HTTP_RESP, 0U, 700U, g_out_buf, g_out_len);
    return (int)g_out_len;
}

unsigned int k_svc_count(void) {
    if (!g_initialized) (void)k_init();
    return g_svc_table.count;
}

unsigned int k_svc_total_hits(void) {
    if (!g_initialized) (void)k_init();
    return g_svc_table.total_hits;
}

/* ============================================================================
 * 14. Encrypted ChaCha20-HMAC-SHA1-128 AEAD Tunnel Kernel Exports
 * ============================================================================ */

static void k_derive_tunnel_key(unsigned int key_seed, znet_u8 out_key[32]) {
    znet_u8 sbuf[16];
    znet_u8 d1[20], d2[20];
    znet_wr_u32_le(sbuf + 0, key_seed ? key_seed : 0x5A434354U);
    znet_wr_u32_le(sbuf + 4, 0x43484132U); /* "CHA2" */
    znet_wr_u32_le(sbuf + 8, 0x30504F4CU); /* "0POL" */
    znet_wr_u32_le(sbuf + 12, 0x59313330U);
    znet_sha1(sbuf, 16U, d1);
    sbuf[0] ^= 0xA5U;
    znet_sha1(sbuf, 16U, d2);
    znet_memcpy(out_key, d1, 20U);
    znet_memcpy(out_key + 20U, d2, 12U);
}

/* Encrypts g_io_buf[0..pt_len] -> g_out_buf = [nonce(12B) || tag(16B) || ciphertext(pt_len)] */
int k_aead_seal_io(unsigned int key_seed, unsigned int nonce_seq, unsigned int pt_len) {
    znet_u8 key[32];
    znet_u8 nonce[12];
    znet_u8 aad[12];
    znet_u8 tag[16];
    int rc;

    if (!g_initialized) (void)k_init();
    if (pt_len == 0U || pt_len > 4000U || pt_len + ZNET_AEAD_OVERHEAD > K_BUF_CAP) return ZNET_ERR_INVAL;

    if (key_seed == ZNET_KEX_SESSION_SENTINEL) {
        if (!g_kex_active) return ZNET_ERR_POLICY;
        znet_memcpy(key, g_kex_session_key, 32U);
    } else {
        k_derive_tunnel_key(key_seed, key);
    }
    znet_wr_u32_le(nonce + 0, 0x5A4D5348U);
    znet_wr_u32_le(nonce + 4, g_mesh_node.local_vip);
    znet_wr_u32_le(nonce + 8, nonce_seq);

    znet_wr_u32_le(aad + 0, g_mesh_node.local_vip);
    znet_wr_u32_le(aad + 4, g_mesh_node.gateway_vip);
    znet_wr_u32_le(aad + 8, nonce_seq);

    rc = znet_aead_seal(key, nonce, aad, 12U, g_io_buf, pt_len, g_out_buf + ZNET_AEAD_OVERHEAD, tag);
    if (rc != ZNET_OK) return rc;
    znet_memcpy(g_out_buf + 0, nonce, 12U);
    znet_memcpy(g_out_buf + 12, tag, 16U);
    g_out_len = ZNET_AEAD_OVERHEAD + pt_len;
    return (int)g_out_len;
}

/* Verifies & decrypts g_io_buf[0..wire_len] ([nonce(12B) || tag(16B) || ct]) -> g_out_buf */
int k_aead_open_io(unsigned int key_seed, unsigned int src_vip, unsigned int dst_vip,
                   unsigned int wire_len, int tamper_bit) {
    znet_u8 key[32];
    znet_u8 nonce[12];
    znet_u8 tag[16];
    znet_u8 aad[12];
    znet_u32 nonce_seq, ct_len;
    int rc;

    if (!g_initialized) (void)k_init();
    if (wire_len <= ZNET_AEAD_OVERHEAD || wire_len > K_BUF_CAP) return ZNET_ERR_INVAL;

    ct_len = wire_len - ZNET_AEAD_OVERHEAD;
    if (key_seed == ZNET_KEX_SESSION_SENTINEL) {
        if (!g_kex_active) return ZNET_ERR_POLICY;
        znet_memcpy(key, g_kex_session_key, 32U);
    } else {
        k_derive_tunnel_key(key_seed, key);
    }
    znet_memcpy(nonce, g_io_buf + 0, 12U);
    znet_memcpy(tag, g_io_buf + 12, 16U);
    nonce_seq = znet_rd_u32_le(nonce + 8);

    znet_wr_u32_le(aad + 0, src_vip ? src_vip : g_mesh_node.local_vip);
    znet_wr_u32_le(aad + 4, dst_vip ? dst_vip : g_mesh_node.gateway_vip);
    znet_wr_u32_le(aad + 8, nonce_seq);

    if (tamper_bit) {
        g_io_buf[ZNET_AEAD_OVERHEAD] ^= 0x01U;
        rc = znet_aead_open(key, nonce, aad, 12U, g_io_buf + ZNET_AEAD_OVERHEAD, ct_len, tag, g_out_buf);
        g_io_buf[ZNET_AEAD_OVERHEAD] ^= 0x01U;
        return rc;
    }

    g_out_len = 0U;
    rc = znet_aead_open(key, nonce, aad, 12U, g_io_buf + ZNET_AEAD_OVERHEAD, ct_len, tag, g_out_buf);
    if (rc != ZNET_OK) return rc;
    g_out_len = ct_len;
    return (int)g_out_len;
}

/* ============================================================================
 * 15. X25519 + WOTS+ Forward-Secret Key Exchange Kernel Exports
 * ============================================================================ */

/* Generates ephemeral X25519 keypair + WOTS+ signature -> g_out_buf (120B) */
int k_kex_keygen_io(unsigned int eph_lo, unsigned int eph_hi,
                    unsigned int id_lo, unsigned int id_hi) {
    znet_u8 seed_buf[48];
    znet_u8 d1[20], d2[20];
    znet_u8 wsig[ZNET_WOTS_SIG_BYTES];
    znet_u64 id_seed;
    znet_u64 pub_root = 0ULL;
    int rc;

    if (!g_initialized) (void)k_init();
    znet_memcpy(seed_buf, g_io_buf, 32U);
    znet_wr_u32_le(seed_buf + 32, eph_lo);
    znet_wr_u32_le(seed_buf + 36, eph_hi);
    znet_wr_u32_le(seed_buf + 40, zcc_host_now_ms());
    znet_wr_u32_le(seed_buf + 44, g_kex_nonce_counter++);

    znet_sha1(seed_buf, 48U, d1);
    seed_buf[0] ^= 0x5CU;
    znet_sha1(seed_buf, 48U, d2);
    znet_memcpy(g_kex_priv, d1, 20U);
    znet_memcpy(g_kex_priv + 20U, d2, 12U);

    rc = znet_x25519_public_key(g_kex_pub, g_kex_priv);
    if (rc != ZNET_OK) return rc;

    id_seed = ((znet_u64)(id_hi ? id_hi : 0x574F5453U) << 32) |
              (znet_u64)(id_lo ? id_lo : 0x83910001U);
    rc = znet_wots_sign(id_seed, g_kex_pub, 32U, wsig, &pub_root);
    if (rc != ZNET_OK) return rc;
    g_kex_local_wots_root = pub_root;

    znet_memcpy(g_out_buf + 0, g_kex_pub, 32U);
    znet_memcpy(g_out_buf + 32, wsig, ZNET_WOTS_SIG_BYTES);
    znet_wr_u32_le(g_out_buf + 112, (znet_u32)(pub_root & 0xFFFFFFFFULL));
    znet_wr_u32_le(g_out_buf + 116, (znet_u32)((pub_root >> 32) & 0xFFFFFFFFULL));
    g_out_len = 120U;
    return 120;
}

/* Verifies peer WOTS+ over peer X25519 pubkey, derives session key, zeroizes privkey */
int k_kex_derive_io(int is_initiator, int tamper_sig) {
    znet_u8 peer_pub[32];
    znet_u8 peer_sig[ZNET_WOTS_SIG_BYTES];
    znet_u8 shared[32];
    znet_u8 fp_in[44];
    znet_u64 peer_root;
    int rc;

    if (!g_initialized) (void)k_init();
    znet_memcpy(peer_pub, g_io_buf + 0, 32U);
    znet_memcpy(peer_sig, g_io_buf + 32, ZNET_WOTS_SIG_BYTES);
    peer_root = ((znet_u64)znet_rd_u32_le(g_io_buf + 116) << 32) |
                (znet_u64)znet_rd_u32_le(g_io_buf + 112);

    if (tamper_sig) {
        peer_sig[0] ^= 1U;
        return znet_wots_verify(peer_root, peer_pub, 32U, peer_sig);
    }

    rc = znet_wots_verify(peer_root, peer_pub, 32U, peer_sig);
    if (rc != ZNET_OK) return rc;

    rc = znet_x25519_scalarmult(shared, g_kex_priv, peer_pub);
    if (rc != ZNET_OK) return rc;

    if (is_initiator) {
        rc = znet_kex_derive_session_key(shared, g_kex_pub, peer_pub,
                                         g_kex_local_wots_root, peer_root,
                                         g_kex_session_key);
    } else {
        rc = znet_kex_derive_session_key(shared, peer_pub, g_kex_pub,
                                         peer_root, g_kex_local_wots_root,
                                         g_kex_session_key);
    }
    /* Forward-Secrecy Invariant: immediately erase ephemeral private scalar & ECDH secret */
    znet_memset(g_kex_priv, 0, 32U);
    znet_memset(shared, 0, 32U);
    if (rc != ZNET_OK) return rc;

    g_kex_active = 1;
    znet_memcpy(fp_in, "ZNET-KEX-FP:", 12U);
    znet_memcpy(fp_in + 12U, g_kex_session_key, 32U);
    znet_sha1(fp_in, 44U, g_out_buf);
    g_out_len = 20U;
    return 20;
}

/* ============================================================================
 * 16. Stateful .zcc KV Store & Merkle State Root Kernel Exports
 * ============================================================================ */

int k_kv_put_io(unsigned int dom_len, unsigned int key_len, unsigned int val_len) {
    char dom[ZNET_KV_MAX_DOMAIN];
    char key[ZNET_KV_MAX_KEY];
    int rc;

    if (!g_initialized) (void)k_init();
    if (dom_len == 0U || dom_len >= (znet_u32)ZNET_KV_MAX_DOMAIN) return ZNET_ERR_INVAL;
    if (key_len == 0U || key_len >= (znet_u32)ZNET_KV_MAX_KEY) return ZNET_ERR_INVAL;
    if (val_len > (znet_u32)ZNET_KV_MAX_VAL) return ZNET_ERR_TOOBIG;
    if (dom_len + key_len + val_len > K_BUF_CAP) return ZNET_ERR_TOOBIG;

    znet_memcpy(dom, g_io_buf, dom_len);
    dom[dom_len] = '\0';
    znet_memcpy(key, g_io_buf + dom_len, key_len);
    key[key_len] = '\0';

    rc = znet_kv_put(&g_kv_store, dom, key, g_io_buf + dom_len + key_len, val_len);
    if (rc != ZNET_OK) return rc;

    rc = znet_kv_merkle_root(&g_kv_store, dom, g_out_buf);
    if (rc != ZNET_OK) return rc;
    g_out_len = 20U;
    return 20;
}

int k_kv_get_io(unsigned int dom_len, unsigned int key_len) {
    char dom[ZNET_KV_MAX_DOMAIN];
    char key[ZNET_KV_MAX_KEY];
    znet_u32 vlen = 0U, ver = 0U;
    int rc;

    if (!g_initialized) (void)k_init();
    if (dom_len == 0U || dom_len >= (znet_u32)ZNET_KV_MAX_DOMAIN) return ZNET_ERR_INVAL;
    if (key_len == 0U || key_len >= (znet_u32)ZNET_KV_MAX_KEY) return ZNET_ERR_INVAL;
    if (dom_len + key_len > K_BUF_CAP) return ZNET_ERR_TOOBIG;

    znet_memcpy(dom, g_io_buf, dom_len);
    dom[dom_len] = '\0';
    znet_memcpy(key, g_io_buf + dom_len, key_len);
    key[key_len] = '\0';

    (void)znet_kv_merkle_root(&g_kv_store, dom, g_out_buf);
    rc = znet_kv_get(&g_kv_store, dom, key, g_out_buf + 24U, ZNET_KV_MAX_VAL, &vlen, &ver);
    if (rc != ZNET_OK) {
        g_out_len = 20U;
        return rc;
    }
    znet_wr_u32_le(g_out_buf + 20U, ver);
    g_out_len = 24U + vlen;
    return (int)g_out_len;
}







