// defs.h

#ifndef __defs
#define __defs

#include "lib_math.h"

typedef struct point_s
{
	int		name;
	int	vertex;
	bool_t		is_selected;
	vec2d_t	texcoord;
} point_t;

typedef struct face_s
{
	struct face_s	*next;
	unsigned int	color;
	int		name;
	int		vsc_num;	// original face num in vsc file
	bool_t	have_texcoord;
	bool_t	is_selected;
	int	pointnum;
	point_t	points[4];
} face_t;

typedef struct model_s
{
	fp_t		normscale;
	vec3d_t		normshift;

	int	facenum;
	face_t	*faces;
	int	vertexnum;
	vec3d_t	vertices[1024];
	vec3d_t	normals[1024];
} model_t;

typedef enum 
{
	session_do_nothing,
	session_do_rotate,
	session_do_move,
	session_do_move_all_selected_faces,

	session_do_num
} session_state;

typedef struct session_s
{
	model_t		*md;

	fp_t		rot_x;
	fp_t		rot_y;
	fp_t		rot_z;
	matrix3_t	matrix;

	int	        old_x;
	int		old_y;

	int		modelwin_width;
	int		modelwin_height;

	int		texwin_width;
	int		texwin_height;

	int		texwin_old_x;
	int		texwin_old_y;

	int		texwin_mod;

	session_state	state;
	session_state	tex_state;

	int		win_model;
	int		win_tex;

	int		model_texobj;
	int		tex_texobj;
} session_t;


#endif
