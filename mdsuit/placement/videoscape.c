// r_videoscape.c

/*
  =============================================================================

  load videoScape objects from blender

  =============================================================================
*/


#include "videoscape.h"



/*
  ==============================
  VSC_NewFace

  ==============================
*/
face_t* VSC_NewFace( int pointnum )
{
	face_t	*f;
	int		size;

	size = (int)&((face_t *)0)->points[pointnum];
	f = (face_t *) NEWBYTES( size );

	return f;
}


/*
  ==============================
  VSC_FreeFace

  ==============================
*/
void VSC_FreeFace( face_t *face )
{
	FREE( face );
}

/*
  ==============================
  VSC_DumpModel

  ==============================
*/
void VSC_DumpModel( submd_t *m )
{
	printf( "VSC_DumpModel:\n" );
	printf( " vertices: %d\n", m->vertexnum );
	printf( " faces: %d\n", m->facenum );
}

/*
  ==============================
  NormalizeModel

  ==============================
*/
void Model_Normalize( submd_t *md )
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
}




/*
  ==============================
  NormalizeModel

  ==============================
*/
void VSC_Normalize( submd_t *md )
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
	
	Vec3dMA( center, 0.5, delta, min );
	
	// shift to origin and normalize
	for ( i = 0; i < md->vertexnum; i++ )
	{
		Vec3dSub( md->vertices[i], center, md->vertices[i] );
		Vec3dScale( md->vertices[i], 1.0/scale, md->vertices[i] );
	}
	
}



/*
  ==============================
  VSC_LoadModel

  ==============================
*/
submd_t * LoadSubModel( hobj_t *obj )
{
	int		i;
	int		num;
 	submd_t	*m;
	face_t	*f;
	tokenstream_t	*ts;
	
	hpair_t		*pair;

	m = NEWTYPE( submd_t );
	
	if ( !(pair = FindHPair( obj, "videoscape_path" ) ) )
		Error( "VSC_LoadModel: missing 'videoscape_path'\n" );
	strcpy( m->videoscape_path, pair->value );

	if ( !(pair = FindHPair( obj, "texcoord_path" ) ) )
		Error( "VSC_LoadModel: missing 'texcoord_path'\n" );
	strcpy( m->texcoord_path, pair->value );
	
	if ( pair = FindHPair( obj, "res_submd" ) )
	{
		strcpy( m->res_submd, pair->value );
	}

	//
	// load videoscape object
	//

	ts = BeginTokenStream( m->videoscape_path );
	if ( !ts )
		Error( "can't open videoscape model.\n" );
	
	GetToken( ts );
	if ( strcmp( ts->token, "3DG1" ) )
		goto model_error;

	GetToken( ts );
	num = atoi( ts->token );

	if ( num > 1024 )
		Error( "VSC_LoadModel: more than 1024 vertices\n" );


	m->vertexnum = num;

	//
	// read vertices ...
	//
	for ( i = 0; i < num; i++ )
	{
		GetToken( ts );
		m->vertices[i][0] = atof( ts->token );
		GetToken( ts );
		m->vertices[i][1] = atof( ts->token );
		GetToken( ts );
		m->vertices[i][2] = atof( ts->token );		
	}

	//
	// read faces ...
	//

	for(;;)
	{
//		if ( GetToken() == TOKEN_FAIL )
//			break;

		GetToken( ts );
		num = atoi( ts->token ); // facevertexnum

		if ( num == 0 )
			break;


//		printf( "%d ", num );
		f = VSC_NewFace( num );
		f->pointnum = num;
		for ( i = 0; i < num; i++ )
		{
			GetToken( ts );
			f->points[i].vertex = atoi( ts->token );
		}

		GetToken( ts ); // color
		f->color = strtol( &ts->token[2], NULL, 16 );
		
		// link to list
		f->next = m->faces;
		m->faces = f;
		m->facenum++;
	}

	EndTokenStream( ts );

	printf( "model ok.\n" );



	//
	// get other parameters
	//

	// submodel name
	if ( ! ( pair = FindHPair( obj, "name" ) ) )
		Error( "missing key 'name'\n" );
	strcpy( m->name, pair->value );

	// coordsys_name
	if ( ! ( pair = FindHPair( obj, "coordsys_name" ) ) )
		Error( "missing key 'coordsys_name'\n" );
	strcpy( m->coordsys_name, pair->value );

	// origin
	if ( ! ( pair = FindHPair( obj, "origin" ) ) )
		Error( "missing key 'origin'\n" );
	HPairCastToVec3d( m->origin, pair );

	// scale
	if ( ! ( pair = FindHPair( obj, "scale" ) ) )
		Error( "missing key 'scale'\n" );
	HPairCastToVec3d( m->scale, pair );

	// latitude
	if ( ! ( pair = FindHPair( obj, "latitude" ) ) )
		Error( "missing key 'latitude'\n" );
	HPairCastToFloat( &m->latitude, pair );

	// longitude
	if ( ! ( pair = FindHPair( obj, "longitude" ) ) )
		Error( "missing key 'longitude'\n" );
	HPairCastToFloat( &m->longitude, pair );

	// yaw
	if ( ! ( pair = FindHPair( obj, "yaw" ) ) )
		Error( "missing key 'yaw'\n" );
	HPairCastToFloat( &m->yaw, pair );
	
	//
	//normalize
	//	
	VSC_Normalize( m );

	return m;

model_error:
	Error( "parse error.\n" );
	return NULL;
}



/*
  ==============================
  LoadSubModelPool

  ==============================
*/
submdpool_t *	LoadSubModelPool( char *name )
{
	tokenstream_t		*ts;
	hobj_t		*root;
	hobj_t		*tmp;
	submdpool_t	*pool;
	hobj_search_iterator_t  iter;

	printf( "LoadSubModelPool:\n" );

	pool = NEWTYPE( submdpool_t );

	pool->submd_list = U_NewList();
	
	ts = BeginTokenStream( name );
	if ( !ts )
		Error( "LoadSubModelPool: can't open '%s'\n", name );
	root = ReadClass( ts );
	EndTokenStream( ts );

	//
	// read all submodels
	//
	InitClassSearchIterator( &iter, root, "submodel" );
	for ( ; ( tmp = SearchGetNextClass( &iter ) ) ; )
	{
		submd_t		*submd;

		submd = LoadSubModel( tmp );
		printf( " submodel '%s'\n", submd->name );
		U_ListInsertAtHead( pool->submd_list, submd );
	}

	return pool;
}

/*
  ==============================
  SaveSubModelPool
  
  ==============================
*/

hobj_t * CreateSubModelClass( submd_t *sm )
{
	hobj_t		*tmp;
	hpair_t		*p;
	char		tt[256];

	tmp = NewClass( "submodel", "none" );

	InsertHPair( tmp, NewHPair2( "string", "name", sm->name ) );
	InsertHPair( tmp, NewHPair2( "string", "coordsys_name", sm->coordsys_name ) );
	InsertHPair( tmp, NewHPair2( "string", "videoscape_path", sm->videoscape_path ) );
	InsertHPair( tmp, NewHPair2( "string", "texcoord_path", sm->texcoord_path ) );

	if ( sm->res_submd[0] != 0 )
	{
		InsertHPair( tmp, NewHPair2( "string", "res_submd", sm->res_submd ) );
	}
	
	// origin
	sprintf( tt, "%f %f %f", sm->origin[0], sm->origin[1], sm->origin[2] );
	InsertHPair( tmp, NewHPair2( "vec3d", "origin", tt ) );

	// scale
	sprintf( tt, "%f %f %f", sm->scale[0], sm->scale[1], sm->scale[2] );
	InsertHPair( tmp, NewHPair2( "vec3d", "scale", tt ) );

	// latitude
	sprintf( tt, "%f", sm->latitude );
	InsertHPair( tmp, NewHPair2( "float", "latitude", tt ) );
		     
	// longitude
	sprintf( tt, "%f", sm->longitude );
	InsertHPair( tmp, NewHPair2( "float", "longitude", tt ) );

	// yaw
	sprintf( tt, "%f", sm->yaw );
	InsertHPair( tmp, NewHPair2( "float", "yaw", tt ) );

	return tmp;
}

void SaveSubModelPool( submdpool_t *pool, char *name )
{
	FILE		*h;
	hobj_t		*root;
	submd_t		*submd;
	u_list_iter_t	iter;
	
	root = NewClass( "submodels", "submodels1" );

	U_ListIterInit( &iter, pool->submd_list );
	for ( ; ( submd = U_ListIterNext( &iter ) ) ; )
	{
		InsertClass( root, CreateSubModelClass( submd ) );
	}

	h = fopen( name, "w" );
	if ( !h )
	{
		printf( "SaveSubModelPool: can't open file\n" );
		return;
	}

	WriteClass( root, h );
	fclose( h );
}

/*
  ==============================
  SearchSubModel

  ==============================
*/
submd_t * SearchSubModel( submdpool_t *pool, char *name )
{
	submd_t		*submd;
	u_list_iter_t		iter;

	U_ListIterInit( &iter, pool->submd_list );
	for ( ; (submd = U_ListIterNext( &iter ) ) ; )
	{
		if ( !strcmp( submd->name, name ) )
			return submd;
	}
	
	return NULL;
}
