// projection.c

#include "interfaces.h"
#include "state.h"

#include "projection.h"

#define PROJECTION_MAX_POINTS	( 1024 )

void ProjectionTest( projectionType type )
{	
	int		i;
	face_t		*f;
	vec3d_t		points[PROJECTION_MAX_POINTS];
	
	if ( !g_session->md )
		return;

	Matrix3SetupRotate( g_session->matrix, 
			    g_session->rot_x*DEG2RAD, 
			    g_session->rot_y*DEG2RAD, 
			    g_session->rot_z*DEG2RAD );
	

	for ( f = g_session->md->faces; f ; f=f->next )
	{
		for ( i = 0; i < f->pointnum; i++ )
		{
			Matrix3Vec3dRotate( points[i], g_session->md->vertices[f->points[i].vertex],
					    g_session->matrix );	
		}

		// back face cull
		{
			vec3d_t		v1, v2;
			vec3d_t		norm;
			
			Vec3dSub( v1, points[1], points[0] );
			Vec3dSub( v2, points[2], points[0] );
			Vec3dCrossProduct( norm, v2, v1 );
			if ( ( norm[2] < 0 && type == projection_from_front ) || 
			     ( norm[2] > 0 && type == projection_from_back ) )
			{
				f->have_texcoord = false;
			}
			else
			{
				f->have_texcoord = true;
			}			
		}

		if ( !f->have_texcoord )
		{       		
			continue;
		}

		for ( i = 0; i < f->pointnum; i++ )
		{
			f->points[i].texcoord[0] =  0.5+points[i][0];
			f->points[i].texcoord[1] =  0.5+ (points[i][1]);
		}
	}
}


void InitialTexCoordProjection( face_t *f )
{
	int		i;

	Matrix3SetupRotate( g_session->matrix, 
			    g_session->rot_x*DEG2RAD, 
			    g_session->rot_y*DEG2RAD, 
			    g_session->rot_z*DEG2RAD );


	for ( i = 0; i < f->pointnum; i++ )
	{
		vec3d_t		tmp;

		Matrix3Vec3dRotate( tmp, g_session->md->vertices[f->points[i].vertex],
				    g_session->matrix );

		f->points[i].texcoord[0] =  0.5+tmp[0];
		f->points[i].texcoord[1] =  1.0-(0.5+(tmp[1]));	
	}	

	f->have_texcoord = true;
}
