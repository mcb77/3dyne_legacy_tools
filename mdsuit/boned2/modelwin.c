// modelwin.h

#include "interfaces.h"
#include "shared.h"
#include "defs.h"
#include "state.h"

#define MAX_PICK_ENTRIES 4096
static void *s_pick_table[MAX_PICK_ENTRIES];
static int s_pick_count = 0;

static GLuint PickRegister( void *ptr )
{
	if ( s_pick_count < MAX_PICK_ENTRIES )
	{
		s_pick_table[s_pick_count] = ptr;
		return (GLuint)( ++s_pick_count );
	}
	return 0;
}

static void *PickResolve( int id )
{
	if ( id >= 1 && id <= s_pick_count )
		return s_pick_table[id - 1];
	return NULL;
}

void DrawAxis( vec3d_t origin, vec3d_t axis[3], fp_t scale, fp_t bright )
{
	vec3d_t		p2;

	glBegin( GL_LINES );
	glColor3f( bright, 0, 0 );
	Vec3dMA( p2, scale, axis[0], origin );
	glVertex3fv( origin );
	glVertex3fv( p2 );
	glColor3f( 0, bright, 0 );
	Vec3dMA( p2, scale, axis[1], origin );
	glVertex3fv( origin );
	glVertex3fv( p2 );
	glColor3f( 0, 0, bright );
	Vec3dMA( p2, scale, axis[2], origin );
	glVertex3fv( origin );
	glVertex3fv( p2 );
	glEnd();	
}

void CalcAxisPoint( vec3d_t out, vec3d_t in, vec3d_t axis[3] )
{
	out[0] = in[0]*axis[0][0] + in[1]*axis[1][0] + in[2]*axis[2][0];
	out[1] = in[0]*axis[0][1] + in[1]*axis[1][1] + in[2]*axis[2][1];
	out[2] = in[0]*axis[0][2] + in[1]*axis[1][2] + in[2]*axis[2][2];
}

void DrawCoordsysRecursive( model_t *md, coordsys_t *s, vec3d_t ref_origin, vec3d_t ref_axis[3], bool_t is_child )
{
	vec3d_t		tmp[3];
	vec3d_t		axis[3];

	vec3d_t		origin;		

	coordsys_t	*cs;
	model_iter_t	iter;

	CalcAxisPoint( origin, s->origin, ref_axis );

	Vec3dAdd( origin, origin, ref_origin );

	Matrix3SetupRotate( tmp, s->latitude*D2R, s->yaw*D2R, s->longitude*D2R );
	Matrix3Concat( axis, tmp, ref_axis );

	if ( g_session->model_win.in_selection_mode == false )
	{
		if ( is_child )
		{
			glColor3f( 1.0, 1.0, 1.0 );
			glBegin( GL_LINES );
			glVertex3fv( ref_origin );
			glVertex3fv( origin );
			glEnd();	
		}
		else
		{
			glColor3f( 0.5, 0.5, 0.5 );
			glBegin( GL_LINES );
			glVertex3fv( ref_origin );
			glVertex3fv( origin );
			glEnd();
		}
		
		if ( !strcmp( s->name, g_session->current_coordsys ) )
		{
			is_child = true;

			// current cs
			DrawAxis( origin, axis, 0.25, 1.0 );	

			glPointSize( 5.0 );
			glColor3f( 1.0, 0.5, 0.0 );
			glBegin( GL_POINTS );
			glVertex3fv( origin );
			glEnd();
		}
		else
		{
			glPointSize( 3.0 );
			glColor3f( 0.5, 0.5, 0.0 );
			glBegin( GL_POINTS );
			glVertex3fv( origin );
			glEnd();		
		}
	}
	else
	{
		// in selection mode
		glLoadName( PickRegister( s ) );
		glBegin( GL_POINTS );
		glVertex3fv( origin );
		glEnd();
	}


	// get all cs, which got coordsys 's' as parent
	M_CoordsysInitIter( &iter, md, NULL, s->name );
	for ( ; ( cs = M_CoordsysSearch( &iter ) ) ; )
	{       	
		DrawCoordsysRecursive( md, cs, origin, axis, is_child );			
	}
}


void DrawModel( model_t *md, vec3d_t origin, vec3d_t axis[3] )
{
	coordsys_t *s;
	model_iter_t	iter;

	if ( g_session->model_win.in_selection_mode )
	{
		s_pick_count = 0;
		printf( "DrawModel: in selection mode\n" );
	}

	M_CoordsysInitIter( &iter, md, g_session->root_coordsys, NULL );
	s = M_CoordsysSearch( &iter );

	if ( !s )
		Error( "DrawModel: odd, can't find root coordsys\n" );
	
	DrawCoordsysRecursive( md, s, origin, axis, false );
}


void SetupCoordsysRecursive( model_t *md, coordsys_t *s, keypool_t *kp, char *frame_name, fp_t ipo_time )
{
	coordsys_t	*cs;
	model_iter_t	iter;

	CalcIpo( md, kp, frame_name, s, ipo_time );

	M_CoordsysInitIter( &iter, md, NULL, s->name );
	for ( ; ( cs = M_CoordsysSearch( &iter ) ) ; )
	{
		SetupCoordsysRecursive( md, cs, kp, frame_name, ipo_time );		
	}	
}

void SetupModel( model_t *md, keypool_t *kp, char *frame_name, fp_t ipo_time )
{
	coordsys_t	*s;
	model_iter_t	iter;
	int		i;

	M_CoordsysInitIter( &iter, md, g_session->root_coordsys, NULL );
	s = M_CoordsysSearch( &iter );

	if ( !s )
		Error( "SetupModel: odd, can't find root coordsys\n" );
//	printf( "================================================================================\n" );

	// setup for all actvie_frames
	for ( i = 0; i < g_session->active_frame_num; i++ )
	{
		SetupCoordsysRecursive( md, s, kp, g_session->active_frames[i], ipo_time );
	}
}

void SetupModelDKeyList( model_t *md, char *frame_name )
{
	u_list_iter_t	iter;
	coordsys_t	*cs;

	U_ListIterInit( &iter, md->coordsys_list );
	for( ; ( cs = U_ListIterNext( &iter ) ); )
	{
		printf( "SetupModelDKeyList: %s, %s\n", frame_name, cs->set_by_frame );
		if ( frame_name[0] == '*' )
		{
			cs->dkey_list = U_NewList();	
			continue;
		}

		if ( strcmp( frame_name, cs->set_by_frame ) )
		{
			cs->dkey_list = NULL;
		}
		else
		{
			cs->dkey_list = U_NewList();
		}			       
	}
}

void FillModelDKeyList( model_t *md )
{
	u_list_iter_t	iter;
	coordsys_t	*cs;
	dkey_t		*dkey;

	U_ListIterInit( &iter, md->coordsys_list );
	for( ; ( cs = U_ListIterNext( &iter ) ); )
	{
		if ( !cs->dkey_list )
			continue;
		dkey = NEWTYPE( dkey_t );
		Vec3dCopy( dkey->origin, cs->origin );
		dkey->lat = cs->latitude;
		dkey->lon = cs->longitude;
		dkey->yaw = cs->yaw;
		U_ListInsertAtTail( cs->dkey_list, dkey );
	}
}

void WriteModelDKeyList( model_t *md, char *frame_name )
{
	u_list_iter_t	iter;
	u_list_iter_t	iter2;
	coordsys_t	*cs;
	dkey_t		*dkey;
	int		num;
	FILE		*h;
	hobj_t		*root;
	hpair_t		*pair;
	char		tt[256];
	char		prefix[256];

//	root = NewClass( "resource", "frame" );

	if ( frame_name[0] == '*' )
	{
		sprintf( tt, "frame.%s.asc", "for_placement_only" );
//		pair = NewHPair2( "string", "", "for_placement_only" );
	}	
	else
	{
		sprintf( tt, "frame.%s.asc", frame_name );
//		pair = NewHPair2( "string", "name", frame_name );
	}
//	InsertHPair( root, pair );

	printf( "WriteModelDKeyList: %s\n" ,tt );
	
	h = fopen( tt, "w" );
	
	U_ListIterInit( &iter, md->coordsys_list );
	for( ; ( cs = U_ListIterNext( &iter ) ); )
	{
		if ( !cs->dkey_list )
			continue;
		
		fprintf( h, "move {\n" );
		fprintf( h, "%s\n", cs->name );

		U_ListIterInit( &iter2, cs->dkey_list );
		for ( num = 0; ( dkey = U_ListIterNext( &iter2 ) ); num++ )
		{ /* just count keys */ }
		fprintf( h, "%d\n", num );

		U_ListIterInit( &iter2, cs->dkey_list );
		for ( num = 0; ( dkey = U_ListIterNext( &iter2 ) ); num++ )
		{
			fprintf( h, "{ %f %f %f %f %f %f }\n",
				 dkey->origin[0], dkey->origin[1], dkey->origin[2],
				 dkey->lat, dkey->lon, dkey->yaw );
		}
		fprintf( h, "}\n" );
	}	

	fprintf( h, "end\n" );
	fclose( h );

//	h = fopen( "frame.class", "w" );
//	WriteClass( root, h );
//	fclose( h );
}

void WriteSequence( fp_t start_time, fp_t stop_time, int stepnum, model_t *md, keypool_t *kp, char *frame_name )
{
	fp_t	dt;
	fp_t	t;
	int		i;
	char	tt[256];

	dt = (stop_time-start_time)/(stepnum-1.0);
	
	SetupModelDKeyList( md, frame_name );
	
	t = start_time;
	for ( i = 0; i < stepnum; i++, t+=dt )
	{
		SetupModel( md, kp, NULL, t );
		FillModelDKeyList( md );
	}

	WriteModelDKeyList( md, frame_name );	
}


/*
  ==================================================
  glut

  ==================================================
*/


void ModelWin_Redraw( void )
{
	vec3d_t		origin = { 0, 0, 0 };
	vec3d_t		axis[3] = { { 1.0,0.0,0 },
				 { 0.0,1.0,0 },
				 { 0,0,1 } };

	int		i;

	puts( "Redraw" );

	if ( g_session->model_win.in_selection_mode == false )
		glClear( GL_COLOR_BUFFER_BIT );
	else
		printf( "selection mode\n" );

//	printf( "latitude: %f, longitute: %f, yaw: %f\n", g_session->cur_latitude, g_session->cur_longitude, g_session->cur_yaw );
	
	SetupModel( g_session->md, g_session->kp, "base_frame", g_session->cur_time );

	if ( g_session->model_win.in_selection_mode == false )
	{
		glMatrixMode( GL_PROJECTION );
		glLoadIdentity();
	}

	glColor3f( 1, 1, 1 );

	DrawString( 0.0, 0.9, "Current Coordsys:" );
	DrawString( 0.1, 0.85, g_session->current_coordsys );

	DrawString( -0.9, 0.9, "Current Frame:" );
	DrawString( -0.8, 0.85, g_session->current_frame );
	
	DrawString( -0.9, 0.75, "Active Frames:" );
	for ( i = 0; i < g_session->active_frame_num; i++ )
	{
		DrawString( -0.8, 0.70-(i*0.05), g_session->active_frames[i] );
	}

	if ( g_session->model_win_mode == modelwin_front )
	{
		DrawString( -0.9, -0.9, "FRONT" );
		glRotatef( 0, 1, 0, 0 );
		glRotatef( 0, 0, 1, 0 );
		glRotatef( 0, 0, 0, 1 );
	}
	if ( g_session->model_win_mode == modelwin_left )
	{
		DrawString( -0.9, -0.9, "LEFT" );
		glRotatef( 0, 1, 0, 0 );
		glRotatef( -90, 0, 1, 0 );
		glRotatef( 0, 0, 0, 1 );
	}
	if ( g_session->model_win_mode == modelwin_top )
	{
		DrawString( -0.9, -0.9, "TOP" );
		glRotatef( -90, 1, 0, 0 );
		glRotatef( 0, 0, 1, 0 );
		glRotatef( 0, 0, 0, 1 );
	}

	DrawModel( g_session->md, origin, axis );

	glFlush();
	
	if ( g_session->model_win.in_selection_mode == false )
		glutSwapBuffers();
}

void ModelWin_Reshape( int width, int height )
{
	g_session->model_win.view_width = width;
	g_session->model_win.view_height = height;

	glViewport( 0, 0, width, height );
}


void ModelWin_KeyDown( unsigned char key, int x, int y )
{
	int		mod;

	mod = glutGetModifiers();
//	printf( "mod: %d\n", mod );


	if ( key == 27 )
	{
		// save work

		printf( "Boned: saving work ...\n" );
		M_WriteModel( g_session->md, g_session->out_coordsys_name );
		KP_WriteKeyPool( g_session->kp, g_session->out_frame_name );	

		exit( 0 );
	}

	if ( key == '\\' )
	{
		M_WriteModel( g_session->md, g_session->out_coordsys_name );
		KP_WriteKeyPool( g_session->kp, g_session->out_frame_name );	
		WriteSequence( 0.0, 1.0, 15, g_session->md, g_session->kp, "*" );
		CallPlacement();
	}

	if ( key == 'c' && !g_session->model_is_locked )
	{
		//
		// create as child of current
		//

		ipokey_t		*key;
		coordsys_t		*cs;
		coordsys_t		*csnew;
		model_iter_t		iter;
		char		tt[256];
		char		tt2[256];

		printf( "create CoordSys\n" );

		// coordsys name
		Session_GenName( g_session, tt );

		// ipokey name
		Session_GenName( g_session, tt2 );

		M_CoordsysInitIter( &iter, g_session->md, g_session->current_coordsys, NULL );
		cs = M_CoordsysSearch( &iter );

		if ( !cs )
		{
			printf( "ModelWin_KeyDown: no coordsys selected\n" );
		}
		else
		{
			csnew = M_NewCoordsys( tt, cs->name );
			M_CoordsysInsert( g_session->md, csnew );
			
			key = KP_NewIpoKey( "base_frame", tt, tt2, 0.0 );
			KP_InsertKey( g_session->kp, key );
			
			strcpy( g_session->current_coordsys, csnew->name );
		}
	}

	if ( key == 'p' && !g_session->model_is_locked )
	{
		//
		// create as parent of current
		//

		ipokey_t		*key;
		coordsys_t		*cs;
		coordsys_t		*parent;
		coordsys_t		*csnew;
		model_iter_t		iter;
		char		tt[256];
		char		tt2[256];

		printf( "create CoordSys\n" );

		Session_GenName( g_session, tt );
		Session_GenName( g_session, tt2 );
		
		M_CoordsysInitIter( &iter, g_session->md, g_session->current_coordsys, NULL );
		cs = M_CoordsysSearch( &iter );

		if ( !cs )
		{
			printf( "ModelWin_KeyDown: no coordsys selected\n" );
		}
		else
		{
			// get parent of current
			M_CoordsysInitIter( &iter, g_session->md, cs->parent, NULL );
			parent = M_CoordsysSearch( &iter );

			csnew = M_NewCoordsys( tt, parent->name );
			M_CoordsysInsert( g_session->md, csnew );
			
			strcpy( cs->parent, csnew->name );

			key = KP_NewIpoKey( "base_frame", tt, tt2, 0.0 );
			KP_InsertKey( g_session->kp, key );
			
			strcpy( g_session->current_coordsys, csnew->name );
		}		
	}

	

	if ( key == '1' )
	{
		g_session->model_win_mode = modelwin_front;
	}
	if ( key == '2' )
	{
		g_session->model_win_mode = modelwin_left;
	}
	if ( key == '3' )
	{
		g_session->model_win_mode = modelwin_top;
	}

#if 0
	if ( key == 's' )
	{
		M_WriteModel( g_session->md, "coordsys.class" );
		KP_WriteKeyPool( g_session->kp, "ipokey.class" );
	}

	if ( key == 'l' )
	{
		g_session->md = M_ReadModel( "coordsys.class" );
		g_session->kp = KP_ReadKeyPool( "ipokey.class" );
	}
#endif


	if ( key == 'w' )
	{
//		WriteSequence( 0.0, 1.0, 15, g_session->md, g_session->kp, g_session->current_frame );
		GenDKeys( g_session, "moves.asc" );
	}

	g_session->model_win.keytab[key] = true;

//	glutPostRedisplay();
	RedrawWindows( 1 );

}

void ModelWin_KeyUp( unsigned char key, int x, int y )
{
	g_session->model_win.keytab[key] = false;
}

void ModelWin_SpecialPress( int key, int x, int y )
{
	if ( key == GLUT_KEY_UP )
	{
//		CoordsysIterGoUp( &g_session->mdi );
	}

	if ( key == GLUT_KEY_DOWN )
	{
//		CoordsysIterGoDown( &g_session->mdi );
	}
	
	if ( key == GLUT_KEY_RIGHT )
	{
		coordsys_t	*cs;
		u_list_iter_t	iter;

		U_ListIterInit( &iter, g_session->md->coordsys_list );
		for ( ; ( cs = U_ListIterNext( &iter ) ) ; )
		{
			if ( !strcmp( cs->name, g_session->current_coordsys ) )
			{
				break;
			}
		}
		if ( cs )
		{
			cs = U_ListIterNext( &iter );
			if ( !cs )
			{
				U_ListIterToHead( &iter );
				cs = U_ListIterNext( &iter );
			}
		}
		if ( cs )
		{
			strcpy( g_session->current_coordsys, cs->name );
		}
		
	}

	if ( key == GLUT_KEY_LEFT )
	{
		coordsys_t	*cs;
		u_list_iter_t	iter;
		U_ListIterInit( &iter, g_session->md->coordsys_list );
		for ( ; ( cs = U_ListIterNext( &iter ) ) ; )
		{
			if ( !strcmp( cs->name, g_session->current_coordsys ) )
			{
				break;
			}
		}
		if ( cs )
		{
			cs = U_ListIterPrev( &iter );
			if ( !cs )
			{
				U_ListIterToTail( &iter );
				cs = U_ListIterPrev( &iter );
			}
		}
		if ( cs )
		{
			strcpy( g_session->current_coordsys, cs->name );
		}
	
	}
	
//	glutPostRedisplay(); 
	RedrawWindows( 1+2 );
}

void ModelWin_SelectionCallback( int name )
{
	coordsys_t	*cs;

	cs = (coordsys_t *)PickResolve( name );

	if ( cs )
	{
		strcpy( g_session->current_coordsys, cs->name );
		printf( "current coordsys: %s\n", cs->name );
	}
}

void ModelWin_MousePress( int button, int state, int x, int y )
{
	int		mod;

	mod = glutGetModifiers();
//	printf( "mod: %d\n", mod );

	g_session->old_x = x;
	g_session->old_y = y;

	if ( state == GLUT_DOWN )
	{
		if ( button == GLUT_LEFT_BUTTON )
		{
			g_session->state = session_do_axis; 

		}
				if ( button == GLUT_MIDDLE_BUTTON )
		{
			g_session->state = session_do_origin;
		}
		

		if ( button == GLUT_RIGHT_BUTTON )
		{
			if ( !Selection( &g_session->model_win, x, y, select_best_in_box, ModelWin_Redraw, ModelWin_SelectionCallback ) )
			{
				strcpy( g_session->current_coordsys, "none" );
			}
			RedrawWindows( 1+2 );
		}
	}

	if ( state == GLUT_UP )
	{
		if ( button == GLUT_LEFT_BUTTON )
		{
			g_session->state = session_do_nothing;
			

		}		

		if ( button == GLUT_MIDDLE_BUTTON )
		{
			g_session->state = session_do_nothing;
		}
	}

   
}

void ModelWin_MouseMotion( int x, int y )
{
	int		dx;
	int		dy;

	char		*coordsys_name;
	ipokey_t	*key;

	fp_t		lat;
	fp_t		lon;
	fp_t		yaw;

	vec3d_t		origin;

	dx = x - g_session->old_x;
	dy = y - g_session->old_y;

	g_session->old_x = x;
	g_session->old_y = y;

       
	// work on nearest key
	// to cur_time

	coordsys_name = g_session->current_coordsys;
	key = KP_SearchKey( g_session->kp, g_session->current_frame, coordsys_name, NULL, g_session->cur_time, time_nearest );
	if ( !key )
	{
		printf( "( no key )\n" );
		return;
	}

	KP_BeginIpoKey( g_session->kp, key );

	printf( "key: [%s] [%s] [%s] %f\n", key->frame_name, key->coordsys_name, key->key_name, key->ipo_time );

	lat = key->latitude;
	lon = key->longitude;
	yaw = key->yaw;
	Vec3dCopy( origin, key->origin );

	if ( g_session->state == session_do_axis )
	{
		if ( g_session->model_win.keytab[32] )
		{
			printf( "yaw\n" );
			yaw += dx;
			
			if ( yaw < -180.0 )
				yaw = -180;
			if ( yaw > 180.0 )
				yaw = 180.0;
		}
		else
		{	       	
			printf( "latitude, longitude\n" );
			lat += -dy;
			lon += dx;
			
			if ( lat < -90.0 )
				lat = -90.0;
			if ( lat > 90.0 )
				lat = 90.0;
			
			if ( lon < -180.0 )
				lon = -180.0;
			if ( lon > 180.0 )
				lon = 180.0;
		}	       
	}

	if ( g_session->state == session_do_origin )
	{

		if ( g_session->model_win.keytab[32] )
		{
			origin[2] += dx*0.002;
		}
		else
		{
			origin[0] += dx*0.002;
			origin[1] += -dy*0.002;
		}
	}

	if ( g_session->state == session_do_ipo )
	{	      

	}

	key->latitude = lat;
	key->longitude = lon;
	key->yaw = yaw;
	Vec3dCopy( key->origin, origin );

	KP_EndIpoKey( g_session->kp, key );

//	glutPostRedisplay();
	RedrawWindows( 1+2 );
}


void ModelWin_InitGL( void )
{
	glMatrixMode( GL_PROJECTION );
	glLoadIdentity();
	glOrtho( g_session->model_win.win_x1, g_session->model_win.win_x2,
		 g_session->model_win.win_y1, g_session->model_win.win_y2, 1.0, -1.0 );
	
	glMatrixMode( GL_MODELVIEW );
	glLoadIdentity();	
}

void ModelWin_Init( void )
{
	g_session->model_win.view_width = 512;
	g_session->model_win.view_height = 512;
	g_session->model_win.win_x1 = -1.0;
	g_session->model_win.win_x2 = 1.0;
	g_session->model_win.win_y1 = -1.0;
	g_session->model_win.win_y2 = 1.0;


	glutInitWindowSize( g_session->model_win.view_width, g_session->model_win.view_height );

	g_session->model_win.glut_win = glutCreateWindow( "boned - model" );	
	
	glutDisplayFunc( ModelWin_Redraw );
	glutReshapeFunc( ModelWin_Reshape );
	glutKeyboardFunc( ModelWin_KeyDown );
	glutKeyboardUpFunc( ModelWin_KeyUp );
	glutSpecialFunc( ModelWin_SpecialPress );
	glutMouseFunc( ModelWin_MousePress );
	glutMotionFunc( ModelWin_MouseMotion );
	
	ModelWin_InitGL();
}
