// discret.c

#include "interfaces.h"
#include "shared.h"
#include "defs.h"


dkeypool_t * DK_ReadDKeyPool( char *base_name )
{
	int		i;
	tokenstream_t	*ts;
	dkeypool_t	*pool;
	dkey_t		*dkey;
	char		coordsys_name[32];

	printf( "DK_ReadDKeyPool:\n" );

	pool = NEWTYPE( dkeypool_t );
	pool->dkey_list = U_NewList();
	pool->stepnum = 15;

	ts = BeginTokenStream( base_name );
	if ( !ts )
		Error( "DK_ReadDKeyPool: can't open frame '%s'\n", base_name );
	
	for(;;)
	{
		GetToken( ts );
		printf( "%s\n", ts->token );

		if ( !strcmp( "end", ts->token ) )
			break;

		if ( strcmp( "move", ts->token ) )
			Error( "expect 'move'\n" );
		
		// skip '{'
		GetToken( ts );
		
		// coordsys name
		GetToken( ts );
		strcpy( coordsys_name, ts->token );

		// get step_num
		GetToken( ts );
		printf( "step_num %s\n", ts->token );

		for( i = 0;; i++)
		{
			GetToken( ts );
			if ( ts->token[0] == '}' )
				break;			

			dkey = NEWTYPE( dkey_t );

			strcpy( dkey->coordsys_name, coordsys_name );
			dkey->step = i;

			// skip '{'
//			GetToken( ts );
			if ( ts->token[0] != '{' )
				Error( "expected '{'\n" );

			// origin[0]
			GetToken( ts );
			dkey->origin[0] = atof( ts->token );

			// origin[1]
			GetToken( ts );
			dkey->origin[1] = atof( ts->token );

			// origin[2]
			GetToken( ts );
			dkey->origin[2] = atof( ts->token );

			// lat
			GetToken( ts );
			dkey->latitude = atof( ts->token );

			// lon
			GetToken( ts );
			dkey->longitude = atof( ts->token );
			    
			// yaw
			GetToken( ts );
			dkey->yaw = atof( ts->token );			

			// skip '}'
			GetToken( ts );
			if ( ts->token[0] != '}' )
				Error( "expected '}'\n" );

			U_ListInsertAtHead( pool->dkey_list, dkey );
		}
	}

	return pool;
}



/*
  ==============================
  LoadParameter

  ==============================
*/
dkey_t * DK_SearchDKey( dkeypool_t *kp, char *coordsys_name, int step )
{
	u_list_iter_t	iter;
	dkey_t		*key;

	// search dkey with 
	// coordsys_name and step

	U_ListIterInit( &iter, kp->dkey_list );
	for ( ; ( key = U_ListIterNext( &iter ) ) ; )
	{
		if ( !strcmp( key->coordsys_name, coordsys_name ) &&
		     key->step == step )
		{
			return key;
		}
	}
	return NULL;
}
