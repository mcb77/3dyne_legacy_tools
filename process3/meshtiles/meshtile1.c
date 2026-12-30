/* 
 * 3dyne Legacy Tools GPL Source Code
 * 
 * Copyright (C) 1996-2012 Matthias C. Berger & Simon Berger.
 * 
 * This file is part of the 3dyne Legacy Tools GPL Source Code ("3dyne Legacy
 * Tools Source Code").
 *   
 * 3dyne Legacy Tools Source Code is free software: you can redistribute it
 * and/or modify it under the terms of the GNU General Public License as
 * published by the Free Software Foundation, either version 3 of the License,
 * or (at your option) any later version.
 * 
 * 3dyne Legacy Tools Source Code is distributed in the hope that it will be
 * useful, but WITHOUT ANY WARRANTY; without even the implied warranty of
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the GNU General
 * Public License for more details.
 * 
 * You should have received a copy of the GNU General Public License along with
 * 3dyne Legacy Tools Source Code.  If not, see <http://www.gnu.org/licenses/>.
 * 
 * In addition, the 3dyne Legacy Tools Source Code is also subject to certain
 * additional terms. You should have received a copy of these additional terms
 * immediately following the terms and conditions of the GNU General Public
 * License which accompanied the 3dyne Legacy Tools Source Code.
 * 
 * Contributors:
 *     Matthias C. Berger (mcb77@gmx.de) - initial API and implementation
 *     Simon Berger (simberger@gmail.com) - initial API and implementation
 */



// meshtile1.c

#include <stdio.h>
#include <stdlib.h>
#include <math.h>

#include "lib_math.h"
#include "lib_poly.h"
#include "lib_hobj.h"
#include "lib_container.h"
#include "lib_trimesh.h"
#include "lib_gldbg.h"
#include "cmdpars.h"    

gld_session_t	*gld;

unsigned char	glmesh_base[1024*1024*16];
int		glmesh_ofs = 0;

void CalcPoint( vec3d_t out, vec3d_t in, vec3d_t norm, fp_t dist, fp_t u_shift, fp_t v_shift, fp_t rotate, vec2d_t scale )
{
	vec2d_t		tmp, tmp2;

	fp_t		angle, s, c;
	vec2d_t		vec0, vec1;
	
	angle = rotate / 180.0*M_PI;
	
	s = sin( angle );
	c = cos( angle );
	
	// shift
	tmp[0] = in[0] + u_shift;
	tmp[1] = in[1] + v_shift;
	
	// rotate + scale

	tmp[0] *= scale[0];
	tmp[1] *= scale[1];

	tmp2[0] = tmp[0]*c - tmp[1]*s;
	tmp2[1] = tmp[0]*s + tmp[1]*c;

	
	// projection
	Vec3dProjectOrthoOnPlane( out, tmp2, norm, dist, LibMath_GetNormType( norm ) );
	Vec3dMA( out, in[2], norm, out );
}


/*
  ==============================
  GenBaseTile

  ==============================
*/
u_list_t * GenBaseTile( u_list_t *raw_poly_list, fp_t rotate, vec2d_t scale, fp_t u_shift, fp_t v_shift, vec3d_t norm, fp_t dist )
{
	int		i;
	polygon_t	*p, *pnew;
	u_list_iter_t	iter;
	u_list_t		*list;

//	printf( "gen: shf: %f %f scl: %f %f\n", u_shift, v_shift, scale[0], scale[1] );

	list = NEWTYPE( u_list_t );
	U_InitList( list );

	U_ListIterInit( &iter, raw_poly_list );
	for( ; ( p = U_ListIterNext( &iter ) ) ; )
	{		
		pnew = CopyPolygon( p );
		U_ListInsertAtHead( list, pnew );
		for ( i = 0; i < p->pointnum; i++ )
		{
			CalcPoint( pnew->p[i], p->p[i], norm, dist, u_shift, v_shift, rotate, scale );
		}
	}	
	return list;
}

void DrawPolygonList( u_list_t *list )
{
	int		i;
	u_list_iter_t	iter;
	polygon_t	*p;

	U_ListIterInit( &iter, list );
	for( ; ( p = U_ListIterNext( &iter ) ) ; )
	{	
		if ( !p )
			continue;

		GLD_Begin( gld, "polygon" );
		for ( i = 0; i < p->pointnum; i++ )
		{
			GLD_Vertex3fv( gld, p->p[i] );
		}
		GLD_End( gld );
	}	
}

/*
  ==================================================
  Base Tile Mesh

  ==================================================
*/

typedef struct scan_frag_s
{
	fp_t		dist;	
	polygon_t	*p;	
} scan_frag_t;

u_list_t * ScanPolygon( polygon_t *poly, vec3d_t norm, fp_t dist, fp_t step )
{
	fp_t		max_d;
	int		i;
	fp_t		d;
	polygon_t	*remain;

	u_list_t	*frag_list;

//	printf( "dist: %f, step: %f\n", dist,step );
//	Vec3dPrint( norm );

	// get max dist of poly towards the plane
	
	max_d = -999999.9;
	for ( i = 0; i < poly->pointnum; i++ )
	{
		d = Vec3dDotProduct( norm, poly->p[i] ) - dist;
		if ( d > max_d )
			max_d = d;
	}

	if ( max_d < 0.0 )
	{
		d = -ceil( (-max_d)/step ) * step;
	}
	else
	{
		d = ceil( (max_d)/step ) * step;
	}

	dist += d;
	
	remain = CopyPolygon( poly );

	frag_list = NEWTYPE( u_list_t );
	U_InitList( frag_list );

	for( ; remain ; )
	{
		polygon_t	*front, *back;
		
//		printf( "split dist: %f\n", dist );

		SplitPolygon( remain, norm, dist, &front, &back );
		
		if ( front )
		{
			scan_frag_t	*frag;

			frag = NEWTYPE( scan_frag_t );
			frag->p = front;
			frag->dist = dist;
			U_ListInsertAtHead( frag_list, frag );
			
//			printf( "hit!\n" );
			
		}
		
		dist -= step;
		remain = back;
	}
	return frag_list;
}

u_list_t * GenBaseTileMesh( polygon_t *surf_poly, vec3d_t norm, fp_t dist, vec2d_t vec0, vec2d_t vec1, vec2d_t shift, u_list_t *raw_poly_list, fp_t u_size, fp_t v_size, fp_t rotate, vec2d_t scale )
{
	int		type;
	vec3d_t		u_vec;
	vec3d_t		v_vec;
	u_list_t		*u_frag_list;	
	u_list_t		*v_frag_list;	

	u_list_iter_t	u_iter;
	u_list_iter_t	v_iter;
	scan_frag_t	*u_frag;
	scan_frag_t	*v_frag;

	int		num_frag;

	u_list_t		*tile_list;

	fp_t		angle, s, c;
	vec2d_t		tmp[2] = { {1,0},{0,1} };
	vec2d_t		tmp2[2];

	tile_list = NEWTYPE( u_list_t );
	U_InitList( tile_list );

	type = LibMath_GetNormType( norm );

	
	angle = rotate / 180.0*M_PI;
	s = sin( angle );
	c = cos( angle );       
	tmp2[0][0] = tmp[0][0]*c - tmp[0][1]*s;
	tmp2[0][1] = tmp[0][0]*s + tmp[0][1]*c;

	tmp2[1][0] = tmp[1][0]*c - tmp[1][1]*s;
	tmp2[1][1] = tmp[1][0]*s + tmp[1][1]*c;

	if ( (type&libMathNormType_axis_mask) == libMathNormType_x )
	{
		Vec3dInit( u_vec, 0.0, tmp2[0][1], tmp2[0][0] );
		Vec3dInit( v_vec, 0.0, tmp2[1][1], tmp2[1][0] );			
	}
	else if ( (type&libMathNormType_axis_mask) == libMathNormType_y )
	{
		Vec3dInit( u_vec, tmp2[0][0], 0.0, tmp2[0][1] );
		Vec3dInit( v_vec, tmp2[1][0], 0.0, tmp2[1][1] );			
	}
	else if ( (type&libMathNormType_axis_mask) == libMathNormType_z )
	{
		Vec3dInit( u_vec, tmp2[0][0], tmp2[0][1], 0.0 );
		Vec3dInit( v_vec, tmp2[1][0], tmp2[1][1], 0.0 );			
	} 

//	printf( "scale: %f %f\n", scale[0], scale[1] );

	num_frag = 0;
//	printf( "u_split:\n" );
	u_frag_list = ScanPolygon( surf_poly, u_vec, shift[0], u_size * scale[0] );
	U_ListIterInit( &u_iter, u_frag_list );
	for ( ; ( u_frag = U_ListIterNext( &u_iter ) ) ; )
	{
//		printf( "v_split:\n" );
		v_frag_list = ScanPolygon( u_frag->p, v_vec, shift[1], v_size * scale[1] );
		U_ListIterInit( &v_iter, v_frag_list );
		for ( ; ( v_frag = U_ListIterNext( &v_iter ) ) ; )
		{
			u_list_t	*list;
			void		*obj;

			list = GenBaseTile( raw_poly_list, rotate, scale, u_frag->dist/scale[0], v_frag->dist/scale[1], norm, dist );

			for ( ; (obj = U_ListRemoveAtHead( list ) ); )
			{
				U_ListInsertAtHead( tile_list, obj );
			}
//			U_ListInsertListAtHead( tile_list, GenBaseTile( raw_poly_list, rotate, scale, u_frag->dist, v_frag->dist, norm, dist ) );
			
			num_frag++;
		}
	}
	
	printf( " %d tile frags\n", num_frag );

	if ( !(type&libMathNormType_pos) )
	{
		u_list_iter_t	iter;
		polygon_t	*p;

		printf( " flip !\n" );
		U_ListIterInit( &iter, tile_list );
		for ( ; ( p = U_ListIterNext( &iter ) ) ; )
		{
			int		i;
			vec3d_t		v[128];
			if ( p->pointnum >= 128 )
				Error( "too many points in polygon, can't flip\n" );
			for ( i = 0; i < p->pointnum; i++ )
				Vec3dCopy( v[i], p->p[i] );
			for ( i = 0; i < p->pointnum; i++ )
				Vec3dCopy( p->p[i], v[(p->pointnum-1)-i] );
		}
	}

	return tile_list;
}


/*
  ==================================================
  Polygon List Stuff

  ==================================================
*/

/*
  ==============================
  ReadPolygonList

  ==============================
*/
u_list_t * ReadPolygonList( char *name )
{
	u_list_t	*poly_list;
	hobj_t		*poly_root;
	hobj_search_iterator_t	iter;
	hobj_t		*polygon;
	tokenstream_t	*ts;

	poly_list = NEWTYPE( u_list_t );

	ts = BeginTokenStream( name );
	if ( !ts )
		Error( "can't open raw polygon class '%s'\n", name );

	poly_root = ReadClass( ts );
	EndTokenStream( ts );
	
	U_InitList( poly_list );
	InitClassSearchIterator( &iter, poly_root, "polygon" );
	for ( ; ( polygon = SearchGetNextClass( &iter ) ) ; ) 
	{
		polygon_t		*p;

		p = CreatePolygonFromClass( polygon );
		if ( !p )
			Error( "CreatePolygonFromClass failed\n" );

		U_ListInsertAtHead( poly_list, p );
	}

	return poly_list;
}

/*
  ==============================
  NormalizePolygonList

  ==============================
*/
void NormalizePolygonList( u_list_t *poly_list )
{
	int			i;
	u_list_iter_t		iter;
	polygon_t		*p;
	vec3d_t			min, max;
	vec3d_t			scale;

	Vec3dInitBB( min, max, 999999.9 );
	U_ListIterInit( &iter, poly_list );
	for ( ; ( p = U_ListIterNext( &iter ) ) ; )
	{
		for ( i = 0; i < p->pointnum; i++ )
		{
			Vec3dAddToBB( min, max, p->p[i] );
		}
	}

	// shift to (0,0,0)
	U_ListIterInit( &iter, poly_list );
	for ( ; ( p = U_ListIterNext( &iter ) ) ; )
	{
		for ( i = 0; i < p->pointnum; i++ )
		{
			Vec3dSub( p->p[i], p->p[i], min );
		}
	}	

	// scale to (0,0,0)-(1,1,1)
	scale[0] = 1.0/(max[0]-min[0]);
	scale[1] = 1.0/(max[1]-min[1]);
	scale[2] = 1.0/(max[2]-min[2]);

	U_ListIterInit( &iter, poly_list );
	for ( ; ( p = U_ListIterNext( &iter ) ) ; )
	{
		for ( i = 0; i < p->pointnum; i++ )
		{
			p->p[i][0] *= scale[0];
			p->p[i][1] *= scale[1];
			p->p[i][2] *= scale[2];
		}
	}	
}

/*
  ==============================
  ScalePolygonList

  ==============================
*/
void ScalePolygonList( u_list_t *poly_list, vec3d_t scale )
{
	int			i;
	u_list_iter_t		iter;
	polygon_t		*p;

	U_ListIterInit( &iter, poly_list );
	for ( ; ( p = U_ListIterNext( &iter ) ) ; )
	{
		for ( i = 0; i < p->pointnum; i++ )
		{
			p->p[i][0] *= scale[0];
			p->p[i][1] *= scale[1];
			p->p[i][2] *= scale[2];
		}
	}
	
}

/*
  ==============================
  ShiftPolygonList

  ==============================
*/
void ShiftPolygonList( u_list_t *poly_list, vec3d_t shift )
{
	int			i;
	u_list_iter_t		iter;
	polygon_t		*p;

	U_ListIterInit( &iter, poly_list );
	for ( ; ( p = U_ListIterNext( &iter ) ) ; )
	{
		for ( i = 0; i < p->pointnum; i++ )
		{
			p->p[i][0] += shift[0];
			p->p[i][1] += shift[1];
			p->p[i][2] += shift[2];
		}
	}
	
}


void ClipPolygonList( u_list_t *poly_list, vec3d_t norm, fp_t dist )
{
	u_list_iter_t		iter;
	polygon_t		*p;
	
	U_ListIterInit( &iter, poly_list );	
	for ( ; ( p = U_ListIterNext( &iter ) ) ; )
	{		

		U_ListIterRemoveGoPrev( &iter );			

		ClipPolygonInPlace( &p, norm, dist );

		if ( p )
		{
			U_ListIterInsertAsNext( &iter, p );
		}
		
	}
}

/*
  ====================
  ReadPlaneClass

  ====================
*/
typedef struct cplane_s
{
	hobj_t		*self;
	vec3d_t		norm;
	fp_t		dist;
	int		type;
	struct cplane_s	*flipplane;
} cplane_t;

hmanager_t * ReadPlaneClass( char *name )
{
	tokenstream_t	*ts;
	hobj_t		*planecls;
	hmanager_t	*hm;
	hobj_search_iterator_t	iter;
	hobj_t		*plane;
	hobj_t		*flipplane;
	cplane_t		*pl;
	int		num;
	hpair_t		*pair;

	ts = BeginTokenStream( name );
	planecls = ReadClass( ts );
	EndTokenStream( ts );

	hm = NewHManager();
	HManagerSetRootClass( hm, planecls );
	HManagerRebuildHash( hm );

	//
	// create compiled planes
	//

	fprintf( stderr, "load plane class and compile ...\n" );

	InitClassSearchIterator( &iter, planecls, "plane" );

	for ( num = 0; ( plane = SearchGetNextClass( &iter ) ); num++ )
	{
		pl = NEWTYPE( cplane_t );

		// plane norm
		pair = FindHPair( plane, "norm" );
		if ( !pair )
			Error( "missing plane normal.\n" );
		HPairCastToVec3d_safe( pl->norm, pair );

		// plane dist
		pair = FindHPair( plane, "dist" );
		if ( !pair )
			Error( "missing plane distance.\n" );
		HPairCastToFloat_safe( &pl->dist, pair );
		
		// plane type
		pair = FindHPair( plane, "type" );
		if ( !pair )
			Error( "missing plane type.\n" );
		HPairCastToInt_safe( &pl->type, pair );

		pl->self = plane;
		SetClassExtra( plane, pl );
		
	}

	//
	// resolve clsref_flipplane
	//
	InitClassSearchIterator( &iter, planecls, "plane" );

	for ( num = 0; ( plane = SearchGetNextClass( &iter ) ); num++ )
	{
		// plane flipplane clsref
		pair = FindHPair( plane, "flipplane" );
		if ( !pair )
			Error( "missinig clsref flipplane" );

		flipplane = HManagerSearchClassName( hm, pair->value );
		if ( !flipplane )
			Error( "can't resolve clsref flipplane.\n" );

		pl = GetClassExtra( plane );
		pl->flipplane = GetClassExtra( flipplane );
	}

	printf( " %d planes\n", num );

	return hm;
}

/*
  ==============================
  BuildTriMesh

  ==============================
*/

static fp_t VertexWeldEpsilon( vec3d_t v, vec3d_t *clip_norms, fp_t *clip_dists, int clip_num )
{
	int		e;

	for ( e = 0; e < clip_num; e++ )
	{
		if ( fabs( Vec3dDotProduct( v, clip_norms[e] ) - clip_dists[e] ) < 0.55 )
			return 0.05;
	}
	return 0.45;
}

void BuildTriMesh( hobj_t *shape, u_list_t *poly_list, vec3d_t *clip_norms, fp_t *clip_dists, int clip_num )
{
	u_list_iter_t		iter;
	polygon_t		*p;
	trimesh_t		trimesh;
	unique_t	ids[3];

	TriMesh_Init( &trimesh );

	U_ListIterInit( &iter, poly_list );
	for ( ; ( p = U_ListIterNext( &iter ) ) ; )
	{
		if ( p->pointnum == 3 )
		{
			ids[0] = TriMesh_AddFreeVertex( &trimesh, p->p[0], VertexWeldEpsilon( p->p[0], clip_norms, clip_dists, clip_num ) ); 
			ids[1] = TriMesh_AddFreeVertex( &trimesh, p->p[1], VertexWeldEpsilon( p->p[1], clip_norms, clip_dists, clip_num ) ); 
			ids[2] = TriMesh_AddFreeVertex( &trimesh, p->p[2], VertexWeldEpsilon( p->p[2], clip_norms, clip_dists, clip_num ) ); 

			if ( ids[0] == ids[1] || ids[0] == ids[2] || ids[1] == ids[2] )
			{
			}
			else
			{
				TriMesh_AddTri( &trimesh, UNIQUE_INVALIDE, ids );
			}
			
		}
		else
		{
			int		j;
			polygon_t		*tmp;
			
			tmp = NewPolygon( 3 );
			tmp->pointnum = 3;
			
			Vec3dCopy( tmp->p[0], p->p[0] );

			for ( j = 1; j < p->pointnum-1; j++ )
			{

				Vec3dCopy( tmp->p[1], p->p[j] );
				Vec3dCopy( tmp->p[2], p->p[j+1] );

				ids[0] = TriMesh_AddFreeVertex( &trimesh, tmp->p[0], VertexWeldEpsilon( tmp->p[0], clip_norms, clip_dists, clip_num ) ); 
				ids[1] = TriMesh_AddFreeVertex( &trimesh, tmp->p[1], VertexWeldEpsilon( tmp->p[1], clip_norms, clip_dists, clip_num ) ); 
				ids[2] = TriMesh_AddFreeVertex( &trimesh, tmp->p[2], VertexWeldEpsilon( tmp->p[2], clip_norms, clip_dists, clip_num ) ); 

				if ( ids[0] == ids[1] || ids[0] == ids[2] || ids[1] == ids[2] )
				{
				}
				else
				{
					TriMesh_AddTri( &trimesh, UNIQUE_INVALIDE, ids );
				}

			}
			FreePolygon( tmp );
		}
	}

	TriMesh_Dump( &trimesh );

	{
		hobj_t		*glmesh;		

		printf( "glmesh: ofs %d - ", glmesh_ofs );
		glmesh = TriMesh_BuildGLMesh( &trimesh, glmesh_base, &glmesh_ofs );
		printf( "%d\n", glmesh_ofs-1 );

		InsertClass( shape, glmesh );
	}
}

/*
  ==============================
  ClipAndBuildBoundarySkirts

  Clips a tiled relief mesh to the perpendicular edge planes of
  surf_poly and emits watertight closing skirt polygons back to z = 0
  along every boundary edge. Also collects interior z = 0 seam vertices
  so shapetjfix can weld adjacent flat sface polygons cleanly.
  ==============================
*/
#define MAX_BORDER_VERTS	( 2048 )
#define MAX_POLY_EDGE_PLANES	( 256 )
#define MAX_WORLD_POLYS		( 16384 )

typedef struct poly_info_s
{
	hobj_t		*obj;
	polygon_t	*poly;
	vec3d_t		norm;
	fp_t		dist;
	vec3d_t		center;
	vec3d_t		min;
	vec3d_t		max;
	bool_t		is_meshtile;
	char		tex_ident[128];
} poly_info_t;

static poly_info_t	g_world_polys[MAX_WORLD_POLYS];
static int		g_world_poly_num = 0;

static void InitWorldPolyInfos( hobj_t *poly_root, hmanager_t *plane_hm, hmanager_t *texdef_hm, hmanager_t *texture_hm, hobj_t *meshtile_root )
{
	hobj_search_iterator_t	iter;
	hobj_t			*poly_obj;
	int			k;

	g_world_poly_num = 0;
	if ( !poly_root )
		return;

	InitClassSearchIterator( &iter, poly_root, "polygon" );
	for ( ; ( poly_obj = SearchGetNextClass( &iter ) ) && g_world_poly_num < MAX_WORLD_POLYS ; )
	{
		poly_info_t	*pi = &g_world_polys[g_world_poly_num];
		hobj_t		*plane;

		if ( !FindHPair( poly_obj, "plane" ) )
			continue;

		pi->obj = poly_obj;
		pi->poly = CreatePolygonFromClass( poly_obj );
		plane = EasyLookupClsref( poly_obj, "plane", plane_hm );
		EasyFindVec3d( pi->norm, plane, "norm" );
		EasyFindFloat( &pi->dist, plane, "dist" );
		PolygonCenter( pi->poly, pi->center );

		Vec3dInitBB( pi->min, pi->max, 999999.9 );
		for ( k = 0; k < pi->poly->pointnum; k++ )
			Vec3dAddToBB( pi->min, pi->max, pi->poly->p[k] );

		pi->is_meshtile = false;
		pi->tex_ident[0] = '\0';
		if ( FindHPair( poly_obj, "texdef" ) )
		{
			hobj_t	*td = EasyLookupClsref( poly_obj, "texdef", texdef_hm );
			hobj_t	*tx = EasyLookupClsref( td, "texture", texture_hm );
			hpair_t	*id = FindHPair( tx, "ident" );
			if ( id )
			{
				strncpy( pi->tex_ident, id->value, sizeof( pi->tex_ident ) - 1 );
				pi->tex_ident[sizeof( pi->tex_ident ) - 1] = '\0';
				if ( FindClass( meshtile_root, id->value ) )
					pi->is_meshtile = true;
			}
		}

		g_world_poly_num++;
	}
}

static bool_t PointOnPolyPlaneAndInside( vec3d_t pt, poly_info_t *q )
{
	int		i, j;

	if ( fabs( Vec3dDotProduct( pt, q->norm ) - q->dist ) > 0.35 )
		return false;

	if ( pt[0] < q->min[0] - 0.5 || pt[0] > q->max[0] + 0.5 ||
	     pt[1] < q->min[1] - 0.5 || pt[1] > q->max[1] + 0.5 ||
	     pt[2] < q->min[2] - 0.5 || pt[2] > q->max[2] + 0.5 )
		return false;

	for ( i = 0; i < q->poly->pointnum; i++ )
	{
		vec3d_t		edge, cross;
		fp_t		edist, len;

		j = (i + 1 == q->poly->pointnum) ? 0 : (i + 1);
		Vec3dSub( edge, q->poly->p[j], q->poly->p[i] );
		Vec3dCrossProduct( cross, edge, q->norm );
		len = Vec3dLen( cross );
		if ( len < 1e-4 )
			continue;
		Vec3dScale( cross, 1.0 / len, cross );
		edist = Vec3dDotProduct( cross, q->poly->p[i] );
		if ( Vec3dDotProduct( cross, q->center ) > edist )
		{
			Vec3dFlip( cross, cross );
			edist = -edist;
		}
		if ( Vec3dDotProduct( pt, cross ) > edist + 0.5 )
			return false;
	}
	return true;
}

/*
  Returns true if a protruding boundary segment (a0, b0) on edge plane cross_e
  needs a closing skirt back to z = 0.
  Skips skirts on:
   - Concave inside corners (neighbor floor/wall extends across z >= 0 and seals it)
   - Coplanar meshtile neighbors (seamless continuation across BSP/doorway splits)
  Emits skirts on:
   - Convex outside corners (disjoint from neighbor on z <= 0, full 3D silhouette!)
   - Coplanar flat sface neighbors (caps protruding relief down to flat wall)
*/
static bool_t SegmentNeedsProtrudingSkirt( vec3d_t a0, vec3d_t b0, vec3d_t surf_norm, vec3d_t cross_e, hobj_t *self_obj, const char *self_tex_ident )
{
	int		i;
	vec3d_t		mid;

	Vec3dAdd( mid, a0, b0 );
	Vec3dScale( mid, 0.5, mid );

	for ( i = 0; i < g_world_poly_num; i++ )
	{
		poly_info_t	*q = &g_world_polys[i];
		fp_t		d;

		if ( q->obj == self_obj )
			continue;

		if ( !PointOnPolyPlaneAndInside( mid, q ) )
			continue;

		if ( fabs( Vec3dDotProduct( a0, q->norm ) - q->dist ) > 0.35 ||
		     fabs( Vec3dDotProduct( b0, q->norm ) - q->dist ) > 0.35 )
			continue;

		d = Vec3dDotProduct( q->norm, cross_e );
		if ( d < -0.05 )
		{
			// Concave inside corner: neighbor extends into +surf_norm side and seals the relief
			return false;
		}
		if ( fabs( d ) <= 0.05 && Vec3dDotProduct( q->norm, surf_norm ) > 0.95 &&
		     q->is_meshtile && self_tex_ident && !strcmp( q->tex_ident, self_tex_ident ) )
		{
			// Coplanar same-material meshtile neighbor across a BSP split: no internal wall
			return false;
		}
	}

	return true;
}

static bool_t FindConvexMeshtileOverlap( vec3d_t p0, vec3d_t p1, vec3d_t surf_norm, fp_t surf_dist, vec3d_t cross_e, hobj_t *self_obj, fp_t *out_t0, fp_t *out_t1, vec3d_t out_miter_norm )
{
	int		i, k;
	vec3d_t		edge, edir;
	fp_t		elen;

	Vec3dSub( edge, p1, p0 );
	elen = Vec3dLen( edge );
	if ( elen < 0.5 )
		return false;
	Vec3dScale( edir, 1.0 / elen, edge );

	for ( i = 0; i < g_world_poly_num; i++ )
	{
		poly_info_t	*q = &g_world_polys[i];
		fp_t		d, len, lo = 1e9, hi = -1e9, ov_lo, ov_hi;
		int		on_count = 0;
		vec3d_t		m;

		if ( q->obj == self_obj || !q->is_meshtile )
			continue;

		d = Vec3dDotProduct( q->norm, cross_e );
		if ( d <= 0.05 )
			continue;

		// Edge (p0, p1) must lie on neighbor q's plane
		if ( fabs( Vec3dDotProduct( p0, q->norm ) - q->dist ) > 0.35 ||
		     fabs( Vec3dDotProduct( p1, q->norm ) - q->dist ) > 0.35 )
			continue;

		// Project all vertices of q lying on surf_poly's plane & edge line onto edir
		for ( k = 0; k < q->poly->pointnum; k++ )
		{
			vec3d_t		rel, perp;
			fp_t		t;

			if ( fabs( Vec3dDotProduct( q->poly->p[k], surf_norm ) - surf_dist ) > 0.35 )
				continue;

			Vec3dSub( rel, q->poly->p[k], p0 );
			t = Vec3dDotProduct( rel, edir );
			Vec3dMA( perp, -t, edir, rel );
			if ( Vec3dLen( perp ) > 0.35 )
				continue;

			if ( t < lo ) lo = t;
			if ( t > hi ) hi = t;
			on_count++;
		}

		if ( on_count < 2 )
			continue;

		ov_lo = (lo < 0.0) ? 0.0 : lo;
		ov_hi = (hi > elen) ? elen : hi;
		if ( ov_hi - ov_lo <= 0.5 )
			continue;

		Vec3dSub( m, q->norm, surf_norm );
		len = Vec3dLen( m );
		if ( len > 1e-4 )
		{
			Vec3dScale( out_miter_norm, 1.0 / len, m );
			*out_t0 = ov_lo;
			*out_t1 = ov_hi;
			return true;
		}
	}

	return false;
}

/*
  Check if a polygon edge (p0, p1) is fully covered by a convex protruding
  meshtile neighbor (both full-height corners and shorter window/door jambs,
  plus longer walls after SplitPolyForPartialMiters splits them at T-ends).
*/
static bool_t FindConvexMeshtileMiter( vec3d_t p0, vec3d_t p1, vec3d_t surf_norm, fp_t surf_dist, vec3d_t cross_e, hobj_t *self_obj, vec3d_t out_miter_norm )
{
	vec3d_t		edge;
	fp_t		elen, t0, t1;

	Vec3dSub( edge, p1, p0 );
	elen = Vec3dLen( edge );
	if ( elen < 0.5 )
		return false;

	if ( !FindConvexMeshtileOverlap( p0, p1, surf_norm, surf_dist, cross_e, self_obj, &t0, &t1, out_miter_norm ) )
		return false;

	return ( t0 < 0.5 && t1 > elen - 0.5 );
}

/*
  Split a protruding meshtile polygon whenever an edge only partially meets a
  convex meshtile neighbor (e.g. a full-height wall passing a window/door jamb).
  Each resulting sub-polygon then has only full-edge convex miters, preventing
  both L-notches on jamb corners AND miter overlap onto coplanar sills/lintels.
*/
#define MAX_SUB_POLYS	( 32 )

static int SplitPolyForPartialMiters( polygon_t *surf_poly, vec3d_t norm, fp_t dist, hobj_t *self_obj, polygon_t **out_polys, int max_out )
{
	int		num = 1;
	int		idx;

	out_polys[0] = CopyPolygon( surf_poly );

	for ( idx = 0; idx < num; idx++ )
	{
		polygon_t	*sp = out_polys[idx];
		vec3d_t		center;
		int		i, j;
		bool_t		did_split = false;

		PolygonCenter( sp, center );

		for ( i = 0; i < sp->pointnum; i++ )
		{
			vec3d_t		edge, edir, cross, miter_norm;
			fp_t		elen, clen, edist, t0, t1;

			j = (i + 1 == sp->pointnum) ? 0 : (i + 1);
			Vec3dSub( edge, sp->p[j], sp->p[i] );
			elen = Vec3dLen( edge );
			if ( elen < 1.0 )
				continue;
			Vec3dScale( edir, 1.0 / elen, edge );

			Vec3dCrossProduct( cross, edge, norm );
			clen = Vec3dLen( cross );
			if ( clen < 1e-4 )
				continue;
			Vec3dScale( cross, 1.0 / clen, cross );
			edist = Vec3dDotProduct( cross, sp->p[i] );
			if ( Vec3dDotProduct( cross, center ) > edist )
				Vec3dFlip( cross, cross );

			if ( !FindConvexMeshtileOverlap( sp->p[i], sp->p[j], norm, dist, cross, self_obj, &t0, &t1, miter_norm ) )
				continue;

			// If only partial overlap on this edge, split sp perpendicular to edir at the interior cut point
			if ( (t0 > 0.5 || t1 < elen - 0.5) && num < max_out )
			{
				fp_t		t_cut = (t0 > 0.5) ? t0 : t1;
				vec3d_t		cut_pt;
				fp_t		cut_dist;
				polygon_t	*front = NULL, *back = NULL;

				Vec3dMA( cut_pt, t_cut, edir, sp->p[i] );
				cut_dist = Vec3dDotProduct( edir, cut_pt );
				SplitPolygon( sp, edir, cut_dist, &front, &back );

				if ( front && back && front->pointnum >= 3 && back->pointnum >= 3 )
				{
					FreePolygon( sp );
					out_polys[idx] = back;
					out_polys[num++] = front;
					did_split = true;
					break;
				}
				else
				{
					if ( front ) FreePolygon( front );
					if ( back ) FreePolygon( back );
				}
			}
		}

		if ( did_split )
			idx--; // re-check the back half for any additional cuts
	}

	return num;
}

static bool_t PointStrictlyInsideOriginalPoly( vec3d_t pt, polygon_t *orig_poly, vec3d_t norm )
{
	vec3d_t		center;
	int		i, j;

	PolygonCenter( orig_poly, center );
	for ( i = 0; i < orig_poly->pointnum; i++ )
	{
		vec3d_t		edge, cross;
		fp_t		len, edist;

		j = (i + 1 == orig_poly->pointnum) ? 0 : (i + 1);
		Vec3dSub( edge, orig_poly->p[j], orig_poly->p[i] );
		Vec3dCrossProduct( cross, edge, norm );
		len = Vec3dLen( cross );
		if ( len < 1e-4 )
			continue;
		Vec3dScale( cross, 1.0 / len, cross );
		edist = Vec3dDotProduct( cross, orig_poly->p[i] );
		if ( Vec3dDotProduct( cross, center ) > edist )
		{
			Vec3dFlip( cross, cross );
			edist = -edist;
		}
		// Must be strictly inside every exterior edge (not on boundary)
		if ( Vec3dDotProduct( pt, cross ) >= edist - 0.35 )
			return false;
	}
	return true;
}

static u_list_t * CopyPolygonList( u_list_t *src )
{
	u_list_t	*dst = U_NewList();
	u_list_iter_t	iter;
	polygon_t	*p;

	U_ListIterInit( &iter, src );
	for ( ; ( p = U_ListIterNext( &iter ) ) ; )
	{
		U_ListInsertAtHead( dst, CopyPolygon( p ) );
	}
	return dst;
}

static polygon_t * ExpandPolygonForMiter( polygon_t *in, vec3d_t norm, fp_t margin )
{
	polygon_t	*out;
	vec3d_t		center;
	int		i;

	out = CopyPolygon( in );
	PolygonCenter( in, center );

	for ( i = 0; i < out->pointnum; i++ )
	{
		vec3d_t		dir;
		fp_t		len;

		Vec3dSub( dir, out->p[i], center );
		Vec3dMA( dir, -Vec3dDotProduct( dir, norm ), norm, dir );
		len = Vec3dLen( dir );
		if ( len > 1e-4 )
		{
			Vec3dScale( dir, margin / len, dir );
			Vec3dAdd( out->p[i], out->p[i], dir );
		}
	}
	return out;
}

static void AddUniqueBorderVert( vec3d_t v, polygon_t *surf_poly, vec3d_t *border_verts, int *border_num, int max_border )
{
	int		i;
	vec3d_t		d;

	if ( *border_num >= max_border )
		return;

	// Skip original surf_poly corners (already present in polygon class)
	for ( i = 0; i < surf_poly->pointnum; i++ )
	{
		Vec3dSub( d, v, surf_poly->p[i] );
		if ( Vec3dLen( d ) < 0.15 )
			return;
	}

	// Skip duplicates
	for ( i = 0; i < *border_num; i++ )
	{
		Vec3dSub( d, v, border_verts[i] );
		if ( Vec3dLen( d ) < 0.15 )
			return;
	}

	Vec3dCopy( border_verts[*border_num], v );
	(*border_num)++;
}

static bool_t CalcPolygonNormal( polygon_t *p, vec3d_t out_norm )
{
	int		k;
	vec3d_t		e1, e2, c, sum;
	fp_t		len;

	Vec3dInit( sum, 0.0, 0.0, 0.0 );
	for ( k = 1; k < p->pointnum - 1; k++ )
	{
		Vec3dSub( e1, p->p[k], p->p[0] );
		Vec3dSub( e2, p->p[k+1], p->p[0] );
		Vec3dCrossProduct( c, e1, e2 );
		Vec3dAdd( sum, sum, c );
	}
	len = Vec3dLen( sum );
	if ( len < 1e-5 )
		return false;
	Vec3dScale( out_norm, 1.0 / len, sum );
	return true;
}

static void EmitOrientedSkirt( u_list_t *skirt_list, polygon_t *sk, vec3d_t edge_norm, fp_t da_plus_db )
{
	vec3d_t		sk_norm, want_norm;

	if ( da_plus_db < 0.0 )
		Vec3dFlip( want_norm, edge_norm );
	else
		Vec3dCopy( want_norm, edge_norm );

	if ( CalcPolygonNormal( sk, sk_norm ) && Vec3dDotProduct( sk_norm, want_norm ) > 0.0 )
	{
		int		f;
		vec3d_t		tmpv[4];
		for ( f = 0; f < sk->pointnum; f++ )
			Vec3dCopy( tmpv[f], sk->p[f] );
		for ( f = 0; f < sk->pointnum; f++ )
			Vec3dCopy( sk->p[f], tmpv[(sk->pointnum - 1) - f] );
	}

	U_ListInsertAtHead( skirt_list, sk );
}

static void ClipAndBuildBoundarySkirts( u_list_t *poly_list, polygon_t *surf_poly, polygon_t *orig_surf_poly, hobj_t *surf_poly_obj, const char *self_tex_ident, vec3d_t norm, fp_t dist, bool_t is_protruding, vec3d_t *border_verts, int *border_num, int max_border, vec3d_t *out_clip_norms, fp_t *out_clip_dists, int *out_clip_num )
{
	int		i, j, k, e, num_edges;
	vec3d_t		poly_center;
	vec3d_t		edge_norms[MAX_POLY_EDGE_PLANES];
	vec3d_t		edge_perp_norms[MAX_POLY_EDGE_PLANES];
	vec3d_t		edge_dirs[MAX_POLY_EDGE_PLANES];
	fp_t		edge_lens[MAX_POLY_EDGE_PLANES];
	fp_t		edge_dists[MAX_POLY_EDGE_PLANES];
	bool_t		edge_is_internal[MAX_POLY_EDGE_PLANES];
	int		edge_p0[MAX_POLY_EDGE_PLANES];
	int		edge_p1[MAX_POLY_EDGE_PLANES];

	u_list_iter_t	iter;
	polygon_t	*p;
	u_list_t	skirt_list;
	int		num_skirts = 0;
	int		num_skipped_concave = 0;
	int		num_mitered = 0;

	PolygonCenter( surf_poly, poly_center );

	// 1. Build outward clip planes (45-deg miter for convex meshtile-to-meshtile corners,
	//    perpendicular plane otherwise) and clip poly_list.
	num_edges = 0;
	for ( i = 0; i < surf_poly->pointnum && num_edges < MAX_POLY_EDGE_PLANES; i++ )
	{
		vec3d_t		edge, cross, clip_norm, emid;
		fp_t		edist, len, elen;

		j = (i + 1 == surf_poly->pointnum) ? 0 : (i + 1);
		Vec3dSub( edge, surf_poly->p[j], surf_poly->p[i] );
		elen = Vec3dLen( edge );
		if ( elen < 1e-4 )
			continue;

		Vec3dCrossProduct( cross, edge, norm );
		len = Vec3dLen( cross );
		if ( len < 1e-4 )
			continue;

		Vec3dScale( cross, 1.0 / len, cross );
		edist = Vec3dDotProduct( cross, surf_poly->p[i] );

		// Ensure perpendicular cross points outward (poly_center is strictly on back side)
		if ( Vec3dDotProduct( cross, poly_center ) > edist )
		{
			Vec3dFlip( cross, cross );
		}

		Vec3dAdd( emid, surf_poly->p[i], surf_poly->p[j] );
		Vec3dScale( emid, 0.5, emid );
		edge_is_internal[num_edges] = ( orig_surf_poly && orig_surf_poly != surf_poly &&
			PointStrictlyInsideOriginalPoly( emid, orig_surf_poly, norm ) );

		if ( is_protruding && !edge_is_internal[num_edges] &&
		     FindConvexMeshtileMiter( surf_poly->p[i], surf_poly->p[j], norm, dist, cross, surf_poly_obj, clip_norm ) )
		{
			edist = Vec3dDotProduct( clip_norm, surf_poly->p[i] );
			if ( Vec3dDotProduct( clip_norm, poly_center ) > edist )
			{
				Vec3dFlip( clip_norm, clip_norm );
				edist = -edist;
			}
			num_mitered++;
		}
		else
		{
			Vec3dCopy( clip_norm, cross );
			edist = Vec3dDotProduct( clip_norm, surf_poly->p[i] );
		}

		Vec3dCopy( edge_norms[num_edges], clip_norm );
		Vec3dCopy( edge_perp_norms[num_edges], cross );
		Vec3dScale( edge_dirs[num_edges], 1.0 / elen, edge );
		edge_lens[num_edges] = elen;
		edge_dists[num_edges] = edist;
		edge_p0[num_edges] = i;
		edge_p1[num_edges] = j;
		num_edges++;

		ClipPolygonList( poly_list, clip_norm, edist );
	}

	// 2. Drop any raw tile vertical wall lying completely on a boundary edge plane
	//    so the skirt generator builds clean, non-overlapping closing walls.
	U_ListIterInit( &iter, poly_list );
	for ( ; ( p = U_ListIterNext( &iter ) ) ; )
	{
		bool_t		on_boundary = false;

		for ( e = 0; e < num_edges; e++ )
		{
			bool_t		all_on = true;
			for ( k = 0; k < p->pointnum; k++ )
			{
				if ( fabs( Vec3dDotProduct( p->p[k], edge_norms[e] ) - edge_dists[e] ) > 0.05 )
				{
					all_on = false;
					break;
				}
			}
			if ( all_on )
			{
				on_boundary = true;
				break;
			}
		}

		if ( on_boundary )
		{
			U_ListIterRemoveGoPrev( &iter );
			FreePolygon( p );
		}
	}

	// 3. Emit closing skirts from every non-vertical tile polygon's boundary edges back to z = 0
	U_InitList( &skirt_list );
	U_ListIterInit( &iter, poly_list );
	for ( ; ( p = U_ListIterNext( &iter ) ) ; )
	{
		vec3d_t		p_norm;

		if ( !CalcPolygonNormal( p, p_norm ) )
			continue;

		// Skip interior vertical step walls; heightfield top/sloped faces cover every boundary span uniquely
		if ( fabs( Vec3dDotProduct( p_norm, norm ) ) <= 0.05 )
			continue;

		for ( k = 0; k < p->pointnum; k++ )
		{
			int		kn = (k + 1 == p->pointnum) ? 0 : (k + 1);
			vec3d_t		a, b;

			Vec3dCopy( a, p->p[k] );
			Vec3dCopy( b, p->p[kn] );

			for ( e = 0; e < num_edges; e++ )
			{
				vec3d_t		rel_a, rel_b;
				fp_t		ta, tb, elen_e = edge_lens[e];
				vec3d_t		pts[4];
				fp_t		ts[4];
				int		npts = 0, s;

				if ( fabs( Vec3dDotProduct( a, edge_norms[e] ) - edge_dists[e] ) > 0.2 ||
				     fabs( Vec3dDotProduct( b, edge_norms[e] ) - edge_dists[e] ) > 0.2 )
					continue;

				Vec3dSub( rel_a, a, surf_poly->p[edge_p0[e]] );
				Vec3dSub( rel_b, b, surf_poly->p[edge_p0[e]] );
				ta = Vec3dDotProduct( rel_a, edge_dirs[e] );
				tb = Vec3dDotProduct( rel_b, edge_dirs[e] );

				// Split segment (a, b) at edge endpoints t=0 and t=elen_e so any
				// protruding 45-deg miter beak overhanging past p0 or p1 gets its own
				// watertight closing triangle to the corner vertex!
				Vec3dCopy( pts[npts], a );
				ts[npts++] = ta;
				{
					fp_t	cuts[2] = { 0.0, elen_e };
					int	c0 = (ta <= tb) ? 0 : 1;
					int	c1 = 1 - c0;
					int	order[2] = { c0, c1 };
					int	ci;

					for ( ci = 0; ci < 2; ci++ )
					{
						fp_t tc = cuts[order[ci]];
						if ( (ta < tc - 0.05 && tb > tc + 0.05) || (tb < tc - 0.05 && ta > tc + 0.05) )
						{
							fp_t	frac = (tc - ta) / (tb - ta);
							vec3d_t	mp;
							mp[0] = a[0] + (b[0] - a[0]) * frac;
							mp[1] = a[1] + (b[1] - a[1]) * frac;
							mp[2] = a[2] + (b[2] - a[2]) * frac;
							Vec3dCopy( pts[npts], mp );
							ts[npts++] = tc;
						}
					}
				}
				Vec3dCopy( pts[npts], b );
				ts[npts++] = tb;

				for ( s = 0; s < npts - 1; s++ )
				{
					vec3d_t		sa, sb, a0, b0, seg, d0, d1;
					fp_t		da, db, tmid;
					polygon_t	*sk;

					Vec3dCopy( sa, pts[s] );
					Vec3dCopy( sb, pts[s + 1] );
					da = Vec3dDotProduct( sa, norm ) - dist;
					db = Vec3dDotProduct( sb, norm ) - dist;
					tmid = 0.5 * (ts[s] + ts[s + 1]);

					if ( fabs( da ) < 0.05 && fabs( db ) < 0.05 )
						continue;

					// Miter beak overhang past p0 or p1: close with exact triangle to corner!
					if ( tmid < -0.05 || tmid > elen_e + 0.05 )
					{
						vec3d_t	corner, eab;
						Vec3dSub( eab, sb, sa );
						if ( Vec3dLen( eab ) < 0.05 )
							continue;
						Vec3dCopy( corner, (tmid < 0.0) ? surf_poly->p[edge_p0[e]] : surf_poly->p[edge_p1[e]] );
						sk = NewPolygon( 3 );
						sk->pointnum = 3;
						Vec3dCopy( sk->p[0], sa );
						Vec3dCopy( sk->p[1], sb );
						Vec3dCopy( sk->p[2], corner );
						EmitOrientedSkirt( &skirt_list, sk, edge_norms[e], da + db );
						num_skirts++;
						continue;
					}

					// Main edge span [0, elen_e]
					if ( edge_is_internal[e] )
					{
						num_skipped_concave++;
						continue;
					}

					Vec3dMA( a0, ts[s], edge_dirs[e], surf_poly->p[edge_p0[e]] );
					Vec3dMA( b0, ts[s + 1], edge_dirs[e], surf_poly->p[edge_p0[e]] );

					// Snap endpoints near polygon corners to avoid micro-slivers
					Vec3dSub( d0, a0, surf_poly->p[edge_p0[e]] );
					Vec3dSub( d1, a0, surf_poly->p[edge_p1[e]] );
					if ( Vec3dLen( d0 ) < 0.15 ) Vec3dCopy( a0, surf_poly->p[edge_p0[e]] );
					else if ( Vec3dLen( d1 ) < 0.15 ) Vec3dCopy( a0, surf_poly->p[edge_p1[e]] );

					Vec3dSub( d0, b0, surf_poly->p[edge_p0[e]] );
					Vec3dSub( d1, b0, surf_poly->p[edge_p1[e]] );
					if ( Vec3dLen( d0 ) < 0.15 ) Vec3dCopy( b0, surf_poly->p[edge_p0[e]] );
					else if ( Vec3dLen( d1 ) < 0.15 ) Vec3dCopy( b0, surf_poly->p[edge_p1[e]] );

					Vec3dSub( seg, b0, a0 );
					if ( Vec3dLen( seg ) < 0.05 )
						continue;

					AddUniqueBorderVert( a0, orig_surf_poly ? orig_surf_poly : surf_poly, border_verts, border_num, max_border );
					AddUniqueBorderVert( b0, orig_surf_poly ? orig_surf_poly : surf_poly, border_verts, border_num, max_border );

					if ( is_protruding && !SegmentNeedsProtrudingSkirt( a0, b0, norm, edge_perp_norms[e], surf_poly_obj, self_tex_ident ) )
					{
						num_skipped_concave++;
						continue;
					}

					if ( fabs( da ) >= 0.05 && fabs( db ) >= 0.05 )
					{
						sk = NewPolygon( 4 );
						sk->pointnum = 4;
						Vec3dCopy( sk->p[0], sa );
						Vec3dCopy( sk->p[1], sb );
						Vec3dCopy( sk->p[2], b0 );
						Vec3dCopy( sk->p[3], a0 );
					}
					else if ( fabs( da ) >= 0.05 )
					{
						sk = NewPolygon( 3 );
						sk->pointnum = 3;
						Vec3dCopy( sk->p[0], sa );
						Vec3dCopy( sk->p[1], b0 );
						Vec3dCopy( sk->p[2], a0 );
					}
					else
					{
						sk = NewPolygon( 3 );
						sk->pointnum = 3;
						Vec3dCopy( sk->p[0], a0 );
						Vec3dCopy( sk->p[1], sb );
						Vec3dCopy( sk->p[2], b0 );
					}

					EmitOrientedSkirt( &skirt_list, sk, edge_norms[e], da + db );
					num_skirts++;
				}
				break;
			}
		}
	}

	// Move generated skirts into poly_list
	for ( ; ( p = U_ListRemoveAtHead( &skirt_list ) ) ; )
	{
		U_ListInsertAtHead( poly_list, p );
	}

	if ( out_clip_norms && out_clip_dists && out_clip_num )
	{
		for ( e = 0; e < num_edges && *out_clip_num < MAX_POLY_EDGE_PLANES; e++ )
		{
			Vec3dCopy( out_clip_norms[*out_clip_num], edge_norms[e] );
			out_clip_dists[*out_clip_num] = edge_dists[e];
			(*out_clip_num)++;
		}
	}

	printf( " skirts: %d (skipped_concave/coplanar: %d, mitered_edges: %d), border_verts: %d\n", num_skirts, num_skipped_concave, num_mitered, *border_num );
}

/*
  ==============================
  BuildMeshTileShape

  ==============================
*/

hobj_t * BuildMeshTileShape( hobj_t *surf_poly, hobj_t *plane, hobj_t *texdef, hpair_t *mat_pair, u_list_t *poly_list, vec3d_t *border_verts, int border_num )
{
	hobj_t		*shape;
	hobj_t		*polygon;
	hobj_t		*meshtile;
	int		i;
	char		tt[64];

	shape = EasyNewClass( "shape" );

	InsertHPair( shape, NewHPair2( "string", "tess_name", "meshtile" ) );

	polygon = DeepCopyClass( surf_poly );
	RemoveAndDestroyAllHPairsOfKey( polygon, "plane" );
	RemoveAndDestroyAllHPairsOfKey( polygon, "texdef" );
	EasyNewClsref( polygon, "plane", plane );

	InsertClass( shape, polygon );

	if ( mat_pair )
	{
		InsertHPair( shape, NewHPair2( "ref", "material", mat_pair->value ) );
	}
	else
	{
		InsertHPair( shape, NewHPair2( "ref", "material", "default" ) );
	}

	{
		hobj_t		*texdef0;

		texdef0 = EasyNewClass( "proj_texdef0" );
		InsertClass( shape, texdef0 );
		
		EasyNewClsref( texdef0, "texdef", texdef );
	}


	meshtile = EasyNewClass( "meshtile" );
	if ( border_verts && border_num > 0 )
	{
		EasyNewInt( meshtile, "border_num", border_num );
		for ( i = 0; i < border_num; i++ )
		{
			sprintf( tt, "b%d", i );
			EasyNewVec3d( meshtile, tt, border_verts[i] );
		}
	}
	InsertClass( shape, meshtile );

	return shape;
}

static void ProcessMeshTileSurface(
	hobj_t *surf_poly_obj,
	hobj_t *plane,
	hobj_t *texdef,
	hobj_t *meshtile,
	hpair_t *mat_pair,
	hobj_t *c5_brush,
	hobj_t *c5_surf,
	hmanager_t *plane_hm,
	const char *path_name,
	hobj_t *shape_root,
	int *num_total_tris )
{
	int		i, j;
	vec3d_t		norm;
	fp_t		dist;

	hobj_t		*plane2;
	vec3d_t		norm2;
	fp_t		dist2;
	hobj_search_iterator_t	surf2_iter;
	hobj_t		*surf2;
	int		s_contents;

	fp_t		rotate;
	vec2d_t		shift;
	vec2d_t		scale;
	vec2d_t		vec0, vec1;

	fp_t		u_size, v_size, height, z_offset;
	u_list_t	*raw_poly_list;
	u_list_t	*base_tile_mesh;
	polygon_t	*surf_poly;
	hpair_t		*pair;
	hobj_t		*shape;
	char		tt[256];

	vec3d_t		border_verts[MAX_BORDER_VERTS];
	int		border_num = 0;
	vec3d_t		clip_norms[MAX_POLY_EDGE_PLANES];
	fp_t		clip_dists[MAX_POLY_EDGE_PLANES];
	int		clip_num = 0;

	surf_poly = CreatePolygonFromClass( surf_poly_obj );

	EasyFindVec3d( norm, plane, "norm" );
	EasyFindFloat( &dist, plane, "dist" );
	EasyFindVec2d( shift, texdef, "shift" );
	EasyFindVec2d( vec0, texdef, "vec0" );
	EasyFindVec2d( vec1, texdef, "vec1" );

	if ( vec0[0] == 0.0 && vec0[1] == 0.0 )
		vec0[0] = 1.0;
	if ( vec1[0] == 0.0 && vec1[1] == 0.0 )
		vec1[1] = 1.0;

	EasyFindVec2d( scale, texdef, "scale" );
	EasyFindFloat( &rotate, texdef, "rotate" );

	EasyFindFloat( &u_size, meshtile, "u_size" );
	EasyFindFloat( &v_size, meshtile, "v_size" );
	EasyFindFloat( &height, meshtile, "height" );

	// Optional z_offset:
	//   - normal brush polygons default to 0.0 (protruding z in [0, +height]: full 3D outside-corner silhouette, zero z-fighting)
	//   - legacy c5 brushes default to -height (recessed z in [-height, 0])
	pair = FindHPair( meshtile, "z_offset" );
	if ( pair )
		HPairCastToFloat_safe( &z_offset, pair );
	else
		z_offset = c5_brush ? -height : 0.0;

	pair = FindHPair( meshtile, "raw_path" );
	if ( !pair )
		Error( "missing key 'raw_path'\n" );
	sprintf( tt, "%s/%s", path_name, pair->value );
	raw_poly_list = ReadPolygonList( tt );
	if ( !raw_poly_list )
		Error( "can't load raw polygons\n" );

	printf( "%s: %d raw polygons/tile \n", pair->value, U_ListLength( raw_poly_list ) );
	NormalizePolygonList( raw_poly_list );
	{
		vec3d_t		scl;
		scl[0] = u_size;
		scl[1] = v_size;
		scl[2] = height;
		ScalePolygonList( raw_poly_list, scl );
	}
	{
		vec3d_t		shf;
		shf[0] = 0.0;
		shf[1] = 0.0;
		shf[2] = z_offset;
		ShiftPolygonList( raw_poly_list, shf );
	}

	if ( !c5_brush && z_offset >= -0.05 )
	{
		polygon_t *scan_poly = ExpandPolygonForMiter( surf_poly, norm, height * 2.0 + 2.0 );
		base_tile_mesh = GenBaseTileMesh( scan_poly, norm, dist, vec0, vec1, shift, raw_poly_list, u_size, v_size, rotate, scale );
		FreePolygon( scan_poly );
	}
	else
	{
		base_tile_mesh = GenBaseTileMesh( surf_poly, norm, dist, vec0, vec1, shift, raw_poly_list, u_size, v_size, rotate, scale );
	}

	if ( c5_brush )
	{
		// Legacy c5 brush mode: clip against sibling surfaces and miter planes
		InitClassSearchIterator( &surf2_iter, c5_brush, "surface" );
		for ( ; ( surf2 = SearchGetNextClass( &surf2_iter ) ) ; )
		{
			if ( surf2 == c5_surf )
				continue;

			EasyFindInt( &s_contents, surf2, "content" );
			if ( !(s_contents & 32) )
				continue;

			plane2 = EasyLookupClsref( surf2, "plane", plane_hm );
			EasyFindVec3d( norm2, plane2, "norm" );
			EasyFindFloat( &dist2, plane2, "dist" );

			ClipPolygonList( base_tile_mesh, norm2, dist2 );
		}

		for ( i = 0; i < surf_poly->pointnum; i++ )
		{
			j = (i+1==surf_poly->pointnum)?0:(i+1);

			InitClassSearchIterator( &surf2_iter, c5_brush, "surface" );
			for ( ; ( surf2 = SearchGetNextClass( &surf2_iter ) ) ; )
			{
				if ( surf2 == c5_surf )
					continue;

				plane2 = EasyLookupClsref( surf2, "plane", plane_hm );
				EasyFindVec3d( norm2, plane2, "norm" );
				EasyFindFloat( &dist2, plane2, "dist" );

				if ( fabs(Vec3dDotProduct( surf_poly->p[i], norm2 )-dist2 ) < 0.1 &&
				     fabs(Vec3dDotProduct( surf_poly->p[j], norm2 )-dist2 ) < 0.1 )
				{
					vec3d_t		delta1, delta2;
					vec3d_t		cross;

					Vec3dSub( delta1, surf_poly->p[j], surf_poly->p[i] );
					Vec3dAdd( delta2, norm, norm2 );
					Vec3dUnify( delta1 );
					Vec3dUnify( delta2 );

					Vec3dCrossProduct( cross, delta1, delta2 );
					Vec3dUnify( cross );

					dist2 = Vec3dInitPlane2( cross, surf_poly->p[i] );
					ClipPolygonList( base_tile_mesh, cross, dist2 );
					break;
				}
			}
		}
	}
	else
	{
		// Normal brush polygon mode: split along any partial convex meshtile T-ends
		// so every sub-polygon gets clean 45-deg miters on convex corners AND
		// zero overlap onto adjacent coplanar sills/lintels.
		bool_t		is_protruding = ( z_offset >= -0.05 );
		polygon_t	*sub_polys[MAX_SUB_POLYS];
		int		num_sub = 1;

		border_num = 0;
		clip_num = 0;

		if ( is_protruding )
			num_sub = SplitPolyForPartialMiters( surf_poly, norm, dist, surf_poly_obj, sub_polys, MAX_SUB_POLYS );
		else
			sub_polys[0] = CopyPolygon( surf_poly );

		if ( num_sub == 1 )
		{
			ClipAndBuildBoundarySkirts( base_tile_mesh, sub_polys[0], surf_poly, surf_poly_obj, meshtile->name, norm, dist, is_protruding, border_verts, &border_num, MAX_BORDER_VERTS, clip_norms, clip_dists, &clip_num );
			FreePolygon( sub_polys[0] );
		}
		else
		{
			u_list_t	*combined = U_NewList();
			int		si;
			polygon_t	*mp;

			printf( " split into %d sub-polys for partial convex miters\n", num_sub );
			for ( si = 0; si < num_sub; si++ )
			{
				u_list_t	*sub_mesh = CopyPolygonList( base_tile_mesh );
				ClipAndBuildBoundarySkirts( sub_mesh, sub_polys[si], surf_poly, surf_poly_obj, meshtile->name, norm, dist, is_protruding, border_verts, &border_num, MAX_BORDER_VERTS, clip_norms, clip_dists, &clip_num );
				for ( ; ( mp = U_ListRemoveAtHead( sub_mesh ) ) ; )
					U_ListInsertAtHead( combined, mp );
				U_FreeList( sub_mesh );
				FreePolygon( sub_polys[si] );
			}
			for ( ; ( mp = U_ListRemoveAtHead( base_tile_mesh ) ) ; )
				FreePolygon( mp );
			U_FreeList( base_tile_mesh );
			base_tile_mesh = combined;
		}
	}

	shape = BuildMeshTileShape( surf_poly_obj, plane, texdef, mat_pair, base_tile_mesh, border_verts, border_num );
	BuildTriMesh( shape, base_tile_mesh, clip_norms, clip_dists, clip_num );
	InsertClass( shape_root, shape );

	*num_total_tris += U_ListLength( base_tile_mesh );
}

/*
  ==================================================
  Static Environment Models (Wavefront .obj -> glmesh)

  ==================================================
*/
#define SM_MAX_VERTS	( 65536 )
#define SM_MAX_TRIS	( 32768 )
#define SM_MAX_GROUPS	( 32 )

typedef struct sm_tri_s
{
	vec3d_t		pos[3];
	vec3d_t		norm[3];
	vec2d_t		uv[3];
	vec3d_t		col[3];
	int		group;
} sm_tri_t;

static void SM_TransformPoint( vec3d_t out, vec3d_t in, vec3d_t scale, vec3d_t angles_deg, vec3d_t origin )
{
	fp_t	sx = in[0] * scale[0];
	fp_t	sy = in[1] * scale[1];
	fp_t	sz = in[2] * scale[2];

	fp_t	pitch = angles_deg[0] * (M_PI / 180.0);
	fp_t	yaw   = angles_deg[1] * (M_PI / 180.0);
	fp_t	roll  = angles_deg[2] * (M_PI / 180.0);

	fp_t	cp = cos( pitch ), sp = sin( pitch );
	fp_t	cy = cos( yaw ),   syw = sin( yaw );
	fp_t	cr = cos( roll ),  sr = sin( roll );

	// Roll (Z), Pitch (X), Yaw (Y)
	fp_t	x1 = sx * cr - sy * sr;
	fp_t	y1 = sx * sr + sy * cr;
	fp_t	z1 = sz;

	fp_t	x2 = x1;
	fp_t	y2 = y1 * cp - z1 * sp;
	fp_t	z2 = y1 * sp + z1 * cp;

	fp_t	x3 =  x2 * cy + z2 * syw;
	fp_t	y3 =  y2;
	fp_t	z3 = -x2 * syw + z2 * cy;

	out[0] = x3 + origin[0];
	out[1] = y3 + origin[1];
	out[2] = z3 + origin[2];
}

static void SM_TransformNormal( vec3d_t out, vec3d_t in, vec3d_t scale, vec3d_t angles_deg )
{
	fp_t	sx = (fabs(scale[0]) > 1e-6) ? (in[0] / scale[0]) : in[0];
	fp_t	sy = (fabs(scale[1]) > 1e-6) ? (in[1] / scale[1]) : in[1];
	fp_t	sz = (fabs(scale[2]) > 1e-6) ? (in[2] / scale[2]) : in[2];
	vec3d_t	tmp = { sx, sy, sz };
	vec3d_t	zero = { 0, 0, 0 };
	vec3d_t	unit = { 1, 1, 1 };
	fp_t	len;

	SM_TransformPoint( out, tmp, unit, angles_deg, zero );
	len = Vec3dLen( out );
	if ( len > 1e-6 )
		Vec3dScale( out, 1.0 / len, out );
	else
		Vec3dInit( out, 0.0, 1.0, 0.0 );
}

static void SM_ParseFaceToken( const char *tok, int *iv, int *ivt, int *ivn )
{
	const char *s1, *s2;
	*iv = *ivt = *ivn = 0;
	*iv = atoi( tok );
	s1 = strchr( tok, '/' );
	if ( !s1 )
		return;
	if ( *(s1 + 1) != '/' && *(s1 + 1) != '\0' )
		*ivt = atoi( s1 + 1 );
	s2 = strchr( s1 + 1, '/' );
	if ( s2 && *(s2 + 1) != '\0' )
		*ivn = atoi( s2 + 1 );
}

static int SM_AllocBytes( int bytes )
{
	int	ofs;
	// 4-byte align
	glmesh_ofs = (glmesh_ofs + 3) & ~3;
	ofs = glmesh_ofs;
	if ( glmesh_ofs + bytes >= (int)sizeof( glmesh_base ) )
		Error( "glmesh_base overflow (%d bytes)\n", glmesh_ofs + bytes );
	glmesh_ofs += bytes;
	return ofs;
}

static int ProcessStaticMeshes( hobj_t *at_root, const char *path_name, hobj_t *shape_root, int *num_total_tris, const char *at_type, const char *out_tess_name )
{
	hobj_search_iterator_t	iter;
	hobj_t			*at;
	int			num_shapes = 0;
	bool_t			is_sky_mesh = ( strcmp( out_tess_name, "sky_mesh" ) == 0 );

	vec3d_t		*v_buf = (vec3d_t *)malloc( sizeof( vec3d_t ) * SM_MAX_VERTS );
	vec3d_t		*vc_buf = (vec3d_t *)malloc( sizeof( vec3d_t ) * SM_MAX_VERTS );
	vec2d_t		*vt_buf = (vec2d_t *)malloc( sizeof( vec2d_t ) * SM_MAX_VERTS );
	vec3d_t		*vn_buf = (vec3d_t *)malloc( sizeof( vec3d_t ) * SM_MAX_VERTS );
	sm_tri_t	*t_buf = (sm_tri_t *)malloc( sizeof( sm_tri_t ) * SM_MAX_TRIS );

	if ( !v_buf || !vc_buf || !vt_buf || !vn_buf || !t_buf )
		Error( "out of memory for static_mesh loader\n" );

	InitClassSearchIterator( &iter, at_root, (char *)at_type );
	for ( ; ( at = SearchGetNextClass( &iter ) ) ; )
	{
		hpair_t		*pair;
		vec3d_t		origin = { 0, 0, 0 };
		vec3d_t		angles = { 0, 0, 0 };
		vec3d_t		scale = { 1, 1, 1 };
		char		model_path[512];
		char		collision[64] = "bbox";
		char		mat_override[128] = "";
		int		cast_shadows = is_sky_mesh ? 0 : 1;
		int		receive_sky_light = is_sky_mesh ? 1 : 0;
		int		emissive = 0;
		int		has_baked_vcol = 0;

		if ( is_sky_mesh )
			strcpy( collision, "none" );

		char		group_mtls[SM_MAX_GROUPS][128];
		int		num_groups = 0;
		int		cur_group = 0;
		int		nv = 0, nvt = 0, nvn = 0, nt = 0;

		FILE		*fp;
		char		line[1024];
		int		g;

		pair = FindHPair( at, "model" );
		if ( !pair )
			Error( "static_mesh '%s' missing 'model'\n", at->name );
		sprintf( model_path, "%s/%s", path_name, pair->value );

		if ( (pair = FindHPair( at, "origin" )) )
			HPairCastToVec3d_safe( origin, pair );
		if ( (pair = FindHPair( at, "angles" )) )
			HPairCastToVec3d_safe( angles, pair );
		if ( (pair = FindHPair( at, "scale" )) )
			HPairCastToVec3d_safe( scale, pair );
		if ( !is_sky_mesh )
		{
			if ( (pair = FindHPair( at, "collision" )) )
			{
				strncpy( collision, pair->value, sizeof( collision ) - 1 );
				collision[sizeof( collision ) - 1] = '\0';
			}
			if ( (pair = FindHPair( at, "cast_shadows" )) )
				HPairCastToInt_safe( &cast_shadows, pair );
			if ( (pair = FindHPair( at, "receive_sky_light" )) )
				HPairCastToInt_safe( &receive_sky_light, pair );
			if ( (pair = FindHPair( at, "emissive" )) )
				HPairCastToInt_safe( &emissive, pair );
		}
		if ( (pair = FindHPair( at, "material" )) )
		{
			strncpy( mat_override, pair->value, sizeof( mat_override ) - 1 );
			mat_override[sizeof( mat_override ) - 1] = '\0';
		}

		fp = fopen( model_path, "r" );
		if ( !fp )
			Error( "static_mesh '%s': can't open '%s'\n", at->name, model_path );

		strcpy( group_mtls[0], mat_override[0] ? mat_override : "metal/metal11_3" );
		num_groups = 1;
		cur_group = 0;

		while ( fgets( line, sizeof( line ), fp ) )
		{
			char	*s = line;
			while ( *s == ' ' || *s == '\t' ) s++;

			if ( s[0] == 'v' && s[1] == ' ' )
			{
				if ( nv < SM_MAX_VERTS )
				{
					float cr = 1.0f, cg = 1.0f, cb = 1.0f;
					int nread = sscanf( s + 2, "%f %f %f %f %f %f",
						&v_buf[nv][0], &v_buf[nv][1], &v_buf[nv][2],
						&cr, &cg, &cb );
					if ( nread >= 6 )
					{
						vc_buf[nv][0] = cr;
						vc_buf[nv][1] = cg;
						vc_buf[nv][2] = cb;
						has_baked_vcol = 1;
					}
					else
					{
						vc_buf[nv][0] = 1.0f;
						vc_buf[nv][1] = 1.0f;
						vc_buf[nv][2] = 1.0f;
					}
					nv++;
				}
			}
			else if ( s[0] == 'v' && s[1] == 't' && s[2] == ' ' )
			{
				if ( nvt < SM_MAX_VERTS )
				{
					sscanf( s + 3, "%f %f", &vt_buf[nvt][0], &vt_buf[nvt][1] );
					nvt++;
				}
			}
			else if ( s[0] == 'v' && s[1] == 'n' && s[2] == ' ' )
			{
				if ( nvn < SM_MAX_VERTS )
				{
					sscanf( s + 3, "%f %f %f", &vn_buf[nvn][0], &vn_buf[nvn][1], &vn_buf[nvn][2] );
					nvn++;
				}
			}
			else if ( !strncmp( s, "usemtl ", 7 ) )
			{
				char	mname[128];
				if ( sscanf( s + 7, "%127s", mname ) == 1 )
				{
					const char *eff = mat_override[0] ? mat_override : mname;
					int found = -1;
					for ( g = 0; g < num_groups; g++ )
					{
						if ( !strcmp( group_mtls[g], eff ) )
						{
							found = g;
							break;
						}
					}
					if ( found >= 0 )
						cur_group = found;
					else if ( num_groups < SM_MAX_GROUPS )
					{
						cur_group = num_groups;
						strcpy( group_mtls[num_groups++], eff );
					}
				}
			}
			else if ( s[0] == 'f' && s[1] == ' ' )
			{
				char	toks[16][64];
				int	ntok = 0;
				char	*p = s + 2;
				int	k;

				while ( *p && ntok < 16 )
				{
					int	tl = 0;
					while ( *p == ' ' || *p == '\t' || *p == '\r' || *p == '\n' ) p++;
					if ( !*p ) break;
					while ( *p && *p != ' ' && *p != '\t' && *p != '\r' && *p != '\n' && tl < 63 )
						toks[ntok][tl++] = *p++;
					toks[ntok][tl] = '\0';
					ntok++;
				}

				for ( k = 1; k + 1 < ntok && nt < SM_MAX_TRIS; k++ )
				{
					int		idx[3] = { 0, k, k + 1 };
					int		c;
					sm_tri_t	*tr = &t_buf[nt];
					bool_t		have_n = true;

					tr->group = cur_group;
					for ( c = 0; c < 3; c++ )
					{
						int	iv, ivt, ivn;
						SM_ParseFaceToken( toks[idx[c]], &iv, &ivt, &ivn );
						if ( iv < 0 ) iv = nv + iv + 1;
						if ( ivt < 0 ) ivt = nvt + ivt + 1;
						if ( ivn < 0 ) ivn = nvn + ivn + 1;

						if ( iv < 1 || iv > nv )
							Error( "static_mesh '%s': vertex index %d out of range\n", model_path, iv );
						SM_TransformPoint( tr->pos[c], v_buf[iv - 1], scale, angles, origin );
						Vec3dCopy( tr->col[c], vc_buf[iv - 1] );

						if ( ivt >= 1 && ivt <= nvt )
						{
							tr->uv[c][0] = vt_buf[ivt - 1][0];
							tr->uv[c][1] = vt_buf[ivt - 1][1];
						}
						else
						{
							tr->uv[c][0] = 0.0;
							tr->uv[c][1] = 0.0;
						}

						if ( ivn >= 1 && ivn <= nvn )
							SM_TransformNormal( tr->norm[c], vn_buf[ivn - 1], scale, angles );
						else
							have_n = false;
					}

					if ( !have_n )
					{
						vec3d_t	e1, e2, fn;
						fp_t	fl;
						Vec3dSub( e1, tr->pos[1], tr->pos[0] );
						Vec3dSub( e2, tr->pos[2], tr->pos[0] );
						Vec3dCrossProduct( fn, e1, e2 );
						fl = Vec3dLen( fn );
						if ( fl > 1e-6 ) Vec3dScale( fn, 1.0 / fl, fn );
						else Vec3dInit( fn, 0.0, 1.0, 0.0 );
						for ( c = 0; c < 3; c++ )
							Vec3dCopy( tr->norm[c], fn );
					}

					nt++;
				}
			}
		}
		fclose( fp );

		// Emit one static_mesh shape per non-empty material group
		for ( g = 0; g < num_groups; g++ )
		{
			int		g_tris = 0, t, c, vi;
			int		nverts, ofs_v, ofs_n, ofs_uv, ofs_col, ofs_vr, ofs_cmd;
			vec3d_t		*out_v, *out_n, *out_col;
			vec2d_t		*out_uv;
			int		*out_vr, *out_cmd;
			vec3d_t		bmin, bmax;
			hobj_t		*shape, *glmesh;

			for ( t = 0; t < nt; t++ )
				if ( t_buf[t].group == g )
					g_tris++;
			if ( g_tris == 0 )
				continue;

			nverts = g_tris * 3;
			ofs_v   = SM_AllocBytes( nverts * sizeof( vec3d_t ) );
			ofs_n   = SM_AllocBytes( nverts * sizeof( vec3d_t ) );
			ofs_uv  = SM_AllocBytes( nverts * sizeof( vec2d_t ) );
			ofs_col = SM_AllocBytes( nverts * sizeof( vec3d_t ) );
			ofs_vr  = SM_AllocBytes( nverts * sizeof( int ) );
			ofs_cmd = SM_AllocBytes( 3 * sizeof( int ) );

			out_v   = (vec3d_t *)&glmesh_base[ofs_v];
			out_n   = (vec3d_t *)&glmesh_base[ofs_n];
			out_uv  = (vec2d_t *)&glmesh_base[ofs_uv];
			out_col = (vec3d_t *)&glmesh_base[ofs_col];
			out_vr  = (int *)&glmesh_base[ofs_vr];
			out_cmd = (int *)&glmesh_base[ofs_cmd];

			Vec3dInitBB( bmin, bmax, 999999.9 );
			vi = 0;
			for ( t = 0; t < nt; t++ )
			{
				if ( t_buf[t].group != g )
					continue;
				for ( c = 0; c < 3; c++ )
				{
					Vec3dCopy( out_v[vi], t_buf[t].pos[c] );
					Vec3dCopy( out_n[vi], t_buf[t].norm[c] );
					out_uv[vi][0] = t_buf[t].uv[c][0];
					out_uv[vi][1] = t_buf[t].uv[c][1];
					Vec3dCopy( out_col[vi], t_buf[t].col[c] );
					out_vr[vi] = vi;
					Vec3dAddToBB( bmin, bmax, out_v[vi] );
					vi++;
				}
			}
			out_cmd[0] = 1; // BE_CMD_TRIANGLES
			out_cmd[1] = nverts;
			out_cmd[2] = 0; // BE_CMD_END

			shape = EasyNewClass( "shape" );
			InsertHPair( shape, NewHPair2( "string", "tess_name", (char *)out_tess_name ) );
			InsertHPair( shape, NewHPair2( "string", "texture", group_mtls[g] ) );
			InsertHPair( shape, NewHPair2( "string", "collision", collision ) );
			EasyNewInt( shape, "cast_shadows", cast_shadows );
			EasyNewInt( shape, "receive_sky_light", receive_sky_light );
			EasyNewInt( shape, "emissive", emissive );
			if ( has_baked_vcol )
				EasyNewInt( shape, "baked_color", 1 );
			EasyNewVec3d( shape, "min", bmin );
			EasyNewVec3d( shape, "max", bmax );

			glmesh = EasyNewClass( "glmesh" );
			EasyNewInt( glmesh, "ofs_vertex", ofs_v );
			EasyNewInt( glmesh, "num_vertex", nverts );
			EasyNewInt( glmesh, "ofs_normal", ofs_n );
			EasyNewInt( glmesh, "num_normal", nverts );
			EasyNewInt( glmesh, "ofs_uv", ofs_uv );
			EasyNewInt( glmesh, "num_uv", nverts );
			EasyNewInt( glmesh, "ofs_color", ofs_col );
			EasyNewInt( glmesh, "num_color", nverts );
			EasyNewInt( glmesh, "ofs_vref", ofs_vr );
			EasyNewInt( glmesh, "num_vref", nverts );
			EasyNewInt( glmesh, "ofs_cmd", ofs_cmd );
			EasyNewInt( glmesh, "num_cmd", 3 );
			InsertClass( shape, glmesh );

			InsertClass( shape_root, shape );
			*num_total_tris += g_tris;
			num_shapes++;
		}
	}

	free( v_buf );
	free( vc_buf );
	free( vt_buf );
	free( vn_buf );
	free( t_buf );
	return num_shapes;
}

int main( int argc, char *argv[] )
{
	char		*in_brush_name;
	char		*in_poly_name;
	char		*in_at_name;
	char		*out_shape_name;
	char		*out_glmesh_name;
	char		*in_plane_name;
	char		*in_texdef_name;
	char		*in_texture_name;
	char		*in_tm_name;
	char		*path_name;
	
	hobj_t		*brush_root = NULL;	
	hobj_t		*poly_root = NULL;
	hobj_t		*at_root = NULL;
	hmanager_t	*plane_hm;
	hmanager_t	*texdef_hm;
	hmanager_t	*texture_hm;
	hobj_t		*tm_root;
	hobj_t		*meshtile_root;

	hobj_search_iterator_t	brush_iter;
	hobj_search_iterator_t	surf_iter;
	hobj_search_iterator_t	poly_iter;
	hobj_t		*brush;
	hobj_t		*surf;
	hobj_t		*poly_obj;
	
	hobj_t		*shape_root;
	FILE		*h;

	int		num_total_tris;
	int		num_poly_shapes = 0;

	char		tt[256];


	gld = GLD_BeginSession( "xxx" );
	GLD_StartRecord( gld );
	GLD_BeginList( gld, "polys", "line" );

	puts( "===== meshtile1 - create meshtiles from surfaces =====" );
	SetCmdArgs( argc, argv );

	if ( argc == 1 )
	{
		puts( "usage:" );
		puts( " -i	: input c5 bspbrush class (optional if -ipoly given)" );
		puts( " -ipoly	: input merged polygon class for normal-brush meshtiles (optional)" );
		puts( " -o	: output shape class" );
		puts( " -obin	: output glmesh binary" );
		puts( " -pl	: input plane class" );
		puts( " -td	: input texdef class" );
		puts( " -tx	: input texture class" );
		puts( " -tm	: input texture material class" );
		puts( " -path	: config path to ./shape_config and ./meshtiles" );

		exit(-1);
	}

	in_brush_name = GetCmdOpt2( "-i" );
	in_poly_name = GetCmdOpt2( "-ipoly" );
	in_at_name = GetCmdOpt2( "-iat" );
	out_shape_name = GetCmdOpt2( "-o" );
	out_glmesh_name = GetCmdOpt2( "-obin" );
	in_plane_name = GetCmdOpt2( "-pl" );
	in_texdef_name = GetCmdOpt2( "-td" );
	in_texture_name = GetCmdOpt2( "-tx" );
	in_tm_name = GetCmdOpt2( "-tm" );
	path_name = GetCmdOpt2( "-path" );

	if ( !in_brush_name && !in_poly_name )
		Error( "no input bspbrush (-i) or polygon (-ipoly) class\n" );
	if ( !out_shape_name )
		Error( "no output shape class\n" );
	if ( !out_glmesh_name )
		Error( "no output glmesh binary\n" );
	if ( !in_plane_name )
		Error( "no input plane class\n" );
	if ( !in_texdef_name )
		Error( "no input texdef class\n" );
	if ( !in_texture_name )
		Error( "no input texture class\n" );
	if ( !in_tm_name )
		Error( "no input texture material class\n" );
	if ( !path_name )
		Error( "no config path\n" );

	if ( in_brush_name )
	{
		brush_root = ReadClassFile( in_brush_name );
		if ( !brush_root )
			Error( "can't read bspbrush class\n" );
	}
	if ( in_poly_name )
	{
		poly_root = ReadClassFile( in_poly_name );
		if ( !poly_root )
			Error( "can't read polygon class '%s'\n", in_poly_name );
	}
	if ( in_at_name )
	{
		at_root = ReadClassFile( in_at_name );
	}

	texdef_hm = NewHManagerLoadClass( in_texdef_name );
	if ( !texdef_hm )
		Error( "can't read texdef class\n" );

	plane_hm = ReadPlaneClass( in_plane_name );

	texture_hm = NewHManagerLoadClass( in_texture_name );
	if ( !texture_hm )
		Error( "can't read texture class\n" );

	tm_root = ReadClassFile( in_tm_name );
	if ( !tm_root )
		Error( "can't read texture material class" );

	sprintf( tt, "%s/shape_config/meshtile.hobj", path_name );
	meshtile_root = ReadClassFile( tt );
	if ( !meshtile_root )
		Error( "can't read meshtile class ( %s )\n", tt );


	shape_root = NewClass( "shapes", "meshtiles0" );
	num_total_tris = 0;

	//
	// 1. Legacy c5 brushes
	//
	if ( brush_root )
	{
		InitClassSearchIterator( &brush_iter, brush_root, "bspbrush" );
		for ( ; ( brush = SearchGetNextClass( &brush_iter ) ) ; )
		{
			int		b_contents;
			int		num_surf;

			EasyFindInt( &b_contents, brush, "content" );
			if ( b_contents != 5 )
				continue;

			InitClassSearchIterator( &surf_iter, brush, "surface" );
			for ( num_surf = 0; ( surf = SearchGetNextClass( &surf_iter ) ) ; num_surf++ )
			{
				int	s_contents;
				hobj_t	*plane, *texdef, *texture, *meshtile, *surf_poly_obj;
				hpair_t	*pair, *mat_pair;

				EasyFindInt( &s_contents, surf, "content" );
				if ( !(s_contents & 32) )
					continue;

				plane = EasyLookupClsref( surf, "plane", plane_hm );
				texdef = EasyLookupClsref( surf, "texdef", texdef_hm );
				texture = EasyLookupClsref( texdef, "texture", texture_hm );

				pair = FindHPair( texture, "ident" );
				if ( !pair )
					Error( "missing key 'ident'\n" );

				meshtile = FindClass( meshtile_root, pair->value );
				if ( !meshtile )
					Error( "no meshtile defs for ident '%s'\n", pair->value );

				mat_pair = FindHPair( tm_root, pair->value );
				surf_poly_obj = FindClassType( surf, "polygon" );

				ProcessMeshTileSurface( surf_poly_obj, plane, texdef, meshtile, mat_pair,
					brush, surf, plane_hm, path_name, shape_root, &num_total_tris );
			}
		}
	}

	//
	// 2. Normal brush polygons (texture-ident driven)
	//
	if ( poly_root )
	{
		InitWorldPolyInfos( poly_root, plane_hm, texdef_hm, texture_hm, meshtile_root );

		InitClassSearchIterator( &poly_iter, poly_root, "polygon" );
		for ( ; ( poly_obj = SearchGetNextClass( &poly_iter ) ) ; )
		{
			hobj_t	*plane, *texdef, *texture, *meshtile;
			hpair_t	*pair, *mat_pair;

			if ( !FindHPair( poly_obj, "texdef" ) )
				continue;

			texdef = EasyLookupClsref( poly_obj, "texdef", texdef_hm );
			texture = EasyLookupClsref( texdef, "texture", texture_hm );

			pair = FindHPair( texture, "ident" );
			if ( !pair )
				continue;

			meshtile = FindClass( meshtile_root, pair->value );
			if ( !meshtile )
				continue;

			plane = EasyLookupClsref( poly_obj, "plane", plane_hm );
			mat_pair = FindHPair( tm_root, pair->value );

			ProcessMeshTileSurface( poly_obj, plane, texdef, meshtile, mat_pair,
				NULL, NULL, plane_hm, path_name, shape_root, &num_total_tris );
			num_poly_shapes++;
		}
		printf( " generated %d normal-brush meshtile shapes\n", num_poly_shapes );
	}

	//
	// 3. Static environment models & 3D sky_mesh backdrops (from ats.hobj)
	//
	if ( at_root )
	{
		int num_sm = ProcessStaticMeshes( at_root, path_name, shape_root, &num_total_tris, "static_mesh", "static_mesh" );
		int num_sky = ProcessStaticMeshes( at_root, path_name, shape_root, &num_total_tris, "sky_mesh", "sky_mesh" );
		printf( " generated %d static_mesh shapes, %d sky_mesh shapes\n", num_sm, num_sky );
	}

	printf( " generated %d triangles\n", num_total_tris );

	GLD_EndList( gld );       
	GLD_Update( gld );
	GLD_Pause( gld );
	GLD_EndSession( gld );
	

	h = fopen( out_shape_name, "w" );
	if ( !h )
		Error( "can't write shape class\n" );
	WriteClass( shape_root, h );
	fclose( h );

	h = fopen( out_glmesh_name, "w" );
	if ( !h )
		Error( "can't write glmesh binary\n" );
	fwrite( glmesh_base, glmesh_ofs, 1, h );
	fclose( h );

	HManagerSaveID();

	exit(0);
}
