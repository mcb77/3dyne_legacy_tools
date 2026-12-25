// keys.h

#ifndef __frame
#define __frame

#include "defs.h"

keypool_t * KP_NewKeyPool( void );
void KP_Dump( keypool_t *kp );

void KP_GetNames( keypool_t *kp, u_list_t **_fnames, u_list_t **_csnames );

ipokey_t * KP_NewIpoKey( char *frame_name, char *coordsys_name, char *key_name, fp_t time );

void KP_InsertKey( keypool_t *kp, ipokey_t *key );
ipokey_t * KP_SearchKey( keypool_t *kp, char *frame_name, char *coordsys_name, char *key_name, fp_t time, timeSearch type );

bool_t KP_RemoveKey( keypool_t *kp, char *frame_name, char *coordsys_name, char *key_name, fp_t time, timeSearch type );

void KP_BeginIpoKey( keypool_t *kp, ipokey_t *key );
void KP_EndIpoKey( keypool_t *kp, ipokey_t *key );
void KP_SetIpoKeyMaster( ipokey_t *key, char *master_name );

void KP_WriteKeyPool( keypool_t *kp, char *name );
keypool_t * KP_ReadKeyPool( char *name );

#endif
