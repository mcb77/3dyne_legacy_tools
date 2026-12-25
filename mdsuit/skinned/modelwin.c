// modelwin.c

#include "interfaces.h"
#include "state.h"


typedef enum {
	modelwin_load_model,
	modelwin_load_texture,
	modelwin_save_model,
	modelwin_load_texcoords,
	modelwin_save_texcoords,
	modelwin_quit
} modelWinMenu;


void RefreshModelSelection( void )
{
	int			i;
	face_t		*f;

//	glClear( GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT );

	glMatrixMode( GL_MODELVIEW );
	glLoadIdentity();

	Matrix3SetupRotate( g_session->matrix, 
			    g_session->rot_x*DEG2RAD, 
			    g_session->rot_y*DEG2RAD, 
			    g_session->rot_z*DEG2RAD );

//	glRotatef( g_session->rot_x, 1.0, 0.0, 0.0);
//	glRotatef( g_session->rot_y, 0.0, 1.0, 0.0);
//	glRotatef( g_session->rot_z, 0.0, 0.0, 1.0);
      
	glColor3f( 1, 1, 1 );
	glPolygonMode( GL_FRONT, GL_FILL );
	for ( f = g_session->md->faces; f ; f=f->next )
	{
//		glColor3b( f->name&255, (f->name*99)&255, (f->name*9999)&255 );
		glLoadName( f->name );
		glBegin( GL_POLYGON );
		for ( i = 0; i < f->pointnum; i++ )
		{
			vec3d_t		tmp;
			Matrix3Vec3dRotate( tmp, g_session->md->vertices[f->points[i].vertex],
					    g_session->matrix );
//			glVertex3fv( g_session->md->vertices[f->points[i].vertex] );
			glVertex3fv( tmp );	
		}
		glEnd();
	}
	
	glFlush();
}


void ModelWin_Redraw( void )
{
	glClear( GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT );

	if ( !g_session )
		return;

	if ( g_session->md )
		RefreshModel();

	glFlush();
	glFinish();	
	glutSwapBuffers();
	usleep( 1000 );
}

void ModelWin_Reshape( int width, int height )
{
	g_session->modelwin_width = width;
	g_session->modelwin_height = height;

	glViewport( 0, 0, width, height );
}

void ModelWin_DeselectAllFaces( void )
{
	face_t		*f;

	for ( f = g_session->md->faces; f ; f=f->next )
	{
		f->is_selected = false;
	}
}

void ModelWin_ResetAllSelectedFaces( void )
{
	face_t		*f;

	for ( f = g_session->md->faces; f ; f=f->next )
	{
		if ( !f->is_selected )
			continue;

		InitialTexCoordProjection( f );
	}
}

void ModelWin_Key( unsigned char key, int x, int y )
{
	if ( key == 'f' )
	{
		// test projection
//		ProjectionTest( projection_from_front );
		UpdateWindows( 1 );
	}
	if ( key == 'b' )
	{
//		ProjectionTest( projection_from_back );
		UpdateWindows( 1 );
	}

	if ( key == 'd' )
	{
		ModelWin_DeselectAllFaces();
		UpdateWindows( 1+2 );
	}

	if ( key == 'r' )
	{
		ModelWin_ResetAllSelectedFaces();
		UpdateWindows( 1+2 );
	}

	if ( key == 'x' )
	{
		g_session->rot_x+=90.0;
		UpdateWindows( 1 );
	}
	if ( key == 'z' )
	{
		g_session->rot_x-=90.0;
		UpdateWindows( 1 );
	}

	if ( key == 'c' )
	{
		g_session->rot_y+=90.0;
		UpdateWindows( 1 );
	}
	if ( key == 'v' )
	{
		g_session->rot_y-=90.0;
		UpdateWindows( 1 );
	}

	if ( key == 'b' )
	{
		g_session->rot_z+=90.0;
		UpdateWindows( 1 );
	}
	if ( key == 'n' )
	{
		g_session->rot_z-=90.0;
		UpdateWindows( 1 );
	}


	if ( key == 'o' )
	{
		g_session->rot_x = 0.0;
		g_session->rot_y = 0.0;
		g_session->rot_z = 0.0;
		UpdateWindows( 1 );
	}

//	glutPostRedisplay();
}

void ModelWin_MousePress( int button, int state, int x, int y )
{
	printf( "%d, %d, %d, %d\n", button, state, x, y );

	if ( state == GLUT_DOWN )
	{
		if ( button == GLUT_MIDDLE_BUTTON )
		{
			// start rotate model
			g_session->state = session_do_rotate;

			// prevent jumps
			g_session->old_x = x;
			g_session->old_y = y;
		}

		if ( button == GLUT_LEFT_BUTTON )
		{
			face_t		*f;
			// select face
			
			f = Model_GetFaceForName( g_session->md, Selection( x, y, RefreshModelSelection ) );
			if ( f )
			{
				if ( f->is_selected == true )
				{
					f->is_selected = false;
				}
				else
				{
					f->is_selected = true;

					if ( !f->have_texcoord )
						InitialTexCoordProjection( f );
				}
			}
		}
	}

	if ( state == GLUT_UP )
	{
		if ( button == GLUT_MIDDLE_BUTTON )
		{
			// end rotate model
			g_session->state = session_do_nothing;
		}
	}

	UpdateWindows( 1+2 );
//	glutPostRedisplay();
}

void ModelWin_MouseMotion( int x, int y )
{
	printf( "%d %d\n", x, y );

	if ( g_session->state == session_do_rotate )
	{
		int	dx;
		int	dy;

		dx = x - g_session->old_x;
		dy = y - g_session->old_y;

		g_session->old_x = x;
		g_session->old_y = y;

		g_session->rot_x += (fp_t)(dx);
		g_session->rot_y += (fp_t)(-dy);
	}

//	glutPostRedisplay();
	UpdateWindows( 1 );
}

void ModelWin_Menu( int entry )
{
	printf( "entry: %d\n", entry );

	if ( entry == modelwin_quit )
	{
		exit(1);
	}

	if ( entry == modelwin_load_model )
	{
		g_session->md = VSC_LoadModel( "./vsc.obj" );
//		g_session->md = VSC_LoadModel( "/home/mcb/art/box3.obj" );
		VSC_DumpModel( g_session->md );	       
		Model_Normalize( g_session->md );
		Model_GenNormalVecs( g_session->md );
	}

	if ( entry == modelwin_load_texture )
	{
		printf( "modelwin: load texture.\n" );
		g_session->model_texobj = GLTEX_LoadTGA_Mipmap_RGB888( "./skin.tga" );	
//		g_session->model_texobj = GLTEX_LoadTGA_Mipmap_RGB888( "/home/mcb/art/skin.tga" );	
	}

	if ( entry == modelwin_save_texcoords )
	{
		Model_WriteTexCoords( g_session->md, "./test.tc" );
	}

	if ( entry == modelwin_load_texcoords )
	{
		Model_ReadTexCoords( g_session->md, "./test.tc" );
	}
}


void ModelWin_InitGL( void )
{
	glClearColor( 0.3, 0.3, 0.3, 1.0 );
	glClearDepth( 0 );

	glFrontFace( GL_CW );
	glCullFace( GL_BACK );
	glEnable( GL_CULL_FACE );

	glDepthFunc( GL_GREATER );
	glEnable( GL_DEPTH_TEST );	

	glMatrixMode( GL_PROJECTION );
	glLoadIdentity();
	glOrtho( -0.55, 0.55, -0.55, 0.55, 0.55, -0.55 );

	// setup light
	{

		GLfloat		light_position[] = { 1.0, 1.0, 5.0, 0.0 };

		GLfloat ambient[] = { 0.0, 0.0, 0.0, 1.0 };
		GLfloat diffuse[] = { 1.0, 1.0, 1.0, 1.0 };
		GLfloat lmodel_ambient[] = { 0.4, 0.4, 0.4, 1.0 };
		GLfloat local_view[] = { 0.0 };

		glLightfv(GL_LIGHT0, GL_AMBIENT, ambient);
		glLightfv(GL_LIGHT0, GL_DIFFUSE, diffuse);
		glLightfv( GL_LIGHT0, GL_POSITION, light_position );
		glLightModelfv(GL_LIGHT_MODEL_AMBIENT, lmodel_ambient);
		glLightModelfv(GL_LIGHT_MODEL_LOCAL_VIEWER, local_view);

		glEnable( GL_LIGHTING );
		glEnable( GL_LIGHT0 );
	}
}
    

void ModelWin_Init( void )
{
	glutInitWindowSize( 512, 512 );
	g_session->win_model = glutCreateWindow( "skinned - model" );
	glutSetCursor( GLUT_CURSOR_CROSSHAIR );
	glutDisplayFunc( ModelWin_Redraw );
	glutReshapeFunc( ModelWin_Reshape );
	glutKeyboardFunc( ModelWin_Key );
	glutMouseFunc( ModelWin_MousePress );
	glutMotionFunc( ModelWin_MouseMotion );

	ModelWin_InitGL();
	// menu1
	glutCreateMenu( ModelWin_Menu );
	glutAddMenuEntry( "load model", modelwin_load_model );
	glutAddMenuEntry( "load texture", modelwin_load_texture );
	glutAddMenuEntry( "load texcoords", modelwin_load_texcoords );
	glutAddMenuEntry( "save texcoords", modelwin_save_texcoords );
	glutAddMenuEntry( "quit", modelwin_quit );
	glutAttachMenu( GLUT_RIGHT_BUTTON );	
}
