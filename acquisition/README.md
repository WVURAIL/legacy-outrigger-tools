# 2018 receiver program

`receive.c` and `receive.h` are the program that wrote the power files read by `outrigger.py power`. They are here unchanged, as last saved on 9 May 2018, as a record of how those files were made. The program is not maintained.

## Build and run

```sh
gcc -o receive receive.c
./receive <port> <outfile>
```

The program listens for UDP datagrams on the port, writes ten files named `<outfile>.0000` to `<outfile>.0009` and exits. It builds on Linux with gcc, and the check on GitHub compiles it.

## What it writes

For each file the program reads 392 datagrams. It treats every datagram as 64 frames, each a 32-byte header followed by 1,024 data bytes. It splits each data byte into two four-bit values, squares both and adds them to the sum for that byte position. A file is the 1,024 sums as signed 32-bit integers in the byte order of the computer, 4,096 bytes with no header.

Read a file with the tool in the folder above. On an x86 computer the byte order is little-endian:

```sh
python ../outrigger.py power <outfile>.0000 --endian little
```

## Known faults

- The upper four bits of a data byte are not shifted down, so that value is 16 times too large. Neither four-bit value is decoded as a signed sample. The sums are not the power of the signal.
- The program does not check how many bytes arrived. It always processes 64 frames (67,584 bytes), more than one UDP datagram can carry over IPv4 (65,507 bytes). Bytes that did not arrive count as zero.
- It never reads the frame headers, so it cannot tell whether datagrams were lost.
- A comment at the top of `receive.c` says the program is probably too slow to take all the data.

## Origin

The socket code and its comments follow `udpserver.c`, a teaching example from Carnegie Mellon University's course 15-213 (fall 1999). That example names no author and no license.
