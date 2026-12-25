// gendkeys.c

#include "interfaces.h"
#include "shared.h"
#include "defs.h"
#include "state.h"

void GenDKeys( session_t *s, char *name )
{
	u_list_t	*fnames;
	u_list_t	*csnames;
	u_list_iter_t	iter, iter2;
	char		*fname, *csname;

	fp_t		start_time = 0.0;
	fp_t		stop_time = 1.0;
	fp_t		dt, t;
	int		i;
	int		stepnum = 64;

	coordsys_t	tmpcs;
	FILE		*h;

	KP_GetNames( s->kp, &fnames, &csnames );

	U_ListIterInit( &iter, fnames );
	for ( ; ( fname = U_ListIterNext( &iter ) ) ; )
		printf( "frame: %s\n", fname );

	U_ListIterInit( &iter, csnames );
	for ( ; ( csname = U_ListIterNext( &iter ) ) ; )
		printf( "coordsys: %s\n", csname );

	h = fopen( name, "w" );

	U_ListIterInit( &iter, fnames );
	for ( ; ( fname = U_ListIterNext( &iter ) ) ; )
	{
		U_ListIterInit( &iter2, csnames );
		for ( ; ( csname = U_ListIterNext( &iter2 ) ) ; )
		{
			// is there at least one frame/coordsys relation
			if ( !KP_SearchKey( s->kp, fname, csname, NULL, 0.0, time_ignore ) )
				continue;
			
			printf( "[%s:%s] :\n", fname, csname );
			fprintf( h, "move \"%s.%s\" {\n", fname, csname );
			fprintf( h, " %d\n", stepnum );

			dt = (stop_time-start_time)/(stepnum-1.0);
			t = start_time;
			
			strcpy( tmpcs.name, csname );

			for ( i = 0; i < stepnum; i++, t+=dt )
			{
				CalcIpo( NULL, s->kp, fname, &tmpcs, t );
				fprintf( h, " { %f %f %f %f %f %f }\n", tmpcs.origin[0], tmpcs.origin[1], tmpcs.origin[2],
					 tmpcs.latitude, tmpcs.longitude, tmpcs.yaw );
			}
			
			fprintf( h, "}\n" );
		}
	}

	fprintf( h, "end\n" );
	fclose( h );
}
