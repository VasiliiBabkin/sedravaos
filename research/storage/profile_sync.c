/* SR-006A private instrumentation, Linux libc sync calls only. */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <unistd.h>
#include <time.h>
#include <errno.h>
#include <stdio.h>
#include <stdint.h>
static int64_t ns(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return (int64_t)t.tv_sec*1000000000+t.tv_nsec;}
static int measured(int fd,const char *sym){
 int (*fn)(int)=dlsym(RTLD_NEXT,sym);
 if(!fn){errno=ENOSYS;return -1;}
 int64_t t=ns();int r=fn(fd);int saved=errno;
 char b[96];int n=snprintf(b,sizeof b,"SR sync %lld\n",(long long)(ns()-t));
 if(n>0&&n<(int)sizeof b){ssize_t written=write(2,b,(size_t)n);(void)written;}
 errno=saved;return r;
}
int fsync(int fd){return measured(fd,"fsync");}
int fdatasync(int fd){return measured(fd,"fdatasync");}
