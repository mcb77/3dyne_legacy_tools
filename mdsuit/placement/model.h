// model.h

#ifndef __model
#define __model

#include "interfaces.h"
#include "defs.h"

model_t *	M_NewModel( char *name );
coordsys_t * M_NewCoordsys( char *name, char *parent );

void M_CoordsysInsert( model_t *md, coordsys_t *cs );

void M_CoordsysInitIter( model_iter_t *iter, model_t *md, char *name, char *parent );
coordsys_t * M_CoordsysSearch( model_iter_t *iter );

void M_WriteModel( model_t *md, char *name );
model_t * M_ReadModel( char *name );

void M_WriteCurrentParameters( model_t *md, char *name );

//void CoordsysSetLatitude( model_t *md, fp_t angle );
//void CoordsysSetLongitude( model_t *md, fp_t angle );
//void CoordsysSetYaw( model_t *self, fp_t yaw );

//fp_t CoordsysGetLatitude( model_t *self );
//fp_t CoordsysGetLongitude( model_t *self );
//fp_t CoordsysGetYaw( model_t *self );

//void CoordsysSetOrigin( model_t *self, vec3d_t origin );
//void CoordsysGetOrigin( model_t *self, vec3d_t origin );




#endif
