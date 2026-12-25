// lib_gltex.c

#include <GL/gl.h>
#include <GL/glu.h>
#include "tga.h"
#include "lib_error.h"

GLuint GLTEX_LoadTGA_Mipmap_RGB888( char *name )
{
	int		i;
	tga_t		*tga;
	FILE		*h;
	GLuint		texobj;

	char		*tmp, *ptr;

	h = fopen( name, "r" );
	if ( !h )
		Error( "GLTEX_LoadTGA_Mipmap_RGB888: can't open file.\n" );

	tga = TGA_Read( h );
	TGA_Dump( tga );
	fclose ( h );
	if ( !tga )
		Error( "GLTEX_LoadTGA_Mipmap_RGB888: can't tga file.\n" );


	glGenTextures( 1, &texobj );
	glBindTexture( GL_TEXTURE_2D, texobj );

	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_REPEAT);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_REPEAT);

	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR_MIPMAP_NEAREST);

	tmp = (char *) malloc( tga->image_width*tga->image_height*3 );
	ptr = tmp;

	for ( i = 0; i < tga->image.pixels; i++ )
	{
		*ptr++ = tga->image.red[i];
		*ptr++ = tga->image.green[i];
		*ptr++ = tga->image.blue[i];
	}
	TGA_Free( tga );

	gluBuild2DMipmaps( GL_TEXTURE_2D, GL_RGB, tga->image_width, tga->image_height, GL_RGB, GL_UNSIGNED_BYTE, tmp );

	return texobj;
}
