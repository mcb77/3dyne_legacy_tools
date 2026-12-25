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
	s->cur_step = 1;
	s->old_x = 0;
	s->old_y = 0;
	s->cur_latitude = 0.0;
	s->cur_longitude = 0.0;
	s->cur_yaw = 0.0;

	s->state = session_do_nothing;

	s->allow_coordsys_selection = false;
	s->allow_submodel_selection = true;
	
	s->model_win_mode = modelwin_front;

	strcat( s->current_coordsys, "root" );
	strcat( s->root_coordsys, "root" );

#if 0
	s->md = M_NewModel( "model1" );
	{
		coordsys_t *root;
		
		root = M_NewCoordsys( "root", "none" );
		M_CoordsysInsert( s->md, root );
	}

	s->kp = KP_NewKeyPool();
	{
		ipokey_t	*key;

		key = KP_NewIpoKey( "base_frame", "root", "rootkey", 0.0 );
		KP_InsertKey( s->kp, key );
	}
#endif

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


void RedrawWindows( int which )
{
	if ( which & 1 )
		glutPostWindowRedisplay( g_session->model_win.glut_win );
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

void ProcessSignal( void )
{
	printf( "Placement: get a signal\n" );

	//
	// placement re-read the dkeys
	// and the coordsys on signal hup
	//

	if ( !(g_session->md = M_ReadModel( g_session->in_coordsys_name ) ) )
		Error( "Placement: coordsys class load failed\n" );
	if ( !(g_session->kp = DK_ReadDKeyPool( g_session->in_frame_name ) ) )
		Error( "Placement: frame load failed\n" );

	RedrawWindows( 1 );

	signal( SIGHUP, ProcessSignal );	
}

void RegisterProcess( void )
{
	pid_t		pid;
	FILE		*h;

	//
	// signal hup handler
	//
	signal( SIGHUP, ProcessSignal );
	
	//
	// pid for the public
	//

	pid = getpid();
	printf( "Placement: pid is %d\n", (int)pid );
	h = fopen( ".PID_of_placement", "w" );
	if ( !h )
	{
		printf( "RegisterProcess: can't write pid\n" );
	}
	fprintf( h, "%d\n", (int)pid );
	fclose( h );
}

void UnregisterProcess( void )
{
	
}

int main( int argc, char *argv[] )
{
	char		*in_coordsys_name;
	char		*in_frame_name;
	char		*in_submodel_name;

	RegisterProcess();

	glutInit( &argc, argv );
	glutInitDisplayMode(GLUT_RGB|GLUT_DOUBLE);

	SetCmdArgs( argc, argv );

	in_coordsys_name = GetCmdOpt2( "-c" );
	in_frame_name = GetCmdOpt2( "-f" );
	in_submodel_name = GetCmdOpt2( "-s" );

	if ( !in_coordsys_name )
		Error( "Placement: no coordsys class\n" );
	if ( !in_frame_name )
		Error( "Placement: no frame class\n" );	
	if ( !in_submodel_name )
		Error( "Placement: no submodel class\n" );

	g_session = InitSession();

	if ( !(g_session->md = M_ReadModel( in_coordsys_name ) ) )
		Error( "Placement: coordsys class load failed\n" );
	if ( !(g_session->kp = DK_ReadDKeyPool( in_frame_name ) ) )
		Error( "Placement: frame load failed\n" );
	if ( !(g_session->sp = LoadSubModelPool( in_submodel_name ) ) )
		Error( "Placement: submodel load failed\n" );

	strcpy( g_session->in_coordsys_name, in_coordsys_name );
	strcpy( g_session->in_frame_name, in_frame_name );
	sprintf( g_session->out_submodel_name, "%s", in_submodel_name );
	
	ModelWin_Init();
	
	glutMainLoop();
	return 0;
	
}
