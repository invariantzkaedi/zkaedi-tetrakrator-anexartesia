#pragma GCC diagnostic ignored "-Wsign-conversion"
typedef signed char int8_t;
typedef unsigned char uint8_t;
typedef short int16_t;
typedef unsigned short uint16_t;
typedef int int32_t;
typedef unsigned int uint32_t;
typedef long long int64_t;
typedef unsigned long long uint64_t;
typedef long off_t;
typedef unsigned long size_t;





struct sockaddr { unsigned short sa_family; char sa_data[14]; };
struct msghdr { void* msg_name; int msg_namelen; void* msg_iov; int msg_iovlen; void* msg_control; int msg_controllen; int msg_flags; };
struct sockaddr_in { short sin_family; unsigned short sin_port; struct in_addr { unsigned long s_addr; } sin_addr; char sin_zero[8]; };



int socket(int, int, int);
int bind(int, const struct sockaddr*, int);
int recvfrom(int, void*, int, int, struct sockaddr*, int*);
int sendto(int, const void*, int, int, const struct sockaddr*, int);
int getsockname(int, struct sockaddr*, int*);
  typedef socklen_t curl_socklen_t;





  typedef long curl_off_t;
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
  typedef unsigned long curl_uint64_t;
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
typedef unsigned long size_t;

void* malloc(size_t);
void free(void*);
void* calloc(size_t, size_t);
void* realloc(void*, size_t);
int atoi(const char*);
void exit(int);

int rand(void);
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
typedef void* va_list;
typedef long time_t;
struct tm { int tm_sec; int tm_min; int tm_hour; int tm_mday; int tm_mon; int tm_year; int tm_wday; int tm_yday; int tm_isdst; };
time_t time(time_t*);
struct tm* localtime(const time_t*);
extern int errno;


typedef signed char int8_t;
typedef unsigned char uint8_t;
typedef short int16_t;
typedef unsigned short uint16_t;
typedef int int32_t;
typedef unsigned int uint32_t;
typedef long long int64_t;
typedef unsigned long long uint64_t;
typedef long off_t;
typedef unsigned long size_t;
struct stat { int st_mode; int st_size; };
int stat(const char*, struct stat*);
int fstat(int, struct stat*);



struct timeval { long tv_sec; long tv_usec; };
struct timezone { int tz_minuteswest; int tz_dsttime; };
int gettimeofday(struct timeval*, struct timezone*);
struct itimerval { struct timeval it_interval; struct timeval it_value; };
int setitimer(int, const struct itimerval*, struct itimerval*);



typedef unsigned long size_t;
typedef int ssize_t;
int close(int);
ssize_t read(int, void*, size_t);
ssize_t write(int, const void*, size_t);
int access(const char*, int);
struct sockaddr { unsigned short sa_family; char sa_data[14]; };
struct msghdr { void* msg_name; int msg_namelen; void* msg_iov; int msg_iovlen; void* msg_control; int msg_controllen; int msg_flags; };
struct sockaddr_in { short sin_family; unsigned short sin_port; struct in_addr { unsigned long s_addr; } sin_addr; char sin_zero[8]; };



int socket(int, int, int);
int bind(int, const struct sockaddr*, int);
int recvfrom(int, void*, int, int, struct sockaddr*, int*);
int sendto(int, const void*, int, int, const struct sockaddr*, int);
int getsockname(int, struct sockaddr*, int*);


typedef unsigned int bit;
typedef enum {
  CURL_OFFT_OK,
  CURL_OFFT_FLOW,
  CURL_OFFT_INVAL
} CURLofft;

CURLofft curlx_strtoofft(const char *str, char **endp, int base,
                         curl_off_t *num);


struct sockaddr { unsigned short sa_family; char sa_data[14]; };
struct msghdr { void* msg_name; int msg_namelen; void* msg_iov; int msg_iovlen; void* msg_control; int msg_controllen; int msg_flags; };
struct sockaddr_in { short sin_family; unsigned short sin_port; struct in_addr { unsigned long s_addr; } sin_addr; char sin_zero[8]; };



int socket(int, int, int);
int bind(int, const struct sockaddr*, int);
int recvfrom(int, void*, int, int, struct sockaddr*, int*);
int sendto(int, const void*, int, int, const struct sockaddr*, int);
int getsockname(int, struct sockaddr*, int*);
unsigned short htons(unsigned short);
unsigned long htonl(unsigned long);
unsigned long ntohl(unsigned long);
unsigned short ntohs(unsigned short);


struct hostent { char *h_name; char **h_aliases; int h_addrtype; int h_length; char **h_addr_list; };

struct hostent* gethostbyname(const char*);


struct sockaddr { unsigned short sa_family; char sa_data[14]; };
struct msghdr { void* msg_name; int msg_namelen; void* msg_iov; int msg_iovlen; void* msg_control; int msg_controllen; int msg_flags; };
struct sockaddr_in { short sin_family; unsigned short sin_port; struct in_addr { unsigned long s_addr; } sin_addr; char sin_zero[8]; };



int socket(int, int, int);
int bind(int, const struct sockaddr*, int);
int recvfrom(int, void*, int, int, struct sockaddr*, int*);
int sendto(int, const void*, int, int, const struct sockaddr*, int);
int getsockname(int, struct sockaddr*, int*);
unsigned short htons(unsigned short);
unsigned long htonl(unsigned long);
unsigned long ntohl(unsigned long);
unsigned short ntohs(unsigned short);





typedef signed char int8_t;
typedef unsigned char uint8_t;
typedef short int16_t;
typedef unsigned short uint16_t;
typedef int int32_t;
typedef unsigned int uint32_t;
typedef long long int64_t;
typedef unsigned long long uint64_t;
typedef long off_t;
typedef unsigned long size_t;
struct sockaddr { unsigned short sa_family; char sa_data[14]; };
struct msghdr { void* msg_name; int msg_namelen; void* msg_iov; int msg_iovlen; void* msg_control; int msg_controllen; int msg_flags; };
struct sockaddr_in { short sin_family; unsigned short sin_port; struct in_addr { unsigned long s_addr; } sin_addr; char sin_zero[8]; };



int socket(int, int, int);
int bind(int, const struct sockaddr*, int);
int recvfrom(int, void*, int, int, struct sockaddr*, int*);
int sendto(int, const void*, int, int, const struct sockaddr*, int);
int getsockname(int, struct sockaddr*, int*);






struct if_nameindex
  {
    unsigned int if_index;
    char *if_name;
  };




enum
  {
    IFF_UP = 0x1,

    IFF_BROADCAST = 0x2,

    IFF_DEBUG = 0x4,

    IFF_LOOPBACK = 0x8,

    IFF_POINTOPOINT = 0x10,

    IFF_NOTRAILERS = 0x20,

    IFF_RUNNING = 0x40,

    IFF_NOARP = 0x80,

    IFF_PROMISC = 0x100,



    IFF_ALLMULTI = 0x200,


    IFF_MASTER = 0x400,

    IFF_SLAVE = 0x800,


    IFF_MULTICAST = 0x1000,


    IFF_PORTSEL = 0x2000,

    IFF_AUTOMEDIA = 0x4000,

    IFF_DYNAMIC = 0x8000

  };






struct ifaddr
  {
    struct sockaddr ifa_addr;
    union
      {
 struct sockaddr ifu_broadaddr;
 struct sockaddr ifu_dstaddr;
      } ifa_ifu;
    struct iface *ifa_ifp;
    struct ifaddr *ifa_next;
  };
struct ifmap
  {
    unsigned long int mem_start;
    unsigned long int mem_end;
    unsigned short int base_addr;
    unsigned char irq;
    unsigned char dma;
    unsigned char port;

  };





struct ifreq
  {


    union
      {
 char ifrn_name[16];
      } ifr_ifrn;

    union
      {
 struct sockaddr ifru_addr;
 struct sockaddr ifru_dstaddr;
 struct sockaddr ifru_broadaddr;
 struct sockaddr ifru_netmask;
 struct sockaddr ifru_hwaddr;
 short int ifru_flags;
 int ifru_ivalue;
 int ifru_mtu;
 struct ifmap ifru_map;
 char ifru_slave[16];
 char ifru_newname[16];
 __caddr_t ifru_data;
      } ifr_ifru;
  };
struct ifconf
  {
    int ifc_len;
    union
      {
 __caddr_t ifcu_buf;
 struct ifreq *ifcu_req;
      } ifc_ifcu;
  };








extern unsigned int if_nametoindex (const char *__ifname) ;
extern char *if_indextoname (unsigned int __ifindex,
        char __ifname[16])
    ;


extern struct if_nameindex *if_nameindex (void) ;


extern void if_freenameindex (struct if_nameindex *__ptr) ;





int ioctl(int, int, ...);

typedef void (*sighandler_t)(int);





sighandler_t signal(int, sighandler_t);
struct sigaction { sighandler_t sa_handler; unsigned long sa_flags; unsigned long sa_mask; };
int sigaction(int, const struct sigaction*, struct sigaction*);








typedef unsigned char __u_char;
typedef unsigned short int __u_short;
typedef unsigned int __u_int;
typedef unsigned long int __u_long;


typedef signed char __int8_t;
typedef unsigned char __uint8_t;
typedef signed short int __int16_t;
typedef unsigned short int __uint16_t;
typedef signed int __int32_t;
typedef unsigned int __uint32_t;

typedef signed long int __int64_t;
typedef unsigned long int __uint64_t;






typedef __int8_t __int_least8_t;
typedef __uint8_t __uint_least8_t;
typedef __int16_t __int_least16_t;
typedef __uint16_t __uint_least16_t;
typedef __int32_t __int_least32_t;
typedef __uint32_t __uint_least32_t;
typedef __int64_t __int_least64_t;
typedef __uint64_t __uint_least64_t;



typedef long int __quad_t;
typedef unsigned long int __u_quad_t;







typedef long int __intmax_t;
typedef unsigned long int __uintmax_t;


typedef unsigned long int __dev_t;
typedef unsigned int __uid_t;
typedef unsigned int __gid_t;
typedef unsigned long int __ino_t;
typedef unsigned long int __ino64_t;
typedef unsigned int __mode_t;
typedef unsigned long int __nlink_t;
typedef long int __off_t;
typedef long int __off64_t;
typedef int __pid_t;
typedef struct { int __val[2]; } __fsid_t;
typedef long int __clock_t;
typedef unsigned long int __rlim_t;
typedef unsigned long int __rlim64_t;
typedef unsigned int __id_t;
typedef long int __time_t;
typedef unsigned int __useconds_t;
typedef long int __suseconds_t;
typedef long int __suseconds64_t;

typedef int __daddr_t;
typedef int __key_t;


typedef int __clockid_t;


typedef void * __timer_t;


typedef long int __blksize_t;




typedef long int __blkcnt_t;
typedef long int __blkcnt64_t;


typedef unsigned long int __fsblkcnt_t;
typedef unsigned long int __fsblkcnt64_t;


typedef unsigned long int __fsfilcnt_t;
typedef unsigned long int __fsfilcnt64_t;


typedef long int __fsword_t;

typedef long int __ssize_t;


typedef long int __syscall_slong_t;

typedef unsigned long int __syscall_ulong_t;



typedef __off64_t __loff_t;
typedef char *__caddr_t;


typedef long int __intptr_t;


typedef unsigned int __socklen_t;




typedef int __sig_atomic_t;











typedef struct
{
  unsigned long int __val[(1024 / (8 * sizeof (unsigned long int)))];
} __sigset_t;


typedef __sigset_t sigset_t;


typedef __time_t time_t;







struct timeval
{




  __time_t tv_sec;
  __suseconds_t tv_usec;

};










struct timespec
{



  __time_t tv_sec;




  __syscall_slong_t tv_nsec;
};



typedef __suseconds_t suseconds_t;





typedef long int __fd_mask;
typedef struct
  {






    __fd_mask __fds_bits[1024 / (8 * (int) sizeof (__fd_mask))];


  } fd_set;






typedef __fd_mask fd_mask;

extern int select (int __nfds, fd_set * __readfds,
     fd_set * __writefds,
     fd_set * __exceptfds,
     struct timeval * __timeout);
extern int pselect (int __nfds, fd_set * __readfds,
      fd_set * __writefds,
      fd_set * __exceptfds,
      const struct timespec * __timeout,
      const __sigset_t * __sigmask);


struct curl_trc_featt;
typedef unsigned int curl_prot_t;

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







typedef signed char int8_t;
typedef unsigned char uint8_t;
typedef short int16_t;
typedef unsigned short uint16_t;
typedef int int32_t;
typedef unsigned int uint32_t;
typedef long long int64_t;
typedef unsigned long long uint64_t;
typedef long off_t;
typedef unsigned long size_t;
typedef long time_t;
struct tm { int tm_sec; int tm_min; int tm_hour; int tm_mday; int tm_mon; int tm_year; int tm_wday; int tm_yday; int tm_isdst; };
time_t time(time_t*);
struct tm* localtime(const time_t*);
struct sockaddr { unsigned short sa_family; char sa_data[14]; };
struct msghdr { void* msg_name; int msg_namelen; void* msg_iov; int msg_iovlen; void* msg_control; int msg_controllen; int msg_flags; };
struct sockaddr_in { short sin_family; unsigned short sin_port; struct in_addr { unsigned long s_addr; } sin_addr; char sin_zero[8]; };



int socket(int, int, int);
int bind(int, const struct sockaddr*, int);
int recvfrom(int, void*, int, int, struct sockaddr*, int*);
int sendto(int, const void*, int, int, const struct sockaddr*, int);
int getsockname(int, struct sockaddr*, int*);



struct timeval { long tv_sec; long tv_usec; };
struct timezone { int tz_minuteswest; int tz_dsttime; };
int gettimeofday(struct timeval*, struct timezone*);
struct itimerval { struct timeval it_interval; struct timeval it_value; };
int setitimer(int, const struct itimerval*, struct itimerval*);
typedef void CURL;
typedef void CURLSH;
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
  char *showfilename;


  void *userp;

  curl_off_t contentlen;


};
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
typedef long (*curl_chunk_bgn_callback)(const void *transfer_info,
                                        void *ptr,
                                        int remains);
typedef long (*curl_chunk_end_callback)(void *ptr);
typedef int (*curl_fnmatch_callback)(void *ptr,
                                     const char *pattern,
                                     const char *string);






typedef int (*curl_seek_callback)(void *instream,
                                  curl_off_t offset,
                                  int origin);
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
  CURLOPT_INFILESIZE = 0 + 14,


  CURLOPT_POSTFIELDS = 10000 + 15,


  CURLOPT_REFERER = 10000 + 16,



  CURLOPT_FTPPORT = 10000 + 17,


  CURLOPT_USERAGENT = 10000 + 18,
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
 curl_mime *curl_mime_init(CURL *easy);
 void curl_mime_free(curl_mime *mime);
 curl_mimepart *curl_mime_addpart(curl_mime *mime);
 CURLcode curl_mime_name(curl_mimepart *part, const char *name);
 CURLcode curl_mime_filename(curl_mimepart *part,
                                        const char *filename);
 CURLcode curl_mime_type(curl_mimepart *part, const char *mimetype);
 CURLcode curl_mime_encoder(curl_mimepart *part,
                                       const char *encoding);
 CURLcode curl_mime_data(curl_mimepart *part,
                                    const char *data, size_t datasize);
 CURLcode curl_mime_filedata(curl_mimepart *part,
                                        const char *filename);
 CURLcode curl_mime_data_cb(curl_mimepart *part,
                                       curl_off_t datasize,
                                       curl_read_callback readfunc,
                                       curl_seek_callback seekfunc,
                                       curl_free_callback freefunc,
                                       void *arg);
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
 CURLFORMcode
curl_formadd(struct curl_httppost **httppost,
             struct curl_httppost **last_post,
             ...);
typedef size_t (*curl_formget_callback)(void *arg, const char *buf,
                                        size_t len);
 int
curl_formget(struct curl_httppost *form, void *arg,
             curl_formget_callback append);







 void
curl_formfree(struct curl_httppost *form);
 char *curl_getenv(const char *variable);
 char *curl_version(void);
 char *curl_easy_escape(CURL *handle,
                                   const char *string,
                                   int length);


 char *curl_escape(const char *string,
                              int length);
 char *curl_easy_unescape(CURL *handle,
                                     const char *string,
                                     int length,
                                     int *outlength);


 char *curl_unescape(const char *string,
                                int length);
 void curl_free(void *p);
 CURLcode curl_global_init(long flags);
 CURLcode curl_global_init_mem(long flags,
                                          curl_malloc_callback m,
                                          curl_free_callback f,
                                          curl_realloc_callback r,
                                          curl_strdup_callback s,
                                          curl_calloc_callback c);
 void curl_global_cleanup(void);
 CURLcode curl_global_trace(const char *config);


struct curl_slist {
  char *data;
  struct curl_slist *next;
};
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
 struct curl_slist *curl_slist_append(struct curl_slist *list,
                                                 const char *data);
 void curl_slist_free_all(struct curl_slist *list);
 time_t curl_getdate(const char *p, const time_t *unused);



struct curl_certinfo {
  int num_of_certs;
  struct curl_slist **certinfo;



};




struct curl_tlssessioninfo {
  curl_sslbackend backend;
  void *internals;
};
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
 curl_version_info_data *curl_version_info(CURLversion);
 const char *curl_easy_strerror(CURLcode);
 const char *curl_share_strerror(CURLSHcode);
 CURLcode curl_easy_pause(CURL *handle, int bitmask);
struct curl_blob {
  void *data;
  size_t len;
  unsigned int flags;

};

 CURL *curl_easy_init(void);
 CURLcode curl_easy_setopt(CURL *curl, CURLoption option, ...);
 CURLcode curl_easy_perform(CURL *curl);
 void curl_easy_cleanup(CURL *curl);
 CURLcode curl_easy_getinfo(CURL *curl, CURLINFO info, ...);
 CURL *curl_easy_duphandle(CURL *curl);
 void curl_easy_reset(CURL *curl);
 CURLcode curl_easy_recv(CURL *curl, void *buffer, size_t buflen,
                                    size_t *n);
 CURLcode curl_easy_send(CURL *curl, const void *buffer,
                                    size_t buflen, size_t *n);
 CURLcode curl_easy_upkeep(CURL *curl);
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
struct curl_waitfd {
  curl_socket_t fd;
  short events;
  short revents;
};
 CURLM *curl_multi_init(void);
 CURLMcode curl_multi_add_handle(CURLM *multi_handle,
                                            CURL *curl_handle);
 CURLMcode curl_multi_remove_handle(CURLM *multi_handle,
                                               CURL *curl_handle);
 CURLMcode curl_multi_fdset(CURLM *multi_handle,
                                       fd_set *read_fd_set,
                                       fd_set *write_fd_set,
                                       fd_set *exc_fd_set,
                                       int *max_fd);
 CURLMcode curl_multi_wait(CURLM *multi_handle,
                                      struct curl_waitfd extra_fds[],
                                      unsigned int extra_nfds,
                                      int timeout_ms,
                                      int *ret);
 CURLMcode curl_multi_poll(CURLM *multi_handle,
                                      struct curl_waitfd extra_fds[],
                                      unsigned int extra_nfds,
                                      int timeout_ms,
                                      int *ret);
 CURLMcode curl_multi_wakeup(CURLM *multi_handle);
 CURLMcode curl_multi_perform(CURLM *multi_handle,
                                         int *running_handles);
 CURLMcode curl_multi_cleanup(CURLM *multi_handle);
 CURLMsg *curl_multi_info_read(CURLM *multi_handle,
                                          int *msgs_in_queue);
 const char *curl_multi_strerror(CURLMcode);
typedef int (*curl_socket_callback)(CURL *easy,
                                    curl_socket_t s,
                                    int what,
                                    void *userp,

                                    void *socketp);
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
 CURLMcode curl_multi_setopt(CURLM *multi_handle,
                                        CURLMoption option, ...);
 CURLMcode curl_multi_assign(CURLM *multi_handle,
                                        curl_socket_t sockfd, void *sockp);
 CURL **curl_multi_get_handles(CURLM *multi_handle);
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
typedef struct Curl_URL CURLU;





 CURLU *curl_url(void);






 void curl_url_cleanup(CURLU *handle);





 CURLU *curl_url_dup(const CURLU *in);






 CURLUcode curl_url_get(const CURLU *handle, CURLUPart what,
                                   char **part, unsigned int flags);






 CURLUcode curl_url_set(CURLU *handle, CURLUPart what,
                                   const char *part, unsigned int flags);






 const char *curl_url_strerror(CURLUcode);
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
struct curl_header {
  char *name;
  char *value;
  size_t amount;
  size_t index;
  unsigned int origin;
  void *anchor;
};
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
struct curl_ws_frame {
  int age;
  int flags;
  curl_off_t offset;
  curl_off_t bytesleft;
  size_t len;
};
 CURLcode curl_ws_recv(CURL *curl, void *buffer, size_t buflen,
                                  size_t *recv,
                                  const struct curl_ws_frame **metap);
 CURLcode curl_ws_send(CURL *curl, const void *buffer,
                                  size_t buflen, size_t *sent,
                                  curl_off_t fragsize,
                                  unsigned int flags);




 const struct curl_ws_frame *curl_ws_meta(CURL *curl);
typedef void* va_list;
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
typedef size_t (*_curl_read_callback1)(char *, size_t, size_t, void *);
typedef size_t (*_curl_read_callback2)(char *, size_t, size_t, const void *);
typedef size_t (*_curl_read_callback3)(char *, size_t, size_t, FILE *);
typedef size_t (*_curl_read_callback4)(void *, size_t, size_t, void *);
typedef size_t (*_curl_read_callback5)(void *, size_t, size_t, const void *);
typedef size_t (*_curl_read_callback6)(void *, size_t, size_t, FILE *);
typedef size_t (*_curl_write_callback1)(const char *, size_t, size_t, void *);
typedef size_t (*_curl_write_callback2)(const char *, size_t, size_t,
                                       const void *);
typedef size_t (*_curl_write_callback3)(const char *, size_t, size_t, FILE *);
typedef size_t (*_curl_write_callback4)(const void *, size_t, size_t, void *);
typedef size_t (*_curl_write_callback5)(const void *, size_t, size_t,
                                       const void *);
typedef size_t (*_curl_write_callback6)(const void *, size_t, size_t, FILE *);
typedef curlioerr (*_curl_ioctl_callback1)(CURL *, int, void *);
typedef curlioerr (*_curl_ioctl_callback2)(CURL *, int, const void *);
typedef curlioerr (*_curl_ioctl_callback3)(CURL *, curliocmd, void *);
typedef curlioerr (*_curl_ioctl_callback4)(CURL *, curliocmd, const void *);







typedef int (*_curl_sockopt_callback1)(void *, curl_socket_t, curlsocktype);
typedef int (*_curl_sockopt_callback2)(const void *, curl_socket_t,
                                      curlsocktype);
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
typedef CURLcode (*_curl_ssl_ctx_callback1)(CURL *, void *, void *);
typedef CURLcode (*_curl_ssl_ctx_callback2)(CURL *, void *, const void *);
typedef CURLcode (*_curl_ssl_ctx_callback3)(CURL *, const void *, void *);
typedef CURLcode (*_curl_ssl_ctx_callback4)(CURL *, const void *,
                                            const void *);
typedef _curl_ssl_ctx_callback1 _curl_ssl_ctx_callback5;
typedef _curl_ssl_ctx_callback1 _curl_ssl_ctx_callback6;
typedef _curl_ssl_ctx_callback1 _curl_ssl_ctx_callback7;
typedef _curl_ssl_ctx_callback1 _curl_ssl_ctx_callback8;
typedef CURLcode (*_curl_conv_callback1)(char *, size_t length);
typedef CURLcode (*_curl_conv_callback2)(const char *, size_t length);
typedef CURLcode (*_curl_conv_callback3)(void *, size_t length);
typedef CURLcode (*_curl_conv_callback4)(const void *, size_t length);







typedef CURLcode (*_curl_seek_callback1)(void *, curl_off_t, int);
typedef CURLcode (*_curl_seek_callback2)(const void *, curl_off_t, int);

struct Cookie {
  struct Cookie *next;
  char *name;
  char *value;
  char *path;
  char *spath;
  char *domain;
  curl_off_t expires;
  
 _Bool 
      tailmatch;
  
 _Bool 
      secure;
  
 _Bool 
      livecookie;
  
 _Bool 
      httponly;
  int creationtime;
  unsigned char prefix;
};
struct CookieInfo {

  struct Cookie *cookies[63];
  curl_off_t next_expiration;
  int numcookies;
  int lastct;
  
 _Bool 
      running;
  
 _Bool 
      newsession;
};
struct Curl_easy;





struct Cookie *Curl_cookie_add(struct Curl_easy *data,
                               struct CookieInfo *c, 
                                                    _Bool 
                                                         header,
                               
                              _Bool 
                                   noexpiry, const char *lineptr,
                               const char *domain, const char *path,
                               
                              _Bool 
                                   secure);

struct Cookie *Curl_cookie_getlist(struct Curl_easy *data,
                                   struct CookieInfo *c, const char *host,
                                   const char *path, 
                                                    _Bool 
                                                         secure);
void Curl_cookie_freelist(struct Cookie *cookies);
void Curl_cookie_clearall(struct CookieInfo *cookies);
void Curl_cookie_clearsess(struct CookieInfo *cookies);


struct sockaddr { unsigned short sa_family; char sa_data[14]; };
struct msghdr { void* msg_name; int msg_namelen; void* msg_iov; int msg_iovlen; void* msg_control; int msg_controllen; int msg_flags; };
struct sockaddr_in { short sin_family; unsigned short sin_port; struct in_addr { unsigned long s_addr; } sin_addr; char sin_zero[8]; };



int socket(int, int, int);
int bind(int, const struct sockaddr*, int);
int recvfrom(int, void*, int, int, struct sockaddr*, int*);
int sendto(int, const void*, int, int, const struct sockaddr*, int);
int getsockname(int, struct sockaddr*, int*);
unsigned short htons(unsigned short);
unsigned long htonl(unsigned long);
unsigned long ntohl(unsigned long);
unsigned short ntohs(unsigned short);





typedef curl_off_t timediff_t;
struct timeval *curlx_mstotv(struct timeval *tv, timediff_t ms);




timediff_t curlx_tvtoms(struct timeval *tv);

struct curltime {
  time_t tv_sec;
  int tv_usec;
};

struct curltime Curl_now(void);







timediff_t Curl_timediff(struct curltime newer, struct curltime older);







timediff_t Curl_timediff_ceil(struct curltime newer, struct curltime older);







timediff_t Curl_timediff_us(struct curltime newer, struct curltime older);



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

struct connectdata;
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
                         
                        _Bool 
                             ignore_body);
void Curl_httpchunk_free(struct Curl_easy *data, struct Curl_chunker *ch);
void Curl_httpchunk_reset(struct Curl_easy *data, struct Curl_chunker *ch,
                          
                         _Bool 
                              ignore_body);
CURLcode Curl_httpchunk_read(struct Curl_easy *data, struct Curl_chunker *ch,
                             char *buf, size_t blen, size_t *pconsumed);





_Bool 
    Curl_httpchunk_is_done(struct Curl_easy *data, struct Curl_chunker *ch);

extern const struct Curl_cwtype Curl_httpchunk_unencoder;

extern const struct Curl_crtype Curl_httpchunk_encoder;




CURLcode Curl_httpchunk_add_reader(struct Curl_easy *data);



typedef unsigned long size_t;




typedef unsigned long size_t;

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
struct sockaddr { unsigned short sa_family; char sa_data[14]; };
struct msghdr { void* msg_name; int msg_namelen; void* msg_iov; int msg_iovlen; void* msg_control; int msg_controllen; int msg_flags; };
struct sockaddr_in { short sin_family; unsigned short sin_port; struct in_addr { unsigned long s_addr; } sin_addr; char sin_zero[8]; };



int socket(int, int, int);
int bind(int, const struct sockaddr*, int);
int recvfrom(int, void*, int, int, struct sockaddr*, int*);
int sendto(int, const void*, int, int, const struct sockaddr*, int);
int getsockname(int, struct sockaddr*, int*);
unsigned short htons(unsigned short);
unsigned long htonl(unsigned long);
unsigned long ntohl(unsigned long);
unsigned short ntohs(unsigned short);


struct hostent { char *h_name; char **h_aliases; int h_addrtype; int h_length; char **h_addr_list; };

struct hostent* gethostbyname(const char*);


struct sockaddr { unsigned short sa_family; char sa_data[14]; };
struct msghdr { void* msg_name; int msg_namelen; void* msg_iov; int msg_iovlen; void* msg_control; int msg_controllen; int msg_flags; };
struct sockaddr_in { short sin_family; unsigned short sin_port; struct in_addr { unsigned long s_addr; } sin_addr; char sin_zero[8]; };



int socket(int, int, int);
int bind(int, const struct sockaddr*, int);
int recvfrom(int, void*, int, int, struct sockaddr*, int*);
int sendto(int, const void*, int, int, const struct sockaddr*, int);
int getsockname(int, struct sockaddr*, int*);
unsigned short htons(unsigned short);
unsigned long htonl(unsigned long);
unsigned long ntohl(unsigned long);
unsigned short ntohs(unsigned short);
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

struct addrinfo;
struct hostent;
struct Curl_easy;
struct connectdata;
struct Curl_dns_entry;
int Curl_resolver_global_init(void);





void Curl_resolver_global_cleanup(void);
CURLcode Curl_resolver_init(struct Curl_easy *easy, void **resolver);
void Curl_resolver_cleanup(void *resolver);
CURLcode Curl_resolver_duphandle(struct Curl_easy *easy, void **to,
                                 void *from);
void Curl_resolver_cancel(struct Curl_easy *data);
void Curl_resolver_kill(struct Curl_easy *data);
int Curl_resolver_getsock(struct Curl_easy *data, curl_socket_t *sock);
CURLcode Curl_resolver_is_resolved(struct Curl_easy *data,
                                   struct Curl_dns_entry **dns);
CURLcode Curl_resolver_wait_resolv(struct Curl_easy *data,
                                   struct Curl_dns_entry **dnsentry);
struct Curl_addrinfo *Curl_resolver_getaddrinfo(struct Curl_easy *data,
                                                const char *hostname,
                                                int port,
                                                int *waitp);

typedef int jmp_buf[64];
int setjmp(jmp_buf);
void longjmp(jmp_buf, int);
struct addrinfo;
struct hostent;
struct Curl_easy;
struct connectdata;
struct Curl_hash *Curl_global_host_cache_init(void);

struct Curl_dns_entry {
  struct Curl_addrinfo *addr;

  time_t timestamp;

  long inuse;

  int hostport;

  char hostname[1];
};


_Bool 
    Curl_host_is_ipnum(const char *hostname);
enum resolve_t {
  CURLRESOLV_TIMEDOUT = -2,
  CURLRESOLV_ERROR = -1,
  CURLRESOLV_RESOLVED = 0,
  CURLRESOLV_PENDING = 1
};
enum resolve_t Curl_resolv(struct Curl_easy *data,
                           const char *hostname,
                           int port,
                           
                          _Bool 
                               allowDOH,
                           struct Curl_dns_entry **dnsentry);
enum resolve_t Curl_resolv_timeout(struct Curl_easy *data,
                                   const char *hostname, int port,
                                   struct Curl_dns_entry **dnsentry,
                                   timediff_t timeoutms);

_Bool 
    Curl_ipvalid(struct Curl_easy *data, struct connectdata *conn);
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
                                                   _Bool 
                                                        *protocol_connect);







CURLcode Curl_addrinfo_callback(struct Curl_easy *data,
                                int status,
                                struct Curl_addrinfo *ai);






void Curl_printable_address(const struct Curl_addrinfo *ip,
                            char *buf, size_t bufsize);
struct Curl_dns_entry *
Curl_fetch_addr(struct Curl_easy *data,
                const char *hostname,
                int port);






struct Curl_dns_entry *
Curl_cache_addr(struct Curl_easy *data, struct Curl_addrinfo *addr,
                const char *hostname, size_t hostlen, int port);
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





_Bool 
    Curl_dynhds_contains(struct dynhds *dynhds,
                          const char *name, size_t namelen);

_Bool 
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
struct bufc_pool {
  struct buf_chunk *spare;
  size_t chunk_size;
  size_t spare_count;
  size_t spare_max;
};

void Curl_bufcp_init(struct bufc_pool *pool,
                     size_t chunk_size, size_t spare_max);

void Curl_bufcp_free(struct bufc_pool *pool);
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
void Curl_bufq_init(struct bufq *q, size_t chunk_size, size_t max_chunks);





void Curl_bufq_init2(struct bufq *q, size_t chunk_size,
                     size_t max_chunks, int opts);

void Curl_bufq_initp(struct bufq *q, struct bufc_pool *pool,
                     size_t max_chunks, int opts);





void Curl_bufq_reset(struct bufq *q);




void Curl_bufq_free(struct bufq *q);




size_t Curl_bufq_len(const struct bufq *q);







size_t Curl_bufq_space(const struct bufq *q);





_Bool 
    Curl_bufq_is_empty(const struct bufq *q);





_Bool 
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

_Bool 
    Curl_bufq_peek(struct bufq *q,
                    const unsigned char **pbuf, size_t *plen);


_Bool 
    Curl_bufq_peek_at(struct bufq *q, size_t offset,
                       const unsigned char **pbuf, size_t *plen);






void Curl_bufq_skip(struct bufq *q, size_t amount);

typedef ssize_t Curl_bufq_writer(void *writer_ctx,
                                 const unsigned char *buf, size_t len,
                                 CURLcode *err);
ssize_t Curl_bufq_pass(struct bufq *q, Curl_bufq_writer *writer,
                       void *writer_ctx, CURLcode *err);

typedef ssize_t Curl_bufq_reader(void *reader_ctx,
                                 unsigned char *buf, size_t len,
                                 CURLcode *err);
ssize_t Curl_bufq_slurp(struct bufq *q, Curl_bufq_reader *reader,
                        void *reader_ctx, CURLcode *err);







ssize_t Curl_bufq_sipn(struct bufq *q, size_t max_len,
                       Curl_bufq_reader *reader, void *reader_ctx,
                       CURLcode *err);
ssize_t Curl_bufq_write_pass(struct bufq *q,
                             const unsigned char *buf, size_t len,
                             Curl_bufq_writer *writer, void *writer_ctx,
                             CURLcode *err);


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
CURLcode Curl_req_done(struct SingleRequest *req,
                       struct Curl_easy *data, 
                                              _Bool 
                                                   aborted);




void Curl_req_free(struct SingleRequest *req, struct Curl_easy *data);





void Curl_req_hard_reset(struct SingleRequest *req, struct Curl_easy *data);
CURLcode Curl_req_send(struct Curl_easy *data, struct dynbuf *buf);







_Bool 
    Curl_req_done_sending(struct Curl_easy *data);






CURLcode Curl_req_send_more(struct Curl_easy *data);





_Bool 
    Curl_req_want_send(struct Curl_easy *data);





CURLcode Curl_req_abort_sending(struct Curl_easy *data);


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
                                                         _Bool 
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
struct connectdata;

typedef enum {
  PPTRANSFER_BODY,
  PPTRANSFER_INFO,
  PPTRANSFER_NONE
} curl_pp_transfer;







struct pingpong {
  size_t nread_resp;
  
 _Bool 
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
  
 _Bool 
      (*endofresp)(struct Curl_easy *data, struct connectdata *conn,
                    char *ptr, size_t len, int *code);
};
CURLcode Curl_pp_statemach(struct Curl_easy *data, struct pingpong *pp,
                           
                          _Bool 
                               block, 
                                      _Bool 
                                           disconnecting);


void Curl_pp_init(struct pingpong *pp);



timediff_t Curl_pp_state_timeout(struct Curl_easy *data,
                                 struct pingpong *pp, 
                                                     _Bool 
                                                          disconnecting);
CURLcode Curl_pp_sendf(struct Curl_easy *data,
                       struct pingpong *pp,
                       const char *fmt, ...) ;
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

_Bool 
    Curl_pp_moredata(struct pingpong *pp);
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

struct Curl_easy;
struct connectdata;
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
void Curl_sasl_cleanup(struct connectdata *conn, unsigned short authused);


unsigned short Curl_sasl_decode_mech(const char *ptr,
                                     size_t maxlen, size_t *len);


CURLcode Curl_sasl_parse_url_auth_option(struct SASL *sasl,
                                         const char *value, size_t len);


void Curl_sasl_init(struct SASL *sasl, struct Curl_easy *data,
                    const struct SASLproto *params);



_Bool 
    Curl_sasl_can_authenticate(struct SASL *sasl, struct Curl_easy *data);


CURLcode Curl_sasl_start(struct SASL *sasl, struct Curl_easy *data,
                         
                        _Bool 
                             force_ir, saslprogress *progress);


CURLcode Curl_sasl_continue(struct SASL *sasl, struct Curl_easy *data,
                            int code, saslprogress *progress);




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
CURLcode Curl_pop3_write(struct Curl_easy *data, char *str, size_t nread);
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
struct FILEPROTO {
  char *path;
  char *freepath;

  int fd;
};


extern const struct Curl_handler Curl_handler_file;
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
};



struct ssh_conn {
  const char *authlist;


  const char *passphrase;
  char *rsa_pub;
  char *rsa;
  
 _Bool 
      authed;
  
 _Bool 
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
};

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
                              
                             _Bool 
                                  connect_only);



_Bool 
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
                                 
                                _Bool 
                                     is_connect,

                                 struct dynbuf *req



  );
CURLcode Curl_dynhds_add_custom(struct Curl_easy *data,
                                
                               _Bool 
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

_Bool 
    Curl_use_http_1_1plus(const struct Curl_easy *data,
                           const struct connectdata *conn);







CURLcode Curl_http_range(struct Curl_easy *data,
                         Curl_HttpReq httpreq);
CURLcode Curl_http_firstwrite(struct Curl_easy *data);


CURLcode Curl_http_setup_conn(struct Curl_easy *data,
                              struct connectdata *conn);
CURLcode Curl_http(struct Curl_easy *data, 
                                          _Bool 
                                               *done);
CURLcode Curl_http_done(struct Curl_easy *data, CURLcode, 
                                                         _Bool 
                                                              premature);
CURLcode Curl_http_connect(struct Curl_easy *data, 
                                                  _Bool 
                                                       *done);
int Curl_http_getsock_do(struct Curl_easy *data, struct connectdata *conn,
                         curl_socket_t *socks);
CURLcode Curl_http_write_resp(struct Curl_easy *data,
                              const char *buf, size_t blen,
                              
                             _Bool 
                                  is_eos);


CURLcode Curl_http_input_auth(struct Curl_easy *data, 
                                                     _Bool 
                                                          proxy,
                              const char *auth);
CURLcode Curl_http_auth_act(struct Curl_easy *data);

_Bool 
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
CURLcode
Curl_http_output_auth(struct Curl_easy *data,
                      struct connectdata *conn,
                      const char *request,
                      Curl_HttpReq httpreq,
                      const char *path,
                      
                     _Bool 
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
  struct HTTP http_wrapper;

  long CSeq_sent;
  long CSeq_recv;
};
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
struct connectdata;

struct conncache {
  struct Curl_hash hash;
  size_t num_conn;
  curl_off_t next_connection_id;
  curl_off_t next_easy_id;
  struct curltime last_cleanup;

  struct Curl_easy *closure_handle;
};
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


_Bool 
    Curl_conncache_return_conn(struct Curl_easy *data,
                                struct connectdata *conn);
CURLcode Curl_conncache_add_conn(struct Curl_easy *data) ;
void Curl_conncache_remove_conn(struct Curl_easy *data,
                                struct connectdata *conn,
                                
                               _Bool 
                                    lock);

_Bool 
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
  struct Curl_tree *timetree;


  char *xfer_buf;
  size_t xfer_buf_len;

  char *xfer_ulbuf;
  size_t xfer_ulbuf_len;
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
int curlx_nonblock(curl_socket_t sockfd,
                   int nonblock );
struct Curl_sockaddr_storage {
  union {
    struct sockaddr sa;
    struct sockaddr_in sa_in;




    struct sockaddr_storage sa_stor;



  } buffer;
};

struct Curl_addrinfo;
struct Curl_cfilter;
struct Curl_easy;
struct connectdata;
struct Curl_sockaddr_ex;
struct ip_quadruple;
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
CURLcode Curl_socket_open(struct Curl_easy *data,
                            const struct Curl_addrinfo *ai,
                            struct Curl_sockaddr_ex *addr,
                            int transport,
                            curl_socket_t *sockfd);

int Curl_socket_close(struct Curl_easy *data, struct connectdata *conn,
                      curl_socket_t sock);
void Curl_sock_assign_addr(struct Curl_sockaddr_ex *dest,
                           const struct Curl_addrinfo *ai,
                           int transport);
CURLcode Curl_cf_tcp_create(struct Curl_cfilter **pcf,
                            struct Curl_easy *data,
                            struct connectdata *conn,
                            const struct Curl_addrinfo *ai,
                            int transport);
CURLcode Curl_cf_udp_create(struct Curl_cfilter **pcf,
                            struct Curl_easy *data,
                            struct connectdata *conn,
                            const struct Curl_addrinfo *ai,
                            int transport);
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
CURLcode Curl_cf_socket_peek(struct Curl_cfilter *cf,
                             struct Curl_easy *data,
                             curl_socket_t *psock,
                             const struct Curl_sockaddr_ex **paddr,
                             struct ip_quadruple *pip);

extern struct Curl_cftype Curl_cft_tcp;
extern struct Curl_cftype Curl_cft_udp;
extern struct Curl_cftype Curl_cft_unix;
extern struct Curl_cftype Curl_cft_tcp_accept;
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
struct easy_pollset {
  curl_socket_t sockets[5];
  unsigned int num;
  unsigned char actions[5];
};

enum doh_slots {



  DOH_PROBE_SLOT_IPADDR_V4 = 0,
  DOH_PROBE_SLOT_IPADDR_V6 = 1,
  DOH_PROBE_SLOTS
};





struct Curl_handler {
  const char *scheme;



  CURLcode (*setup_connection)(struct Curl_easy *data,
                               struct connectdata *conn);


  CURLcode (*do_it)(struct Curl_easy *data, 
                                           _Bool 
                                                *done);
  CURLcode (*done)(struct Curl_easy *, CURLcode, 
                                                _Bool
                                                    );





  CURLcode (*do_more)(struct Curl_easy *, int *);







  CURLcode (*connect_it)(struct Curl_easy *data, 
                                                _Bool 
                                                     *done);


  CURLcode (*connecting)(struct Curl_easy *data, 
                                                _Bool 
                                                     *done);
  CURLcode (*doing)(struct Curl_easy *data, 
                                           _Bool 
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
                         
                        _Bool 
                             dead_connection);




  CURLcode (*write_resp)(struct Curl_easy *data, const char *buf, size_t blen,
                         
                        _Bool 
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
struct connectdata {
  struct Curl_llist_element bundle_node;

  curl_closesocket_callback fclosesocket;
  void *closesocket_client;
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
  struct Curl_llist easyq;
  union {

    struct ftp_conn ftpc;





    struct tftp_state_data *tftpc;


    struct imap_conn imapc;


    struct pop3_conn pop3c;


    struct smtp_conn smtpc;


    struct rtsp_conn rtspc;


    struct smb_conn smbc;
    struct mqtt_conn mqtt;




    unsigned int unused:1;
  } proto;

  struct connectbundle *bundle;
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
struct Curl_multi;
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
  struct Progress progress;
  struct UrlState state;


  struct WildcardData *wildcard;

  struct PureInfo info;
  struct curl_tlssessioninfo tsi;




};


struct Curl_cwriter;

void Curl_all_content_encodings(char *buf, size_t blen);

CURLcode Curl_build_unencoding_stack(struct Curl_easy *data,
                                     const char *enclist, int is_transfer);

struct Curl_cfilter;
struct Curl_easy;
struct Curl_dns_entry;
struct connectdata;




typedef void Curl_cft_destroy_this(struct Curl_cfilter *cf,
                                       struct Curl_easy *data);

typedef void Curl_cft_close(struct Curl_cfilter *cf,
                                struct Curl_easy *data);

typedef CURLcode Curl_cft_connect(struct Curl_cfilter *cf,
                                  struct Curl_easy *data,
                                  
                                 _Bool 
                                      blocking, 
                                                _Bool 
                                                     *done);
typedef void Curl_cft_get_host(struct Curl_cfilter *cf,
                                  struct Curl_easy *data,
                                  const char **phost,
                                  const char **pdisplay_host,
                                  int *pport);

struct easy_pollset;
typedef void Curl_cft_adjust_pollset(struct Curl_cfilter *cf,
                                          struct Curl_easy *data,
                                          struct easy_pollset *ps);

typedef 
       _Bool 
                Curl_cft_data_pending(struct Curl_cfilter *cf,
                                       const struct Curl_easy *data);

typedef ssize_t Curl_cft_send(struct Curl_cfilter *cf,
                               struct Curl_easy *data,
                               const void *buf,
                               size_t len,
                               CURLcode *err);

typedef ssize_t Curl_cft_recv(struct Curl_cfilter *cf,
                               struct Curl_easy *data,
                               char *buf,
                               size_t len,
                               CURLcode *err);

typedef 
       _Bool 
                Curl_cft_conn_is_alive(struct Curl_cfilter *cf,
                                        struct Curl_easy *data,
                                        
                                       _Bool 
                                            *input_pending);

typedef CURLcode Curl_cft_conn_keep_alive(struct Curl_cfilter *cf,
                                          struct Curl_easy *data);
typedef CURLcode Curl_cft_cntrl(struct Curl_cfilter *cf,
                                struct Curl_easy *data,
                                int event, int arg1, void *arg2);
typedef CURLcode Curl_cft_query(struct Curl_cfilter *cf,
                                struct Curl_easy *data,
                                int query, int *pres1, void *pres2);
struct Curl_cftype {
  const char *name;
  int flags;
  int log_level;
  Curl_cft_destroy_this *destroy;
  Curl_cft_connect *do_connect;
  Curl_cft_close *do_close;
  Curl_cft_get_host *get_host;
  Curl_cft_adjust_pollset *adjust_pollset;
  Curl_cft_data_pending *has_data_pending;
  Curl_cft_send *do_send;
  Curl_cft_recv *do_recv;
  Curl_cft_cntrl *cntrl;
  Curl_cft_conn_is_alive *is_alive;
  Curl_cft_conn_keep_alive *keep_alive;
  Curl_cft_query *query;
};


struct Curl_cfilter {
  const struct Curl_cftype *cft;
  struct Curl_cfilter *next;
  void *ctx;
  struct connectdata *conn;
  int sockindex;
  bit connected:1;
};


void Curl_cf_def_destroy_this(struct Curl_cfilter *cf,
                              struct Curl_easy *data);



void Curl_cf_def_get_host(struct Curl_cfilter *cf, struct Curl_easy *data,
                              const char **phost, const char **pdisplay_host,
                              int *pport);
void Curl_cf_def_adjust_pollset(struct Curl_cfilter *cf,
                                     struct Curl_easy *data,
                                     struct easy_pollset *ps);

_Bool 
        Curl_cf_def_data_pending(struct Curl_cfilter *cf,
                                  const struct Curl_easy *data);
ssize_t Curl_cf_def_send(struct Curl_cfilter *cf, struct Curl_easy *data,
                          const void *buf, size_t len, CURLcode *err);
ssize_t Curl_cf_def_recv(struct Curl_cfilter *cf, struct Curl_easy *data,
                          char *buf, size_t len, CURLcode *err);
CURLcode Curl_cf_def_cntrl(struct Curl_cfilter *cf,
                                struct Curl_easy *data,
                                int event, int arg1, void *arg2);

_Bool 
        Curl_cf_def_conn_is_alive(struct Curl_cfilter *cf,
                                   struct Curl_easy *data,
                                   
                                  _Bool 
                                       *input_pending);
CURLcode Curl_cf_def_conn_keep_alive(struct Curl_cfilter *cf,
                                     struct Curl_easy *data);
CURLcode Curl_cf_def_query(struct Curl_cfilter *cf,
                           struct Curl_easy *data,
                           int query, int *pres1, void *pres2);
CURLcode Curl_cf_create(struct Curl_cfilter **pcf,
                        const struct Curl_cftype *cft,
                        void *ctx);






void Curl_conn_cf_add(struct Curl_easy *data,
                      struct connectdata *conn,
                      int sockindex,
                      struct Curl_cfilter *cf);





void Curl_conn_cf_insert_after(struct Curl_cfilter *cf_at,
                               struct Curl_cfilter *cf_new);

_Bool 
    Curl_conn_cf_discard_sub(struct Curl_cfilter *cf,
                              struct Curl_cfilter *discard,
                              struct Curl_easy *data,
                              
                             _Bool 
                                  destroy_always);




void Curl_conn_cf_discard_chain(struct Curl_cfilter **pcf,
                                struct Curl_easy *data);




void Curl_conn_cf_discard_all(struct Curl_easy *data,
                              struct connectdata *conn,
                              int sockindex);


CURLcode Curl_conn_cf_connect(struct Curl_cfilter *cf,
                              struct Curl_easy *data,
                              
                             _Bool 
                                  blocking, 
                                            _Bool 
                                                 *done);
void Curl_conn_cf_close(struct Curl_cfilter *cf, struct Curl_easy *data);
ssize_t Curl_conn_cf_send(struct Curl_cfilter *cf, struct Curl_easy *data,
                          const void *buf, size_t len, CURLcode *err);
ssize_t Curl_conn_cf_recv(struct Curl_cfilter *cf, struct Curl_easy *data,
                          char *buf, size_t len, CURLcode *err);
CURLcode Curl_conn_cf_cntrl(struct Curl_cfilter *cf,
                            struct Curl_easy *data,
                            
                           _Bool 
                                ignore_result,
                            int event, int arg1, void *arg2);






_Bool 
    Curl_conn_cf_is_ssl(struct Curl_cfilter *cf);





curl_socket_t Curl_conn_cf_get_socket(struct Curl_cfilter *cf,
                                      struct Curl_easy *data);
CURLcode Curl_conn_connect(struct Curl_easy *data, int sockindex,
                           
                          _Bool 
                               blocking, 
                                         _Bool 
                                              *done);






_Bool 
    Curl_conn_is_connected(struct connectdata *conn, int sockindex);







_Bool 
    Curl_conn_is_ip_connected(struct Curl_easy *data, int sockindex);







_Bool 
    Curl_conn_is_ssl(struct connectdata *conn, int sockindex);





_Bool 
    Curl_conn_is_multiplex(struct connectdata *conn, int sockindex);





void Curl_conn_close(struct Curl_easy *data, int sockindex);






_Bool 
    Curl_conn_data_pending(struct Curl_easy *data,
                            int sockindex);





curl_socket_t Curl_conn_get_socket(struct Curl_easy *data, int sockindex);




void Curl_conn_forget_socket(struct Curl_easy *data, int sockindex);




void Curl_conn_cf_adjust_pollset(struct Curl_cfilter *cf,
                                 struct Curl_easy *data,
                                 struct easy_pollset *ps);




void Curl_conn_adjust_pollset(struct Curl_easy *data,
                               struct easy_pollset *ps);







ssize_t Curl_cf_recv(struct Curl_easy *data, int sockindex, char *buf,
                     size_t len, CURLcode *code);







ssize_t Curl_cf_send(struct Curl_easy *data, int sockindex,
                     const void *buf, size_t len, CURLcode *code);






void Curl_conn_ev_data_attach(struct connectdata *conn,
                              struct Curl_easy *data);
void Curl_conn_ev_data_detach(struct connectdata *conn,
                              struct Curl_easy *data);





CURLcode Curl_conn_ev_data_setup(struct Curl_easy *data);





CURLcode Curl_conn_ev_data_idle(struct Curl_easy *data);





void Curl_conn_ev_data_done_send(struct Curl_easy *data);





void Curl_conn_ev_data_done(struct Curl_easy *data, 
                                                   _Bool 
                                                        premature);




CURLcode Curl_conn_ev_data_pause(struct Curl_easy *data, 
                                                        _Bool 
                                                             do_pause);




void Curl_conn_ev_update_info(struct Curl_easy *data,
                              struct connectdata *conn);





_Bool 
    Curl_conn_is_alive(struct Curl_easy *data, struct connectdata *conn,
                        
                       _Bool 
                            *input_pending);




CURLcode Curl_conn_keep_alive(struct Curl_easy *data,
                              struct connectdata *conn,
                              int sockindex);

void Curl_cf_def_close(struct Curl_cfilter *cf, struct Curl_easy *data);
void Curl_conn_get_host(struct Curl_easy *data, int sockindex,
                        const char **phost, const char **pdisplay_host,
                        int *pport);





size_t Curl_conn_get_max_concurrent(struct Curl_easy *data,
                                    struct connectdata *conn,
                                    int sockindex);







int Curl_conn_sockindex(struct Curl_easy *data, curl_socket_t sockfd);





CURLcode Curl_conn_recv(struct Curl_easy *data, int sockindex,
                        char *buf, size_t buffersize,
                        ssize_t *pnread);





CURLcode Curl_conn_send(struct Curl_easy *data, int sockindex,
                        const void *buf, size_t blen,
                        size_t *pnwritten);


void Curl_pollset_reset(struct Curl_easy *data,
                        struct easy_pollset *ps);






void Curl_pollset_change(struct Curl_easy *data,
                         struct easy_pollset *ps, curl_socket_t sock,
                         int add_flags, int remove_flags);

void Curl_pollset_set(struct Curl_easy *data,
                      struct easy_pollset *ps, curl_socket_t sock,
                      
                     _Bool 
                          do_in, 
                                 _Bool 
                                      do_out);
void Curl_pollset_add_socks(struct Curl_easy *data,
                            struct easy_pollset *ps,
                            int (*get_socks_cb)(struct Curl_easy *data,
                                                curl_socket_t *socks));





void Curl_pollset_check(struct Curl_easy *data,
                        struct easy_pollset *ps, curl_socket_t sock,
                        
                       _Bool 
                            *pwant_read, 
                                         _Bool 
                                              *pwant_write);
struct cf_call_data {
  struct Curl_easy *data;



};
struct Curl_easy;
struct Curl_cfilter;




CURLcode Curl_trc_init(void);
CURLcode Curl_trc_opt(const char *config);


void Curl_debug(struct Curl_easy *data, curl_infotype type,
                char *ptr, size_t size);




void Curl_failf(struct Curl_easy *data,
                const char *fmt, ...) ;
static void Curl_infof(struct Curl_easy *data, const char *fmt, ...)
{
  (void)data; (void)fmt;
}

static void Curl_trc_cf_infof(struct Curl_easy *data,
                              struct Curl_cfilter *cf,
                              const char *fmt, ...)
{
  (void)data; (void)cf; (void)fmt;
}
CURLcode Curl_client_write(struct Curl_easy *data, int type, const char *ptr,
                           size_t len) ;




void Curl_client_cleanup(struct Curl_easy *data);





void Curl_client_reset(struct Curl_easy *data);





CURLcode Curl_client_start(struct Curl_easy *data);
typedef enum {
  CURL_CW_RAW,
  CURL_CW_TRANSFER_DECODE,
  CURL_CW_PROTOCOL,
  CURL_CW_CONTENT_DECODE,
  CURL_CW_CLIENT
} Curl_cwriter_phase;


struct Curl_cwtype {
  const char *name;
  const char *alias;
  CURLcode (*do_init)(struct Curl_easy *data,
                      struct Curl_cwriter *writer);
  CURLcode (*do_write)(struct Curl_easy *data,
                       struct Curl_cwriter *writer, int type,
                       const char *buf, size_t nbytes);
  void (*do_close)(struct Curl_easy *data,
                   struct Curl_cwriter *writer);
  size_t cwriter_size;
};







struct Curl_cwriter {
  const struct Curl_cwtype *cwt;
  struct Curl_cwriter *next;
  void *ctx;
  Curl_cwriter_phase phase;
};






CURLcode Curl_cwriter_create(struct Curl_cwriter **pwriter,
                             struct Curl_easy *data,
                             const struct Curl_cwtype *ce_handler,
                             Curl_cwriter_phase phase);





void Curl_cwriter_free(struct Curl_easy *data,
                       struct Curl_cwriter *writer);




size_t Curl_cwriter_count(struct Curl_easy *data, Curl_cwriter_phase phase);





CURLcode Curl_cwriter_add(struct Curl_easy *data,
                          struct Curl_cwriter *writer);





struct Curl_cwriter *Curl_cwriter_get_by_type(struct Curl_easy *data,
                                              const struct Curl_cwtype *cwt);

void Curl_cwriter_remove_by_name(struct Curl_easy *data,
                                 const char *name);

struct Curl_cwriter *Curl_cwriter_get_by_name(struct Curl_easy *data,
                                              const char *name);





CURLcode Curl_cwriter_write(struct Curl_easy *data,
                            struct Curl_cwriter *writer, int type,
                            const char *buf, size_t nbytes);





CURLcode Curl_cwriter_def_init(struct Curl_easy *data,
                               struct Curl_cwriter *writer);
CURLcode Curl_cwriter_def_write(struct Curl_easy *data,
                                struct Curl_cwriter *writer, int type,
                                const char *buf, size_t nbytes);
void Curl_cwriter_def_close(struct Curl_easy *data,
                            struct Curl_cwriter *writer);




struct Curl_crtype {
  const char *name;
  CURLcode (*do_init)(struct Curl_easy *data, struct Curl_creader *reader);
  CURLcode (*do_read)(struct Curl_easy *data, struct Curl_creader *reader,
                      char *buf, size_t blen, size_t *nread, 
                                                            _Bool 
                                                                 *eos);
  void (*do_close)(struct Curl_easy *data, struct Curl_creader *reader);
  
 _Bool 
      (*needs_rewind)(struct Curl_easy *data, struct Curl_creader *reader);
  curl_off_t (*total_length)(struct Curl_easy *data,
                             struct Curl_creader *reader);
  CURLcode (*resume_from)(struct Curl_easy *data,
                          struct Curl_creader *reader, curl_off_t offset);
  CURLcode (*rewind)(struct Curl_easy *data, struct Curl_creader *reader);
  CURLcode (*unpause)(struct Curl_easy *data, struct Curl_creader *reader);
  void (*done)(struct Curl_easy *data,
               struct Curl_creader *reader, int premature);
  size_t creader_size;
};


typedef enum {
  CURL_CR_NET,
  CURL_CR_TRANSFER_ENCODE,
  CURL_CR_PROTOCOL,
  CURL_CR_CONTENT_ENCODE,
  CURL_CR_CLIENT
} Curl_creader_phase;







struct Curl_creader {
  const struct Curl_crtype *crt;
  struct Curl_creader *next;
  void *ctx;
  Curl_creader_phase phase;
};





CURLcode Curl_creader_def_init(struct Curl_easy *data,
                               struct Curl_creader *reader);
void Curl_creader_def_close(struct Curl_easy *data,
                            struct Curl_creader *reader);
CURLcode Curl_creader_def_read(struct Curl_easy *data,
                               struct Curl_creader *reader,
                               char *buf, size_t blen,
                               size_t *nread, 
                                             _Bool 
                                                  *eos);

_Bool 
    Curl_creader_def_needs_rewind(struct Curl_easy *data,
                                   struct Curl_creader *reader);
curl_off_t Curl_creader_def_total_length(struct Curl_easy *data,
                                         struct Curl_creader *reader);
CURLcode Curl_creader_def_resume_from(struct Curl_easy *data,
                                      struct Curl_creader *reader,
                                      curl_off_t offset);
CURLcode Curl_creader_def_rewind(struct Curl_easy *data,
                                 struct Curl_creader *reader);
CURLcode Curl_creader_def_unpause(struct Curl_easy *data,
                                  struct Curl_creader *reader);
void Curl_creader_def_done(struct Curl_easy *data,
                           struct Curl_creader *reader, int premature);





CURLcode Curl_creader_read(struct Curl_easy *data,
                           struct Curl_creader *reader,
                           char *buf, size_t blen, size_t *nread, 
                                                                 _Bool 
                                                                      *eos);






CURLcode Curl_creader_create(struct Curl_creader **preader,
                             struct Curl_easy *data,
                             const struct Curl_crtype *cr_handler,
                             Curl_creader_phase phase);





void Curl_creader_free(struct Curl_easy *data, struct Curl_creader *reader);





CURLcode Curl_creader_add(struct Curl_easy *data,
                          struct Curl_creader *reader);







CURLcode Curl_creader_set(struct Curl_easy *data, struct Curl_creader *r);
CURLcode Curl_client_read(struct Curl_easy *data, char *buf, size_t blen,
                          size_t *nread, 
                                        _Bool 
                                             *eos) ;






_Bool 
    Curl_creader_needs_rewind(struct Curl_easy *data);





_Bool 
    Curl_creader_will_rewind(struct Curl_easy *data);




void Curl_creader_set_rewind(struct Curl_easy *data, 
                                                    _Bool 
                                                         enable);
curl_off_t Curl_creader_total_length(struct Curl_easy *data);
curl_off_t Curl_creader_client_length(struct Curl_easy *data);
CURLcode Curl_creader_resume_from(struct Curl_easy *data, curl_off_t offset);




CURLcode Curl_creader_unpause(struct Curl_easy *data);




void Curl_creader_done(struct Curl_easy *data, int premature);





struct Curl_creader *Curl_creader_get_by_type(struct Curl_easy *data,
                                              const struct Curl_crtype *crt);





CURLcode Curl_creader_set_null(struct Curl_easy *data);




CURLcode Curl_creader_set_fread(struct Curl_easy *data, curl_off_t len);




CURLcode Curl_creader_set_buf(struct Curl_easy *data,
                              const char *buf, size_t blen);






extern struct Curl_cwtype Curl_cwt_out;





_Bool 
    Curl_cw_out_is_paused(struct Curl_easy *data);




CURLcode Curl_cw_out_flush(struct Curl_easy *data);




CURLcode Curl_cw_out_done(struct Curl_easy *data);
char *Curl_checkheaders(const struct Curl_easy *data,
                        const char *thisheader,
                        const size_t thislen);

void Curl_init_CONNECT(struct Curl_easy *data);

CURLcode Curl_pretransfer(struct Curl_easy *data);
CURLcode Curl_posttransfer(struct Curl_easy *data);

typedef enum {
  FOLLOW_NONE,

  FOLLOW_FAKE,
  FOLLOW_RETRY,

  FOLLOW_REDIR
} followtype;

CURLcode Curl_follow(struct Curl_easy *data, char *newurl,
                     followtype type);
CURLcode Curl_readwrite(struct Curl_easy *data);
int Curl_single_getsock(struct Curl_easy *data,
                        struct connectdata *conn, curl_socket_t *socks);
CURLcode Curl_retry_request(struct Curl_easy *data, char **url);

_Bool 
    Curl_meets_timecondition(struct Curl_easy *data, time_t timeofdoc);
CURLcode Curl_xfer_write_resp(struct Curl_easy *data,
                              char *buf, size_t blen,
                              
                             _Bool 
                                  is_eos);


void Curl_xfer_setup(struct Curl_easy *data,
                     int sockindex,
                     curl_off_t size,
                     
                    _Bool 
                         getheader,
                     int writesockindex


  );





CURLcode Curl_xfer_write_done(struct Curl_easy *data, 
                                                     _Bool 
                                                          premature);






CURLcode Curl_xfer_send(struct Curl_easy *data,
                        const void *buf, size_t blen,
                        size_t *pnwritten);






CURLcode Curl_xfer_recv(struct Curl_easy *data,
                        char *buf, size_t blen,
                        ssize_t *pnrcvd);

CURLcode Curl_xfer_send_close(struct Curl_easy *data);

void Curl_speedinit(struct Curl_easy *data);
CURLcode Curl_speedcheck(struct Curl_easy *data,
                         struct curltime now);
typedef enum {
  TIMER_NONE,
  TIMER_STARTOP,
  TIMER_STARTSINGLE,
  TIMER_POSTQUEUE,
  TIMER_NAMELOOKUP,
  TIMER_CONNECT,
  TIMER_APPCONNECT,
  TIMER_PRETRANSFER,
  TIMER_STARTTRANSFER,
  TIMER_POSTRANSFER,
  TIMER_STARTACCEPT,
  TIMER_REDIRECT,
  TIMER_LAST
} timerid;

int Curl_pgrsDone(struct Curl_easy *data);
void Curl_pgrsStartNow(struct Curl_easy *data);
void Curl_pgrsSetDownloadSize(struct Curl_easy *data, curl_off_t size);
void Curl_pgrsSetUploadSize(struct Curl_easy *data, curl_off_t size);


CURLcode Curl_pgrsSetDownloadCounter(struct Curl_easy *data, curl_off_t size);

void Curl_pgrsSetUploadCounter(struct Curl_easy *data, curl_off_t size);
void Curl_ratelimit(struct Curl_easy *data, struct curltime now);
int Curl_pgrsUpdate(struct Curl_easy *data);
void Curl_pgrsResetTransferSizes(struct Curl_easy *data);
struct curltime Curl_pgrsTime(struct Curl_easy *data, timerid timer);
timediff_t Curl_pgrsLimitWaitTime(curl_off_t cursize,
                                  curl_off_t startsize,
                                  curl_off_t limit,
                                  struct curltime start,
                                  struct curltime now);





void Curl_pgrsTimeWas(struct Curl_easy *data, timerid timer,
                      struct curltime timestamp);

CURLcode Curl_init_do(struct Curl_easy *data, struct connectdata *conn);
CURLcode Curl_open(struct Curl_easy **curl);
CURLcode Curl_init_userdefined(struct Curl_easy *data);

void Curl_freeset(struct Curl_easy *data);
CURLcode Curl_uc_to_curlcode(CURLUcode uc);
CURLcode Curl_close(struct Curl_easy **datap);
CURLcode Curl_connect(struct Curl_easy *, 
                                         _Bool 
                                              *async, 
                                                      _Bool 
                                                           *protocol_connect);
void Curl_disconnect(struct Curl_easy *data,
                     struct connectdata *, 
                                          _Bool 
                                               dead_connection);
CURLcode Curl_setup_conn(struct Curl_easy *data,
                         
                        _Bool 
                             *protocol_done);
CURLcode Curl_parse_login_details(const char *login, const size_t len,
                                  char **userptr, char **passwdptr,
                                  char **optionsptr);





const struct Curl_handler *Curl_get_scheme_handler(const char *scheme);
const struct Curl_handler *Curl_getn_scheme_handler(const char *scheme,
                                                    size_t len);
CURLcode Curl_getinfo(struct Curl_easy *data, CURLINFO info, ...);
CURLcode Curl_initinfo(struct Curl_easy *data);
struct connectdata;
struct ssl_config_data;
struct ssl_primary_config;
struct Curl_ssl_session;
struct multi_ssl_backend_data;
struct Curl_cfilter;

CURLsslset Curl_init_sslset_nolock(curl_sslbackend id, const char *name,
                                   const curl_ssl_backend ***avail);
curl_sslbackend Curl_ssl_backend(void);




void Curl_ssl_easy_config_init(struct Curl_easy *data);





CURLcode Curl_ssl_easy_config_complete(struct Curl_easy *data);




CURLcode Curl_ssl_conn_config_init(struct Curl_easy *data,
                                   struct connectdata *conn);





void Curl_ssl_conn_config_cleanup(struct connectdata *conn);







_Bool 
    Curl_ssl_conn_config_match(struct Curl_easy *data,
                                struct connectdata *candidate,
                                
                               _Bool 
                                    proxy);




void Curl_ssl_conn_config_update(struct Curl_easy *data, 
                                                        _Bool 
                                                             for_proxy);




CURLcode Curl_ssl_peer_init(struct ssl_peer *peer, struct Curl_cfilter *cf);



void Curl_ssl_peer_cleanup(struct ssl_peer *peer);
CURLcode Curl_conn_may_http3(struct Curl_easy *data,
                             const struct connectdata *conn);








typedef unsigned long int nfds_t;


struct pollfd
  {
    int fd;
    short int events;
    short int revents;
  };



extern int poll (struct pollfd *__fds, nfds_t __nfds, int __timeout)
    ;


int Curl_socket_check(curl_socket_t readfd, curl_socket_t readfd2,
                      curl_socket_t writefd,
                      timediff_t timeout_ms);





int Curl_poll(struct pollfd ufds[], unsigned int nfds, timediff_t timeout_ms);
int Curl_wait_ms(timediff_t timeout_ms);
CURLcode Curl_updatesocket(struct Curl_easy *data);
void Curl_expire(struct Curl_easy *data, timediff_t milli, expire_id);
void Curl_expire_clear(struct Curl_easy *data);
void Curl_expire_done(struct Curl_easy *data, expire_id id);
CURLMcode Curl_update_timer(struct Curl_multi *multi) ;
void Curl_attach_connection(struct Curl_easy *data,
                             struct connectdata *conn);
void Curl_detach_connection(struct Curl_easy *data);

_Bool 
    Curl_multiplex_wanted(const struct Curl_multi *multi);
void Curl_set_in_callback(struct Curl_easy *data, 
                                                 _Bool 
                                                      value);

_Bool 
    Curl_is_in_callback(struct Curl_easy *easy);
CURLcode Curl_preconnect(struct Curl_easy *data);

void Curl_multi_connchanged(struct Curl_multi *multi);



struct Curl_multi *Curl_multi_handle(int hashsize, int chashsize,
                                     int dnssize);
size_t Curl_multi_max_host_connections(struct Curl_multi *multi);


size_t Curl_multi_max_total_connections(struct Curl_multi *multi);

void Curl_multiuse_state(struct Curl_easy *data,
                         int bundlestate);
void Curl_multi_closed(struct Curl_easy *data, curl_socket_t s);




CURLMcode Curl_multi_add_perform(struct Curl_multi *multi,
                                 struct Curl_easy *data,
                                 struct connectdata *conn);



unsigned int Curl_multi_max_concurrent_streams(struct Curl_multi *multi);
CURLcode Curl_multi_xfer_buf_borrow(struct Curl_easy *data,
                                   char **pbuf, size_t *pbuflen);





void Curl_multi_xfer_buf_release(struct Curl_easy *data, char *buf);
CURLcode Curl_multi_xfer_ulbuf_borrow(struct Curl_easy *data,
                                      char **pbuf, size_t *pbuflen);






void Curl_multi_xfer_ulbuf_release(struct Curl_easy *data, char *buf);
struct Curl_dns_entry;
struct ip_quadruple;



timediff_t Curl_timeleft(struct Curl_easy *data,
                         struct curltime *nowp,
                         
                        _Bool 
                             duringconnect);
curl_socket_t Curl_getconnectinfo(struct Curl_easy *data,
                                  struct connectdata **connp);


_Bool 
    Curl_addr2string(struct sockaddr *sa, curl_socklen_t salen,
                      char *addr, int *port);

void Curl_persistconninfo(struct Curl_easy *data, struct connectdata *conn,
                          struct ip_quadruple *ip);
void Curl_conncontrol(struct connectdata *conn,
                      int closeit



  );
typedef CURLcode cf_ip_connect_create(struct Curl_cfilter **pcf,
                                      struct Curl_easy *data,
                                      struct connectdata *conn,
                                      const struct Curl_addrinfo *ai,
                                      int transport);

CURLcode Curl_cf_setup_insert_after(struct Curl_cfilter *cf_at,
                                    struct Curl_easy *data,
                                    const struct Curl_dns_entry *remotehost,
                                    int transport,
                                    int ssl_mode);






CURLcode Curl_conn_setup(struct Curl_easy *data,
                         struct connectdata *conn,
                         int sockindex,
                         const struct Curl_dns_entry *remotehost,
                         int ssl_mode);

extern struct Curl_cftype Curl_cft_happy_eyeballs;
extern struct Curl_cftype Curl_cft_setup;

char Curl_raw_toupper(char in);
char Curl_raw_tolower(char in);





void Curl_strntoupper(char *dest, const char *src, size_t n);
void Curl_strntolower(char *dest, const char *src, size_t n);


_Bool 
    Curl_safecmp(char *a, char *b);
int Curl_timestrcmp(const char *first, const char *second);
size_t Curl_is_absolute_url(const char *url, char *buf, size_t buflen,
                            
                           _Bool 
                                guess_scheme);

CURLUcode Curl_url_set_authority(CURLU *u, const char *authority,
                                 unsigned int flags);
CURLcode Curl_setstropt(char **charp, const char *s);
CURLcode Curl_setblobopt(struct curl_blob **blobp,
                         const struct curl_blob *blob);
CURLcode Curl_vsetopt(struct Curl_easy *data, CURLoption option, va_list arg);


extern curl_malloc_callback Curl_cmalloc;
extern curl_free_callback Curl_cfree;
extern curl_realloc_callback Curl_crealloc;
extern curl_strdup_callback Curl_cstrdup;
extern curl_calloc_callback Curl_ccalloc;
char *Curl_checkheaders(const struct Curl_easy *data,
                        const char *thisheader,
                        const size_t thislen)
{
  struct curl_slist *head;
  do { } while(0);
  do { } while(0);

  for(head = data->set.headers; head; head = head->next) {
    if(curl_strnequal(head->data,thisheader,thislen) &&
       ((((head->data[thislen])==':') || ((head->data[thislen])==';'))) )
      return head->data;
  }

  return 0;
}


static int data_pending(struct Curl_easy *data)
{
  struct connectdata *conn = data->conn;

  if(conn->handler->protocol&((1<<2)|(1<<3)))
    return Curl_conn_data_pending(data, 1);



  return conn->handler->protocol&((1<<4)|(1<<5)) ||
    Curl_conn_data_pending(data, 0);
}






_Bool 
    Curl_meets_timecondition(struct Curl_easy *data, time_t timeofdoc)
{
  if((timeofdoc == 0) || (data->set.timevalue == 0))
    return 
          1
              ;

  switch(data->set.timecondition) {
  case CURL_TIMECOND_IFMODSINCE:
  default:
    if(timeofdoc <= data->set.timevalue) {
      do { if(((void)(data), 
     0
     )) Curl_infof(data, "The requested document is not new enough"); } while(0)
                                                       ;
      data->info.timecond = 
                           1
                               ;
      return 
            0
                 ;
    }
    break;
  case CURL_TIMECOND_IFUNMODSINCE:
    if(timeofdoc >= data->set.timevalue) {
      do { if(((void)(data), 
     0
     )) Curl_infof(data, "The requested document is not old enough"); } while(0)
                                                       ;
      data->info.timecond = 
                           1
                               ;
      return 
            0
                 ;
    }
    break;
  }

  return 
        1
            ;
}
static ssize_t Curl_xfer_recv_resp(struct Curl_easy *data,
                                   char *buf, size_t blen,
                                   
                                  _Bool 
                                       eos_reliable,
                                   CURLcode *err)
{
  ssize_t nread;

  do { } while(0);


  if(!eos_reliable && !data->req.header && data->req.size != -1) {
    curl_off_t totalleft = data->req.size - data->req.bytecount;
    if(totalleft <= 0)
      blen = 0;
    else if(totalleft < (curl_off_t)blen)
      blen = (size_t)totalleft;
  }

  if(!blen) {

    do { } while(0);
    *err = CURLE_OK;
    return 0;
  }

  *err = Curl_xfer_recv(data, buf, blen, &nread);
  if(*err)
    return -1;
  do { } while(0);
  *err = CURLE_OK;
  return nread;
}






static CURLcode readwrite_data(struct Curl_easy *data,
                               struct SingleRequest *k,
                               int *didwhat)
{
  struct connectdata *conn = data->conn;
  CURLcode result = CURLE_OK;
  char *buf, *xfer_buf;
  size_t blen, xfer_blen;
  int maxloops = 10;
  curl_off_t total_received = 0;
  
 _Bool 
      is_multiplex = 
                     0
                          ;

  result = Curl_multi_xfer_buf_borrow(data, &xfer_buf, &xfer_blen);
  if(result)
    goto out;



  do {
    
   _Bool 
        is_eos = 
                 0
                      ;
    size_t bytestoread;
    ssize_t nread;

    if(!is_multiplex) {



      is_multiplex = Curl_conn_is_multiplex(conn, 0);
    }

    buf = xfer_buf;
    bytestoread = xfer_blen;

    if(bytestoread && data->set.max_recv_speed) {



      if(total_received)
        break;
      if((size_t)data->set.max_recv_speed < bytestoread)
        bytestoread = (size_t)data->set.max_recv_speed;
    }

    nread = Curl_xfer_recv_resp(data, buf, bytestoread,
                                is_multiplex, &result);
    if(nread < 0) {
      if(CURLE_AGAIN == result) {
        result = CURLE_OK;
        break;
      }
      goto out;
    }


    blen = (size_t)nread;
    is_eos = (blen == 0);
    *didwhat |= (1<<0);

    if(!blen) {


      if(is_multiplex)
        do { } while(0);
      else
        do { } while(0);
      if(k->eos_written) {
        k->keepon = 0;
        break;
      }
    }
    total_received += blen;

    result = Curl_xfer_write_resp(data, buf, blen, is_eos);
    if(result || data->req.done)
      goto out;




    if((!is_multiplex && data->req.download_done) || is_eos) {
      data->req.keepon &= ~(1<<0);
    }

    if((k->keepon & (1<<4)) || !(k->keepon & (1<<0)))
      break;

  } while(maxloops-- && data_pending(data));

  if(maxloops <= 0) {

    data->state.select_bits = 0x01;
    if((k->keepon & ((1<<1) | (1<<3) | (1<<5))) == (1<<1))
      data->state.select_bits |= 0x02;
  }

  if(((k->keepon & ((1<<0)|(1<<1))) == (1<<1)) &&
     (conn->bits.close || is_multiplex)) {



    do { if(((void)(data), 
   0
   )) Curl_infof(data, "we are done reading and this is set to close, stop send"); } while(0);
    k->keepon &= ~(1<<1);
    k->keepon &= ~(1<<5);
  }

out:
  Curl_multi_xfer_buf_release(data, xfer_buf);
  if(result)
    do { } while(0);
  return result;
}
static CURLcode readwrite_upload(struct Curl_easy *data, int *didwhat)
{
  CURLcode result = CURLE_OK;

  if((data->req.keepon & (1<<5)))
    return CURLE_OK;




  do { } while(0);

  if(!Curl_req_done_sending(data)) {
    *didwhat |= (1<<1);
    result = Curl_req_send_more(data);
    if(result)
      return result;
  }
  return result;
}

static int select_bits_paused(struct Curl_easy *data, int select_bits)
{







  if(((select_bits & 0x01) &&
      !(data->req.keepon & (1<<4))) ||
     ((select_bits & 0x02) &&
      !(data->req.keepon & (1<<5))))
    return 
          0
               ;

  return (data->req.keepon & ((1<<4)|(1<<5)));
}





CURLcode Curl_readwrite(struct Curl_easy *data)
{
  struct connectdata *conn = data->conn;
  struct SingleRequest *k = &data->req;
  CURLcode result;
  struct curltime now;
  int didwhat = 0;
  int select_bits;

  if(data->state.select_bits) {
    if(select_bits_paused(data, data->state.select_bits)) {


      do { } while(0);
      result = CURLE_OK;
      goto out;
    }
    select_bits = data->state.select_bits;
    data->state.select_bits = 0;
  }
  else {
    curl_socket_t fd_read;
    curl_socket_t fd_write;


    if((k->keepon & ((1<<0) | (1<<2) | (1<<4))) == (1<<0))
      fd_read = conn->sockfd;
    else
      fd_read = -1;

    if((k->keepon & ((1<<1) | (1<<3) | (1<<5))) == (1<<1))
      fd_write = conn->writesockfd;
    else
      fd_write = -1;

    select_bits = Curl_socket_check(fd_read, -1, fd_write, 0);
  }

  if(select_bits == 0x04) {
    Curl_failf(data, "select/poll returned error");
    result = CURLE_SEND_ERROR;
    goto out;
  }
  if((k->keepon & (1<<0)) && (select_bits & 0x01)) {
    result = readwrite_data(data, k, &didwhat);
    if(result || data->req.done)
      goto out;
  }


  if(((k->keepon & (1<<1)) && (select_bits & 0x02)) ||
     (k->keepon & (1<<6))) {


    result = readwrite_upload(data, &didwhat);
    if(result)
      goto out;
  }




  now = Curl_now();
  if(!didwhat) {
    result = Curl_conn_ev_data_idle(data);
    if(result)
      goto out;
  }

  if(Curl_pgrsUpdate(data))
    result = CURLE_ABORTED_BY_CALLBACK;
  else
    result = Curl_speedcheck(data, now);
  if(result)
    goto out;

  if(k->keepon) {
    if(0 > Curl_timeleft(data, &now, 
                                    0
                                         )) {
      if(k->size != -1) {
        Curl_failf(data, "Operation timed out after %" "ld"
              " milliseconds with %" "ld" " out of %"
              "ld" " bytes received",
              Curl_timediff(now, data->progress.t_startsingle),
              k->bytecount, k->size);
      }
      else {
        Curl_failf(data, "Operation timed out after %" "ld"
              " milliseconds with %" "ld" " bytes received",
              Curl_timediff(now, data->progress.t_startsingle),
              k->bytecount);
      }
      result = CURLE_OPERATION_TIMEDOUT;
      goto out;
    }
  }
  else {




    if(!(data->req.no_body) && (k->size != -1) &&
       (k->bytecount != k->size) &&





       (k->bytecount != (k->size + data->state.crlf_conversions)) &&

       !k->newurl) {
      Curl_failf(data, "transfer closed with %" "ld"
            " bytes remaining to read", k->size - k->bytecount);
      result = CURLE_PARTIAL_FILE;
      goto out;
    }
    if(Curl_pgrsUpdate(data)) {
      result = CURLE_ABORTED_BY_CALLBACK;
      goto out;
    }
  }


  if(0 == (k->keepon&(((1<<0) | (1<<2) | (1<<4))|((1<<1) | (1<<3) | (1<<5)))))
    data->req.done = 
                    1
                        ;

out:
  if(result)
    do { } while(0);
  return result;
}



void Curl_init_CONNECT(struct Curl_easy *data)
{
  data->state.fread_func = data->set.fread_func_set;
  data->state.in = data->set.in_set;
  data->state.upload = (data->state.httpreq == HTTPREQ_PUT);
}






CURLcode Curl_pretransfer(struct Curl_easy *data)
{
  CURLcode result;

  if(!data->state.url && !data->set.uh) {

    Curl_failf(data, "No URL set");
    return CURLE_URL_MALFORMAT;
  }


  if(data->state.url_alloc) {

    do { Curl_cfree((data->state.url)); (data->state.url) = 0;} while(0);
    data->state.url_alloc = 
                           0
                                ;
  }

  if(!data->state.url && data->set.uh) {
    CURLUcode uc;
    Curl_cfree(data->set.str[STRING_SET_URL]);
    uc = curl_url_get(data->set.uh,
                      CURLUPART_URL, &data->set.str[STRING_SET_URL], 0);
    if(uc) {
      Curl_failf(data, "No URL set");
      return CURLE_URL_MALFORMAT;
    }
  }

  if(data->set.postfields && data->set.set_resume_from) {

    Curl_failf(data, "cannot mix POSTFIELDS with RESUME_FROM");
    return CURLE_BAD_FUNCTION_ARGUMENT;
  }

  data->state.prefer_ascii = data->set.prefer_ascii;

  data->state.list_only = data->set.list_only;

  data->state.httpreq = data->set.method;
  data->state.url = data->set.str[STRING_SET_URL];




  result = CURLE_OK;
  if(result)
    return result;

  data->state.requests = 0;
  data->state.followlocation = 0;
  data->state.this_is_a_follow = 
                                0
                                     ;
  data->state.errorbuf = 
                        0
                             ;
  data->state.httpwant = data->set.httpwant;
  data->state.httpversion = 0;
  data->state.authproblem = 
                           0
                                ;
  data->state.authhost.want = data->set.httpauth;
  data->state.authproxy.want = data->set.proxyauth;
  do { Curl_cfree((data->info.wouldredirect)); (data->info.wouldredirect) = 0;} while(0);
  ;

  if(data->state.httpreq == HTTPREQ_PUT)
    data->state.infilesize = data->set.filesize;
  else if((data->state.httpreq != HTTPREQ_GET) &&
          (data->state.httpreq != HTTPREQ_HEAD)) {
    data->state.infilesize = data->set.postfieldsize;
    if(data->set.postfields && (data->state.infilesize == -1))
      data->state.infilesize = (curl_off_t)strlen(data->set.postfields);
  }
  else
    data->state.infilesize = 0;


  do { } while(0);


  if(data->state.resolve)
    result = Curl_loadhostpairs(data);


  ;

  if(!result) {



    data->state.allow_port = 
                            1
                                ;
    Curl_initinfo(data);
    Curl_pgrsResetTransferSizes(data);
    Curl_pgrsStartNow(data);




    data->state.authhost.picked &= data->state.authhost.want;
    data->state.authproxy.picked &= data->state.authproxy.want;


    data->state.wildcardmatch = data->set.wildcard_enabled;
    if(data->state.wildcardmatch) {
      struct WildcardData *wc;
      if(!data->wildcard) {
        data->wildcard = Curl_ccalloc(1, sizeof(struct WildcardData));
        if(!data->wildcard)
          return CURLE_OUT_OF_MEMORY;
      }
      wc = data->wildcard;
      if(wc->state < CURLWC_INIT) {
        if(wc->ftpwc)
          wc->dtor(wc->ftpwc);
        do { Curl_cfree((wc->pattern)); (wc->pattern) = 0;} while(0);
        do { Curl_cfree((wc->path)); (wc->path) = 0;} while(0);
        result = Curl_wildcard_init(wc);
        if(result)
          return CURLE_OUT_OF_MEMORY;
      }
    }

    result = CURLE_OK;
  }






  if(data->set.str[STRING_USERAGENT]) {
    do { Curl_cfree((data->state.aptr.uagent)); (data->state.aptr.uagent) = 0;} while(0);
    data->state.aptr.uagent =
      curl_maprintf("User-Agent: %s\r\n", data->set.str[STRING_USERAGENT]);
    if(!data->state.aptr.uagent)
      return CURLE_OUT_OF_MEMORY;
  }

  if(!result)
    result = Curl_setstropt(&data->state.aptr.user,
                            data->set.str[STRING_USERNAME]);
  if(!result)
    result = Curl_setstropt(&data->state.aptr.passwd,
                            data->set.str[STRING_PASSWORD]);
  if(!result)
    result = Curl_setstropt(&data->state.aptr.proxyuser,
                            data->set.str[STRING_PROXYUSERNAME]);
  if(!result)
    result = Curl_setstropt(&data->state.aptr.proxypasswd,
                            data->set.str[STRING_PROXYPASSWORD]);

  data->req.headerbytecount = 0;
  do { } while(0);
  return result;
}




CURLcode Curl_posttransfer(struct Curl_easy *data)
{





  (void)data;


  return CURLE_OK;
}







CURLcode Curl_follow(struct Curl_easy *data,
                     char *newurl,
                     followtype type)
{
  
 _Bool 
      disallowport = 
                     0
                          ;
  
 _Bool 
      reachedmax = 
                   0
                        ;
  CURLUcode uc;

  do { } while(0);

  if(type != FOLLOW_FAKE)
    data->state.requests++;
  if(type == FOLLOW_REDIR) {
    if((data->set.maxredirs != -1) &&
       (data->state.followlocation >= data->set.maxredirs)) {
      reachedmax = 
                  1
                      ;
      type = FOLLOW_FAKE;

    }
    else {
      data->state.followlocation++;


      if(data->set.http_auto_referer) {
        CURLU *u;
        char *referer = 0;





        if(data->state.referer_alloc) {
          do { Curl_cfree((data->state.referer)); (data->state.referer) = 0;} while(0);
          data->state.referer_alloc = 
                                     0
                                          ;
        }


        u = curl_url();
        if(!u)
          return CURLE_OUT_OF_MEMORY;

        uc = curl_url_set(u, CURLUPART_URL, data->state.url, 0);
        if(!uc)
          uc = curl_url_set(u, CURLUPART_FRAGMENT, 0, 0);
        if(!uc)
          uc = curl_url_set(u, CURLUPART_USER, 0, 0);
        if(!uc)
          uc = curl_url_set(u, CURLUPART_PASSWORD, 0, 0);
        if(!uc)
          uc = curl_url_get(u, CURLUPART_URL, &referer, 0);

        curl_url_cleanup(u);

        if(uc || !referer)
          return CURLE_OUT_OF_MEMORY;

        data->state.referer = referer;
        data->state.referer_alloc = 
                                   1
                                       ;
      }
    }
  }

  if((type != FOLLOW_RETRY) &&
     (data->req.httpcode != 401) && (data->req.httpcode != 407) &&
     Curl_is_absolute_url(newurl, 0, 0, 
                                          0
                                               )) {


    disallowport = 
                  1
                      ;
  }

  do { } while(0);
  uc = curl_url_set(data->state.uh, CURLUPART_URL, newurl,
                    (type == FOLLOW_FAKE) ? (1<<3) :
                    ((type == FOLLOW_REDIR) ? (1<<7) : 0) |
                    (1<<11) |
                    (data->set.path_as_is ? (1<<4) : 0));
  if(uc) {
    if(type != FOLLOW_FAKE) {
      Curl_failf(data, "The redirect target URL could not be parsed: %s",
            curl_url_strerror(uc));
      return Curl_uc_to_curlcode(uc);
    }



    newurl = Curl_cstrdup(newurl);
    if(!newurl)
      return CURLE_OUT_OF_MEMORY;
  }
  else {
    uc = curl_url_get(data->state.uh, CURLUPART_URL, &newurl, 0);
    if(uc)
      return Curl_uc_to_curlcode(uc);



    if(!data->set.allow_auth_to_other_hosts && (type != FOLLOW_FAKE)) {
      char *portnum;
      int port;
      
     _Bool 
          clear = 
                  0
                       ;

      if(data->set.use_port && data->state.allow_port)

        port = (int)data->set.use_port;
      else {
        uc = curl_url_get(data->state.uh, CURLUPART_PORT, &portnum,
                          (1<<0));
        if(uc) {
          Curl_cfree(newurl);
          return Curl_uc_to_curlcode(uc);
        }
        port = atoi(portnum);
        Curl_cfree(portnum);
      }
      if(port != data->info.conn_remote_port) {
        do { if(((void)(data), 
       0
       )) Curl_infof(data, "Clear auth, redirects to port from %u to %u", data->info.conn_remote_port, port); } while(0)
                                                ;
        clear = 
               1
                   ;
      }
      else {
        char *scheme;
        const struct Curl_handler *p;
        uc = curl_url_get(data->state.uh, CURLUPART_SCHEME, &scheme, 0);
        if(uc) {
          Curl_cfree(newurl);
          return Curl_uc_to_curlcode(uc);
        }

        p = Curl_get_scheme_handler(scheme);
        if(p && (p->protocol != data->info.conn_protocol)) {
          do { if(((void)(data), 
         0
         )) Curl_infof(data, "Clear auth, redirects scheme from %s to %s", data->info.conn_scheme, scheme); } while(0)
                                               ;
          clear = 
                 1
                     ;
        }
        Curl_cfree(scheme);
      }
      if(clear) {
        do { Curl_cfree((data->state.aptr.user)); (data->state.aptr.user) = 0;} while(0);
        do { Curl_cfree((data->state.aptr.passwd)); (data->state.aptr.passwd) = 0;} while(0);
      }
    }
  }

  if(type == FOLLOW_FAKE) {


    data->info.wouldredirect = newurl;

    if(reachedmax) {
      Curl_failf(data, "Maximum (%ld) redirects followed", data->set.maxredirs);
      return CURLE_TOO_MANY_REDIRECTS;
    }
    return CURLE_OK;
  }

  if(disallowport)
    data->state.allow_port = 
                            0
                                 ;

  if(data->state.url_alloc)
    do { Curl_cfree((data->state.url)); (data->state.url) = 0;} while(0);

  data->state.url = newurl;
  data->state.url_alloc = 
                         1
                             ;
  Curl_req_soft_reset(&data->req, data);
  do { if(((void)(data), 
 0
 )) Curl_infof(data, "Issue another request to this URL: '%s'", data->state.url); } while(0);
  switch(data->info.httpcode) {







  default:



    break;
  case 301:
    if((data->state.httpreq == HTTPREQ_POST
        || data->state.httpreq == HTTPREQ_POST_FORM
        || data->state.httpreq == HTTPREQ_POST_MIME)
       && !(data->set.keep_post & 1)) {
      do { if(((void)(data), 
     0
     )) Curl_infof(data, "Switch from POST to GET"); } while(0);
      data->state.httpreq = HTTPREQ_GET;
      Curl_creader_set_rewind(data, 
                                   0
                                        );
    }
    break;
  case 302:
    if((data->state.httpreq == HTTPREQ_POST
        || data->state.httpreq == HTTPREQ_POST_FORM
        || data->state.httpreq == HTTPREQ_POST_MIME)
       && !(data->set.keep_post & 2)) {
      do { if(((void)(data), 
     0
     )) Curl_infof(data, "Switch from POST to GET"); } while(0);
      data->state.httpreq = HTTPREQ_GET;
      Curl_creader_set_rewind(data, 
                                   0
                                        );
    }
    break;

  case 303:





    if(data->state.httpreq != HTTPREQ_GET &&
       ((data->state.httpreq != HTTPREQ_POST &&
         data->state.httpreq != HTTPREQ_POST_FORM &&
         data->state.httpreq != HTTPREQ_POST_MIME) ||
        !(data->set.keep_post & 4))) {
      data->state.httpreq = HTTPREQ_GET;
      do { if(((void)(data), 
     0
     )) Curl_infof(data, "Switch to %s", data->req.no_body?"HEAD":"GET"); } while(0)
                                           ;
    }
    break;
  case 304:



    break;
  case 305:







    break;
  }
  Curl_pgrsTime(data, TIMER_REDIRECT);
  Curl_pgrsResetTransferSizes(data);

  return CURLE_OK;

}




CURLcode Curl_retry_request(struct Curl_easy *data, char **url)
{
  struct connectdata *conn = data->conn;
  
 _Bool 
      retry = 
              0
                   ;
  *url = 0;



  if(data->state.upload &&
     !(conn->handler->protocol&(((1<<0)|(1<<1)|0| 0)|(1<<18))))
    return CURLE_OK;

  if((data->req.bytecount + data->req.headerbytecount == 0) &&
     conn->bits.reuse &&
     (!data->req.no_body || (conn->handler->protocol & ((1<<0)|(1<<1)|0| 0)))

     && (data->set.rtspreq != RTSPREQ_RECEIVE)

    )







    retry = 
           1
               ;
  else if(data->state.refused_stream &&
          (data->req.bytecount + data->req.headerbytecount == 0) ) {





    do { if(((void)(data), 
   0
   )) Curl_infof(data, "REFUSED_STREAM, retrying a fresh connect"); } while(0);
    data->state.refused_stream = 
                                0
                                     ;
    retry = 
           1
               ;
  }
  if(retry) {

    if(data->state.retrycount++ >= 5) {
      Curl_failf(data, "Connection died, tried %d times before giving up",
            5);
      data->state.retrycount = 0;
      return CURLE_SEND_ERROR;
    }
    do { if(((void)(data), 
   0
   )) Curl_infof(data, "Connection died, retrying a fresh connect (retry count: %d)", data->state.retrycount); } while(0)
                                 ;
    *url = Curl_cstrdup(data->state.url);
    if(!*url)
      return CURLE_OUT_OF_MEMORY;

    Curl_conncontrol(conn, 1);
    conn->bits.retry = 
                      1
                          ;




    Curl_creader_set_rewind(data, 
                                 1
                                     );
  }
  return CURLE_OK;
}





void Curl_xfer_setup(
  struct Curl_easy *data,
  int sockindex,
  curl_off_t size,
  
 _Bool 
      getheader,
  int writesockindex

  )
{
  struct SingleRequest *k = &data->req;
  struct connectdata *conn = data->conn;
  
 _Bool 
      want_send = Curl_req_want_send(data);

  do { } while(0);
  do { } while(0);
  do { } while(0);

  if(conn->bits.multiplex || conn->httpversion >= 20 || want_send) {

    conn->sockfd = sockindex == -1 ?
      ((writesockindex == -1 ? -1 : conn->sock[writesockindex])) :
      conn->sock[sockindex];
    conn->writesockfd = conn->sockfd;
    if(want_send)

      writesockindex = 0;
  }
  else {
    conn->sockfd = sockindex == -1 ?
      -1 : conn->sock[sockindex];
    conn->writesockfd = writesockindex == -1 ?
      -1:conn->sock[writesockindex];
  }
  k->getheader = getheader;

  k->size = size;





  if(!k->getheader) {
    k->header = 
               0
                    ;
    if(size > 0)
      Curl_pgrsSetDownloadSize(data, size);
  }

  if(k->getheader || !data->req.no_body) {

    if(sockindex != -1)
      k->keepon |= (1<<0);

    if(writesockindex != -1)
      k->keepon |= (1<<1);
  }

}

CURLcode Curl_xfer_write_resp(struct Curl_easy *data,
                              char *buf, size_t blen,
                              
                             _Bool 
                                  is_eos)
{
  CURLcode result = CURLE_OK;

  if(data->conn->handler->write_resp) {


    result = data->conn->handler->write_resp(data, buf, blen, is_eos);
  }
  else {


    if(blen || is_eos) {
      int cwtype = (1<<0);
      if(is_eos)
        cwtype |= (1<<7);


      if(blen && data->conn->handler->protocol & ((1<<14)|(1<<15))) {
        result = data->req.ignorebody? CURLE_OK :
                 Curl_pop3_write(data, buf, blen);
      }
      else

        result = Curl_client_write(data, cwtype, buf, blen);
    }
  }

  if(!result && is_eos) {

    data->req.eos_written = 
                           1
                               ;
    data->req.download_done = 
                             1
                                 ;
  }
  return result;
}

CURLcode Curl_xfer_write_done(struct Curl_easy *data, 
                                                     _Bool 
                                                          premature)
{
  (void)premature;
  return Curl_cw_out_done(data);
}

CURLcode Curl_xfer_send(struct Curl_easy *data,
                        const void *buf, size_t blen,
                        size_t *pnwritten)
{
  CURLcode result;
  int sockindex;

  if(!data || !data->conn)
    return CURLE_FAILED_INIT;







  sockindex = ((data->conn->writesockfd != -1) &&
               (data->conn->writesockfd == data->conn->sock[1]));
  result = Curl_conn_send(data, sockindex, buf, blen, pnwritten);
  if(result == CURLE_AGAIN) {
    result = CURLE_OK;
    *pnwritten = 0;
  }
  return result;
}

CURLcode Curl_xfer_recv(struct Curl_easy *data,
                        char *buf, size_t blen,
                        ssize_t *pnrcvd)
{
  int sockindex;

  if(!data || !data->conn)
    return CURLE_FAILED_INIT;







  sockindex = ((data->conn->sockfd != -1) &&
               (data->conn->sockfd == data->conn->sock[1]));
  if(data->set.buffer_size > 0 && (size_t)data->set.buffer_size < blen)
    blen = (size_t)data->set.buffer_size;
  return Curl_conn_recv(data, sockindex, buf, blen, pnrcvd);
}

CURLcode Curl_xfer_send_close(struct Curl_easy *data)
{
  Curl_conn_ev_data_done_send(data);
  return CURLE_OK;
}
