// frame.c

#include "interfaces.h"
#include "shared.h"
#include "defs.h"

/*
  ==============================
  LoadFrameInfo

  ==============================
*/

void LoadFrameInfo( session_t *s )
{
	tokenstream_t	*ts;

	ts = BeginTokenStream( "frame_base" );
	if ( !ts )
		Error( "can't open file 'frame_base'\n" );
	GetToken(ts);
	strcpy( s->base_frame, ts->token );
	EndTokenStream( ts );
	printf( "frame_base: %s\n", s->base_frame );

	ts = BeginTokenStream( "frame_current" );
	if ( !ts )
		Error( "can't open file 'frame_current'\n" );
	GetToken( ts );
	strcpy( s->current_frame, ts->token );
	EndTokenStream( ts );
	printf( "frame_current: %s\n", s->current_frame );
	
	ts = BeginTokenStream( "frames_active" );
	if ( !ts )
		Error( "can't open file 'frames_active'\n" );
	s->active_frame_num = 0;
	for(;;)
	{
		GetToken(ts);
		if ( !strcmp( "end", ts->token ) )
			break;
		strcpy( s->active_frames[s->active_frame_num], ts->token );
		printf( "active_frame: %s\n", s->active_frames[s->active_frame_num] );
		s->active_frame_num++;
	}
}
