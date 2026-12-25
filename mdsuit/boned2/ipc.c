// ipc.c

#include "interfaces.h"

void CallPlacement( void )
{
	FILE	*h;
	int	pid;

	// try to get pid
	h = fopen( ".PID_of_placement", "r" );
	if ( !h )
	{
		printf( "CallPlacement: can't get pid of Placement\n" );
		return;
	}
	fscanf( h, "%d", &pid );
	fclose( h );

	printf( "CallPlacement: pid is %d\n", pid );

	if ( kill( pid, SIGHUP ) )
	{
		printf( "CallPlacement: call failed\n" );
	}
}
