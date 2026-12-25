// move.c

#include <stdio.h>
#include <stdlib.h>
#include <math.h>

#include <lib_error.h>
#include <lib_math.h>
#include <lib_token.h>
#include <lib_hobj.h>

int main()
{
	tokenstream_t		*ts;
	hobj_t			*root;
	hobj_t			*obj;
     
	int		ofs;
	FILE		*h;

	int		i, j, step_num;

	printf( " ===== move - build move class and binary from boned asc output =====\n" );

	ts = BeginTokenStream( "moves.asc" );
	if ( !ts )
		Error( "can't open 'moves.asc'\n" );

	
	root = NewClass( "moves", "moves0" );

	h = fopen( "_moves.bin", "w" );
	ofs = 0;
	for(;;)
	{
		GetToken( ts );
		
		if ( !strcmp( "end", ts->token ) )
			break;
		if ( strcmp( "move", ts->token ) )
			Error( "expected keyword 'move'\n" );

		// get move name
		GetToken( ts );
		
		obj = NewClass( "move", ts->token );
		InsertClass( root, obj );

		EasyNewInt( obj, "ofs", ofs );
		
		// skip '{'
		GetToken( ts );
		if ( ts->token[0] != '{' )
			Error( "expected '{'\n" );

		// get step_num
		GetToken( ts );
		step_num = atoi( ts->token );

		EasyNewInt( obj, "step_num", step_num );

		// get step_num steps
		for ( i = 0; i < step_num; i++ )
		{
			// skip '{'
			GetToken( ts );
			if ( ts->token[0] != '{' )
				Error( "expected '{'\n" );

			// read parameters till '}'			
			for ( j = 0;; j++)
			{
				fp_t		f;

				GetToken( ts );
				if ( ts->token[0] == '}' )
					break;
				
				f = atof( ts->token );
				fwrite( &f, 4, 1, h );
				ofs+=4;
			}			
		}

		EasyNewInt( obj, "param_num", j );

		// skip '}'
		GetToken( ts );
		if ( ts->token[0] != '}' )
			Error( "expected '}'\n" );
	}

	EndTokenStream( ts );
	fclose( h );

	h = fopen( "_moves.class", "w" );
	if ( !h )
		Error( "can't open '_moves.class'\n" );

	WriteClass( root, h );
	fclose( h );
}
