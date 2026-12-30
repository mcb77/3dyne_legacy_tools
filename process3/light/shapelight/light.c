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



// light.c

#include "light.h"
#include "cdb_service.h"


/*
  ====================
  misc

  ====================
*/
projectionType GetProjectionTypeOfPlane( cplane_t *pl )
{
	int	type;
	type = pl->type & PLANE_AXIS_MASK;

	if ( type == PLANE_X || type == PLANE_ANYX )
		return ProjectionType_X;
	else if ( type == PLANE_Y || type == PLANE_ANYY )
		return ProjectionType_Y;
	else if ( type == PLANE_Z || type == PLANE_ANYZ )
		return ProjectionType_Z;

	Error( "GetProjectionTypeOfPlane: can't get type.\n" );
	return 0;
}

void GetProjectionVecs( vec3d_t right, vec3d_t up, projectionType type )
{
	if ( type == ProjectionType_X )
	{
		Vec3dInit( right, 0, 0, 1 );
		Vec3dInit( up, 0, 1, 0 );
	}
	else if ( type == ProjectionType_Y )
	{
		Vec3dInit( right, 1, 0, 0 );
		Vec3dInit( up, 0, 0, 1 );
	}
	else if ( type == ProjectionType_Z )
	{
		Vec3dInit( right, 1, 0, 0 );
		Vec3dInit( up, 0, 1, 0 );
	}
}

void ProjectVec3d( vec2d_t out, vec3d_t in, projectionType type )
{
	if ( type == ProjectionType_X )
	{
		out[0] = in[2];
		out[1] = in[1];		
	}
	else if ( type == ProjectionType_Y )
	{
		out[0] = in[0];
		out[1] = in[2];
	}
	else if ( type == ProjectionType_Z )
	{
		out[0] = in[0];
		out[1] = in[1];
	}
	else
	{
		Error( "ProjectVec3d: unkown projection type.\n" );
	}
}



/*
  ====================
  Material

  ====================
*/

void SetupMaterial( char *ident, material_t *mat, patch_t *list, hobj_t *material )
{
	hpair_t		*pair;

	// 
	// normal_scale
	//
	
	pair = FindHPair( material, "normal_scale" );
	if ( pair )
	{
		patch_t		*p;
		fp_t		normal_scale;
		
		HPairCastToFloat_safe( &normal_scale, pair );
		
		for ( p = list; p ; p=p->next )
			Vec3dMA( p->light_origin, normal_scale, p->norm, p->light_origin );
	}
	else
	{
		patch_t		*p;

		for ( p = list; p ; p=p->next )
			Vec3dMA( p->light_origin, 1.0, p->norm, p->light_origin );	
	}
	
	//
	// no_light
	//
	pair = FindHPair( material, "no_light" );
	if ( pair )
	{
		mat->no_light = true;
	}
	else
	{
		mat->no_light = false;
	}

	//
	// self_color
	// 
	pair = FindHPair( material, "self_color" );
	if ( pair )
	{
#if 1
		vec3d_t		self_color;
		patch_t		*p;
		
		HPairCastToVec3d_safe( self_color, pair );
		if ( self_color[0] == 0.0 && self_color[1] == 0.0 && self_color[2] == 0.0 )
		{
			mat->self_light = false;
		}
		else
		{
			mat->self_light = true;
			
//			for ( p = list; p ; p=p->next )
//				Vec3dCopy( p->color, self_color );
		}
#else

		printf( "WARNING: self_color disabled\n" );
		mat->self_light = false;
#endif
	}
	else
	{
		mat->self_light = false;
	}
		
	//
	// emit_color
	//
	pair = FindHPair( material, "patch_value" );
	if ( pair )
	{
		HPairCastToFloat( &mat->emit_value, pair );	
		
		pair = FindHPair( material, "emit_color" );
		if ( !pair )
			Error( "missing 'emit_color' in material '%s'.\n", material->name );
		HPairCastToVec3d_safe( mat->emit_color, pair );
		mat->emit_light = true;				
		
		if ( mat->emit_value == 0.0 )
			mat->emit_light = false;
	}
	else
	{
		mat->emit_light = false;
		mat->emit_value = 0.0;
		Vec3dInit( mat->emit_color, 0, 0, 0 );
	}
	
	//
	// spec_pow
	//
	pair = FindHPair( material, "spec_pow" );
	if ( pair )
	{
		HPairCastToFloat_safe( &mat->spec_pow, pair );
	}
	else
	{
		mat->spec_pow = 1.0;
	}

	//
	// is_sky
	//
	pair = FindHPair( material, "is_sky" );
	if ( pair )
	{
		mat->is_sky = true;
	}
	else
	{
		mat->is_sky = false;
	}
}

void SetupPolygonMaterial( face_t *list, hmanager_t *materialhm )
{
	face_t		*f;
	hpair_t		*pair;
	hobj_t		*material;

	for ( f = list; f ; f=f->next )
	{
		pair = FindHPair( f->shape, "material" );

		if ( !pair )
			Error( "missing 'material' in shape '%s'.\n", f->shape->name );

		material = HManagerSearchClassName( materialhm, pair->value );

		if ( !material )
		{
			Error( "can't find material '%s'\n", pair->value );
		}

		SetupMaterial( pair->value, &f->mat, f->patches, material );
	}
}

void SetupSurfacesMaterial( bsurface_t *list, hmanager_t *materialhm )
{
	bsurface_t	*cs;
	hpair_t		*pair;
	hobj_t		*material;

	for ( cs = list; cs ; cs=cs->next )
	{
		pair = FindHPair( cs->shape, "material" );
		if ( !pair )
			Error( "missing 'material' in shape '%s'.\n", cs->shape->name );
		
		material = HManagerSearchClassName( materialhm, pair->value );

		if ( !material )
		{
			Error( "can't find material '%s'\n", pair->value );
		}

		SetupMaterial( pair->value, &cs->mat, cs->patches, material );
	}
}


/*
  ====================
  Light

  ====================
*/
void Light( hmanager_t *athm, face_t *list, bsurface_t *cslist, hobj_t *light_source_root )
{
	hobj_search_iterator_t	iter;
	hobj_t		*light;
	face_t		*f;
	bsurface_t	*cs;
	int		num;

	u_list_t	hit_list;	

	hobj_t		*source;
				
	Lighting_SetConvergence( 0.05 );

	//
	// do all normal 'light' classes
	// 
	InitClassSearchIterator( &iter, HManagerGetRootClass( athm ), "light" );
	{
		for ( ; ( light = SearchGetNextClass( &iter ) ); )
		{
			printf( "pointlight %s: ", light->name );			
			
			Lighting_SetupPointLight( light );
			num = 0;

			source = Lighting_CreateLightSource();

			InsertClass( light_source_root, source );
			

			//
			// put all objects, lit by the light into the hit_list
			//
			U_InitList( &hit_list );

			//
			// light faces
			//

			for ( f = list; f ; f=f->next )
			{
				if ( f->mat.no_light || f->mat.self_light )
					continue;

				if ( Lighting_CullTest( f->min3d, f->max3d, f->pl->norm, f->pl->dist ) )
				{
					Lighting_FacePatches( f );
					U_ListInsertAtHead( &hit_list, f );
					num++;
				}
			}

			// balance world scarps
			FaceListSetupWorldPatches( &hit_list );
			Balance_AllScraps();
			
			// build lightmaps
			FaceListBuildLightmaps( &hit_list, source );
			Balance_CleanUpNodes();

			// clean up
			FaceListInitAllPatches( &hit_list );
			U_CleanUpList( &hit_list, NULL );

#if 1
			//
			// light curved surfaces
			//

			//
			// put all objects, lit by the light into the hit_list
			//
			U_InitList( &hit_list );

			for ( cs = cslist; cs ; cs=cs->next )
			{
				if ( cs->mat.no_light || cs->mat.self_light )
					continue;	

				if ( Lighting_CullTest( cs->min3d, cs->max3d, NULL, 0 ) )
				{
					Lighting_CurvedSurfacePatches( cs );
					U_ListInsertAtHead( &hit_list, cs );
					num++;
				}
			}

			CSurfListBuildLightmaps( &hit_list, source );
			CSurfListInitAllPatches( &hit_list );
			U_CleanUpList( &hit_list, NULL );
#endif

			printf( "%d objects lighted\n", num );
		}
	}

#if 1
	//
	// do all 'spotlight' classes
	//
	InitClassSearchIterator( &iter, HManagerGetRootClass( athm ), "spotlight" );
	{
		for ( ; ( light = SearchGetNextClass( &iter ) ); )
		{
			printf( "spotlight %s: ", light->name );

			Lighting_SetupSpotLight( light );
			num = 0;

			source = Lighting_CreateLightSource();

			InsertClass( light_source_root, source );

			//
			// put all objects, lit by the light into the hit_list
			//
			U_InitList( &hit_list );

			//
			// light faces
			//

			for ( f = list; f ; f=f->next )
			{
				if ( f->mat.no_light || f->mat.self_light )
					continue;
				
				if ( Lighting_CullTest( f->min3d, f->max3d, f->pl->norm, f->pl->dist ) )
				{
					Lighting_FacePatches( f );
					U_ListInsertAtHead( &hit_list, f );
					num++;
				}
			}

			// balance world scarps
			FaceListSetupWorldPatches( &hit_list );
			Balance_AllScraps();
			
			// build lightmaps
			FaceListBuildLightmaps( &hit_list, source );
			Balance_CleanUpNodes();

			// clean up
			FaceListInitAllPatches( &hit_list );
			U_CleanUpList( &hit_list, NULL );

#if 1
			//
			// light curved surfaces
			//

			//
			// put all objects, lit by the light into the hit_list
			//
			U_InitList( &hit_list );

			for ( cs = cslist; cs ; cs=cs->next )
			{
				if ( cs->mat.no_light || cs->mat.self_light )
					continue;	

				if ( Lighting_CullTest( cs->min3d, cs->max3d, NULL, 0 ) )
				{
					Lighting_CurvedSurfacePatches( cs );
					U_ListInsertAtHead( &hit_list, cs );
					num++;
				}
			}

			CSurfListBuildLightmaps( &hit_list, source );
			CSurfListInitAllPatches( &hit_list );
			U_CleanUpList( &hit_list, NULL );

#endif
			printf( "%d objects lighted\n", num );
		}
	}	       
#endif

	//
	// optional directional sky light from sector (sky_light_dir / sky_light_color)
	//
	{
		hobj_t	*sector;
		InitClassSearchIterator( &iter, HManagerGetRootClass( athm ), "sector" );
		if ( ( sector = SearchGetNextClass( &iter ) ) )
		{
			hpair_t	*p_dir = FindHPair( sector, "sky_light_dir" );
			hpair_t	*p_col = FindHPair( sector, "sky_light_color" );
			if ( p_dir && p_col )
			{
				vec3d_t	dir, sky_to, sky_col;
				fp_t	len;
				HPairCastToVec3d_safe( dir, p_dir );
				HPairCastToVec3d_safe( sky_col, p_col );
				len = Vec3dLen( dir );
				if ( len > 1e-5f && ( sky_col[0] > 0.001f || sky_col[1] > 0.001f || sky_col[2] > 0.001f ) )
				{
					Vec3dScale( sky_to, -1.0f / len, dir );
					printf( "directional skylight %s: ", sector->name );

					Lighting_SetupSkyLight( sector, sky_to, sky_col );
					num = 0;

					source = Lighting_CreateLightSource();
					InsertClass( light_source_root, source );

					// light outdoor BSP faces
					U_InitList( &hit_list );
					for ( f = list; f; f = f->next )
					{
						if ( f->mat.no_light || f->mat.self_light )
							continue;
						if ( Lighting_CullTest( f->min3d, f->max3d, f->pl->norm, f->pl->dist ) )
						{
							Lighting_FacePatches( f );
							U_ListInsertAtHead( &hit_list, f );
							num++;
						}
					}
					FaceListSetupWorldPatches( &hit_list );
					Balance_AllScraps();
					FaceListBuildLightmaps( &hit_list, source );
					Balance_CleanUpNodes();
					FaceListInitAllPatches( &hit_list );
					U_CleanUpList( &hit_list, NULL );

					// light outdoor curved surfaces
					U_InitList( &hit_list );
					for ( cs = cslist; cs; cs = cs->next )
					{
						if ( cs->mat.no_light || cs->mat.self_light )
							continue;
						Lighting_CurvedSurfacePatches( cs );
						U_ListInsertAtHead( &hit_list, cs );
						num++;
					}
					CSurfListBuildLightmaps( &hit_list, source );
					CSurfListInitAllPatches( &hit_list );
					U_CleanUpList( &hit_list, NULL );

					printf( "%d objects lighted\n", num );
				}
			}
		}
	}
}


void EmittingFaceLight_Faces( face_t *list, bsurface_t *cslist, hobj_t *light_source_root )
{
	face_t		*f, *f2;
	bsurface_t	*cs;
	int		num;

	u_list_t	hit_list;	
	hobj_t		*source;

	Lighting_SetConvergence( 0.01 );

	for ( f = list; f ; f=f->next )
	{
		if ( !f->mat.emit_light )
			continue;
		
		printf( "emit: " );

		Lighting_SetupFaceLight( f );
		num = 0;

		source = Lighting_CreateLightSource();

		InsertClass( light_source_root, source );
		
		//
		// put all objects, lit by the light into the hit_list
		//
		U_InitList( &hit_list );

		for ( f2 = list; f2; f2=f2->next )
		{
			if ( f2->mat.no_light || f2->mat.self_light )
				continue;
			
			if ( f == f2 )
				continue;

			if ( Lighting_CullTest( f2->min3d, f2->max3d, f2->pl->norm, f2->pl->dist ) )
			{
				Lighting_FacePatches( f2 );
				U_ListInsertAtHead( &hit_list, f2 );
				num++;
			}
		}

		// balance world scarps
		FaceListSetupWorldPatches( &hit_list );
		Balance_AllScraps();
		
		// build lightmaps
		FaceListBuildLightmaps( &hit_list, source );
		Balance_CleanUpNodes();
		
		// clean up
		FaceListInitAllPatches( &hit_list );
		U_CleanUpList( &hit_list, NULL );
		

#if 1
		//
		// light curved surfaces
		//

		U_InitList( &hit_list );

		for ( cs = cslist; cs ; cs=cs->next )
		{
			if ( cs->mat.no_light || cs->mat.self_light )
				continue;

			if ( Lighting_CullTest( cs->min3d, cs->max3d, NULL, 0 ) )
			{
				Lighting_CurvedSurfacePatches( cs );
				U_ListInsertAtHead( &hit_list, cs );
				num++;
			}
		}

		CSurfListBuildLightmaps( &hit_list, source );
		CSurfListInitAllPatches( &hit_list );
		U_CleanUpList( &hit_list, NULL );
#endif	
	
		printf( "%d objects lighted\n", num );
	}
	printf( "ok.\n" );
}


/*
  ====================
  CompileBrushClass

  ====================
*/
face_t * NewFace( void )
{
	return NEWTYPE( face_t );       
}

void FreeFace( face_t *f )
{
	free( f );
}

polygon_t * BuildPolygonFromPolygonClass( hobj_t *polygon )
{
	polygon_t	*p;
	hpair_t		*pair;
	int		i, num;
	char		tt[256];
	
	pair = FindHPair( polygon, "num" );
	if ( !pair )
		Error( "missing pointnum 'num' of polygon '%s'.\n", polygon->name );
	HPairCastToInt_safe( &num, pair );

	p = NewPolygon( num );
	p->pointnum = num;

	for ( i = 0; i < num; i++ )
	{
		sprintf( tt, "%d", i );
		pair = FindHPair( polygon, tt );
		if ( !pair )
			Error( "missing point '%s' of polygon '%s'.\n", tt, polygon->name );
		HPairCastToVec3d( p->p[i], pair );
	}

	return p;
}



/*
  ==============================
  BuildPolygonLightList

  ==============================
*/
face_t *   BuildPolygonLightList( hmanager_t *shapehm, hmanager_t *planehm )
{
	int		i;
	face_t		*list, *f;

	hobj_search_iterator_t	iter;

	hobj_t		*shape;
	hobj_t		*plane;
	hobj_t		*polygon;
	hpair_t		*pair;

	int		pointnum;
	char		tt[256];

	int		face_num = 0;
	
	list = NULL;

	InitClassSearchIterator( &iter, HManagerGetRootClass( shapehm ), "shape" );
	for ( ; ( shape = SearchGetNextClass( &iter ) ); )
	{	
		
		pair = FindHPair( shape, "tess_name" );
		if ( !pair )
			Error( "missing key 'tess_name'\n" );

		if ( !strcmp( pair->value, "sface" ) || 
		     !strcmp( pair->value, "cface" ) ||
		     !strcmp( pair->value, "meshtile" ) )
		{
			
		}
		else
		{
			continue;
		}
		
		// no material, no light
		if ( !FindHPair( shape, "material" ) )
			continue;

		polygon = FindClassType( shape, "polygon" );
		if ( !polygon )
			Error( "missing class 'polygon' in shape '%s'\n", shape->name );


		f = NewFace();

		pair = FindHPair( polygon, "plane" );
		if ( !pair )
			Error( "missing 'plane' in polygon '%s'.\n", polygon->name );
		plane = HManagerSearchClassName( planehm, pair->value );
		if ( !plane )
			Error( "polygon '%s' can't find plane '%s'.\n", polygon->name, pair->value );
		f->pl = GetClassExtra( plane );
	
		if ( !f->pl )
			Error( "(null) plane\n" );
	
		f->self = polygon;
		f->shape = shape;
		f->next = list;
		list = f;
		
		f->p = BuildPolygonFromPolygonClass( polygon );
		EasyFindInt( &pointnum, polygon, "num" );
		f->p = NewPolygon( pointnum );
		f->p->pointnum = pointnum;
		for ( i = 0; i < pointnum; i++ )
		{
			sprintf( tt, "%d", i );
			EasyFindVec3d( f->p->p[i], polygon, tt );
		}
		
		face_num++;
	}
	
	printf( " %d polygons\n", face_num );
	return list;
}


/*
  ====================
  ReadPlaneClass

  ====================
*/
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
		pl = NewCPlane();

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
  ==================================================
  Static Environment Models (shadow registration &
  per-vertex baked lighting into _glmesh_meshtile.bin)

  ==================================================
*/
static unsigned char * LoadStaticMeshBinary( const char *path, size_t *out_size )
{
	FILE		*fp;
	long		sz;
	unsigned char	*buf;

	*out_size = 0;
	fp = fopen( path, "rb" );
	if ( !fp )
		return NULL;
	fseek( fp, 0, SEEK_END );
	sz = ftell( fp );
	fseek( fp, 0, SEEK_SET );
	if ( sz <= 0 )
	{
		fclose( fp );
		return NULL;
	}
	buf = (unsigned char *)malloc( (size_t)sz );
	if ( !buf )
		Error( "out of memory loading '%s' (%ld bytes)\n", path, sz );
	if ( fread( buf, 1, (size_t)sz, fp ) != (size_t)sz )
		Error( "short read on '%s'\n", path );
	fclose( fp );
	*out_size = (size_t)sz;
	return buf;
}

static int RegisterStaticMeshShadowCasters( hmanager_t *shapehm, unsigned char *glmesh_buf, size_t glmesh_size )
{
	hobj_search_iterator_t	iter;
	hobj_t			*shape, *glmesh;
	hpair_t			*pair;
	int			count = 0, total_tris = 0;

	StaticMesh_ClearShadowMeshes();
	if ( !glmesh_buf || glmesh_size == 0 )
		return 0;

	InitClassSearchIterator( &iter, HManagerGetRootClass( shapehm ), "shape" );
	for ( ; ( shape = SearchGetNextClass( &iter ) ); )
	{
		int	cast_shadows = 1;
		int	ofs_v = 0, num_v = 0;
		vec3d_t	bmin, bmax;

		pair = FindHPair( shape, "tess_name" );
		if ( !pair || strcmp( pair->value, "static_mesh" ) )
			continue;

		if ( (pair = FindHPair( shape, "cast_shadows" )) )
			HPairCastToInt_safe( &cast_shadows, pair );
		if ( !cast_shadows )
			continue;

		glmesh = FindClassType( shape, "glmesh" );
		if ( !glmesh )
			continue;

		EasyFindInt( &ofs_v, glmesh, "ofs_vertex" );
		EasyFindInt( &num_v, glmesh, "num_vertex" );
		if ( num_v < 3 || (size_t)ofs_v + (size_t)num_v * sizeof( vec3d_t ) > glmesh_size )
			continue;

		if ( FindHPair( shape, "min" ) && FindHPair( shape, "max" ) )
		{
			EasyFindVec3d( bmin, shape, "min" );
			EasyFindVec3d( bmax, shape, "max" );
		}
		else
		{
			int i;
			vec3d_t *verts = (vec3d_t *)(glmesh_buf + ofs_v);
			Vec3dInitBB( bmin, bmax, 999999.9 );
			for ( i = 0; i < num_v; i++ )
				Vec3dAddToBB( bmin, bmax, verts[i] );
		}

		StaticMesh_AddShadowMesh( (vec3d_t *)(glmesh_buf + ofs_v), num_v / 3, bmin, bmax );
		total_tris += num_v / 3;
		count++;
	}

	if ( count > 0 )
		printf( " registered %d static_mesh shadow casters (%d triangles)\n", count, total_tris );
	return count;
}

static int LightStaticMeshes( hmanager_t *athm, hmanager_t *shapehm, unsigned char *glmesh_buf, size_t glmesh_size )
{
	hobj_search_iterator_t	iter, liter;
	hobj_t			*shape, *glmesh, *light, *sector;
	hpair_t			*pair;
	vec3d_t			ambient = { 0.08f, 0.09f, 0.11f };
	bool_t			have_sky_light = false;
	vec3d_t			sky_light_to = { 0.45f, 0.65f, 0.60f }; // unit vector pointing TOWARD sky light
	vec3d_t			sky_light_col = { 0.0f, 0.0f, 0.0f };
	vec3d_t			horizon_col = { 0.03f, 0.04f, 0.06f };
	fp_t			horizon_dist = 12000.0f;
	int			mesh_count = 0, vert_count = 0;

	if ( !glmesh_buf || glmesh_size == 0 )
		return 0;

	// Use sector ambient & optional directional sky light from ats.hobj
	InitClassSearchIterator( &liter, HManagerGetRootClass( athm ), "sector" );
	if ( (sector = SearchGetNextClass( &liter )) )
	{
		if ( (pair = FindHPair( sector, "ambient" )) )
		{
			HPairCastToVec3d_safe( ambient, pair );
			if ( ambient[0] < 0.025f ) ambient[0] = 0.025f;
			if ( ambient[1] < 0.025f ) ambient[1] = 0.025f;
			if ( ambient[2] < 0.035f ) ambient[2] = 0.035f;
		}
		if ( (pair = FindHPair( sector, "sky_light_dir" )) )
		{
			vec3d_t	dir;
			fp_t	len;
			HPairCastToVec3d_safe( dir, pair );
			len = Vec3dLen( dir );
			if ( len > 1e-5f )
			{
				// sky_light_dir is ray travel direction; light vector points opposite
				Vec3dScale( sky_light_to, -1.0f / len, dir );
				have_sky_light = true;
			}
		}
		if ( (pair = FindHPair( sector, "sky_light_color" )) )
		{
			HPairCastToVec3d_safe( sky_light_col, pair );
		}
		if ( (pair = FindHPair( sector, "horizon_color" )) )
		{
			HPairCastToVec3d_safe( horizon_col, pair );
		}
		if ( (pair = FindHPair( sector, "horizon_dist" )) )
		{
			HPairCastToFloat_safe( &horizon_dist, pair );
			if ( horizon_dist < 500.0f ) horizon_dist = 500.0f;
		}
	}

	InitClassSearchIterator( &iter, HManagerGetRootClass( shapehm ), "shape" );
	for ( ; ( shape = SearchGetNextClass( &iter ) ); )
	{
		int		ofs_v, num_v, ofs_n, num_n, ofs_c, num_c, i;
		vec3d_t		*verts, *norms, *cols;
		vec3d_t		bmin, bmax;
		bool_t		is_sky_mesh = false;
		int		receive_sky_light = 0;
		int		emissive = 0;
		int		baked_color = 0;

		pair = FindHPair( shape, "tess_name" );
		if ( !pair )
			continue;
		if ( !strcmp( pair->value, "sky_mesh" ) )
		{
			is_sky_mesh = true;
			receive_sky_light = 1;
		}
		else if ( !strcmp( pair->value, "static_mesh" ) )
		{
			if ( (pair = FindHPair( shape, "receive_sky_light" )) )
				HPairCastToInt_safe( &receive_sky_light, pair );
			if ( (pair = FindHPair( shape, "emissive" )) )
				HPairCastToInt_safe( &emissive, pair );
		}
		else
		{
			continue;
		}
		if ( (pair = FindHPair( shape, "baked_color" )) )
			HPairCastToInt_safe( &baked_color, pair );

		glmesh = FindClassType( shape, "glmesh" );
		if ( !glmesh )
			continue;

		EasyFindInt( &ofs_v, glmesh, "ofs_vertex" );
		EasyFindInt( &num_v, glmesh, "num_vertex" );
		EasyFindInt( &ofs_n, glmesh, "ofs_normal" );
		EasyFindInt( &num_n, glmesh, "num_normal" );
		EasyFindInt( &ofs_c, glmesh, "ofs_color" );
		EasyFindInt( &num_c, glmesh, "num_color" );

		if ( num_v <= 0 || num_n != num_v || num_c != num_v )
			continue;
		if ( (size_t)ofs_v + (size_t)num_v * sizeof( vec3d_t ) > glmesh_size ||
		     (size_t)ofs_n + (size_t)num_n * sizeof( vec3d_t ) > glmesh_size ||
		     (size_t)ofs_c + (size_t)num_c * sizeof( vec3d_t ) > glmesh_size )
			continue;

		verts = (vec3d_t *)(glmesh_buf + ofs_v);
		norms = (vec3d_t *)(glmesh_buf + ofs_n);
		cols  = (vec3d_t *)(glmesh_buf + ofs_c);

		if ( emissive )
		{
			for ( i = 0; i < num_v; i++ )
			{
				cols[i][0] = 1.0f;
				cols[i][1] = 0.96f;
				cols[i][2] = 0.90f;
			}
			mesh_count++;
			vert_count += num_v;
			continue;
		}

		if ( baked_color )
		{
			// Preserve pre-baked per-vertex RGB colors imported from OBJ (v x y z r g b)
			mesh_count++;
			vert_count += num_v;
			continue;
		}

		Vec3dInitBB( bmin, bmax, 999999.9 );
		for ( i = 0; i < num_v; i++ )
		{
			fp_t	ao = 1.0f;
			fp_t	hemi = ( is_sky_mesh ? 0.020f : 0.028f ) * ( 0.5f + 0.5f * norms[i][1] );

			// Hemisphere crevice AO for playable terrain/props (10 short rays)
			if ( !is_sky_mesh && receive_sky_light )
			{
				static const fp_t ao_az[10] = {
					0.00f, 1.2566f, 2.5133f, 3.7699f, 5.0265f,
					0.6283f, 1.8850f, 3.1416f, 4.3982f, 5.6549f
				};
				static const fp_t ao_el[10] = {
					0.48f, 0.48f, 0.48f, 0.48f, 0.48f,
					1.02f, 1.02f, 1.02f, 1.02f, 1.02f
				};
				vec3d_t	up_ref, tang, bitang, base_from;
				int	r, open = 0;

				if ( fabs( norms[i][1] ) < 0.9f )
					Vec3dInit( up_ref, 0.0f, 1.0f, 0.0f );
				else
					Vec3dInit( up_ref, 1.0f, 0.0f, 0.0f );

				Vec3dCrossProduct( tang, up_ref, norms[i] );
				Vec3dUnify( tang );
				Vec3dCrossProduct( bitang, norms[i], tang );
				Vec3dMA( base_from, 4.0f, norms[i], verts[i] );

				for ( r = 0; r < 10; r++ )
				{
					fp_t	ce = cos( ao_el[r] ), se = sin( ao_el[r] );
					fp_t	ca = cos( ao_az[r] ), sa = sin( ao_az[r] );
					vec3d_t	rdir, rto;

					rdir[0] = tang[0] * (ce * ca) + bitang[0] * (ce * sa) + norms[i][0] * se;
					rdir[1] = tang[1] * (ce * ca) + bitang[1] * (ce * sa) + norms[i][1] * se;
					rdir[2] = tang[2] * (ce * ca) + bitang[2] * (ce * sa) + norms[i][2] * se;
					Vec3dMA( rto, 115.0f, rdir, base_from );
					if ( !TraceLine( base_from, rto ) )
						open++;
				}
				ao = 0.28f + 0.72f * ( (fp_t)open * 0.1f );
			}

			// Roerich shadow stratification: crevices sink into cool deep ultramarine/indigo
			cols[i][0] = ( ambient[0] + hemi ) * ( 0.42f + 0.58f * ao );
			cols[i][1] = ( ambient[1] + hemi ) * ( 0.48f + 0.52f * ao );
			cols[i][2] = ( ambient[2] + hemi * 1.25f ) * ( 0.62f + 0.38f * ao );

			if ( have_sky_light && receive_sky_light )
			{
				fp_t ndotl = Vec3dDotProduct( norms[i], sky_light_to );
				if ( ndotl > 0.0f )
				{
					fp_t vis = 1.0f;
					if ( !is_sky_mesh )
					{
						vec3d_t trace_from;
						trace_from[0] = verts[i][0] + norms[i][0] * 3.0f + sky_light_to[0] * 1.5f;
						trace_from[1] = verts[i][1] + norms[i][1] * 3.0f + sky_light_to[1] * 1.5f;
						trace_from[2] = verts[i][2] + norms[i][2] * 3.0f + sky_light_to[2] * 1.5f;
						if ( TraceSkyRay( trace_from, sky_light_to ) )
							vis = 0.12f; // soft indirect sky bounce in shadow
					}
					cols[i][0] += sky_light_col[0] * ndotl * vis * ( 0.55f + 0.45f * ao );
					cols[i][1] += sky_light_col[1] * ndotl * vis * ( 0.55f + 0.45f * ao );
					cols[i][2] += sky_light_col[2] * ndotl * vis * ( 0.60f + 0.40f * ao );
				}
			}

			Vec3dAddToBB( bmin, bmax, verts[i] );
		}

		// Sky backdrop meshes sit outside the BSP: Roerich color-band aerial perspective
		if ( is_sky_mesh )
		{
			for ( i = 0; i < num_v; i++ )
			{
				fp_t r_horiz = sqrt( verts[i][0] * verts[i][0] + verts[i][2] * verts[i][2] );
				fp_t fade = ( r_horiz - 1400.0f ) / ( horizon_dist - 1400.0f );
				fp_t alt_peak;
				if ( fade < 0.0f ) fade = 0.0f;
				if ( fade > 1.0f ) fade = 1.0f;

				// High faceted mountain peaks catch crisp Roerich silver-violet rim light
				alt_peak = ( verts[i][1] - 450.0f ) / 2400.0f;
				if ( alt_peak < 0.0f ) alt_peak = 0.0f;
				if ( alt_peak > 1.0f ) alt_peak = 1.0f;
				{
					fp_t ndotl = have_sky_light ? Vec3dDotProduct( norms[i], sky_light_to ) : 0.0f;
					if ( ndotl < 0.0f ) ndotl = 0.0f;
					cols[i][0] += alt_peak * ( 0.05f + 0.14f * ndotl );
					cols[i][1] += alt_peak * ( 0.07f + 0.17f * ndotl );
					cols[i][2] += alt_peak * ( 0.14f + 0.24f * ndotl );
				}

				// Stratified atmospheric perspective into deep lapis/indigo horizon
				fade = fade * ( 0.45f + 0.55f * fade ) * ( 1.0f - 0.25f * alt_peak );
				cols[i][0] = cols[i][0] * (1.0f - fade) + horizon_col[0] * fade;
				cols[i][1] = cols[i][1] * (1.0f - fade) + horizon_col[1] * fade;
				cols[i][2] = cols[i][2] * (1.0f - fade) + horizon_col[2] * fade;
				if ( cols[i][0] > 1.0f ) cols[i][0] = 1.0f;
				if ( cols[i][1] > 1.0f ) cols[i][1] = 1.0f;
				if ( cols[i][2] > 1.0f ) cols[i][2] = 1.0f;
			}
			mesh_count++;
			vert_count += num_v;
			continue;
		}

		// Accumulate point lights
		InitClassSearchIterator( &liter, HManagerGetRootClass( athm ), "light" );
		for ( ; ( light = SearchGetNextClass( &liter ) ); )
		{
			vec3d_t	lorg, lcol;
			fp_t	lval, lval2, maxdist;

			if ( !(pair = FindHPair( light, "origin" )) ) continue;
			HPairCastToVec3d_safe( lorg, pair );
			if ( !(pair = FindHPair( light, "color" )) ) continue;
			HPairCastToVec3d_safe( lcol, pair );
			if ( !(pair = FindHPair( light, "value" )) ) continue;
			HPairCastToFloat( &lval, pair );

			lval2 = lval * lval;
			maxdist = sqrt( lval2 / 0.02f );
			if ( lorg[0] + maxdist < bmin[0] || lorg[0] - maxdist > bmax[0] ||
			     lorg[1] + maxdist < bmin[1] || lorg[1] - maxdist > bmax[1] ||
			     lorg[2] + maxdist < bmin[2] || lorg[2] - maxdist > bmax[2] )
				continue;

			for ( i = 0; i < num_v; i++ )
			{
				vec3d_t	v, ldir, trace_from;
				fp_t	len, ndotl, b;
				node_t	*leaf;

				Vec3dSub( v, lorg, verts[i] );
				len = Vec3dLen( v );
				if ( len < 0.5f || len > maxdist )
					continue;
				Vec3dScale( ldir, 1.0f / len, v );
				ndotl = Vec3dDotProduct( norms[i], ldir );
				if ( ndotl <= 0.0f )
					continue;

				Vec3dMA( trace_from, 1.5f, norms[i], verts[i] );
				leaf = FindLeafForPoint( trace_from );
				if ( leaf && leaf->type == NodeType_solid )
				{
					// Vertex sits flush against a wall/floor: nudge toward light
					Vec3dMA( trace_from, 2.0f, ldir, verts[i] );
				}
				if ( TraceLine( trace_from, lorg ) )
					continue;

				b = ( lval2 / ( len * len ) ) * ndotl;
				if ( b > 1.0f ) b = 1.0f;
				cols[i][0] += lcol[0] * b;
				cols[i][1] += lcol[1] * b;
				cols[i][2] += lcol[2] * b;
			}
		}

		// Accumulate spotlights
		InitClassSearchIterator( &liter, HManagerGetRootClass( athm ), "spotlight" );
		for ( ; ( light = SearchGetNextClass( &liter ) ); )
		{
			vec3d_t	lorg, lcol, sdir;
			fp_t	lval, lval2, maxdist, sangle, cos_half;

			if ( !(pair = FindHPair( light, "origin" )) ) continue;
			HPairCastToVec3d_safe( lorg, pair );
			if ( !(pair = FindHPair( light, "color" )) ) continue;
			HPairCastToVec3d_safe( lcol, pair );
			if ( !(pair = FindHPair( light, "value" )) ) continue;
			HPairCastToFloat( &lval, pair );
			if ( !(pair = FindHPair( light, "angle" )) ) continue;
			HPairCastToFloat_safe( &sangle, pair );
			if ( !(pair = FindHPair( light, "direction" )) ) continue;
			HPairCastToVec3d_safe( sdir, pair );
			Vec3dUnify( sdir );

			cos_half = cos( (sangle * 0.5f) / 180.0f * M_PI );
			lval2 = lval * lval;
			maxdist = sqrt( lval2 / 0.02f );
			if ( lorg[0] + maxdist < bmin[0] || lorg[0] - maxdist > bmax[0] ||
			     lorg[1] + maxdist < bmin[1] || lorg[1] - maxdist > bmax[1] ||
			     lorg[2] + maxdist < bmin[2] || lorg[2] - maxdist > bmax[2] )
				continue;

			for ( i = 0; i < num_v; i++ )
			{
				vec3d_t	v, ldir, ray, trace_from;
				fp_t	len, ndotl, b;
				node_t	*leaf;

				Vec3dSub( v, verts[i], lorg );
				len = Vec3dLen( v );
				if ( len < 0.5f || len > maxdist )
					continue;
				Vec3dScale( ray, 1.0f / len, v );
				if ( Vec3dDotProduct( sdir, ray ) < cos_half )
					continue;

				Vec3dFlip( ldir, ray );
				ndotl = Vec3dDotProduct( norms[i], ldir );
				if ( ndotl <= 0.0f )
					continue;

				Vec3dMA( trace_from, 1.5f, norms[i], verts[i] );
				leaf = FindLeafForPoint( trace_from );
				if ( leaf && leaf->type == NodeType_solid )
					Vec3dMA( trace_from, 2.0f, ldir, verts[i] );
				if ( TraceLine( trace_from, lorg ) )
					continue;

				b = ( lval2 / ( len * len ) ) * ndotl;
				if ( b > 1.0f ) b = 1.0f;
				cols[i][0] += lcol[0] * b;
				cols[i][1] += lcol[1] * b;
				cols[i][2] += lcol[2] * b;
			}
		}

		for ( i = 0; i < num_v; i++ )
		{
			if ( cols[i][0] > 1.0f ) cols[i][0] = 1.0f;
			if ( cols[i][1] > 1.0f ) cols[i][1] = 1.0f;
			if ( cols[i][2] > 1.0f ) cols[i][2] = 1.0f;
		}

		mesh_count++;
		vert_count += num_v;
	}

	if ( mesh_count > 0 )
		printf( " baked vertex lighting for %d static_mesh shapes (%d vertices)\n", mesh_count, vert_count );
	return mesh_count;
}


int main( int argc, char *argv[] )
{
	// common
	char		*in_node_name;
	char		*in_plane_name;
	char		*in_at_name;
	char		*out_at_name;
	char		*in_material_name;

	// shapes
	char		*in_shape_name;
	char		*out_shape_name;

	hmanager_t	*nodehm;
	hmanager_t	*planehm;
	hmanager_t	*athm;
	hmanager_t	*materialhm;
	
	hmanager_t		*shapehm;
	
	face_t		*facelist;
	bsurface_t	*bsurfacelist;

	FILE		*h;

	hobj_t		*light_source_root;
	unsigned char	*glmesh_buf = NULL;
	size_t		glmesh_size = 0;
	int		num_static_lit = 0;
	
	
	MicroProfile_begin();

	printf( "===== light - builds lightmaps for a bspbrush class =====\n" );
	SetCmdArgs( argc, argv );

	in_node_name = GetCmdOpt2( "-n" );
	in_plane_name = GetCmdOpt2( "-pl" );
	in_at_name = GetCmdOpt2( "-ati" );
	in_material_name = GetCmdOpt2( "-m" );

	in_shape_name = GetCmdOpt2( "-i" );
	out_shape_name = GetCmdOpt2( "-o" );

	CDB_StartUp( 0 );

	if ( !in_node_name )
	{
		in_node_name = "_bspout_bspnode.hobj";
		printf( " default input node class: %s\n", in_node_name );		
	}
	else
	{
		printf( " input node class: %s\n", in_node_name );
	}

	if ( !in_plane_name )
	{
		in_plane_name = "_plane.hobj";
		printf( " default input plane class: %s\n", in_plane_name );		
	}
	else
	{
		printf( " input plane class: %s\n", in_plane_name );
	}


	if ( !in_at_name )
	{
		in_at_name = "ats.hobj";
		printf( " default input archetype class: %s\n", in_at_name );		
	}
	else
	{
		printf( " input archetype class: %s\n", in_at_name );
	}

	if ( !in_shape_name )
	{
		Error( "no input shape class\n" );
	}
	else
	{
		printf( "input shape class: %s\n", in_shape_name );
	}

	if ( !out_shape_name )
	{
		Error( "no output shape class\n" );
	}
	else
	{
		printf( " output shape class: %s\n", out_shape_name );
	}

	if ( !in_material_name )
	{
		printf( "no material class name\n" );
	}
	else
	{
		printf( " material class: %s\n", in_material_name );
 	}


	printf( "load material class ...\n" );
	if ( !(materialhm = NewHManagerLoadClass( in_material_name ) ) )
	     Error( "load failed.\n" );

	printf( "load node class ...\n" );
	if ( !(nodehm = NewHManagerLoadClass( in_node_name ) ) )
		Error( "load failed.\n" );

	printf( "load shape class ...\n" );
	if ( !(shapehm = NewHManagerLoadClass( in_shape_name ) ) )
		Error( "load failed.\n" );

	printf( "load archetype class ...\n" );
	if ( !(athm = NewHManagerLoadClass( in_at_name ) ) )
		Error( "load failed.\n" );

	
	planehm = ReadPlaneClass( in_plane_name );


	CompileNodeClass( nodehm, planehm );
	MarkSkyLeavesFromShapes( shapehm, planehm );

	// Register static_mesh shadow casters from _glmesh_meshtile.bin before BSP lightmap tracing
	glmesh_buf = LoadStaticMeshBinary( "_glmesh_meshtile.bin", &glmesh_size );
	if ( glmesh_buf )
	{
		RegisterStaticMeshShadowCasters( shapehm, glmesh_buf, glmesh_size );
	}
	
	facelist = BuildPolygonLightList( shapehm, planehm );
	bsurfacelist = BuildSurfaceLightList( shapehm );

	Balance_Init();

	// normal light
	SetupPatches( facelist, false ); // allow dynamic patchsize
	SetupBSurfacePatches( bsurfacelist );

	SetupPolygonMaterial( facelist, materialhm );
	SetupSurfacesMaterial( bsurfacelist, materialhm );

	FaceListBuildLightdefs( facelist );
	CSurfListBuildLightdefs( bsurfacelist );
	Lightmap_Begin( "_lightmap.bin", "_lightmap.hobj" );

	// all objects that emit light, creates a 'lightsource' object
	light_source_root = NewClass( "lightsources", "lightsources0" );

#if 1
	Light( athm, facelist, bsurfacelist, light_source_root );
	if ( !CheckCmdSwitch2( "--no-facelight" ) )
	{
		EmittingFaceLight_Faces( facelist, bsurfacelist, light_source_root );
	}
	else
	{
		printf( "Switch: --no-facelight\n" );
	}
#endif

//	SetupWorldPatches( facelist );
//	Balance_Dump();
//	Balance_AllScraps();



//	BuildLightmaps( facelist );                  
//	BuildLightmaps_curved_surface( bsurfacelist );      
	
	Lightmap_End();

	if ( glmesh_buf )
	{
		num_static_lit = LightStaticMeshes( athm, shapehm, glmesh_buf, glmesh_size );
		if ( num_static_lit > 0 )
		{
			h = fopen( "_glmesh_meshtile.bin", "wb" );
			if ( !h )
				Error( "can't write updated '_glmesh_meshtile.bin'\n" );
			fwrite( glmesh_buf, 1, glmesh_size, h );
			fclose( h );
		}
		free( glmesh_buf );
	}

	h = fopen( out_shape_name, "w" );                               
	if ( !h )                                                       
		Error( "can't open file.\n" );                          
	WriteClass( HManagerGetRootClass( shapehm ), h );               
	fclose( h );

	h = fopen( "_light_source.hobj", "w" );
	if ( !h )
		Error( "can't open file\n" );
	WriteClass( light_source_root, h );
	fclose( h );

	HManagerSaveID();

	MicroProfile_end();

	exit(0);
}
