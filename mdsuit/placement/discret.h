// discret.h

#ifndef __discret
#define __discret

#include "defs.h"

dkeypool_t * DK_ReadDKeyPool( char *base_name );

dkey_t * DK_SearchDKey(dkeypool_t *kp, char *coordsys_name, int step );

#endif
