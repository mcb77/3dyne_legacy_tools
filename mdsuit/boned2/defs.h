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

	// win_key
	session_do_cur_time,
	session_do_parameter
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

typedef struct coordsys_s
{
	char		name[32];
	char		parent[32];

	char		set_by_frame[32];	// for easy dkey write
	u_list_t	*dkey_list;

	vec3d_t		origin;

	fp_t		latitude;
	fp_t		longitude;
	fp_t		yaw;
} coordsys_t;

typedef struct dkey_s
{
	vec3d_t		origin;
	fp_t		lat;
	fp_t		lon;
	fp_t		yaw;
} dkey_t;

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

typedef enum
{
	time_ignore,
	time_equal,
	time_nearest,
	time_nearest_greater,
	time_nearest_less
} timeSearch;

typedef enum
{
	ipo_l = 0,
	ipo_h,
	ipo_v
} ipoChar;

typedef struct ipokey_s
{
	char		frame_name[32];
	char		coordsys_name[32];
	char		key_name[32];
	char		master_name[32];

	fp_t		ipo_time;
	
	fp_t		latitude;
	fp_t		longitude;
	fp_t		yaw;
	
	ipoChar		left_lon_char;
	ipoChar		right_lon_char;
	ipoChar		left_lat_char;
	ipoChar		right_lat_char;
	ipoChar		left_yaw_char;
	ipoChar		right_yaw_char;

	vec3d_t		origin;
} ipokey_t;

typedef struct keypool_s
{
	u_list_t	*key_list;
} keypool_t;


typedef struct session_s
{
	int		names;

	char		out_discret_prefix[256];
	char		out_coordsys_name[256];
	char		out_frame_name[256];

	bool_t		model_is_locked;
	bool_t		frame_is_locked;

	win_t		model_win;
	win_t		key_win;
	
	fp_t		cur_time;
	fp_t		start_time;
	fp_t		stop_time;

	int		old_x;
	int		old_y;

	fp_t		cur_latitude;
	fp_t		cur_longitude;
	fp_t		cur_yaw;

	fp_t		main_latitude;
	fp_t		main_longitude;
	fp_t		main_yaw;

	sessionState	state;
	sessionState	keywin_state;

	modelWinMode	model_win_mode;

	model_t		*md;
	keypool_t	*kp;

	char		root_coordsys[32];
	char		current_coordsys[32];

	char		base_frame[32];
	char		current_frame[32];
	int		active_frame_num;
	char		active_frames[16][32];
} session_t;



#endif
