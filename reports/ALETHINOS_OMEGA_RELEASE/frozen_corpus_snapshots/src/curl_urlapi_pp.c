# 0 "urlapi.c"
# 0 "<built-in>"
# 0 "<command-line>"
# 1 "/usr/include/stdc-predef.h" 1 3 4
# 0 "<command-line>" 2
# 1 "./../../zcc-libc/zcc_compat.h" 1
# 0 "<command-line>" 2
# 1 "urlapi.c"
# 25 "urlapi.c"
# 1 "curl_setup.h" 1
# 34 "curl_setup.h"
#pragma GCC diagnostic ignored "-Wsign-conversion"
# 82 "curl_setup.h"
# 1 "curl_config.h" 1
# 83 "curl_setup.h" 2
# 267 "curl_setup.h"
# 1 "../include/curl/system.h" 1
# 422 "../include/curl/system.h"
# 1 "../../zcc-libc/sys/types.h" 1
# 1 "../../zcc-libc/stdint.h" 1
typedef signed char int8_t;
typedef unsigned char uint8_t;
typedef short int16_t;
typedef unsigned short uint16_t;
typedef int int32_t;
typedef unsigned int uint32_t;
typedef long long int64_t;
typedef unsigned long long uint64_t;
# 2 "../../zcc-libc/sys/types.h" 2
typedef long off_t;
typedef unsigned long size_t;
# 423 "../include/curl/system.h" 2





# 1 "../../zcc-libc/sys/socket.h" 1
struct sockaddr { unsigned short sa_family; char sa_data[14]; };
struct msghdr { void* msg_name; int msg_namelen; void* msg_iov; int msg_iovlen; void* msg_control; int msg_controllen; int msg_flags; };
struct sockaddr_in { short sin_family; unsigned short sin_port; struct in_addr { unsigned long s_addr; } sin_addr; char sin_zero[8]; };



int socket(int, int, int);
int bind(int, const struct sockaddr*, int);
int recvfrom(int, void*, int, int, struct sockaddr*, int*);
int sendto(int, const void*, int, int, const struct sockaddr*, int);
int getsockname(int, struct sockaddr*, int*);
# 429 "../include/curl/system.h" 2
# 439 "../include/curl/system.h"
  typedef socklen_t curl_socklen_t;





  typedef long curl_off_t;
# 268 "curl_setup.h" 2
# 376 "curl_setup.h"
# 1 "../../zcc-libc/stdio.h" 1
typedef unsigned long size_t;


typedef struct _FILE FILE;
extern FILE *stdin;
extern FILE *stdout;
extern FILE *stderr;
FILE* fopen(const char*, const char*);
int fclose(FILE*);
size_t fread(void*, size_t, size_t, FILE*);
size_t fwrite(const void*, size_t, size_t, FILE*);
int fprintf(FILE*, const char*, ...);
int printf(const char*, ...);
int sprintf(char*, const char*, ...);
int snprintf(char*, size_t, const char*, ...);
int vfprintf(FILE*, const char*, void*);
int fflush(FILE*);
int fseek(FILE*, long, int);
long ftell(FILE*);
int remove(const char*);
# 377 "curl_setup.h" 2
# 1 "../../zcc-libc/assert.h" 1
# 378 "curl_setup.h" 2
# 508 "curl_setup.h"
  typedef unsigned long curl_uint64_t;
# 737 "curl_setup.h"
# 1 "curl_setup_once.h" 1
# 32 "curl_setup_once.h"
# 1 "../../zcc-libc/stdio.h" 1
typedef unsigned long size_t;


typedef struct _FILE FILE;
extern FILE *stdin;
extern FILE *stdout;
extern FILE *stderr;
FILE* fopen(const char*, const char*);
int fclose(FILE*);
size_t fread(void*, size_t, size_t, FILE*);
size_t fwrite(const void*, size_t, size_t, FILE*);
int fprintf(FILE*, const char*, ...);
int printf(const char*, ...);
int sprintf(char*, const char*, ...);
int snprintf(char*, size_t, const char*, ...);
int vfprintf(FILE*, const char*, void*);
int fflush(FILE*);
int fseek(FILE*, long, int);
long ftell(FILE*);
int remove(const char*);
# 33 "curl_setup_once.h" 2
# 1 "../../zcc-libc/stdlib.h" 1
typedef unsigned long size_t;

void* malloc(size_t);
void free(void*);
void* calloc(size_t, size_t);
void* realloc(void*, size_t);
int atoi(const char*);
void exit(int);

int rand(void);
# 34 "curl_setup_once.h" 2
# 1 "../../zcc-libc/string.h" 1
typedef unsigned long size_t;

void* memcpy(void*, const void*, size_t);
void* memset(void*, int, size_t);
int strcmp(const char*, const char*);
int strcasecmp(const char*, const char*);
int strncasecmp(const char*, const char*, size_t);
int strncmp(const char*, const char*, size_t);
size_t strlen(const char*);
char* strcpy(char*, const char*);
char* strcat(char*, const char*);
char* strncpy(char*, const char*, size_t);
char* strdup(const char*);
# 35 "curl_setup_once.h" 2
# 1 "../../zcc-libc/stdarg.h" 1
typedef void* va_list;
# 36 "curl_setup_once.h" 2
# 1 "../../zcc-libc/time.h" 1
typedef long time_t;
struct tm { int tm_sec; int tm_min; int tm_hour; int tm_mday; int tm_mon; int tm_year; int tm_wday; int tm_yday; int tm_isdst; };
time_t time(time_t*);
struct tm* localtime(const time_t*);
# 37 "curl_setup_once.h" 2
# 1 "../../zcc-libc/errno.h" 1
extern int errno;
# 38 "curl_setup_once.h" 2


# 1 "../../zcc-libc/sys/types.h" 1
# 1 "../../zcc-libc/stdint.h" 1
typedef signed char int8_t;
typedef unsigned char uint8_t;
typedef short int16_t;
typedef unsigned short uint16_t;
typedef int int32_t;
typedef unsigned int uint32_t;
typedef long long int64_t;
typedef unsigned long long uint64_t;
# 2 "../../zcc-libc/sys/types.h" 2
typedef long off_t;
typedef unsigned long size_t;
# 41 "curl_setup_once.h" 2
# 52 "curl_setup_once.h"
# 1 "../../zcc-libc/sys/stat.h" 1
struct stat { int st_mode; int st_size; };
int stat(const char*, struct stat*);
int fstat(int, struct stat*);
# 53 "curl_setup_once.h" 2



# 1 "../../zcc-libc/sys/time.h" 1
struct timeval { long tv_sec; long tv_usec; };
struct timezone { int tz_minuteswest; int tz_dsttime; };
int gettimeofday(struct timeval*, struct timezone*);
struct itimerval { struct timeval it_interval; struct timeval it_value; };
int setitimer(int, const struct itimerval*, struct itimerval*);
# 57 "curl_setup_once.h" 2
# 65 "curl_setup_once.h"
# 1 "/usr/lib/gcc/x86_64-linux-gnu/13/include/stdbool.h" 1 3 4
# 66 "curl_setup_once.h" 2



# 1 "../../zcc-libc/unistd.h" 1
typedef unsigned long size_t;
typedef int ssize_t;
int close(int);
ssize_t read(int, void*, size_t);
ssize_t write(int, const void*, size_t);
int access(const char*, int);
# 70 "curl_setup_once.h" 2
# 94 "curl_setup_once.h"
# 1 "../../zcc-libc/sys/socket.h" 1
struct sockaddr { unsigned short sa_family; char sa_data[14]; };
struct msghdr { void* msg_name; int msg_namelen; void* msg_iov; int msg_iovlen; void* msg_control; int msg_controllen; int msg_flags; };
struct sockaddr_in { short sin_family; unsigned short sin_port; struct in_addr { unsigned long s_addr; } sin_addr; char sin_zero[8]; };



int socket(int, int, int);
int bind(int, const struct sockaddr*, int);
int recvfrom(int, void*, int, int, struct sockaddr*, int*);
int sendto(int, const void*, int, int, const struct sockaddr*, int);
int getsockname(int, struct sockaddr*, int*);
# 95 "curl_setup_once.h" 2


# 1 "functypes.h" 1
# 27 "functypes.h"
# 1 "curl_setup.h" 1
# 28 "functypes.h" 2
# 98 "curl_setup_once.h" 2
# 260 "curl_setup_once.h"
typedef unsigned int bit;
# 278 "curl_setup_once.h"
# 1 "curl_ctype.h" 1
# 279 "curl_setup_once.h" 2
# 738 "curl_setup.h" 2
# 26 "urlapi.c" 2

# 1 "urldata.h" 1
# 56 "urldata.h"
struct curl_trc_featt;
# 77 "urldata.h"
typedef unsigned int curl_prot_t;
# 125 "urldata.h"
# 1 "cookie.h" 1
# 28 "cookie.h"
# 1 "../include/curl/curl.h" 1
# 53 "../include/curl/curl.h"
# 1 "../include/curl/curlver.h" 1
# 54 "../include/curl/curl.h" 2
# 1 "../include/curl/system.h" 1
# 55 "../include/curl/curl.h" 2

# 1 "../../zcc-libc/stdio.h" 1
typedef unsigned long size_t;


typedef struct _FILE FILE;
extern FILE *stdin;
extern FILE *stdout;
extern FILE *stderr;
FILE* fopen(const char*, const char*);
int fclose(FILE*);
size_t fread(void*, size_t, size_t, FILE*);
size_t fwrite(const void*, size_t, size_t, FILE*);
int fprintf(FILE*, const char*, ...);
int printf(const char*, ...);
int sprintf(char*, const char*, ...);
int snprintf(char*, size_t, const char*, ...);
int vfprintf(FILE*, const char*, void*);
int fflush(FILE*);
int fseek(FILE*, long, int);
long ftell(FILE*);
int remove(const char*);
# 57 "../include/curl/curl.h" 2
# 1 "../../zcc-libc/limits.h" 1
# 58 "../include/curl/curl.h" 2







# 1 "../../zcc-libc/sys/types.h" 1
# 1 "../../zcc-libc/stdint.h" 1
typedef signed char int8_t;
typedef unsigned char uint8_t;
typedef short int16_t;
typedef unsigned short uint16_t;
typedef int int32_t;
typedef unsigned int uint32_t;
typedef long long int64_t;
typedef unsigned long long uint64_t;
# 2 "../../zcc-libc/sys/types.h" 2
typedef long off_t;
typedef unsigned long size_t;
# 66 "../include/curl/curl.h" 2
# 1 "../../zcc-libc/time.h" 1
typedef long time_t;
struct tm { int tm_sec; int tm_min; int tm_hour; int tm_mday; int tm_mon; int tm_year; int tm_wday; int tm_yday; int tm_isdst; };
time_t time(time_t*);
struct tm* localtime(const time_t*);
# 67 "../include/curl/curl.h" 2
# 92 "../include/curl/curl.h"
# 1 "../../zcc-libc/sys/socket.h" 1
struct sockaddr { unsigned short sa_family; char sa_data[14]; };
struct msghdr { void* msg_name; int msg_namelen; void* msg_iov; int msg_iovlen; void* msg_control; int msg_controllen; int msg_flags; };
struct sockaddr_in { short sin_family; unsigned short sin_port; struct in_addr { unsigned long s_addr; } sin_addr; char sin_zero[8]; };



int socket(int, int, int);
int bind(int, const struct sockaddr*, int);
int recvfrom(int, void*, int, int, struct sockaddr*, int*);
int sendto(int, const void*, int, int, const struct sockaddr*, int);
int getsockname(int, struct sockaddr*, int*);
# 93 "../include/curl/curl.h" 2



# 1 "../../zcc-libc/sys/time.h" 1
struct timeval { long tv_sec; long tv_usec; };
struct timezone { int tz_minuteswest; int tz_dsttime; };
int gettimeofday(struct timeval*, struct timezone*);
struct itimerval { struct timeval it_interval; struct timeval it_value; };
int setitimer(int, const struct itimerval*, struct itimerval*);
# 97 "../include/curl/curl.h" 2
# 112 "../include/curl/curl.h"
typedef void CURL;
typedef void CURLSH;
# 142 "../include/curl/curl.h"
typedef int curl_socket_t;






typedef enum {
  CURLSSLBACKEND_NONE = 0,
  CURLSSLBACKEND_OPENSSL = 1,
  CURLSSLBACKEND_GNUTLS = 2,
  CURLSSLBACKEND_NSS = 3,
  CURLSSLBACKEND_OBSOLETE4 = 4,
  CURLSSLBACKEND_GSKIT = 5,
  CURLSSLBACKEND_POLARSSL = 6,
  CURLSSLBACKEND_WOLFSSL = 7,
  CURLSSLBACKEND_SCHANNEL = 8,
  CURLSSLBACKEND_SECURETRANSPORT = 9,
  CURLSSLBACKEND_AXTLS = 10,
  CURLSSLBACKEND_MBEDTLS = 11,
  CURLSSLBACKEND_MESALINK = 12,
  CURLSSLBACKEND_BEARSSL = 13,
  CURLSSLBACKEND_RUSTLS = 14
} curl_sslbackend;
# 176 "../include/curl/curl.h"
struct curl_httppost {
  struct curl_httppost *next;
  char *name;
  long namelength;
  char *contents;
  long contentslength;

  char *buffer;
  long bufferlength;
  char *contenttype;
  struct curl_slist *contentheader;
  struct curl_httppost *more;


  long flags;
# 210 "../include/curl/curl.h"
  char *showfilename;


  void *userp;

  curl_off_t contentlen;


};
# 227 "../include/curl/curl.h"
typedef int (*curl_progress_callback)(void *clientp,
                                      double dltotal,
                                      double dlnow,
                                      double ultotal,
                                      double ulnow);




typedef int (*curl_xferinfo_callback)(void *clientp,
                                      curl_off_t dltotal,
                                      curl_off_t dlnow,
                                      curl_off_t ultotal,
                                      curl_off_t ulnow);
# 272 "../include/curl/curl.h"
typedef size_t (*curl_write_callback)(char *buffer,
                                      size_t size,
                                      size_t nitems,
                                      void *outstream);


typedef int (*curl_resolver_start_callback)(void *resolver_state,
                                            void *reserved, void *userdata);


typedef enum {
  CURLFILETYPE_FILE = 0,
  CURLFILETYPE_DIRECTORY,
  CURLFILETYPE_SYMLINK,
  CURLFILETYPE_DEVICE_BLOCK,
  CURLFILETYPE_DEVICE_CHAR,
  CURLFILETYPE_NAMEDPIPE,
  CURLFILETYPE_SOCKET,
  CURLFILETYPE_DOOR,

  CURLFILETYPE_UNKNOWN
} curlfiletype;
# 305 "../include/curl/curl.h"
struct curl_fileinfo {
  char *filename;
  curlfiletype filetype;
  time_t time;
  unsigned int perm;
  int uid;
  int gid;
  curl_off_t size;
  long int hardlinks;

  struct {

    char *time;
    char *perm;
    char *user;
    char *group;
    char *target;
  } strings;

  unsigned int flags;



  char *b_data;
  size_t b_size;
  size_t b_used;
};
# 341 "../include/curl/curl.h"
typedef long (*curl_chunk_bgn_callback)(const void *transfer_info,
                                        void *ptr,
                                        int remains);
# 355 "../include/curl/curl.h"
typedef long (*curl_chunk_end_callback)(void *ptr);
# 364 "../include/curl/curl.h"
typedef int (*curl_fnmatch_callback)(void *ptr,
                                     const char *pattern,
                                     const char *string);






typedef int (*curl_seek_callback)(void *instream,
                                  curl_off_t offset,
                                  int origin);
# 391 "../include/curl/curl.h"
typedef size_t (*curl_read_callback)(char *buffer,
                                      size_t size,
                                      size_t nitems,
                                      void *instream);

typedef int (*curl_trailer_callback)(struct curl_slist **list,
                                      void *userdata);

typedef enum {
  CURLSOCKTYPE_IPCXN,
  CURLSOCKTYPE_ACCEPT,
  CURLSOCKTYPE_LAST
} curlsocktype;
# 412 "../include/curl/curl.h"
typedef int (*curl_sockopt_callback)(void *clientp,
                                     curl_socket_t curlfd,
                                     curlsocktype purpose);

struct curl_sockaddr {
  int family;
  int socktype;
  int protocol;
  unsigned int addrlen;


  struct sockaddr addr;
};

typedef curl_socket_t
(*curl_opensocket_callback)(void *clientp,
                            curlsocktype purpose,
                            struct curl_sockaddr *address);

typedef int
(*curl_closesocket_callback)(void *clientp, curl_socket_t item);

typedef enum {
  CURLIOE_OK,
  CURLIOE_UNKNOWNCMD,
  CURLIOE_FAILRESTART,
  CURLIOE_LAST
} curlioerr;

typedef enum {
  CURLIOCMD_NOP,
  CURLIOCMD_RESTARTREAD,
  CURLIOCMD_LAST
} curliocmd;

typedef curlioerr (*curl_ioctl_callback)(CURL *handle,
                                         int cmd,
                                         void *clientp);
# 458 "../include/curl/curl.h"
typedef void *(*curl_malloc_callback)(size_t size);
typedef void (*curl_free_callback)(void *ptr);
typedef void *(*curl_realloc_callback)(void *ptr, size_t size);
typedef char *(*curl_strdup_callback)(const char *str);
typedef void *(*curl_calloc_callback)(size_t nmemb, size_t size);





typedef enum {
  CURLINFO_TEXT = 0,
  CURLINFO_HEADER_IN,
  CURLINFO_HEADER_OUT,
  CURLINFO_DATA_IN,
  CURLINFO_DATA_OUT,
  CURLINFO_SSL_DATA_IN,
  CURLINFO_SSL_DATA_OUT,
  CURLINFO_END
} curl_infotype;

typedef int (*curl_debug_callback)
       (CURL *handle,
        curl_infotype type,
        char *data,
        size_t size,
        void *userptr);


typedef int (*curl_prereq_callback)(void *clientp,
                                    char *conn_primary_ip,
                                    char *conn_local_ip,
                                    int conn_primary_port,
                                    int conn_local_port);
# 507 "../include/curl/curl.h"
typedef enum {
  CURLE_OK = 0,
  CURLE_UNSUPPORTED_PROTOCOL,
  CURLE_FAILED_INIT,
  CURLE_URL_MALFORMAT,
  CURLE_NOT_BUILT_IN,

  CURLE_COULDNT_RESOLVE_PROXY,
  CURLE_COULDNT_RESOLVE_HOST,
  CURLE_COULDNT_CONNECT,
  CURLE_WEIRD_SERVER_REPLY,
  CURLE_REMOTE_ACCESS_DENIED,


  CURLE_FTP_ACCEPT_FAILED,

  CURLE_FTP_WEIRD_PASS_REPLY,
  CURLE_FTP_ACCEPT_TIMEOUT,


  CURLE_FTP_WEIRD_PASV_REPLY,
  CURLE_FTP_WEIRD_227_FORMAT,
  CURLE_FTP_CANT_GET_HOST,
  CURLE_HTTP2,


  CURLE_FTP_COULDNT_SET_TYPE,
  CURLE_PARTIAL_FILE,
  CURLE_FTP_COULDNT_RETR_FILE,
  CURLE_OBSOLETE20,
  CURLE_QUOTE_ERROR,
  CURLE_HTTP_RETURNED_ERROR,
  CURLE_WRITE_ERROR,
  CURLE_OBSOLETE24,
  CURLE_UPLOAD_FAILED,
  CURLE_READ_ERROR,
  CURLE_OUT_OF_MEMORY,
  CURLE_OPERATION_TIMEDOUT,
  CURLE_OBSOLETE29,
  CURLE_FTP_PORT_FAILED,
  CURLE_FTP_COULDNT_USE_REST,
  CURLE_OBSOLETE32,
  CURLE_RANGE_ERROR,
  CURLE_HTTP_POST_ERROR,
  CURLE_SSL_CONNECT_ERROR,
  CURLE_BAD_DOWNLOAD_RESUME,
  CURLE_FILE_COULDNT_READ_FILE,
  CURLE_LDAP_CANNOT_BIND,
  CURLE_LDAP_SEARCH_FAILED,
  CURLE_OBSOLETE40,
  CURLE_FUNCTION_NOT_FOUND,
  CURLE_ABORTED_BY_CALLBACK,
  CURLE_BAD_FUNCTION_ARGUMENT,
  CURLE_OBSOLETE44,
  CURLE_INTERFACE_FAILED,
  CURLE_OBSOLETE46,
  CURLE_TOO_MANY_REDIRECTS,
  CURLE_UNKNOWN_OPTION,
  CURLE_SETOPT_OPTION_SYNTAX,
  CURLE_OBSOLETE50,
  CURLE_OBSOLETE51,
  CURLE_GOT_NOTHING,
  CURLE_SSL_ENGINE_NOTFOUND,
  CURLE_SSL_ENGINE_SETFAILED,

  CURLE_SEND_ERROR,
  CURLE_RECV_ERROR,
  CURLE_OBSOLETE57,
  CURLE_SSL_CERTPROBLEM,
  CURLE_SSL_CIPHER,
  CURLE_PEER_FAILED_VERIFICATION,

  CURLE_BAD_CONTENT_ENCODING,
  CURLE_OBSOLETE62,
  CURLE_FILESIZE_EXCEEDED,
  CURLE_USE_SSL_FAILED,
  CURLE_SEND_FAIL_REWIND,

  CURLE_SSL_ENGINE_INITFAILED,
  CURLE_LOGIN_DENIED,

  CURLE_TFTP_NOTFOUND,
  CURLE_TFTP_PERM,
  CURLE_REMOTE_DISK_FULL,
  CURLE_TFTP_ILLEGAL,
  CURLE_TFTP_UNKNOWNID,
  CURLE_REMOTE_FILE_EXISTS,
  CURLE_TFTP_NOSUCHUSER,
  CURLE_OBSOLETE75,
  CURLE_OBSOLETE76,
  CURLE_SSL_CACERT_BADFILE,

  CURLE_REMOTE_FILE_NOT_FOUND,
  CURLE_SSH,



  CURLE_SSL_SHUTDOWN_FAILED,

  CURLE_AGAIN,


  CURLE_SSL_CRL_BADFILE,

  CURLE_SSL_ISSUER_ERROR,

  CURLE_FTP_PRET_FAILED,
  CURLE_RTSP_CSEQ_ERROR,
  CURLE_RTSP_SESSION_ERROR,
  CURLE_FTP_BAD_FILE_LIST,
  CURLE_CHUNK_FAILED,
  CURLE_NO_CONNECTION_AVAILABLE,

  CURLE_SSL_PINNEDPUBKEYNOTMATCH,

  CURLE_SSL_INVALIDCERTSTATUS,
  CURLE_HTTP2_STREAM,

  CURLE_RECURSIVE_API_CALL,

  CURLE_AUTH_ERROR,

  CURLE_HTTP3,
  CURLE_QUIC_CONNECT_ERROR,
  CURLE_PROXY,
  CURLE_SSL_CLIENTCERT,
  CURLE_UNRECOVERABLE_POLL,
  CURLE_TOO_LARGE,
  CURL_LAST
} CURLcode;
# 722 "../include/curl/curl.h"
typedef enum {
  CURLPX_OK,
  CURLPX_BAD_ADDRESS_TYPE,
  CURLPX_BAD_VERSION,
  CURLPX_CLOSED,
  CURLPX_GSSAPI,
  CURLPX_GSSAPI_PERMSG,
  CURLPX_GSSAPI_PROTECTION,
  CURLPX_IDENTD,
  CURLPX_IDENTD_DIFFER,
  CURLPX_LONG_HOSTNAME,
  CURLPX_LONG_PASSWD,
  CURLPX_LONG_USER,
  CURLPX_NO_AUTH,
  CURLPX_RECV_ADDRESS,
  CURLPX_RECV_AUTH,
  CURLPX_RECV_CONNECT,
  CURLPX_RECV_REQACK,
  CURLPX_REPLY_ADDRESS_TYPE_NOT_SUPPORTED,
  CURLPX_REPLY_COMMAND_NOT_SUPPORTED,
  CURLPX_REPLY_CONNECTION_REFUSED,
  CURLPX_REPLY_GENERAL_SERVER_FAILURE,
  CURLPX_REPLY_HOST_UNREACHABLE,
  CURLPX_REPLY_NETWORK_UNREACHABLE,
  CURLPX_REPLY_NOT_ALLOWED,
  CURLPX_REPLY_TTL_EXPIRED,
  CURLPX_REPLY_UNASSIGNED,
  CURLPX_REQUEST_FAILED,
  CURLPX_RESOLVE_HOST,
  CURLPX_SEND_AUTH,
  CURLPX_SEND_CONNECT,
  CURLPX_SEND_REQUEST,
  CURLPX_UNKNOWN_FAIL,
  CURLPX_UNKNOWN_MODE,
  CURLPX_USER_REJECTED,
  CURLPX_LAST
} CURLproxycode;


typedef CURLcode (*curl_conv_callback)(char *buffer, size_t length);

typedef CURLcode (*curl_ssl_ctx_callback)(CURL *curl,
                                          void *ssl_ctx,



                                          void *userptr);

typedef enum {
  CURLPROXY_HTTP = 0,

  CURLPROXY_HTTP_1_0 = 1,

  CURLPROXY_HTTPS = 2,
  CURLPROXY_HTTPS2 = 3,
  CURLPROXY_SOCKS4 = 4,

  CURLPROXY_SOCKS5 = 5,
  CURLPROXY_SOCKS4A = 6,
  CURLPROXY_SOCKS5_HOSTNAME = 7


} curl_proxytype;
# 837 "../include/curl/curl.h"
enum curl_khtype {
  CURLKHTYPE_UNKNOWN,
  CURLKHTYPE_RSA1,
  CURLKHTYPE_RSA,
  CURLKHTYPE_DSS,
  CURLKHTYPE_ECDSA,
  CURLKHTYPE_ED25519
};

struct curl_khkey {
  const char *key;

  size_t len;
  enum curl_khtype keytype;
};



enum curl_khstat {
  CURLKHSTAT_FINE_ADD_TO_FILE,
  CURLKHSTAT_FINE,
  CURLKHSTAT_REJECT,
  CURLKHSTAT_DEFER,


  CURLKHSTAT_FINE_REPLACE,
  CURLKHSTAT_LAST
};


enum curl_khmatch {
  CURLKHMATCH_OK,
  CURLKHMATCH_MISMATCH,
  CURLKHMATCH_MISSING,
  CURLKHMATCH_LAST
};

typedef int
  (*curl_sshkeycallback) (CURL *easy,
                          const struct curl_khkey *knownkey,
                          const struct curl_khkey *foundkey,
                          enum curl_khmatch,
                          void *clientp);


typedef int
  (*curl_sshhostkeycallback) (void *clientp,

                          int keytype,
                          const char *key,
                          size_t keylen);





typedef enum {
  CURLUSESSL_NONE,
  CURLUSESSL_TRY,
  CURLUSESSL_CONTROL,
  CURLUSESSL_ALL,
  CURLUSESSL_LAST
} curl_usessl;
# 954 "../include/curl/curl.h"
typedef enum {
  CURLFTPSSL_CCC_NONE,
  CURLFTPSSL_CCC_PASSIVE,
  CURLFTPSSL_CCC_ACTIVE,
  CURLFTPSSL_CCC_LAST
} curl_ftpccc;


typedef enum {
  CURLFTPAUTH_DEFAULT,
  CURLFTPAUTH_SSL,
  CURLFTPAUTH_TLS,
  CURLFTPAUTH_LAST
} curl_ftpauth;


typedef enum {
  CURLFTP_CREATE_DIR_NONE,
  CURLFTP_CREATE_DIR,


  CURLFTP_CREATE_DIR_RETRY,

  CURLFTP_CREATE_DIR_LAST
} curl_ftpcreatedir;


typedef enum {
  CURLFTPMETHOD_DEFAULT,
  CURLFTPMETHOD_MULTICWD,
  CURLFTPMETHOD_NOCWD,
  CURLFTPMETHOD_SINGLECWD,
  CURLFTPMETHOD_LAST
} curl_ftpmethod;
# 1000 "../include/curl/curl.h"
struct curl_hstsentry {
  char *name;
  size_t namelen;
  unsigned int includeSubDomains:1;
  char expire[18];
};

struct curl_index {
  size_t index;
  size_t total;
};

typedef enum {
  CURLSTS_OK,
  CURLSTS_DONE,
  CURLSTS_FAIL
} CURLSTScode;

typedef CURLSTScode (*curl_hstsread_callback)(CURL *easy,
                                              struct curl_hstsentry *e,
                                              void *userp);
typedef CURLSTScode (*curl_hstswrite_callback)(CURL *easy,
                                               struct curl_hstsentry *e,
                                               struct curl_index *i,
                                               void *userp);
# 1097 "../include/curl/curl.h"
typedef enum {

  CURLOPT_WRITEDATA = 10000 + 1,


  CURLOPT_URL = 10000 + 2,


  CURLOPT_PORT = 0 + 3,


  CURLOPT_PROXY = 10000 + 4,


  CURLOPT_USERPWD = 10000 + 5,


  CURLOPT_PROXYUSERPWD = 10000 + 6,


  CURLOPT_RANGE = 10000 + 7,




  CURLOPT_READDATA = 10000 + 9,



  CURLOPT_ERRORBUFFER = 10000 + 10,



  CURLOPT_WRITEFUNCTION = 20000 + 11,



  CURLOPT_READFUNCTION = 20000 + 12,


  CURLOPT_TIMEOUT = 0 + 13,
# 1148 "../include/curl/curl.h"
  CURLOPT_INFILESIZE = 0 + 14,


  CURLOPT_POSTFIELDS = 10000 + 15,


  CURLOPT_REFERER = 10000 + 16,



  CURLOPT_FTPPORT = 10000 + 17,


  CURLOPT_USERAGENT = 10000 + 18,
# 1170 "../include/curl/curl.h"
  CURLOPT_LOW_SPEED_LIMIT = 0 + 19,


  CURLOPT_LOW_SPEED_TIME = 0 + 20,







  CURLOPT_RESUME_FROM = 0 + 21,


  CURLOPT_COOKIE = 10000 + 22,



  CURLOPT_HTTPHEADER = 10000 + 23,


  CURLOPT_HTTPPOST = 10000 + 24
                                                   ,


  CURLOPT_SSLCERT = 10000 + 25,


  CURLOPT_KEYPASSWD = 10000 + 26,


  CURLOPT_CRLF = 0 + 27,


  CURLOPT_QUOTE = 10000 + 28,



  CURLOPT_HEADERDATA = 10000 + 29,



  CURLOPT_COOKIEFILE = 10000 + 31,



  CURLOPT_SSLVERSION = 0 + 32,


  CURLOPT_TIMECONDITION = 0 + 33,



  CURLOPT_TIMEVALUE = 0 + 34,







  CURLOPT_CUSTOMREQUEST = 10000 + 36,


  CURLOPT_STDERR = 10000 + 37,




  CURLOPT_POSTQUOTE = 10000 + 39,


  CURLOPT_OBSOLETE40 = 10000 + 40,


  CURLOPT_VERBOSE = 0 + 41,


  CURLOPT_HEADER = 0 + 42,


  CURLOPT_NOPROGRESS = 0 + 43,


  CURLOPT_NOBODY = 0 + 44,


  CURLOPT_FAILONERROR = 0 + 45,


  CURLOPT_UPLOAD = 0 + 46,


  CURLOPT_POST = 0 + 47,


  CURLOPT_DIRLISTONLY = 0 + 48,


  CURLOPT_APPEND = 0 + 50,



  CURLOPT_NETRC = 0 + 51,


  CURLOPT_FOLLOWLOCATION = 0 + 52,


  CURLOPT_TRANSFERTEXT = 0 + 53,


  CURLOPT_PUT = 0 + 54
                                                 ,







  CURLOPT_PROGRESSFUNCTION = 20000 + 56
                                                           ,



  CURLOPT_XFERINFODATA = 10000 + 57,



  CURLOPT_AUTOREFERER = 0 + 58,



  CURLOPT_PROXYPORT = 0 + 59,


  CURLOPT_POSTFIELDSIZE = 0 + 60,


  CURLOPT_HTTPPROXYTUNNEL = 0 + 61,


  CURLOPT_INTERFACE = 10000 + 62,




  CURLOPT_KRBLEVEL = 10000 + 63,


  CURLOPT_SSL_VERIFYPEER = 0 + 64,



  CURLOPT_CAINFO = 10000 + 65,





  CURLOPT_MAXREDIRS = 0 + 68,



  CURLOPT_FILETIME = 0 + 69,


  CURLOPT_TELNETOPTIONS = 10000 + 70,


  CURLOPT_MAXCONNECTS = 0 + 71,


  CURLOPT_OBSOLETE72 = 0 + 72,






  CURLOPT_FRESH_CONNECT = 0 + 74,




  CURLOPT_FORBID_REUSE = 0 + 75,



  CURLOPT_RANDOM_FILE = 10000 + 76
                                                        ,


  CURLOPT_EGDSOCKET = 10000 + 77
                                                        ,



  CURLOPT_CONNECTTIMEOUT = 0 + 78,



  CURLOPT_HEADERFUNCTION = 20000 + 79,




  CURLOPT_HTTPGET = 0 + 80,




  CURLOPT_SSL_VERIFYHOST = 0 + 81,



  CURLOPT_COOKIEJAR = 10000 + 82,


  CURLOPT_SSL_CIPHER_LIST = 10000 + 83,



  CURLOPT_HTTP_VERSION = 0 + 84,




  CURLOPT_FTP_USE_EPSV = 0 + 85,


  CURLOPT_SSLCERTTYPE = 10000 + 86,


  CURLOPT_SSLKEY = 10000 + 87,


  CURLOPT_SSLKEYTYPE = 10000 + 88,


  CURLOPT_SSLENGINE = 10000 + 89,




  CURLOPT_SSLENGINE_DEFAULT = 0 + 90,



  CURLOPT_DNS_USE_GLOBAL_CACHE = 0 + 91
                                                ,


  CURLOPT_DNS_CACHE_TIMEOUT = 0 + 92,


  CURLOPT_PREQUOTE = 10000 + 93,


  CURLOPT_DEBUGFUNCTION = 20000 + 94,


  CURLOPT_DEBUGDATA = 10000 + 95,


  CURLOPT_COOKIESESSION = 0 + 96,



  CURLOPT_CAPATH = 10000 + 97,


  CURLOPT_BUFFERSIZE = 0 + 98,




  CURLOPT_NOSIGNAL = 0 + 99,


  CURLOPT_SHARE = 10000 + 100,




  CURLOPT_PROXYTYPE = 0 + 101,




  CURLOPT_ACCEPT_ENCODING = 10000 + 102,


  CURLOPT_PRIVATE = 10000 + 103,


  CURLOPT_HTTP200ALIASES = 10000 + 104,




  CURLOPT_UNRESTRICTED_AUTH = 0 + 105,




  CURLOPT_FTP_USE_EPRT = 0 + 106,




  CURLOPT_HTTPAUTH = 0 + 107,




  CURLOPT_SSL_CTX_FUNCTION = 20000 + 108,



  CURLOPT_SSL_CTX_DATA = 10000 + 109,





  CURLOPT_FTP_CREATE_MISSING_DIRS = 0 + 110,




  CURLOPT_PROXYAUTH = 0 + 111,





  CURLOPT_SERVER_RESPONSE_TIMEOUT = 0 + 112,




  CURLOPT_IPRESOLVE = 0 + 113,






  CURLOPT_MAXFILESIZE = 0 + 114,




  CURLOPT_INFILESIZE_LARGE = 30000 + 115,




  CURLOPT_RESUME_FROM_LARGE = 30000 + 116,




  CURLOPT_MAXFILESIZE_LARGE = 30000 + 117,





  CURLOPT_NETRC_FILE = 10000 + 118,






  CURLOPT_USE_SSL = 0 + 119,


  CURLOPT_POSTFIELDSIZE_LARGE = 30000 + 120,


  CURLOPT_TCP_NODELAY = 0 + 121,
# 1574 "../include/curl/curl.h"
  CURLOPT_FTPSSLAUTH = 0 + 129,

  CURLOPT_IOCTLFUNCTION = 20000 + 130
                                                       ,
  CURLOPT_IOCTLDATA = 10000 + 131
                                                   ,






  CURLOPT_FTP_ACCOUNT = 10000 + 134,


  CURLOPT_COOKIELIST = 10000 + 135,


  CURLOPT_IGNORE_CONTENT_LENGTH = 0 + 136,





  CURLOPT_FTP_SKIP_PASV_IP = 0 + 137,



  CURLOPT_FTP_FILEMETHOD = 0 + 138,


  CURLOPT_LOCALPORT = 0 + 139,




  CURLOPT_LOCALPORTRANGE = 0 + 140,



  CURLOPT_CONNECT_ONLY = 0 + 141,



  CURLOPT_CONV_FROM_NETWORK_FUNCTION = 20000 + 142

                                                        ,



  CURLOPT_CONV_TO_NETWORK_FUNCTION = 20000 + 143

                                                        ,




  CURLOPT_CONV_FROM_UTF8_FUNCTION = 20000 + 144

                                                        ,



  CURLOPT_MAX_SEND_SPEED_LARGE = 30000 + 145,
  CURLOPT_MAX_RECV_SPEED_LARGE = 30000 + 146,


  CURLOPT_FTP_ALTERNATIVE_TO_USER = 10000 + 147,


  CURLOPT_SOCKOPTFUNCTION = 20000 + 148,
  CURLOPT_SOCKOPTDATA = 10000 + 149,



  CURLOPT_SSL_SESSIONID_CACHE = 0 + 150,


  CURLOPT_SSH_AUTH_TYPES = 0 + 151,


  CURLOPT_SSH_PUBLIC_KEYFILE = 10000 + 152,
  CURLOPT_SSH_PRIVATE_KEYFILE = 10000 + 153,


  CURLOPT_FTP_SSL_CCC = 0 + 154,


  CURLOPT_TIMEOUT_MS = 0 + 155,
  CURLOPT_CONNECTTIMEOUT_MS = 0 + 156,



  CURLOPT_HTTP_TRANSFER_DECODING = 0 + 157,
  CURLOPT_HTTP_CONTENT_DECODING = 0 + 158,



  CURLOPT_NEW_FILE_PERMS = 0 + 159,
  CURLOPT_NEW_DIRECTORY_PERMS = 0 + 160,



  CURLOPT_POSTREDIR = 0 + 161,


  CURLOPT_SSH_HOST_PUBLIC_KEY_MD5 = 10000 + 162,





  CURLOPT_OPENSOCKETFUNCTION = 20000 + 163,
  CURLOPT_OPENSOCKETDATA = 10000 + 164,


  CURLOPT_COPYPOSTFIELDS = 10000 + 165,


  CURLOPT_PROXY_TRANSFER_MODE = 0 + 166,


  CURLOPT_SEEKFUNCTION = 20000 + 167,
  CURLOPT_SEEKDATA = 10000 + 168,


  CURLOPT_CRLFILE = 10000 + 169,


  CURLOPT_ISSUERCERT = 10000 + 170,


  CURLOPT_ADDRESS_SCOPE = 0 + 171,



  CURLOPT_CERTINFO = 0 + 172,


  CURLOPT_USERNAME = 10000 + 173,
  CURLOPT_PASSWORD = 10000 + 174,


  CURLOPT_PROXYUSERNAME = 10000 + 175,
  CURLOPT_PROXYPASSWORD = 10000 + 176,
# 1727 "../include/curl/curl.h"
  CURLOPT_NOPROXY = 10000 + 177,


  CURLOPT_TFTP_BLKSIZE = 0 + 178,



  CURLOPT_SOCKS5_GSSAPI_SERVICE = 10000 + 179

                                                             ,


  CURLOPT_SOCKS5_GSSAPI_NEC = 0 + 180,





  CURLOPT_PROTOCOLS = 0 + 181
                                                        ,




  CURLOPT_REDIR_PROTOCOLS = 0 + 182
                                                              ,


  CURLOPT_SSH_KNOWNHOSTS = 10000 + 183,



  CURLOPT_SSH_KEYFUNCTION = 20000 + 184,


  CURLOPT_SSH_KEYDATA = 10000 + 185,


  CURLOPT_MAIL_FROM = 10000 + 186,


  CURLOPT_MAIL_RCPT = 10000 + 187,


  CURLOPT_FTP_USE_PRET = 0 + 188,


  CURLOPT_RTSP_REQUEST = 0 + 189,


  CURLOPT_RTSP_SESSION_ID = 10000 + 190,


  CURLOPT_RTSP_STREAM_URI = 10000 + 191,


  CURLOPT_RTSP_TRANSPORT = 10000 + 192,


  CURLOPT_RTSP_CLIENT_CSEQ = 0 + 193,


  CURLOPT_RTSP_SERVER_CSEQ = 0 + 194,


  CURLOPT_INTERLEAVEDATA = 10000 + 195,


  CURLOPT_INTERLEAVEFUNCTION = 20000 + 196,


  CURLOPT_WILDCARDMATCH = 0 + 197,



  CURLOPT_CHUNK_BGN_FUNCTION = 20000 + 198,



  CURLOPT_CHUNK_END_FUNCTION = 20000 + 199,


  CURLOPT_FNMATCH_FUNCTION = 20000 + 200,


  CURLOPT_CHUNK_DATA = 10000 + 201,


  CURLOPT_FNMATCH_DATA = 10000 + 202,


  CURLOPT_RESOLVE = 10000 + 203,


  CURLOPT_TLSAUTH_USERNAME = 10000 + 204,


  CURLOPT_TLSAUTH_PASSWORD = 10000 + 205,


  CURLOPT_TLSAUTH_TYPE = 10000 + 206,
# 1839 "../include/curl/curl.h"
  CURLOPT_TRANSFER_ENCODING = 0 + 207,



  CURLOPT_CLOSESOCKETFUNCTION = 20000 + 208,
  CURLOPT_CLOSESOCKETDATA = 10000 + 209,


  CURLOPT_GSSAPI_DELEGATION = 0 + 210,



  CURLOPT_DNS_SERVERS = 10000 + 211,



  CURLOPT_ACCEPTTIMEOUT_MS = 0 + 212,


  CURLOPT_TCP_KEEPALIVE = 0 + 213,


  CURLOPT_TCP_KEEPIDLE = 0 + 214,
  CURLOPT_TCP_KEEPINTVL = 0 + 215,


  CURLOPT_SSL_OPTIONS = 0 + 216,


  CURLOPT_MAIL_AUTH = 10000 + 217,


  CURLOPT_SASL_IR = 0 + 218,




  CURLOPT_XFERINFOFUNCTION = 20000 + 219,


  CURLOPT_XOAUTH2_BEARER = 10000 + 220,




  CURLOPT_DNS_INTERFACE = 10000 + 221,



  CURLOPT_DNS_LOCAL_IP4 = 10000 + 222,



  CURLOPT_DNS_LOCAL_IP6 = 10000 + 223,


  CURLOPT_LOGIN_OPTIONS = 10000 + 224,


  CURLOPT_SSL_ENABLE_NPN = 0 + 225
                                              ,


  CURLOPT_SSL_ENABLE_ALPN = 0 + 226,



  CURLOPT_EXPECT_100_TIMEOUT_MS = 0 + 227,



  CURLOPT_PROXYHEADER = 10000 + 228,


  CURLOPT_HEADEROPT = 0 + 229,



  CURLOPT_PINNEDPUBLICKEY = 10000 + 230,


  CURLOPT_UNIX_SOCKET_PATH = 10000 + 231,


  CURLOPT_SSL_VERIFYSTATUS = 0 + 232,


  CURLOPT_SSL_FALSESTART = 0 + 233,


  CURLOPT_PATH_AS_IS = 0 + 234,


  CURLOPT_PROXY_SERVICE_NAME = 10000 + 235,


  CURLOPT_SERVICE_NAME = 10000 + 236,


  CURLOPT_PIPEWAIT = 0 + 237,


  CURLOPT_DEFAULT_PROTOCOL = 10000 + 238,


  CURLOPT_STREAM_WEIGHT = 0 + 239,


  CURLOPT_STREAM_DEPENDS = 10000 + 240,


  CURLOPT_STREAM_DEPENDS_E = 10000 + 241,


  CURLOPT_TFTP_NO_OPTIONS = 0 + 242,



  CURLOPT_CONNECT_TO = 10000 + 243,


  CURLOPT_TCP_FASTOPEN = 0 + 244,



  CURLOPT_KEEP_SENDING_ON_ERROR = 0 + 245,



  CURLOPT_PROXY_CAINFO = 10000 + 246,



  CURLOPT_PROXY_CAPATH = 10000 + 247,



  CURLOPT_PROXY_SSL_VERIFYPEER = 0 + 248,




  CURLOPT_PROXY_SSL_VERIFYHOST = 0 + 249,



  CURLOPT_PROXY_SSLVERSION = 0 + 250,


  CURLOPT_PROXY_TLSAUTH_USERNAME = 10000 + 251,


  CURLOPT_PROXY_TLSAUTH_PASSWORD = 10000 + 252,


  CURLOPT_PROXY_TLSAUTH_TYPE = 10000 + 253,


  CURLOPT_PROXY_SSLCERT = 10000 + 254,



  CURLOPT_PROXY_SSLCERTTYPE = 10000 + 255,


  CURLOPT_PROXY_SSLKEY = 10000 + 256,



  CURLOPT_PROXY_SSLKEYTYPE = 10000 + 257,


  CURLOPT_PROXY_KEYPASSWD = 10000 + 258,


  CURLOPT_PROXY_SSL_CIPHER_LIST = 10000 + 259,


  CURLOPT_PROXY_CRLFILE = 10000 + 260,



  CURLOPT_PROXY_SSL_OPTIONS = 0 + 261,


  CURLOPT_PRE_PROXY = 10000 + 262,



  CURLOPT_PROXY_PINNEDPUBLICKEY = 10000 + 263,


  CURLOPT_ABSTRACT_UNIX_SOCKET = 10000 + 264,


  CURLOPT_SUPPRESS_CONNECT_HEADERS = 0 + 265,


  CURLOPT_REQUEST_TARGET = 10000 + 266,


  CURLOPT_SOCKS5_AUTH = 0 + 267,


  CURLOPT_SSH_COMPRESSION = 0 + 268,


  CURLOPT_MIMEPOST = 10000 + 269,



  CURLOPT_TIMEVALUE_LARGE = 30000 + 270,


  CURLOPT_HAPPY_EYEBALLS_TIMEOUT_MS = 0 + 271,


  CURLOPT_RESOLVER_START_FUNCTION = 20000 + 272,


  CURLOPT_RESOLVER_START_DATA = 10000 + 273,


  CURLOPT_HAPROXYPROTOCOL = 0 + 274,


  CURLOPT_DNS_SHUFFLE_ADDRESSES = 0 + 275,


  CURLOPT_TLS13_CIPHERS = 10000 + 276,
  CURLOPT_PROXY_TLS13_CIPHERS = 10000 + 277,


  CURLOPT_DISALLOW_USERNAME_IN_URL = 0 + 278,


  CURLOPT_DOH_URL = 10000 + 279,


  CURLOPT_UPLOAD_BUFFERSIZE = 0 + 280,


  CURLOPT_UPKEEP_INTERVAL_MS = 0 + 281,


  CURLOPT_CURLU = 10000 + 282,


  CURLOPT_TRAILERFUNCTION = 20000 + 283,


  CURLOPT_TRAILERDATA = 10000 + 284,


  CURLOPT_HTTP09_ALLOWED = 0 + 285,


  CURLOPT_ALTSVC_CTRL = 0 + 286,


  CURLOPT_ALTSVC = 10000 + 287,



  CURLOPT_MAXAGE_CONN = 0 + 288,


  CURLOPT_SASL_AUTHZID = 10000 + 289,


  CURLOPT_MAIL_RCPT_ALLOWFAILS = 0 + 290,


  CURLOPT_SSLCERT_BLOB = 40000 + 291,
  CURLOPT_SSLKEY_BLOB = 40000 + 292,
  CURLOPT_PROXY_SSLCERT_BLOB = 40000 + 293,
  CURLOPT_PROXY_SSLKEY_BLOB = 40000 + 294,
  CURLOPT_ISSUERCERT_BLOB = 40000 + 295,


  CURLOPT_PROXY_ISSUERCERT = 10000 + 296,
  CURLOPT_PROXY_ISSUERCERT_BLOB = 40000 + 297,





  CURLOPT_SSL_EC_CURVES = 10000 + 298,


  CURLOPT_HSTS_CTRL = 0 + 299,

  CURLOPT_HSTS = 10000 + 300,


  CURLOPT_HSTSREADFUNCTION = 20000 + 301,
  CURLOPT_HSTSREADDATA = 10000 + 302,


  CURLOPT_HSTSWRITEFUNCTION = 20000 + 303,
  CURLOPT_HSTSWRITEDATA = 10000 + 304,


  CURLOPT_AWS_SIGV4 = 10000 + 305,


  CURLOPT_DOH_SSL_VERIFYPEER = 0 + 306,


  CURLOPT_DOH_SSL_VERIFYHOST = 0 + 307,


  CURLOPT_DOH_SSL_VERIFYSTATUS = 0 + 308,



  CURLOPT_CAINFO_BLOB = 40000 + 309,



  CURLOPT_PROXY_CAINFO_BLOB = 40000 + 310,


  CURLOPT_SSH_HOST_PUBLIC_KEY_SHA256 = 10000 + 311,



  CURLOPT_PREREQFUNCTION = 20000 + 312,


  CURLOPT_PREREQDATA = 10000 + 313,



  CURLOPT_MAXLIFETIME_CONN = 0 + 314,


  CURLOPT_MIME_OPTIONS = 0 + 315,



  CURLOPT_SSH_HOSTKEYFUNCTION = 20000 + 316,


  CURLOPT_SSH_HOSTKEYDATA = 10000 + 317,





  CURLOPT_PROTOCOLS_STR = 10000 + 318,


  CURLOPT_REDIR_PROTOCOLS_STR = 10000 + 319,


  CURLOPT_WS_OPTIONS = 0 + 320,


  CURLOPT_CA_CACHE_TIMEOUT = 0 + 321,


  CURLOPT_QUICK_EXIT = 0 + 322,


  CURLOPT_HAPROXY_CLIENT_IP = 10000 + 323,


  CURLOPT_SERVER_RESPONSE_TIMEOUT_MS = 0 + 324,

  CURLOPT_LASTENTRY
} CURLoption;
# 2258 "../include/curl/curl.h"
enum {
  CURL_HTTP_VERSION_NONE,


  CURL_HTTP_VERSION_1_0,
  CURL_HTTP_VERSION_1_1,
  CURL_HTTP_VERSION_2_0,
  CURL_HTTP_VERSION_2TLS,
  CURL_HTTP_VERSION_2_PRIOR_KNOWLEDGE,

  CURL_HTTP_VERSION_3 = 30,


  CURL_HTTP_VERSION_3ONLY = 31,



  CURL_HTTP_VERSION_LAST
};
# 2286 "../include/curl/curl.h"
enum {
    CURL_RTSPREQ_NONE,
    CURL_RTSPREQ_OPTIONS,
    CURL_RTSPREQ_DESCRIBE,
    CURL_RTSPREQ_ANNOUNCE,
    CURL_RTSPREQ_SETUP,
    CURL_RTSPREQ_PLAY,
    CURL_RTSPREQ_PAUSE,
    CURL_RTSPREQ_TEARDOWN,
    CURL_RTSPREQ_GET_PARAMETER,
    CURL_RTSPREQ_SET_PARAMETER,
    CURL_RTSPREQ_RECORD,
    CURL_RTSPREQ_RECEIVE,
    CURL_RTSPREQ_LAST
};


enum CURL_NETRC_OPTION {
  CURL_NETRC_IGNORED,

  CURL_NETRC_OPTIONAL,

  CURL_NETRC_REQUIRED,


  CURL_NETRC_LAST
};

enum {
  CURL_SSLVERSION_DEFAULT,
  CURL_SSLVERSION_TLSv1,
  CURL_SSLVERSION_SSLv2,
  CURL_SSLVERSION_SSLv3,
  CURL_SSLVERSION_TLSv1_0,
  CURL_SSLVERSION_TLSv1_1,
  CURL_SSLVERSION_TLSv1_2,
  CURL_SSLVERSION_TLSv1_3,

  CURL_SSLVERSION_LAST
};

enum {
  CURL_SSLVERSION_MAX_NONE = 0,
  CURL_SSLVERSION_MAX_DEFAULT = (CURL_SSLVERSION_TLSv1 << 16),
  CURL_SSLVERSION_MAX_TLSv1_0 = (CURL_SSLVERSION_TLSv1_0 << 16),
  CURL_SSLVERSION_MAX_TLSv1_1 = (CURL_SSLVERSION_TLSv1_1 << 16),
  CURL_SSLVERSION_MAX_TLSv1_2 = (CURL_SSLVERSION_TLSv1_2 << 16),
  CURL_SSLVERSION_MAX_TLSv1_3 = (CURL_SSLVERSION_TLSv1_3 << 16),


  CURL_SSLVERSION_MAX_LAST = (CURL_SSLVERSION_LAST << 16)
};

enum CURL_TLSAUTH {
  CURL_TLSAUTH_NONE,
  CURL_TLSAUTH_SRP,
  CURL_TLSAUTH_LAST
};
# 2357 "../include/curl/curl.h"
typedef enum {
  CURL_TIMECOND_NONE,

  CURL_TIMECOND_IFMODSINCE,
  CURL_TIMECOND_IFUNMODSINCE,
  CURL_TIMECOND_LASTMOD,

  CURL_TIMECOND_LAST
} curl_TimeCond;






 int curl_strequal(const char *s1, const char *s2);
 int curl_strnequal(const char *s1, const char *s2, size_t n);


typedef struct curl_mime curl_mime;
typedef struct curl_mimepart curl_mimepart;
# 2390 "../include/curl/curl.h"
 curl_mime *curl_mime_init(CURL *easy);
# 2399 "../include/curl/curl.h"
 void curl_mime_free(curl_mime *mime);
# 2409 "../include/curl/curl.h"
 curl_mimepart *curl_mime_addpart(curl_mime *mime);
# 2418 "../include/curl/curl.h"
 CURLcode curl_mime_name(curl_mimepart *part, const char *name);
# 2427 "../include/curl/curl.h"
 CURLcode curl_mime_filename(curl_mimepart *part,
                                        const char *filename);
# 2437 "../include/curl/curl.h"
 CURLcode curl_mime_type(curl_mimepart *part, const char *mimetype);
# 2446 "../include/curl/curl.h"
 CURLcode curl_mime_encoder(curl_mimepart *part,
                                       const char *encoding);
# 2456 "../include/curl/curl.h"
 CURLcode curl_mime_data(curl_mimepart *part,
                                    const char *data, size_t datasize);
# 2466 "../include/curl/curl.h"
 CURLcode curl_mime_filedata(curl_mimepart *part,
                                        const char *filename);
# 2476 "../include/curl/curl.h"
 CURLcode curl_mime_data_cb(curl_mimepart *part,
                                       curl_off_t datasize,
                                       curl_read_callback readfunc,
                                       curl_seek_callback seekfunc,
                                       curl_free_callback freefunc,
                                       void *arg);
# 2490 "../include/curl/curl.h"
 CURLcode curl_mime_subparts(curl_mimepart *part,
                                        curl_mime *subparts);







 CURLcode curl_mime_headers(curl_mimepart *part,
                                       struct curl_slist *headers,
                                       int take_ownership);

typedef enum {

  CURLFORM_NOTHING ,
  CURLFORM_COPYNAME ,
  CURLFORM_PTRNAME ,
  CURLFORM_NAMELENGTH ,
  CURLFORM_COPYCONTENTS ,
  CURLFORM_PTRCONTENTS ,
  CURLFORM_CONTENTSLENGTH ,
  CURLFORM_FILECONTENT ,
  CURLFORM_ARRAY ,
  CURLFORM_OBSOLETE,
  CURLFORM_FILE ,

  CURLFORM_BUFFER ,
  CURLFORM_BUFFERPTR ,
  CURLFORM_BUFFERLENGTH ,

  CURLFORM_CONTENTTYPE ,
  CURLFORM_CONTENTHEADER ,
  CURLFORM_FILENAME ,
  CURLFORM_END,
  CURLFORM_OBSOLETE2,

  CURLFORM_STREAM ,
  CURLFORM_CONTENTLEN
                           ,

  CURLFORM_LASTENTRY
} CURLformoption;


struct curl_forms {
  CURLformoption option;
  const char *value;
};
# 2556 "../include/curl/curl.h"
typedef enum {
  CURL_FORMADD_OK ,

  CURL_FORMADD_MEMORY ,
  CURL_FORMADD_OPTION_TWICE ,
  CURL_FORMADD_NULL ,
  CURL_FORMADD_UNKNOWN_OPTION ,
  CURL_FORMADD_INCOMPLETE ,
  CURL_FORMADD_ILLEGAL_ARRAY ,

  CURL_FORMADD_DISABLED ,

  CURL_FORMADD_LAST
} CURLFORMcode;
# 2580 "../include/curl/curl.h"
 CURLFORMcode
curl_formadd(struct curl_httppost **httppost,
             struct curl_httppost **last_post,
             ...);
# 2593 "../include/curl/curl.h"
typedef size_t (*curl_formget_callback)(void *arg, const char *buf,
                                        size_t len);
# 2606 "../include/curl/curl.h"
 int
curl_formget(struct curl_httppost *form, void *arg,
             curl_formget_callback append);







 void
curl_formfree(struct curl_httppost *form);
# 2627 "../include/curl/curl.h"
 char *curl_getenv(const char *variable);
# 2636 "../include/curl/curl.h"
 char *curl_version(void);
# 2647 "../include/curl/curl.h"
 char *curl_easy_escape(CURL *handle,
                                   const char *string,
                                   int length);


 char *curl_escape(const char *string,
                              int length);
# 2667 "../include/curl/curl.h"
 char *curl_easy_unescape(CURL *handle,
                                     const char *string,
                                     int length,
                                     int *outlength);


 char *curl_unescape(const char *string,
                                int length);
# 2684 "../include/curl/curl.h"
 void curl_free(void *p);
# 2698 "../include/curl/curl.h"
 CURLcode curl_global_init(long flags);
# 2713 "../include/curl/curl.h"
 CURLcode curl_global_init_mem(long flags,
                                          curl_malloc_callback m,
                                          curl_free_callback f,
                                          curl_realloc_callback r,
                                          curl_strdup_callback s,
                                          curl_calloc_callback c);
# 2728 "../include/curl/curl.h"
 void curl_global_cleanup(void);
# 2742 "../include/curl/curl.h"
 CURLcode curl_global_trace(const char *config);


struct curl_slist {
  char *data;
  struct curl_slist *next;
};
# 2776 "../include/curl/curl.h"
struct curl_ssl_backend {
  curl_sslbackend id;
  const char *name;
};
typedef struct curl_ssl_backend curl_ssl_backend;

typedef enum {
  CURLSSLSET_OK = 0,
  CURLSSLSET_UNKNOWN_BACKEND,
  CURLSSLSET_TOO_LATE,
  CURLSSLSET_NO_BACKENDS
} CURLsslset;

 CURLsslset curl_global_sslset(curl_sslbackend id, const char *name,
                                          const curl_ssl_backend ***avail);
# 2800 "../include/curl/curl.h"
 struct curl_slist *curl_slist_append(struct curl_slist *list,
                                                 const char *data);
# 2810 "../include/curl/curl.h"
 void curl_slist_free_all(struct curl_slist *list);
# 2821 "../include/curl/curl.h"
 time_t curl_getdate(const char *p, const time_t *unused);



struct curl_certinfo {
  int num_of_certs;
  struct curl_slist **certinfo;



};




struct curl_tlssessioninfo {
  curl_sslbackend backend;
  void *internals;
};
# 2851 "../include/curl/curl.h"
typedef enum {
  CURLINFO_NONE,
  CURLINFO_EFFECTIVE_URL = 0x100000 + 1,
  CURLINFO_RESPONSE_CODE = 0x200000 + 2,
  CURLINFO_TOTAL_TIME = 0x300000 + 3,
  CURLINFO_NAMELOOKUP_TIME = 0x300000 + 4,
  CURLINFO_CONNECT_TIME = 0x300000 + 5,
  CURLINFO_PRETRANSFER_TIME = 0x300000 + 6,
  CURLINFO_SIZE_UPLOAD
                            = 0x300000 + 7,
  CURLINFO_SIZE_UPLOAD_T = 0x600000 + 7,
  CURLINFO_SIZE_DOWNLOAD
                      
                            = 0x300000 + 8,
  CURLINFO_SIZE_DOWNLOAD_T = 0x600000 + 8,
  CURLINFO_SPEED_DOWNLOAD
                      
                            = 0x300000 + 9,
  CURLINFO_SPEED_DOWNLOAD_T = 0x600000 + 9,
  CURLINFO_SPEED_UPLOAD
                      
                            = 0x300000 + 10,
  CURLINFO_SPEED_UPLOAD_T = 0x600000 + 10,
  CURLINFO_HEADER_SIZE = 0x200000 + 11,
  CURLINFO_REQUEST_SIZE = 0x200000 + 12,
  CURLINFO_SSL_VERIFYRESULT = 0x200000 + 13,
  CURLINFO_FILETIME = 0x200000 + 14,
  CURLINFO_FILETIME_T = 0x600000 + 14,
  CURLINFO_CONTENT_LENGTH_DOWNLOAD
                      

                            = 0x300000 + 15,
  CURLINFO_CONTENT_LENGTH_DOWNLOAD_T = 0x600000 + 15,
  CURLINFO_CONTENT_LENGTH_UPLOAD
                      

                            = 0x300000 + 16,
  CURLINFO_CONTENT_LENGTH_UPLOAD_T = 0x600000 + 16,
  CURLINFO_STARTTRANSFER_TIME = 0x300000 + 17,
  CURLINFO_CONTENT_TYPE = 0x100000 + 18,
  CURLINFO_REDIRECT_TIME = 0x300000 + 19,
  CURLINFO_REDIRECT_COUNT = 0x200000 + 20,
  CURLINFO_PRIVATE = 0x100000 + 21,
  CURLINFO_HTTP_CONNECTCODE = 0x200000 + 22,
  CURLINFO_HTTPAUTH_AVAIL = 0x200000 + 23,
  CURLINFO_PROXYAUTH_AVAIL = 0x200000 + 24,
  CURLINFO_OS_ERRNO = 0x200000 + 25,
  CURLINFO_NUM_CONNECTS = 0x200000 + 26,
  CURLINFO_SSL_ENGINES = 0x400000 + 27,
  CURLINFO_COOKIELIST = 0x400000 + 28,
  CURLINFO_LASTSOCKET
                            = 0x200000 + 29,
  CURLINFO_FTP_ENTRY_PATH = 0x100000 + 30,
  CURLINFO_REDIRECT_URL = 0x100000 + 31,
  CURLINFO_PRIMARY_IP = 0x100000 + 32,
  CURLINFO_APPCONNECT_TIME = 0x300000 + 33,
  CURLINFO_CERTINFO = 0x400000 + 34,
  CURLINFO_CONDITION_UNMET = 0x200000 + 35,
  CURLINFO_RTSP_SESSION_ID = 0x100000 + 36,
  CURLINFO_RTSP_CLIENT_CSEQ = 0x200000 + 37,
  CURLINFO_RTSP_SERVER_CSEQ = 0x200000 + 38,
  CURLINFO_RTSP_CSEQ_RECV = 0x200000 + 39,
  CURLINFO_PRIMARY_PORT = 0x200000 + 40,
  CURLINFO_LOCAL_IP = 0x100000 + 41,
  CURLINFO_LOCAL_PORT = 0x200000 + 42,
  CURLINFO_TLS_SESSION
                            = 0x400000 + 43,
  CURLINFO_ACTIVESOCKET = 0x500000 + 44,
  CURLINFO_TLS_SSL_PTR = 0x400000 + 45,
  CURLINFO_HTTP_VERSION = 0x200000 + 46,
  CURLINFO_PROXY_SSL_VERIFYRESULT = 0x200000 + 47,
  CURLINFO_PROTOCOL
                            = 0x200000 + 48,
  CURLINFO_SCHEME = 0x100000 + 49,
  CURLINFO_TOTAL_TIME_T = 0x600000 + 50,
  CURLINFO_NAMELOOKUP_TIME_T = 0x600000 + 51,
  CURLINFO_CONNECT_TIME_T = 0x600000 + 52,
  CURLINFO_PRETRANSFER_TIME_T = 0x600000 + 53,
  CURLINFO_STARTTRANSFER_TIME_T = 0x600000 + 54,
  CURLINFO_REDIRECT_TIME_T = 0x600000 + 55,
  CURLINFO_APPCONNECT_TIME_T = 0x600000 + 56,
  CURLINFO_RETRY_AFTER = 0x600000 + 57,
  CURLINFO_EFFECTIVE_METHOD = 0x100000 + 58,
  CURLINFO_PROXY_ERROR = 0x200000 + 59,
  CURLINFO_REFERER = 0x100000 + 60,
  CURLINFO_CAINFO = 0x100000 + 61,
  CURLINFO_CAPATH = 0x100000 + 62,
  CURLINFO_XFER_ID = 0x600000 + 63,
  CURLINFO_CONN_ID = 0x600000 + 64,
  CURLINFO_QUEUE_TIME_T = 0x600000 + 65,
  CURLINFO_USED_PROXY = 0x200000 + 66,
  CURLINFO_LASTONE = 66
} CURLINFO;





typedef enum {
  CURLCLOSEPOLICY_NONE,

  CURLCLOSEPOLICY_OLDEST,
  CURLCLOSEPOLICY_LEAST_RECENTLY_USED,
  CURLCLOSEPOLICY_LEAST_TRAFFIC,
  CURLCLOSEPOLICY_SLOWEST,
  CURLCLOSEPOLICY_CALLBACK,

  CURLCLOSEPOLICY_LAST
} curl_closepolicy;
# 2974 "../include/curl/curl.h"
typedef enum {
  CURL_LOCK_DATA_NONE = 0,




  CURL_LOCK_DATA_SHARE,
  CURL_LOCK_DATA_COOKIE,
  CURL_LOCK_DATA_DNS,
  CURL_LOCK_DATA_SSL_SESSION,
  CURL_LOCK_DATA_CONNECT,
  CURL_LOCK_DATA_PSL,
  CURL_LOCK_DATA_HSTS,
  CURL_LOCK_DATA_LAST
} curl_lock_data;


typedef enum {
  CURL_LOCK_ACCESS_NONE = 0,
  CURL_LOCK_ACCESS_SHARED = 1,
  CURL_LOCK_ACCESS_SINGLE = 2,
  CURL_LOCK_ACCESS_LAST
} curl_lock_access;

typedef void (*curl_lock_function)(CURL *handle,
                                   curl_lock_data data,
                                   curl_lock_access locktype,
                                   void *userptr);
typedef void (*curl_unlock_function)(CURL *handle,
                                     curl_lock_data data,
                                     void *userptr);


typedef enum {
  CURLSHE_OK,
  CURLSHE_BAD_OPTION,
  CURLSHE_IN_USE,
  CURLSHE_INVALID,
  CURLSHE_NOMEM,
  CURLSHE_NOT_BUILT_IN,
  CURLSHE_LAST
} CURLSHcode;

typedef enum {
  CURLSHOPT_NONE,
  CURLSHOPT_SHARE,
  CURLSHOPT_UNSHARE,
  CURLSHOPT_LOCKFUNC,
  CURLSHOPT_UNLOCKFUNC,
  CURLSHOPT_USERDATA,

  CURLSHOPT_LAST
} CURLSHoption;

 CURLSH *curl_share_init(void);
 CURLSHcode curl_share_setopt(CURLSH *share, CURLSHoption option,
                                         ...);
 CURLSHcode curl_share_cleanup(CURLSH *share);





typedef enum {
  CURLVERSION_FIRST,
  CURLVERSION_SECOND,
  CURLVERSION_THIRD,
  CURLVERSION_FOURTH,
  CURLVERSION_FIFTH,
  CURLVERSION_SIXTH,
  CURLVERSION_SEVENTH,
  CURLVERSION_EIGHTH,
  CURLVERSION_NINTH,
  CURLVERSION_TENTH,
  CURLVERSION_ELEVENTH,
  CURLVERSION_LAST
} CURLversion;
# 3059 "../include/curl/curl.h"
struct curl_version_info_data {
  CURLversion age;
  const char *version;
  unsigned int version_num;
  const char *host;
  int features;
  const char *ssl_version;
  long ssl_version_num;
  const char *libz_version;

  const char * const *protocols;


  const char *ares;
  int ares_num;


  const char *libidn;




  int iconv_ver_num;

  const char *libssh_version;


  unsigned int brotli_ver_num;

  const char *brotli_version;


  unsigned int nghttp2_ver_num;

  const char *nghttp2_version;
  const char *quic_version;



  const char *cainfo;

  const char *capath;



  unsigned int zstd_ver_num;

  const char *zstd_version;


  const char *hyper_version;


  const char *gsasl_version;



  const char * const *feature_names;
};
typedef struct curl_version_info_data curl_version_info_data;
# 3165 "../include/curl/curl.h"
 curl_version_info_data *curl_version_info(CURLversion);
# 3176 "../include/curl/curl.h"
 const char *curl_easy_strerror(CURLcode);
# 3187 "../include/curl/curl.h"
 const char *curl_share_strerror(CURLSHcode);
# 3198 "../include/curl/curl.h"
 CURLcode curl_easy_pause(CURL *handle, int bitmask);
# 3215 "../include/curl/curl.h"
# 1 "../include/curl/easy.h" 1
# 34 "../include/curl/easy.h"
struct curl_blob {
  void *data;
  size_t len;
  unsigned int flags;

};

 CURL *curl_easy_init(void);
 CURLcode curl_easy_setopt(CURL *curl, CURLoption option, ...);
 CURLcode curl_easy_perform(CURL *curl);
 void curl_easy_cleanup(CURL *curl);
# 59 "../include/curl/easy.h"
 CURLcode curl_easy_getinfo(CURL *curl, CURLINFO info, ...);
# 74 "../include/curl/easy.h"
 CURL *curl_easy_duphandle(CURL *curl);
# 87 "../include/curl/easy.h"
 void curl_easy_reset(CURL *curl);
# 97 "../include/curl/easy.h"
 CURLcode curl_easy_recv(CURL *curl, void *buffer, size_t buflen,
                                    size_t *n);
# 108 "../include/curl/easy.h"
 CURLcode curl_easy_send(CURL *curl, const void *buffer,
                                    size_t buflen, size_t *n);
# 119 "../include/curl/easy.h"
 CURLcode curl_easy_upkeep(CURL *curl);
# 3216 "../include/curl/curl.h" 2
# 1 "../include/curl/multi.h" 1
# 51 "../include/curl/multi.h"
# 1 "../include/curl/curl.h" 1
# 52 "../include/curl/multi.h" 2
# 60 "../include/curl/multi.h"
typedef void CURLM;


typedef enum {
  CURLM_CALL_MULTI_PERFORM = -1,

  CURLM_OK,
  CURLM_BAD_HANDLE,
  CURLM_BAD_EASY_HANDLE,
  CURLM_OUT_OF_MEMORY,
  CURLM_INTERNAL_ERROR,
  CURLM_BAD_SOCKET,
  CURLM_UNKNOWN_OPTION,
  CURLM_ADDED_ALREADY,

  CURLM_RECURSIVE_API_CALL,

  CURLM_WAKEUP_FAILURE,
  CURLM_BAD_FUNCTION_ARGUMENT,
  CURLM_ABORTED_BY_CALLBACK,
  CURLM_UNRECOVERABLE_POLL,
  CURLM_LAST
} CURLMcode;
# 94 "../include/curl/multi.h"
typedef enum {
  CURLMSG_NONE,
  CURLMSG_DONE,

  CURLMSG_LAST
} CURLMSG;

struct CURLMsg {
  CURLMSG msg;
  CURL *easy_handle;
  union {
    void *whatever;
    CURLcode result;
  } data;
};
typedef struct CURLMsg CURLMsg;
# 118 "../include/curl/multi.h"
struct curl_waitfd {
  curl_socket_t fd;
  short events;
  short revents;
};
# 131 "../include/curl/multi.h"
 CURLM *curl_multi_init(void);
# 140 "../include/curl/multi.h"
 CURLMcode curl_multi_add_handle(CURLM *multi_handle,
                                            CURL *curl_handle);
# 150 "../include/curl/multi.h"
 CURLMcode curl_multi_remove_handle(CURLM *multi_handle,
                                               CURL *curl_handle);
# 162 "../include/curl/multi.h"
 CURLMcode curl_multi_fdset(CURLM *multi_handle,
                                       fd_set *read_fd_set,
                                       fd_set *write_fd_set,
                                       fd_set *exc_fd_set,
                                       int *max_fd);
# 176 "../include/curl/multi.h"
 CURLMcode curl_multi_wait(CURLM *multi_handle,
                                      struct curl_waitfd extra_fds[],
                                      unsigned int extra_nfds,
                                      int timeout_ms,
                                      int *ret);
# 190 "../include/curl/multi.h"
 CURLMcode curl_multi_poll(CURLM *multi_handle,
                                      struct curl_waitfd extra_fds[],
                                      unsigned int extra_nfds,
                                      int timeout_ms,
                                      int *ret);
# 203 "../include/curl/multi.h"
 CURLMcode curl_multi_wakeup(CURLM *multi_handle);
# 221 "../include/curl/multi.h"
 CURLMcode curl_multi_perform(CURLM *multi_handle,
                                         int *running_handles);
# 234 "../include/curl/multi.h"
 CURLMcode curl_multi_cleanup(CURLM *multi_handle);
# 264 "../include/curl/multi.h"
 CURLMsg *curl_multi_info_read(CURLM *multi_handle,
                                          int *msgs_in_queue);
# 276 "../include/curl/multi.h"
 const char *curl_multi_strerror(CURLMcode);
# 299 "../include/curl/multi.h"
typedef int (*curl_socket_callback)(CURL *easy,
                                    curl_socket_t s,
                                    int what,
                                    void *userp,

                                    void *socketp);
# 316 "../include/curl/multi.h"
typedef int (*curl_multi_timer_callback)(CURLM *multi,
                                         long timeout_ms,
                                         void *userp);


 CURLMcode
curl_multi_socket(CURLM *multi_handle, curl_socket_t s, int *running_handles);

 CURLMcode curl_multi_socket_action(CURLM *multi_handle,
                                               curl_socket_t s,
                                               int ev_bitmask,
                                               int *running_handles);

 CURLMcode
curl_multi_socket_all(CURLM *multi_handle, int *running_handles);
# 348 "../include/curl/multi.h"
 CURLMcode curl_multi_timeout(CURLM *multi_handle,
                                         long *milliseconds);

typedef enum {

  CURLMOPT_SOCKETFUNCTION = 20000 + 1,


  CURLMOPT_SOCKETDATA = 10000 + 2,


  CURLMOPT_PIPELINING = 0 + 3,


  CURLMOPT_TIMERFUNCTION = 20000 + 4,


  CURLMOPT_TIMERDATA = 10000 + 5,


  CURLMOPT_MAXCONNECTS = 0 + 6,


  CURLMOPT_MAX_HOST_CONNECTIONS = 0 + 7,


  CURLMOPT_MAX_PIPELINE_LENGTH = 0 + 8,



  CURLMOPT_CONTENT_LENGTH_PENALTY_SIZE = 30000 + 9,



  CURLMOPT_CHUNK_LENGTH_PENALTY_SIZE = 30000 + 10,


  CURLMOPT_PIPELINING_SITE_BL = 10000 + 11,


  CURLMOPT_PIPELINING_SERVER_BL = 10000 + 12,


  CURLMOPT_MAX_TOTAL_CONNECTIONS = 0 + 13,


  CURLMOPT_PUSHFUNCTION = 20000 + 14,


  CURLMOPT_PUSHDATA = 10000 + 15,


  CURLMOPT_MAX_CONCURRENT_STREAMS = 0 + 16,

  CURLMOPT_LASTENTRY
} CURLMoption;
# 413 "../include/curl/multi.h"
 CURLMcode curl_multi_setopt(CURLM *multi_handle,
                                        CURLMoption option, ...);
# 426 "../include/curl/multi.h"
 CURLMcode curl_multi_assign(CURLM *multi_handle,
                                        curl_socket_t sockfd, void *sockp);
# 439 "../include/curl/multi.h"
 CURL **curl_multi_get_handles(CURLM *multi_handle);
# 454 "../include/curl/multi.h"
struct curl_pushheaders;

 char *curl_pushheader_bynum(struct curl_pushheaders *h,
                                        size_t num);
 char *curl_pushheader_byname(struct curl_pushheaders *h,
                                         const char *name);

typedef int (*curl_push_callback)(CURL *parent,
                                  CURL *easy,
                                  size_t num_headers,
                                  struct curl_pushheaders *headers,
                                  void *userp);
# 3217 "../include/curl/curl.h" 2
# 1 "../include/curl/urlapi.h" 1
# 34 "../include/curl/urlapi.h"
typedef enum {
  CURLUE_OK,
  CURLUE_BAD_HANDLE,
  CURLUE_BAD_PARTPOINTER,
  CURLUE_MALFORMED_INPUT,
  CURLUE_BAD_PORT_NUMBER,
  CURLUE_UNSUPPORTED_SCHEME,
  CURLUE_URLDECODE,
  CURLUE_OUT_OF_MEMORY,
  CURLUE_USER_NOT_ALLOWED,
  CURLUE_UNKNOWN_PART,
  CURLUE_NO_SCHEME,
  CURLUE_NO_USER,
  CURLUE_NO_PASSWORD,
  CURLUE_NO_OPTIONS,
  CURLUE_NO_HOST,
  CURLUE_NO_PORT,
  CURLUE_NO_QUERY,
  CURLUE_NO_FRAGMENT,
  CURLUE_NO_ZONEID,
  CURLUE_BAD_FILE_URL,
  CURLUE_BAD_FRAGMENT,
  CURLUE_BAD_HOSTNAME,
  CURLUE_BAD_IPV6,
  CURLUE_BAD_LOGIN,
  CURLUE_BAD_PASSWORD,
  CURLUE_BAD_PATH,
  CURLUE_BAD_QUERY,
  CURLUE_BAD_SCHEME,
  CURLUE_BAD_SLASHES,
  CURLUE_BAD_USER,
  CURLUE_LACKS_IDN,
  CURLUE_TOO_LARGE,
  CURLUE_LAST
} CURLUcode;

typedef enum {
  CURLUPART_URL,
  CURLUPART_SCHEME,
  CURLUPART_USER,
  CURLUPART_PASSWORD,
  CURLUPART_OPTIONS,
  CURLUPART_HOST,
  CURLUPART_PORT,
  CURLUPART_PATH,
  CURLUPART_QUERY,
  CURLUPART_FRAGMENT,
  CURLUPART_ZONEID
} CURLUPart;
# 103 "../include/curl/urlapi.h"
typedef struct Curl_URL CURLU;





 CURLU *curl_url(void);






 void curl_url_cleanup(CURLU *handle);





 CURLU *curl_url_dup(const CURLU *in);






 CURLUcode curl_url_get(const CURLU *handle, CURLUPart what,
                                   char **part, unsigned int flags);






 CURLUcode curl_url_set(CURLU *handle, CURLUPart what,
                                   const char *part, unsigned int flags);






 const char *curl_url_strerror(CURLUcode);
# 3218 "../include/curl/curl.h" 2
# 1 "../include/curl/options.h" 1
# 31 "../include/curl/options.h"
typedef enum {
  CURLOT_LONG,
  CURLOT_VALUES,
  CURLOT_OFF_T,
  CURLOT_OBJECT,
  CURLOT_STRING,
  CURLOT_SLIST,
  CURLOT_CBPTR,
  CURLOT_BLOB,
  CURLOT_FUNCTION
} curl_easytype;
# 51 "../include/curl/options.h"
struct curl_easyoption {
  const char *name;
  CURLoption id;
  curl_easytype type;
  unsigned int flags;
};

 const struct curl_easyoption *
curl_easy_option_by_name(const char *name);

 const struct curl_easyoption *
curl_easy_option_by_id(CURLoption id);

 const struct curl_easyoption *
curl_easy_option_next(const struct curl_easyoption *prev);
# 3219 "../include/curl/curl.h" 2
# 1 "../include/curl/header.h" 1
# 31 "../include/curl/header.h"
struct curl_header {
  char *name;
  char *value;
  size_t amount;
  size_t index;
  unsigned int origin;
  void *anchor;
};
# 47 "../include/curl/header.h"
typedef enum {
  CURLHE_OK,
  CURLHE_BADINDEX,
  CURLHE_MISSING,
  CURLHE_NOHEADERS,
  CURLHE_NOREQUEST,
  CURLHE_OUT_OF_MEMORY,
  CURLHE_BAD_ARGUMENT,
  CURLHE_NOT_BUILT_IN
} CURLHcode;

 CURLHcode curl_easy_header(CURL *easy,
                                       const char *name,
                                       size_t index,
                                       unsigned int origin,
                                       int request,
                                       struct curl_header **hout);

 struct curl_header *curl_easy_nextheader(CURL *easy,
                                                     unsigned int origin,
                                                     int request,
                                                     struct curl_header *prev);
# 3220 "../include/curl/curl.h" 2
# 1 "../include/curl/websockets.h" 1
# 31 "../include/curl/websockets.h"
struct curl_ws_frame {
  int age;
  int flags;
  curl_off_t offset;
  curl_off_t bytesleft;
  size_t len;
};
# 55 "../include/curl/websockets.h"
 CURLcode curl_ws_recv(CURL *curl, void *buffer, size_t buflen,
                                  size_t *recv,
                                  const struct curl_ws_frame **metap);
# 70 "../include/curl/websockets.h"
 CURLcode curl_ws_send(CURL *curl, const void *buffer,
                                  size_t buflen, size_t *sent,
                                  curl_off_t fragsize,
                                  unsigned int flags);




 const struct curl_ws_frame *curl_ws_meta(CURL *curl);
# 3221 "../include/curl/curl.h" 2
# 1 "../include/curl/mprintf.h" 1
# 27 "../include/curl/mprintf.h"
# 1 "../../zcc-libc/stdarg.h" 1
typedef void* va_list;
# 28 "../include/curl/mprintf.h" 2
# 1 "../../zcc-libc/stdio.h" 1
typedef unsigned long size_t;


typedef struct _FILE FILE;
extern FILE *stdin;
extern FILE *stdout;
extern FILE *stderr;
FILE* fopen(const char*, const char*);
int fclose(FILE*);
size_t fread(void*, size_t, size_t, FILE*);
size_t fwrite(const void*, size_t, size_t, FILE*);
int fprintf(FILE*, const char*, ...);
int printf(const char*, ...);
int sprintf(char*, const char*, ...);
int snprintf(char*, size_t, const char*, ...);
int vfprintf(FILE*, const char*, void*);
int fflush(FILE*);
int fseek(FILE*, long, int);
long ftell(FILE*);
int remove(const char*);
# 29 "../include/curl/mprintf.h" 2
# 49 "../include/curl/mprintf.h"
 int curl_mprintf(const char *format, ...)
  ;
 int curl_mfprintf(FILE *fd, const char *format, ...)
  ;
 int curl_msprintf(char *buffer, const char *format, ...)
  ;
 int curl_msnprintf(char *buffer, size_t maxlength,
                               const char *format, ...)
  ;
 int curl_mvprintf(const char *format, va_list args)
  ;
 int curl_mvfprintf(FILE *fd, const char *format, va_list args)
  ;
 int curl_mvsprintf(char *buffer, const char *format, va_list args)
  ;
 int curl_mvsnprintf(char *buffer, size_t maxlength,
                                const char *format, va_list args)
  ;
 char *curl_maprintf(const char *format, ...)
  ;
 char *curl_mvaprintf(const char *format, va_list args)
  ;
# 3222 "../include/curl/curl.h" 2





# 1 "../include/curl/typecheck-gcc.h" 1
# 170 "../include/curl/typecheck-gcc.h"
static void _curl_easy_setopt_err_long(void) { __asm__(""); }

static void _curl_easy_setopt_err_curl_off_t(void) { __asm__(""); }

static void _curl_easy_setopt_err_string(void) { __asm__(""); }



static void _curl_easy_setopt_err_write_callback(void) { __asm__(""); }

static void _curl_easy_setopt_err_resolver_start_callback(void) { __asm__(""); }



static void _curl_easy_setopt_err_read_cb(void) { __asm__(""); }

static void _curl_easy_setopt_err_ioctl_cb(void) { __asm__(""); }

static void _curl_easy_setopt_err_sockopt_cb(void) { __asm__(""); }

static void _curl_easy_setopt_err_opensocket_cb(void) { __asm__(""); }



static void _curl_easy_setopt_err_progress_cb(void) { __asm__(""); }

static void _curl_easy_setopt_err_debug_cb(void) { __asm__(""); }

static void _curl_easy_setopt_err_ssl_ctx_cb(void) { __asm__(""); }

static void _curl_easy_setopt_err_conv_cb(void) { __asm__(""); }

static void _curl_easy_setopt_err_seek_cb(void) { __asm__(""); }

static void _curl_easy_setopt_err_cb_data(void) { __asm__(""); }


static void _curl_easy_setopt_err_error_buffer(void) { __asm__(""); }


static void _curl_easy_setopt_err_FILE(void) { __asm__(""); }

static void _curl_easy_setopt_err_postfields(void) { __asm__(""); }

static void _curl_easy_setopt_err_curl_httpost(void) { __asm__(""); }


static void _curl_easy_setopt_err_curl_mimepost(void) { __asm__(""); }


static void _curl_easy_setopt_err_curl_slist(void) { __asm__(""); }

static void _curl_easy_setopt_err_CURLSH(void) { __asm__(""); }


static void _curl_easy_getinfo_err_string(void) { __asm__(""); }

static void _curl_easy_getinfo_err_long(void) { __asm__(""); }

static void _curl_easy_getinfo_err_double(void) { __asm__(""); }

static void _curl_easy_getinfo_err_curl_slist(void) { __asm__(""); }

static void _curl_easy_getinfo_err_curl_tlssesssioninfo(void) { __asm__(""); }


static void _curl_easy_getinfo_err_curl_certinfo(void) { __asm__(""); }


static void _curl_easy_getinfo_err_curl_socket(void) { __asm__(""); }

static void _curl_easy_getinfo_err_curl_off_t(void) { __asm__(""); }
# 552 "../include/curl/typecheck-gcc.h"
typedef size_t (*_curl_read_callback1)(char *, size_t, size_t, void *);
typedef size_t (*_curl_read_callback2)(char *, size_t, size_t, const void *);
typedef size_t (*_curl_read_callback3)(char *, size_t, size_t, FILE *);
typedef size_t (*_curl_read_callback4)(void *, size_t, size_t, void *);
typedef size_t (*_curl_read_callback5)(void *, size_t, size_t, const void *);
typedef size_t (*_curl_read_callback6)(void *, size_t, size_t, FILE *);
# 570 "../include/curl/typecheck-gcc.h"
typedef size_t (*_curl_write_callback1)(const char *, size_t, size_t, void *);
typedef size_t (*_curl_write_callback2)(const char *, size_t, size_t,
                                       const void *);
typedef size_t (*_curl_write_callback3)(const char *, size_t, size_t, FILE *);
typedef size_t (*_curl_write_callback4)(const void *, size_t, size_t, void *);
typedef size_t (*_curl_write_callback5)(const void *, size_t, size_t,
                                       const void *);
typedef size_t (*_curl_write_callback6)(const void *, size_t, size_t, FILE *);
# 587 "../include/curl/typecheck-gcc.h"
typedef curlioerr (*_curl_ioctl_callback1)(CURL *, int, void *);
typedef curlioerr (*_curl_ioctl_callback2)(CURL *, int, const void *);
typedef curlioerr (*_curl_ioctl_callback3)(CURL *, curliocmd, void *);
typedef curlioerr (*_curl_ioctl_callback4)(CURL *, curliocmd, const void *);







typedef int (*_curl_sockopt_callback1)(void *, curl_socket_t, curlsocktype);
typedef int (*_curl_sockopt_callback2)(const void *, curl_socket_t,
                                      curlsocktype);
# 611 "../include/curl/typecheck-gcc.h"
typedef curl_socket_t (*_curl_opensocket_callback1)
  (void *, curlsocktype, struct curl_sockaddr *);
typedef curl_socket_t (*_curl_opensocket_callback2)
  (void *, curlsocktype, const struct curl_sockaddr *);
typedef curl_socket_t (*_curl_opensocket_callback3)
  (const void *, curlsocktype, struct curl_sockaddr *);
typedef curl_socket_t (*_curl_opensocket_callback4)
  (const void *, curlsocktype, const struct curl_sockaddr *);







typedef int (*_curl_progress_callback1)(void *,
    double, double, double, double);
typedef int (*_curl_progress_callback2)(const void *,
    double, double, double, double);
# 643 "../include/curl/typecheck-gcc.h"
typedef int (*_curl_debug_callback1) (CURL *,
    curl_infotype, char *, size_t, void *);
typedef int (*_curl_debug_callback2) (CURL *,
    curl_infotype, char *, size_t, const void *);
typedef int (*_curl_debug_callback3) (CURL *,
    curl_infotype, const char *, size_t, void *);
typedef int (*_curl_debug_callback4) (CURL *,
    curl_infotype, const char *, size_t, const void *);
typedef int (*_curl_debug_callback5) (CURL *,
    curl_infotype, unsigned char *, size_t, void *);
typedef int (*_curl_debug_callback6) (CURL *,
    curl_infotype, unsigned char *, size_t, const void *);
typedef int (*_curl_debug_callback7) (CURL *,
    curl_infotype, const unsigned char *, size_t, void *);
typedef int (*_curl_debug_callback8) (CURL *,
    curl_infotype, const unsigned char *, size_t, const void *);
# 673 "../include/curl/typecheck-gcc.h"
typedef CURLcode (*_curl_ssl_ctx_callback1)(CURL *, void *, void *);
typedef CURLcode (*_curl_ssl_ctx_callback2)(CURL *, void *, const void *);
typedef CURLcode (*_curl_ssl_ctx_callback3)(CURL *, const void *, void *);
typedef CURLcode (*_curl_ssl_ctx_callback4)(CURL *, const void *,
                                            const void *);
# 688 "../include/curl/typecheck-gcc.h"
typedef _curl_ssl_ctx_callback1 _curl_ssl_ctx_callback5;
typedef _curl_ssl_ctx_callback1 _curl_ssl_ctx_callback6;
typedef _curl_ssl_ctx_callback1 _curl_ssl_ctx_callback7;
typedef _curl_ssl_ctx_callback1 _curl_ssl_ctx_callback8;
# 702 "../include/curl/typecheck-gcc.h"
typedef CURLcode (*_curl_conv_callback1)(char *, size_t length);
typedef CURLcode (*_curl_conv_callback2)(const char *, size_t length);
typedef CURLcode (*_curl_conv_callback3)(void *, size_t length);
typedef CURLcode (*_curl_conv_callback4)(const void *, size_t length);







typedef CURLcode (*_curl_seek_callback1)(void *, curl_off_t, int);
typedef CURLcode (*_curl_seek_callback2)(const void *, curl_off_t, int);
# 3228 "../include/curl/curl.h" 2
# 29 "cookie.h" 2

struct Cookie {
  struct Cookie *next;
  char *name;
  char *value;
  char *path;
  char *spath;
  char *domain;
  curl_off_t expires;
  
# 38 "cookie.h" 3 4
 _Bool 
# 38 "cookie.h"
      tailmatch;
  
# 39 "cookie.h" 3 4
 _Bool 
# 39 "cookie.h"
      secure;
  
# 40 "cookie.h" 3 4
 _Bool 
# 40 "cookie.h"
      livecookie;
  
# 41 "cookie.h" 3 4
 _Bool 
# 41 "cookie.h"
      httponly;
  int creationtime;
  unsigned char prefix;
};
# 55 "cookie.h"
struct CookieInfo {

  struct Cookie *cookies[63];
  curl_off_t next_expiration;
  int numcookies;
  int lastct;
  
# 61 "cookie.h" 3 4
 _Bool 
# 61 "cookie.h"
      running;
  
# 62 "cookie.h" 3 4
 _Bool 
# 62 "cookie.h"
      newsession;
};
# 103 "cookie.h"
struct Curl_easy;





struct Cookie *Curl_cookie_add(struct Curl_easy *data,
                               struct CookieInfo *c, 
# 110 "cookie.h" 3 4
                                                    _Bool 
# 110 "cookie.h"
                                                         header,
                               
# 111 "cookie.h" 3 4
                              _Bool 
# 111 "cookie.h"
                                   noexpiry, const char *lineptr,
                               const char *domain, const char *path,
                               
# 113 "cookie.h" 3 4
                              _Bool 
# 113 "cookie.h"
                                   secure);

struct Cookie *Curl_cookie_getlist(struct Curl_easy *data,
                                   struct CookieInfo *c, const char *host,
                                   const char *path, 
# 117 "cookie.h" 3 4
                                                    _Bool 
# 117 "cookie.h"
                                                         secure);
void Curl_cookie_freelist(struct Cookie *cookies);
void Curl_cookie_clearall(struct CookieInfo *cookies);
void Curl_cookie_clearsess(struct CookieInfo *cookies);
# 126 "urldata.h" 2
# 1 "psl.h" 1
# 127 "urldata.h" 2
# 1 "formdata.h" 1
# 128 "urldata.h" 2


# 1 "../../zcc-libc/netinet/in.h" 1
# 1 "../../zcc-libc/sys/socket.h" 1
struct sockaddr { unsigned short sa_family; char sa_data[14]; };
struct msghdr { void* msg_name; int msg_namelen; void* msg_iov; int msg_iovlen; void* msg_control; int msg_controllen; int msg_flags; };
struct sockaddr_in { short sin_family; unsigned short sin_port; struct in_addr { unsigned long s_addr; } sin_addr; char sin_zero[8]; };



int socket(int, int, int);
int bind(int, const struct sockaddr*, int);
int recvfrom(int, void*, int, int, struct sockaddr*, int*);
int sendto(int, const void*, int, int, const struct sockaddr*, int);
int getsockname(int, struct sockaddr*, int*);
# 2 "../../zcc-libc/netinet/in.h" 2
unsigned short htons(unsigned short);
unsigned long htonl(unsigned long);
unsigned long ntohl(unsigned long);
unsigned short ntohs(unsigned short);
# 131 "urldata.h" 2





# 1 "timeval.h" 1
# 29 "timeval.h"
# 1 "timediff.h" 1
# 31 "timediff.h"
typedef curl_off_t timediff_t;
# 45 "timediff.h"
struct timeval *curlx_mstotv(struct timeval *tv, timediff_t ms);




timediff_t curlx_tvtoms(struct timeval *tv);
# 30 "timeval.h" 2

struct curltime {
  time_t tv_sec;
  int tv_usec;
};

struct curltime Curl_now(void);







timediff_t Curl_timediff(struct curltime newer, struct curltime older);







timediff_t Curl_timediff_ceil(struct curltime newer, struct curltime older);







timediff_t Curl_timediff_us(struct curltime newer, struct curltime older);
# 137 "urldata.h" 2



# 1 "http_chunks.h" 1
# 29 "http_chunks.h"
# 1 "dynbuf.h" 1
# 47 "dynbuf.h"
struct dynbuf {
  char *bufr;
  size_t leng;
  size_t allc;
  size_t toobig;



};

void curlx_dyn_init(struct dynbuf *s,size_t toobig);
void curlx_dyn_free(struct dynbuf *s);
CURLcode curlx_dyn_addn(struct dynbuf *s,const void *mem,size_t len)
  ;
CURLcode curlx_dyn_add(struct dynbuf *s,const char *str)
  ;
CURLcode curlx_dyn_addf(struct dynbuf *s, const char *fmt, ...)
  ;
CURLcode curlx_dyn_vaddf(struct dynbuf *s, const char *fmt, va_list ap)
  ;
void curlx_dyn_reset(struct dynbuf *s);
CURLcode curlx_dyn_tail(struct dynbuf *s,size_t trail);
CURLcode curlx_dyn_setlen(struct dynbuf *s,size_t set);
char *curlx_dyn_ptr(const struct dynbuf *s);
unsigned char *curlx_dyn_uptr(const struct dynbuf *s);
size_t curlx_dyn_len(const struct dynbuf *s);



int Curl_dyn_vprintf(struct dynbuf *dyn, const char *format, va_list ap_save);
# 30 "http_chunks.h" 2

struct connectdata;
# 40 "http_chunks.h"
typedef enum {


  CHUNK_HEX,


  CHUNK_LF,



  CHUNK_DATA,




  CHUNK_POSTLF,




  CHUNK_STOP,



  CHUNK_TRAILER,



  CHUNK_TRAILER_CR,





  CHUNK_TRAILER_POSTCR,


  CHUNK_DONE,


  CHUNK_FAILED
} ChunkyState;

typedef enum {
  CHUNKE_OK = 0,
  CHUNKE_TOO_LONG_HEX = 1,
  CHUNKE_ILLEGAL_HEX,
  CHUNKE_BAD_CHUNK,
  CHUNKE_BAD_ENCODING,
  CHUNKE_OUT_OF_MEMORY,
  CHUNKE_PASSTHRU_ERROR
} CHUNKcode;

struct Curl_chunker {
  curl_off_t datasize;
  ChunkyState state;
  CHUNKcode last_code;
  struct dynbuf trailer;
  unsigned char hexindex;
  char hexbuffer[(8 * 2) + 1];
  bit ignore_body:1;
};


void Curl_httpchunk_init(struct Curl_easy *data, struct Curl_chunker *ch,
                         
# 105 "http_chunks.h" 3 4
                        _Bool 
# 105 "http_chunks.h"
                             ignore_body);
void Curl_httpchunk_free(struct Curl_easy *data, struct Curl_chunker *ch);
void Curl_httpchunk_reset(struct Curl_easy *data, struct Curl_chunker *ch,
                          
# 108 "http_chunks.h" 3 4
                         _Bool 
# 108 "http_chunks.h"
                              ignore_body);
# 126 "http_chunks.h"
CURLcode Curl_httpchunk_read(struct Curl_easy *data, struct Curl_chunker *ch,
                             char *buf, size_t blen, size_t *pconsumed);





# 132 "http_chunks.h" 3 4
_Bool 
# 132 "http_chunks.h"
    Curl_httpchunk_is_done(struct Curl_easy *data, struct Curl_chunker *ch);

extern const struct Curl_cwtype Curl_httpchunk_unencoder;

extern const struct Curl_crtype Curl_httpchunk_encoder;




CURLcode Curl_httpchunk_add_reader(struct Curl_easy *data);
# 141 "urldata.h" 2
# 1 "hostip.h" 1
# 28 "hostip.h"
# 1 "hash.h" 1
# 29 "hash.h"
# 1 "../../zcc-libc/stddef.h" 1



typedef unsigned long size_t;
# 30 "hash.h" 2

# 1 "llist.h" 1
# 28 "llist.h"
# 1 "../../zcc-libc/stddef.h" 1



typedef unsigned long size_t;
# 29 "llist.h" 2

typedef void (*Curl_llist_dtor)(void *, void *);

struct Curl_llist_element {
  void *ptr;
  struct Curl_llist_element *prev;
  struct Curl_llist_element *next;
};

struct Curl_llist {
  struct Curl_llist_element *head;
  struct Curl_llist_element *tail;
  Curl_llist_dtor dtor;
  size_t size;
};

void Curl_llist_init(struct Curl_llist *, Curl_llist_dtor);
void Curl_llist_insert_next(struct Curl_llist *, struct Curl_llist_element *,
                            const void *, struct Curl_llist_element *node);
void Curl_llist_remove(struct Curl_llist *, struct Curl_llist_element *,
                       void *);
size_t Curl_llist_count(struct Curl_llist *);
void Curl_llist_destroy(struct Curl_llist *, void *);
# 32 "hash.h" 2


typedef size_t (*hash_function) (void *key,
                                 size_t key_length,
                                 size_t slots_num);




typedef size_t (*comp_function) (void *key1,
                                 size_t key1_len,
                                 void *key2,
                                 size_t key2_len);

typedef void (*Curl_hash_dtor)(void *);

struct Curl_hash {
  struct Curl_llist *table;


  hash_function hash_func;


  comp_function comp_func;
  Curl_hash_dtor dtor;
  int slots;
  size_t size;
};

struct Curl_hash_element {
  struct Curl_llist_element list;
  void *ptr;
  size_t key_len;
  char key[1];
};

struct Curl_hash_iterator {
  struct Curl_hash *hash;
  int slot_index;
  struct Curl_llist_element *current_element;
};

void Curl_hash_init(struct Curl_hash *h,
                    int slots,
                    hash_function hfunc,
                    comp_function comparator,
                    Curl_hash_dtor dtor);

void *Curl_hash_add(struct Curl_hash *h, void *key, size_t key_len, void *p);
int Curl_hash_delete(struct Curl_hash *h, void *key, size_t key_len);
void *Curl_hash_pick(struct Curl_hash *, void *key, size_t key_len);
void Curl_hash_apply(struct Curl_hash *h, void *user,
                     void (*cb)(void *user, void *ptr));

void Curl_hash_destroy(struct Curl_hash *h);
void Curl_hash_clean(struct Curl_hash *h);
void Curl_hash_clean_with_criterium(struct Curl_hash *h, void *user,
                                    int (*comp)(void *, void *));
size_t Curl_hash_str(void *key, size_t key_length, size_t slots_num);
size_t Curl_str_key_compare(void *k1, size_t key1_len, void *k2,
                            size_t key2_len);
void Curl_hash_start_iterate(struct Curl_hash *hash,
                             struct Curl_hash_iterator *iter);
struct Curl_hash_element *
Curl_hash_next_element(struct Curl_hash_iterator *iter);

void Curl_hash_print(struct Curl_hash *h,
                     void (*func)(void *));
# 29 "hostip.h" 2
# 1 "curl_addrinfo.h" 1
# 30 "curl_addrinfo.h"
# 1 "../../zcc-libc/netinet/in.h" 1
# 1 "../../zcc-libc/sys/socket.h" 1
struct sockaddr { unsigned short sa_family; char sa_data[14]; };
struct msghdr { void* msg_name; int msg_namelen; void* msg_iov; int msg_iovlen; void* msg_control; int msg_controllen; int msg_flags; };
struct sockaddr_in { short sin_family; unsigned short sin_port; struct in_addr { unsigned long s_addr; } sin_addr; char sin_zero[8]; };



int socket(int, int, int);
int bind(int, const struct sockaddr*, int);
int recvfrom(int, void*, int, int, struct sockaddr*, int*);
int sendto(int, const void*, int, int, const struct sockaddr*, int);
int getsockname(int, struct sockaddr*, int*);
# 2 "../../zcc-libc/netinet/in.h" 2
unsigned short htons(unsigned short);
unsigned long htonl(unsigned long);
unsigned long ntohl(unsigned long);
unsigned short ntohs(unsigned short);
# 31 "curl_addrinfo.h" 2


# 1 "../../zcc-libc/netdb.h" 1
struct hostent { char *h_name; char **h_aliases; int h_addrtype; int h_length; char **h_addr_list; };

struct hostent* gethostbyname(const char*);
# 34 "curl_addrinfo.h" 2


# 1 "../../zcc-libc/arpa/inet.h" 1
# 1 "../../zcc-libc/netinet/in.h" 1
# 1 "../../zcc-libc/sys/socket.h" 1
struct sockaddr { unsigned short sa_family; char sa_data[14]; };
struct msghdr { void* msg_name; int msg_namelen; void* msg_iov; int msg_iovlen; void* msg_control; int msg_controllen; int msg_flags; };
struct sockaddr_in { short sin_family; unsigned short sin_port; struct in_addr { unsigned long s_addr; } sin_addr; char sin_zero[8]; };



int socket(int, int, int);
int bind(int, const struct sockaddr*, int);
int recvfrom(int, void*, int, int, struct sockaddr*, int*);
int sendto(int, const void*, int, int, const struct sockaddr*, int);
int getsockname(int, struct sockaddr*, int*);
# 2 "../../zcc-libc/netinet/in.h" 2
unsigned short htons(unsigned short);
unsigned long htonl(unsigned long);
unsigned long ntohl(unsigned long);
unsigned short ntohs(unsigned short);
# 2 "../../zcc-libc/arpa/inet.h" 2
# 37 "curl_addrinfo.h" 2
# 52 "curl_addrinfo.h"
struct Curl_addrinfo {
  int ai_flags;
  int ai_family;
  int ai_socktype;
  int ai_protocol;
  curl_socklen_t ai_addrlen;
  char *ai_canonname;
  struct sockaddr *ai_addr;
  struct Curl_addrinfo *ai_next;
};

void
Curl_freeaddrinfo(struct Curl_addrinfo *cahead);


int
Curl_getaddrinfo_ex(const char *nodename,
                    const char *servname,
                    const struct addrinfo *hints,
                    struct Curl_addrinfo **result);


struct Curl_addrinfo *
Curl_he2ai(const struct hostent *he, int port);

struct Curl_addrinfo *
Curl_ip2addr(int af, const void *inaddr, const char *hostname, int port);

struct Curl_addrinfo *Curl_str2addr(char *dotted, int port);
# 30 "hostip.h" 2

# 1 "asyn.h" 1
# 30 "asyn.h"
struct addrinfo;
struct hostent;
struct Curl_easy;
struct connectdata;
struct Curl_dns_entry;
# 49 "asyn.h"
int Curl_resolver_global_init(void);





void Curl_resolver_global_cleanup(void);
# 65 "asyn.h"
CURLcode Curl_resolver_init(struct Curl_easy *easy, void **resolver);
# 74 "asyn.h"
void Curl_resolver_cleanup(void *resolver);
# 84 "asyn.h"
CURLcode Curl_resolver_duphandle(struct Curl_easy *easy, void **to,
                                 void *from);
# 96 "asyn.h"
void Curl_resolver_cancel(struct Curl_easy *data);
# 109 "asyn.h"
void Curl_resolver_kill(struct Curl_easy *data);
# 119 "asyn.h"
int Curl_resolver_getsock(struct Curl_easy *data, curl_socket_t *sock);
# 130 "asyn.h"
CURLcode Curl_resolver_is_resolved(struct Curl_easy *data,
                                   struct Curl_dns_entry **dns);
# 144 "asyn.h"
CURLcode Curl_resolver_wait_resolv(struct Curl_easy *data,
                                   struct Curl_dns_entry **dnsentry);
# 158 "asyn.h"
struct Curl_addrinfo *Curl_resolver_getaddrinfo(struct Curl_easy *data,
                                                const char *hostname,
                                                int port,
                                                int *waitp);
# 32 "hostip.h" 2

# 1 "../../zcc-libc/setjmp.h" 1
typedef int jmp_buf[64];
int setjmp(jmp_buf);
void longjmp(jmp_buf, int);
# 34 "hostip.h" 2
# 47 "hostip.h"
struct addrinfo;
struct hostent;
struct Curl_easy;
struct connectdata;
# 59 "hostip.h"
struct Curl_hash *Curl_global_host_cache_init(void);

struct Curl_dns_entry {
  struct Curl_addrinfo *addr;

  time_t timestamp;

  long inuse;

  int hostport;

  char hostname[1];
};


# 73 "hostip.h" 3 4
_Bool 
# 73 "hostip.h"
    Curl_host_is_ipnum(const char *hostname);
# 83 "hostip.h"
enum resolve_t {
  CURLRESOLV_TIMEDOUT = -2,
  CURLRESOLV_ERROR = -1,
  CURLRESOLV_RESOLVED = 0,
  CURLRESOLV_PENDING = 1
};
enum resolve_t Curl_resolv(struct Curl_easy *data,
                           const char *hostname,
                           int port,
                           
# 92 "hostip.h" 3 4
                          _Bool 
# 92 "hostip.h"
                               allowDOH,
                           struct Curl_dns_entry **dnsentry);
enum resolve_t Curl_resolv_timeout(struct Curl_easy *data,
                                   const char *hostname, int port,
                                   struct Curl_dns_entry **dnsentry,
                                   timediff_t timeoutms);
# 112 "hostip.h"

# 112 "hostip.h" 3 4
_Bool 
# 112 "hostip.h"
    Curl_ipvalid(struct Curl_easy *data, struct connectdata *conn);
# 121 "hostip.h"
struct Curl_addrinfo *Curl_getaddrinfo(struct Curl_easy *data,
                                       const char *hostname,
                                       int port,
                                       int *waitp);



void Curl_resolv_unlock(struct Curl_easy *data,
                        struct Curl_dns_entry *dns);


void Curl_init_dnscache(struct Curl_hash *hash, int hashsize);


void Curl_hostcache_prune(struct Curl_easy *data);


struct Curl_addrinfo *Curl_ipv4_resolve_r(const char *hostname, int port);

CURLcode Curl_once_resolved(struct Curl_easy *data, 
# 140 "hostip.h" 3 4
                                                   _Bool 
# 140 "hostip.h"
                                                        *protocol_connect);







CURLcode Curl_addrinfo_callback(struct Curl_easy *data,
                                int status,
                                struct Curl_addrinfo *ai);






void Curl_printable_address(const struct Curl_addrinfo *ip,
                            char *buf, size_t bufsize);
# 168 "hostip.h"
struct Curl_dns_entry *
Curl_fetch_addr(struct Curl_easy *data,
                const char *hostname,
                int port);






struct Curl_dns_entry *
Curl_cache_addr(struct Curl_easy *data, struct Curl_addrinfo *addr,
                const char *hostname, size_t hostlen, int port);
# 191 "hostip.h"
CURLcode Curl_set_dns_servers(struct Curl_easy *data, char *servers);





CURLcode Curl_set_dns_interface(struct Curl_easy *data,
                                const char *interf);





CURLcode Curl_set_dns_local_ip4(struct Curl_easy *data,
                                const char *local_ip4);





CURLcode Curl_set_dns_local_ip6(struct Curl_easy *data,
                                const char *local_ip6);




void Curl_hostcache_clean(struct Curl_easy *data, struct Curl_hash *hash);




CURLcode Curl_loadhostpairs(struct Curl_easy *data);
CURLcode Curl_resolv_check(struct Curl_easy *data,
                           struct Curl_dns_entry **dns);
int Curl_resolv_getsock(struct Curl_easy *data,
                        curl_socket_t *socks);

CURLcode Curl_resolver_error(struct Curl_easy *data);
# 142 "urldata.h" 2

# 1 "splay.h" 1
# 29 "splay.h"
struct Curl_tree {
  struct Curl_tree *smaller;
  struct Curl_tree *larger;
  struct Curl_tree *samen;
  struct Curl_tree *samep;
  struct curltime key;
  void *payload;
};

struct Curl_tree *Curl_splay(struct curltime i,
                             struct Curl_tree *t);

struct Curl_tree *Curl_splayinsert(struct curltime key,
                                   struct Curl_tree *t,
                                   struct Curl_tree *newnode);

struct Curl_tree *Curl_splaygetbest(struct curltime key,
                                    struct Curl_tree *t,
                                    struct Curl_tree **removed);

int Curl_splayremove(struct Curl_tree *t,
                     struct Curl_tree *removenode,
                     struct Curl_tree **newroot);
# 144 "urldata.h" 2

# 1 "dynhds.h" 1
# 31 "dynhds.h"
struct dynbuf;





struct dynhds_entry {
  char *name;
  char *value;
  size_t namelen;
  size_t valuelen;
};

struct dynhds {
  struct dynhds_entry **hds;
  size_t hds_len;
  size_t hds_allc;
  size_t max_entries;
  size_t strs_len;
  size_t max_strs_size;
  int opts;
};
# 62 "dynhds.h"
void Curl_dynhds_init(struct dynhds *dynhds, size_t max_entries,
                      size_t max_strs_size);



void Curl_dynhds_free(struct dynhds *dynhds);





void Curl_dynhds_reset(struct dynhds *dynhds);




size_t Curl_dynhds_count(struct dynhds *dynhds);





void Curl_dynhds_set_opts(struct dynhds *dynhds, int opts);




struct dynhds_entry *Curl_dynhds_getn(struct dynhds *dynhds, size_t n);




struct dynhds_entry *Curl_dynhds_get(struct dynhds *dynhds,
                                     const char *name, size_t namelen);
struct dynhds_entry *Curl_dynhds_cget(struct dynhds *dynhds, const char *name);





# 101 "dynhds.h" 3 4
_Bool 
# 101 "dynhds.h"
    Curl_dynhds_contains(struct dynhds *dynhds,
                          const char *name, size_t namelen);

# 103 "dynhds.h" 3 4
_Bool 
# 103 "dynhds.h"
    Curl_dynhds_ccontains(struct dynhds *dynhds, const char *name);





size_t Curl_dynhds_count_name(struct dynhds *dynhds,
                              const char *name, size_t namelen);





size_t Curl_dynhds_ccount_name(struct dynhds *dynhds, const char *name);





CURLcode Curl_dynhds_add(struct dynhds *dynhds,
                         const char *name, size_t namelen,
                         const char *value, size_t valuelen);




CURLcode Curl_dynhds_cadd(struct dynhds *dynhds,
                          const char *name, const char *value);





size_t Curl_dynhds_remove(struct dynhds *dynhds,
                          const char *name, size_t namelen);
size_t Curl_dynhds_cremove(struct dynhds *dynhds, const char *name);







CURLcode Curl_dynhds_set(struct dynhds *dynhds,
                         const char *name, size_t namelen,
                         const char *value, size_t valuelen);

CURLcode Curl_dynhds_cset(struct dynhds *dynhds,
                          const char *name, const char *value);






CURLcode Curl_dynhds_h1_cadd_line(struct dynhds *dynhds, const char *line);






CURLcode Curl_dynhds_h1_add_line(struct dynhds *dynhds,
                                 const char *line, size_t line_len);





CURLcode Curl_dynhds_h1_dprint(struct dynhds *dynhds, struct dynbuf *dbuf);
# 146 "urldata.h" 2
# 1 "request.h" 1
# 31 "request.h"
# 1 "bufq.h" 1
# 35 "bufq.h"
struct buf_chunk {
  struct buf_chunk *next;
  size_t dlen;
  size_t r_offset;
  size_t w_offset;
  union {
    unsigned char data[1];
    void *dummy;
  } x;
};
# 53 "bufq.h"
struct bufc_pool {
  struct buf_chunk *spare;
  size_t chunk_size;
  size_t spare_count;
  size_t spare_max;
};

void Curl_bufcp_init(struct bufc_pool *pool,
                     size_t chunk_size, size_t spare_max);

void Curl_bufcp_free(struct bufc_pool *pool);
# 94 "bufq.h"
struct bufq {
  struct buf_chunk *head;
  struct buf_chunk *tail;
  struct buf_chunk *spare;
  struct bufc_pool *pool;
  size_t chunk_count;
  size_t max_chunks;
  size_t chunk_size;
  int opts;
};
# 125 "bufq.h"
void Curl_bufq_init(struct bufq *q, size_t chunk_size, size_t max_chunks);





void Curl_bufq_init2(struct bufq *q, size_t chunk_size,
                     size_t max_chunks, int opts);

void Curl_bufq_initp(struct bufq *q, struct bufc_pool *pool,
                     size_t max_chunks, int opts);





void Curl_bufq_reset(struct bufq *q);




void Curl_bufq_free(struct bufq *q);




size_t Curl_bufq_len(const struct bufq *q);







size_t Curl_bufq_space(const struct bufq *q);





# 164 "bufq.h" 3 4
_Bool 
# 164 "bufq.h"
    Curl_bufq_is_empty(const struct bufq *q);





# 169 "bufq.h" 3 4
_Bool 
# 169 "bufq.h"
    Curl_bufq_is_full(const struct bufq *q);







ssize_t Curl_bufq_write(struct bufq *q,
                        const unsigned char *buf, size_t len,
                        CURLcode *err);

CURLcode Curl_bufq_cwrite(struct bufq *q,
                         const char *buf, size_t len,
                         size_t *pnwritten);







ssize_t Curl_bufq_read(struct bufq *q, unsigned char *buf, size_t len,
                        CURLcode *err);

CURLcode Curl_bufq_cread(struct bufq *q, char *buf, size_t len,
                         size_t *pnread);
# 206 "bufq.h"

# 206 "bufq.h" 3 4
_Bool 
# 206 "bufq.h"
    Curl_bufq_peek(struct bufq *q,
                    const unsigned char **pbuf, size_t *plen);


# 209 "bufq.h" 3 4
_Bool 
# 209 "bufq.h"
    Curl_bufq_peek_at(struct bufq *q, size_t offset,
                       const unsigned char **pbuf, size_t *plen);






void Curl_bufq_skip(struct bufq *q, size_t amount);

typedef ssize_t Curl_bufq_writer(void *writer_ctx,
                                 const unsigned char *buf, size_t len,
                                 CURLcode *err);
# 231 "bufq.h"
ssize_t Curl_bufq_pass(struct bufq *q, Curl_bufq_writer *writer,
                       void *writer_ctx, CURLcode *err);

typedef ssize_t Curl_bufq_reader(void *reader_ctx,
                                 unsigned char *buf, size_t len,
                                 CURLcode *err);
# 247 "bufq.h"
ssize_t Curl_bufq_slurp(struct bufq *q, Curl_bufq_reader *reader,
                        void *reader_ctx, CURLcode *err);







ssize_t Curl_bufq_sipn(struct bufq *q, size_t max_len,
                       Curl_bufq_reader *reader, void *reader_ctx,
                       CURLcode *err);
# 267 "bufq.h"
ssize_t Curl_bufq_write_pass(struct bufq *q,
                             const unsigned char *buf, size_t len,
                             Curl_bufq_writer *writer, void *writer_ctx,
                             CURLcode *err);
# 32 "request.h" 2


struct UserDefined;

enum expect100 {
  EXP100_SEND_DATA,
  EXP100_AWAITING_CONTINUE,
  EXP100_SENDING_REQUEST,

  EXP100_FAILED
};

enum upgrade101 {
  UPGR101_INIT,
  UPGR101_WS,
  UPGR101_H2,
  UPGR101_RECEIVED,
  UPGR101_WORKING
};
# 60 "request.h"
struct SingleRequest {
  curl_off_t size;
  curl_off_t maxdownload;

  curl_off_t bytecount;
  curl_off_t writebytecount;

  struct curltime start;
  unsigned int headerbytecount;

  unsigned int allheadercount;
  unsigned int deductheadercount;





  int headerline;

  curl_off_t offset;

  int httpversion;
  int httpcode;

  int keepon;
  enum upgrade101 upgr101;



  struct Curl_cwriter *writer_stack;


  struct Curl_creader *reader_stack;
  struct bufq sendbuf;
  size_t sendbuf_hds_len;
  time_t timeofdoc;
  long bodywrites;
  char *location;

  char *newurl;




  union {
    struct FILEPROTO *file;
    struct FTP *ftp;
    struct HTTP *http;
    struct IMAP *imap;
    struct ldapreqinfo *ldap;
    struct MQTT *mqtt;
    struct POP3 *pop3;
    struct RTSP *rtsp;
    struct smb_request *smb;
    struct SMTP *smtp;
    struct SSHPROTO *ssh;
    struct TELNET *telnet;
  } p;






  bit header:1;
  bit done:1;


  bit content_range:1;
  bit download_done:1;
  bit eos_written:1;
  bit eos_read:1;
  bit rewind_read:1;
  bit upload_done:1;
  bit upload_aborted:1;

  bit ignorebody:1;
  bit http_bodyless:1;

  bit chunk:1;
  bit ignore_cl:1;
  bit upload_chunky:1;

  bit getheader:1;
  bit no_body:1;
  bit authneg:1;



  bit sendbuf_init:1;
};




CURLcode Curl_req_init(struct SingleRequest *req);




CURLcode Curl_req_start(struct SingleRequest *req,
                        struct Curl_easy *data);





CURLcode Curl_req_soft_reset(struct SingleRequest *req,
                             struct Curl_easy *data);
# 177 "request.h"
CURLcode Curl_req_done(struct SingleRequest *req,
                       struct Curl_easy *data, 
# 178 "request.h" 3 4
                                              _Bool 
# 178 "request.h"
                                                   aborted);




void Curl_req_free(struct SingleRequest *req, struct Curl_easy *data);





void Curl_req_hard_reset(struct SingleRequest *req, struct Curl_easy *data);
# 200 "request.h"
CURLcode Curl_req_send(struct Curl_easy *data, struct dynbuf *buf);







# 207 "request.h" 3 4
_Bool 
# 207 "request.h"
    Curl_req_done_sending(struct Curl_easy *data);






CURLcode Curl_req_send_more(struct Curl_easy *data);





# 219 "request.h" 3 4
_Bool 
# 219 "request.h"
    Curl_req_want_send(struct Curl_easy *data);





CURLcode Curl_req_abort_sending(struct Curl_easy *data);
# 147 "urldata.h" 2


typedef ssize_t (Curl_send)(struct Curl_easy *data,
                            int sockindex,
                            const void *buf,
                            size_t len,
                            CURLcode *err);


typedef ssize_t (Curl_recv)(struct Curl_easy *data,
                            int sockindex,
                            char *buf,
                            size_t len,
                            CURLcode *err);
# 169 "urldata.h"
# 1 "mime.h" 1
# 44 "mime.h"
enum mimekind {
  MIMEKIND_NONE = 0,
  MIMEKIND_DATA,
  MIMEKIND_FILE,
  MIMEKIND_CALLBACK,
  MIMEKIND_MULTIPART,
  MIMEKIND_LAST
};


enum mimestate {
  MIMESTATE_BEGIN,
  MIMESTATE_CURLHEADERS,
  MIMESTATE_USERHEADERS,
  MIMESTATE_EOH,
  MIMESTATE_BODY,
  MIMESTATE_BOUNDARY1,
  MIMESTATE_BOUNDARY2,
  MIMESTATE_CONTENT,
  MIMESTATE_END,
  MIMESTATE_LAST
};


enum mimestrategy {
  MIMESTRATEGY_MAIL,
  MIMESTRATEGY_FORM,
  MIMESTRATEGY_LAST
};


struct mime_encoder {
  const char * name;
  size_t (*encodefunc)(char *buffer, size_t size, 
# 77 "mime.h" 3 4
                                                         _Bool 
# 77 "mime.h"
                                                              ateof,
                               curl_mimepart *part);
  curl_off_t (*sizefunc)(curl_mimepart *part);
};


struct mime_encoder_state {
  size_t pos;
  size_t bufbeg;
  size_t bufend;
  char buf[256];
};


struct mime_state {
  enum mimestate state;
  void *ptr;
  curl_off_t offset;
};





struct curl_mime {
  curl_mimepart *parent;
  curl_mimepart *firstpart;
  curl_mimepart *lastpart;
  char boundary[(24 + 22) + 1];
  struct mime_state state;
};


struct curl_mimepart {
  curl_mime *parent;
  curl_mimepart *nextpart;
  enum mimekind kind;
  unsigned int flags;
  char *data;
  curl_read_callback readfunc;
  curl_seek_callback seekfunc;
  curl_free_callback freefunc;
  void *arg;
  FILE *fp;
  struct curl_slist *curlheaders;
  struct curl_slist *userheaders;
  char *mimetype;
  char *filename;
  char *name;
  curl_off_t datasize;
  struct mime_state state;
  const struct mime_encoder *encoder;
  struct mime_encoder_state encstate;
  size_t lastreadstatus;
};

CURLcode Curl_mime_add_header(struct curl_slist **slp, const char *fmt, ...)
  ;
# 170 "urldata.h" 2
# 1 "imap.h" 1
# 27 "imap.h"
# 1 "pingpong.h" 1
# 35 "pingpong.h"
struct connectdata;

typedef enum {
  PPTRANSFER_BODY,
  PPTRANSFER_INFO,
  PPTRANSFER_NONE
} curl_pp_transfer;







struct pingpong {
  size_t nread_resp;
  
# 51 "pingpong.h" 3 4
 _Bool 
# 51 "pingpong.h"
      pending_resp;


  char *sendthis;
  size_t sendleft;
  size_t sendsize;
  struct curltime response;

  timediff_t response_time;

  struct dynbuf sendbuf;
  struct dynbuf recvbuf;
  size_t overflow;
  size_t nfinal;





  CURLcode (*statemachine)(struct Curl_easy *data, struct connectdata *conn);
  
# 71 "pingpong.h" 3 4
 _Bool 
# 71 "pingpong.h"
      (*endofresp)(struct Curl_easy *data, struct connectdata *conn,
                    char *ptr, size_t len, int *code);
};
# 88 "pingpong.h"
CURLcode Curl_pp_statemach(struct Curl_easy *data, struct pingpong *pp,
                           
# 89 "pingpong.h" 3 4
                          _Bool 
# 89 "pingpong.h"
                               block, 
# 89 "pingpong.h" 3 4
                                      _Bool 
# 89 "pingpong.h"
                                           disconnecting);


void Curl_pp_init(struct pingpong *pp);



timediff_t Curl_pp_state_timeout(struct Curl_easy *data,
                                 struct pingpong *pp, 
# 97 "pingpong.h" 3 4
                                                     _Bool 
# 97 "pingpong.h"
                                                          disconnecting);
# 110 "pingpong.h"
CURLcode Curl_pp_sendf(struct Curl_easy *data,
                       struct pingpong *pp,
                       const char *fmt, ...) ;
# 124 "pingpong.h"
CURLcode Curl_pp_vsendf(struct Curl_easy *data,
                        struct pingpong *pp,
                        const char *fmt,
                        va_list args) ;






CURLcode Curl_pp_readresp(struct Curl_easy *data,
                          int sockindex,
                          struct pingpong *pp,
                          int *code,
                          size_t *size);


CURLcode Curl_pp_flushsend(struct Curl_easy *data,
                           struct pingpong *pp);


CURLcode Curl_pp_disconnect(struct pingpong *pp);

int Curl_pp_getsock(struct Curl_easy *data, struct pingpong *pp,
                    curl_socket_t *socks);
# 158 "pingpong.h"

# 158 "pingpong.h" 3 4
_Bool 
# 158 "pingpong.h"
    Curl_pp_moredata(struct pingpong *pp);
# 28 "imap.h" 2
# 1 "curl_sasl.h" 1
# 29 "curl_sasl.h"
# 1 "bufref.h" 1
# 30 "bufref.h"
struct bufref {
  void (*dtor)(void *);
  const unsigned char *ptr;
  size_t len;



};


void Curl_bufref_init(struct bufref *br);
void Curl_bufref_set(struct bufref *br, const void *ptr, size_t len,
                     void (*dtor)(void *));
const unsigned char *Curl_bufref_ptr(const struct bufref *br);
size_t Curl_bufref_len(const struct bufref *br);
CURLcode Curl_bufref_memdup(struct bufref *br, const void *ptr, size_t len);
void Curl_bufref_free(struct bufref *br);
# 30 "curl_sasl.h" 2

struct Curl_easy;
struct connectdata;
# 69 "curl_sasl.h"
typedef enum {
  SASL_STOP,
  SASL_PLAIN,
  SASL_LOGIN,
  SASL_LOGIN_PASSWD,
  SASL_EXTERNAL,
  SASL_CRAMMD5,
  SASL_DIGESTMD5,
  SASL_DIGESTMD5_RESP,
  SASL_NTLM,
  SASL_NTLM_TYPE2MSG,
  SASL_GSSAPI,
  SASL_GSSAPI_TOKEN,
  SASL_GSSAPI_NO_DATA,
  SASL_OAUTH2,
  SASL_OAUTH2_RESP,
  SASL_GSASL,
  SASL_CANCEL,
  SASL_FINAL
} saslstate;


typedef enum {
  SASL_IDLE,
  SASL_INPROGRESS,
  SASL_DONE
} saslprogress;


struct SASLproto {
  const char *service;
  CURLcode (*sendauth)(struct Curl_easy *data, const char *mech,
                       const struct bufref *ir);

  CURLcode (*contauth)(struct Curl_easy *data, const char *mech,
                       const struct bufref *contauth);

  CURLcode (*cancelauth)(struct Curl_easy *data, const char *mech);

  CURLcode (*getmessage)(struct Curl_easy *data, struct bufref *out);

  size_t maxirlen;



  int contcode;
  int finalcode;
  unsigned short defmechs;
  unsigned short flags;
};


struct SASL {
  const struct SASLproto *params;
  saslstate state;
  const char *curmech;
  unsigned short authmechs;
  unsigned short prefmech;
  unsigned short authused;
  bit resetprefs:1;
  bit mutual_auth:1;
  bit force_ir:1;
};
# 140 "curl_sasl.h"
void Curl_sasl_cleanup(struct connectdata *conn, unsigned short authused);


unsigned short Curl_sasl_decode_mech(const char *ptr,
                                     size_t maxlen, size_t *len);


CURLcode Curl_sasl_parse_url_auth_option(struct SASL *sasl,
                                         const char *value, size_t len);


void Curl_sasl_init(struct SASL *sasl, struct Curl_easy *data,
                    const struct SASLproto *params);



# 155 "curl_sasl.h" 3 4
_Bool 
# 155 "curl_sasl.h"
    Curl_sasl_can_authenticate(struct SASL *sasl, struct Curl_easy *data);


CURLcode Curl_sasl_start(struct SASL *sasl, struct Curl_easy *data,
                         
# 159 "curl_sasl.h" 3 4
                        _Bool 
# 159 "curl_sasl.h"
                             force_ir, saslprogress *progress);


CURLcode Curl_sasl_continue(struct SASL *sasl, struct Curl_easy *data,
                            int code, saslprogress *progress);
# 29 "imap.h" 2




typedef enum {
  IMAP_STOP,
  IMAP_SERVERGREET,

  IMAP_CAPABILITY,
  IMAP_STARTTLS,
  IMAP_UPGRADETLS,

  IMAP_AUTHENTICATE,
  IMAP_LOGIN,
  IMAP_LIST,
  IMAP_SELECT,
  IMAP_FETCH,
  IMAP_FETCH_FINAL,
  IMAP_APPEND,
  IMAP_APPEND_FINAL,
  IMAP_SEARCH,
  IMAP_LOGOUT,
  IMAP_LAST
} imapstate;





struct IMAP {
  curl_pp_transfer transfer;
  char *mailbox;
  char *uidvalidity;
  char *uid;
  char *mindex;
  char *section;
  char *partial;
  char *query;
  char *custom;
  char *custom_params;
};



struct imap_conn {
  struct pingpong pp;
  struct SASL sasl;
  struct dynbuf dyn;
  char *mailbox;
  char *mailbox_uidvalidity;
  imapstate state;
  char resptag[5];
  unsigned char preftype;
  unsigned char cmdid;
  bit ssldone:1;
  bit preauth:1;
  bit tls_supported:1;
  bit login_disabled:1;
  bit ir_supported:1;
};

extern const struct Curl_handler Curl_handler_imap;
extern const struct Curl_handler Curl_handler_imaps;
# 171 "urldata.h" 2
# 1 "pop3.h" 1
# 33 "pop3.h"
typedef enum {
  POP3_STOP,
  POP3_SERVERGREET,

  POP3_CAPA,
  POP3_STARTTLS,
  POP3_UPGRADETLS,

  POP3_AUTH,
  POP3_APOP,
  POP3_USER,
  POP3_PASS,
  POP3_COMMAND,
  POP3_QUIT,
  POP3_LAST
} pop3state;





struct POP3 {
  curl_pp_transfer transfer;
  char *id;
  char *custom;
};



struct pop3_conn {
  struct pingpong pp;
  pop3state state;
  size_t eob;

  size_t strip;

  struct SASL sasl;
  char *apoptimestamp;
  unsigned char authtypes;
  unsigned char preftype;
  bit ssldone:1;
  bit tls_supported:1;
};

extern const struct Curl_handler Curl_handler_pop3;
extern const struct Curl_handler Curl_handler_pop3s;
# 95 "pop3.h"
CURLcode Curl_pop3_write(struct Curl_easy *data, char *str, size_t nread);
# 172 "urldata.h" 2
# 1 "smtp.h" 1
# 33 "smtp.h"
typedef enum {
  SMTP_STOP,
  SMTP_SERVERGREET,

  SMTP_EHLO,
  SMTP_HELO,
  SMTP_STARTTLS,
  SMTP_UPGRADETLS,

  SMTP_AUTH,
  SMTP_COMMAND,
  SMTP_MAIL,
  SMTP_RCPT,
  SMTP_DATA,
  SMTP_POSTDATA,
  SMTP_QUIT,
  SMTP_LAST
} smtpstate;





struct SMTP {
  curl_pp_transfer transfer;
  char *custom;
  struct curl_slist *rcpt;
  int rcpt_last_error;
  size_t eob;

  bit rcpt_had_ok:1;

  bit trailing_crlf:1;
};



struct smtp_conn {
  struct pingpong pp;
  struct SASL sasl;
  smtpstate state;
  char *domain;
  bit ssldone:1;
  bit tls_supported:1;
  bit size_supported:1;

  bit utf8_supported:1;

  bit auth_supported:1;
};

extern const struct Curl_handler Curl_handler_smtp;
extern const struct Curl_handler Curl_handler_smtps;
# 173 "urldata.h" 2
# 1 "ftp.h" 1
# 32 "ftp.h"
extern const struct Curl_handler Curl_handler_ftp;





CURLcode Curl_GetFTPResponse(struct Curl_easy *data, ssize_t *nread,
                             int *ftpcode);





enum {
  FTP_STOP,
  FTP_WAIT220,

  FTP_AUTH,
  FTP_USER,
  FTP_PASS,
  FTP_ACCT,
  FTP_PBSZ,
  FTP_PROT,
  FTP_CCC,
  FTP_PWD,
  FTP_SYST,
  FTP_NAMEFMT,
  FTP_QUOTE,
  FTP_RETR_PREQUOTE,
  FTP_STOR_PREQUOTE,
  FTP_POSTQUOTE,
  FTP_CWD,
  FTP_MKD,
  FTP_MDTM,
  FTP_TYPE,
  FTP_LIST_TYPE,
  FTP_RETR_TYPE,
  FTP_STOR_TYPE,
  FTP_SIZE,
  FTP_RETR_SIZE,
  FTP_STOR_SIZE,
  FTP_REST,
  FTP_RETR_REST,
  FTP_PORT,
  FTP_PRET,
  FTP_PASV,
  FTP_LIST,
  FTP_RETR,
  FTP_STOR,
  FTP_QUIT,
  FTP_LAST
};
typedef unsigned char ftpstate;

struct ftp_parselist_data;

struct ftp_wc {
  struct ftp_parselist_data *parser;

  struct {
    curl_write_callback write_function;
    FILE *file_descriptor;
  } backup;
};

typedef enum {
  FTPFILE_MULTICWD = 1,
  FTPFILE_NOCWD = 2,
  FTPFILE_SINGLECWD = 3

} curl_ftpfile;





struct FTP {
  char *path;
  char *pathalloc;



  curl_pp_transfer transfer;
  curl_off_t downloadsize;
};




struct ftp_conn {
  struct pingpong pp;
  char *account;
  char *alternative_to_user;
  char *entrypath;
  char *file;
  char **dirs;
  char *newhost;
  char *prevpath;
  char transfertype;

  curl_off_t retr_size_saved;
  char *server_os;
  curl_off_t known_filesize;


  int dirdepth;
  int cwdcount;
  int count1;
  int count2;
  int count3;


  unsigned short newport;
  ftpstate state;
  ftpstate state_saved;

  unsigned char use_ssl;

  unsigned char ccc;
  bit ftp_trying_alternative:1;
  bit dont_check:1;


  bit ctl_valid:1;


  bit cwddone:1;

  bit cwdfail:1;

  bit wait_data_conn:1;
};
# 174 "urldata.h" 2
# 1 "file.h" 1
# 31 "file.h"
struct FILEPROTO {
  char *path;
  char *freepath;

  int fd;
};


extern const struct Curl_handler Curl_handler_file;
# 175 "urldata.h" 2
# 1 "vssh/ssh.h" 1
# 27 "vssh/ssh.h"
# 1 "./curl_setup.h" 1
# 28 "vssh/ssh.h" 2
# 43 "vssh/ssh.h"
typedef enum {
  SSH_NO_STATE = -1,
  SSH_STOP = 0,

  SSH_INIT,
  SSH_S_STARTUP,
  SSH_HOSTKEY,
  SSH_AUTHLIST,
  SSH_AUTH_PKEY_INIT,
  SSH_AUTH_PKEY,
  SSH_AUTH_PASS_INIT,
  SSH_AUTH_PASS,
  SSH_AUTH_AGENT_INIT,
  SSH_AUTH_AGENT_LIST,
  SSH_AUTH_AGENT,
  SSH_AUTH_HOST_INIT,
  SSH_AUTH_HOST,
  SSH_AUTH_KEY_INIT,
  SSH_AUTH_KEY,
  SSH_AUTH_GSSAPI,
  SSH_AUTH_DONE,
  SSH_SFTP_INIT,
  SSH_SFTP_REALPATH,

  SSH_SFTP_QUOTE_INIT,
  SSH_SFTP_POSTQUOTE_INIT,
  SSH_SFTP_QUOTE,
  SSH_SFTP_NEXT_QUOTE,
  SSH_SFTP_QUOTE_STAT,
  SSH_SFTP_QUOTE_SETSTAT,
  SSH_SFTP_QUOTE_SYMLINK,
  SSH_SFTP_QUOTE_MKDIR,
  SSH_SFTP_QUOTE_RENAME,
  SSH_SFTP_QUOTE_RMDIR,
  SSH_SFTP_QUOTE_UNLINK,
  SSH_SFTP_QUOTE_STATVFS,
  SSH_SFTP_GETINFO,
  SSH_SFTP_FILETIME,
  SSH_SFTP_TRANS_INIT,
  SSH_SFTP_UPLOAD_INIT,
  SSH_SFTP_CREATE_DIRS_INIT,
  SSH_SFTP_CREATE_DIRS,
  SSH_SFTP_CREATE_DIRS_MKDIR,
  SSH_SFTP_READDIR_INIT,
  SSH_SFTP_READDIR,
  SSH_SFTP_READDIR_LINK,
  SSH_SFTP_READDIR_BOTTOM,
  SSH_SFTP_READDIR_DONE,
  SSH_SFTP_DOWNLOAD_INIT,
  SSH_SFTP_DOWNLOAD_STAT,
  SSH_SFTP_CLOSE,
  SSH_SFTP_SHUTDOWN,
  SSH_SCP_TRANS_INIT,
  SSH_SCP_UPLOAD_INIT,
  SSH_SCP_DOWNLOAD_INIT,
  SSH_SCP_DOWNLOAD,
  SSH_SCP_DONE,
  SSH_SCP_SEND_EOF,
  SSH_SCP_WAIT_EOF,
  SSH_SCP_WAIT_CLOSE,
  SSH_SCP_CHANNEL_FREE,
  SSH_SESSION_DISCONNECT,
  SSH_SESSION_FREE,
  SSH_QUIT,
  SSH_LAST
} sshstate;





struct SSHPROTO {
  char *path;
# 127 "vssh/ssh.h"
};



struct ssh_conn {
  const char *authlist;


  const char *passphrase;
  char *rsa_pub;
  char *rsa;
  
# 138 "vssh/ssh.h" 3 4
 _Bool 
# 138 "vssh/ssh.h"
      authed;
  
# 139 "vssh/ssh.h" 3 4
 _Bool 
# 139 "vssh/ssh.h"
      acceptfail;

  sshstate state;
  sshstate nextstate;
  CURLcode actualcode;
  struct curl_slist *quote_item;
  char *quote_path1;
  char *quote_path2;

  char *homedir;



  int secondCreateDirs;


  int orig_waitfor;
  char *slash_pos;
# 212 "vssh/ssh.h"
};
# 176 "urldata.h" 2
# 1 "http.h" 1
# 34 "http.h"
# 1 "ws.h" 1
# 35 "http.h" 2

typedef enum {
  HTTPREQ_GET,
  HTTPREQ_POST,
  HTTPREQ_POST_FORM,
  HTTPREQ_POST_MIME,
  HTTPREQ_PUT,
  HTTPREQ_HEAD
} Curl_HttpReq;







extern const struct Curl_handler Curl_handler_http;





struct dynhds;

CURLcode Curl_bump_headersize(struct Curl_easy *data,
                              size_t delta,
                              
# 61 "http.h" 3 4
                             _Bool 
# 61 "http.h"
                                  connect_only);



# 64 "http.h" 3 4
_Bool 
# 64 "http.h"
    Curl_compareheader(const char *headerline,
                        const char *header,
                        const size_t hlen,
                        const char *content,
                        const size_t clen);

char *Curl_copy_header_value(const char *header);

char *Curl_checkProxyheaders(struct Curl_easy *data,
                             const struct connectdata *conn,
                             const char *thisheader,
                             const size_t thislen);
struct HTTP;

CURLcode Curl_add_timecondition(struct Curl_easy *data,

                                struct dynbuf *req



  );
CURLcode Curl_add_custom_headers(struct Curl_easy *data,
                                 
# 86 "http.h" 3 4
                                _Bool 
# 86 "http.h"
                                     is_connect,

                                 struct dynbuf *req



  );
CURLcode Curl_dynhds_add_custom(struct Curl_easy *data,
                                
# 94 "http.h" 3 4
                               _Bool 
# 94 "http.h"
                                    is_connect,
                                struct dynhds *hds);

void Curl_http_method(struct Curl_easy *data, struct connectdata *conn,
                      const char **method, Curl_HttpReq *);
CURLcode Curl_http_useragent(struct Curl_easy *data);
CURLcode Curl_http_host(struct Curl_easy *data, struct connectdata *conn);
CURLcode Curl_http_target(struct Curl_easy *data, struct connectdata *conn,
                          struct dynbuf *req);
CURLcode Curl_http_statusline(struct Curl_easy *data,
                              struct connectdata *conn);
CURLcode Curl_http_header(struct Curl_easy *data, struct connectdata *conn,
                          char *headp, size_t hdlen);
CURLcode Curl_transferencode(struct Curl_easy *data);
CURLcode Curl_http_req_set_reader(struct Curl_easy *data,
                                  Curl_HttpReq httpreq,
                                  const char **tep);
CURLcode Curl_http_req_complete(struct Curl_easy *data,
                                struct dynbuf *r, Curl_HttpReq httpreq);

# 113 "http.h" 3 4
_Bool 
# 113 "http.h"
    Curl_use_http_1_1plus(const struct Curl_easy *data,
                           const struct connectdata *conn);







CURLcode Curl_http_range(struct Curl_easy *data,
                         Curl_HttpReq httpreq);
CURLcode Curl_http_firstwrite(struct Curl_easy *data);


CURLcode Curl_http_setup_conn(struct Curl_easy *data,
                              struct connectdata *conn);
CURLcode Curl_http(struct Curl_easy *data, 
# 129 "http.h" 3 4
                                          _Bool 
# 129 "http.h"
                                               *done);
CURLcode Curl_http_done(struct Curl_easy *data, CURLcode, 
# 130 "http.h" 3 4
                                                         _Bool 
# 130 "http.h"
                                                              premature);
CURLcode Curl_http_connect(struct Curl_easy *data, 
# 131 "http.h" 3 4
                                                  _Bool 
# 131 "http.h"
                                                       *done);
int Curl_http_getsock_do(struct Curl_easy *data, struct connectdata *conn,
                         curl_socket_t *socks);
CURLcode Curl_http_write_resp(struct Curl_easy *data,
                              const char *buf, size_t blen,
                              
# 136 "http.h" 3 4
                             _Bool 
# 136 "http.h"
                                  is_eos);


CURLcode Curl_http_input_auth(struct Curl_easy *data, 
# 139 "http.h" 3 4
                                                     _Bool 
# 139 "http.h"
                                                          proxy,
                              const char *auth);
CURLcode Curl_http_auth_act(struct Curl_easy *data);
# 179 "http.h"

# 179 "http.h" 3 4
_Bool 
# 179 "http.h"
    Curl_http_exp100_is_selected(struct Curl_easy *data);
void Curl_http_exp100_got100(struct Curl_easy *data);






struct HTTP {

  void *h2_ctx;
  void *h3_ctx;



};

CURLcode Curl_http_size(struct Curl_easy *data);

CURLcode Curl_http_write_resp_hds(struct Curl_easy *data,
                                  const char *buf, size_t blen,
                                  size_t *pconsumed);
# 218 "http.h"
CURLcode
Curl_http_output_auth(struct Curl_easy *data,
                      struct connectdata *conn,
                      const char *request,
                      Curl_HttpReq httpreq,
                      const char *path,
                      
# 224 "http.h" 3 4
                     _Bool 
# 224 "http.h"
                          proxytunnel);



CURLcode Curl_http_decode_status(int *pstatus, const char *s, size_t len);





struct httpreq {
  char method[24];
  char *scheme;
  char *authority;
  char *path;
  struct dynhds headers;
  struct dynhds trailers;
};




CURLcode Curl_http_req_make(struct httpreq **preq,
                            const char *method, size_t m_len,
                            const char *scheme, size_t s_len,
                            const char *authority, size_t a_len,
                            const char *path, size_t p_len);

CURLcode Curl_http_req_make2(struct httpreq **preq,
                             const char *method, size_t m_len,
                             CURLU *url, const char *scheme_default);

void Curl_http_req_free(struct httpreq *req);
# 279 "http.h"
CURLcode Curl_http_req_to_h2(struct dynhds *h2_headers,
                             struct httpreq *req, struct Curl_easy *data);




struct http_resp {
  int status;
  char *description;
  struct dynhds headers;
  struct dynhds trailers;
  struct http_resp *prev;
};




CURLcode Curl_http_resp_make(struct http_resp **presp,
                             int status,
                             const char *description);

void Curl_http_resp_free(struct http_resp *resp);
# 177 "urldata.h" 2
# 1 "rtsp.h" 1
# 32 "rtsp.h"
extern const struct Curl_handler Curl_handler_rtsp;

CURLcode Curl_rtsp_parseheader(struct Curl_easy *data, char *header);







typedef enum {
  RTP_PARSE_SKIP,
  RTP_PARSE_CHANNEL,
  RTP_PARSE_LEN,
  RTP_PARSE_DATA
} rtp_parse_st;





struct rtsp_conn {
  struct dynbuf buf;
  int rtp_channel;
  size_t rtp_len;
  rtp_parse_st state;
  bit in_header:1;
};




struct RTSP {
# 73 "rtsp.h"
  struct HTTP http_wrapper;

  long CSeq_sent;
  long CSeq_recv;
};
# 178 "urldata.h" 2
# 1 "smb.h" 1
# 28 "smb.h"
enum smb_conn_state {
  SMB_NOT_CONNECTED = 0,
  SMB_CONNECTING,
  SMB_NEGOTIATE,
  SMB_SETUP,
  SMB_CONNECTED
};

struct smb_conn {
  enum smb_conn_state state;
  char *user;
  char *domain;
  char *share;
  unsigned char challenge[8];
  unsigned int session_key;
  unsigned short uid;
  char *recv_buf;
  char *send_buf;
  size_t upload_size;
  size_t send_size;
  size_t sent;
  size_t got;
};
# 179 "urldata.h" 2
# 1 "mqtt.h" 1
# 28 "mqtt.h"
extern const struct Curl_handler Curl_handler_mqtt;


enum mqttstate {
  MQTT_FIRST,
  MQTT_REMAINING_LENGTH,
  MQTT_CONNACK,
  MQTT_SUBACK,
  MQTT_SUBACK_COMING,
  MQTT_PUBWAIT,
  MQTT_PUB_REMAIN,

  MQTT_NOSTATE
};

struct mqtt_conn {
  enum mqttstate state;
  enum mqttstate nextstate;

  unsigned int packetid;
};


struct MQTT {
  char *sendleftovers;
  size_t nsend;


  size_t npacket;
  unsigned char firstbyte;
  size_t remaining_length;
  struct dynbuf recvbuf;
  unsigned char pkt_hd[4];
};
# 180 "urldata.h" 2
# 1 "ftplistparser.h" 1
# 31 "ftplistparser.h"
size_t Curl_ftp_parselist(char *buffer, size_t size, size_t nmemb,
                          void *connptr);

struct ftp_parselist_data;

CURLcode Curl_ftp_parselist_geterror(struct ftp_parselist_data *pl_data);

struct ftp_parselist_data *Curl_ftp_parselist_data_alloc(void);

void Curl_ftp_parselist_data_free(struct ftp_parselist_data **pl_data);


typedef enum {
  CURLWC_CLEAR = 0,
  CURLWC_INIT = 1,
  CURLWC_MATCHING,

  CURLWC_DOWNLOADING,
  CURLWC_CLEAN,
  CURLWC_SKIP,
  CURLWC_ERROR,
  CURLWC_DONE

} wildcard_states;

typedef void (*wildcard_dtor)(void *ptr);


struct WildcardData {
  char *path;
  char *pattern;
  struct Curl_llist filelist;
  struct ftp_wc *ftpwc;
  wildcard_dtor dtor;
  unsigned char state;
};

CURLcode Curl_wildcard_init(struct WildcardData *wc);
void Curl_wildcard_dtor(struct WildcardData **wcp);

struct Curl_easy;
# 181 "urldata.h" 2
# 1 "multihandle.h" 1
# 29 "multihandle.h"
# 1 "conncache.h" 1
# 37 "conncache.h"
struct connectdata;

struct conncache {
  struct Curl_hash hash;
  size_t num_conn;
  curl_off_t next_connection_id;
  curl_off_t next_easy_id;
  struct curltime last_cleanup;

  struct Curl_easy *closure_handle;
};
# 81 "conncache.h"
struct connectbundle {
  int multiuse;
  size_t num_connections;
  struct Curl_llist conn_list;
};


int Curl_conncache_init(struct conncache *, int size);
void Curl_conncache_destroy(struct conncache *connc);


struct connectbundle *Curl_conncache_find_bundle(struct Curl_easy *data,
                                                 struct connectdata *conn,
                                                 struct conncache *connc);

size_t Curl_conncache_size(struct Curl_easy *data);


# 98 "conncache.h" 3 4
_Bool 
# 98 "conncache.h"
    Curl_conncache_return_conn(struct Curl_easy *data,
                                struct connectdata *conn);
CURLcode Curl_conncache_add_conn(struct Curl_easy *data) ;
void Curl_conncache_remove_conn(struct Curl_easy *data,
                                struct connectdata *conn,
                                
# 103 "conncache.h" 3 4
                               _Bool 
# 103 "conncache.h"
                                    lock);

# 104 "conncache.h" 3 4
_Bool 
# 104 "conncache.h"
    Curl_conncache_foreach(struct Curl_easy *data,
                            struct conncache *connc,
                            void *param,
                            int (*func)(struct Curl_easy *data,
                                        struct connectdata *conn,
                                        void *param));

struct connectdata *
Curl_conncache_find_first_connection(struct conncache *connc);

struct connectdata *
Curl_conncache_extract_bundle(struct Curl_easy *data,
                              struct connectbundle *bundle);
struct connectdata *
Curl_conncache_extract_oldest(struct Curl_easy *data);
void Curl_conncache_close_all_connections(struct conncache *connc);
void Curl_conncache_print(struct conncache *connc);
# 30 "multihandle.h" 2

# 1 "socketpair.h" 1
# 32 "multihandle.h" 2

struct connectdata;

struct Curl_message {
  struct Curl_llist_element list;

  struct CURLMsg extmsg;
};




typedef enum {
  MSTATE_INIT,
  MSTATE_PENDING,
  MSTATE_CONNECT,
  MSTATE_RESOLVING,
  MSTATE_CONNECTING,
  MSTATE_TUNNELING,

  MSTATE_PROTOCONNECT,
  MSTATE_PROTOCONNECTING,

  MSTATE_DO,
  MSTATE_DOING,
  MSTATE_DOING_MORE,
  MSTATE_DID,
  MSTATE_PERFORMING,
  MSTATE_RATELIMITING,
  MSTATE_DONE,
  MSTATE_COMPLETED,
  MSTATE_MSGSENT,
  MSTATE_LAST
} CURLMstate;
# 84 "multihandle.h"
struct multi_ssl_backend_data;


struct Curl_multi {


  unsigned int magic;


  struct Curl_easy *easyp;
  struct Curl_easy *easylp;

  unsigned int num_easy;
  unsigned int num_alive;


  struct Curl_llist msglist;

  struct Curl_llist pending;

  struct Curl_llist msgsent;



  curl_socket_callback socket_cb;
  void *socket_userp;


  curl_push_callback push_cb;
  void *push_userp;


  struct Curl_hash hostcache;
# 125 "multihandle.h"
  struct Curl_tree *timetree;


  char *xfer_buf;
  size_t xfer_buf_len;

  char *xfer_ulbuf;
  size_t xfer_ulbuf_len;
# 141 "multihandle.h"
  struct Curl_hash sockhash;


  struct conncache conn_cache;

  long max_host_connections;


  long max_total_connections;



  curl_multi_timer_callback timer_cb;
  void *timer_userp;
  struct curltime timer_lastcall;





  curl_socket_t wakeup_pair[2];



  unsigned int max_concurrent_streams;
  unsigned int maxconnects;





  unsigned char ipv6_up;
  bit multiplexing:1;
  bit recheckstate:1;
  bit in_callback:1;



  bit dead:1;

  bit xfer_buf_borrowed:1;
  bit xfer_ulbuf_borrowed:1;



};
# 182 "urldata.h" 2
# 1 "c-hyper.h" 1
# 183 "urldata.h" 2
# 1 "cf-socket.h" 1
# 28 "cf-socket.h"
# 1 "nonblock.h" 1
# 29 "nonblock.h"
int curlx_nonblock(curl_socket_t sockfd,
                   int nonblock );
# 29 "cf-socket.h" 2
# 1 "sockaddr.h" 1
# 29 "sockaddr.h"
struct Curl_sockaddr_storage {
  union {
    struct sockaddr sa;
    struct sockaddr_in sa_in;




    struct sockaddr_storage sa_stor;



  } buffer;
};
# 30 "cf-socket.h" 2

struct Curl_addrinfo;
struct Curl_cfilter;
struct Curl_easy;
struct connectdata;
struct Curl_sockaddr_ex;
struct ip_quadruple;
# 45 "cf-socket.h"
struct Curl_sockaddr_ex {
  int family;
  int socktype;
  int protocol;
  unsigned int addrlen;
  union {
    struct sockaddr addr;
    struct Curl_sockaddr_storage buff;
  } _sa_ex_u;
};
# 65 "cf-socket.h"
CURLcode Curl_socket_open(struct Curl_easy *data,
                            const struct Curl_addrinfo *ai,
                            struct Curl_sockaddr_ex *addr,
                            int transport,
                            curl_socket_t *sockfd);

int Curl_socket_close(struct Curl_easy *data, struct connectdata *conn,
                      curl_socket_t sock);
# 93 "cf-socket.h"
void Curl_sock_assign_addr(struct Curl_sockaddr_ex *dest,
                           const struct Curl_addrinfo *ai,
                           int transport);
# 104 "cf-socket.h"
CURLcode Curl_cf_tcp_create(struct Curl_cfilter **pcf,
                            struct Curl_easy *data,
                            struct connectdata *conn,
                            const struct Curl_addrinfo *ai,
                            int transport);
# 117 "cf-socket.h"
CURLcode Curl_cf_udp_create(struct Curl_cfilter **pcf,
                            struct Curl_easy *data,
                            struct connectdata *conn,
                            const struct Curl_addrinfo *ai,
                            int transport);
# 130 "cf-socket.h"
CURLcode Curl_cf_unix_create(struct Curl_cfilter **pcf,
                             struct Curl_easy *data,
                             struct connectdata *conn,
                             const struct Curl_addrinfo *ai,
                             int transport);




CURLcode Curl_conn_tcp_listen_set(struct Curl_easy *data,
                                  struct connectdata *conn,
                                  int sockindex,
                                  curl_socket_t *s);




CURLcode Curl_conn_tcp_accepted_set(struct Curl_easy *data,
                                    struct connectdata *conn,
                                    int sockindex,
                                    curl_socket_t *s);
# 160 "cf-socket.h"
CURLcode Curl_cf_socket_peek(struct Curl_cfilter *cf,
                             struct Curl_easy *data,
                             curl_socket_t *psock,
                             const struct Curl_sockaddr_ex **paddr,
                             struct ip_quadruple *pip);

extern struct Curl_cftype Curl_cft_tcp;
extern struct Curl_cftype Curl_cft_udp;
extern struct Curl_cftype Curl_cft_unix;
extern struct Curl_cftype Curl_cft_tcp_accept;
# 184 "urldata.h" 2
# 253 "urldata.h"
typedef enum {
  ssl_connect_1,
  ssl_connect_2,
  ssl_connect_2_reading,
  ssl_connect_2_writing,
  ssl_connect_3,
  ssl_connect_done
} ssl_connect_state;

typedef enum {
  ssl_connection_none,
  ssl_connection_negotiating,
  ssl_connection_complete
} ssl_connection_state;


struct ssl_backend_data;

typedef enum {
  CURL_SSL_PEER_DNS,
  CURL_SSL_PEER_IPV4,
  CURL_SSL_PEER_IPV6
} ssl_peer_type;

struct ssl_peer {
  char *hostname;
  char *dispname;
  char *sni;
  ssl_peer_type type;
};

struct ssl_primary_config {
  char *CApath;
  char *CAfile;
  char *issuercert;
  char *clientcert;
  char *cipher_list;
  char *cipher_list13;
  char *pinned_key;
  char *CRLfile;
  struct curl_blob *cert_blob;
  struct curl_blob *ca_info_blob;
  struct curl_blob *issuercert_blob;




  char *curves;
  unsigned char ssl_options;
  unsigned int version_max;
  unsigned char version;
  bit verifypeer:1;
  bit verifyhost:1;
  bit verifystatus:1;
  bit sessionid:1;
};

struct ssl_config_data {
  struct ssl_primary_config primary;
  long certverifyresult;
  curl_ssl_ctx_callback fsslctx;
  void *fsslctxp;
  char *cert_type;
  char *key;
  struct curl_blob *key_blob;
  char *key_type;
  char *key_passwd;
  bit certinfo:1;
  bit falsestart:1;
  bit enable_beast:1;
  bit no_revoke:1;
  bit no_partialchain:1;
  bit revoke_best_effort:1;

  bit native_ca_store:1;
  bit auto_client_cert:1;

};

struct ssl_general_config {
  size_t max_ssl_sessions;
  int ca_cache_timeout;
};


struct Curl_ssl_session {
  char *name;
  char *conn_to_host;
  const char *scheme;
  void *sessionid;
  size_t idsize;
  long age;
  int remote_port;
  int conn_to_port;
  struct ssl_primary_config ssl_config;
};







struct digestdata {
# 366 "urldata.h"
  char *nonce;
  char *cnonce;
  char *realm;
  char *opaque;
  char *qop;
  char *algorithm;
  int nc;
  unsigned char algo;
  bit stale:1;
  bit userhash:1;

};


typedef enum {
  NTLMSTATE_NONE,
  NTLMSTATE_TYPE1,
  NTLMSTATE_TYPE2,
  NTLMSTATE_TYPE3,
  NTLMSTATE_LAST
} curlntlm;

typedef enum {
  GSS_AUTHNONE,
  GSS_AUTHRECV,
  GSS_AUTHSENT,
  GSS_AUTHDONE,
  GSS_AUTHSUCC
} curlnegotiate;
# 499 "urldata.h"
struct ConnectBits {

  bit httpproxy:1;
  bit socksproxy:1;
  bit proxy_user_passwd:1;
  bit tunnel_proxy:1;



  bit proxy_connect_closed:1;


  bit proxy:1;


  bit close:1;
  bit reuse:1;
  bit altused:1;
  bit conn_to_host:1;

  bit conn_to_port:1;

  bit ipv6_ip:1;

  bit ipv6:1;
  bit do_more:1;

  bit protoconnstart:1;

  bit retry:1;


  bit ftp_use_epsv:1;


  bit ftp_use_eprt:1;


  bit ftp_use_data_ssl:1;
  bit ftp_use_control_ssl:1;




  bit bound:1;

  bit multiplex:1;
  bit tcp_fastopen:1;
  bit tls_enable_alpn:1;






  bit tls_upgraded:1;
  bit sock_accepted:1;

  bit parallel_connect:1;

};

struct hostname {
  char *rawalloc;
  char *encalloc;
  char *name;
  const char *dispname;
};
# 621 "urldata.h"
struct easy_pollset {
  curl_socket_t sockets[5];
  unsigned int num;
  unsigned char actions[5];
};

enum doh_slots {



  DOH_PROBE_SLOT_IPADDR_V4 = 0,
  DOH_PROBE_SLOT_IPADDR_V6 = 1,
# 642 "urldata.h"
  DOH_PROBE_SLOTS
};





struct Curl_handler {
  const char *scheme;



  CURLcode (*setup_connection)(struct Curl_easy *data,
                               struct connectdata *conn);


  CURLcode (*do_it)(struct Curl_easy *data, 
# 658 "urldata.h" 3 4
                                           _Bool 
# 658 "urldata.h"
                                                *done);
  CURLcode (*done)(struct Curl_easy *, CURLcode, 
# 659 "urldata.h" 3 4
                                                _Bool
# 659 "urldata.h"
                                                    );





  CURLcode (*do_more)(struct Curl_easy *, int *);







  CURLcode (*connect_it)(struct Curl_easy *data, 
# 673 "urldata.h" 3 4
                                                _Bool 
# 673 "urldata.h"
                                                     *done);


  CURLcode (*connecting)(struct Curl_easy *data, 
# 676 "urldata.h" 3 4
                                                _Bool 
# 676 "urldata.h"
                                                     *done);
  CURLcode (*doing)(struct Curl_easy *data, 
# 677 "urldata.h" 3 4
                                           _Bool 
# 677 "urldata.h"
                                                *done);



  int (*proto_getsock)(struct Curl_easy *data,
                       struct connectdata *conn, curl_socket_t *socks);



  int (*doing_getsock)(struct Curl_easy *data,
                       struct connectdata *conn, curl_socket_t *socks);



  int (*domore_getsock)(struct Curl_easy *data,
                        struct connectdata *conn, curl_socket_t *socks);




  int (*perform_getsock)(struct Curl_easy *data,
                         struct connectdata *conn, curl_socket_t *socks);







  CURLcode (*disconnect)(struct Curl_easy *, struct connectdata *,
                         
# 707 "urldata.h" 3 4
                        _Bool 
# 707 "urldata.h"
                             dead_connection);




  CURLcode (*write_resp)(struct Curl_easy *data, const char *buf, size_t blen,
                         
# 713 "urldata.h" 3 4
                        _Bool 
# 713 "urldata.h"
                             is_eos);




  unsigned int (*connection_check)(struct Curl_easy *data,
                                   struct connectdata *conn,
                                   unsigned int checks_to_perform);


  void (*attach)(struct Curl_easy *data, struct connectdata *conn);

  int defport;
  curl_prot_t protocol;

  curl_prot_t family;

  unsigned int flags;

};
# 769 "urldata.h"
struct ip_quadruple {
  char remote_ip[sizeof("ffff:ffff:ffff:ffff:ffff:ffff:255.255.255.255")];
  char local_ip[sizeof("ffff:ffff:ffff:ffff:ffff:ffff:255.255.255.255")];
  int remote_port;
  int local_port;
};

struct proxy_info {
  struct hostname host;
  int port;
  unsigned char proxytype;

  char *user;
  char *passwd;
};

struct ldapconninfo;
# 796 "urldata.h"
struct connectdata {
  struct Curl_llist_element bundle_node;

  curl_closesocket_callback fclosesocket;
  void *closesocket_client;
# 809 "urldata.h"
  curl_off_t connection_id;






  struct Curl_dns_entry *dns_entry;



  const struct Curl_sockaddr_ex *remote_addr;

  struct hostname host;
  char *hostname_resolve;
  char *secondaryhostname;
  struct hostname conn_to_host;


  struct proxy_info socks_proxy;
  struct proxy_info http_proxy;






  struct ip_quadruple primary;
  struct ip_quadruple secondary;
  char *user;
  char *passwd;
  char *options;
  char *sasl_authzid;
  char *oauth_bearer;
  struct curltime now;
  struct curltime created;
  struct curltime lastused;
  curl_socket_t sock[2];

  Curl_recv *recv[2];
  Curl_send *send[2];
  struct Curl_cfilter *cfilter[2];

  struct ssl_primary_config ssl_config;

  struct ssl_primary_config proxy_ssl_config;

  struct ConnectBits bits;

  const struct Curl_handler *handler;
  const struct Curl_handler *given;




  struct curltime keepalive;



  curl_socket_t sockfd;
  curl_socket_t writesockfd;
# 889 "urldata.h"
  struct Curl_llist easyq;
# 923 "urldata.h"
  union {

    struct ftp_conn ftpc;





    struct tftp_state_data *tftpc;


    struct imap_conn imapc;


    struct pop3_conn pop3c;


    struct smtp_conn smtpc;


    struct rtsp_conn rtspc;


    struct smb_conn smbc;
# 955 "urldata.h"
    struct mqtt_conn mqtt;




    unsigned int unused:1;
  } proto;

  struct connectbundle *bundle;
# 976 "urldata.h"
  char *localdev;
  unsigned short localportrange;
  int waitfor;




  int remote_port;
  int conn_to_port;




  unsigned short localport;
  unsigned short secondary_port;

  unsigned char alpn;


  unsigned char proxy_alpn;

  unsigned char transport;
  unsigned char ip_version;
  unsigned char httpversion;
  unsigned char connect_only;
  unsigned char gssapi_delegation;
};
# 1022 "urldata.h"
struct PureInfo {
  int httpcode;
  int httpproxycode;
  int httpversion;
  time_t filetime;

  curl_off_t request_size;
  unsigned long proxyauthavail;
  unsigned long httpauthavail;
  long numconnects;
  char *contenttype;
  char *wouldredirect;
  curl_off_t retry_after;
  unsigned int header_size;







  struct ip_quadruple primary;
  int conn_remote_port;


  const char *conn_scheme;
  unsigned int conn_protocol;
  struct curl_certinfo certs;

  CURLproxycode pxcode;
  bit timecond:1;

  bit used_proxy:1;
};


struct Progress {
  time_t lastshow;

  curl_off_t size_dl;
  curl_off_t size_ul;
  curl_off_t downloaded;
  curl_off_t uploaded;

  curl_off_t current_speed;

  int width;
  int flags;

  timediff_t timespent;

  curl_off_t dlspeed;
  curl_off_t ulspeed;

  timediff_t t_postqueue;
  timediff_t t_nslookup;
  timediff_t t_connect;
  timediff_t t_appconnect;
  timediff_t t_pretransfer;
  timediff_t t_starttransfer;
  timediff_t t_redirect;

  struct curltime start;
  struct curltime t_startsingle;
  struct curltime t_startop;
  struct curltime t_acceptdata;



  struct curltime ul_limit_start;
  curl_off_t ul_limit_size;

  struct curltime dl_limit_start;
  curl_off_t dl_limit_size;



  curl_off_t speeder[ (5 + 1) ];
  struct curltime speeder_time[ (5 + 1) ];
  int speeder_c;
  bit callback:1;
  bit is_t_startransfer_set:1;
};

typedef enum {
    RTSPREQ_NONE,
    RTSPREQ_OPTIONS,
    RTSPREQ_DESCRIBE,
    RTSPREQ_ANNOUNCE,
    RTSPREQ_SETUP,
    RTSPREQ_PLAY,
    RTSPREQ_PAUSE,
    RTSPREQ_TEARDOWN,
    RTSPREQ_GET_PARAMETER,
    RTSPREQ_SET_PARAMETER,
    RTSPREQ_RECORD,
    RTSPREQ_RECEIVE,
    RTSPREQ_LAST
} Curl_RtspReq;

struct auth {
  unsigned long want;

  unsigned long picked;
  unsigned long avail;

  bit done:1;

  bit multipass:1;

  bit iestyle:1;

};
# 1148 "urldata.h"
struct Curl_data_priority {





  int weight;



};


typedef enum {
  EXPIRE_100_TIMEOUT,
  EXPIRE_ASYNC_NAME,
  EXPIRE_CONNECTTIMEOUT,
  EXPIRE_DNS_PER_NAME,
  EXPIRE_DNS_PER_NAME2,
  EXPIRE_HAPPY_EYEBALLS_DNS,
  EXPIRE_HAPPY_EYEBALLS,
  EXPIRE_MULTI_PENDING,
  EXPIRE_RUN_NOW,
  EXPIRE_SPEEDCHECK,
  EXPIRE_TIMEOUT,
  EXPIRE_TOOFAST,
  EXPIRE_QUIC,
  EXPIRE_FTP_ACCEPT,
  EXPIRE_ALPN_EYEBALLS,
  EXPIRE_LAST
} expire_id;


typedef enum {
  TRAILERS_NONE,
  TRAILERS_INITIALIZED,
  TRAILERS_SENDING,
  TRAILERS_DONE
} trailers_state;





struct time_node {
  struct Curl_llist_element list;
  struct curltime time;
  expire_id eid;
};


struct urlpieces {
  char *scheme;
  char *hostname;
  char *port;
  char *user;
  char *password;
  char *options;
  char *path;
  char *query;
};

struct UrlState {

  struct conncache *conn_cache;

  struct curltime keeps_speed;

  curl_off_t lastconnect_id;
  curl_off_t recent_conn_id;

  struct dynbuf headerb;
  struct curl_slist *hstslist;

  curl_off_t current_speed;






  char *first_host;
  int first_remote_port;
  curl_prot_t first_remote_protocol;

  int retrycount;
  struct Curl_ssl_session *session;
  long sessionage;
  int os_errno;
  char *scratch;
  long followlocation;
  int requests;


  void (*prev_signal)(int sig);


  struct digestdata digest;
  struct digestdata proxydigest;

  struct auth authhost;
  struct auth authproxy;
# 1258 "urldata.h"
  struct curltime expiretime;
  struct Curl_tree timenode;
  struct Curl_llist timeoutlist;
  struct time_node expires[EXPIRE_LAST];


  char *most_recent_ftp_entrypath;




  curl_off_t crlf_conversions;

  char *range;

  curl_off_t resume_from;



  long rtsp_next_client_CSeq;
  long rtsp_next_server_CSeq;
  long rtsp_CSeq_recv;

  unsigned char rtp_channel_mask[32];



  curl_off_t infilesize;





  curl_read_callback fread_func;
  void *in;
  CURLU *uh;
  struct urlpieces up;
  char *url;
  char *referer;
  struct curl_slist *resolve;


  curl_mimepart *mimepost;




  size_t trailers_bytes_sent;
  struct dynbuf trailers_buf;

  struct Curl_llist httphdrs;
  struct curl_header headerout[2];
  struct Curl_header_store *prevhead;
  trailers_state trailers_state;
# 1329 "urldata.h"
  struct dynamically_allocated_data {
    char *proxyuserpwd;
    char *uagent;
    char *accept_encoding;
    char *userpwd;
    char *rangeline;
    char *ref;
    char *host;
    char *cookiehost;
    char *rtsp_transport;
    char *te;


    char *user;
    char *passwd;
    char *proxyuser;
    char *proxypasswd;
  } aptr;

  unsigned char httpwant;

  unsigned char httpversion;

  unsigned char httpreq;

  unsigned char select_bits;
# 1363 "urldata.h"
  bit multi_owned_by_easy:1;

  bit this_is_a_follow:1;
  bit refused_stream:1;
  bit errorbuf:1;


  bit allow_port:1;

  bit authproblem:1;

  bit wildcardmatch:1;
  bit disableexpect:1;

  bit use_range:1;
  bit rangestringalloc:1;
  bit done:1;


  bit previouslypending:1;



  bit prefer_ascii:1;

  bit list_only:1;

  bit url_alloc:1;
  bit referer_alloc:1;
  bit wildcard_resolve:1;
  bit upload:1;
  bit internal:1;


};
# 1408 "urldata.h"
struct Curl_multi;
# 1418 "urldata.h"
enum dupstring {
  STRING_CERT,
  STRING_CERT_PROXY,
  STRING_CERT_TYPE,
  STRING_CERT_TYPE_PROXY,
  STRING_COOKIE,
  STRING_COOKIEJAR,
  STRING_CUSTOMREQUEST,
  STRING_DEFAULT_PROTOCOL,
  STRING_DEVICE,
  STRING_ENCODING,
  STRING_FTP_ACCOUNT,
  STRING_FTP_ALTERNATIVE_TO_USER,
  STRING_FTPPORT,
  STRING_KEY,
  STRING_KEY_PROXY,
  STRING_KEY_PASSWD,
  STRING_KEY_PASSWD_PROXY,
  STRING_KEY_TYPE,
  STRING_KEY_TYPE_PROXY,
  STRING_KRB_LEVEL,
  STRING_NETRC_FILE,

  STRING_PROXY,
  STRING_PRE_PROXY,
  STRING_SET_RANGE,
  STRING_SET_REFERER,
  STRING_SET_URL,
  STRING_SSL_CAPATH,
  STRING_SSL_CAPATH_PROXY,
  STRING_SSL_CAFILE,
  STRING_SSL_CAFILE_PROXY,
  STRING_SSL_PINNEDPUBLICKEY,
  STRING_SSL_PINNEDPUBLICKEY_PROXY,
  STRING_SSL_CIPHER_LIST,
  STRING_SSL_CIPHER_LIST_PROXY,
  STRING_SSL_CIPHER13_LIST,
  STRING_SSL_CIPHER13_LIST_PROXY,
  STRING_USERAGENT,
  STRING_SSL_CRLFILE,
  STRING_SSL_CRLFILE_PROXY,
  STRING_SSL_ISSUERCERT,
  STRING_SSL_ISSUERCERT_PROXY,
  STRING_SSL_ENGINE,
  STRING_USERNAME,
  STRING_PASSWORD,
  STRING_OPTIONS,
  STRING_PROXYUSERNAME,
  STRING_PROXYPASSWORD,
  STRING_NOPROXY,

  STRING_RTSP_SESSION_ID,
  STRING_RTSP_STREAM_URI,
  STRING_RTSP_TRANSPORT,
  STRING_SSH_PRIVATE_KEY,
  STRING_SSH_PUBLIC_KEY,
  STRING_SSH_HOST_PUBLIC_KEY_MD5,
  STRING_SSH_HOST_PUBLIC_KEY_SHA256,
  STRING_SSH_KNOWNHOSTS,
  STRING_PROXY_SERVICE_NAME,
  STRING_SERVICE_NAME,
  STRING_MAIL_FROM,
  STRING_MAIL_AUTH,
  STRING_TLSAUTH_USERNAME,
  STRING_TLSAUTH_USERNAME_PROXY,
  STRING_TLSAUTH_PASSWORD,
  STRING_TLSAUTH_PASSWORD_PROXY,
  STRING_BEARER,
  STRING_UNIX_SOCKET_PATH,
  STRING_TARGET,
  STRING_DOH,
  STRING_ALTSVC,
  STRING_HSTS,
  STRING_SASL_AUTHZID,
  STRING_DNS_SERVERS,
  STRING_DNS_INTERFACE,
  STRING_DNS_LOCAL_IP4,
  STRING_DNS_LOCAL_IP6,
  STRING_SSL_EC_CURVES,
  STRING_AWS_SIGV4,
  STRING_HAPROXY_CLIENT_IP,



  STRING_LASTZEROTERMINATED,



  STRING_COPYPOSTFIELDS,

  STRING_LAST
};

enum dupblob {
  BLOB_CERT,
  BLOB_CERT_PROXY,
  BLOB_KEY,
  BLOB_KEY_PROXY,
  BLOB_SSL_ISSUERCERT,
  BLOB_SSL_ISSUERCERT_PROXY,
  BLOB_CAINFO,
  BLOB_CAINFO_PROXY,
  BLOB_LAST
};




typedef int (*multidone_func)(struct Curl_easy *easy, CURLcode result);

struct UserDefined {
  FILE *err;
  void *debugdata;
  char *errorbuffer;
  void *out;
  void *in_set;
  void *writeheader;
  unsigned short use_port;
  unsigned long httpauth;
  unsigned long proxyauth;
  long maxredirs;


  void *postfields;
  curl_seek_callback seek_func;
  curl_off_t postfieldsize;



  unsigned short localport;
  unsigned short localportrange;



  curl_write_callback fwrite_func;
  curl_write_callback fwrite_header;
  curl_write_callback fwrite_rtp;
  curl_read_callback fread_func_set;
  curl_progress_callback fprogress;
  curl_xferinfo_callback fxferinfo;
  curl_debug_callback fdebug;
  curl_ioctl_callback ioctl_func;
  curl_sockopt_callback fsockopt;
  void *sockopt_client;
  curl_opensocket_callback fopensocket;


  void *opensocket_client;
  curl_closesocket_callback fclosesocket;

  void *closesocket_client;
  curl_prereq_callback fprereq;
  void *prereq_userp;

  void *seek_client;






  void *progress_client;
  void *ioctl_client;
  unsigned int timeout;
  unsigned int connecttimeout;
  unsigned int happy_eyeballs_timeout;
  unsigned int server_response_timeout;
  long maxage_conn;

  long maxlifetime_conn;


  long tftp_blksize;

  curl_off_t filesize;
  long low_speed_limit;
  long low_speed_time;
  curl_off_t max_send_speed;
  curl_off_t max_recv_speed;

  curl_off_t set_resume_from;
  struct curl_slist *headers;
  struct curl_httppost *httppost;




  struct curl_slist *telnet_options;

  struct curl_slist *resolve;

  struct curl_slist *connect_to;

  time_t timevalue;
  unsigned char timecondition;
  unsigned char method;
  unsigned char httpwant;

  struct ssl_config_data ssl;

  struct ssl_config_data proxy_ssl;
  struct curl_slist *proxyheaders;
  unsigned short proxyport;


  unsigned char proxytype;
  unsigned char socks5auth;

  struct ssl_general_config general_ssl;
  int dns_cache_timeout;
  unsigned int buffer_size;
  unsigned int upload_buffer_size;

  void *private_data;

  struct curl_slist *http200aliases;

  unsigned char ipver;

  curl_off_t max_filesize;

  unsigned char ftp_filemethod;
  unsigned char ftpsslauth;
  unsigned char ftp_ccc;
  unsigned int accepttimeout;


  struct curl_slist *quote;
  struct curl_slist *postquote;
  struct curl_slist *prequote;




  unsigned char ftp_create_missing_dirs;
# 1667 "urldata.h"
  unsigned int new_file_perms;
  char *str[STRING_LAST];
  struct curl_blob *blobs[BLOB_LAST];



  curl_prot_t allowed_protocols;
  curl_prot_t redir_protocols;

  void *rtp_out;

  Curl_RtspReq rtspreq;


  curl_chunk_bgn_callback chunk_bgn;

  curl_chunk_end_callback chunk_end;

  curl_fnmatch_callback fnmatch;

  void *fnmatch_data;
  void *wildcardptr;



  unsigned char gssapi_delegation;

  int tcp_keepidle;
  int tcp_keepintvl;

  long expect_100_timeout;



  curl_resolver_start_callback resolver_start;

  void *resolver_start_client;
  long upkeep_interval_ms;
  multidone_func fmultidone;



  CURLU *uh;

  void *trailer_data;
  curl_trailer_callback trailer_callback;

  char keep_post;


  struct curl_slist *mail_rcpt;
  bit mail_rcpt_allowfails:1;


  unsigned int maxconnects;
  unsigned char use_ssl;

  unsigned char connect_only;




  bit is_fread_set:1;

  bit tftp_no_options:1;

  bit sep_headers:1;



  bit crlf:1;
  bit ssh_compression:1;




  bit quick_exit:1;



  bit get_filetime:1;
  bit tunnel_thru_httpproxy:1;
  bit prefer_ascii:1;
  bit remote_append:1;

  bit list_only:1;


  bit ftp_use_port:1;
  bit ftp_use_epsv:1;
  bit ftp_use_eprt:1;
  bit ftp_use_pret:1;
  bit ftp_skip_ip:1;

  bit wildcard_enabled:1;

  bit hide_progress:1;
  bit http_fail_on_error:1;
  bit http_keep_sending_on_error:1;
  bit http_follow_location:1;
  bit http_transfer_encoding:1;
  bit allow_auth_to_other_hosts:1;
  bit include_header:1;
  bit http_set_referer:1;
  bit http_auto_referer:1;

  bit opt_no_body:1;
  bit verbose:1;
  bit krb:1;
  bit reuse_forbid:1;
  bit reuse_fresh:1;
  bit no_signal:1;
  bit tcp_nodelay:1;
  bit ignorecl:1;
  bit http_te_skip:1;

  bit http_ce_skip:1;

  bit proxy_transfer_mode:1;




  bit sasl_ir:1;
  bit tcp_keepalive:1;
  bit tcp_fastopen:1;
  bit ssl_enable_alpn:1;
  bit path_as_is:1;
  bit pipewait:1;

  bit suppress_connect_headers:1;

  bit dns_shuffle_addresses:1;
  bit haproxyprotocol:1;

  bit abstract_unix_socket:1;
  bit disallow_username_in_url:1;






  bit http09_allowed:1;



};







struct Names {
  struct Curl_hash *hostcache;
  enum {
    HCACHE_NONE,
    HCACHE_MULTI,
    HCACHE_SHARED
  } hostcachetype;
};
# 1841 "urldata.h"
struct Curl_easy {


  unsigned int magic;






  curl_off_t id;


  struct Curl_easy *next;
  struct Curl_easy *prev;

  struct connectdata *conn;
  struct Curl_llist_element connect_queue;

  struct Curl_llist_element conn_queue;

  CURLMstate mstate;
  CURLcode result;

  struct Curl_message msg;





  struct easy_pollset last_poll;

  struct Names dns;
  struct Curl_multi *multi;


  struct Curl_multi *multi_easy;


  struct Curl_share *share;



  struct SingleRequest req;
  struct UserDefined set;
# 1898 "urldata.h"
  struct Progress progress;
  struct UrlState state;


  struct WildcardData *wildcard;

  struct PureInfo info;
  struct curl_tlssessioninfo tsi;




};
# 28 "urlapi.c" 2
# 1 "urlapi-int.h" 1
# 28 "urlapi-int.h"
size_t Curl_is_absolute_url(const char *url, char *buf, size_t buflen,
                            
# 29 "urlapi-int.h" 3 4
                           _Bool 
# 29 "urlapi-int.h"
                                guess_scheme);

CURLUcode Curl_url_set_authority(CURLU *u, const char *authority,
                                 unsigned int flags);
# 29 "urlapi.c" 2
# 1 "strcase.h" 1
# 41 "strcase.h"
char Curl_raw_toupper(char in);
char Curl_raw_tolower(char in);





void Curl_strntoupper(char *dest, const char *src, size_t n);
void Curl_strntolower(char *dest, const char *src, size_t n);


# 51 "strcase.h" 3 4
_Bool 
# 51 "strcase.h"
    Curl_safecmp(char *a, char *b);
int Curl_timestrcmp(const char *first, const char *second);
# 30 "urlapi.c" 2
# 1 "url.h" 1
# 32 "url.h"
CURLcode Curl_init_do(struct Curl_easy *data, struct connectdata *conn);
CURLcode Curl_open(struct Curl_easy **curl);
CURLcode Curl_init_userdefined(struct Curl_easy *data);

void Curl_freeset(struct Curl_easy *data);
CURLcode Curl_uc_to_curlcode(CURLUcode uc);
CURLcode Curl_close(struct Curl_easy **datap);
CURLcode Curl_connect(struct Curl_easy *, 
# 39 "url.h" 3 4
                                         _Bool 
# 39 "url.h"
                                              *async, 
# 39 "url.h" 3 4
                                                      _Bool 
# 39 "url.h"
                                                           *protocol_connect);
void Curl_disconnect(struct Curl_easy *data,
                     struct connectdata *, 
# 41 "url.h" 3 4
                                          _Bool 
# 41 "url.h"
                                               dead_connection);
CURLcode Curl_setup_conn(struct Curl_easy *data,
                         
# 43 "url.h" 3 4
                        _Bool 
# 43 "url.h"
                             *protocol_done);
CURLcode Curl_parse_login_details(const char *login, const size_t len,
                                  char **userptr, char **passwdptr,
                                  char **optionsptr);





const struct Curl_handler *Curl_get_scheme_handler(const char *scheme);
const struct Curl_handler *Curl_getn_scheme_handler(const char *scheme,
                                                    size_t len);
# 31 "urlapi.c" 2
# 1 "escape.h" 1
# 31 "escape.h"
enum urlreject {
  REJECT_NADA = 2,
  REJECT_CTRL,
  REJECT_ZERO
};

CURLcode Curl_urldecode(const char *string, size_t length,
                        char **ostring, size_t *olen,
                        enum urlreject ctrl);

void Curl_hexencode(const unsigned char *src, size_t len,
                    unsigned char *out, size_t olen);
# 32 "urlapi.c" 2

# 1 "inet_pton.h" 1
# 29 "inet_pton.h"
int Curl_inet_pton(int, const char *, void *);



# 1 "../../zcc-libc/arpa/inet.h" 1
# 1 "../../zcc-libc/netinet/in.h" 1
# 1 "../../zcc-libc/sys/socket.h" 1
struct sockaddr { unsigned short sa_family; char sa_data[14]; };
struct msghdr { void* msg_name; int msg_namelen; void* msg_iov; int msg_iovlen; void* msg_control; int msg_controllen; int msg_flags; };
struct sockaddr_in { short sin_family; unsigned short sin_port; struct in_addr { unsigned long s_addr; } sin_addr; char sin_zero[8]; };



int socket(int, int, int);
int bind(int, const struct sockaddr*, int);
int recvfrom(int, void*, int, int, struct sockaddr*, int*);
int sendto(int, const void*, int, int, const struct sockaddr*, int);
int getsockname(int, struct sockaddr*, int*);
# 2 "../../zcc-libc/netinet/in.h" 2
unsigned short htons(unsigned short);
unsigned long htonl(unsigned long);
unsigned long ntohl(unsigned long);
unsigned short ntohs(unsigned short);
# 2 "../../zcc-libc/arpa/inet.h" 2
# 34 "inet_pton.h" 2
# 34 "urlapi.c" 2
# 1 "inet_ntop.h" 1
# 29 "inet_ntop.h"
char *Curl_inet_ntop(int af, const void *addr, char *buf, size_t size);



# 1 "../../zcc-libc/arpa/inet.h" 1
# 1 "../../zcc-libc/netinet/in.h" 1
# 1 "../../zcc-libc/sys/socket.h" 1
struct sockaddr { unsigned short sa_family; char sa_data[14]; };
struct msghdr { void* msg_name; int msg_namelen; void* msg_iov; int msg_iovlen; void* msg_control; int msg_controllen; int msg_flags; };
struct sockaddr_in { short sin_family; unsigned short sin_port; struct in_addr { unsigned long s_addr; } sin_addr; char sin_zero[8]; };



int socket(int, int, int);
int bind(int, const struct sockaddr*, int);
int recvfrom(int, void*, int, int, struct sockaddr*, int*);
int sendto(int, const void*, int, int, const struct sockaddr*, int);
int getsockname(int, struct sockaddr*, int*);
# 2 "../../zcc-libc/netinet/in.h" 2
unsigned short htons(unsigned short);
unsigned long htonl(unsigned long);
unsigned long ntohl(unsigned long);
unsigned short ntohs(unsigned short);
# 2 "../../zcc-libc/arpa/inet.h" 2
# 34 "inet_ntop.h" 2
# 35 "urlapi.c" 2
# 1 "strdup.h" 1
# 34 "strdup.h"
void *Curl_memdup(const void *src, size_t buffer_length);
void *Curl_saferealloc(void *ptr, size_t size);
void *Curl_memdup0(const char *src, size_t length);
# 36 "urlapi.c" 2
# 1 "idn.h" 1
# 27 "idn.h"

# 27 "idn.h" 3 4
_Bool 
# 27 "idn.h"
    Curl_is_ASCII_name(const char *hostname);
CURLcode Curl_idnconvert_hostname(struct hostname *host);
# 37 "urlapi.c" 2
# 1 "curl_memrchr.h" 1
# 38 "curl_memrchr.h"
void *Curl_memrchr(const void *s, int c, size_t n);
# 38 "urlapi.c" 2


# 1 "curl_printf.h" 1
# 32 "curl_printf.h"
# 1 "../include/curl/mprintf.h" 1
# 33 "curl_printf.h" 2
# 41 "urlapi.c" 2
# 1 "curl_memory.h" 1
# 132 "curl_memory.h"
extern curl_malloc_callback Curl_cmalloc;
extern curl_free_callback Curl_cfree;
extern curl_realloc_callback Curl_crealloc;
extern curl_strdup_callback Curl_cstrdup;
extern curl_calloc_callback Curl_ccalloc;
# 42 "urlapi.c" 2
# 1 "memdebug.h" 1
# 43 "urlapi.c" 2
# 71 "urlapi.c"
struct Curl_URL {
  char *scheme;
  char *user;
  char *password;
  char *options;
  char *host;
  char *zoneid;
  char *port;
  char *path;
  char *query;
  char *fragment;
  long portnum;
};



static void free_urlhandle(struct Curl_URL *u)
{
  Curl_cfree(u->scheme);
  Curl_cfree(u->user);
  Curl_cfree(u->password);
  Curl_cfree(u->options);
  Curl_cfree(u->host);
  Curl_cfree(u->zoneid);
  Curl_cfree(u->port);
  Curl_cfree(u->path);
  Curl_cfree(u->query);
  Curl_cfree(u->fragment);
}





static const char *find_host_sep(const char *url)
{
  const char *sep;
  const char *query;


  sep = strstr(url, "//");
  if(!sep)
    sep = url;
  else
    sep += 2;

  query = strchr(sep, '?');
  sep = strchr(sep, '/');

  if(!sep)
    sep = url + strlen(url);

  if(!query)
    query = url + strlen(url);

  return sep < query ? sep : query;
}
# 137 "urlapi.c"
static const char hexdigits[] = "0123456789abcdef";






static CURLUcode urlencode_str(struct dynbuf *o, const char *url,
                               size_t len, 
# 145 "urlapi.c" 3 4
                                          _Bool 
# 145 "urlapi.c"
                                               relative,
                               
# 146 "urlapi.c" 3 4
                              _Bool 
# 146 "urlapi.c"
                                   query)
{

  
# 149 "urlapi.c" 3 4
 _Bool 
# 149 "urlapi.c"
      left = !query;
  const unsigned char *iptr;
  const unsigned char *host_sep = (const unsigned char *) url;
  CURLcode result;

  if(!relative)
    host_sep = (const unsigned char *) find_host_sep(url);

  for(iptr = (unsigned char *)url;
      len; iptr++, len--) {

    if(iptr < host_sep) {
      result = curlx_dyn_addn(o,iptr,1);
      if(result)
        return ((result) == CURLE_TOO_LARGE ? CURLUE_TOO_LARGE : CURLUE_OUT_OF_MEMORY);
      continue;
    }

    if(*iptr == ' ') {
      if(left)
        result = curlx_dyn_addn(o,"%20",3);
      else
        result = curlx_dyn_addn(o,"+",1);
      if(result)
        return ((result) == CURLE_TOO_LARGE ? CURLUE_TOO_LARGE : CURLUE_OUT_OF_MEMORY);
      continue;
    }

    if(*iptr == '?')
      left = 
# 178 "urlapi.c" 3 4
            0
# 178 "urlapi.c"
                 ;

    if((!((((unsigned char)(*iptr) <= 0x1f) || ((*iptr) == 0x7f)) || ((((*iptr) == ' ') || ((*iptr) == '\t')) || (((*iptr) >= 0xa) && ((*iptr) <= 0x0d))) || ((((*iptr) >= 9) && ((*iptr) <= 0x0d)) || (((*iptr) > ' ') && ((*iptr) <= 0x7e)))))) {
      char out[3]={'%'};
      out[1] = hexdigits[*iptr>>4];
      out[2] = hexdigits[*iptr & 0xf];
      result = curlx_dyn_addn(o,out,3);
    }
    else
      result = curlx_dyn_addn(o,iptr,1);
    if(result)
      return ((result) == CURLE_TOO_LARGE ? CURLUE_TOO_LARGE : CURLUE_OUT_OF_MEMORY);
  }

  return CURLUE_OK;
}
# 203 "urlapi.c"
size_t Curl_is_absolute_url(const char *url, char *buf, size_t buflen,
                            
# 204 "urlapi.c" 3 4
                           _Bool 
# 204 "urlapi.c"
                                guess_scheme)
{
  int i = 0;
  do { } while(0);
  (void)buflen;
  if(buf)
    buf[0] = 0;




  if(((((url[0]) >= 'a') && ((url[0]) <= 'z')) || (((url[0]) >= 'A') && ((url[0]) <= 'Z'))))
    for(i = 1; i < 40; ++i) {
      char s = url[i];
      if(s && (((((s) >= '0') && ((s) <= '9')) || (((s) >= 'a') && ((s) <= 'z')) || (((s) >= 'A') && ((s) <= 'Z'))) || (s == '+') || (s == '-') || (s == '.') )) {



      }
      else {
        break;
      }
    }
  if(i && (url[i] == ':') && ((url[i + 1] == '/') || !guess_scheme)) {





    size_t len = i;
    if(buf) {
      buf[i] = 0;
      while(i--) {
        buf[i] = Curl_raw_tolower(url[i]);
      }
    }
    return len;
  }
  return 0;
}
# 253 "urlapi.c"
static CURLcode concat_url(char *base, const char *relurl, char **newurl)
{





  struct dynbuf newest;
  char *protsep;
  char *pathsep;
  
# 263 "urlapi.c" 3 4
 _Bool 
# 263 "urlapi.c"
      host_changed = 
# 263 "urlapi.c" 3 4
                     0
# 263 "urlapi.c"
                          ;
  const char *useurl = relurl;
  CURLcode result = CURLE_OK;
  CURLUcode uc;
  *newurl = 0;


  protsep = strstr(base, "//");
  if(!protsep)
    protsep = base;
  else
    protsep += 2;

  if('/' != relurl[0]) {
    int level = 0;



    pathsep = strchr(protsep, '?');
    if(pathsep)
      *pathsep = 0;





    if(useurl[0] != '?') {
      pathsep = strrchr(protsep, '/');
      if(pathsep)
        *pathsep = 0;
    }



    pathsep = strchr(protsep, '/');
    if(pathsep)
      protsep = pathsep + 1;
    else
      protsep = 0;




    if((useurl[0] == '.') && (useurl[1] == '/'))
      useurl += 2;

    while((useurl[0] == '.') &&
          (useurl[1] == '.') &&
          (useurl[2] == '/')) {
      level++;
      useurl += 3;
    }

    if(protsep) {
      while(level--) {

        pathsep = strrchr(protsep, '/');
        if(pathsep)
          *pathsep = 0;
        else {
          *protsep = 0;
          break;
        }
      }
    }
  }
  else {


    if(relurl[1] == '/') {


      *protsep = 0;
      useurl = &relurl[2];

      host_changed = 
# 338 "urlapi.c" 3 4
                    1
# 338 "urlapi.c"
                        ;
    }
    else {


      pathsep = strchr(protsep, '/');
      if(pathsep) {



        char *sep = strchr(protsep, '?');
        if(sep && (sep < pathsep))
          pathsep = sep;
        *pathsep = 0;
      }
      else {




        pathsep = strchr(protsep, '?');
        if(pathsep)
          *pathsep = 0;
      }
    }
  }

  curlx_dyn_init(&newest,8000000);


  result = curlx_dyn_add(&newest,base);
  if(result)
    return result;


  if(('/' == useurl[0]) || (protsep && !*protsep) || ('?' == useurl[0]))
    ;
  else {
    result = curlx_dyn_addn(&newest,"/",1);
    if(result)
      return result;
  }


  uc = urlencode_str(&newest, useurl, strlen(useurl), !host_changed,
                     
# 383 "urlapi.c" 3 4
                    0
# 383 "urlapi.c"
                         );
  if(uc)
    return (uc == CURLUE_TOO_LARGE) ? CURLE_TOO_LARGE : CURLE_OUT_OF_MEMORY;

  *newurl = curlx_dyn_ptr(&newest);
  return CURLE_OK;
}


static CURLUcode junkscan(const char *url, size_t *urllen, unsigned int flags)
{
  static const char badbytes[]={
          0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07,
    0x08, 0x09, 0x0a, 0x0b, 0x0c, 0x0d, 0x0e, 0x0f,
    0x10, 0x11, 0x12, 0x13, 0x14, 0x15, 0x16, 0x17,
    0x18, 0x19, 0x1a, 0x1b, 0x1c, 0x1d, 0x1e, 0x1f,
    0x7f, 0x00
  };
  size_t n = strlen(url);
  size_t nfine;

  if(n > 8000000)

    return CURLUE_MALFORMED_INPUT;

  nfine = strcspn(url, badbytes);
  if((nfine != n) ||
     (!(flags & (1<<11)) && strchr(url, ' ')))
    return CURLUE_MALFORMED_INPUT;

  *urllen = n;
  return CURLUE_OK;
}
# 424 "urlapi.c"
static CURLUcode parse_hostname_login(struct Curl_URL *u,
                                      const char *login,
                                      size_t len,
                                      unsigned int flags,
                                      size_t *offset)
{
  CURLUcode result = CURLUE_OK;
  CURLcode ccode;
  char *userp = 0;
  char *passwdp = 0;
  char *optionsp = 0;
  const struct Curl_handler *h = 0;
# 444 "urlapi.c"
  char *ptr;

  do { } while(0);

  *offset = 0;
  ptr = memchr(login, '@', len);
  if(!ptr)
    goto out;




  ptr++;


  if(u->scheme)
    h = Curl_get_scheme_handler(u->scheme);



  ccode = Curl_parse_login_details(login, ptr - login - 1,
                                   &userp, &passwdp,
                                   (h && (h->flags & (1<<10))) ?
                                   &optionsp:0);
  if(ccode) {
    result = CURLUE_BAD_LOGIN;
    goto out;
  }

  if(userp) {
    if(flags & (1<<5)) {

      result = CURLUE_USER_NOT_ALLOWED;
      goto out;
    }
    Curl_cfree(u->user);
    u->user = userp;
  }

  if(passwdp) {
    Curl_cfree(u->password);
    u->password = passwdp;
  }

  if(optionsp) {
    Curl_cfree(u->options);
    u->options = optionsp;
  }


  *offset = ptr - login;
  return CURLUE_OK;

out:

  Curl_cfree(userp);
  Curl_cfree(passwdp);
  Curl_cfree(optionsp);
  u->user = 0;
  u->password = 0;
  u->options = 0;

  return result;
}

static CURLUcode Curl_parse_port(struct Curl_URL *u, struct dynbuf *host,
                                   
# 510 "urlapi.c" 3 4
                                  _Bool 
# 510 "urlapi.c"
                                       has_scheme)
{
  char *portptr;
  char *hostname = curlx_dyn_ptr(host);



  if(hostname[0] == '[') {
    portptr = strchr(hostname, ']');
    if(!portptr)
      return CURLUE_BAD_IPV6;
    portptr++;

    if(*portptr) {
      if(*portptr != ':')
        return CURLUE_BAD_PORT_NUMBER;
    }
    else
      portptr = 0;
  }
  else
    portptr = strchr(hostname, ':');

  if(portptr) {
    char *rest = 0;
    long port;
    size_t keep = portptr - hostname;
# 545 "urlapi.c"
    curlx_dyn_setlen(host,keep);
    portptr++;
    if(!*portptr)
      return has_scheme ? CURLUE_OK : CURLUE_BAD_PORT_NUMBER;

    if(!(((*portptr) >= '0') && ((*portptr) <= '9')))
      return CURLUE_BAD_PORT_NUMBER;

    port = strtol(portptr, &rest, 10);

    if(port > 0xffff)
      return CURLUE_BAD_PORT_NUMBER;

    if(rest[0])
      return CURLUE_BAD_PORT_NUMBER;

    u->portnum = port;

    Curl_cfree(u->port);
    u->port = curl_maprintf("%ld", port);
    if(!u->port)
      return CURLUE_OUT_OF_MEMORY;
  }

  return CURLUE_OK;
}


static CURLUcode ipv6_parse(struct Curl_URL *u, char *hostname,
                            size_t hlen)
{
  size_t len;
  do { } while(0);
  if(hlen < 4)
    return CURLUE_BAD_IPV6;
  hostname++;
  hlen -= 2;


  len = strspn(hostname, "0123456789abcdefABCDEF:.");

  if(hlen != len) {
    hlen = len;
    if(hostname[len] == '%') {

      char zoneid[16];
      int i = 0;
      char *h = &hostname[len + 1];

      if(!strncmp(h, "25", 2) && h[2] && (h[2] != ']'))
        h += 2;
      while(*h && (*h != ']') && (i < 15))
        zoneid[i++] = *h++;
      if(!i || (']' != *h))
        return CURLUE_BAD_IPV6;
      zoneid[i] = 0;
      u->zoneid = Curl_cstrdup(zoneid);
      if(!u->zoneid)
        return CURLUE_OUT_OF_MEMORY;
      hostname[len] = ']';
      hostname[len + 1] = 0;
    }
    else
      return CURLUE_BAD_IPV6;

  }


  {
    char dest[16];
    char norm[sizeof("ffff:ffff:ffff:ffff:ffff:ffff:255.255.255.255")];
    hostname[hlen] = 0;
    if(1 != inet_pton((2 + 1),hostname,dest))
      return CURLUE_BAD_IPV6;


    if(inet_ntop((2 + 1), dest, norm, (curl_socklen_t)sizeof(norm)) &&
       (strlen(norm) < hlen)) {
      strcpy(hostname, norm);
      hlen = strlen(norm);
      hostname[hlen + 1] = 0;
    }
    hostname[hlen] = ']';
  }
  return CURLUE_OK;
}

static CURLUcode hostname_check(struct Curl_URL *u, char *hostname,
                                size_t hlen)
{
  size_t len;
  do { } while(0);

  if(!hlen)
    return CURLUE_NO_HOST;
  else if(hostname[0] == '[')
    return ipv6_parse(u, hostname, hlen);
  else {

    len = strcspn(hostname, " \r\n\t/:#?!@{}[]\\$\'\"^`*<>=;,+&()%");
    if(hlen != len)

      return CURLUE_BAD_HOSTNAME;
  }
  return CURLUE_OK;
}
# 672 "urlapi.c"
static int ipv4_normalize(struct dynbuf *host)
{
  
# 674 "urlapi.c" 3 4
 _Bool 
# 674 "urlapi.c"
      done = 
# 674 "urlapi.c" 3 4
             0
# 674 "urlapi.c"
                  ;
  int n = 0;
  const char *c = curlx_dyn_ptr(host);
  unsigned long parts[4] = {0, 0, 0, 0};
  CURLcode result = CURLE_OK;

  if(*c == '[')
    return 3;

  while(!done) {
    char *endp = 0;
    unsigned long l;
    if(!(((*c) >= '0') && ((*c) <= '9')))

      return 1;
    l = strtoul(c, &endp, 0);

    parts[n] = l;
    c = endp;

    switch(*c) {
    case '.':
      if(n == 3)
        return 1;
      n++;
      c++;
      break;

    case '\0':
      done = 
# 703 "urlapi.c" 3 4
            1
# 703 "urlapi.c"
                ;
      break;

    default:
      return 1;
    }


    if((l == ULONG_MAX) && (errno == ERANGE))
      return 1;



    if(l > UINT_MAX)
      return 1;

  }

  switch(n) {
  case 0:
    curlx_dyn_reset(host);

    result = curlx_dyn_addf(host, "%u.%u.%u.%u",
                           (unsigned int)(parts[0] >> 24),
                           (unsigned int)((parts[0] >> 16) & 0xff),
                           (unsigned int)((parts[0] >> 8) & 0xff),
                           (unsigned int)(parts[0] & 0xff));
    break;
  case 1:
    if((parts[0] > 0xff) || (parts[1] > 0xffffff))
      return 1;
    curlx_dyn_reset(host);
    result = curlx_dyn_addf(host, "%u.%u.%u.%u",
                           (unsigned int)(parts[0]),
                           (unsigned int)((parts[1] >> 16) & 0xff),
                           (unsigned int)((parts[1] >> 8) & 0xff),
                           (unsigned int)(parts[1] & 0xff));
    break;
  case 2:
    if((parts[0] > 0xff) || (parts[1] > 0xff) || (parts[2] > 0xffff))
      return 1;
    curlx_dyn_reset(host);
    result = curlx_dyn_addf(host, "%u.%u.%u.%u",
                           (unsigned int)(parts[0]),
                           (unsigned int)(parts[1]),
                           (unsigned int)((parts[2] >> 8) & 0xff),
                           (unsigned int)(parts[2] & 0xff));
    break;
  case 3:
    if((parts[0] > 0xff) || (parts[1] > 0xff) || (parts[2] > 0xff) ||
       (parts[3] > 0xff))
      return 1;
    curlx_dyn_reset(host);
    result = curlx_dyn_addf(host, "%u.%u.%u.%u",
                           (unsigned int)(parts[0]),
                           (unsigned int)(parts[1]),
                           (unsigned int)(parts[2]),
                           (unsigned int)(parts[3]));
    break;
  }
  if(result)
    return -1;
  return 2;
}


static CURLUcode urldecode_host(struct dynbuf *host)
{
  char *per = 0;
  const char *hostname = curlx_dyn_ptr(host);
  per = strchr(hostname, '%');
  if(!per)

    return CURLUE_OK;
  else {

    size_t dlen;
    char *decoded;
    CURLcode result = Curl_urldecode(hostname, 0, &decoded, &dlen,
                                     REJECT_CTRL);
    if(result)
      return CURLUE_BAD_HOSTNAME;
    curlx_dyn_reset(host);
    result = curlx_dyn_addn(host,decoded,dlen);
    Curl_cfree(decoded);
    if(result)
      return ((result) == CURLE_TOO_LARGE ? CURLUE_TOO_LARGE : CURLUE_OUT_OF_MEMORY);
  }

  return CURLUE_OK;
}

static CURLUcode parse_authority(struct Curl_URL *u,
                                 const char *auth, size_t authlen,
                                 unsigned int flags,
                                 struct dynbuf *host,
                                 
# 799 "urlapi.c" 3 4
                                _Bool 
# 799 "urlapi.c"
                                     has_scheme)
{
  size_t offset;
  CURLUcode uc;
  CURLcode result;




  uc = parse_hostname_login(u, auth, authlen, flags, &offset);
  if(uc)
    goto out;

  result = curlx_dyn_addn(host,auth + offset,authlen - offset);
  if(result) {
    uc = ((result) == CURLE_TOO_LARGE ? CURLUE_TOO_LARGE : CURLUE_OUT_OF_MEMORY);
    goto out;
  }

  uc = Curl_parse_port(u, host, has_scheme);
  if(uc)
    goto out;

  if(!curlx_dyn_len(host))
    return CURLUE_NO_HOST;

  switch(ipv4_normalize(host)) {
  case 2:
    break;
  case 3:
    uc = ipv6_parse(u, curlx_dyn_ptr(host), curlx_dyn_len(host));
    break;
  case 1:
    uc = urldecode_host(host);
    if(!uc)
      uc = hostname_check(u, curlx_dyn_ptr(host), curlx_dyn_len(host));
    break;
  case -1:
    uc = CURLUE_OUT_OF_MEMORY;
    break;
  case -2:
  default:
    uc = CURLUE_BAD_HOSTNAME;
    break;
  }

out:
  return uc;
}

CURLUcode Curl_url_set_authority(CURLU *u, const char *authority,
                                 unsigned int flags)
{
  CURLUcode result;
  struct dynbuf host;

  do { } while(0);
  curlx_dyn_init(&host,8000000);

  result = parse_authority(u, authority, strlen(authority), flags,
                           &host, !!u->scheme);
  if(result)
    curlx_dyn_free(&host);
  else {
    Curl_cfree(u->host);
    u->host = curlx_dyn_ptr(&host);
  }
  return result;
}
# 889 "urlapi.c"
static int dedotdotify(const char *input, size_t clen, char **outp);
static int dedotdotify(const char *input, size_t clen, char **outp)
{
  char *outptr;
  const char *endp = &input[clen];
  char *out;

  *outp = 0;

  if((clen < 2) || !memchr(input, '.', clen))
    return 0;

  out = Curl_cmalloc(clen + 1);
  if(!out)
    return 1;

  *out = 0;
  outptr = out;

  do {
    
# 909 "urlapi.c" 3 4
   _Bool 
# 909 "urlapi.c"
        dotdot = 
# 909 "urlapi.c" 3 4
                 1
# 909 "urlapi.c"
                     ;
    if(*input == '.') {



      if(!strncmp("./", input, 2)) {
        input += 2;
        clen -= 2;
      }
      else if(!strncmp("../", input, 3)) {
        input += 3;
        clen -= 3;
      }



      else if(!strcmp(".", input) || !strcmp("..", input) ||
              !strncmp(".?", input, 2) || !strncmp("..?", input, 3)) {
        *out = 0;
        break;
      }
      else
        dotdot = 
# 931 "urlapi.c" 3 4
                0
# 931 "urlapi.c"
                     ;
    }
    else if(*input == '/') {



      if(!strncmp("/./", input, 3)) {
        input += 2;
        clen -= 2;
      }
      else if(!strcmp("/.", input) || !strncmp("/.?", input, 3)) {
        *outptr++ = '/';
        *outptr = 0;
        break;
      }






      else if(!strncmp("/../", input, 4)) {
        input += 3;
        clen -= 3;

        while(outptr > out) {
          outptr--;
          if(*outptr == '/')
            break;
        }
        *outptr = 0;
      }
      else if(!strcmp("/..", input) || !strncmp("/..?", input, 4)) {

        while(outptr > out) {
          outptr--;
          if(*outptr == '/')
            break;
        }
        *outptr++ = '/';
        *outptr = 0;
        break;
      }
      else
        dotdot = 
# 975 "urlapi.c" 3 4
                0
# 975 "urlapi.c"
                     ;
    }
    else
      dotdot = 
# 978 "urlapi.c" 3 4
              0
# 978 "urlapi.c"
                   ;

    if(!dotdot) {





      do {
        *outptr++ = *input++;
        clen--;
      } while(*input && (*input != '/') && (*input != '?'));
      *outptr = 0;
    }


  } while(input < endp);

  *outp = out;
  return 0;
}

static CURLUcode parseurl(const char *url, CURLU *u, unsigned int flags)
{
  const char *path;
  size_t pathlen;
  char *query = 0;
  char *fragment = 0;
  char schemebuf[40 + 1];
  size_t schemelen = 0;
  size_t urllen;
  CURLUcode result = CURLUE_OK;
  size_t fraglen = 0;
  struct dynbuf host;

  do { } while(0);

  curlx_dyn_init(&host,8000000);

  result = junkscan(url, &urllen, flags);
  if(result)
    goto fail;

  schemelen = Curl_is_absolute_url(url, schemebuf, sizeof(schemebuf),
                                   flags & ((1<<9)|
                                            (1<<2)));


  if(schemelen && !strcmp(schemebuf, "file")) {
    
# 1027 "urlapi.c" 3 4
   _Bool 
# 1027 "urlapi.c"
        uncpath = 
# 1027 "urlapi.c" 3 4
                  0
# 1027 "urlapi.c"
                       ;
    if(urllen <= 6) {

      result = CURLUE_BAD_FILE_URL;
      goto fail;
    }


    path = (char *)&url[5];
    pathlen = urllen - 5;

    u->scheme = Curl_cstrdup("file");
    if(!u->scheme) {
      result = CURLUE_OUT_OF_MEMORY;
      goto fail;
    }







    if(path[0] == '/' && path[1] == '/') {

      const char *ptr = &path[2];
# 1073 "urlapi.c"
      if(ptr[0] != '/' && !((('a' <= (ptr)[0] && (ptr)[0] <= 'z') || ('A' <= (ptr)[0] && (ptr)[0] <= 'Z')) && ((ptr)[1] == ':' || (ptr)[1] == '|') && ((ptr)[2] == '/' || (ptr)[2] == '\\' || (ptr)[2] == 0))) {


        if(curl_strnequal(ptr, "localhost/",sizeof("localhost/")-1) ||
           curl_strnequal(ptr, "127.0.0.1/",sizeof("127.0.0.1/")-1)) {
          ptr += 9;
        }
        else {
# 1107 "urlapi.c"
          result = CURLUE_BAD_FILE_URL;
          goto fail;

        }
      }

      path = ptr;
      pathlen = urllen - (ptr - url);
    }

    if(!uncpath)

      curlx_dyn_reset(&host);




    if(('/' == path[0] && ((('a' <= (&path[1])[0] && (&path[1])[0] <= 'z') || ('A' <= (&path[1])[0] && (&path[1])[0] <= 'Z')) && ((&path[1])[1] == ':' || (&path[1])[1] == '|') && ((&path[1])[2] == '/' || (&path[1])[2] == '\\' || (&path[1])[2] == 0))) ||
       ((('a' <= (path)[0] && (path)[0] <= 'z') || ('A' <= (path)[0] && (path)[0] <= 'Z')) && ((path)[1] == ':' || (path)[1] == '|') && ((path)[2] == '/' || (path)[2] == '\\' || (path)[2] == 0))) {

      result = CURLUE_BAD_FILE_URL;
      goto fail;
    }
# 1139 "urlapi.c"
  }
  else {

    const char *schemep = 0;
    const char *hostp;
    size_t hostlen;

    if(schemelen) {
      int i = 0;
      const char *p = &url[schemelen + 1];
      while((*p == '/') && (i < 4)) {
        p++;
        i++;
      }

      schemep = schemebuf;
      if(!Curl_get_scheme_handler(schemep) &&
         !(flags & (1<<3))) {
        result = CURLUE_UNSUPPORTED_SCHEME;
        goto fail;
      }

      if((i < 1) || (i > 3)) {

        result = CURLUE_BAD_SLASHES;
        goto fail;
      }
      hostp = p;
    }
    else {


      if(!(flags & ((1<<2)|(1<<9)))) {
        result = CURLUE_BAD_SCHEME;
        goto fail;
      }
      if(flags & (1<<2))
        schemep = "https";




      hostp = url;
    }

    if(schemep) {
      u->scheme = Curl_cstrdup(schemep);
      if(!u->scheme) {
        result = CURLUE_OUT_OF_MEMORY;
        goto fail;
      }
    }


    hostlen = strcspn(hostp, "/?#");
    path = &hostp[hostlen];


    pathlen = urllen - (path - url);
    if(hostlen) {

      result = parse_authority(u, hostp, hostlen, flags, &host, schemelen);
      if(result)
        goto fail;

      if((flags & (1<<9)) && !schemep) {
        const char *hostname = curlx_dyn_ptr(&host);

        if(curl_strnequal(hostname, "ftp.",sizeof("ftp.")-1))
          schemep = "ftp";
        else if(curl_strnequal(hostname, "dict.",sizeof("dict.")-1))
          schemep = "dict";
        else if(curl_strnequal(hostname, "ldap.",sizeof("ldap.")-1))
          schemep = "ldap";
        else if(curl_strnequal(hostname, "imap.",sizeof("imap.")-1))
          schemep = "imap";
        else if(curl_strnequal(hostname, "smtp.",sizeof("smtp.")-1))
          schemep = "smtp";
        else if(curl_strnequal(hostname, "pop3.",sizeof("pop3.")-1))
          schemep = "pop3";
        else
          schemep = "http";

        u->scheme = Curl_cstrdup(schemep);
        if(!u->scheme) {
          result = CURLUE_OUT_OF_MEMORY;
          goto fail;
        }
      }
    }
    else if(flags & (1<<10)) {

      if(curlx_dyn_add(&host,"")) {
        result = CURLUE_OUT_OF_MEMORY;
        goto fail;
      }
    }
    else {
      result = CURLUE_NO_HOST;
      goto fail;
    }
  }

  fragment = strchr(path, '#');
  if(fragment) {
    fraglen = pathlen - (fragment - path);
    if(fraglen > 1) {

      if(flags & (1<<7)) {
        struct dynbuf enc;
        curlx_dyn_init(&enc,8000000);
        result = urlencode_str(&enc, fragment + 1, fraglen - 1, 
# 1250 "urlapi.c" 3 4
                                                               1
# 1250 "urlapi.c"
                                                                   , 
# 1250 "urlapi.c" 3 4
                                                                     0
# 1250 "urlapi.c"
                                                                          );
        if(result)
          goto fail;
        u->fragment = curlx_dyn_ptr(&enc);
      }
      else {
        u->fragment = Curl_memdup0(fragment + 1, fraglen - 1);
        if(!u->fragment) {
          result = CURLUE_OUT_OF_MEMORY;
          goto fail;
        }
      }
    }

    pathlen -= fraglen;
  }

  query = memchr(path, '?', pathlen);
  if(query) {
    size_t qlen = fragment ? (size_t)(fragment - query) :
      pathlen - (query - path);
    pathlen -= qlen;
    if(qlen > 1) {
      if(flags & (1<<7)) {
        struct dynbuf enc;
        curlx_dyn_init(&enc,8000000);

        result = urlencode_str(&enc, query + 1, qlen - 1, 
# 1277 "urlapi.c" 3 4
                                                         1
# 1277 "urlapi.c"
                                                             , 
# 1277 "urlapi.c" 3 4
                                                               1
# 1277 "urlapi.c"
                                                                   );
        if(result)
          goto fail;
        u->query = curlx_dyn_ptr(&enc);
      }
      else {
        u->query = Curl_memdup0(query + 1, qlen - 1);
        if(!u->query) {
          result = CURLUE_OUT_OF_MEMORY;
          goto fail;
        }
      }
    }
    else {

      u->query = Curl_cstrdup("");
      if(!u->query) {
        result = CURLUE_OUT_OF_MEMORY;
        goto fail;
      }
    }
  }

  if(pathlen && (flags & (1<<7))) {
    struct dynbuf enc;
    curlx_dyn_init(&enc,8000000);
    result = urlencode_str(&enc, path, pathlen, 
# 1303 "urlapi.c" 3 4
                                               1
# 1303 "urlapi.c"
                                                   , 
# 1303 "urlapi.c" 3 4
                                                     0
# 1303 "urlapi.c"
                                                          );
    if(result)
      goto fail;
    pathlen = curlx_dyn_len(&enc);
    path = u->path = curlx_dyn_ptr(&enc);
  }

  if(pathlen <= 1) {

    path = 0;
  }
  else {
    if(!u->path) {
      u->path = Curl_memdup0(path, pathlen);
      if(!u->path) {
        result = CURLUE_OUT_OF_MEMORY;
        goto fail;
      }
      path = u->path;
    }
    else if(flags & (1<<7))

      u->path[pathlen] = 0;

    if(!(flags & (1<<4))) {

      char *dedot;
      int err = dedotdotify((char *)path, pathlen, &dedot);
      if(err) {
        result = CURLUE_OUT_OF_MEMORY;
        goto fail;
      }
      if(dedot) {
        Curl_cfree(u->path);
        u->path = dedot;
      }
    }
  }

  u->host = curlx_dyn_ptr(&host);

  return result;
fail:
  curlx_dyn_free(&host);
  free_urlhandle(u);
  return result;
}




static CURLUcode parseurl_and_replace(const char *url, CURLU *u,
                                      unsigned int flags)
{
  CURLUcode result;
  CURLU tmpurl;
  memset(&tmpurl, 0, sizeof(tmpurl));
  result = parseurl(url, &tmpurl, flags);
  if(!result) {
    free_urlhandle(u);
    *u = tmpurl;
  }
  return result;
}



CURLU *curl_url(void)
{
  return Curl_ccalloc(1, sizeof(struct Curl_URL));
}

void curl_url_cleanup(CURLU *u)
{
  if(u) {
    free_urlhandle(u);
    Curl_cfree(u);
  }
}
# 1392 "urlapi.c"
CURLU *curl_url_dup(const CURLU *in)
{
  struct Curl_URL *u = Curl_ccalloc(1, sizeof(struct Curl_URL));
  if(u) {
    do { if(in->scheme) { u->scheme = Curl_cstrdup(in->scheme); if(!u->scheme) goto fail; } } while(0);
    do { if(in->user) { u->user = Curl_cstrdup(in->user); if(!u->user) goto fail; } } while(0);
    do { if(in->password) { u->password = Curl_cstrdup(in->password); if(!u->password) goto fail; } } while(0);
    do { if(in->options) { u->options = Curl_cstrdup(in->options); if(!u->options) goto fail; } } while(0);
    do { if(in->host) { u->host = Curl_cstrdup(in->host); if(!u->host) goto fail; } } while(0);
    do { if(in->port) { u->port = Curl_cstrdup(in->port); if(!u->port) goto fail; } } while(0);
    do { if(in->path) { u->path = Curl_cstrdup(in->path); if(!u->path) goto fail; } } while(0);
    do { if(in->query) { u->query = Curl_cstrdup(in->query); if(!u->query) goto fail; } } while(0);
    do { if(in->fragment) { u->fragment = Curl_cstrdup(in->fragment); if(!u->fragment) goto fail; } } while(0);
    do { if(in->zoneid) { u->zoneid = Curl_cstrdup(in->zoneid); if(!u->zoneid) goto fail; } } while(0);
    u->portnum = in->portnum;
  }
  return u;
fail:
  curl_url_cleanup(u);
  return 0;
}

CURLUcode curl_url_get(const CURLU *u, CURLUPart what,
                       char **part, unsigned int flags)
{
  const char *ptr;
  CURLUcode ifmissing = CURLUE_UNKNOWN_PART;
  char portbuf[7];
  
# 1420 "urlapi.c" 3 4
 _Bool 
# 1420 "urlapi.c"
      urldecode = (flags & (1<<6))?1:0;
  
# 1421 "urlapi.c" 3 4
 _Bool 
# 1421 "urlapi.c"
      urlencode = (flags & (1<<7))?1:0;
  
# 1422 "urlapi.c" 3 4
 _Bool 
# 1422 "urlapi.c"
      punycode = 
# 1422 "urlapi.c" 3 4
                 0
# 1422 "urlapi.c"
                      ;
  
# 1423 "urlapi.c" 3 4
 _Bool 
# 1423 "urlapi.c"
      depunyfy = 
# 1423 "urlapi.c" 3 4
                 0
# 1423 "urlapi.c"
                      ;
  
# 1424 "urlapi.c" 3 4
 _Bool 
# 1424 "urlapi.c"
      plusdecode = 
# 1424 "urlapi.c" 3 4
                   0
# 1424 "urlapi.c"
                        ;
  (void)flags;
  if(!u)
    return CURLUE_BAD_HANDLE;
  if(!part)
    return CURLUE_BAD_PARTPOINTER;
  *part = 0;

  switch(what) {
  case CURLUPART_SCHEME:
    ptr = u->scheme;
    ifmissing = CURLUE_NO_SCHEME;
    urldecode = 
# 1436 "urlapi.c" 3 4
               0
# 1436 "urlapi.c"
                    ;
    break;
  case CURLUPART_USER:
    ptr = u->user;
    ifmissing = CURLUE_NO_USER;
    break;
  case CURLUPART_PASSWORD:
    ptr = u->password;
    ifmissing = CURLUE_NO_PASSWORD;
    break;
  case CURLUPART_OPTIONS:
    ptr = u->options;
    ifmissing = CURLUE_NO_OPTIONS;
    break;
  case CURLUPART_HOST:
    ptr = u->host;
    ifmissing = CURLUE_NO_HOST;
    punycode = (flags & (1<<12))?1:0;
    depunyfy = (flags & (1<<13))?1:0;
    break;
  case CURLUPART_ZONEID:
    ptr = u->zoneid;
    ifmissing = CURLUE_NO_ZONEID;
    break;
  case CURLUPART_PORT:
    ptr = u->port;
    ifmissing = CURLUE_NO_PORT;
    urldecode = 
# 1463 "urlapi.c" 3 4
               0
# 1463 "urlapi.c"
                    ;
    if(!ptr && (flags & (1<<0)) && u->scheme) {


      const struct Curl_handler *h = Curl_get_scheme_handler(u->scheme);
      if(h) {
        curl_msnprintf(portbuf, sizeof(portbuf), "%u", h->defport);
        ptr = portbuf;
      }
    }
    else if(ptr && u->scheme) {


      const struct Curl_handler *h = Curl_get_scheme_handler(u->scheme);
      if(h && (h->defport == u->portnum) &&
         (flags & (1<<1)))
        ptr = 0;
    }
    break;
  case CURLUPART_PATH:
    ptr = u->path;
    if(!ptr)
      ptr = "/";
    break;
  case CURLUPART_QUERY:
    ptr = u->query;
    ifmissing = CURLUE_NO_QUERY;
    plusdecode = urldecode;
    break;
  case CURLUPART_FRAGMENT:
    ptr = u->fragment;
    ifmissing = CURLUE_NO_FRAGMENT;
    break;
  case CURLUPART_URL: {
    char *url;
    char *scheme;
    char *options = u->options;
    char *port = u->port;
    char *allochost = 0;
    punycode = (flags & (1<<12))?1:0;
    depunyfy = (flags & (1<<13))?1:0;
    if(u->scheme && curl_strequal("file",u->scheme)) {
      url = curl_maprintf("file://%s%s%s",
                    u->path,
                    u->fragment? "#": "",
                    u->fragment? u->fragment : "");
    }
    else if(!u->host)
      return CURLUE_NO_HOST;
    else {
      const struct Curl_handler *h = 0;
      if(u->scheme)
        scheme = u->scheme;
      else if(flags & (1<<2))
        scheme = (char *) "https";
      else
        return CURLUE_NO_SCHEME;

      h = Curl_get_scheme_handler(scheme);
      if(!port && (flags & (1<<0))) {


        if(h) {
          curl_msnprintf(portbuf, sizeof(portbuf), "%u", h->defport);
          port = portbuf;
        }
      }
      else if(port) {


        if(h && (h->defport == u->portnum) &&
           (flags & (1<<1)))
          port = 0;
      }

      if(h && !(h->flags & (1<<10)))
        options = 0;

      if(u->host[0] == '[') {
        if(u->zoneid) {

          struct dynbuf enc;
          size_t hostlen = strlen(u->host);
          curlx_dyn_init(&enc,8000000);
          if(curlx_dyn_addf(&enc, "%.*s%%25%s]", (int)hostlen - 1, u->host,
                           u->zoneid))
            return CURLUE_OUT_OF_MEMORY;
          allochost = curlx_dyn_ptr(&enc);
        }
      }
      else if(urlencode) {
        allochost = curl_easy_escape(0, u->host, 0);
        if(!allochost)
          return CURLUE_OUT_OF_MEMORY;
      }
      else if(punycode) {
        if(!Curl_is_ASCII_name(u->host)) {

          return CURLUE_LACKS_IDN;






        }
      }
      else if(depunyfy) {
        if(Curl_is_ASCII_name(u->host) && !strncmp("xn--", u->host, 4)) {

          return CURLUE_LACKS_IDN;







        }
      }

      url = curl_maprintf("%s://%s%s%s%s%s%s%s%s%s%s%s%s%s%s",
                    scheme,
                    u->user ? u->user : "",
                    u->password ? ":": "",
                    u->password ? u->password : "",
                    options ? ";" : "",
                    options ? options : "",
                    (u->user || u->password || options) ? "@": "",
                    allochost ? allochost : u->host,
                    port ? ":": "",
                    port ? port : "",
                    u->path ? u->path : "/",
                    (u->query && u->query[0]) ? "?": "",
                    (u->query && u->query[0]) ? u->query : "",
                    u->fragment? "#": "",
                    u->fragment? u->fragment : "");
      Curl_cfree(allochost);
    }
    if(!url)
      return CURLUE_OUT_OF_MEMORY;
    *part = url;
    return CURLUE_OK;
  }
  default:
    ptr = 0;
    break;
  }
  if(ptr) {
    size_t partlen = strlen(ptr);
    size_t i = 0;
    *part = Curl_memdup0(ptr, partlen);
    if(!*part)
      return CURLUE_OUT_OF_MEMORY;
    if(plusdecode) {

      char *plus = *part;
      for(i = 0; i < partlen; ++plus, i++) {
        if(*plus == '+')
          *plus = ' ';
      }
    }
    if(urldecode) {
      char *decoded;
      size_t dlen;


      CURLcode res = Curl_urldecode(*part, 0, &decoded, &dlen, REJECT_CTRL);
      Curl_cfree(*part);
      if(res) {
        *part = 0;
        return CURLUE_URLDECODE;
      }
      *part = decoded;
      partlen = dlen;
    }
    if(urlencode) {
      struct dynbuf enc;
      CURLUcode uc;
      curlx_dyn_init(&enc,8000000);
      uc = urlencode_str(&enc, *part, partlen, 
# 1643 "urlapi.c" 3 4
                                              1
# 1643 "urlapi.c"
                                                  , what == CURLUPART_QUERY);
      if(uc)
        return uc;
      Curl_cfree(*part);
      *part = curlx_dyn_ptr(&enc);
    }
    else if(punycode) {
      if(!Curl_is_ASCII_name(u->host)) {

        return CURLUE_LACKS_IDN;
# 1662 "urlapi.c"
      }
    }
    else if(depunyfy) {
      if(Curl_is_ASCII_name(u->host) && !strncmp("xn--", u->host, 4)) {

        return CURLUE_LACKS_IDN;
# 1677 "urlapi.c"
      }
    }

    return CURLUE_OK;
  }
  else
    return ifmissing;
}

CURLUcode curl_url_set(CURLU *u, CURLUPart what,
                       const char *part, unsigned int flags)
{
  char **storep = 0;
  long port = 0;
  
# 1691 "urlapi.c" 3 4
 _Bool 
# 1691 "urlapi.c"
      urlencode = (flags & (1<<7))? 1 : 0;
  
# 1692 "urlapi.c" 3 4
 _Bool 
# 1692 "urlapi.c"
      plusencode = 
# 1692 "urlapi.c" 3 4
                   0
# 1692 "urlapi.c"
                        ;
  
# 1693 "urlapi.c" 3 4
 _Bool 
# 1693 "urlapi.c"
      urlskipslash = 
# 1693 "urlapi.c" 3 4
                     0
# 1693 "urlapi.c"
                          ;
  
# 1694 "urlapi.c" 3 4
 _Bool 
# 1694 "urlapi.c"
      leadingslash = 
# 1694 "urlapi.c" 3 4
                     0
# 1694 "urlapi.c"
                          ;
  
# 1695 "urlapi.c" 3 4
 _Bool 
# 1695 "urlapi.c"
      appendquery = 
# 1695 "urlapi.c" 3 4
                    0
# 1695 "urlapi.c"
                         ;
  
# 1696 "urlapi.c" 3 4
 _Bool 
# 1696 "urlapi.c"
      equalsencode = 
# 1696 "urlapi.c" 3 4
                     0
# 1696 "urlapi.c"
                          ;
  size_t nalloc;

  if(!u)
    return CURLUE_BAD_HANDLE;
  if(!part) {

    switch(what) {
    case CURLUPART_URL:
      break;
    case CURLUPART_SCHEME:
      storep = &u->scheme;
      break;
    case CURLUPART_USER:
      storep = &u->user;
      break;
    case CURLUPART_PASSWORD:
      storep = &u->password;
      break;
    case CURLUPART_OPTIONS:
      storep = &u->options;
      break;
    case CURLUPART_HOST:
      storep = &u->host;
      break;
    case CURLUPART_ZONEID:
      storep = &u->zoneid;
      break;
    case CURLUPART_PORT:
      u->portnum = 0;
      storep = &u->port;
      break;
    case CURLUPART_PATH:
      storep = &u->path;
      break;
    case CURLUPART_QUERY:
      storep = &u->query;
      break;
    case CURLUPART_FRAGMENT:
      storep = &u->fragment;
      break;
    default:
      return CURLUE_UNKNOWN_PART;
    }
    if(storep && *storep) {
      do { Curl_cfree((*storep)); (*storep) = 0;} while(0);
    }
    else if(!storep) {
      free_urlhandle(u);
      memset(u, 0, sizeof(struct Curl_URL));
    }
    return CURLUE_OK;
  }

  nalloc = strlen(part);
  if(nalloc > 8000000)

    return CURLUE_MALFORMED_INPUT;

  switch(what) {
  case CURLUPART_SCHEME: {
    size_t plen = strlen(part);
    const char *s = part;
    if((plen > 40) || (plen < 1))

      return CURLUE_BAD_SCHEME;

    if(!(flags & (1<<3)) && !Curl_get_scheme_handler(part))
      return CURLUE_UNSUPPORTED_SCHEME;
    storep = &u->scheme;
    urlencode = 
# 1766 "urlapi.c" 3 4
               0
# 1766 "urlapi.c"
                    ;
    if(((((*s) >= 'a') && ((*s) <= 'z')) || (((*s) >= 'A') && ((*s) <= 'Z')))) {

      while(--plen) {
        if(((((*s) >= '0') && ((*s) <= '9')) || (((*s) >= 'a') && ((*s) <= 'z')) || (((*s) >= 'A') && ((*s) <= 'Z'))) || (*s == '+') || (*s == '-') || (*s == '.'))
          s++;
        else
          return CURLUE_BAD_SCHEME;
      }
    }
    else
      return CURLUE_BAD_SCHEME;
    break;
  }
  case CURLUPART_USER:
    storep = &u->user;
    break;
  case CURLUPART_PASSWORD:
    storep = &u->password;
    break;
  case CURLUPART_OPTIONS:
    storep = &u->options;
    break;
  case CURLUPART_HOST:
    storep = &u->host;
    do { Curl_cfree((u->zoneid)); (u->zoneid) = 0;} while(0);
    break;
  case CURLUPART_ZONEID:
    storep = &u->zoneid;
    break;
  case CURLUPART_PORT:
  {
    char *endp;
    urlencode = 
# 1799 "urlapi.c" 3 4
               0
# 1799 "urlapi.c"
                    ;
    port = strtol(part, &endp, 10);
    if((port <= 0) || (port > 0xffff))
      return CURLUE_BAD_PORT_NUMBER;
    if(*endp)

      return CURLUE_BAD_PORT_NUMBER;
    storep = &u->port;
  }
  break;
  case CURLUPART_PATH:
    urlskipslash = 
# 1810 "urlapi.c" 3 4
                  1
# 1810 "urlapi.c"
                      ;
    leadingslash = 
# 1811 "urlapi.c" 3 4
                  1
# 1811 "urlapi.c"
                      ;
    storep = &u->path;
    break;
  case CURLUPART_QUERY:
    plusencode = urlencode;
    appendquery = (flags & (1<<8))?1:0;
    equalsencode = appendquery;
    storep = &u->query;
    break;
  case CURLUPART_FRAGMENT:
    storep = &u->fragment;
    break;
  case CURLUPART_URL: {






    CURLcode result;
    CURLUcode uc;
    char *oldurl;
    char *redired_url;

    if(!nalloc)

      return CURLUE_MALFORMED_INPUT;




    if(Curl_is_absolute_url(part, 0, 0,
                            flags & ((1<<9)|
                                     (1<<2)))
       || curl_url_get(u, CURLUPART_URL, &oldurl, flags)) {
      return parseurl_and_replace(part, u, flags);
    }



    result = concat_url(oldurl, part, &redired_url);
    Curl_cfree(oldurl);
    if(result)
      return ((result) == CURLE_TOO_LARGE ? CURLUE_TOO_LARGE : CURLUE_OUT_OF_MEMORY);

    uc = parseurl_and_replace(redired_url, u, flags);
    Curl_cfree(redired_url);
    return uc;
  }
  default:
    return CURLUE_UNKNOWN_PART;
  }
  do { } while(0);
  {
    const char *newp;
    struct dynbuf enc;
    curlx_dyn_init(&enc,nalloc * 3 + 1 + leadingslash);

    if(leadingslash && (part[0] != '/')) {
      CURLcode result = curlx_dyn_addn(&enc,"/",1);
      if(result)
        return ((result) == CURLE_TOO_LARGE ? CURLUE_TOO_LARGE : CURLUE_OUT_OF_MEMORY);
    }
    if(urlencode) {
      const unsigned char *i;

      for(i = (const unsigned char *)part; *i; i++) {
        CURLcode result;
        if((*i == ' ') && plusencode) {
          result = curlx_dyn_addn(&enc,"+",1);
          if(result)
            return CURLUE_OUT_OF_MEMORY;
        }
        else if((((((*i) >= '0') && ((*i) <= '9')) || (((*i) >= 'a') && ((*i) <= 'z')) || (((*i) >= 'A') && ((*i) <= 'Z'))) || (((*i) == '-') || ((*i) == '.') || ((*i) == '_') || ((*i) == '~'))) ||
                ((*i == '/') && urlskipslash) ||
                ((*i == '=') && equalsencode)) {
          if((*i == '=') && equalsencode)

            equalsencode = 
# 1889 "urlapi.c" 3 4
                          0
# 1889 "urlapi.c"
                               ;
          result = curlx_dyn_addn(&enc,i,1);
          if(result)
            return ((result) == CURLE_TOO_LARGE ? CURLUE_TOO_LARGE : CURLUE_OUT_OF_MEMORY);
        }
        else {
          char out[3]={'%'};
          out[1] = hexdigits[*i>>4];
          out[2] = hexdigits[*i & 0xf];
          result = curlx_dyn_addn(&enc,out,3);
          if(result)
            return ((result) == CURLE_TOO_LARGE ? CURLUE_TOO_LARGE : CURLUE_OUT_OF_MEMORY);
        }
      }
    }
    else {
      char *p;
      CURLcode result = curlx_dyn_add(&enc,part);
      if(result)
        return ((result) == CURLE_TOO_LARGE ? CURLUE_TOO_LARGE : CURLUE_OUT_OF_MEMORY);
      p = curlx_dyn_ptr(&enc);
      while(*p) {

        if((*p == '%') && ((((p[1]) >= '0') && ((p[1]) <= '9')) || (((p[1]) >= 'a') && ((p[1]) <= 'f')) || (((p[1]) >= 'A') && ((p[1]) <= 'F'))) && ((((p[2]) >= '0') && ((p[2]) <= '9')) || (((p[2]) >= 'a') && ((p[2]) <= 'f')) || (((p[2]) >= 'A') && ((p[2]) <= 'F'))) &&
           ((((p[1]) >= 'A') && ((p[1]) <= 'Z')) || (((p[2]) >= 'A') && ((p[2]) <= 'Z')))) {
          p[1] = Curl_raw_tolower(p[1]);
          p[2] = Curl_raw_tolower(p[2]);
          p += 3;
        }
        else
          p++;
      }
    }
    newp = curlx_dyn_ptr(&enc);

    if(appendquery && newp) {



      size_t querylen = u->query ? strlen(u->query) : 0;
      
# 1929 "urlapi.c" 3 4
     _Bool 
# 1929 "urlapi.c"
          addamperand = querylen && (u->query[querylen -1] != '&');
      if(querylen) {
        struct dynbuf qbuf;
        curlx_dyn_init(&qbuf,8000000);

        if(curlx_dyn_addn(&qbuf,u->query,querylen))
          goto nomem;

        if(addamperand) {
          if(curlx_dyn_addn(&qbuf,"&",1))
            goto nomem;
        }
        if(curlx_dyn_add(&qbuf,newp))
          goto nomem;
        curlx_dyn_free(&enc);
        Curl_cfree(*storep);
        *storep = curlx_dyn_ptr(&qbuf);
        return CURLUE_OK;
nomem:
        curlx_dyn_free(&enc);
        return CURLUE_OUT_OF_MEMORY;
      }
    }

    else if(what == CURLUPART_HOST) {
      size_t n = curlx_dyn_len(&enc);
      if(!n && (flags & (1<<10))) {

      }
      else {
        if(!n || hostname_check(u, (char *)newp, n)) {
          curlx_dyn_free(&enc);
          return CURLUE_BAD_HOSTNAME;
        }
      }
    }

    Curl_cfree(*storep);
    *storep = (char *)newp;
  }


  if(port)
    u->portnum = port;
  return CURLUE_OK;
}
