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



// trace.c

#include "light.h"

#include "3dnow_vec.h"

#define TRACE_MAXNODES	( 64000 )

int	 trace_nodenum;
node_t	 trace_nodes[TRACE_MAXNODES];

void CompileNodeClass( hmanager_t *nodehm, hmanager_t *planehm )
{
	int			i;
	hmanager_type_iterator_t	iters[3];
	hobj_t		*bspnode;
	hobj_t		*plane;
	hobj_t		*child;
	hpair_t		*pair;
	int		index;

	int		solid_num = 0;
	int		empty_num = 0;
	int		node_num = 0;

	printf( "setup raytracing bsptree ...\n" );

	trace_nodenum = 0;
	
	HManagerIndexClassesOfType( nodehm, &trace_nodenum, "bspnodes" );
	HManagerIndexClassesOfType( nodehm, &trace_nodenum, "bspnode_front" );
	HManagerIndexClassesOfType( nodehm, &trace_nodenum, "bspnode_back" );

	if ( trace_nodenum >= TRACE_MAXNODES )
		Error( "reached TRACE_MAXNODES.\n" );

	printf( " %d trace_nodes\n", trace_nodenum );

	HManagerInitTypeSearchIterator( &iters[0], nodehm, "bspnodes" );
	HManagerInitTypeSearchIterator( &iters[1], nodehm, "bspnode_front" );
	HManagerInitTypeSearchIterator( &iters[2], nodehm, "bspnode_back" );
	
	for ( i = 0; i < 3; i++ )
	{
		for ( ; ( bspnode = HManagerGetNextClass( &iters[i] ) ); )
		{
			pair = FindHPair( bspnode, "index" );
			if ( !pair )
				Error( "missing 'index' in bspnode '%s'.\n", bspnode->name );
			HPairCastToInt_safe( &index, pair );
			trace_nodes[index].self = bspnode;
			
			pair = FindHPair( bspnode, "plane" );
			if ( pair )
			{
				// it's a node
				trace_nodes[index].type = NodeType_node;

				plane = HManagerSearchClassName( planehm, pair->value );
				if ( !plane )
					Error( "bspnode '%s' can't find plane '%s'.\n", bspnode->name, pair->value );
				trace_nodes[index].pl = GetClassExtra( plane );

				// get children
				child = FindClassType( bspnode, "bspnode_front" );
				if ( !child )
					Error( "missing 'bspnode_front' in bspnode '%s'.\n", bspnode->name );
				pair = FindHPair( child, "index" );
				if ( !pair )
					Error( "bspnode '%s' missing 'index' of child '%s'.\n", bspnode->name, child->name );
				HPairCastToInt( &trace_nodes[index].child[0], pair );

				child = FindClassType( bspnode, "bspnode_back" );
				if ( !child )
					Error( "missing 'bspnode_back' in bspnode '%s'.\n", bspnode->name );
				pair = FindHPair( child, "index" );
				if ( !pair )
					Error( "bspnode '%s' missing 'index' of child '%s'.\n", bspnode->name, child->name );
				HPairCastToInt( &trace_nodes[index].child[1], pair );

				node_num++;
			}
			else
			{
				// it's a leaf
				trace_nodes[index].pl = NULL;
				trace_nodes[index].child[0] = -1;
				trace_nodes[index].child[1] = -1;	
				trace_nodes[index].is_sky = false;

				// is it empty or solid ?
				pair = FindHPair( bspnode, "brush" );
				if ( pair )
				{
					// solid leaf
					trace_nodes[index].type = NodeType_solid;
					solid_num++;
				}
				else
				{
					// empty leaf
					trace_nodes[index].type = NodeType_empty;
					empty_num++;
				}
			}
		}
	}	

	printf( " %d are nodes.\n", node_num );
	printf( " %d are solid leafs.\n", solid_num );
	printf( " %d are empty leafs.\n", empty_num );
	
}



/*
  ==================================================
  simple line trace

  ==================================================
*/

#ifndef USE_3DNOW

bool_t TraceLineRecursive( int node, vec3d_t p1, vec3d_t p2 )
{
	node_t		*n;
	cplane_t		*pl;
	fp_t		d1, d2;
	int		side;
	fp_t		scale;
	vec3d_t		mid;

	MPROF_ENTRY;

 	if ( node < 0 )
		Error( "Not a node.\n" );

	n = &trace_nodes[node];

	if ( n->type == NodeType_empty )
	{
		// it's a empty leaf
 		MPROF_LEAVE;
		return false;
	}
	if ( n->type == NodeType_solid )
	{
		// it's a solid leaf => blocks ray
		MPROF_LEAVE;
		return true;
	}

	// test node
	pl = n->pl;
	d1 = _Vec3dDotProduct( p1, pl->norm ) - pl->dist;
	d2 = _Vec3dDotProduct( p2, pl->norm ) - pl->dist;

	if ( d1 >= 0 && d2 >= 0 )
	{
		// line complete frontside
		MPROF_LEAVE;
		return TraceLineRecursive( n->child[0], p1, p2 );
	}

	if ( d1 < 0 && d2 < 0 )
	{
		// line complete backside
		MPROF_LEAVE;
		return TraceLineRecursive( n->child[1], p1, p2 );
	}

	//
	// line got split
	//

	side = d1 < 0;
	scale = d1 / ( d1-d2 );
	mid[0] = p1[0] + (p2[0]-p1[0]) * scale;
	mid[1] = p1[1] + (p2[1]-p1[1]) * scale;
	mid[2] = p1[2] + (p2[2]-p1[2]) * scale;

	if ( TraceLineRecursive( n->child[side], p1, mid ) )
	{
		MPROF_LEAVE;
		return true;
	}

	if ( TraceLineRecursive( n->child[!side], mid, p2 ) )
	{
		MPROF_LEAVE;
		return true;
	}
 
	MPROF_LEAVE;
	return false;
}

#endif

#define _FP_SIGN_IS_NEG( x )		( *((unsigned int*)(&x))&(1<<31) )

/*
  ==============================
  TraceLineRecursive_3dnow

  with 3dnow optimized assembler code
  ==============================
*/

#ifdef USE_3DNOW

__inline__ void trace_2dists_3dnow( float *d1, float *d2, vec3d_t p1, vec3d_t p2, vec3d_t n, float *dist )
{
//	mmx_femms();
	mmx_drsm( movq, mm0, p1[0] );
	mmx_drsm( movq, mm1, p2[0] );
	mmx_drsm( movq, mm2, n[0] );

	mmx_drsr( pfmul, mm0, mm2 );
	mmx_drsr( pfacc, mm0, mm0 );

	mmx_drsr( pfmul, mm1, mm2 );
	mmx_drsr( pfacc, mm1, mm1 );

	mmx_drsr( punpckldq, mm0, mm1 );

	mmx_drsm( movd, mm1, p1[2] );
	mmx_drsm( punpckldq, mm1, p2[2] );

	mmx_drsm( movd, mm2, n[2] );
	mmx_drsr( punpckldq, mm2, mm2 );

	mmx_drsr( pfmul, mm1, mm2 );
	mmx_drsr( pfadd, mm0, mm1 );

	mmx_drsm( movd, mm1, *dist );
	mmx_drsr( punpckldq, mm1, mm1 );
	mmx_drsr( pfsub, mm0, mm1 );

	mmx_dmsr( movd, *d1, mm0 );
	mmx_drsr( punpckhdq, mm0, mm0 );
	mmx_dmsr( movd, *d2, mm0 );
//	mmx_femms();
}

__inline__ void trace_calcscale_3dnow( float *scale, float *d1, float *d2 )
{
//	mmx_femms();
	mmx_drsm( movd, mm0, *d1 );
	mmx_drsr( movq, mm2, mm0 );
	mmx_drsm( pfsub, mm0, *d2 );
	mmx_drsr( pfrcp, mm1, mm0 );
	mmx_drsr( pfrcpit1, mm0, mm1 );
	mmx_drsr( pfrcpit2, mm0, mm1 );
	mmx_drsr( pfmul, mm0, mm2 );
	mmx_dmsr( movd, *scale, mm0 );
//	mmx_femms();
}

__inline__ void trace_split_3dnow( vec3d_t mid, vec3d_t p1, vec3d_t p2, float *scale )
{
//	mmx_femms();
	mmx_drsm( movq, mm0, p2[0] );
	mmx_drsm( movd, mm1, p2[2] );
	mmx_drsm( pfsub, mm0, p1[0] );
	mmx_drsm( pfsub, mm1, p1[2] );

	mmx_drsm( movd, mm2, *scale );
	mmx_drsr( punpckldq, mm2, mm2 );
	mmx_drsr( pfmul, mm0, mm2 );
	mmx_drsr( pfmul, mm1, mm2 );

	mmx_drsm( pfadd, mm0, p1[0] );
	mmx_drsm( pfadd, mm1, p1[2] );

	mmx_dmsr( movq, mid[0], mm0 );
	mmx_dmsr( movd, mid[2], mm1 );
//	mmx_femms();
}

bool_t TraceLineRecursive_3dnow( int node, vec3d_t p1, vec3d_t p2 )
{
	node_t		*n;
	cplane_t		*pl;
        fp_t		d1, d2;
	int		side;
	fp_t		scale;
	vec3d_t		mid; 
	vec3d_t		tmp;

	MPROF_ENTRY;

	if ( node < 0 )
		Error( "Not a node.\n" );

	n = &trace_nodes[node];

	if ( n->type == NodeType_empty || n->ignore )
	{
		// it's a empty leaf
		MPROF_LEAVE;
		return false;
	}
	if ( n->type == NodeType_solid && !n->ignore )
	{
		// it's a solid leaf => blocks ray
		MPROF_LEAVE;
		return true;
	}

	// test node
	pl = n->pl;

	mmx_femms();

	{
__asm__ __volatile__ ( "nop\n" : : : "st", "st(1)", "st(2)", "st(3)", "st(4)", "st(5)", "st(6)", "st(7)" );
		trace_2dists_3dnow( &d1, &d2, p1, p2, pl->norm, &pl->dist );
__asm__ __volatile__ ( "nop\n" : : : "st", "st(1)", "st(2)", "st(3)", "st(4)", "st(5)", "st(6)", "st(7)" );
	}

//	if ( d1 >= 0 && d2 >= 0 )
	if ( !_FP_SIGN_IS_NEG( d1 ) && !_FP_SIGN_IS_NEG( d2 ) )
	{
		// line complete frontside
		mmx_femms();
		MPROF_LEAVE;
		return TraceLineRecursive_3dnow( n->child[0], p1, p2 );
	}

//	if ( d1 < 0 && d2 < 0 )
	if ( _FP_SIGN_IS_NEG( d1 ) && _FP_SIGN_IS_NEG( d2 ) )
	{
		// line complete backside
		mmx_femms();
		MPROF_LEAVE;
		return TraceLineRecursive_3dnow( n->child[1], p1, p2 );
	}

	//
	// line got split
	//


	trace_calcscale_3dnow( &scale, &d1, &d2 );
//	scale = d1 / ( d1-d2 );

	{
		vec3d_t		mid2;
__asm__ __volatile__ ( "nop\n" : : : "st", "st(1)", "st(2)", "st(3)", "st(4)", "st(5)", "st(6)", "st(7)" );
		trace_split_3dnow( mid, p1, p2, &scale );
__asm__ __volatile__ ( "nop\n" : : : "st", "st(1)", "st(2)", "st(3)", "st(4)", "st(5)", "st(6)", "st(7)" );		
	}
	
	mmx_femms();

	side = _FP_SIGN_IS_NEG( d1 ) ? 1 : 0; //; //d1 < 0;
//	side = d1 < 0;

	if ( TraceLineRecursive_3dnow( n->child[side], p1, mid ) )
	{
		MPROF_LEAVE;
		return true;
	}
	if ( TraceLineRecursive_3dnow( n->child[!side], mid, p2 ) )
	{
		MPROF_LEAVE;
		return true;
	}

	
	MPROF_LEAVE;
	return false;
}

#endif // USE_3DNOW

#define MAX_SHADOW_MESHES	( 512 )
#define SM_GRID_N		( 64 )

typedef struct shadow_mesh_s
{
	vec3d_t		*verts;
	int		num_tris;
	vec3d_t		min, max;

	// Optional 2D XZ spatial grid for fast ray queries on large terrain meshes
	bool_t		has_grid;
	fp_t		grid_inv_x, grid_inv_z;
	int		*cell_ofs;	// SM_GRID_N * SM_GRID_N + 1
	int		*cell_tris;	// packed triangle indices
	unsigned int	*tri_stamp;	// dedup stamp per triangle
} shadow_mesh_t;

static int		shadow_mesh_num = 0;
static shadow_mesh_t	shadow_meshes[MAX_SHADOW_MESHES];
static unsigned int	sm_ray_stamp = 1;

void StaticMesh_ClearShadowMeshes( void )
{
	int m;
	for ( m = 0; m < shadow_mesh_num; m++ )
	{
		if ( shadow_meshes[m].cell_ofs ) free( shadow_meshes[m].cell_ofs );
		if ( shadow_meshes[m].cell_tris ) free( shadow_meshes[m].cell_tris );
		if ( shadow_meshes[m].tri_stamp ) free( shadow_meshes[m].tri_stamp );
	}
	memset( shadow_meshes, 0, sizeof( shadow_meshes ) );
	shadow_mesh_num = 0;
}

static void BuildShadowMeshGrid( shadow_mesh_t *sm )
{
	int	ncells = SM_GRID_N * SM_GRID_N;
	int	*counts;
	int	*cursor;
	int	t, total = 0;
	fp_t	span_x = sm->max[0] - sm->min[0];
	fp_t	span_z = sm->max[2] - sm->min[2];

	if ( sm->num_tris < 64 || span_x < 1.0f || span_z < 1.0f )
		return;

	sm->grid_inv_x = (fp_t)SM_GRID_N / ( span_x + 1e-3f );
	sm->grid_inv_z = (fp_t)SM_GRID_N / ( span_z + 1e-3f );

	counts = (int *)calloc( ncells, sizeof( int ) );
	if ( !counts )
		return;

	for ( t = 0; t < sm->num_tris; t++ )
	{
		vec3d_t *v = &sm->verts[t * 3];
		fp_t x0 = v[0][0], x1 = v[0][0];
		fp_t z0 = v[0][2], z1 = v[0][2];
		int ix0, ix1, iz0, iz1, ix, iz;

		if ( v[1][0] < x0 ) x0 = v[1][0]; if ( v[1][0] > x1 ) x1 = v[1][0];
		if ( v[2][0] < x0 ) x0 = v[2][0]; if ( v[2][0] > x1 ) x1 = v[2][0];
		if ( v[1][2] < z0 ) z0 = v[1][2]; if ( v[1][2] > z1 ) z1 = v[1][2];
		if ( v[2][2] < z0 ) z0 = v[2][2]; if ( v[2][2] > z1 ) z1 = v[2][2];

		ix0 = (int)(( x0 - sm->min[0] ) * sm->grid_inv_x);
		ix1 = (int)(( x1 - sm->min[0] ) * sm->grid_inv_x);
		iz0 = (int)(( z0 - sm->min[2] ) * sm->grid_inv_z);
		iz1 = (int)(( z1 - sm->min[2] ) * sm->grid_inv_z);
		if ( ix0 < 0 ) ix0 = 0; if ( ix1 >= SM_GRID_N ) ix1 = SM_GRID_N - 1;
		if ( iz0 < 0 ) iz0 = 0; if ( iz1 >= SM_GRID_N ) iz1 = SM_GRID_N - 1;

		for ( iz = iz0; iz <= iz1; iz++ )
			for ( ix = ix0; ix <= ix1; ix++ )
			{
				counts[iz * SM_GRID_N + ix]++;
				total++;
			}
	}

	sm->cell_ofs = (int *)malloc( (size_t)(ncells + 1) * sizeof( int ) );
	sm->cell_tris = (int *)malloc( (size_t)(total > 0 ? total : 1) * sizeof( int ) );
	sm->tri_stamp = (unsigned int *)calloc( (size_t)sm->num_tris, sizeof( unsigned int ) );
	cursor = (int *)malloc( (size_t)ncells * sizeof( int ) );
	if ( !sm->cell_ofs || !sm->cell_tris || !sm->tri_stamp || !cursor )
	{
		free( counts );
		if ( cursor ) free( cursor );
		return;
	}

	total = 0;
	for ( t = 0; t < ncells; t++ )
	{
		sm->cell_ofs[t] = total;
		cursor[t] = total;
		total += counts[t];
	}
	sm->cell_ofs[ncells] = total;

	for ( t = 0; t < sm->num_tris; t++ )
	{
		vec3d_t *v = &sm->verts[t * 3];
		fp_t x0 = v[0][0], x1 = v[0][0];
		fp_t z0 = v[0][2], z1 = v[0][2];
		int ix0, ix1, iz0, iz1, ix, iz;

		if ( v[1][0] < x0 ) x0 = v[1][0]; if ( v[1][0] > x1 ) x1 = v[1][0];
		if ( v[2][0] < x0 ) x0 = v[2][0]; if ( v[2][0] > x1 ) x1 = v[2][0];
		if ( v[1][2] < z0 ) z0 = v[1][2]; if ( v[1][2] > z1 ) z1 = v[1][2];
		if ( v[2][2] < z0 ) z0 = v[2][2]; if ( v[2][2] > z1 ) z1 = v[2][2];

		ix0 = (int)(( x0 - sm->min[0] ) * sm->grid_inv_x);
		ix1 = (int)(( x1 - sm->min[0] ) * sm->grid_inv_x);
		iz0 = (int)(( z0 - sm->min[2] ) * sm->grid_inv_z);
		iz1 = (int)(( z1 - sm->min[2] ) * sm->grid_inv_z);
		if ( ix0 < 0 ) ix0 = 0; if ( ix1 >= SM_GRID_N ) ix1 = SM_GRID_N - 1;
		if ( iz0 < 0 ) iz0 = 0; if ( iz1 >= SM_GRID_N ) iz1 = SM_GRID_N - 1;

		for ( iz = iz0; iz <= iz1; iz++ )
			for ( ix = ix0; ix <= ix1; ix++ )
				sm->cell_tris[cursor[iz * SM_GRID_N + ix]++] = t;
	}

	free( counts );
	free( cursor );
	sm->has_grid = true;
}

void StaticMesh_AddShadowMesh( vec3d_t *verts, int num_tris, vec3d_t bmin, vec3d_t bmax )
{
	shadow_mesh_t *sm;

	if ( !verts || num_tris <= 0 )
		return;
	if ( shadow_mesh_num >= MAX_SHADOW_MESHES )
		Error( "reached MAX_SHADOW_MESHES (%d)\n", MAX_SHADOW_MESHES );

	sm = &shadow_meshes[shadow_mesh_num];
	memset( sm, 0, sizeof( *sm ) );
	sm->verts = verts;
	sm->num_tris = num_tris;
	Vec3dCopy( sm->min, bmin );
	Vec3dCopy( sm->max, bmax );
	BuildShadowMeshGrid( sm );
	shadow_mesh_num++;
}

static bool_t SegmentHitsAABB_T( vec3d_t from, vec3d_t dir, vec3d_t bmin, vec3d_t bmax, fp_t *out_tmin, fp_t *out_tmax )
{
	fp_t	tmin = 0.001f;
	fp_t	tmax = 0.999f;
	int	i;

	for ( i = 0; i < 3; i++ )
	{
		if ( fabs( dir[i] ) < 1e-8f )
		{
			if ( from[i] < bmin[i] || from[i] > bmax[i] )
				return false;
		}
		else
		{
			fp_t	invd = 1.0f / dir[i];
			fp_t	t1 = ( bmin[i] - from[i] ) * invd;
			fp_t	t2 = ( bmax[i] - from[i] ) * invd;
			if ( t1 > t2 )
			{
				fp_t tmp = t1;
				t1 = t2;
				t2 = tmp;
			}
			if ( t1 > tmin ) tmin = t1;
			if ( t2 < tmax ) tmax = t2;
			if ( tmin > tmax )
				return false;
		}
	}
	if ( out_tmin ) *out_tmin = tmin;
	if ( out_tmax ) *out_tmax = tmax;
	return true;
}

static bool_t SegmentHitsTri( vec3d_t orig, vec3d_t dir, vec3d_t v0, vec3d_t v1, vec3d_t v2 )
{
	vec3d_t	e1, e2, pvec, tvec, qvec;
	fp_t	det, inv_det, u, v, t;

	Vec3dSub( e1, v1, v0 );
	Vec3dSub( e2, v2, v0 );
	Vec3dCrossProduct( pvec, dir, e2 );
	det = Vec3dDotProduct( e1, pvec );
	if ( fabs( det ) < 1e-7f )
		return false;

	inv_det = 1.0f / det;
	Vec3dSub( tvec, orig, v0 );
	u = Vec3dDotProduct( tvec, pvec ) * inv_det;
	if ( u < 0.0f || u > 1.0f )
		return false;

	Vec3dCrossProduct( qvec, tvec, e1 );
	v = Vec3dDotProduct( dir, qvec ) * inv_det;
	if ( v < 0.0f || u + v > 1.0f )
		return false;

	t = Vec3dDotProduct( e2, qvec ) * inv_det;
	return ( t > 0.002f && t < 0.998f );
}

static bool_t TraceShadowMeshGrid( shadow_mesh_t *sm, vec3d_t from, vec3d_t dir, fp_t tmin, fp_t tmax )
{
	fp_t	sx = from[0] + dir[0] * tmin;
	fp_t	sz = from[2] + dir[2] * tmin;
	fp_t	ex = from[0] + dir[0] * tmax;
	fp_t	ez = from[2] + dir[2] * tmax;
	fp_t	gx0 = ( sx - sm->min[0] ) * sm->grid_inv_x;
	fp_t	gz0 = ( sz - sm->min[2] ) * sm->grid_inv_z;
	fp_t	gx1 = ( ex - sm->min[0] ) * sm->grid_inv_x;
	fp_t	gz1 = ( ez - sm->min[2] ) * sm->grid_inv_z;
	int	ix = (int)gx0, iz = (int)gz0;
	int	ix_end = (int)gx1, iz_end = (int)gz1;
	fp_t	dgx = gx1 - gx0, dgz = gz1 - gz0;
	int	step_x, step_z;
	fp_t	tmax_x, tmax_z, tdelta_x, tdelta_z;
	unsigned int stamp;
	int	guard = 0;

	if ( ix < 0 ) ix = 0; if ( ix >= SM_GRID_N ) ix = SM_GRID_N - 1;
	if ( iz < 0 ) iz = 0; if ( iz >= SM_GRID_N ) iz = SM_GRID_N - 1;
	if ( ix_end < 0 ) ix_end = 0; if ( ix_end >= SM_GRID_N ) ix_end = SM_GRID_N - 1;
	if ( iz_end < 0 ) iz_end = 0; if ( iz_end >= SM_GRID_N ) iz_end = SM_GRID_N - 1;

	stamp = ++sm_ray_stamp;
	if ( stamp == 0 )
	{
		memset( sm->tri_stamp, 0, (size_t)sm->num_tris * sizeof( unsigned int ) );
		stamp = ++sm_ray_stamp;
	}

	if ( fabs( dgx ) > 1e-6f )
	{
		step_x = ( dgx > 0.0f ) ? 1 : -1;
		tdelta_x = fabs( 1.0f / dgx );
		tmax_x = ( step_x > 0 ) ? ( ((fp_t)(ix + 1) - gx0) / dgx ) : ( ((fp_t)ix - gx0) / dgx );
	}
	else
	{
		step_x = 0;
		tdelta_x = 1e30f;
		tmax_x = 1e30f;
	}

	if ( fabs( dgz ) > 1e-6f )
	{
		step_z = ( dgz > 0.0f ) ? 1 : -1;
		tdelta_z = fabs( 1.0f / dgz );
		tmax_z = ( step_z > 0 ) ? ( ((fp_t)(iz + 1) - gz0) / dgz ) : ( ((fp_t)iz - gz0) / dgz );
	}
	else
	{
		step_z = 0;
		tdelta_z = 1e30f;
		tmax_z = 1e30f;
	}

	while ( guard++ < SM_GRID_N * 3 )
	{
		int cell = iz * SM_GRID_N + ix;
		int k, k0 = sm->cell_ofs[cell], k1 = sm->cell_ofs[cell + 1];
		for ( k = k0; k < k1; k++ )
		{
			int tid = sm->cell_tris[k];
			if ( sm->tri_stamp[tid] == stamp )
				continue;
			sm->tri_stamp[tid] = stamp;
			{
				vec3d_t *v = &sm->verts[tid * 3];
				if ( SegmentHitsTri( from, dir, v[0], v[1], v[2] ) )
					return true;
			}
		}

		if ( ix == ix_end && iz == iz_end )
			break;

		if ( tmax_x < tmax_z )
		{
			ix += step_x;
			tmax_x += tdelta_x;
		}
		else
		{
			iz += step_z;
			tmax_z += tdelta_z;
		}
		if ( ix < 0 || ix >= SM_GRID_N || iz < 0 || iz >= SM_GRID_N )
			break;
	}
	return false;
}

bool_t TraceLine_StaticMeshes( vec3d_t from, vec3d_t to )
{
	int	m, t;
	vec3d_t	dir;

	if ( shadow_mesh_num <= 0 )
		return false;

	Vec3dSub( dir, to, from );

	for ( m = 0; m < shadow_mesh_num; m++ )
	{
		shadow_mesh_t	*sm = &shadow_meshes[m];
		fp_t		tmin, tmax;

		if ( !SegmentHitsAABB_T( from, dir, sm->min, sm->max, &tmin, &tmax ) )
			continue;

		if ( sm->has_grid )
		{
			if ( TraceShadowMeshGrid( sm, from, dir, tmin, tmax ) )
				return true;
		}
		else
		{
			vec3d_t *v = sm->verts;
			for ( t = 0; t < sm->num_tris; t++, v += 3 )
			{
				if ( SegmentHitsTri( from, dir, v[0], v[1], v[2] ) )
					return true;
			}
		}
	}
	return false;
}

bool_t TraceLineBSPOnly( vec3d_t from, vec3d_t to )
{
#ifdef USE_3DNOW	
	return TraceLineRecursive_3dnow( 0, from, to );
#else
	return TraceLineRecursive( 0, from, to );
#endif
}

bool_t TraceLine( vec3d_t from, vec3d_t to )
{
	if ( TraceLineBSPOnly( from, to ) )
		return true;
	if ( shadow_mesh_num > 0 && TraceLine_StaticMeshes( from, to ) )
		return true;
	return false;
}

node_t * FindLeafForPoint( vec3d_t pos )
{
	int		node;
	node_t          *n;   
	cplane_t	*pl;
	fp_t            d;
	int             side;

	node = 0;
	for (;;)
	{
		n = &trace_nodes[node];
		pl = n->pl;
		if ( !pl )
			return n;
		d = Vec3dDotProduct( pos, pl->norm ) - pl->dist;
		side = d < 0;
		node = n->child[side];
	}
	return NULL;
}

/*
  ==================================================
  
  ==================================================
*/

#define TRACE2_MAX_SPLITS		( 4096 )

static int		 trace2_splitnum;
static vec3d_t		 trace2_lastmid;
static vec3d_t		 trace2_splits[TRACE2_MAX_SPLITS];
static node_t		*trace2_nodes[TRACE2_MAX_SPLITS];

void TraceLine2Recursive( int node, vec3d_t p1, vec3d_t p2 )
{
	node_t		*n;
	cplane_t		*pl;
	fp_t		d1, d2;
	int		side;
	fp_t		scale;
	vec3d_t		mid;

	if ( node < 0 )
		Error( "Not a node.\n" );

	n = &trace_nodes[node];

	if ( n->type == NodeType_empty )
	{
		return;
		
	}
	if ( n->type == NodeType_solid )
	{
		if ( trace2_splitnum < TRACE2_MAX_SPLITS )
		{
			Vec3dCopy( trace2_splits[trace2_splitnum], trace2_lastmid );
			trace2_nodes[trace2_splitnum] = n;
			trace2_splitnum++;
		}
		return;
	}
	// test node
	pl = n->pl;
	d1 = _Vec3dDotProduct( p1, pl->norm ) - pl->dist;
	d2 = _Vec3dDotProduct( p2, pl->norm ) - pl->dist;

	if ( d1 >= 0 && d2 >= 0 )
	{
		// line complete frontside
		TraceLine2Recursive( n->child[0], p1, p2 );
		return;
	}

	if ( d1 < 0 && d2 < 0 )
	{
		// line complete backside
		TraceLine2Recursive( n->child[1], p1, p2 );
		return;
	}

	//
	// line got split
	//

	side = d1 < 0;
	scale = d1 / ( d1-d2 );
	mid[0] = p1[0] + (p2[0]-p1[0]) * scale;
	mid[1] = p1[1] + (p2[1]-p1[1]) * scale;
	mid[2] = p1[2] + (p2[2]-p1[2]) * scale;

	Vec3dCopy( trace2_lastmid, mid );
	
	TraceLine2Recursive( n->child[side], p1, mid );
	TraceLine2Recursive( n->child[!side], mid, p2 );	
}

int TraceLine2( vec3d_t from, vec3d_t to )
{
	trace2_splitnum = 0;
	TraceLine2Recursive( 0, from, to );
	return trace2_splitnum;
}

void TraceLine2_GetNearestSplit( vec3d_t from, vec3d_t split, node_t **n )
{
	int		i;
	fp_t		min;
	int		best;

	min = 999999.9;
	best = -1;
	for ( i = 0; i < trace2_splitnum; i++ )
	{
		vec3d_t		v;
		fp_t		l;
		Vec3dSub( v, from, trace2_splits[i] );
		l = Vec3dLen( v );
		if ( l < min )
		{
			min = l;
			best = i;
		}
	}
	if ( best == -1 )
		Error( "can't get nearest split\n" );
	Vec3dCopy( split, trace2_splits[best] );
	*n = trace2_nodes[best];
}

/*
  ==============================
  MarkSkyLeavesFromShapes

  Mark BSP solid leaves directly behind sky_mask polygons as sky leaves so
  directional moonlight/sunlight rays pass through the outer sky box.
  ==============================
*/
void MarkSkyLeavesFromShapes( hmanager_t *shapehm, hmanager_t *planehm )
{
	hobj_search_iterator_t	iter;
	hobj_t			*shape, *polygon, *plane_obj;
	hpair_t			*pair;
	int			sky_leaves = 0;

	InitClassSearchIterator( &iter, HManagerGetRootClass( shapehm ), "shape" );
	for ( ; ( shape = SearchGetNextClass( &iter ) ); )
	{
		cplane_t	*pl;
		int		pointnum = 0, i;
		vec3d_t		pts[64], center = { 0, 0, 0 };

		pair = FindHPair( shape, "tess_name" );
		if ( !pair || strcmp( pair->value, "sky_mask" ) )
			continue;

		polygon = FindClassType( shape, "polygon" );
		if ( !polygon )
			continue;

		pair = FindHPair( polygon, "plane" );
		if ( !pair )
			continue;
		plane_obj = HManagerSearchClassName( planehm, pair->value );
		if ( !plane_obj )
			continue;
		pl = (cplane_t *)GetClassExtra( plane_obj );
		if ( !pl )
			continue;

		EasyFindInt( &pointnum, polygon, "num" );
		if ( pointnum < 3 )
			continue;
		if ( pointnum > 64 )
			pointnum = 64;

		for ( i = 0; i < pointnum; i++ )
		{
			char key[16];
			sprintf( key, "%d", i );
			EasyFindVec3d( pts[i], polygon, key );
			Vec3dAdd( center, center, pts[i] );
		}
		Vec3dScale( center, 1.0f / (fp_t)pointnum, center );

		// Sample behind centroid and near each vertex to cover split sky leaves
		for ( i = -1; i < pointnum; i++ )
		{
			vec3d_t sample;
			node_t	*leaf;
			if ( i < 0 )
			{
				Vec3dMA( sample, -4.0f, pl->norm, center );
			}
			else
			{
				sample[0] = center[0] * 0.25f + pts[i][0] * 0.75f - pl->norm[0] * 4.0f;
				sample[1] = center[1] * 0.25f + pts[i][1] * 0.75f - pl->norm[1] * 4.0f;
				sample[2] = center[2] * 0.25f + pts[i][2] * 0.75f - pl->norm[2] * 4.0f;
			}
			leaf = FindLeafForPoint( sample );
			if ( leaf && leaf->type == NodeType_solid && !leaf->is_sky )
			{
				leaf->is_sky = true;
				sky_leaves++;
			}
		}
	}

	if ( sky_leaves > 0 )
		printf( " marked %d BSP sky leaves from sky_mask shapes\n", sky_leaves );
}

/*
  ==============================
  TraceSkyRay

  Returns true if a ray from 'from' along unit direction 'sky_to' is blocked
  by solid non-sky BSP geometry or any static_mesh shadow caster.
  ==============================
*/
bool_t TraceSkyRay( vec3d_t from, vec3d_t sky_to )
{
	vec3d_t	to;
	int	splits;

	Vec3dMA( to, 16384.0f, sky_to, from );

	if ( shadow_mesh_num > 0 && TraceLine_StaticMeshes( from, to ) )
		return true;

	splits = TraceLine2( from, to );
	if ( splits == 0 )
		return false;

	{
		vec3d_t	hit_pt;
		node_t	*hit_node = NULL;
		TraceLine2_GetNearestSplit( from, hit_pt, &hit_node );
		if ( hit_node && hit_node->is_sky )
			return false;
	}
	return true;
}
