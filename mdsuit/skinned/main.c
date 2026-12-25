// main.c

#include "interfaces.h"
#include "shared.h"
#include "defs.h"

session_t	*g_session = NULL;


void InitSession( session_t *s )
{
	s->md = NULL;
	s->rot_x = 0.0;
	s->rot_y = 0.0;
	s->rot_z = 0.0;
	s->old_x = 0;
	s->old_y = 0;

	s->model_texobj = -1;
	s->tex_texobj = -1;
}
		
void RefreshCorner( void )
{
	//Begin( GL_LINE );
//	glColor3f( 1, 0, 0 );
//	gl
}

void RefreshModel( void )
{
	int			i;
	face_t		*f;

	glMatrixMode( GL_MODELVIEW );
	glLoadIdentity();

//	glRotatef( g_session->rot_x, 1.0, 0.0, 0.0);
//	glRotatef( g_session->rot_y, 0.0, 1.0, 0.0);
//	glRotatef( g_session->rot_z, 0.0, 0.0, 1.0);

	Matrix3SetupRotate( g_session->matrix, 
			    g_session->rot_x*DEG2RAD, 
			    g_session->rot_y*DEG2RAD, 
			    g_session->rot_z*DEG2RAD );
	
#if 1
	{
		GLfloat no_mat[] = { 0.0, 0.0, 0.0, 1.0 };                                  
		GLfloat mat_ambient[] = { 0.7, 0.7, 0.7, 1.0 };                             
		GLfloat mat_ambient_color[] = { 0.8, 0.8, 0.2, 1.0 };                       
		GLfloat mat_diffuse[] = { 1.0, 1.0, 1.0, 1.0 };                             
		GLfloat mat_specular[] = { 1.0, 1.0, 1.0, 1.0 };                            
		GLfloat low_shininess[] = { 50.0 };                                          
		GLfloat mat_emission[] = {0.3, 0.2, 0.2, 0.0};                              
    	
//		glMaterialfv( GL_FRONT, GL_SPECULAR, mat_specular );
//		glMaterialfv( GL_FRONT, GL_DIFFUSE, mat_diffuse );
//		glMaterialfv( GL_FRONT, GL_SHININESS, mat_shininess );

		glMaterialfv(GL_FRONT, GL_AMBIENT, no_mat);                                 
		glMaterialfv(GL_FRONT, GL_DIFFUSE, mat_diffuse);                            
		glMaterialfv(GL_FRONT, GL_SPECULAR, mat_specular);                          
		glMaterialfv(GL_FRONT, GL_SHININESS, low_shininess);                        
		glMaterialfv(GL_FRONT, GL_EMISSION, no_mat);                                
	}

	if ( g_session->model_texobj != -1 )
	{
		glEnable( GL_TEXTURE_2D );
		glBindTexture( GL_TEXTURE_2D, g_session->model_texobj );
		glPolygonMode( GL_FRONT, GL_FILL );		
		glShadeModel( GL_SMOOTH );
	
		for ( f = g_session->md->faces; f ; f=f->next )
		{
			if ( !f->have_texcoord )
				continue;

			if ( f->is_selected )
			{
				glDisable( GL_LIGHTING );
				glColor3f( 1, 0.5, 0.5 );
//				vec4d_t		mat_emission = { 0.5, 0.5, 0.5, 1.0 };
//				glMaterialfv( GL_FRONT, GL_SPECULAR, mat_emission );
//				glMaterialfv( GL_FRONT, GL_EMISSION, mat_emission );
			}
			else
			{
				glEnable( GL_LIGHTING );
				glColor3f( 1, 1, 1 );
//				vec4d_t		mat_emission = { 1.0, 1.0, 1.0, 1.0 };
//				glMaterialfv( GL_FRONT, GL_SPECULAR, mat_emission );
//				glMaterialfv( GL_FRONT, GL_EMISSION, mat_emission );
			}
			
//			glColor3b( f->name&255, (f->name*99)&255, (f->name*9999)&255 );
			glBegin( GL_POLYGON );
			for ( i = 0; i < f->pointnum; i++ )
			{
				vec3d_t		tmp;
				vec3d_t		tmpnorm;

				Matrix3Vec3dRotate( tmp, g_session->md->vertices[f->points[i].vertex],
						    g_session->matrix );
				Matrix3Vec3dRotate( tmpnorm, g_session->md->normals[f->points[i].vertex],
						    g_session->matrix );

//			glVertex3fv( g_session->md->vertices[f->points[i].vertex] );
				glTexCoord2fv( f->points[i].texcoord );
				glNormal3fv( tmpnorm );
				glVertex3fv( tmp );	
			}
			glEnd();
		}

		glDisable( GL_TEXTURE_2D );
		glDisable( GL_LIGHTING );
	}	
#else
//	glColor3f( 1, 1, 1 );
	glPolygonMode( GL_FRONT, GL_FILL );
	for ( f = g_session->md->faces; f ; f=f->next )
	{
		if ( !f->have_texcoord )
			continue;

		glColor3b( f->name&255, (f->name*99)&255, (f->name*9999)&255 );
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
#endif

#if 1
	glEnable( GL_POLYGON_OFFSET_LINE );
	glPolygonOffset( 1.0, 1.0 );	
	glColor3f( 1, 0, 0 );
	glPolygonMode( GL_FRONT, GL_LINE );
	for ( f = g_session->md->faces; f ; f=f->next )
	{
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
	glDisable( GL_POLYGON_OFFSET_LINE );
#endif	

	glFlush();
}


void UpdateWindows( int which )
{
	if ( which & 1 )
		glutPostWindowRedisplay( g_session->win_model );
	if ( which & 2 )
		glutPostWindowRedisplay( g_session->win_tex );
}


int main( int argc, char *argv[] )
{
	g_session = NEWTYPE( session_t );
	InitSession( g_session );
	
	glutInit( &argc, argv );
	glutInitDisplayMode(GLUT_RGB|GLUT_DOUBLE|GLUT_DEPTH);


	ModelWin_Init();
	TexWin_Init();

#if 0
	//
	// texture view window
	//
	g_session->win_texture = glutCreateWindow( "skinned - texture" );
	glutDisplayFunc( TexWin_Redraw );
	glutReshapeFunc( TexWin_Reshape );
	glutKeyboardFunc( TexWin_Key );
	glutMouseFunc( TexWin_MousePress );
	glutMotionFunc( TexWin_MouseMotion );
	InitGL();
#endif



	glutMainLoop();
	
	return 0;
}
