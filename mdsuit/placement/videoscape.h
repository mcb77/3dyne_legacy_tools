// r_videoscape.h

#ifndef __r_videoscape
#define __r_videoscape

#include "interfaces.h"
#include "shared.h"
#include "defs.h"


submd_t *	LoadSubModel( hobj_t *obj );

submdpool_t *	LoadSubModelPool( char *name );
void		SaveSubModelPool( submdpool_t *pool, char *name );

submd_t *	SearchSubModel( submdpool_t *pool, char *name );

#endif
