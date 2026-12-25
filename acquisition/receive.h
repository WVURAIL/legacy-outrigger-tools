#include <stdio.h>
#include <unistd.h>
#include <stdlib.h>
#include <string.h>
#include <netdb.h>
#include <sys/types.h> 
#include <sys/socket.h>
#include <time.h>
#include <netinet/in.h>
#include <arpa/inet.h>
#include <errno.h>
#include <signal.h>


#define NSAMPLES 1024
#define NPOL 16
#define HEADER 32
#define NTPERPACKET 4 
#define BUFSIZE NTPERPACKET*(NSAMPLES+HEADER)*NPOL  //might want this to be bigger!


