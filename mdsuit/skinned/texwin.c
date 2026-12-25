// texwin.c

#include "interfaces.h"
#include "state.h"

typedef enum {
	texwin_load_texture,
	texwin_flip_h,
	texwin_flip_v,

	texwin_num
} texWinMenu;


void TexWin_Selection( void )
{
	int			i;
	face_t		*f;

	glMatrixMode( GL_MODELVIEW );
	glLoadIdentity();

	Matrix3SetupRotate( g_session->matrix, 
			    g_session->rot_x*DEG2RAD, 
			    g_session->rot_y*DEG2RAD, 
			    g_session->rot_z*DEG2RAD );

	if ( g_session->md )
	{
		for ( f = g_session->md->faces; f ; f=f->next )
		{
//			if ( !f->have_texcoord )
//				continue;
		
			if ( !f->is_selected )
				continue;
	
			for ( i = 0; i < f->pointnum; i++ )
			{
				glLoadName( f->points[i].name );
				glBegin( GL_POINTS );
				glVertex2f( -0.5+f->points[i].texcoord[0], -0.5+(1.0-f->points[i].texcoord[1]) );
				glEnd();
			}
		}
	}

	glFlush();
}

void TexWin_Flip( texWinMenu what )
{
	int		i;
	face_t		*f;

	if ( g_session->md )
	{
		for ( f = g_session->md->faces; f ; f=f->next )
		{
			if ( !f->have_texcoord )
				continue;
		
			if ( !f->is_selected )
				continue;
	
			for ( i = 0; i < f->pointnum; i++ )
			{
				if ( what == texwin_flip_h )
				{
					f->points[i].texcoord[1] = 1.0-f->points[i].texcoord[1];
				}
				
				if ( what == texwin_flip_v )
				{
					f->points[i].texcoord[0] = 1.0-f->points[i].texcoord[0];
				}
			}
		}
	}

	UpdateWindows( 2 );
}

void TexWin_Redraw( void )
{
	int			i;
	face_t		*f;
	
	printf( "TexWin_Redraw\n" );

	glClear( GL_COLOR_BUFFER_BIT );
	glDisable( GL_DEPTH_TEST );

	glMatrixMode( GL_MODELVIEW );
	glLoadIdentity();

	// draw texture

	if ( g_session->tex_texobj != -1 )
	{
		glEnable( GL_TEXTURE_2D );
		glBindTexture( GL_TEXTURE_2D, g_session->tex_texobj );
		glPolygonMode( GL_FRONT, GL_FILL );
//		glDisable( GL_CULL_FACE );
		glColor3f( 1, 1, 1 );

		glBegin( GL_POLYGON );
		glTexCoord2f( 0.0, 1.0 );
		glVertex2f( -0.5, -0.5 );
		
		glTexCoord2f( 0.0, 0.0 );
		glVertex2f( -0.5, 0.5 );
		
		glTexCoord2f( 1.0, 0.0 );
		glVertex2f( 0.5, 0.5 );

		glTexCoord2f( 1.0, 1.0 );
		glVertex2f( 0.5, -0.5 );
		glEnd();

		glDisable( GL_TEXTURE_2D );
	}

	// draw face projections


	glPolygonMode( GL_FRONT, GL_LINE );

	if ( g_session->md )
	{
		for ( f = g_session->md->faces; f ; f=f->next )
		{
			if ( !f->have_texcoord )
				continue;
			if ( !f->is_selected )
				continue;

			glColor3f( 1, 1, 1 );
			glBegin( GL_LINE_LOOP );
			for ( i = 0; i < f->pointnum; i++ )
			{
				Vec2dPrint( f->points[i].texcoord );
				glVertex2f( -0.5+f->points[i].texcoord[0], -0.5+(1.0-f->points[i].texcoord[1]) );
			}
			glEnd();

			glColor3f( 1, 0, 0 );
			glPointSize( 3.0 );
			for ( i = 0; i < f->pointnum; i++ )
			{
				glBegin( GL_POINTS );

				if ( f->points[i].is_selected == true )
				{
					glColor3f( 1.0, 1.0, 0.0 );
				}
				else
				{
					glColor3f( 1.0, 0.0, 0.0 );
				}

				glVertex2f( -0.5+f->points[i].texcoord[0], -0.5+(1.0-f->points[i].texcoord[1]) );
				glEnd();
			}
		}
	}

	
	glFlush();
        glFinish();
        glutSwapBuffers();
        usleep( 1000 );
}

void TexWin_Reshape( int width, int height )
{
	g_session->texwin_width = width;
	g_session->texwin_height = height;

	glViewport( 0, 0, width, height );
}

void TexWin_Key( unsigned char key, int x, int y )
{
	if ( key == 'a' )
	{
		// invert selection
		face_t		*f;
		int		i;

		for ( f = g_session->md->faces ; f ; f=f->next )
		{
			if ( !f->have_texcoord )
				continue;
			if ( !f->is_selected )
				continue;

			for ( i = 0; i < f->pointnum; i++ )
			{
				if ( f->points[i].is_selected == false )
				{
					f->points[i].is_selected = true;
				}
				else
				{
					f->points[i].is_selected = false;
				}
			}
		}
	}

	UpdateWindows( 2 );	
}

void TexWin_ActionSelection( int name )
{
	point_t		*p;
	
	p = Model_GetPointForName( g_session->md, name );
	if ( p->is_selected == false )
	{
		p->is_selected = true;
	}
	else
	{
		p->is_selected = false;
	}
}

void TexWin_MousePress( int button, int state, int x, int y )
{
//	glutPostRedisplay();

	g_session->texwin_old_x = x;
	g_session->texwin_old_y = y;


	g_session->texwin_mod = glutGetModifiers();
	printf( "mod: %d\n", g_session->texwin_mod );

	if ( state == GLUT_DOWN )
	{
		if ( button == GLUT_LEFT_BUTTON )
		{

			if (!( g_session->texwin_mod & GLUT_ACTIVE_SHIFT) )
			{
				// if no shift is pressed durin selection the old selection got unselected
				face_t		*f;
				int		i;
				for ( f = g_session->md->faces; f ; f=f->next )
				{
					if ( !f->have_texcoord )
						continue;
					if ( !f->is_selected )
						continue;
					
					for ( i = 0; i < f->pointnum; i++ )
					{
						f->points[i].is_selected = false;
					}
				}
			}
			
			SelectionForAll( x, y, TexWin_Selection, TexWin_ActionSelection );
		}

		if ( button == GLUT_MIDDLE_BUTTON )
		{
			g_session->tex_state = session_do_move_all_selected_faces;
		}
	}

	if ( state == GLUT_UP )
	{
		if ( button == GLUT_LEFT_BUTTON )
		{
			// unselect 
			
			face_t		*f;
			int		i;

#if 0			
			for ( f = g_session->md->faces; f ; f=f->next )
			{
				for ( i = 0; i < f->pointnum; i++ )
				{
					point_t		*p;
					p = &f->points[i];
					
					p->is_selected = false;
				}
			}
#endif
			g_session->tex_state = session_do_nothing;
		}

		if ( button == GLUT_MIDDLE_BUTTON )
		{			
			g_session->tex_state = session_do_nothing;
		}
	}
	
	UpdateWindows( 2 );
}

void TexWin_MouseCoordToTexCoord( vec2d_t tc, int x, int y )
{
	fp_t		xx, yy;

	xx = (fp_t)(x);
	yy = (fp_t)(y);

	xx/=(fp_t)(g_session->texwin_width);
	yy/=(fp_t)(g_session->texwin_height);

	xx*=1.1;
	yy*=1.1;

	tc[0] = xx - 0.05;
	tc[1] = yy - 0.05;
}

void TexWin_MouseCoordAddToTexCoord( vec2d_t tc, int x, int y )
{
	fp_t		xx, yy;

	xx = (fp_t)(x);
	yy = (fp_t)(y);


	xx/=(fp_t)(g_session->texwin_width);
	yy/=(fp_t)(g_session->texwin_height);

	xx*=1.1;
	yy*=1.1;

	tc[0] += xx;
	tc[1] += yy;
}

void TexWin_MouseMotion( int x, int y )
{
	int			dx;
	int			dy;

	dx = x-g_session->texwin_old_x;
	dy = y-g_session->texwin_old_y;

	g_session->texwin_old_x = x;
	g_session->texwin_old_y = y;

	printf( "mod: %d\n", g_session->texwin_mod );

	if ( g_session->tex_state == session_do_move )
	{
		face_t		*f;
		int		i;

		for ( f = g_session->md->faces; f ; f=f->next )
		{
			for ( i = 0; i < f->pointnum; i++ )
			{
				point_t		*p;
				p = &f->points[i];

				if ( p->is_selected == true )
				{
					TexWin_MouseCoordToTexCoord( p->texcoord, x, y );
				}
			}
		}
	}

	if ( g_session->tex_state == session_do_move_all_selected_faces )
	{
		face_t		*f;
		int		i;

		for ( f = g_session->md->faces; f ; f=f->next )
		{
			if ( !f->have_texcoord )
				continue;
			
			if ( !f->is_selected )
				continue;
	
			for ( i = 0; i < f->pointnum; i++ )
			{
				if ( f->points[i].is_selected == true )
				{
					TexWin_MouseCoordAddToTexCoord( f->points[i].texcoord, dx, dy );
				}
			}
		}
	}

	UpdateWindows( 1+2 );
}

void TexWin_Menu( int entry )
{
	printf( "TexWin entry: %d\n", entry );

	if ( entry == texwin_load_texture )
	{
		printf( "texwin: load texture.\n" );
//		g_session->tex_texobj = GLTEX_LoadTGA_Mipmap_RGB888( "./test.tga" );
		g_session->tex_texobj = GLTEX_LoadTGA_Mipmap_RGB888( "./skin.tga" );
	}
	if ( entry == texwin_flip_h )
	{
		TexWin_Flip( texwin_flip_h );
	}
	if ( entry == texwin_flip_v )
	{
		TexWin_Flip( texwin_flip_v );
	}
}

void TexWin_InitGL( void )
{
	glClearColor( 0.3, 0.3, 0.3, 1.0 );
	glClearDepth( 0 );

	glFrontFace( GL_CW );
	glCullFace( GL_BACK );
	glEnable( GL_CULL_FACE );

//	glDepthFunc( GL_GREATER );
//	glEnable( GL_DEPTH_TEST );

	glMatrixMode( GL_PROJECTION );
	glLoadIdentity();
	glOrtho( -0.55, 0.55, -0.55, 0.55, 0.55, -0.55 );
}
  

void TexWin_Init( void )
{
	glutInitWindowSize( 512, 512 );
	g_session->win_tex = glutCreateWindow( "skinned - texture" );	
	glutSetCursor( GLUT_CURSOR_CROSSHAIR );
	glutDisplayFunc( TexWin_Redraw );
	glutReshapeFunc( TexWin_Reshape );
	glutKeyboardFunc( TexWin_Key );
	glutMouseFunc( TexWin_MousePress );
	glutMotionFunc( TexWin_MouseMotion );

	TexWin_InitGL();
	// menu1
	glutCreateMenu( TexWin_Menu );
	glutAddMenuEntry( "load texture", texwin_load_texture );
	glutAddMenuEntry( "flip h", texwin_flip_h );
	glutAddMenuEntry( "flip v", texwin_flip_v );
	glutAttachMenu( GLUT_RIGHT_BUTTON );		
}
