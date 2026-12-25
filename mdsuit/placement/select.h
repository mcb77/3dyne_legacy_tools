// select.h

#ifndef __select
#define __select

#include "defs.h"

bool_t Selection( win_t *win, int x, int y, selectionMode mode, void (*redraw_func)(), void(*select_func)(int) );


#endif
