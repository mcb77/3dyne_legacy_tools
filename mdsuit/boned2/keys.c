// keys.c

#include "interfaces.h"
#include "shared.h"
#include "defs.h"

/*
  ==============================
  KP_NewKeyPool

  ==============================
*/
keypool_t * KP_NewKeyPool( void )
{
	keypool_t	*kp;

	kp = NEWTYPE( keypool_t );

	kp->key_list = U_NewList();
	
	return kp;
}

/*
  ==============================
  KP_Dump

  ==============================
*/
void KP_Dump( keypool_t *kp )
{
	ipokey_t	*key;
	u_list_iter_t	iter;

	U_ListIterInit( &iter, kp->key_list );
	for ( ; ( key = U_ListIterNext( &iter ) ) ; )
	{
		printf( "key: [%s] [%s] [%s] %f\n", key->frame_name, key->coordsys_name, key->key_name, key->ipo_time );
	}
}

/*
  ==============================
  KP_NewIpoKey

  ==============================
*/
ipokey_t * KP_NewIpoKey( char *frame_name, char *coordsys_name, char *key_name, fp_t time )
{
	ipokey_t	*key;

	key = NEWTYPE( ipokey_t );

	if ( frame_name )
		strcpy( key->frame_name, frame_name );
	if ( coordsys_name )
		strcpy( key->coordsys_name, coordsys_name );
	if ( key_name )
		strcpy( key->key_name, key_name );

	key->master_name[0] = 0;	// no master

	key->ipo_time = time;

	return key;
}

/*
  ==============================
  KP_GetNames

  ==============================
*/
void KP_GetNames( keypool_t *kp, u_list_t **_fnames, u_list_t **_csnames )
{
	u_list_t	*fnames;
	u_list_t	*csnames;
	u_list_iter_t	iter, iter2;
	ipokey_t	*ik;
	char		*fname;
	char		*csname;
	
	fnames = U_NewList();
	csnames = U_NewList();

	U_ListIterInit( &iter, kp->key_list );
	for ( ; ( ik = U_ListIterNext( &iter ) ) ; )
	{
		// frames
		U_ListIterInit( &iter2, fnames );
		for ( ; ( fname = U_ListIterNext( &iter2 ) ) ; )
		{
			if ( !strcmp( fname, ik->frame_name ) )
			{
				// frame already in list
				break;
			}
		}
		if ( !fname )
		{
			fname = malloc( strlen( ik->frame_name ) + 1 );
			strcpy( fname, ik->frame_name );
			U_ListInsertAtHead( fnames, fname );
		}

		// coordsys
		U_ListIterInit( &iter2, csnames );
		for ( ; ( csname = U_ListIterNext( &iter2 ) ) ; )
		{
			if ( !strcmp( csname, ik->coordsys_name ) )
			{
				// coordsys already in list 
				break;
			}
		}
		if ( !csname )
		{
			csname = malloc( strlen( ik->coordsys_name ) + 1 );
			strcpy( csname, ik->coordsys_name );
			U_ListInsertAtHead( csnames, csname );
		}				       
	}
	
	*_fnames = fnames;
	*_csnames = csnames;
}

/*
  ==============================
  KP_InsertKey

  ==============================
*/
void KP_InsertKey( keypool_t *kp, ipokey_t *key )
{
	U_ListInsertAtHead( kp->key_list, key );
}



/*
  ==============================
  KP_SearchKey

  ==============================
*/


ipokey_t * KP_SearchKey( keypool_t *kp, char *frame_name, char *coordsys_name, char *key_name, fp_t time, timeSearch type )
{
	u_list_iter_t		iter;
	ipokey_t		*key;

	ipokey_t		*best_key;
	fp_t			smallest_gap;

	U_ListIterInit( &iter, kp->key_list );

	best_key = NULL;
	smallest_gap = 1.0e9;

	for ( ; ( key = U_ListIterNext( &iter ) ); )
	{
		if ( frame_name )
		{
			if ( strcmp( frame_name, key->frame_name ) )
				continue;
		}

		if ( coordsys_name )
		{
			if ( strcmp( coordsys_name, key->coordsys_name ) )
				continue;
		}

		if ( key_name )
		{
			if ( strcmp( key_name, key->key_name ) )
				continue;
		}

		if ( type == time_ignore )
		{
			best_key = key;
		}

		if ( type == time_equal )
		{
			if ( key->ipo_time == time )
			{
				best_key = key;
				break;
			}
		}

		if ( type == time_nearest )
		{
			if ( fabs( key->ipo_time - time ) < smallest_gap )
			{
				best_key = key;
				smallest_gap = fabs( key->ipo_time - time );
			}
		}

		if ( type == time_nearest_greater )
		{
			if ( fabs( key->ipo_time - time ) < smallest_gap &&
			     ( key->ipo_time - time ) > 0.0 )
			{
				best_key = key;
				smallest_gap = fabs( key->ipo_time - time );
			}
		}

		if ( type == time_nearest_less )
		{
			if ( fabs( key->ipo_time - time ) < smallest_gap &&
			     ( key->ipo_time - time ) < 0.0 )
			{
				best_key = key;
				smallest_gap = fabs( key->ipo_time - time );
			}
		}		
	}

	return best_key;

}


bool_t KP_RemoveKey( keypool_t *kp, char *frame_name, char *coordsys_name, char *key_name, fp_t time, timeSearch type )
{
	u_list_iter_t		iter;
	ipokey_t		*key;

	ipokey_t		*best_key;
	fp_t			smallest_gap;

	U_ListIterInit( &iter, kp->key_list );

	best_key = NULL;
	smallest_gap = 1.0e9;

	for ( ; ( key = U_ListIterNext( &iter ) ); )
	{
		if ( frame_name )
		{
			if ( strcmp( frame_name, key->frame_name ) )
				continue;
		}

		if ( coordsys_name )
		{
			if ( strcmp( coordsys_name, key->coordsys_name ) )
				continue;
		}

		if ( key_name )
		{
			if ( strcmp( key_name, key->key_name ) )
				continue;
		}

		if ( type == time_ignore )
		{
			best_key = key;
		}

		if ( type == time_equal )
		{
			if ( key->ipo_time == time )
			{
				best_key = key;
				break;
			}
		}

		if ( type == time_nearest )
		{
			if ( fabs( key->ipo_time - time ) < smallest_gap )
			{
				best_key = key;
				smallest_gap = fabs( key->ipo_time - time );
			}
		}

		if ( type == time_nearest_greater )
		{
			if ( fabs( key->ipo_time - time ) < smallest_gap &&
			     ( key->ipo_time - time ) > 0.0 )
			{
				best_key = key;
				smallest_gap = fabs( key->ipo_time - time );
			}
		}

		if ( type == time_nearest_less )
		{
			if ( fabs( key->ipo_time - time ) < smallest_gap &&
			     ( key->ipo_time - time ) < 0.0 )
			{
				best_key = key;
				smallest_gap = fabs( key->ipo_time - time );
			}
		}		
	}


	if ( !best_key )
		return false;

	// remove from list
	U_ListIterInit( &iter, kp->key_list );

	for ( ; ( key = U_ListIterNext( &iter ) ); )
	{	
		if ( key == best_key )
		{
			U_ListIterRemoveGoNext( &iter );
			break;
		}
	}
	return true;
}


/*
  ==============================
  KP_BeginIpoKey

  ==============================
*/
void KP_BeginIpoKey( keypool_t *kp, ipokey_t *key )
{
	ipokey_t		*master;

	// if this key got a master
	// copy the parameters of the master

	master = KP_SearchKey( kp, key->frame_name, key->coordsys_name, key->master_name, 0.0, time_ignore );

	if ( !master )
	{
//		printf( "KP_BeginIpoKey: can't find master of this key\n" );
		return;
	}

//	printf( "KP_BeginIpoKey: key '%s' has master '%s'\n", key->key_name, master->key_name );

	key->latitude = master->latitude;
	key->longitude = master->longitude;
	key->yaw = master->yaw;
	Vec3dCopy( key->origin, master->origin );
}


/*
  ==============================
  KP_EndIpoKey

  ==============================
*/
void KP_EndIpoKey( keypool_t *kp, ipokey_t *key )
{
	ipokey_t	*master;

	// if this key got a master
	// copy the parameters back to the master

	master = KP_SearchKey( kp, key->frame_name, key->coordsys_name, key->master_name, 0.0, time_ignore );

	if ( !master )
	{
//		printf( "KP_BeginIpoKey: can't find master of this key\n" );
		return;
	}

	master->latitude = key->latitude;
	master->longitude = key->longitude;
	master->yaw = key->yaw;
	Vec3dCopy( master->origin, key->origin );
}

/*
  ==============================
  KP_SetIpoKeyMaster

  ==============================
*/
void KP_SetIpoKeyMaster( ipokey_t *key, char *master_name )
{
	strcpy( key->master_name, master_name );
}


/*
  ==============================
  KP_WriteKeyPool

  ==============================
*/
void KP_WriteKeyPool( keypool_t *kp, char *name )
{
	FILE		*h;
	hobj_t		*root;
	hobj_t		*tmp;
	hpair_t		*pair;
	u_list_iter_t	iter;
	ipokey_t	*key;
	char		tt[256];


	root = NewClass( "ipokeys", "ipokeys1" );

	U_ListIterInit( &iter, kp->key_list );
	for( ; ( key = U_ListIterNext( &iter ) ) ; )
	{
		tmp = NewClass( "ipokey", "none" );
		InsertClass( root, tmp );

		// frame_name
		pair = NewHPair2( "string", "frame_name", key->frame_name );
		InsertHPair( tmp, pair );

		// coordsys_name
		pair = NewHPair2( "string", "coordsys_name", key->coordsys_name );
		InsertHPair( tmp, pair );

		// key_name
		pair = NewHPair2( "string", "key_name", key->key_name );
		InsertHPair( tmp, pair );

		// master_key
		pair = NewHPair2( "string", "master_name", key->master_name );
		InsertHPair( tmp, pair );
		
		// ipo_time;
		sprintf( tt, "%f", key->ipo_time );
		pair = NewHPair2( "float", "ipo_time", tt );
		InsertHPair( tmp, pair );
		
		// latitude
		sprintf( tt, "%f", key->latitude );
		pair = NewHPair2( "float", "latitude", tt );
		InsertHPair( tmp, pair );

		// longitude
		sprintf( tt, "%f", key->longitude );
		pair = NewHPair2( "float", "longitude", tt );
		InsertHPair( tmp, pair );

		// yaw
		sprintf( tt, "%f", key->yaw );
		pair = NewHPair2( "float", "yaw", tt );
		InsertHPair( tmp, pair );

		// left_lon_char
		sprintf( tt, "%d", key->left_lon_char );
		pair = NewHPair2( "int", "left_lon_char", tt );
		InsertHPair( tmp, pair );

		// right_lon_char
		sprintf( tt, "%d", key->right_lon_char );
		pair = NewHPair2( "int", "right_lon_char", tt );
		InsertHPair( tmp, pair );

		// left_lat_char
		sprintf( tt, "%d", key->left_lat_char );
		pair = NewHPair2( "int", "left_lat_char", tt );
		InsertHPair( tmp, pair );

		// right_lat_char
		sprintf( tt, "%d", key->right_lat_char );
		pair = NewHPair2( "int", "right_lat_char", tt );
		InsertHPair( tmp, pair );

		// left_yaw_char
		sprintf( tt, "%d", key->left_yaw_char );
		pair = NewHPair2( "int", "left_yaw_char", tt );
		InsertHPair( tmp, pair );

		// right_yaw_char
		sprintf( tt, "%d", key->right_yaw_char );
		pair = NewHPair2( "int", "right_yaw_char", tt );
		InsertHPair( tmp, pair );

		// origin
		sprintf( tt, "%f %f %f", key->origin[0], key->origin[1], key->origin[2] );
		pair = NewHPair2( "vec3d", "origin", tt );
		InsertHPair( tmp, pair );
	}
	
	h = fopen( name, "w" );
	if ( !h )
	{
		printf( "KP_WriteKeyPool: can't open file\n" );
		return;
	}
	WriteClass( root, h );
	fclose( h );
}



keypool_t * KP_ReadKeyPool( char *name )
{
	tokenstream_t	*ts;
	hobj_t		*root;
	hobj_t		*tmp;
	keypool_t	*kp;
	hobj_search_iterator_t	iter;

	ts = BeginTokenStream( name );
	if ( !ts )
		Error( "KP_ReadKeyPool: can't open file\n" );
	root = ReadClass( ts );
	EndTokenStream( ts );

	kp = KP_NewKeyPool();

	InitClassSearchIterator( &iter, root, "ipokey" );
	for ( ; ( tmp = SearchGetNextClass( &iter ) ) ; )
	{
		hpair_t		*key_name;
		hpair_t		*coordsys_name;
		hpair_t		*frame_name;
		hpair_t		*ipo_time;
		hpair_t		*pair;
		
		ipokey_t	*ipokey;

		key_name = FindHPair( tmp, "key_name" );
		coordsys_name = FindHPair( tmp, "coordsys_name" );
		frame_name = FindHPair( tmp, "frame_name" );
		ipo_time = FindHPair( tmp, "ipo_time" );

		if ( !key_name || !coordsys_name || !frame_name || !ipo_time )
			Error( "KP_ReadKeyPool: missing hpairs\n" );

		ipokey = KP_NewIpoKey( frame_name->value, coordsys_name->value, key_name->value, 0.0 );
		KP_InsertKey( kp, ipokey );

		if ( !(pair = FindHPair( tmp, "master_name" ) ) )
			Error( "KP_ReadKeyPool: missing hpairs\n" );
		KP_SetIpoKeyMaster( ipokey, pair->value );

		HPairCastToFloat( &ipokey->ipo_time, ipo_time );

		if ( !(pair = FindHPair( tmp, "origin" )) )
			Error( "KP_ReadKeyPool: missing hpairs\n" );
		HPairCastToVec3d( ipokey->origin, pair );

		if ( !(pair = FindHPair( tmp, "latitude" ) ))
			Error( "KP_ReadKeyPool: missing hpairs\n" );
		HPairCastToFloat( &ipokey->latitude, pair );

		if ( !(pair = FindHPair( tmp, "longitude" ) ))
			Error( "KP_ReadKeyPool: missing hpairs\n" );
		HPairCastToFloat( &ipokey->longitude, pair );

		if ( !(pair = FindHPair( tmp, "yaw" ) ))
			Error( "KP_ReadKeyPool: missing hpairs\n" );
		HPairCastToFloat( &ipokey->yaw, pair );

		if ( !(pair = FindHPair( tmp, "right_yaw_char" ) ))
			Error( "KP_ReadKeyPool: missing hpairs\n" );
		HPairCastToInt( (int*)&ipokey->right_yaw_char, pair );

		if ( !(pair = FindHPair( tmp, "left_yaw_char" ) ))
			Error( "KP_ReadKeyPool: missing hpairs\n" );
		HPairCastToInt( (int*)&ipokey->left_yaw_char, pair );

		if ( !(pair = FindHPair( tmp, "right_lon_char" ) ))
			Error( "KP_ReadKeyPool: missing hpairs\n" );
		HPairCastToInt( (int*)&ipokey->right_lon_char, pair );

		if ( !(pair = FindHPair( tmp, "left_lon_char" ) ))
			Error( "KP_ReadKeyPool: missing hpairs\n" );
		HPairCastToInt( (int*)&ipokey->left_lon_char, pair );

		if ( !(pair = FindHPair( tmp, "right_lat_char" ) ))
			Error( "KP_ReadKeyPool: missing hpairs\n" );
		HPairCastToInt( (int*)&ipokey->right_lat_char, pair );

		if ( !(pair = FindHPair( tmp, "left_lat_char" ) ))
			Error( "KP_ReadKeyPool: missing hpairs\n" );
		HPairCastToInt( (int*)&ipokey->left_lat_char, pair );		
	}

	return kp;
}


