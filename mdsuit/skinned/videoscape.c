// r_videoscape.c

/*
  =============================================================================

  load videoScape objects from blender

  =============================================================================
*/


#include "videoscape.h"

/*
  ==============================
  VSC_NewModel

  ==============================
*/

model_t*	VSC_NewModel( int pointnum )
{
	model_t	*m;
	int		size;

	if ( pointnum > 1024 )
		Error( "VSC_NewModel: vertexnum > 1024\n" );
	m = NEWTYPE( model_t );

	return m;
}


/*
  ==============================
  VSC_FreeModel

  ==============================
*/
void VSC_FreeModel( model_t *model )
{
	FREE( model );
}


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
void VSC_DumpModel( model_t *m )
{
	printf( "VSC_DumpModel:\n" );
	printf( " vertices: %d\n", m->vertexnum );
	printf( " faces: %d\n", m->facenum );
}


/*
  ==============================
  VSC_LoadModel

  ==============================
*/
model_t* VSC_LoadModel( char *file )
{
	int		i;
	int		num;
	int		names = 0;
	model_t	*m;
	face_t	*f;
	tokenstream_t	*ts;

	ts = BeginTokenStream( file );
	if ( !ts )
		Error( "can't open videoScape model.\n" );
	
	GetToken( ts );
	if ( strcmp( ts->token, "3DG1" ) )
		goto model_error;

	GetToken( ts );
	num = atoi( ts->token );
//	printf( "%d ", num );
	m = VSC_NewModel( num );
	m->vertexnum = num;

	m->normscale = 1.0;
	Vec3dInit( m->normshift, 0, 0, 0 );
	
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

	m->facenum = 0;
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
			f->points[i].name = names++;
		}

		GetToken( ts ); // color
		f->color = strtol( &ts->token[2], NULL, 16 );
		f->name = names++;
		f->vsc_num = m->facenum;

		// link to list
		f->next = m->faces;	       
		m->faces = f;
		m->facenum++;
	}

	EndTokenStream( ts );

	printf( "model ok.\n" );
	return m;

model_error:
	printf( "parse error.\n" );
	exit(-1);
}



/*
  ==============================
  Model_GetFaceForName

  ==============================
*/

face_t * Model_GetFaceForName( model_t *md, int name )
{
	face_t		*f;

	if ( name == -1 )
		return NULL;

	for ( f = md->faces; f ; f=f->next )
	{
		if ( f->name == name )
			return f;
	}

	return NULL;
}


/*
  ==============================
  Model_GetPointForName

  ==============================
*/

point_t * Model_GetPointForName( model_t *md, int name )
{
	int		i;
	face_t		*f;

	if ( name == -1 )
		return NULL;

	for ( f = md->faces; f ; f=f->next )
	{
		for ( i = 0; i < f->pointnum; i++ )
		{
			if ( f->points[i].name == name )
				return &f->points[i];
		}
	}
	
	return NULL;
}


/*
  ==============================
  Model_WriteTexCoords

  ==============================
*/

void Model_WriteTexCoords( model_t *md,  char *name )
{
	FILE		*h;
	face_t		*f;
	int		i, j;

	printf( "Model_WriteTexCoords:" );

	h = fopen( name, "w" );

	for ( j = 0; j < md->facenum; j++ )
	{

		for ( f = md->faces; f ; f=f->next )
		{
		
			if ( f->vsc_num != j )
				continue;
			
			fprintf( h, "%d\n", f->pointnum );

			if ( !f->have_texcoord )
			{

				for ( i = 0; i < f->pointnum; i++ )
				{
					fprintf( h, " 0.0 0.0\n" );
				}		
			}
			else
			{
				for ( i = 0; i < f->pointnum; i++ )
				{
					fprintf( h, " %f %f\n", f->points[i].texcoord[0], f->points[i].texcoord[1] );
				}
			}

			break;
		}
		if ( !f )
		{
			printf( "WARNING: missing face '%d'\n", j );
		}
	}
	fprintf( h, "end\n" );
	fclose( h );
}



/*
  ==============================
  Model_ReadTexCoords

  ==============================
*/

void Model_ReadTexCoords( model_t *md, char *name )
{
	int		j;
	tokenstream_t		*ts;

	printf( "Model_ReadTexCoords:\n" );

	ts = BeginTokenStream( name );
	if ( !ts )
		Error( "Model_ReadTexCoords: can't open file\n" );

	for( j = 0; j < md->facenum; j++ )
	{

		int		name;
		int		num, i;
		face_t		*f;

		GetToken( ts );
		if ( !strcmp( "end", ts->token ) )
			break;

		KeepToken( ts );

		for ( f = md->faces; f ; f=f->next )
		{
			if ( f->vsc_num != j )
				continue;

			f->have_texcoord = true;
			
			GetToken( ts );
			num = atoi( ts->token );

			printf( "num: %d\n", num );
			
			if ( f->pointnum != num )
			{
				printf( "face: %d, tc: %d\n", f->pointnum, num );
				Error( "Model_ReadTexCoords: pointnum check failed\n" );
			}
			
			f->have_texcoord = false;
			for ( i = 0; i < num; i++ )
			{
				GetToken( ts );
				f->points[i].texcoord[0] = atof( ts->token );
				if ( f->points[i].texcoord[0] != 0.0 )
					f->have_texcoord = true;
				GetToken( ts );
				f->points[i].texcoord[1] = atof( ts->token );
				if ( f->points[i].texcoord[1] != 0.0 )
					f->have_texcoord = true;
			}		      

			break;
		}

		if ( !f )
		{
			printf( "WARNING: missing tc of face '%d'\n", j );
		}
	}

	EndTokenStream( ts );
}
