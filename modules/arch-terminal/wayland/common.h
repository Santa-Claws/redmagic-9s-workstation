#pragma once
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include <sys/prctl.h>
#include <signal.h>
enum { W=480, H=288, STRIDE=W*4, SIZE=H*STRIDE, LEFT=0x110 };
#define CHECK(expr) do { if(!(expr)){fprintf(stderr,"Wayland error: %s:%d %s\n",__FILE__,__LINE__,#expr);exit(1);} }while(0)
