// normalize.c

#include "interfaces.h"
#include "defs.h"
#include "model.h"

/*
  ==============================
  NormalizeModel

  ==============================
*/
void Model_Normalize( model_t *md )
{
	int		i;
	vec3d_t		min, max;
	vec3d_t		delta;
	vec3d_t		center;
	fp_t		scale;

	if ( !md )
		Error( "NormalizeModel: no model\n" );

	//
	// model bb
	//

	Vec3dInitBB( min, max, 999999.9 );
	for ( i = 0; i < md->vertexnum; i++ )
	{
		Vec3dAddToBB( min, max, md->vertices[i] );
	}
	printf( "model min: " );
	Vec3dPrint( min );
	printf( "model max: " );
	Vec3dPrint( max );

	Vec3dSub( delta, max, min );
	Vec3dPrint( delta );

	scale = 1.0;
	if ( delta[0] >= delta[1] && delta[0] >= delta[2] )
		scale = delta[0];
	else if ( delta[1] >= delta[0] && delta[1] >= delta[2] )
		scale = delta[1];
	else if ( delta[2] >= delta[0] && delta[2] >= delta[1] )
		scale = delta[2];
	
	printf( "normscale: %f\n", scale );

	Vec3dMA( center, 0.5, delta, min );
	
	// shift to origin and normalize
	for ( i = 0; i < md->vertexnum; i++ )
	{
		Vec3dSub( md->vertices[i], center, md->vertices[i] );
		Vec3dScale( md->vertices[i], 1.0/scale, md->vertices[i] );
		Vec3dPrint( md->vertices[i] );
	}
	
	md->normscale = scale;
	Vec3dCopy( md->normshift, center );
}



/*
  ==============================
  UnNormalizeModel

  ==============================
*/
void Model_UnNormalize( model_t *md )
{
	int		i;

	for ( i = 0; i < md->vertexnum; i++ )
	{
		Vec3dScale( md->vertices[i], md->normscale, md->vertices[i] );
		Vec3dAdd( md->vertices[i], md->normshift, md->vertices[i] );
	}

	md->normscale = 1.0;
	Vec3dInit( md->normshift, 0, 0, 0 );
}



/*
  ==============================
  GenNormalVecs

  ==============================
*/

void Model_GenNormalVecs( model_t *md )
{
	int		i;
	face_t		*f;

	for ( i = 0; i < md->vertexnum; i++ )
	{
		Vec3dInit( md->normals[i], 0, 0, 0 );
	}

	for ( f = md->faces; f ; f=f->next )
	{
		vec3d_t		v1, v2;
		vec3d_t		norm;
		
		if ( f->pointnum < 3 )
			Error( "Model_GenNormalVecs: face vertexnum < 3\n" );

		Vec3dSub( v1, md->vertices[f->points[1].vertex], md->vertices[f->points[0].vertex] );
		Vec3dSub( v2, md->vertices[f->points[2].vertex], md->vertices[f->points[0].vertex] );
		Vec3dCrossProduct( norm, v2, v1 );

		for ( i = 0; i < f->pointnum; i++ )
		{
			Vec3dAdd( md->normals[f->points[i].vertex], norm, md->normals[f->points[i].vertex] );
		}
	}

	for ( i = 0; i < md->vertexnum; i++ )
	{
		Vec3dUnify( md->normals[i] );
	}
}
