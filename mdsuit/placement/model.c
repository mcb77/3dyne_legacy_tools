// model.c

#include "model.h"

/*
  ==============================
  NewModel

  ==============================
*/

model_t * M_NewModel( char *name )
{
	model_t		*md;

	md = (model_t *) malloc( sizeof( model_t ) );
	memset( md, 0, sizeof( model_t ) );

	strcpy( md->name, name );
	md->coordsys_list = U_NewList();

	return md;     
}

/*
  ==============================
  NewCoordsys

  ==============================
*/
coordsys_t * M_NewCoordsys( char *name, char *parent )
{
	coordsys_t	*s;

	s = malloc( sizeof( coordsys_t ) );
	memset( s, 0, sizeof( coordsys_t ) );

	if ( name )
		strcpy( s->name, name );

	if ( parent )
		strcpy( s->parent, parent );

	return s;	
}



/*
  ==============================
  M_CoordsysInsert

  ==============================
*/
void M_CoordsysInsert( model_t *md, coordsys_t *cs )
{
	U_ListInsertAtHead( md->coordsys_list, cs );
}




/*
  ==============================
  M_CoordsysInitIter

  ==============================
*/
void M_CoordsysInitIter( model_iter_t *iter, model_t *md, char *name, char *parent )
{
	iter->md = md;
	U_ListIterInit( &iter->list_iter, md->coordsys_list );

	if ( name )
	{
		iter->search_name = true;
		strcpy( iter->name, name );
	}
	else
	{
		iter->search_name = false;
	}

	if ( parent )
	{
		iter->search_parent = true;
		strcpy( iter->parent, parent );
	}
	else
	{
		iter->search_parent = false;
	}
}


/*
  ==============================
  M_CoordsysSearch

  ==============================
*/

coordsys_t * M_CoordsysSearch( model_iter_t *iter )
{
	coordsys_t	*cs;

	for ( ; ( cs = U_ListIterNext( &iter->list_iter ) ) ; )
	{
		if ( iter->search_parent )
		{
			if ( strcmp( iter->parent, cs->parent ) )
				continue;
		}

		if ( iter->search_name )
		{
			if ( strcmp( iter->name, cs->name ) )
				continue;
		}
		
		return cs;
	}

	return NULL;
}


void M_WriteModel( model_t *md, char *name )
{
	FILE		*h;
	hobj_t		*root;
	hobj_t		*tmp;
	hpair_t		*pair;
	u_list_iter_t	iter;
	coordsys_t	*cs;
	char		tt[256];

	root = NewClass( "model", "model1" );

	U_ListIterInit( &iter, md->coordsys_list );
	for ( ; ( cs = U_ListIterNext( &iter ) ) ; )
	{
		tmp = NewClass( "coordsys", "none" );
		InsertClass( root, tmp );

		// name
		pair = NewHPair2( "string", "name", cs->name );
		InsertHPair( tmp, pair );

		// parent
		pair = NewHPair2( "string", "parent", cs->parent );
		InsertHPair( tmp, pair );
	}

	h = fopen( name, "w" );
	if ( !h )
	{
		printf( "M_WriteModel: can't open file\n" );
		return;
	}
	WriteClass( root, h );
	fclose( h );	
}


model_t * M_ReadModel( char *name )
{
	tokenstream_t	*ts;
	hobj_t		*root;
	hobj_t		*tmp;
	model_t		*md;
	hobj_search_iterator_t	clsiter;       

	printf( "M_ReadModel: %s\n", name );
	
	ts = BeginTokenStream( name );
	if ( !ts )
		Error( "M_ReadModel: can't open file\n" );
	root = ReadClass( ts );
	EndTokenStream( ts );

	md = M_NewModel( "model1" );
	InitClassSearchIterator( &clsiter, root, "coordsys" );
	
	for ( ; ( tmp = SearchGetNextClass( &clsiter ) ) ; )
	{
		hpair_t		*parent;
		hpair_t		*name;
		coordsys_t	*cs;

		parent = FindHPair( tmp, "parent" );
		name = FindHPair( tmp, "name" );

		if ( !parent || !name )
			Error( "M_ReadModel: missing hpairs\n" );

		cs = M_NewCoordsys( name->value, parent->value );
		M_CoordsysInsert( md, cs );
	}

	return md;
}


/*
  ==============================
  M_WriteCurrentParamters

  ==============================
*/
void M_WriteCurrentParameters( model_t *md, char *name )
{
	FILE		*h;
	hobj_t		*root;
	hobj_t		*tmp;
	hpair_t		*pair;
	u_list_iter_t	iter;
	coordsys_t	*cs;
	char		tt[256];

	root = NewClass( "model_parameter", "modeel_paramete1" );	

	U_ListIterInit( &iter, md->coordsys_list );
	for ( ; ( cs = U_ListIterNext( &iter ) ) ; )
	{
		tmp = NewClass( "parameter", "none" );	
		InsertClass( root, tmp );

		// coordsys_name
		pair = NewHPair2( "string", "coordsys_name", cs->name );
		InsertHPair( tmp, pair );

		// parameter

		// latitude
		sprintf( tt, "%f", cs->latitude );
		pair = NewHPair2( "float", "latitude", tt );
		InsertHPair( tmp, pair );

		// longitude
		sprintf( tt, "%f", cs->longitude );
		pair = NewHPair2( "float", "longitude", tt );
		InsertHPair( tmp, pair );

		// yaw
		sprintf( tt, "%f", cs->yaw );
		pair = NewHPair2( "float", "yaw", tt );
		InsertHPair( tmp, pair );

		// origin
		sprintf( tt, "%f %f %f", cs->origin[0], cs->origin[1], cs->origin[2] );
		pair = NewHPair2( "vec3d", "origin", tt );
		InsertHPair( tmp, pair );
	}

	h = fopen( name, "w" );
	if ( !h )
	{
		printf( "M_WriteCurrentParamters: can't open file\n" );
		return;
	}

	WriteClass( root, h );
	fclose( h );
}
