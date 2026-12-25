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

void DrawSubModels( submdpool_t *sp, char *coordsys_name, vec3d_t ref_origin, vec3d_t ref_axis[3] )
{
	int		i;
	face_t		*f;
	submd_t		*submd;
	vec3d_t		axis[3], tmpaxis[3];
	vec3d_t		tmp, tmp1, tmp2;
	u_list_iter_t		iter;



	U_ListIterInit( &iter, sp->submd_list );
	for ( ; (submd = U_ListIterNext( &iter ) ) ; )
	{
		if ( strcmp( submd->coordsys_name, coordsys_name ) )
			continue;

		Matrix3SetupRotate( axis, submd->latitude*D2R, submd->yaw*D2R, submd->longitude*D2R );
//		Matrix3Concat( axis, tmpaxis, ref_axis );

		if ( g_session->model_win.in_selection_mode == false )
		{
			// draw faces
			for ( f = submd->faces; f ; f=f->next )
			{
				if ( strcmp( g_session->current_submodel, submd->name ) )
				{
					glColor3f( 0.0, 0.4, 0.5 );
				}
				else
				{
					glColor3f( 1, 0, 0 );
				}
				glPolygonMode( GL_FRONT_AND_BACK, GL_LINE );		
				glBegin( GL_POLYGON );
				for ( i = 0; i < f->pointnum; i++ )
				{
					// local_scale
					tmp1[0] = submd->vertices[f->points[i].vertex][0] * submd->scale[0];
					tmp1[1] = submd->vertices[f->points[i].vertex][1] * submd->scale[1];
					tmp1[2] = submd->vertices[f->points[i].vertex][2] * submd->scale[2];
 				
					// local_rotate
					CalcAxisPoint( tmp2, tmp1, axis );

					// local_origin
					Vec3dAdd( tmp1, tmp2, submd->origin );
					
					// rotate
					CalcAxisPoint( tmp2, tmp1, ref_axis );
//					CalcAxisPoint( tmp2, tmp1, axis );
					
					// ref_origin
					Vec3dAdd( tmp2, tmp2, ref_origin );
					glVertex3fv( tmp2 );

				}
				glEnd();
			}
			
			// draw origin
			{
//				CalcAxisPoint( tmp2, submd->origin, axis );				
				CalcAxisPoint( tmp2, submd->origin, ref_axis );
				Vec3dAdd( tmp1, tmp2, ref_origin );
				Matrix3Concat( tmpaxis, axis, ref_axis );
				DrawAxis( tmp1, tmpaxis, 0.10, 1.0 );	
			}

		}
		else
		{
			if ( g_session->allow_submodel_selection )
			{
				GLuint pick_id = PickRegister( submd );
				// draw faces
				for ( f = submd->faces; f ; f=f->next )
				{
				// selection mode			
					
					glPolygonMode( GL_FRONT_AND_BACK, GL_LINE );
					glLoadName( pick_id );


				glBegin( GL_POLYGON );
				for ( i = 0; i < f->pointnum; i++ )
				{
					// local_scale
					tmp1[0] = submd->vertices[f->points[i].vertex][0] * submd->scale[0];
					tmp1[1] = submd->vertices[f->points[i].vertex][1] * submd->scale[1];
					tmp1[2] = submd->vertices[f->points[i].vertex][2] * submd->scale[2];
 				
					// local_rotate
					CalcAxisPoint( tmp2, tmp1, axis );

					// local_origin
					Vec3dAdd( tmp1, tmp2, submd->origin );
					
					// rotate
					CalcAxisPoint( tmp2, tmp1, ref_axis );
//					CalcAxisPoint( tmp2, tmp1, axis );
					
					// ref_origin
					Vec3dAdd( tmp2, tmp2, ref_origin );
					glVertex3fv( tmp2 );

				}
				glEnd();

				}
			}
		}		
	}
	
//	CalcAxisPoint( origin, s->origin, ref_axis );	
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

	DrawSubModels( g_session->sp, s->name, origin, axis );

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
		if ( g_session->allow_coordsys_selection )
		{
			// in selection mode
			glLoadName( PickRegister( s ) );
			glBegin( GL_POINTS );
			glVertex3fv( origin );
			glEnd();
		}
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


void SetupCoordsysRecursive( model_t *md, coordsys_t *s, dkeypool_t *kp, int step )
{
	coordsys_t	*cs;
	model_iter_t	iter;
	dkey_t		*key;

	key = DK_SearchDKey( kp, s->name, step );
	if ( !key )
		Error( "SetupCoordsysRecursive: no key for coordsys '%s' and step '%d'\n", s->name, step );

	s->latitude = key->latitude;
	s->longitude = key->longitude;
	s->yaw = key->yaw;
	Vec3dCopy( s->origin, key->origin );

	M_CoordsysInitIter( &iter, md, NULL, s->name );
	for ( ; ( cs = M_CoordsysSearch( &iter ) ) ; )
	{
		SetupCoordsysRecursive( md, cs, kp, step );		
	}	
}

void SetupModel( model_t *md, dkeypool_t *kp, int step )
{
	coordsys_t	*s;
	model_iter_t	iter;

	printf( "SetupModel: step %d\n", step );
	
	M_CoordsysInitIter( &iter, md, g_session->root_coordsys, NULL );
	s = M_CoordsysSearch( &iter );

	if ( !s )
		Error( "SetupModel: odd, can't find root coordsys\n" );
//	printf( "================================================================================\n" );
	SetupCoordsysRecursive( md, s, kp, step );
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


	puts( "Redraw" );

	if ( g_session->model_win.in_selection_mode == false )
		glClear( GL_COLOR_BUFFER_BIT );
	else
		printf( "selection mode\n" );
	
	SetupModel( g_session->md, g_session->kp, g_session->cur_step );

	if ( g_session->model_win.in_selection_mode == false )
	{
		glMatrixMode( GL_PROJECTION );
		glLoadIdentity();
	}

	glColor3f( 1, 1, 1 );

	DrawString( 0.0, 0.9, "Current Coordsys:" );
	DrawString( 0.1, 0.85, g_session->current_coordsys );
	DrawString( 0.0, 0.8, "Current Submodel:" );
	DrawString( 0.1, 0.75, g_session->current_submodel );


	if ( g_session->model_win_mode == modelwin_front )
	{
		DrawString( -0.9, 0.9, "FRONT" );
		glRotatef( 0, 1, 0, 0 );
		glRotatef( 0, 0, 1, 0 );
		glRotatef( 0, 0, 0, 1 );
	}
	if ( g_session->model_win_mode == modelwin_left )
	{
		DrawString( -0.9, 0.9, "LEFT" );
		glRotatef( 0, 1, 0, 0 );
		glRotatef( -90, 0, 1, 0 );
		glRotatef( 0, 0, 0, 1 );
	}
	if ( g_session->model_win_mode == modelwin_top )
	{
		DrawString( -0.9, 0.9, "TOP" );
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

		printf( "Placement: saving work ...\n" );
		SaveSubModelPool( g_session->sp, g_session->out_submodel_name );
		exit( 0 );
	}


	if ( key == 'w' )
	{
		SaveSubModelPool( g_session->sp, g_session->out_submodel_name );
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
		g_session->cur_step++;
		if ( g_session->cur_step >= g_session->kp->stepnum )
			g_session->cur_step = 0;
	}

	if ( key == GLUT_KEY_LEFT )
	{
		g_session->cur_step--;
		if ( g_session->cur_step < 0 )
			g_session->cur_step = g_session->kp->stepnum-1;		
	}
	
//	glutPostRedisplay(); 
	RedrawWindows( 1+2 );
}

void ModelWin_SelectionCallback( int name )
{
	if ( g_session->allow_coordsys_selection && g_session->allow_submodel_selection )
		Error( "ModelWin_SelectionCallback: odd, more than one type allowed for selection\n" );

	if ( g_session->allow_coordsys_selection )
	{
		coordsys_t	*cs;
		cs = (coordsys_t *)PickResolve( name );
		
		if ( cs )
		{
			strcpy( g_session->current_coordsys, cs->name );
			printf( "current coordsys: %s\n", cs->name );
		}
	}

	if ( g_session->allow_submodel_selection )
	{
		submd_t	*sm;
		sm = (submd_t *)PickResolve( name );
		
		if ( sm )
		{
			strcpy( g_session->current_submodel, sm->name );
			printf( "current submodel: %s\n", sm->name );
		}		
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
			if ( g_session->model_win.keytab['s'] )
			{
				g_session->state = session_do_scale; 
			}

			if ( g_session->model_win.keytab['d'] )
			{
				g_session->state = session_do_origin;
			}

			if ( g_session->model_win.keytab['f'] )
			{
				g_session->state = session_do_rotate;
			}
		}
		
		if ( button == GLUT_MIDDLE_BUTTON )
		{
			g_session->state = session_do_origin;
		}
		
		if ( button == GLUT_RIGHT_BUTTON )
		{
			if ( !Selection( &g_session->model_win, x, y, select_best_in_box, ModelWin_Redraw, ModelWin_SelectionCallback ) )
			{
				if ( g_session->allow_coordsys_selection )
					strcpy( g_session->current_coordsys, "none" );
				if ( g_session->allow_submodel_selection )
					strcpy( g_session->current_submodel, "none" );
			}
			else
			{
				submd_t		*submd;
				submd = SearchSubModel( g_session->sp, g_session->current_submodel );
				if ( submd )
					strcpy( g_session->current_coordsys, submd->coordsys_name );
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
	dkey_t	*key;
	submd_t		*submd;

	fp_t		lat;
	fp_t		lon;
	fp_t		yaw;

	vec3d_t		origin;

	dx = x - g_session->old_x;
	dy = y - g_session->old_y;

	g_session->old_x = x;
	g_session->old_y = y;

	//
	// find submd for current name
	//

	submd = SearchSubModel( g_session->sp, g_session->current_submodel );

	if ( submd )
	{

		if ( g_session->state == session_do_scale )
		{
			printf( "scale\n" );
			if ( g_session->model_win.keytab['r'] )
			{
				// scale x only
				submd->scale[0] += dx*0.01;
			}
			else if ( g_session->model_win.keytab['g'] )
			{
				// scale y only
				submd->scale[1] += dx*0.01;	
			}
			else if ( g_session->model_win.keytab['b'] )
			{
				// scale z only
				submd->scale[2] += dx*0.01;
			}
			else
			{
				// scale all
				submd->scale[0] += dx*0.01;
				submd->scale[1] += dx*0.01;
				submd->scale[2] += dx*0.01;
			}		     
		}
		
		if ( g_session->state == session_do_rotate )
		{
			printf( "rotate\n" );

			if ( g_session->model_win.keytab['r'] )
			{
				// latitude only
				submd->latitude += dx;
				if ( submd->latitude < -90.0 )
					submd->latitude = -90.0;
				if ( submd->latitude > 90.0 )
					submd->latitude = 90.0;
				
			}
			else if ( g_session->model_win.keytab['g'] )
			{
				// yaw only
				submd->yaw += dx;
				if ( submd->yaw < -180.0 )
					submd->yaw = -180.0;
				if ( submd->yaw > 180.0 )
					submd->yaw = 180.0;	
			}
			else if ( g_session->model_win.keytab['b'] )
			{
				// longitude only
				submd->longitude += dx;
				if ( submd->longitude < -180.0 )
					submd->longitude = -180.0;
				if ( submd->longitude > 180.0 )
					submd->longitude = 180.0;
			}
			else
			{
				if ( !g_session->model_win.keytab[32] )
				{
				// latitude and longitude
					submd->latitude += -dy;
					submd->longitude += dx;
					
					if ( submd->latitude < -90.0 )
						submd->latitude = -90.0;
					if ( submd->latitude > 90.0 )
						submd->latitude = 90.0;
					
					if ( submd->longitude < -180.0 )
						submd->longitude = -180.0;
					if ( submd->longitude > 180.0 )
						submd->longitude = 180.0;
				}
				else
				{
				// yaw
					submd->yaw += dx;
					
					if ( submd->yaw < -180.0 )
						submd->yaw = -180.0;
					if ( submd->yaw > 180.0 )
						submd->yaw = 180.0;
					
				}
			}
		}
		
		if ( g_session->state == session_do_origin )
		{
			printf( "origin\n" );
			if ( g_session->model_win.keytab['r'] )
			{
				submd->origin[0] += dx*0.01;	
			}
			else if ( g_session->model_win.keytab['b'] )
			{
				submd->origin[2] += dx*0.01;
			}
			else if ( g_session->model_win.keytab['g'] )
			{
				submd->origin[1] += dx*0.01;
			}
			else
			{
				if ( !g_session->model_win.keytab[32] )
				{
//				printf( "xy\n" );
				// x and y
					submd->origin[0] += dx*0.01;
					submd->origin[1] -= dy*0.01;
				}
				else
				{
//				printf( "z\n" );
				// z
					submd->origin[2] += dx*0.01;
				}
			}
		}
	}


#if 0       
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

#endif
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

//	glFrontFace( GL_CW );
//	glCullFace( GL_BACK );
//	glEnable( GL_CULL_FACE );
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

	g_session->model_win.glut_win = glutCreateWindow( "placement - model" );	
	
	glutDisplayFunc( ModelWin_Redraw );
	glutReshapeFunc( ModelWin_Reshape );
	glutKeyboardFunc( ModelWin_KeyDown );
	glutKeyboardUpFunc( ModelWin_KeyUp );
	glutSpecialFunc( ModelWin_SpecialPress );
	glutMouseFunc( ModelWin_MousePress );
	glutMotionFunc( ModelWin_MouseMotion );
	
	ModelWin_InitGL();
}
