#!/usr/bin/env python3
"""shambhala_ridge ("Shambhala Ridge" — High-Altitude Panoramic Roerich Outpost).

Built as a panoramic counterpart to crater_outpost (WHY.md + TERRAIN.md):
  - Perched high atop a sheer windswept mountain spine (y ~ 272..480) with
    unobstructed 360-degree views out to the Nicholas Roerich Himalayan horizon.
  - Uses Roerich-painted 3D `sky_mesh` foothills (baked `v x y z r g b` tempera
    vertex colors + neutral `sky/tempera_rock` grain) cascading BELOW the ridge
    for lush 3D parallax valleys without ever blocking the towering distant
    Himalayan spires or twilight sky!
  - Uses unified One-Preset World Atmosphere (`proj.apply_atmosphere(preset)`),
    defaulting to `roerich_shambhala` (switchable via `--atmosphere <preset>`).
  - Architecture:
      1. NE Arrival Overlook Crag (spawn looking SW toward the golden twilight
         sun/moon, across the open sky-bridge and silhouetted sanctuary!)
      2. Open Stone Sky-Bridge spanning a sheer mountain abyss
      3. Central Ridge Sanctuary (octagonal brutalist-monastic citadel with
         wide open glassless/barless windows, vaulted steel roof, humming
         cobalt terminals exposed to mountain winds, and a rooftop eagle's-nest
         lookout deck)
      4. SW Observatory Shrine (open-air monolith colonnade + glowing crimson
         beacon visible from spawn, overlooking the glowing saffron horizon!)
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import List, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from pywired import (
    BRUSH_LIQUID,
    EdgeSpec,
    TextureCatalog,
    WallOpening,
    WireProject,
    add_angled_wall,
    add_poly_sector,
    add_polygon_slab,
    default_artwork_dir,
    export_heightfield_obj,
    export_wire_brushes_obj,
    fbm2,
    ridged_fbm2,
)
from pywired.roerich_sky import PALETTES, export_matching_sky_mesh_obj
from pywired.terrain import dist_point_to_segment_xz


def _smoothstep(edge0: float, edge1: float, x: float) -> float:
    if edge1 == edge0:
        return 0.0 if x < edge0 else 1.0
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


# Open panoramic sky hull: wide around the elevated ridge, low abyss floor, tall sky ceiling
HULL_X0, HULL_X1 = -1408.0, 1408.0
HULL_Z0, HULL_Z1 = -1408.0, 1408.0
HULL_YBOT, HULL_YTOP = -192.0, 1664.0


def _point_in_poly_xz(x: float, z: float, poly: List[Tuple[float, float]]) -> bool:
    inside = False
    n = len(poly)
    for i in range(n):
        x0, z0 = poly[i]
        x1, z1 = poly[(i + 1) % n]
        if ((z0 > z) != (z1 > z)) and (x < (x1 - x0) * (z - z0) / (z1 - z0 + 1e-12) + x0):
            inside = not inside
    return inside


def ridge_height(x: float, z: float) -> float:
    """
    Sculpted high-altitude mountain ridge spine plunging steeply into abyssal
    valleys on every side — supports three rocky crags (NE Overlook, Central
    Citadel Plateau, SW Shrine Spur) so the player stands high ABOVE the world
    with 360-degree panoramic views!
    """
    # Three rocky peaks / crag plateaus along the NE -> Center -> SW spine
    d_ne = math.hypot(x - 672.0, z - 672.0)
    d_mid = math.hypot(x - 0.0, z - 0.0)
    d_sw = math.hypot(x + 608.0, z + 608.0)

    # Knife-edge rocky arête beneath the SW causeway (x,z from (-192,-192) to (-448,-448))
    d_sw_ridge, _ = dist_point_to_segment_xz(x, z, -176.0, -176.0, -480.0, -480.0)

    # Steep rocky crag profiles dropping away from each summit into the abyss (-180)
    h_ne = -180.0 + 498.0 * (1.0 - _smoothstep(185.0, 490.0, d_ne))
    h_mid = -180.0 + 464.0 * (1.0 - _smoothstep(295.0, 660.0, d_mid))
    h_sw = -180.0 + 448.0 * (1.0 - _smoothstep(175.0, 470.0, d_sw))
    h_arete = -180.0 + 444.0 * (1.0 - _smoothstep(86.0, 290.0, d_sw_ridge))

    # Deep chasm gap beneath the NE Sky-Bridge so looking down off the bridge feels dizzying!
    h = max(h_ne, h_mid, h_sw, h_arete)

    # Sculpted alpine crag detail on slopes (kept flat right on the three plateau crowns)
    crown_flat = max(
        1.0 - _smoothstep(145.0, 240.0, d_ne),
        1.0 - _smoothstep(250.0, 360.0, d_mid),
        1.0 - _smoothstep(145.0, 230.0, d_sw),
        1.0 - _smoothstep(64.0, 120.0, d_sw_ridge),
    )
    ridge_tex = ridged_fbm2(x / 310.0 + 2.3, z / 310.0 - 1.9, octaves=4, seed=2026)
    crag_tex = fbm2(x / 140.0 - 4.1, z / 140.0 + 3.2, octaves=3, seed=1993)
    slope_mask = _smoothstep(-160.0, 60.0, h) * (1.0 - crown_flat)
    h += slope_mask * (58.0 * (ridge_tex - 0.35) + 22.0 * (crag_tex - 0.5))

    # Smooth outer drop to -180 well inside the hull walls so rock cliffs never clip sky walls
    edge_d = min(x - HULL_X0, HULL_X1 - x, z - HULL_Z0, HULL_Z1 - z)
    edge_t = _smoothstep(48.0, 260.0, edge_d)
    h = -180.0 + (h + 180.0) * edge_t

    return max(-180.0, h)


def generate_ridge_objs(artwork_dir: Path, preset: str) -> Tuple[int, int, str]:
    models_dir = artwork_dir / "models" / "static"

    # Inset cutouts for the Central Citadel interior slab and the Mid-Cliff Watch-Crypt
    # so rock cliffs hug the outer foundations tightly without poking into interior rooms.
    citadel_cutout_poly = [
        (-128, -208), (128, -208), (208, -128), (208, 128),
        (128, 208), (-128, 208), (-208, 128), (-208, -128),
    ]
    crypt_cutout_poly = [
        (-16, -504), (224, -504), (224, -320), (-16, -320),
    ]

    def cutout_fn(cx: float, cz: float) -> bool:
        return _point_in_poly_xz(cx, cz, citadel_cutout_poly) or _point_in_poly_xz(cx, cz, crypt_cutout_poly)

    _, n_play = export_heightfield_obj(
        models_dir / "shambhala_ridge.obj",
        ridge_height,
        x_min=HULL_X0 + 32.0,
        x_max=HULL_X1 - 32.0,
        z_min=HULL_Z0 + 32.0,
        z_max=HULL_Z1 - 32.0,
        nx=72,
        nz=72,
        flat_tex="stone/rock6_1",
        slope_tex="stone/rock2_1",
        cliff_tex="stone/rock1_1",
        uv_scale=208.0,
        cutout_fn=cutout_fn,
    )

    # Generate matching Roerich-painted 3D parallax foothills (`v x y z r g b`):
    # Kept gracefully BELOW the high ridge (base_y=-660, height_scale=215) so the 3D
    # foothills cascade beneath and frame the lower horizon in vivid tempera color
    # while leaving the towering Himalayan spires in the skybox 100% unobstructed!
    pal = PALETTES.get(preset, PALETTES["roerich_shambhala"])
    horiz_rel = f"models/static/horizon_{preset}.obj"
    n_horiz = export_matching_sky_mesh_obj(
        artwork_dir / horiz_rel,
        pal,
        seed=1998,
        radius=18500.0,
        grid_n=86,
        hull_box=(HULL_X0, HULL_X1, HULL_Z0, HULL_Z1),
        world_scale_km=1050.0,
        height_scale=340.0,
        base_y=-620.0,
        rise_dist=3600.0,
        bake_vcol=True,
        flat_tex="sky/tempera_rock",
        cliff_tex="sky/tempera_rock",
    )

    return n_play, n_horiz, horiz_rel


def _add_stone_block(
    proj: WireProject,
    x0: float, y0: float, z0: float,
    x1: float, y1: float, z1: float,
    side_tex: str,
    top_tex: str,
) -> None:
    add_polygon_slab(
        proj,
        [(x0, z0), (x1, z0), (x1, z1), (x0, z1)],
        y0,
        y1,
        tex=side_tex,
        top_tex=top_tex,
        bottom_tex=side_tex,
    )


def _add_vault_strip(
    proj: WireProject,
    p0: Tuple[float, float],
    p1: Tuple[float, float],
    width: float,
    y_edge: float,
    y_crown: float,
    tex: str,
) -> None:
    """Add a gentle curved Bezier roof canopy with 4u separation between faces (no Z-fighting!)."""
    dx = p1[0] - p0[0]
    dz = p1[1] - p0[1]
    L = math.hypot(dx, dz)
    ux, uz = dx / L, dz / L
    rx, rz = -uz * (width * 0.5), ux * (width * 0.5)
    mx, mz = 0.5 * (p0[0] + p1[0]), 0.5 * (p0[1] + p1[1])
    grid_bot = [
        [(p0[0] - rx, y_edge, p0[1] - rz), (mx - rx, y_edge, mz - rz), (p1[0] - rx, y_edge, p1[1] - rz)],
        [(p0[0],      y_crown, p0[1]),     (mx,      y_crown, mz),     (p1[0],      y_crown, p1[1])],
        [(p0[0] + rx, y_edge, p0[1] + rz), (mx + rx, y_edge, mz + rz), (p1[0] + rx, y_edge, p1[1] + rz)],
    ]
    grid_top = [
        [(pt[0], pt[1] + 5.0, pt[2]) for pt in row]
        for row in grid_bot
    ]
    proj.add_csurface(grid_bot, tex=tex, flip=False)
    proj.add_csurface(grid_top, tex=tex, flip=True)


def build_shambhala_ridge(
    atmosphere: str = "roerich_shambhala",
    horizon_model: str = "models/static/horizon_roerich_shambhala.obj",
    artwork_dir: Path | None = None,
) -> WireProject:
    proj = WireProject()

    # Architectural material palette: solemn weathered Tibetan/brutalist stone & dark iron
    CONCRETE_MT = "wall/con1_4"       # rust-streaked monolithic concrete (3D meshtile)
    GRIME_MT = "wall/wall5_1"         # weathered dark panels (3D meshtile)
    BRICK_MT = "brick/brick53_1"      # ancient dark mortared stone-brick (3D meshtile)
    STEEL_MT = "metal/metal5_1"       # X-braced dark steel (3D meshtile)
    SLAT_MT = "metal/metal11_8"       # ribbed iron vaulting
    TRIM = "metal/metal11_3"          # dark weathered iron trim
    CEIL_DARK = "metal/metal13_1"     # dark ceiling soffit
    FLOOR_STONE = "stone/mar1_1"      # solemn worn stone flagging
    FLOOR_TECH = "floor/floor1"       # contrasting gridded tech deck
    ROCK_BASE = "stone/rock6_1"       # dark basalt floor
    COOLANT = "env/slimeb"            # surreal glowing emerald sanctuary basin
    LAVA = "env/lavaa"                # molten shrine fire-pit embers
    SKY = "sky/sky1"
    BLUE_TERM = "light/blue1_2"       # lone humming cobalt consoles
    RED_BEACON = "light/red1_3"       # distant crimson sanctum beacon
    AMBER_STRIP = "light/lamp4_1"     # warm ochre-gold lamp strips

    # =========================================================================
    # 1. WIDE-OPEN 360-DEGREE PANORAMIC SKY HULL (Sealed BSP Shell)
    # =========================================================================
    T = 64.0
    proj.add_box((HULL_X0 - T, HULL_YBOT - T, HULL_Z0 - T), (HULL_X1 + T, HULL_YBOT,     HULL_Z1 + T), tex=ROCK_BASE)
    proj.add_box((HULL_X0 - T, HULL_YTOP,     HULL_Z0 - T), (HULL_X1 + T, HULL_YTOP + T, HULL_Z1 + T), tex=SKY)
    proj.add_box((HULL_X0 - T, HULL_YBOT,     HULL_Z0 - T), (HULL_X0,     HULL_YTOP,     HULL_Z1 + T), tex=SKY)
    proj.add_box((HULL_X1,     HULL_YBOT,     HULL_Z0 - T), (HULL_X1 + T, HULL_YTOP,     HULL_Z1 + T), tex=SKY)
    proj.add_box((HULL_X0,     HULL_YBOT,     HULL_Z0 - T), (HULL_X1,     HULL_YTOP,     HULL_Z0),     tex=SKY)
    proj.add_box((HULL_X0,     HULL_YBOT,     HULL_Z1),     (HULL_X1,     HULL_YTOP,     HULL_Z1 + T), tex=SKY)

    # =========================================================================
    # 2. ZONE A — NORTHEAST ARRIVAL OVERLOOK ("The Gate of Shambhala", Y = 320)
    # =========================================================================
    # Octagonal stone terrace deeply grounded into the NE crag summit (y = 64..320)
    ne_poly = [
        (544, 512), (768, 512), (848, 592), (848, 800),
        (768, 864), (576, 864), (512, 800), (512, 576),
    ]
    add_polygon_slab(proj, ne_poly, 64, 320, tex=BRICK_MT, top_tex=FLOOR_STONE, bottom_tex=ROCK_BASE)

    # Raised rear arrival sanctuary plinth & towering carved rune stele behind spawn
    proj.add_box((684, 320, 748), (824, 336, 840), tex=FLOOR_STONE)
    proj.add_box((744, 336, 778), (812, 354, 830), tex=TRIM)
    proj.add_box((752, 354, 784), (804, 516, 824), tex=CONCRETE_MT)
    proj.add_box((748, 516, 780), (808, 530, 828), tex=TRIM)
    proj.add_box((760, 468, 778), (796, 496, 786), tex=AMBER_STRIP)
    proj.add_box((770, 382, 778), (786, 444, 786), tex=BLUE_TERM)

    # Grounded corner brazier piers strictly inside ne_poly (verified zero overhang!)
    for bx, bz in ((552, 788), (808, 608), (760, 828)):
        assert _point_in_poly_xz(bx - 18, bz - 18, ne_poly) and _point_in_poly_xz(bx + 18, bz + 18, ne_poly)
        proj.add_box((bx - 18, 320, bz - 18), (bx + 18, 376, bz + 18), tex=BRICK_MT)
        proj.add_box((bx - 22, 376, bz - 22), (bx + 22, 388, bz + 22), tex=TRIM)
        proj.add_box((bx - 12, 388, bz - 12), (bx + 12, 396, bz + 12), tex=AMBER_STRIP)

    # Monumental Twin-Pylon Monastic Gateway framing the head of the Sky-Bridge!
    # Positioned symmetrically on the SW edge of ne_poly so frame 1 looks straight through it
    # toward the Central Citadel's stupa crown and the glowing Roerich twilight moon!
    gate_l = (552.0, 660.0)
    gate_r = (660.0, 552.0)
    for gx, gz in (gate_l, gate_r):
        assert _point_in_poly_xz(gx - 22, gz - 22, ne_poly) and _point_in_poly_xz(gx + 22, gz + 22, ne_poly)
        proj.add_box((gx - 26, 320, gz - 26), (gx + 26, 344, gz + 26), tex=TRIM)
        proj.add_box((gx - 22, 344, gz - 22), (gx + 22, 488, gz + 22), tex=BRICK_MT)
        proj.add_box((gx - 26, 488, gz - 26), (gx + 26, 504, gz + 26), tex=TRIM)
        proj.add_box((gx - 24, 444, gz - 24), (gx + 24, 464, gz + 24), tex=AMBER_STRIP)
    # Heavy carved stone-and-iron Torii lintel beam crowning the Arrival Gateway
    add_angled_wall(proj, (534.0, 678.0), (678.0, 534.0), 504, 540, thick=38, tex=CONCRETE_MT, top_tex=TRIM, bottom_tex=TRIM, outward_side=0.0)
    add_angled_wall(proj, (526.0, 686.0), (686.0, 526.0), 540, 554, thick=46, tex=TRIM, top_tex=TRIM, bottom_tex=TRIM, outward_side=0.0)

    # =========================================================================
    # 3. THE SKY-BRIDGE ("Bridge of the Abyss", NE Terrace Y=320 -> Citadel Y=288)
    # =========================================================================
    # 10 stepped diagonal stone-and-iron bridge deck segments (width 168u)
    n_bridge = 10
    b_start = (564.0, 564.0)
    b_end = (184.0, 184.0)
    for i in range(n_bridge):
        t0 = i / n_bridge
        t1 = (i + 1) / n_bridge
        x0 = b_start[0] + (b_end[0] - b_start[0]) * t0
        z0 = b_start[1] + (b_end[1] - b_start[1]) * t0
        x1 = b_start[0] + (b_end[0] - b_start[0]) * t1
        z1 = b_start[1] + (b_end[1] - b_start[1]) * t1
        y_top = 320.0 - 32.0 * (i / (n_bridge - 1))
        y_top = round(y_top / 4.0) * 4.0
        dx, dz = x1 - x0, z1 - z0
        L = math.hypot(dx, dz)
        ux, uz = dx / L, dz / L
        nx, nz = -uz * 84.0, ux * 84.0
        ox, oz = ux * 6.0, uz * 6.0
        slab_poly = [
            (x0 - ox - nx, z0 - oz - nz),
            (x1 + ox - nx, z1 + oz - nz),
            (x1 + ox + nx, z1 + oz + nz),
            (x0 - ox + nx, z0 - oz + nz),
        ]
        add_polygon_slab(proj, slab_poly, y_top - 28.0, y_top, tex=STEEL_MT, top_tex=FLOOR_STONE, bottom_tex=TRIM)

        # Every 3rd segment: flush-seated glowing lantern piers (strictly inside +-84u deck!)
        # + massive stepped masonry viaduct pier plunging into the chasm!
        if i in (2, 5, 8):
            mx, mz = 0.5 * (x0 + x1), 0.5 * (z0 + z1)
            for side in (-1.0, 1.0):
                px = mx + (-uz) * 64.0 * side
                pz = mz + ( ux) * 64.0 * side
                proj.add_box((px - 14, y_top,      pz - 14), (px + 14, y_top + 10, pz + 14), tex=TRIM)
                proj.add_box((px - 12, y_top + 10, pz - 12), (px + 12, y_top + 48, pz + 12), tex=BRICK_MT)
                proj.add_box((px - 14, y_top + 48, pz - 14), (px + 14, y_top + 56, pz + 14), tex=AMBER_STRIP)
                proj.add_box((px - 16, y_top + 56, pz - 16), (px + 16, y_top + 64, pz + 16), tex=TRIM)
            # Stepped corbel capital + deep monolithic viaduct pier descending to y=-192
            proj.add_box((mx - 54, y_top - 52.0, mz - 54), (mx + 54, y_top - 28.0, mz + 54), tex=TRIM)
            proj.add_box((mx - 38, -192.0,       mz - 38), (mx + 38, y_top - 52.0, mz + 38), tex=BRICK_MT)

    # =========================================================================
    # 4. ZONE B — CENTRAL RIDGE SANCTUARY (Octagonal Citadel, Y in [288, 480])
    # =========================================================================
    # Massive stone foundation skirt anchoring the citadel deep into the mountain peak
    citadel_poly = [
        (-144, -240), (144, -240), (240, -144), (240, 144),
        (144, 240), (-144, 240), (-240, 144), (-240, -144),
    ]
    citadel_outer = [
        (-157, -272), (157, -272), (272, -157), (272, 157),
        (157, 272), (-157, 272), (-272, 157), (-272, -157),
    ]
    add_polygon_slab(proj, citadel_outer, 64, 288, tex=BRICK_MT, top_tex=FLOOR_STONE, bottom_tex=ROCK_BASE)

    # Wide, open, GLASSLESS & BARLESS panoramic windows (classic Doom E1M1 surrealism!)
    # Edge 1 (SE bastion) opens a tall monastic portal out to the SE Cliffside Stair & Mid-Cliff Crypt!
    citadel_edges = {
        0: EdgeSpec(tex=CONCRETE_MT, openings=[WallOpening(u0=44, u1=244, y0=328, y1=456)]),
        1: EdgeSpec(tex=BRICK_MT,    openings=[WallOpening(u0=20, u1=115, y0=288, y1=432)]),
        2: EdgeSpec(tex=CONCRETE_MT, openings=[WallOpening(u0=44, u1=244, y0=328, y1=456)]),
        3: EdgeSpec(tex=STEEL_MT,    openings=[WallOpening(u0=16, u1=119, y0=288, y1=444)]),
        4: EdgeSpec(tex=CONCRETE_MT, openings=[WallOpening(u0=44, u1=244, y0=328, y1=456)]),
        5: EdgeSpec(tex=BRICK_MT),
        6: EdgeSpec(tex=CONCRETE_MT, openings=[WallOpening(u0=44, u1=244, y0=328, y1=456)]),
        7: EdgeSpec(tex=STEEL_MT,    openings=[WallOpening(u0=16, u1=119, y0=288, y1=444)]),
    }
    add_poly_sector(
        proj,
        citadel_poly,
        floor_y=288,
        ceil_y=480,
        wall_thick=32,
        slab_thick=24,
        floor_tex=FLOOR_STONE,
        ceil_tex=CEIL_DARK,
        wall_tex=CONCRETE_MT,
        edges=citadel_edges,
        emit_floor=False,
        emit_ceil=False,
    )

    # Deep weathered-iron window sills & heavy lintel headers framing all 4 panoramic Roerich vistas!
    for sign in (-1.0, 1.0):
        # South & North panoramic window frames (x in [-104, 104], z = +-256)
        zc = sign * 256.0
        proj.add_box((-108, 320, zc - 22), (108, 328, zc + 22), tex=TRIM)
        proj.add_box((-108, 456, zc - 22), (108, 466, zc + 22), tex=TRIM)
        # West & East panoramic window frames (z in [-104, 104], x = +-256)
        xc = sign * 256.0
        proj.add_box((xc - 22, 320, -108), (xc + 22, 328, 108), tex=TRIM)
        proj.add_box((xc - 22, 456, -108), (xc + 22, 466, 108), tex=TRIM)

    # TRUE OCTAGONAL Rooftop Eagle's-Nest Deck (Y in [480, 504]) matching the chamfered citadel walls
    # with an open central 144x144 skylight oculus right above the emerald sanctuary pool!
    # Built as 4 exact non-overlapping octagonal-border trapezoids (zero overhanging corners!)
    roof_s = [(-157, -272), ( 157, -272), ( 272, -157), ( 272,  -72), (-272,  -72), (-272, -157)]
    roof_n = [(-272,   72), ( 272,   72), ( 272,  157), ( 157,  272), (-157,  272), (-272,  157)]
    roof_w = [(-272,  -72), ( -72,  -72), ( -72,   72), (-272,   72)]
    roof_e = [(  72,  -72), ( 272,  -72), ( 272,   72), (  72,   72)]
    for rpoly in (roof_s, roof_n, roof_w, roof_e):
        add_polygon_slab(proj, rpoly, 480, 504, tex=TRIM, top_tex=FLOOR_STONE, bottom_tex=CEIL_DARK)

    # 8 chunky stone parapet merlons seated STRICTLY inside the octagonal rooftop corners!
    merlon_pts = [
        (-146, -242), ( 146, -242), ( 242, -146), ( 242,  146),
        ( 146,  242), (-146,  242), (-242,  146), (-242, -146),
    ]
    for rx, rz in merlon_pts:
        assert _point_in_poly_xz(rx - 18, rz - 18, citadel_outer) and _point_in_poly_xz(rx + 18, rz + 18, citadel_outer)
        proj.add_box((rx - 18, 504, rz - 18), (rx + 18, 548, rz + 18), tex=BRICK_MT)
        proj.add_box((rx - 22, 548, rz - 22), (rx + 22, 558, rz + 22), tex=TRIM)

    # CROWNING TIBETAN-BRUTALIST STUPA LANTERN / SKY-CUPOLA soaring over the rooftop oculus!
    # Open on all 4 sides so the rooftop keeps a 360-degree view while giving the Citadel
    # a dramatic silhouette from spawn, the Sky-Bridge, and the SW Shrine!
    for lx, lz in ((-84, -84), (84, -84), (84, 84), (-84, 84)):
        proj.add_box((lx - 18, 504, lz - 18), (lx + 18, 520, lz + 18), tex=TRIM)
        proj.add_box((lx - 14, 520, lz - 14), (lx + 14, 608, lz + 14), tex=STEEL_MT)
        proj.add_box((lx - 18, 608, lz - 18), (lx + 18, 620, lz + 18), tex=TRIM)
    # Stepped pyramidal lantern crown + glowing cobalt/amber sky-beacon spire
    proj.add_box((-104, 620, -104), (104, 640, 104), tex=BRICK_MT)
    proj.add_box(( -76, 640,  -76), ( 76, 660,  76), tex=CONCRETE_MT)
    proj.add_box(( -48, 660,  -48), ( 48, 682,  48), tex=TRIM)
    proj.add_box(( -22, 682,  -22), ( 22, 718,  22), tex=AMBER_STRIP)
    proj.add_box(( -26, 718,  -26), ( 26, 728,  26), tex=TRIM)
    # Curved vaulted iron soffit ribs framing the skylight below the stupa cupola
    _add_vault_strip(proj, (-76, -84), (76, -84), width=32.0, y_edge=504.0, y_crown=542.0, tex=SLAT_MT)
    _add_vault_strip(proj, (-76,  84), (76,  84), width=32.0, y_edge=504.0, y_crown=542.0, tex=SLAT_MT)

    # Interior Sanctum centerpiece: stepped emerald reflection pool + central carved sanctuary obelisk!
    proj.add_box((-76, 288, -76), (76, 298, 76), tex=TRIM)
    proj.add_box((-58, 292, -58), (58, 302, 58), tex=COOLANT, contents=BRUSH_LIQUID)
    # Central sanctuary obelisk rising out of the glowing emerald pool beneath the oculus!
    proj.add_box((-22, 288, -22), (22, 314, 22), tex=TRIM)
    proj.add_box((-14, 314, -14), (14, 384, 14), tex=BRICK_MT)
    proj.add_box((-16, 384, -16), (16, 396, 16), tex=AMBER_STRIP)
    proj.add_box((-10, 396, -10), (10, 418, 10), tex=TRIM)
    for cx, cz in ((-116, -116), (116, -116), (116, 116), (-116, 116)):
        proj.add_box((cx - 18, 288, cz - 18), (cx + 18, 480, cz + 18), tex=STEEL_MT)
        proj.add_box((cx - 24, 288, cz - 24), (cx + 24, 310, cz + 24), tex=TRIM)
        proj.add_box((cx - 24, 458, cz - 24), (cx + 24, 480, cz + 24), tex=TRIM)
        proj.add_box((cx - 20, 376, cz - 20), (cx + 20, 394, cz + 20), tex=AMBER_STRIP)

    # Classic WHY.md Doom surrealism: lone humming multi-tier cobalt computer banks in the mountain wind!
    # Placed against the solid NW bastion and North wall flank (leaving SE Crypt Portal 100% clear!)
    proj.add_box((-208, 288, 120), (-164, 352, 196), tex=GRIME_MT)
    proj.add_box((-212, 352, 116), (-160, 362, 200), tex=TRIM)
    proj.add_box((-164, 314, 128), (-158, 346, 188), tex=BLUE_TERM)
    proj.add_box(( 104, 288, -236), (144, 352, -196), tex=GRIME_MT)
    proj.add_box(( 100, 352, -240), (148, 362, -192), tex=TRIM)
    proj.add_box(( 108, 314, -196), (140, 346, -190), tex=BLUE_TERM)

    # Exterior Mountain-Edge Staircase climbing the North face of the Citadel (Y=288 -> Y=504)
    # Wide North Base Terrace connecting Sky-Bridge / NE Portal, Rooftop Stair, and Grand North Staircase
    _add_stone_block(proj, 128, -192, 208, 320, 288, 320, BRICK_MT, FLOOR_STONE)
    n_steps = 18
    for s in range(n_steps):
        sx0 = 136.0 - s * 18.0
        sx1 = sx0 + 22.0
        sy_top = 288.0 + (s + 1) * 12.0  # 18 * 12 = 216 -> reaches y=504!
        _add_stone_block(proj, sx0, sy_top - 28.0, 272.0, sx1, sy_top, 336.0, BRICK_MT, FLOOR_STONE)
    # Solid mid-span masonry support pier + upper landing buttress grounded to abyss floor!
    proj.add_box((-24, -192, 276), (20, 376, 336), tex=BRICK_MT)
    _add_stone_block(proj, -228, 476, 232, -158, 504, 336, BRICK_MT, FLOOR_STONE)
    proj.add_box((-228, -192, 276), (-184, 476, 336), tex=BRICK_MT)

    # =========================================================================
    # 4B. TWO MONUMENTAL CLIFFSIDE STAIRCASES (Valley Floor Y=-180 -> Summit!)
    #     So falling off the ridge never strands the player — two warmly lit
    #     Tibetan-monastery switchback stone staircases climb back up cleanly!
    # =========================================================================
    # --- Staircase 1: Grand North Switchback (Valley Y=-180 -> Citadel North Terrace Y=288) ---
    # Lower Flight: Eastward along z in [616, 712], x from -336 (y=-180) to +224 (y=+60)
    proj.add_box((-392, -192, 616), (-328, -178, 712), tex=FLOOR_STONE)  # Ground entry apron
    for s in range(20):
        sx0 = -336.0 + s * 28.0
        sx1 = sx0 + 32.0
        sy_top = -180.0 + (s + 1) * 12.0  # ends at y = +60
        _add_stone_block(proj, sx0, -192.0, 616.0, sx1, sy_top, 712.0, BRICK_MT, FLOOR_STONE)
    # Mid-Cliff Monastery Lookout Landing (y = +60)
    _add_stone_block(proj, 220, -192, 608, 336, 60, 712, BRICK_MT, FLOOR_STONE)
    # Corner lantern pillar on the Mid-Cliff Landing
    proj.add_box((308, 60, 684), (332, 112, 708), tex=BRICK_MT)
    proj.add_box((306, 112, 682), (334, 122, 710), tex=AMBER_STRIP)
    # Upper Flight: Southward along x in [224, 320], z from 612 (y=+60) to 308 (y=+288)
    for s in range(19):
        sz1 = 612.0 - s * 16.0
        sz0 = sz1 - 20.0
        sy_top = 60.0 + (s + 1) * 12.0  # 60 + 228 = 288 -> flush with North Base Terrace!
        _add_stone_block(proj, 224.0, -192.0, sz0, 320.0, sy_top, sz1, BRICK_MT, FLOOR_STONE)
    # Ground entry monastic portal arch at bottom of Grand North Staircase
    # Pillars set OUTSIDE the 96u stair width (z in [582,616] & [712,746]) so all 96u are wide open!
    for gz0 in (582.0, 712.0):
        proj.add_box((-394, -180, gz0), (-364, -36, gz0 + 34), tex=BRICK_MT)
        proj.add_box((-396,  -72, gz0 - 2), (-362, -54, gz0 + 36), tex=AMBER_STRIP)
    proj.add_box((-398, -36, 578), (-360, -10, 750), tex=TRIM)

    # --- Staircase 2: Southeast Shrine Switchback (Valley Y=-180 -> SW Shrine East Y=272) ---
    # Lower Flight: Northward along x in [-192, -96], z from -976 (y=-180) to -656 (y=+56)
    proj.add_box((-192, -192, -1032), (-96, -178, -968), tex=FLOOR_STONE)
    for s in range(20):
        sz0 = -976.0 + s * 16.0
        sz1 = sz0 + 20.0
        sy_top = -180.0 + (s + 1) * 11.8
        sy_top = round(sy_top / 2.0) * 2.0  # smooth climb to y=+56
        _add_stone_block(proj, -192.0, -192.0, sz0, -96.0, sy_top, sz1, BRICK_MT, FLOOR_STONE)
    # SE Mid-Cliff Landing (y = +56)
    _add_stone_block(proj, -192, -192, -660, -84, 56, -556, BRICK_MT, FLOOR_STONE)
    proj.add_box((-110,   56, -582), (-86, 108, -558), tex=BRICK_MT)
    proj.add_box((-112,  108, -584), (-84, 118, -556), tex=AMBER_STRIP)
    # Upper Flight: Westward along z in [-656, -560], x from -188 (y=+56) to -440 (y=+272)
    for s in range(18):
        sx1 = -188.0 - s * 14.0
        sx0 = sx1 - 18.0
        sy_top = 56.0 + (s + 1) * 12.0  # 56 + 216 = 272 -> flush with SW Shrine East opening!
        _add_stone_block(proj, sx0, -192.0, -656.0, sx1, sy_top, -560.0, BRICK_MT, FLOOR_STONE)
    # Ground entry monastic portal arch at bottom of SE Shrine Staircase
    # Pillars set OUTSIDE the 96u stair width (x in [-226,-192] & [-96,-62]) so all 96u are wide open!
    for gx0 in (-226.0, -96.0):
        proj.add_box((gx0, -180, -1034), (gx0 + 34, -36, -1004), tex=BRICK_MT)
        proj.add_box((gx0 - 2, -72, -1036), (gx0 + 36, -54, -1002), tex=AMBER_STRIP)
    proj.add_box((-230, -36, -1038), (-58, -10, -1000), tex=TRIM)

    # =========================================================================
    # 4C. MID-CLIFF WATCH-CRYPT & SE DESCENDING STAIRCASE (Y = 60 .. 208)
    #     Carved straight into the dark SE mountainside below the Citadel —
    #     a glowing panoramic cliff chamber reachable from the Citadel's SE
    #     bastion doorway via a dramatic East cliffside stone staircase!
    # =========================================================================
    # Upper SE Balcony outside Citadel's SE Portal (y = 288)
    _add_stone_block(proj, 184, -192, -264, 412, 288, -144, BRICK_MT, FLOOR_STONE)
    # Descending Cliffside Staircase set cleanly East of the Crypt (x in [320, 412], z from -236 to -502)
    # leaving an unobstructed 84u-wide terrace right in front of the Crypt's East Portal!
    for s in range(19):
        sz1 = -236.0 - s * 14.0
        sz0 = sz1 - 18.0
        sy_top = 288.0 - (s + 1) * 12.0  # 19 * 12 = 228 -> lands flush at y = 60!
        _add_stone_block(proj, 320.0, -192.0, sz0, 412.0, sy_top, sz1, BRICK_MT, FLOOR_STONE)
    # Spacious Mid-Cliff Entry Terrace wrapping around the stair foot & East Portal (y = 60)
    _add_stone_block(proj, 208, -192, -576, 412, 60, -372, BRICK_MT, FLOOR_STONE)
    # Glowing lantern pier on the outer SE corner of the Mid-Cliff Terrace
    proj.add_box((382, 60, -572), (408, 114, -546), tex=BRICK_MT)
    proj.add_box((380, 114, -574), (410, 124, -544), tex=AMBER_STRIP)
    proj.add_box((378, 124, -576), (412, 134, -542), tex=TRIM)

    # Mid-Cliff Watch-Crypt chamber embedded into the SE cliff face (x in [0, 208], z in [-496, -328])
    crypt_poly = [(0, -496), (208, -496), (208, -328), (0, -328)]
    crypt_outer = [(-28, -524), (236, -524), (236, -300), (-28, -300)]
    # Sheer stone cliff foundation buttress grounding the crypt cleanly into the valley floor (y=-192..60)
    add_polygon_slab(proj, crypt_outer, -192, 60, tex=BRICK_MT, top_tex=FLOOR_STONE, bottom_tex=ROCK_BASE)
    crypt_edges = {
        # 0: South cliff face (0,-496)->(208,-496) — HUGE open glowing panoramic cliff window!
        0: EdgeSpec(tex=CONCRETE_MT, openings=[WallOpening(u0=28, u1=180, y0=96, y1=184)]),
        # 1: East face (208,-496)->(208,-328) — Wide open monastic entry doorway from the balcony!
        1: EdgeSpec(tex=STEEL_MT,    openings=[WallOpening(u0=24, u1=120, y0=60, y1=188)]),
        # 2: North face (208,-328)->(0,-328) — Solid stone sanctuary back wall buried in cliff
        2: EdgeSpec(tex=BRICK_MT),
        # 3: West face (0,-328)->(0,-496) — Narrow panoramic slit window facing SW Shrine & stairs!
        3: EdgeSpec(tex=CONCRETE_MT, openings=[WallOpening(u0=36, u1=132, y0=100, y1=180)]),
    }
    add_poly_sector(
        proj,
        crypt_poly,
        floor_y=60,
        ceil_y=208,
        wall_thick=28,
        slab_thick=28,
        floor_tex=FLOOR_STONE,
        ceil_tex=CEIL_DARK,
        wall_tex=CONCRETE_MT,
        edges=crypt_edges,
        emit_floor=False,
        emit_ceil=True,
    )
    # Projecting dark iron sill & heavy lintel brow framing the glowing South Cliff Window
    proj.add_box((20,  88, -532), (188,  96, -490), tex=TRIM)
    proj.add_box((20, 184, -532), (188, 196, -490), tex=TRIM)
    # Interior Watch-Crypt sanctuary altar & humming cobalt reliquary terminal against North cliff wall
    proj.add_box(( 48, 60, -372), (160,  76, -332), tex=FLOOR_TECH)
    proj.add_box(( 68, 76, -360), (140, 148, -332), tex=GRIME_MT)
    proj.add_box(( 76, 98, -366), (132, 138, -358), tex=BLUE_TERM)
    proj.add_box(( 64, 148, -364), (144, 158, -330), tex=TRIM)
    # Recessed amber sconce strips flanking the altar
    proj.add_box(( 24, 128, -334), ( 40, 164, -326), tex=AMBER_STRIP)
    proj.add_box((168, 128, -334), (184, 164, -326), tex=AMBER_STRIP)

    # =========================================================================
    # 5. KNIFE-EDGE CAUSEWAY & ZONE C — SOUTHWEST OBSERVATORY SHRINE (Y = 272)
    # =========================================================================
    # Sweeping open stone causeway along the SW mountain knife-edge ((-184,-184) -> (-480,-480))
    n_sw = 8
    sw0 = (-184.0, -184.0)
    sw1 = (-484.0, -484.0)
    for i in range(n_sw):
        t0 = i / n_sw
        t1 = (i + 1) / n_sw
        x0 = sw0[0] + (sw1[0] - sw0[0]) * t0
        z0 = sw0[1] + (sw1[1] - sw0[1]) * t0
        x1 = sw0[0] + (sw1[0] - sw0[0]) * t1
        z1 = sw0[1] + (sw1[1] - sw0[1]) * t1
        y_top = 288.0 - 16.0 * (i / (n_sw - 1))
        y_top = round(y_top / 4.0) * 4.0
        dx, dz = x1 - x0, z1 - z0
        L = math.hypot(dx, dz)
        ux, uz = dx / L, dz / L
        nx, nz = -uz * 76.0, ux * 76.0
        ox, oz = ux * 6.0, uz * 6.0
        slab_poly = [
            (x0 - ox - nx, z0 - oz - nz),
            (x1 + ox - nx, z1 + oz - nz),
            (x1 + ox + nx, z1 + oz + nz),
            (x0 - ox + nx, z0 - oz + nz),
        ]
        add_polygon_slab(proj, slab_poly, y_top - 48.0, y_top, tex=BRICK_MT, top_tex=FLOOR_STONE, bottom_tex=ROCK_BASE)
        # Twin carved stone approach obelisks seated flush inside the causeway at midpoint & entry!
        if i in (3, 6):
            mx, mz = 0.5 * (x0 + x1), 0.5 * (z0 + z1)
            for side in (-1.0, 1.0):
                px = mx + (-uz) * 56.0 * side
                pz = mz + ( ux) * 56.0 * side
                proj.add_box((px - 14, y_top,      pz - 14), (px + 14, y_top + 10, pz + 14), tex=TRIM)
                proj.add_box((px - 11, y_top + 10, pz - 11), (px + 11, y_top + 68, pz + 11), tex=CONCRETE_MT)
                proj.add_box((px - 13, y_top + 68, pz - 13), (px + 13, y_top + 78, pz + 13), tex=AMBER_STRIP)
                proj.add_box((px - 15, y_top + 78, pz - 15), (px + 15, y_top + 86, pz + 15), tex=TRIM)

    # SW Open-Air Observatory Shrine ("The Sunset Sanctum", Y = 272)
    # Generous octagonal terrace (r=214 -> inradius 198u) grounded deep into the SW crag (y=64..272)
    scx, scz = -608.0, -608.0
    shrine_r = 214.0
    shrine_poly = []
    for k in range(8):
        ang = math.radians(22.5 + k * 45.0)
        shrine_poly.append((scx + math.cos(ang) * shrine_r, scz + math.sin(ang) * shrine_r))
    add_polygon_slab(proj, shrine_poly, 64, 272, tex=BRICK_MT, top_tex=FLOOR_STONE, bottom_tex=ROCK_BASE)

    # Concentric stepped temple altar dais with recessed molten ember fire-pit!
    proj.add_box((scx - 76, 272, scz - 76), (scx + 76, 286, scz + 76), tex=FLOOR_TECH)
    proj.add_box((scx - 52, 286, scz - 52), (scx + 52, 302, scz + 52), tex=TRIM)
    proj.add_box((scx - 34, 294, scz - 34), (scx + 34, 304, scz + 34), tex=LAVA, contents=BRUSH_LIQUID)
    # 4 carved corner offering brazier stones framing the central sacred fire
    for ox, oz in ((-64, -64), (64, -64), (64, 64), (-64, 64)):
        proj.add_box((scx + ox - 10, 286, scz + oz - 10), (scx + ox + 10, 314, scz + oz + 10), tex=BRICK_MT)
        proj.add_box((scx + ox - 12, 314, scz + oz - 12), (scx + ox + 12, 322, scz + oz + 12), tex=AMBER_STRIP)

    # 6 soaring Himalayan-monolith colonnade pillars strictly inside shrine_poly!
    # (Leaving East k=0 stair approach & West k=4 twilight moon vista completely wide open!)
    for k in (1, 2, 3, 5, 6, 7):
        ang = math.radians(k * 45.0)
        px = scx + math.cos(ang) * 148.0
        pz = scz + math.sin(ang) * 148.0
        assert _point_in_poly_xz(px - 26, pz - 26, shrine_poly) and _point_in_poly_xz(px + 26, pz + 26, shrine_poly)
        proj.add_box((px - 28, 272, pz - 28), (px + 28, 296, pz + 28), tex=TRIM)
        proj.add_box((px - 20, 296, pz - 20), (px + 20, 488, pz + 20), tex=BRICK_MT)
        proj.add_box((px - 26, 488, pz - 26), (px + 26, 504, pz + 26), tex=TRIM)
        # Visible wrap-around glowing crimson beacon collars on the western twin sentinel pillars!
        if k in (3, 5):
            proj.add_box((px - 22, 448, pz - 22), (px + 22, 474, pz + 22), tex=RED_BEACON)

    # Twin monumental stone-and-iron temple lintel arches with stepped cornice caps
    # resting squarely atop North (k=1->2->3) and South (k=5->6->7) colonnade arcs!
    def _shrine_pillar_pt(k_idx: int) -> Tuple[float, float]:
        ang = math.radians(k_idx * 45.0)
        return (scx + math.cos(ang) * 148.0, scz + math.sin(ang) * 148.0)

    for ka, kb in ((1, 2), (2, 3), (5, 6), (6, 7)):
        pa = _shrine_pillar_pt(ka)
        pb = _shrine_pillar_pt(kb)
        add_angled_wall(
            proj, pa, pb, 504, 540,
            thick=38, tex=BRICK_MT, top_tex=TRIM, bottom_tex=TRIM, outward_side=0.0,
        )
        add_angled_wall(
            proj, pa, pb, 540, 554,
            thick=48, tex=TRIM, top_tex=TRIM, bottom_tex=TRIM, outward_side=0.0,
        )

    # =========================================================================
    # 6. PLAYABLE RIDGE TERRAIN, PAINTED ROERICH 3D SKY_MESH & SPARSE PROPS
    # =========================================================================
    proj.add_static_mesh(
        "models/static/shambhala_ridge.obj",
        origin=(0, 0, 0),
        collision="tri_prism",
        cast_shadows=True,
        receive_sky_light=True,
    )

    # Sparse atmospheric props: solitary wind-twisted withered trees & alpine boulders
    tree_spots = [
        ( 884.0,  620.0,  35.0, (1.15, 1.15, 1.15)),  # Leaning over the NE Arrival Crag!
        (-280.0,  260.0, 140.0, (1.05, 1.10, 1.05)),  # Clinging to the NW rock shelf outside Citadel
        (-490.0, -796.0, 220.0, (1.20, 1.25, 1.20)),  # Gnarled sentinel beside the SW Shrine!
    ]
    for tx, tz, tyaw, tscl in tree_spots:
        ty = ridge_height(tx, tz) - 10.0
        proj.add_static_mesh(
            "models/static/tree3.obj",
            origin=(tx, ty, tz),
            angles=(0.0, tyaw, 0.0),
            scale=tscl,
            collision="bbox",
            cast_shadows=True,
            receive_sky_light=True,
        )

    rock_spots = [
        ( 600.0,  890.0,  22.0, (1.2, 0.9, 1.2)),
        ( 880.0,  710.0, 115.0, (1.4, 1.1, 1.3)),
        (-340.0, -140.0,  64.0, (1.3, 1.0, 1.2)),
        ( 480.0, -340.0, 195.0, (1.5, 1.1, 1.4)),
        (-828.0, -520.0, 285.0, (1.4, 1.2, 1.3)),
    ]
    for rx, rz, ryaw, rscl in rock_spots:
        ry = ridge_height(rx, rz) - 14.0
        proj.add_static_mesh(
            "models/static/rock1.obj",
            origin=(rx, ry, rz),
            angles=(0.0, ryaw, 0.0),
            scale=rscl,
            collision="bbox",
            cast_shadows=True,
            receive_sky_light=True,
        )

    # A short row of weathered fence1 panels along ONE edge of the NE Overlook (no railing1!)
    for idx in range(3):
        proj.add_static_mesh(
            "models/static/fence1.obj",
            origin=(592.0 + idx * 64.0, 320.0, 856.0),
            angles=(0.0, 0.0, 0.0),
            scale=(1.0, 1.0, 1.0),
            collision="bbox",
            cast_shadows=True,
            receive_sky_light=True,
        )

    # =========================================================================
    # 7. UNIFIED ONE-PRESET WORLD ATMOSPHERE & PAINTED 3D HORIZON SKY_MESH
    # =========================================================================
    # Player spawns on the NE Arrival Overlook looking Southwest — straight across the
    # open Sky-Bridge, Central Sanctuary, SW Beacon Shrine, Roerich-painted 3D foothills,
    # and directly toward the blazing saffron twilight horizon & celestial orb!
    proj.add_player_start((724.0, 392.0, 724.0), direction=(-0.70, -0.04, -0.71))

    proj.apply_atmosphere(
        atmosphere,
        origin=(0.0, 448.0, 0.0),
        name="sector_shambhala",
        artwork_dir=artwork_dir,
        add_sky_mesh=True,
        sky_mesh=horizon_model,
        mist_scale=0.52,          # Subtle high-altitude alpine haze (keeps distant spire crisp!)
        mist_dist=5200.0,
        mist_height=760.0,
        ambient_scale=0.88,
        sky_light_scale=0.92,
    )

    # =========================================================================
    # 8. HIGH-CONTRAST ARCHITECTURAL LIGHTING (Warm Sanctuary vs Cold Alpine Twilight)
    # =========================================================================
    # NE Arrival Overlook plinth, Torii Gateway & Sky-Bridge beacons
    proj.add_light((740, 464, 760), value=220, color=(1.0, 0.72, 0.36), style="pulse_soft")
    proj.add_light((606, 472, 606), value=250, color=(1.0, 0.74, 0.38))
    proj.add_light((372, 384, 372), value=220, color=(1.0, 0.72, 0.36), style="pulse_soft")
    proj.add_light((224, 384, 224), value=220, color=(1.0, 0.78, 0.44))

    # Central Citadel Interior + Rooftop Stupa Sky-Beacon!
    proj.add_light((  42, 336, -42), value=210, color=(0.24, 1.0, 0.44))
    proj.add_light(( -42, 336,  42), value=210, color=(0.24, 1.0, 0.44))
    proj.add_light((   0, 456,   0), value=270, color=(1.0, 0.80, 0.50))
    proj.add_light((   0, 588,    0), value=185, color=(1.0, 0.72, 0.36), style="pulse_soft")
    proj.add_light((   0, 748,    0), value=210, color=(1.0, 0.68, 0.32), style="pulse_soft")
    proj.add_light((-148, 344,  156), value=210, color=(0.24, 0.58, 1.0))
    proj.add_light(( 124, 344, -172), value=200, color=(0.24, 0.58, 1.0))
    proj.add_light((  96, 376,  296), value=195, color=(1.0, 0.76, 0.44))  # Exterior stair glow

    # Mid-Cliff Watch-Crypt & SE Descending Staircase (moody amber + deep cobalt contrast!)
    proj.add_light(( 366, 232, -330), value=185, color=(1.0, 0.74, 0.38))
    proj.add_light(( 366, 148, -536), value=180, color=(1.0, 0.72, 0.34), style="pulse_soft")
    proj.add_light(( 104, 152, -412), value=160, color=(1.0, 0.68, 0.30), style="pulse_soft")
    proj.add_light(( 104, 118, -384), value=130, color=(0.20, 0.52, 1.0))
    proj.add_light(( 104, 142, -560), value=175, color=(1.0, 0.64, 0.28))  # Warm spill onto outer cliff face!

    # SW Knife-Edge Causeway & Crimson Observatory Shrine (glowing landmark visible from spawn!)
    proj.add_light((-336, 348, -336), value=210, color=(1.0, 0.70, 0.34))
    proj.add_light((scx, 368, scz), value=290, color=(1.0, 0.42, 0.18), style="pulse_soft")
    proj.add_light((scx - 64, 464, scz - 64), value=300, color=(1.0, 0.24, 0.16), style="pulse_soft")
    proj.add_psys((scx, 320, scz), style="fire2")

    # Warm Monastery Guide Lanterns along both Valley-to-Summit Switchback Staircases!
    proj.add_light((-360, -96,  664), value=240, color=(1.0, 0.72, 0.34), style="pulse_soft")
    proj.add_light(( -40,   8,  664), value=210, color=(1.0, 0.74, 0.38))
    proj.add_light(( 278, 136,  660), value=250, color=(1.0, 0.72, 0.34), style="pulse_soft")
    proj.add_light(( 272, 240,  450), value=210, color=(1.0, 0.74, 0.38))
    proj.add_light((-144, -96, -980), value=240, color=(1.0, 0.72, 0.34), style="pulse_soft")
    proj.add_light((-144,  12, -800), value=210, color=(1.0, 0.74, 0.38))
    proj.add_light((-140, 132, -608), value=250, color=(1.0, 0.72, 0.34), style="pulse_soft")
    proj.add_light((-320, 232, -608), value=210, color=(1.0, 0.74, 0.38))

    # =========================================================================
    # 9. SPARSE PICKUPS & SOLEMN PATROLS
    # =========================================================================
    proj.add_item((656, 348, 656), style="shotgun")
    proj.add_item((632, 348, 680), style="shells")
    proj.add_item((  0, 532, -168), style="armor")         # Rooftop eagle's-nest reward!
    proj.add_item((-140, 316, -40), style="health")
    proj.add_item(( 104,  88, -420), style="rlaunch")      # Mid-Cliff Watch-Crypt reward!
    proj.add_item((  56,  88, -420), style="rocket")
    proj.add_item((scx, 336, scz), style="megahealth")     # Shrine altar relic!

    proj.add_monster(( 128, 356,    0), style="trooper", direction=(0.71, 0.0, 0.71))
    proj.add_monster((-128, 356,  -64), style="trooper", direction=(0.71, 0.0, 0.71), ambush=True)
    proj.add_monster(( 140, 128, -440), style="trooper", direction=(1.0, 0.0, 0.0), ambush=True)
    proj.add_monster((   0, 572,  144), style="imp",     direction=(0.71, 0.0, 0.71), ambush=True)
    proj.add_monster((-508, 340, -608), style="berserker", direction=(0.71, 0.0, 0.71), ambush=True)

    return proj


def main() -> int:
    ap = argparse.ArgumentParser(description="Generate shambhala_ridge OBJs and .wire")
    ap.add_argument("--out-wire", default="/tmp/shambhala_ridge/shambhala_ridge.wire")
    ap.add_argument(
        "--atmosphere",
        default="roerich_shambhala",
        choices=sorted(PALETTES),
        help="Unified Roerich-Bryce world atmosphere preset (default: roerich_shambhala)",
    )
    ap.add_argument("--export-ref-obj", default="", help="Optional path to export BSP reference .obj for Blender")
    args = ap.parse_args()

    art_dir = default_artwork_dir()
    n_play, n_horiz, horiz_rel = generate_ridge_objs(art_dir, args.atmosphere)
    print(
        f"Generated shambhala_ridge OBJs: shambhala_ridge.obj ({n_play} tris), "
        f"{horiz_rel} ({n_horiz} tris, painted Roerich tempera vcols)"
    )

    proj = build_shambhala_ridge(
        atmosphere=args.atmosphere,
        horizon_model=horiz_rel,
        artwork_dir=art_dir,
    )
    cat = TextureCatalog(art_dir)
    rep = proj.validate(cat)
    for w in rep.warnings:
        print(f"WARNING: {w}")
    for e in rep.errors:
        print(f"ERROR:   {e}")
    if not rep.ok:
        return 1

    wp = proj.save(args.out_wire)
    print(f"Wrote {wp} ({len(proj.brushes)} brushes, {len(proj.archetypes)} archetypes)")

    if args.export_ref_obj:
        ref = export_wire_brushes_obj(proj, args.export_ref_obj)
        print(f"Exported Blender reference shell -> {ref}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
