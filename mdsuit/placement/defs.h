// defs.h

#ifndef __defs
#define __defs

typedef enum
{
	session_do_nothing,
	
	// win_model
	session_do_axis,
	session_do_origin,
	session_do_ipo,
	session_do_rotate,
	session_do_scale

} sessionState;

typedef enum
{
	select_all_in_box,
	select_best_in_box
} selectionMode;

typedef enum
{
	modelwin_front,
	modelwin_left,
	modelwin_top
} modelWinMode;


typedef struct win_s
{
	int		glut_win;
	bool_t		in_selection_mode;
	
	fp_t		win_x1, win_x2;
	fp_t		win_y1, win_y2;

	int		view_width;
	int		view_height;

	char		keytab[256];
} win_t;


typedef struct dkey_s
{
	char	coordsys_name[32];
	int	step;

	fp_t	latitude;
	fp_t	longitude;
	fp_t	yaw;
	vec3d_t	origin;
} dkey_t;

typedef struct dkeypool_s
{
	int		stepnum;	
      
	u_list_t	*dkey_list;
} dkeypool_t;

typedef struct coordsys_s
{
	char		name[32];
	char		parent[32];
	
	vec3d_t		origin;

	fp_t		latitude;
	fp_t		longitude;
	fp_t		yaw;
} coordsys_t;

typedef struct model_s
{
	char		name[32];
//	char		root_name[32];
	
	u_list_t	*coordsys_list;
} model_t;

typedef struct model_iter_s
{
	model_t		*md;
	bool_t		search_name;
	bool_t		search_parent;
	u_list_iter_t	list_iter;
	char		name[32];
	char		parent[32];     
} model_iter_t;



// ==================================================
// submodel stuff

typedef struct point_s
{
	int     vertex;
} point_t;

typedef struct face_s                                                           
{                                                                               
        struct face_s   *next;                                                  
        unsigned int    color;                                                  
        int     pointnum;                                                       
        point_t points[4];                                                      
} face_t;     

typedef struct submd_s                                                          
{                                                                               
//        fp_t            normscale;                                              
//        vec3d_t         normshift;                                              

	char		name[64];
	char		coordsys_name[64];	
	char		videoscape_path[256];
	char		texcoord_path[256];
	char		res_submd[256];

	vec3d_t		origin;
	vec3d_t		scale;
	fp_t		latitude;
	fp_t		longitude;
	fp_t		yaw;
                                                                              
        int     facenum;                                                        
        face_t  *faces;                                                         
        int     vertexnum;                                                      
        vec3d_t vertices[1024];                                                 
} submd_t;                                                                      


typedef struct submdpool_s
{
	u_list_t	*submd_list;
} submdpool_t;



// ==================================================
// session

typedef struct session_s
{
	int		names;

	char		in_coordsys_name[256];
	char		in_frame_name[256];
	char		out_submodel_name[256];

	win_t		model_win;
	
	int		cur_step;

	int		old_x;
	int		old_y;

	fp_t		cur_latitude;
	fp_t		cur_longitude;
	fp_t		cur_yaw;

	fp_t		main_latitude;
	fp_t		main_longitude;
	fp_t		main_yaw;

	sessionState	state;

	modelWinMode	model_win_mode;

	model_t		*md;
	dkeypool_t	*kp;
	submdpool_t	*sp;

	bool_t		allow_coordsys_selection;
	bool_t		allow_submodel_selection;

	char		root_coordsys[32];
	char		current_coordsys[32];
	char		current_submodel[32];
} session_t;


#endif
