// keywin.c

#include "interfaces.h"
#include "defs.h"
#include "state.h"


void DrawIpoKey( ipokey_t *key )
{
	KP_BeginIpoKey( g_session->kp, key );

	// time

	if ( key->master_name[0] == 0 )
	{
		glBegin( GL_LINES );
		glColor3f( 0.5, 0.5, 0.5 );
		glVertex2f( key->ipo_time, -1.0 );
		glVertex2f( key->ipo_time, 1.0 );
		glEnd();
	}
	else
	{
		// slave key
		glBegin( GL_LINES );
		glColor3f( 0.3, 0.8, 0.3 );
		glVertex2f( key->ipo_time, -1.0 );
		glVertex2f( key->ipo_time, 1.0 );
		glEnd();		
	}
	
	glPointSize( 3.0 );

	// longitude
	glBegin( GL_POINTS );
	glColor3f( 0.0, 0.0, 1.0 );
	glVertex2f( key->ipo_time, key->longitude / 180.0 );
	glEnd();

	// latitude
	glBegin( GL_POINTS );
	glColor3f( 1.0, 0.0, 0.0 );
	glVertex2f( key->ipo_time, key->latitude / 180.0 );
	glEnd();

	// yaw
	glBegin( GL_POINTS );
	glColor3f( 0.0, 1.0, 0.0 );
	glVertex2f( key->ipo_time, key->yaw / 180.0 );
	glEnd();

	KP_EndIpoKey( g_session->kp, key );
}

void DrawIpoCurve( ipokey_t *k1, ipokey_t *k2 )
{
	vec2d_t		p1;
	vec2d_t		p2;
	curve_points_t	*cp;
	int		i;

	KP_BeginIpoKey( g_session->kp, k1 );
	KP_BeginIpoKey( g_session->kp, k1 );

	p1[0] = k1->ipo_time;
	p2[0] = k2->ipo_time;

	
	// latitude curve
	p1[1] = k1->latitude;
	p2[1] = k2->latitude;
	cp = CalcIpoCurve( p1, p2, k1->right_lat_char, k2->left_lat_char, 8 );
	glBegin( GL_LINE_STRIP );
	glColor3f( 1.0, 0.0, 0.0 );
	for ( i = 0; i < cp->pointnum; i++ )
	{
		glVertex2f( cp->p[i][0], cp->p[i][1] / 180.0 );
	}
	glEnd();	
	FreeCurvePoints( cp );

	// longitude curve
	p1[1] = k1->longitude;
	p2[1] = k2->longitude;
	cp = CalcIpoCurve( p1, p2, k1->right_lon_char, k2->left_lon_char, 8 );
	glBegin( GL_LINE_STRIP );
	glColor3f( 0.0, 0.0, 1.0 );
	for ( i = 0; i < cp->pointnum; i++ )
	{
		glVertex2f( cp->p[i][0], cp->p[i][1] / 180.0 );
	}
	glEnd();	
	FreeCurvePoints( cp );

	// yaw curve
	p1[1] = k1->yaw;
	p2[1] = k2->yaw;
	cp = CalcIpoCurve( p1, p2, k1->right_yaw_char, k2->left_yaw_char, 8 );
	glBegin( GL_LINE_STRIP );
	glColor3f( 0.0, 1.0, 0.0 );
	for ( i = 0; i < cp->pointnum; i++ )
	{
		glVertex2f( cp->p[i][0], cp->p[i][1] / 180.0 );
	}
	glEnd();	
	FreeCurvePoints( cp );
	      
	KP_EndIpoKey( g_session->kp, k1 );
	KP_EndIpoKey( g_session->kp, k2 );

}

void DrawIpoKeys( void )
{
	char		*coordsys_name;
	fp_t		time;
	ipokey_t	*key;
	ipokey_t		*prev_key;
	bool_t		no_keys;
	
	coordsys_name = g_session->current_coordsys;
	
	// search all ipokeys
	// for current coordsys
	// in time order

	no_keys = true;

	prev_key = NULL;
	time = -1;
	for ( ; ( key = KP_SearchKey( g_session->kp, g_session->current_frame, coordsys_name, NULL, time, time_nearest_greater ) ) ; )
	{
		DrawIpoKey( key );

		if ( prev_key )
		{
			DrawIpoCurve( prev_key, key );
		}

		time = key->ipo_time;
		prev_key = key;
		no_keys = false;
//		printf( "*" );
	}

	if ( no_keys )
	{
		char	tt[256];

		sprintf( tt, "No key for current frame '%s'", g_session->current_frame );
		glColor3f( 1.0, 0.7, 0.7 );
		DrawString( 0.0, 0.0, tt );
	}
}

ipokey_t *GetNearestIpoKey( void )
{
	ipokey_t	*key;
	char		*coordsys_name;

	coordsys_name = g_session->current_coordsys;
//	coordsys_name = CoordsysIterCurrentName( &g_session->mdi );
	key = KP_SearchKey( g_session->kp, g_session->current_frame, coordsys_name, NULL, g_session->cur_time, time_nearest );

	return key;
}

void DrawNearestIpoKey( void )
{
	ipokey_t	*key;

	key = GetNearestIpoKey();

	if ( key )
	{
		// time
		glBegin( GL_LINES );
		glColor3f( 0.8, 0.8, 0.0 );
		glVertex2f( key->ipo_time, -1.0 );
		glVertex2f( key->ipo_time, 1.0 );
		glEnd();
	}
}

void DrawCurrentTime( void )
{
	char		tt[256];

	sprintf( tt, "current time: %f", g_session->cur_time );

	glBegin( GL_LINES );
	glColor3f( 1.0, 0.5, 0.0 );
	glVertex2f( g_session->cur_time, -1.0 );
	glVertex2f( g_session->cur_time, 1.0 );
	glEnd();

	glBegin( GL_LINES );
	glColor3f( 0.0, 0.8, 1.0 );
	glVertex2f( g_session->start_time, -1.0 );
	glVertex2f( g_session->start_time, 1.0 );
	glEnd();

	glBegin( GL_LINES );
	glColor3f( 0.0, 0.3, 1.0 );
	glVertex2f( g_session->stop_time, -1.0 );
	glVertex2f( g_session->stop_time, 1.0 );
	glEnd();

	glColor3f( 1, 1, 1 );
	DrawString( 0.5, -0.9, tt );
}

/*
  ==================================================
  glut

  ==================================================
*/

void KeyWin_Redraw( void )
{
	char		*coordsys_name;
	ipokey_t	*key;

	glClear( GL_COLOR_BUFFER_BIT );

	// get current coordsys	

	DrawIpoKeys();
	DrawCurrentTime();

	DrawNearestIpoKey();

	glFlush();
	glutSwapBuffers();
}

void KeyWin_Reshape( int width, int height )
{
	g_session->key_win.view_width = width;
	g_session->key_win.view_height = height;
	
	glViewport( 0, 0, width, height );	
}

void KeyWin_KeyDown( unsigned char key, int x, int y )
{
	if ( key == 'k' && !g_session->frame_is_locked )
	{
		// create a new ipokey
		// at cur_time;
		// for current frame
		// and current coordsys

		ipokey_t	*key;
		coordsys_t	*cs;
		char		*coordsys_name;
		model_iter_t	iter;
		char	tt[256];

		coordsys_name = g_session->current_coordsys;
		
		// name for key
		Session_GenName( g_session, tt );
		key = KP_NewIpoKey( g_session->current_frame, coordsys_name, tt, g_session->cur_time );
		KP_InsertKey( g_session->kp, key );

		M_CoordsysInitIter( &iter, g_session->md, coordsys_name, NULL );
		cs = M_CoordsysSearch( &iter );
		if ( !cs )
		{
			printf( "KeyWin_KeyDown: no coordsys selected\n" );
		}
		else
		{
			GetCoordsys( cs, key );		// copy current coordsys parameters

			RedrawWindows( 1+2 );
		}
	}

	if ( key == 'm' && !g_session->frame_is_locked )
	{
		// create a new key
		// which get slave of 
		// of the current nearest

		ipokey_t	*master;
		ipokey_t	*slave;
		coordsys_t	*cs;
		char		*coordsys_name;
		model_iter_t	iter;
		char	tt[256];

		coordsys_name = g_session->current_coordsys;
		master = GetNearestIpoKey();

		// name for slave key
		Session_GenName( g_session, tt );
		slave = KP_NewIpoKey( g_session->current_frame, coordsys_name, tt, g_session->cur_time );
		KP_InsertKey( g_session->kp, slave );
		KP_SetIpoKeyMaster( slave, master->key_name );

		RedrawWindows( 1+2 );	       		
	}

	if ( key == 'q' && !g_session->frame_is_locked )
	{
		// delete nearest key
		ipokey_t	*key;
		coordsys_t	*cs;
		char		*coordsys_name;
		model_iter_t	iter;

		coordsys_name = g_session->current_coordsys;
//		coordsys_name = CoordsysIterCurrentName( &g_session->mdi );

		KP_RemoveKey( g_session->kp, g_session->current_frame, coordsys_name, NULL, g_session->cur_time, time_nearest );
		
		RedrawWindows( 1+2 );
	}

	if ( key == 's' )
	{
		// snap current to nearest key
		ipokey_t	*key;
		coordsys_t	*cs;
		char		*coordsys_name;
		model_iter_t	iter;

		printf( "snap to nearest key\n" );

		coordsys_name = g_session->current_coordsys;
		key = GetNearestIpoKey();

		g_session->cur_time = key->ipo_time;
		RedrawWindows( 2 );
	}

//	if ( key == '<

	if ( key == ',' )
	{
		// set start time
		g_session->start_time = g_session->cur_time;
	}

	if ( key == '.' )
	{
		// set stop time
		g_session->stop_time = g_session->cur_time;
	}

	if ( key == ')' )
	{
		if ( g_session->cur_time > g_session->stop_time )
		{
			g_session->cur_time = g_session->start_time;
		}
		else
		{
			g_session->cur_time+=0.02;
		}
		RedrawWindows( 1+2 );
	}

	if ( key == '(' )
	{
		if ( g_session->cur_time < g_session->start_time )
		{
			g_session->cur_time = g_session->stop_time;
		}
		else
		{
			g_session->cur_time-=0.02;
		}
		RedrawWindows( 1+2 );
	}


	g_session->key_win.keytab[key] = true;


	if ( g_session->key_win.keytab['h'] ||
	     g_session->key_win.keytab['v'] ||
	     g_session->key_win.keytab['l'] )
	{
		// set nearest key side to
		// ipo_h chracteristic
		
		ipokey_t	*nearest;
		bool_t		near_left;
		bool_t		near_right;

		ipoChar		ipochar;

		nearest = GetNearestIpoKey();

		near_left = false;
		near_right = false;

		if ( nearest->ipo_time < g_session->cur_time )
		{
			// near_right
			near_right = true;
		}
		
		if ( nearest->ipo_time > g_session->cur_time )
		{
			near_left = true;
		}

		if ( g_session->key_win.keytab['h'] )
			ipochar = ipo_h;
		if ( g_session->key_win.keytab['v'] )
			ipochar = ipo_v;
		if ( g_session->key_win.keytab['l'] )
			ipochar = ipo_l;
		
		if ( g_session->key_win.keytab['r'] )
		{
			if ( near_left )
			{
				nearest->left_lat_char = ipochar;
			}
			if ( near_right )
			{
				nearest->right_lat_char = ipochar;
			}
		}

		if ( g_session->key_win.keytab['g'] )
		{
			if ( near_left )
			{
				nearest->left_yaw_char = ipochar;
			}
			if ( near_right )
			{
				nearest->right_yaw_char = ipochar;
			}
		}

		if ( g_session->key_win.keytab['b'] )
		{
			if ( near_left )
			{
				nearest->left_lon_char = ipochar;
			}
			if ( near_right )
			{
				nearest->right_lon_char = ipochar;
			}
		}								
		RedrawWindows( 1+2 );
	}
}

void KeyWin_KeyUp( unsigned char key, int x, int y )
{
	g_session->key_win.keytab[key] = false;
}

void KeyWin_SpecialPress( int key, int x, int y )
{	

	if ( key == GLUT_KEY_RIGHT )
	{
		ipokey_t	*key;
		char		*coordsys_name;

		coordsys_name = g_session->current_coordsys;

		key = KP_SearchKey( g_session->kp, g_session->current_frame, coordsys_name, NULL, g_session->cur_time, time_nearest_greater );
		if ( key )
		{
			g_session->cur_time = key->ipo_time;
		}
	}

	if ( key == GLUT_KEY_LEFT ) 
	{ 
		ipokey_t	*key;
		char		*coordsys_name;

		coordsys_name = g_session->current_coordsys;

		key = KP_SearchKey( g_session->kp, g_session->current_frame, coordsys_name, NULL, g_session->cur_time, time_nearest_less );
		if ( key )
		{
			g_session->cur_time = key->ipo_time;
		}		
	}

	RedrawWindows( 1+2 );
}

void KeyWin_MousePress( int button, int state, int x, int y )
{
	if ( state == GLUT_DOWN )
	{
		if ( button == GLUT_LEFT_BUTTON )
		{
			g_session->keywin_state = session_do_cur_time;
		}

		if ( button == GLUT_MIDDLE_BUTTON )
		{
			g_session->keywin_state = session_do_parameter;
		}
	}

	if ( state == GLUT_UP )
	{
		if ( button == GLUT_LEFT_BUTTON )
		{
			g_session->keywin_state = session_do_nothing;
		}
		
		if ( button == GLUT_MIDDLE_BUTTON )
		{
			g_session->keywin_state = session_do_nothing;
		}
	}
}

void KeyWin_MouseMotion( int x, int y )
{
	if ( g_session->keywin_state == session_do_cur_time )
	{
		fp_t	old_time;

		old_time = g_session->cur_time;
		g_session->cur_time = x/((fp_t)(g_session->key_win.view_width));
#if 1
		if ( g_session->key_win.keytab['d'] )
		{
			// set nearest ipokey to cur_time
			ipokey_t	*nearest;

			nearest = GetNearestIpoKey();
			if ( nearest )
			{
				nearest->ipo_time = g_session->cur_time;
			}
		}

		if ( g_session->key_win.keytab['s'] )
		{
			// set the nearest ipokey of old_time
			// to cur_time
			ipokey_t	*nearest;
			char		*coordsys_name;
			
			coordsys_name = g_session->current_coordsys;
			nearest = KP_SearchKey( g_session->kp, g_session->current_frame, coordsys_name, NULL, old_time, time_nearest );
			if ( nearest )
			{
				nearest->ipo_time = g_session->cur_time;
			}
			
		}
#endif
	}

	if ( g_session->keywin_state == session_do_parameter )
	{
		fp_t		val;
		ipokey_t	*nearest;

		val = 1.0-y/(((fp_t)(g_session->key_win.view_height))*0.5);
		nearest = GetNearestIpoKey();
		
		if ( val < -1.0 )
			val = -1.0;
		if ( val > 1.0 )
			val = 1.0;

		if ( nearest )
		{

			if ( g_session->key_win.keytab['r'] )
			{
				// drag latitude
				if ( val < -0.5 )
					val = -0.5;
				if ( val > 0.5 )
					val = 0.5;
				nearest->latitude = val*180.0;
			}
			
			if ( g_session->key_win.keytab['g'] )
			{
				// drag yaw
				nearest->yaw = val*180.0;
			}

			if ( g_session->key_win.keytab['b'] )
			{
				// drag longitude
				nearest->longitude = val*180.0;
			}
		}
	}
	RedrawWindows( 1+2 );
}

void KeyWin_InitGL( void )
{
	glMatrixMode( GL_PROJECTION );
	glLoadIdentity();
	glOrtho( g_session->key_win.win_x1, g_session->key_win.win_x2,
		 g_session->key_win.win_y1, g_session->key_win.win_y2, 1.0, -1.0 );
		
	glMatrixMode( GL_MODELVIEW );
	glLoadIdentity();	
}

void KeyWin_Init( void )
{
	g_session->key_win.view_width = 512;
	g_session->key_win.view_height = 256;
	g_session->key_win.win_x1 = 0.0;
	g_session->key_win.win_x2 = 1.0;
	g_session->key_win.win_y1 = -1.0;
	g_session->key_win.win_y2 = 1.0;


	glutInitWindowSize( g_session->key_win.view_width, g_session->key_win.view_height );
	
	g_session->key_win.glut_win = glutCreateWindow( "boned - keys" );
	glutSetCursor( GLUT_CURSOR_CROSSHAIR );
	
	glutDisplayFunc( KeyWin_Redraw );
	glutReshapeFunc( KeyWin_Reshape );
	glutKeyboardFunc( KeyWin_KeyDown );
	glutKeyboardUpFunc( KeyWin_KeyUp );
	glutSpecialFunc( KeyWin_SpecialPress );
	glutMouseFunc( KeyWin_MousePress );
	glutMotionFunc( KeyWin_MouseMotion );

	KeyWin_InitGL();
}

