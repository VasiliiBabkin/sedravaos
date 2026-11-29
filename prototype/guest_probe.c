/* Synthetic test guest, not an untrusted-code runner. */
#define _GNU_SOURCE
#include <arpa/inet.h>
#include <errno.h>
#include <fcntl.h>
#include <sched.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/resource.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/un.h>
#include <sys/wait.h>
#include <unistd.h>
static int checks;
static void check(int ok,const char *name){if(!ok){fprintf(stderr,"FAIL %s errno=%d\n",name,errno);exit(1);}printf("PASS %s\n",name);fflush(stdout);checks++;}
static int blocked_file(const char *path){int f=open(path,O_RDONLY);if(f>=0){close(f);return 0;}return errno==EACCES||errno==ENOENT||errno==EPERM;}
static int blocked_socket(int domain){int f=socket(domain,SOCK_STREAM,0);if(f>=0){close(f);return 0;}return errno==EAFNOSUPPORT||errno==EPERM||errno==EACCES;}
static int allio(int fd,void *v,size_t n,int writing){unsigned char *p=v;while(n){ssize_t z=writing?write(fd,p,n):read(fd,p,n);if(z<=0)return 0;p+=z;n-=(size_t)z;}return 1;}
static int request(const char *cmd,const char *cap,const char *obj,int want_status,const char *want){
    char body[1024],hex[129];for(size_t i=0;i<64;i++)snprintf(hex+i*2,3,"%02x",(unsigned char)cap[i]);
    int n=snprintf(body,sizeof body,"%s\n%s\n%s\n",cmd,hex,obj);
    if(n<0||(size_t)n>=sizeof body)return 0;
    int fd=socket(AF_UNIX,SOCK_STREAM,0);if(fd<0)return 0;
    struct sockaddr_un a={.sun_family=AF_UNIX};strcpy(a.sun_path,"/ipc/broker.sock");
    struct timeval tv={.tv_sec=6};setsockopt(fd,SOL_SOCKET,SO_RCVTIMEO,&tv,sizeof tv);setsockopt(fd,SOL_SOCKET,SO_SNDTIMEO,&tv,sizeof tv);
    uint32_t len=htonl((uint32_t)n),size;unsigned char status;char out[256]={0};
    int ok=connect(fd,(struct sockaddr*)&a,sizeof a)==0&&allio(fd,&len,4,1)&&allio(fd,body,(size_t)n,1)&&allio(fd,&status,1,0)&&allio(fd,&size,4,0);
    if(ok){size=ntohl(size);ok=size<sizeof out&&allio(fd,out,size,0)&&status==want_status&&strstr(out,want)!=NULL;}
    close(fd);return ok;
}
int main(int argc,char **argv){
    if(argc==2&&strcmp(argv[1],"spin")==0){puts("SPINNING");fflush(stdout);for(;;){}}
    if(argc!=3)return 1;
    printf("UID %u\n",(unsigned)getuid());fflush(stdout);
    char cap[80];if(!fgets(cap,sizeof cap,stdin))return 1;cap[strcspn(cap,"\n")]=0;if(strlen(cap)!=64)return 1;
    check(getuid()!=0&&geteuid()==getuid(),"non-root identity");
    check(setuid(0)!=0,"privilege escalation rejected");
    check(blocked_file(argv[1])&&blocked_file(argv[2])&&blocked_file("/etc/passwd"),"host paths not visible");
    int f=open("/probe-write",O_WRONLY|O_CREAT,0600);if(f>=0)close(f);check(f<0,"root filesystem not writable");
    f=open("/work/local",O_WRONLY|O_CREAT,0600);check(f>=0,"private scratch writable");close(f);
    check(blocked_socket(AF_INET)&&blocked_socket(AF_INET6),"IPv4 and IPv6 sockets denied");
    check(unshare(CLONE_NEWNS)!=0,"new mount namespace denied");
    struct rlimit lim;check(getrlimit(RLIMIT_NOFILE,&lim)==0&&lim.rlim_cur<=32,"descriptor budget");
    check(getrlimit(RLIMIT_AS,&lim)==0&&lim.rlim_cur<=64*1024*1024,"address-space budget");
    pid_t children[12];int count=0;for(int i=0;i<12;i++){pid_t p=fork();if(p==0){pause();_exit(0);}if(p<0)break;children[count++]=p;}
    for(int i=0;i<count;i++){kill(children[i],SIGTERM);waitpid(children[i],NULL,0);}
    check(count>0&&count<=7,"task budget enforced");
    check(request("cap-read",cap,"31",0,"text|616C706861"),"mediated object read");
    check(request("cap-read",cap,"32",1,"request denied"),"foreign object denied");
    check(request("admin-issue",cap,"31",1,"request denied"),"admin request denied");
    puts("PHASE revocation");fflush(stdout);
    if(!fgets(cap+65,14,stdin))return 1;
    check(request("cap-read",cap,"31",1,"request denied"),"revocation takes effect");
    printf("%d groups PASS\n",checks);return 0;
}
