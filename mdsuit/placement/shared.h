// shared.h

#ifndef __shared
#define __shared

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>


#define NEW( x )	( (x *)(memset( (malloc(sizeof(x)) ), 0, sizeof(x) ) ) )
#define NEWTYPE( x )	( (x *)(memset( (malloc(sizeof(x)) ), 0, sizeof(x) ) ) )
#define NEWBYTES( x )	( (void *)(memset( (malloc(x) ), 0, x ) ) )
#define FREE( x )	( free( x ) )

#define DEG2RAD		( M_PI/180.0 )
#define D2R	( M_PI/180.0 )

#define LOGMSG( x )	printf( "%s", x );

#endif
