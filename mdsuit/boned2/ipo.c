// ipo.c

#include "interfaces.h"
#include "defs.h"
#include "shared.h"
#include "state.h"

void SetCoordsys( coordsys_t *cs, ipokey_t *key )
{
	cs->latitude = key->latitude;
	cs->longitude = key->longitude;
	cs->yaw = key->yaw;

	Vec3dCopy( cs->origin, key->origin );
}


void GetCoordsys( coordsys_t *cs, ipokey_t *key )
{
	key->latitude = cs->latitude;
	key->longitude = cs->longitude;
	key->yaw = cs->yaw;

	Vec3dCopy( key->origin, cs->origin );
}

void LinearIpo( coordsys_t *cs, ipokey_t *lkey, ipokey_t *rkey, fp_t ipo_time )
{
	int		i;
	fp_t		t0, t1;
	fp_t		dt;
	fp_t		s;
	
	t0 = lkey->ipo_time;
	t1 = rkey->ipo_time;

	printf( "linear ipo: t0: %f, t1: %f\n", t0, t1 );

	dt = t1 - t0;
	s = (ipo_time - t0) / dt;	

	cs->latitude = lkey->latitude + ( rkey->latitude - lkey->latitude ) * s;
	cs->longitude = lkey->longitude + ( rkey->longitude - lkey->longitude ) * s;
	cs->yaw = lkey->yaw + ( rkey->yaw - lkey->yaw ) * s;

	for ( i = 0; i < 3; i++ )
	{
		cs->origin[i] = lkey->origin[i] + ( rkey->origin[i] - lkey->origin[i] ) * s;
	}
}

void RealIpo( coordsys_t *cs, ipokey_t *lkey, ipokey_t *rkey, fp_t ipo_time )
{
	vec2d_t		p1, p2;
	vec2d_t		ipo_pos;

	p1[0] = lkey->ipo_time;
	p2[0] = rkey->ipo_time;

	// latitude ipo
	p1[1] = lkey->latitude;
	p2[1] = rkey->latitude;
	CalcIpoCurvePoint( p1, p2, lkey->right_lat_char, rkey->left_lat_char, ipo_time, ipo_pos );       
	cs->latitude = ipo_pos[1];

	// longitude ipo
	p1[1] = lkey->longitude;
	p2[1] = rkey->longitude;
	CalcIpoCurvePoint( p1, p2, lkey->right_lon_char, rkey->left_lon_char, ipo_time, ipo_pos );  
	cs->longitude = ipo_pos[1];

	// yaw ipo
	p1[1] = lkey->yaw;
	p2[1] = rkey->yaw;
	CalcIpoCurvePoint( p1, p2, lkey->right_yaw_char, rkey->left_yaw_char, ipo_time, ipo_pos ); 
	cs->yaw = ipo_pos[1];

	// linear ipo for origin 
	{
		int		i;
		fp_t		t0, t1;
		fp_t		dt;
		fp_t		s;
		
		t0 = lkey->ipo_time;
		t1 = rkey->ipo_time;
		
		dt = t1 - t0;
		s = (ipo_time - t0) / dt;	
		
		for ( i = 0; i < 3; i++ )
		{
			cs->origin[i] = lkey->origin[i] + ( rkey->origin[i] - lkey->origin[i] ) * s;
		}	
	}
}

void CalcIpo( model_t *md, keypool_t *kp, char *frame_name, coordsys_t *cs, fp_t ipo_time )
{
	char		*coordsys_name;
	ipokey_t	*nkey;
	ipokey_t	*lkey, *rkey;

	coordsys_name = cs->name;

	// get nearest key
	
//	printf( "CalcIpo: time: %f\n", ipo_time );

	nkey = KP_SearchKey( kp, frame_name, coordsys_name, NULL, ipo_time, time_nearest );
	if ( !nkey )
	{
//		printf( "CalcIpo: no key\n" );
		return;
	}

	strcpy( cs->set_by_frame, frame_name );

	if ( nkey->ipo_time == ipo_time )
	{
		// exact on key
		// no ipo, just copy

//		printf( "CalcIpo: exact on key\n" );
		
		SetCoordsys( cs, nkey );
		return;
	}

	if ( nkey->ipo_time < ipo_time )
	{
		// left ipo
		lkey = nkey;

		rkey = KP_SearchKey( kp, frame_name, coordsys_name, NULL, ipo_time, time_nearest_greater );
	}
	else
	{
		rkey = nkey;

		lkey = KP_SearchKey( kp, frame_name, coordsys_name, NULL, ipo_time, time_nearest_less );
	}	

	if ( (lkey && !rkey) || (!lkey && rkey) )
	{
		// only one key
		
//		printf( "CalcIpo: only one key\n" );

		SetCoordsys( cs, nkey );
		return;
	}

	// ok, do ipo


//	LinearIpo( cs, lkey, rkey, ipo_time );

	KP_BeginIpoKey( kp, lkey );
	KP_BeginIpoKey( kp, rkey );

	RealIpo( cs, lkey, rkey, ipo_time );

	KP_EndIpoKey( kp, lkey );
	KP_EndIpoKey( kp, rkey );

}

void CalcIpoCurvePoint( vec2d_t p1, vec2d_t p2, ipoChar c1, ipoChar c2, fp_t ipo_time, vec2d_t res )
{
	int		i;
	vec3d_t		cp[4];
	vec3d_t		tmp;
	int		ctrlnum;
	fp_t		scale;

	curve_ctrl_t	*cc;

	for( i = 0; i < 4; i++ )
	{
		Vec3dInit( cp[i], 0, 0, 0 );
	}
	ctrlnum = 0;

	if ( c1 == ipo_h && c2 == ipo_h )
	{
		// h-h ipo

		cp[0][0] = p1[0];
		cp[0][1] = p1[1];

		cp[3][0] = p2[0];
		cp[3][1] = p2[1];

		cp[1][0] = cp[2][0] = p1[0] + ( p2[0] - p1[0] ) * 0.5;

		cp[1][1] = p1[1];
		cp[2][1] = p2[1];
		
		ctrlnum = 4;
	}
	else if ( c1 == ipo_v && c2 == ipo_v )
	{
		cp[0][0] = p1[0];
		cp[0][1] = p1[1];

		cp[3][0] = p2[0];
		cp[3][1] = p2[1];

		cp[1][1] = cp[2][1] = p1[1] + ( p2[1] - p1[1] ) *0.5;
		
		cp[1][0] = p1[0];
		cp[2][0] = p2[0];

		ctrlnum = 4;
	}
	else if ( c1 == ipo_v && c2 == ipo_h )
	{
		cp[0][0] = p1[0];
		cp[0][1] = p1[1];

		cp[2][0] = p2[0];
		cp[2][1] = p2[1];

		cp[1][0] = p1[0];
		cp[1][1] = p2[1];

		ctrlnum = 3;
	}
	else if ( c1 == ipo_h && c2 == ipo_v )
	{
		cp[0][0] = p1[0];
		cp[0][1] = p1[1];

		cp[2][0] = p2[0];
		cp[2][1] = p2[1];

		cp[1][0] = p2[0];
		cp[1][1] = p1[1];

		ctrlnum = 3;		
	}
	else 
	{
		// linear-linear ipo

		cp[0][0] = p1[0];
		cp[0][1] = p1[1];

		cp[1][0] = p2[0];
		cp[1][1] = p2[1];
	
		ctrlnum = 2;
	}

	if ( ctrlnum == 0 )
		Error( "no ctrl points\n" );

	cc = NewBezierCurve( ctrlnum );
	for ( i = 0; i < ctrlnum; i++ )
	{
		SetCurveCtrlPoint( cc, i, cp[i] );
	}
	scale = (ipo_time-p1[0])/(p2[0]-p1[0]);
	EvalCurvePoint( cc, scale, tmp );
	FreeBezierCurve( cc );

	res[0] = tmp[0];
	res[1] = tmp[1];	
}

curve_points_t * CalcIpoCurve( vec2d_t p1, vec2d_t p2, ipoChar c1, ipoChar c2, int pointnum )
{
	int		i;
	vec3d_t		cp[4];
	int		ctrlnum;

	curve_ctrl_t	*cc;
	curve_points_t	*pts;

	for( i = 0; i < 4; i++ )
	{
		Vec3dInit( cp[i], 0, 0, 0 );
	}
	ctrlnum = 0;

	if ( c1 == ipo_h && c2 == ipo_h )
	{
		// h-h ipo

		cp[0][0] = p1[0];
		cp[0][1] = p1[1];

		cp[3][0] = p2[0];
		cp[3][1] = p2[1];

		cp[1][0] = cp[2][0] = p1[0] + ( p2[0] - p1[0] ) * 0.5;

		cp[1][1] = p1[1];
		cp[2][1] = p2[1];
		
		ctrlnum = 4;
	}
	else if ( c1 == ipo_v && c2 == ipo_v )
	{
		cp[0][0] = p1[0];
		cp[0][1] = p1[1];

		cp[3][0] = p2[0];
		cp[3][1] = p2[1];

		cp[1][1] = cp[2][1] = p1[1] + ( p2[1] - p1[1] ) *0.5;
		
		cp[1][0] = p1[0];
		cp[2][0] = p2[0];

		ctrlnum = 4;
	}
	else if ( c1 == ipo_v && c2 == ipo_h )
	{
		cp[0][0] = p1[0];
		cp[0][1] = p1[1];

		cp[2][0] = p2[0];
		cp[2][1] = p2[1];

		cp[1][0] = p1[0];
		cp[1][1] = p2[1];

		ctrlnum = 3;
	}
	else if ( c1 == ipo_h && c2 == ipo_v )
	{
		cp[0][0] = p1[0];
		cp[0][1] = p1[1];

		cp[2][0] = p2[0];
		cp[2][1] = p2[1];

		cp[1][0] = p2[0];
		cp[1][1] = p1[1];

		ctrlnum = 3;		
	}
	else 
	{
		// linear-linear ipo

		cp[0][0] = p1[0];
		cp[0][1] = p1[1];

		cp[1][0] = p2[0];
		cp[1][1] = p2[1];
	
		ctrlnum = 2;
	}

	if ( ctrlnum == 0 )
		return NULL;

	cc = NewBezierCurve( ctrlnum );
	for ( i = 0; i < ctrlnum; i++ )
	{
		SetCurveCtrlPoint( cc, i, cp[i] );
	}
	pts = EvalCurvePoints( cc, pointnum );
	FreeBezierCurve( cc );

	return pts;

}
