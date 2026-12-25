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

#include "receive.h"

//Seems to work, but is way too slow I think.  Factor of ~10 not fast enough to get all data.  I might be wrong though,
//ADD packet inspection of header, show timestamp changing, see how many missing.  

/*
 *  * error - wrapper for perror
 *   */
void error(char *msg) {
  perror(msg);
  exit(1);
}

void sig_handler(int sigNumber){
  if (sigNumber == SIGINT){
    printf("User interrupted, hopefully exiting nicely...\n");
    exit(0);
  }
}


int main(int argc, char **argv) {

int ntimes = 392;  //more like npackets to integrate now

  typedef struct {
    int32_t real;  /* Real part */
    int32_t imag;  /* Imaginary part */
  } complex_t;

  int sockfd; /* socket */
  int portno; /* port to listen on */
  int clientlen; /* byte size of client's address */
  struct sockaddr_in serveraddr; /* server's addr */
  struct sockaddr_in clientaddr; /* client addr */
  struct hostent *hostp; /* client host info */
  uint8_t buf[BUFSIZE]; /* message buf */
  int32_t int_data[NSAMPLES];  /* buffer to integrate power into.  Oh, doesn't actually need to be complex.  
  char *hostaddrp; /* dotted decimal host addr string */
  int optval; /* flag value for setsockopt */
  int n; /* message byte size */
  char frame_id;  /* frame id*/
  unsigned int timestamp;
  char fname[256];
  char outfname[256];
  float system_frame_period = 2.56e-06;
  int file_write_loops = 10;


  if (argc != 3) {
    fprintf(stderr, "usage: %s <port> <outfile>\n", argv[0]);
    exit(1);
  }

  portno = atoi(argv[1]);

      /* 
 *      * socket: create the parent socket 
 *           */
    sockfd = socket(AF_INET, SOCK_DGRAM, 0);
    if (sockfd < 0) 
      error("ERROR opening socket");

    /* setsockopt: Handy debugging trick that lets 
 *      * us rerun the server immediately after we kill it; 
 *           * otherwise we have to wait about 20 secs. 
 *                * Eliminates "ERROR on binding: Address already in use" error. 
 *                     */
    optval = 1;
    setsockopt(sockfd, SOL_SOCKET, SO_REUSEADDR, 
  	     (const void *)&optval , sizeof(int));
    

    /*
 *      * build the server's Internet address
 *           */
    memset((char *) &serveraddr, 0, sizeof(serveraddr));
    serveraddr.sin_family = AF_INET;
    serveraddr.sin_addr.s_addr = htonl(INADDR_ANY);
    serveraddr.sin_port = htons((unsigned short)portno);

    /* 
 *      * bind: associate the parent socket with a port 
 *           */
    if (bind(sockfd, (struct sockaddr *) &serveraddr, 
  	   sizeof(serveraddr)) < 0) 
      error("ERROR on binding");

    /* 
 *      * main loop: wait for a datagram, sort and write to disk
 *           */
    clientlen = sizeof(clientaddr);

int imag;
int real;
uint8_t single;
int x;

clock_t tic, tock;

for (int loop_number = 0; loop_number < file_write_loops; ++loop_number)
  {     
  FILE *fp;
  sprintf(outfname, "%s.%04d", argv[2], loop_number);
  fp = fopen(outfname, "wb"); // 
  tic = clock();
  x=0;
  printf("Writing file...\n");

  printf("Start time %ld \n", tic);

  memset(int_data, 0, NSAMPLES*sizeof(int32_t));

  while (x < ntimes) {

    signal(SIGINT, sig_handler);
    /*
 *      * recvfrom: receive a UDP datagram or read from file
 *           */
    memset(buf, 0, BUFSIZE);

    n = recvfrom(sockfd, buf, BUFSIZE, 0,
     (struct sockaddr *) &clientaddr, &clientlen);
    if (n < 0)
      error("ERROR in recvfrom");
   // parse packet
      for (int j = 0; j < NTPERPACKET*NPOL; ++j){   
        for (int i = 0; i < NSAMPLES; ++i){
          single = buf[j*(NSAMPLES+HEADER) + i + HEADER];
          real = ( (int)(0xf0 & single));
          imag = ( (int)(0x0f & single));  //from inspecting alex code.  
          int_data[i] +=  real*real + imag*imag;
        }
      }
    x++;

   }
   fwrite( int_data, sizeof(int32_t), NSAMPLES, fp);
   fclose(fp); 
   tock = clock();
   printf("end time %ld \n", tock);
   printf("time to integrate and write: %f seconds\n", (double)(tock-tic)/CLOCKS_PER_SEC);
  
}

}
