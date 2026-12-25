// main.c

#include "interfaces.h"
#include "defs.h"
#include "state.h"

session_t	*g_session;

fp_t		rot_x = 0.0;
fp_t		rot_y = 0.0;
fp_t		rot_z = 0.0;


session_t * InitSession( void )
{
	session_t	*s;

	s = malloc( sizeof( session_t ) );
	memset( s, 0, sizeof( session_t ) );

	s->names = 1;
	s->cur_time = 0.0;
	s->start_time = 0.0;
	s->stop_time = 1.0;
	s->old_x = 0;
	s->old_y = 0;
	s->cur_latitude = 0.0;
	s->cur_longitude = 0.0;
	s->cur_yaw = 0.0;

	s->state = session_do_nothing;
	s->keywin_state = session_do_nothing;

	s->model_win_mode = modelwin_front;

	strcat( s->current_coordsys, "root" );
	strcat( s->root_coordsys, "root" );
//	strcat( s->current_frame, "base_frame" );
//	strcat( s->base_frame, "base_frame" );

	return s;
}

void Session_GenName( session_t *s, char *name )
{
	sprintf( name, "%d", s->names );
	s->names++;
}

void InitAxis( vec3d_t axis[3] )
{
	Vec3dInit( axis[0], 1, 0, 0 );
	Vec3dInit( axis[1], 0, 1, 0 );
	Vec3dInit( axis[2], 0, 0, 1 );
}

void DrawString( GLfloat x, GLfloat y, char *text )
{
	char		*p;
	
	glRasterPos2f( x, y );
	for ( p = text; *p ; p++ )
	{
		glutBitmapCharacter( GLUT_BITMAP_8_BY_13, (int)(*p) );
	}
}

void RedrawWindows( int which )
{
	if ( which & 1 )
		glutPostWindowRedisplay( g_session->model_win.glut_win );
	if ( which & 2 )
		glutPostWindowRedisplay( g_session->key_win.glut_win );
}



int main( int argc, char *argv[] )
{
	char		*in_coordsys_name;
	char		*in_frame_name;
	char		*out_discret_prefix;

	glutInit( &argc, argv );
	glutInitDisplayMode(GLUT_RGB|GLUT_DOUBLE);

	SetCmdArgs( argc, argv );

	in_coordsys_name = "coordsys.class";
	in_frame_name = "ipokey.class";
	out_discret_prefix = GetCmdOpt2( "-d" );

	g_session = InitSession();

	if ( !in_coordsys_name )
		Error( "Boned: can't load coordsys class '%s'\n", in_coordsys_name );
	if ( !in_frame_name )
		Error( "Boned: can't load frame class '%s'\n", in_frame_name );
	if ( !out_discret_prefix )
	{
		g_session->out_discret_prefix[0] = 0;
	}
	else
	{
		strcpy( g_session->out_discret_prefix, out_discret_prefix );
	}


	if ( !(g_session->md = M_ReadModel( in_coordsys_name ) ) )
		Error( "Boned: coordsys class load failed\n" );

	
	if ( !(g_session->kp = KP_ReadKeyPool( in_frame_name ) ) )
		Error( "Boned: frame class load failed\n" );
	
	LoadFrameInfo( g_session );

	if ( CheckCmdSwitch2( "--locked-model" ) )
	{
		g_session->model_is_locked = true;
		printf( "Boned: model is locked\n" );
	}
	else
	{
		g_session->model_is_locked = false;
	}

	if ( CheckCmdSwitch2( "--locked-frame" ) )
	{
		g_session->frame_is_locked = true;
		printf( "Boned: frame is locked\n" );
	}
	else
	{
		g_session->frame_is_locked = false;
	}

	
	
	sprintf( g_session->out_coordsys_name, "%s", in_coordsys_name );
	sprintf( g_session->out_frame_name, "%s", in_frame_name );

	ModelWin_Init();
	KeyWin_Init();
	
	glutMainLoop();
	return 0;
	
}
