// interfaces.h

#ifndef __interfaces
#define __interfaces

#include <stdio.h>
#include <stdlib.h>
#include <stdlib.h>
#include <math.h>
#include <signal.h>

#include <GL/gl.h>
#include <GL/glu.h>
#include <GL/glut.h>

#include "lib_math.h"
#include "lib_bezier.h"
#include "lib_container.h"
#include "lib_hobj.h"

#include "cmdpars.h"
#include "model.h"
#include "keys.h"
#include "ipo.h"
#include "select.h"

void DrawString( GLfloat x, GLfloat y, char *text );

#endif
