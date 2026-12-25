// model.h

#ifndef __model
#define __model

#include "defs.h"

void NormalizeModel( model_t *md );
void UnNormalizeModel( model_t *md );

face_t * Model_GetFaceForName( model_t *md, int name );
point_t * Model_GetPointForName( model_t *md, int name );

#endif
