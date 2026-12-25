// select.c

#include "interfaces.h"
#include "defs.h"


#define SELECT_BUFSIZE          ( 512 )

bool_t Selection( win_t *win, int x, int y, selectionMode mode, void (*redraw_func)(), void(*select_func)(int) )
{
	GLuint          select_buf[SELECT_BUFSIZE];
	GLint           hits = 0;
	GLint           viewport[4];


	viewport[0] = 0;
	viewport[1] = 0;
	viewport[2] = win->view_width;
	viewport[3] = win->view_height;

	glSelectBuffer( SELECT_BUFSIZE, select_buf );
	glRenderMode( GL_SELECT );

	glInitNames();
	glPushName(-1);

	glMatrixMode( GL_PROJECTION );
	glPushMatrix();
	glLoadIdentity();

	gluPickMatrix( (GLdouble) x, (GLdouble) ( viewport[3] - y ), 5, 5, viewport );

	glOrtho( win->win_x1, win->win_x2, win->win_y1, win->win_y2, 1.0, -1.0 );
	
	// render in selection mode
	win->in_selection_mode = true;
	redraw_func();
	win->in_selection_mode = false;

	glMatrixMode( GL_PROJECTION );
	glPopMatrix();
	glFlush();

	hits = glRenderMode( GL_RENDER );
	printf( "hits: %d\n", hits );


	if ( hits )
	{
		int		i, j;
		GLuint		names, *ptr;
		int		name;
		int		best_name;
		fp_t		z1, z2;
		fp_t		best_z;

		best_name = -1;
		best_z = -999999.9;
		ptr = (GLuint *) select_buf;

		if ( mode == select_all_in_box )
		{
			for ( i = 0; i < hits; i++ )
			{
				names = *ptr++;
				if ( names != 1 )
					Error( "Selection: odd, names not 1\n" );

				ptr++;
				ptr++;
				
				name = *ptr++;

				select_func( name );
			}
		}

		if ( mode == select_best_in_box )
		{
			for ( i = 0; i < hits; i++ )
			{
				names = *ptr++;
				if ( names != 1 )
					Error( "Selection: odd, names not 1\n" );
				
				z1 = (*ptr++) / (float)(0x7fffffff);
				z2 = (*ptr++) / (float)(0x7fffffff);
				
				name = *ptr++;
				
				if ( (z1+z2)*0.5 > best_z )
				{
					best_z = (z1+z2)*0.5;
					best_name = name;
				}
			}

			select_func( best_name );
		}
		
		return true;
	}

	return false;
}
