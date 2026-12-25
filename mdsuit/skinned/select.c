// select.c

#include "interfaces.h"
#include "defs.h"

#include "state.h"


#define SELECT_BUFSIZE		( 512 )

int Selection( int x, int y, void(*refresh_selection_func)(void) )
{
	GLuint		select_buf[SELECT_BUFSIZE];
	GLint		hits = 0;
	GLint		viewport[4];

	int		best_name;

	glGetIntegerv( GL_VIEWPORT, viewport );
	
	glSelectBuffer( SELECT_BUFSIZE, select_buf );
	glRenderMode( GL_SELECT );

	glInitNames();
	glPushName( -1 );

	glMatrixMode( GL_PROJECTION );
	glPushMatrix();
	glLoadIdentity();

	gluPickMatrix( (GLdouble) x, (GLdouble) ( viewport[3] - y ), 5, 5, viewport );
	glOrtho( -0.55, 0.55, -0.55, 0.55, 0.55, -0.55 );
//	glOrtho( -1, 1, -1, 1, 1, -1 );

//	RefreshModelSelection();
	refresh_selection_func();

	glMatrixMode( GL_PROJECTION );
	glPopMatrix();
	glFlush();

	hits = glRenderMode( GL_RENDER );
	
	printf( "hits: %d\n", hits );
//	glutPostRedisplay();
//	glutSwapBuffers();

	best_name = -1;
	if ( hits )
	{
		int		i, j;
		GLuint		names, *ptr;
		int		name;
		fp_t		z1, z2;
		fp_t		best_z;

		best_z = -999999.9;
		ptr = (GLuint *) select_buf;
		for ( i = 0; i < hits; i++ )
		{
			names = *ptr;
			if ( names != 1 )
				Error( "selection: names != 1 ???\n" );

			ptr++;
			z1 = (*ptr++) / (float)(0x7fffffff);
			z2 = (*ptr++) / (float)(0x7fffffff);		   

			for ( j = 0; j < names; j++ )
			{				
				name = *ptr++;
//				printf( "names: %d, name: %d, z1=%f, z2=%f\n", names, name, z1, z2 );
			}
			
			if ( (z1+z2)*0.5 > best_z )
			{
				best_z = (z1+z2)*0.5;
				best_name = name;
			}
		}
		
//		printf( "\n" );
	}

//	printf( "best_name: %d\n", best_name );
	return best_name;
}


void SelectionForAll( int x, int y, void(*refresh_selection_func)(void), void(*action_selection_func)( int ) )
{
	GLuint		select_buf[SELECT_BUFSIZE];
	GLint		hits = 0;
	GLint		viewport[4];

	int		best_name;

	glGetIntegerv( GL_VIEWPORT, viewport );
	
	glSelectBuffer( SELECT_BUFSIZE, select_buf );
	glRenderMode( GL_SELECT );

	glInitNames();
	glPushName( -1 );

	glMatrixMode( GL_PROJECTION );
	glPushMatrix();
	glLoadIdentity();

	gluPickMatrix( (GLdouble) x, (GLdouble) ( viewport[3] - y ), 7, 7, viewport );
	glOrtho( -0.55, 0.55, -0.55, 0.55, 0.55, -0.55 );
//	glOrtho( -1, 1, -1, 1, 1, -1 );

//	RefreshModelSelection();
	refresh_selection_func();

	glMatrixMode( GL_PROJECTION );
	glPopMatrix();
	glFlush();

	hits = glRenderMode( GL_RENDER );
	
	printf( "hits: %d\n", hits );
//	glutPostRedisplay();
//	glutSwapBuffers();

	best_name = -1;
	if ( hits )
	{
		int		i, j;
		GLuint		names, *ptr;
		int		name;
		fp_t		z1, z2;
		fp_t		best_z;

		best_z = -999999.9;
		ptr = (GLuint *) select_buf;
		for ( i = 0; i < hits; i++ )
		{
			names = *ptr;
			if ( names != 1 )
				Error( "selection: names != 1 ???\n" );

			ptr++;
			z1 = (*ptr++) / (float)(0x7fffffff);
			z2 = (*ptr++) / (float)(0x7fffffff);		   

			for ( j = 0; j < names; j++ )
			{				
				name = *ptr++;
//				printf( "names: %d, name: %d, z1=%f, z2=%f\n", names, name, z1, z2 );
			}
			
			action_selection_func( name );

		}
		
//		printf( "\n" );
	}

//	printf( "best_name: %d\n", best_name );
}
