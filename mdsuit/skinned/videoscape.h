// r_videoscape.h

#ifndef __r_videoscape
#define __r_videoscape

#include "shared.h"
#include "defs.h"
#include "interfaces.h"

#if 0
typedef struct vsc_face_s
{
	struct vsc_face_s	*next;
	unsigned int	color;
	int		pointnum;
	int		p[8];		// variable sized
} vsc_face_t;

typedef struct vsc_model_s
{
	struct vsc_model_s	*next;
	int		facenum;
	vsc_face_t	*faces;
	int		pointnum;
	vec3d_t		p[8];		// variable sized
} vsc_model_t;
#endif

model_t*	VSC_NewModel( int pointnum );
void		VSC_FreeModel( model_t *model );
face_t*	VSC_NewFace( int pointnum );
void		VSC_FreeFace( face_t *face );

model_t*	VSC_LoadModel( char *file );


#endif
