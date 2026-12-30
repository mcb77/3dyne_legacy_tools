#!/usr/bin/env python3
"""crater_outpost ("Phobos Crater Valley" — Extended 3-Structure Canyon & Lava Lake).

Inspired by WHY.md §B:
  - Spawn ~30m up in the dark hills inside a rocky basalt hiding spot,
    looking down into a spacious, shadowed Phobos canyon valley that
    curves around a dark basalt promontory.
  - Directly below sits Structure 1 (Entry Outpost); from it, a dimly lit
    industrial causeway bends around the valley curve into Structure 2
    (Refinery & Hidden Turbine Bay), whose rear wing vanishes behind the
    dark rock bend.
  - Rounding Structure 2 opens onto a hidden Molten Lava Pond studded
    with small basalt stepping-stone islands — leading across to
    Structure 3 (The Deep Canyon Citadel) at the far end of the valley!
  - Zone 1 (sky_mesh): Continuous 3D distant crater mountain bowl rendered
    in its own depth pass behind the playable world with full 3D parallax.
  - Zone 2 (playable heightfield -> .obj): Sculpted walkable canyon valley,
    carved lava brooks, lava-lake islands, and 30m ridge trail (Blender-ready).
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import Tuple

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
    carve_brook_height,
    carve_trail_height,
    default_artwork_dir,
    export_heightfield_obj,
    export_lava_brooks_obj,
    export_wire_brushes_obj,
    fbm2,
    ridged_fbm2,
)
from pywired.terrain import dist_point_to_segment_xz


def _smoothstep(edge0: float, edge1: float, x: float) -> float:
    if edge1 == edge0:
        return 0.0 if x < edge0 else 1.0
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


# Expanded playable sky-hull bounds: ~30% wider basin + longer curving valley + Structure 3!
HULL_X0, HULL_X1 = -1920.0, 2944.0
HULL_Z0, HULL_Z1 = -1792.0, 2688.0
HULL_CX = 0.5 * (HULL_X0 + HULL_X1)  # 512.0
HULL_CZ = 0.5 * (HULL_Z0 + HULL_Z1)  # 448.0

# Winding walkable ridge trail from the SW rocky hiding spot (~y=480)
# smoothly down to Structure 1's illuminated South Forecourt (y=-6).
TRAIL_WAYPOINTS = [
    (-760.0, 480.0, -1120.0),  # 0: Rocky hiding spot 30m above wider basin
    (-280.0, 395.0, -1240.0),  # 1: Upper dark ridge crest
    ( 340.0, 275.0, -1160.0),  # 2: Sweeping SE overlook shoulder
    ( 600.0, 150.0,  -780.0),  # 3: East descent slope
    ( 380.0,  42.0,  -500.0),  # 4: Lower spacious basin approach
    (   0.0,  -6.0,  -360.0),  # 5: Structure 1 South Entry Forecourt
]

# Extended curving canyon valley spine (~30% wider basin & longer valley to Structure 3!)
VALLEY_SPINE = [
    (   0.0, -400.0, 420.0),   # Spacious forecourt approach
    (   0.0,  140.0, 560.0),   # Structure 1 wide main basin (~33% wider!)
    ( 300.0,  620.0, 460.0),   # Wide NE valley neck leaving Structure 1
    ( 760.0,  940.0, 430.0),   # Sweeping around the north side of the basalt promontory
    (1280.0,  960.0, 490.0),   # Structure 2 Front Wing (Refinery Hall)
    (1760.0,  640.0, 480.0),   # Structure 2 Rear Wing (curving behind the promontory!)
    (1960.0,  -80.0, 520.0),   # Wide Molten Lava Pond & Stepping-Stone Islands!
    (2040.0, -780.0, 470.0),   # Structure 3 — Deep Canyon Citadel at the far end!
]

# Molten Lava Pond center & 5 sculpted basalt islands rising out of the y=-18 magma lake!
# Each island: (cx, cz, radius, peak_y, flat_top_frac)
LAVA_POND_CENTER = (1960.0, -90.0)
LAVA_POND_RX, LAVA_POND_RZ = 390.0, 320.0
LAVA_ISLANDS = [
    (1810.0,   75.0,  96.0,   0.0, 0.55),  # 0: North stepping island (clean basalt)
    (1975.0,  -85.0, 118.0,   4.0, 0.58),  # 1: Central stepping island (clean path + armor)
    (1715.0, -165.0, 128.0,  10.0, 0.62),  # 2: West lava islet — wide basalt cradle for the solitary withered tree!
    (2165.0, -110.0,  92.0,   2.0, 0.52),  # 3: East stepping island (clean path + medkit)
    (1985.0, -295.0, 102.0,   0.0, 0.56),  # 4: South stepping island (onto Struct 3 shore)
]

# Three glowing molten lava brooks carving through the dark Phobos canyon:
#  1) Western Ridge Cascade: pours down the dark basalt slope left of Structure 1
#  2) Valley Bend Lava Stream: winds around the promontory & feeds into the Molten Lava Pond!
#  3) Far NE Canyon Seep: glowing molten vein trickling down the steep canyon wall behind Struct 2
LAVA_BROOKS = [
    [
        (-1240.0, -280.0, 26.0),
        ( -960.0, -190.0, 32.0),
        ( -680.0,  -90.0, 36.0),
        ( -530.0,  140.0, 40.0),
        ( -510.0,  400.0, 38.0),
        ( -390.0,  660.0, 36.0),
        ( -210.0,  940.0, 30.0),
    ],
    [
        ( 520.0, 560.0, 28.0),
        ( 600.0, 680.0, 36.0),
        ( 820.0, 745.0, 40.0),
        (1060.0, 700.0, 38.0),
        (1320.0, 640.0, 38.0),
        (1460.0, 460.0, 38.0),
        (1580.0, 260.0, 42.0),
        (1720.0, 140.0, 44.0),  # Feeds directly into the north shore of the Molten Lava Pond!
    ],
    [
        (1640.0, 1620.0, 24.0),
        (1580.0, 1380.0, 28.0),
        (1600.0, 1140.0, 32.0),
        (1740.0,  980.0, 30.0),
    ],
]


def _dist_to_valley_spine(x: float, z: float) -> Tuple[float, float]:
    """Return (min_dist_to_spine, interpolated_half_width)."""
    best_d = 1e18
    best_w = 420.0
    for i in range(len(VALLEY_SPINE) - 1):
        ax, az, aw = VALLEY_SPINE[i]
        bx, bz, bw = VALLEY_SPINE[i + 1]
        d, t = dist_point_to_segment_xz(x, z, ax, az, bx, bz)
        if d < best_d:
            best_d = d
            best_w = aw + (bw - aw) * t
    return best_d, best_w


def _base_playable_height(x: float, z: float) -> float:
    """Uncarved sculptural curving Phobos canyon valley + 30m SW hideout + lava pond islands."""
    d_val, w_val = _dist_to_valley_spine(x, z)

    # Canyon walls rise steeply outside the wider curving valley floor
    wall_t = _smoothstep(w_val * 0.74, w_val + 680.0, d_val)
    ridge = ridged_fbm2(x / 880.0 + 3.1, z / 880.0 - 1.7, octaves=4, seed=1998)
    detail = fbm2(x / 360.0 - 2.3, z / 360.0 + 4.5, octaves=3, seed=1993)

    h = -6.0 + wall_t * (490.0 + 310.0 * ridge) + wall_t * 48.0 * detail

    # Massive dark basalt promontory ridge separating the entry valley from the
    # hidden Lava Pond & Structure 3! Spans (960, 120) southward toward (1220, -560)
    # so from the 30m hideout, Structure 2 curves behind the rock bend and both
    # the Molten Lava Pond and Structure 3 stay completely hidden until you round it!
    d_prom = math.hypot((x - 940.0) / 360.0, (z - 140.0) / 380.0)
    prom_h = 490.0 * (1.0 - _smoothstep(0.28, 1.12, d_prom)) * (0.82 + 0.30 * ridge)
    h = max(h, -6.0 + prom_h)

    d_spine_wall = math.hypot((x - 1180.0) / 390.0, (z + 480.0) / 480.0)
    spine_h = 560.0 * (1.0 - _smoothstep(0.25, 1.12, d_spine_wall)) * (0.84 + 0.28 * ridge)
    h = max(h, -6.0 + spine_h)

    # Outer framing rock buttress on the far north-west side of the bend
    d_nw = math.hypot((x - 200.0) / 380.0, (z - 1460.0) / 360.0)
    h = max(h, -6.0 + 560.0 * (1.0 - _smoothstep(0.2, 1.1, d_nw)) * (0.85 + 0.25 * ridge))

    # Carve the walkable switchback ridge trail down from the SW hiding spot
    h = carve_trail_height(x, z, h, TRAIL_WAYPOINTS, half_width=96.0, blend_margin=175.0)

    # Flatten the rocky hiding-spot shelf at (-760, -1120, y=480)
    d_hide = math.hypot(x + 760.0, z + 1120.0)
    w_hide = 1.0 - _smoothstep(80.0, 195.0, d_hide)
    h = h * (1.0 - w_hide) + 480.0 * w_hide

    # Two jagged basalt rock shoulders cradling the hiding spot on left (W) and right (SE)
    d_rock_l = math.hypot((x + 960.0) / 145.0, (z + 1010.0) / 165.0)
    h += 120.0 * (1.0 - _smoothstep(0.25, 1.15, d_rock_l))
    d_rock_r = math.hypot((x + 540.0) / 130.0, (z + 1260.0) / 125.0)
    h += 100.0 * (1.0 - _smoothstep(0.25, 1.15, d_rock_r))

    # Keep sightline from hiding spot (-760, -1120) cleanly open toward Structure 1
    # AND the wider curving valley neck leading toward Structure 2!
    for (ax, az, bx2, bz2, cap0, cap1, rad) in (
        (-620.0, -920.0, -80.0, -280.0, 410.0, 16.0, 240.0),
        (-580.0, -840.0, 520.0,  620.0, 405.0, 95.0, 230.0),
    ):
        dx, dz = bx2 - ax, bz2 - az
        t = max(0.0, min(1.0, ((x - ax) * dx + (z - az) * dz) / (dx * dx + dz * dz)))
        d_s = math.hypot(x - (ax + t * dx), z - (az + t * dz))
        scap = cap0 * (1.0 - t) + cap1 * t
        if d_s < rad and h > scap:
            w_s = 1.0 - _smoothstep(rad * 0.35, rad, d_s)
            h = h * (1.0 - w_s) + scap * w_s

    # Analytical flat basin carving at y = -6.0 under ALL three structures & causeway
    pad_rects = [
        (-360.0,  490.0,  -380.0,  650.0),  # Structure 1 + Forecourt + Annex + East Trench
        ( 200.0, 1020.0,   540.0, 1060.0),  # Wide curving valley causeway around the bend
        ( 980.0, 1540.0,   720.0, 1180.0),  # Structure 2 Front Wing (Refinery Hall)
        (1460.0, 2000.0,   360.0,  900.0),  # Structure 2 Hidden Rear Wing (Turbine Bay)
        (1660.0, 2440.0, -1140.0, -420.0),  # Structure 3 — Deep Canyon Citadel shore!
    ]
    min_pad_d = 1e18
    for x0, x1, z0, z1 in pad_rects:
        dp = max(max(x0 - x, x - x1, 0.0), max(z0 - z, z - z1, 0.0))
        if dp < min_pad_d:
            min_pad_d = dp
    w_flat = 1.0 - _smoothstep(22.0, 200.0, min_pad_d)
    h = h * (1.0 - w_flat) + (-6.0) * w_flat

    # Carve the wide organic Molten Lava Pond basin (centered at (1960, -90), bed y=-46)
    px, pz = LAVA_POND_CENTER
    ang_p = math.atan2(z - pz, x - px)
    warp_p = 1.0 + 0.14 * math.sin(ang_p * 3.0 + 0.4) + 0.08 * math.cos(ang_p * 5.0 - 1.1)
    r_pond = math.hypot((x - px) / (LAVA_POND_RX * warp_p), (z - pz) / (LAVA_POND_RZ * warp_p))
    if r_pond < 1.25:
        w_pond = 1.0 - _smoothstep(0.68, 1.18, r_pond)
        h = h * (1.0 - w_pond) + (-46.0) * w_pond

        # Sculpt the 5 small basalt stepping-stone islands rising right out of the molten pond!
        for ix, iz, irad, ipeak, iflat in LAVA_ISLANDS:
            ang_i = math.atan2(z - iz, x - ix)
            iwarp = 1.0 + 0.12 * math.sin(ang_i * 3.0 + ix * 0.01)
            di = math.hypot(x - ix, z - iz) / (irad * iwarp)
            if di < 1.25:
                wi = 1.0 - _smoothstep(iflat, 1.15, di)
                iy = -46.0 + (ipeak - (-46.0)) * wi
                if iy > h:
                    h = iy

    # Carve Structure 1's east coolant trench cleanly beneath its glowing slime slab
    if 320.0 <= x <= 448.0 and -64.0 <= z <= 384.0:
        h = -40.0

    return h


def playable_height(x: float, z: float) -> float:
    """Playable crater valley heightfield with leveled gullies carved for the lava brooks."""
    h = _base_playable_height(x, z)
    return carve_brook_height(
        x, z, h, LAVA_BROOKS,
        base_height_fn=_base_playable_height,
        depth=32.0,
        bank_margin=64.0,
    )


def horizon_height(x: float, z: float) -> float:
    """Continuous 3D Phobos crater mountain bowl for the sky_mesh pass.

    Stays strictly below y = -180 across the entire playable hull (+ coarse-grid
    margin) so the player can never walk underneath the distant horizon mesh,
    while remaining completely continuous (zero inner seam gaps) and sweeping
    up into towering 3D mountain ridges just beyond the playable canyon rim.
    """
    dx = x - HULL_CX
    dz = z - HULL_CZ
    r = math.hypot(dx, dz)
    ang = math.atan2(dz, dx)

    # Signed outside distance from the playable hull rectangle (half-size 2432 x 2240)
    # plus a 350u margin so coarse ~530u horizon triangles never interpolate above y = -180
    # anywhere inside the playable level (including Structure 3 & hull corners!).
    ox = max(0.0, abs(dx) - (0.5 * (HULL_X1 - HULL_X0) + 350.0))
    oz = max(0.0, abs(dz) - (0.5 * (HULL_Z1 - HULL_Z0) + 350.0))
    d_out = math.hypot(ox, oz)

    t_bowl = _smoothstep(0.0, 1800.0, d_out)
    t_inner = _smoothstep(250.0, 2600.0, d_out)
    rim1 = math.exp(-((r - 6800.0) / 2200.0) ** 2)
    rim2 = math.exp(-((r - 12400.0) / 3100.0) ** 2)

    ridges_lg = ridged_fbm2(x / 4000.0 + 1.4, z / 4000.0 - 2.2, octaves=4, seed=2001)
    ridges_sm = ridged_fbm2(x / 1700.0 - 3.7, z / 1700.0 + 1.9, octaves=3, seed=1993)

    north_boost = 0.68 + 0.55 * _smoothstep(-0.35, 0.85, math.sin(ang - 0.25))

    base = -180.0 + t_bowl * 620.0 + 210.0 * t_inner
    peaks = t_bowl * (1550.0 * rim1 + 2500.0 * rim2) * (0.45 + 0.75 * ridges_lg) * north_boost
    crags = 460.0 * t_inner * ridges_sm

    outer_drop = 1.0 - 0.55 * _smoothstep(13000.0, 17800.0, r)
    h = (base + peaks + crags) * outer_drop - 190.0 * _smoothstep(14000.0, 17800.0, r)
    return min(h, -180.0) if d_out <= 0.0 else h


def _point_in_poly_xz(x: float, z: float, poly) -> bool:
    inside = False
    n = len(poly)
    j = n - 1
    for i in range(n):
        xi, zi = poly[i]
        xj, zj = poly[j]
        if ((zi > z) != (zj > z)) and (x < (xj - xi) * (z - zi) / (zj - zi + 1e-12) + xi):
            inside = not inside
        j = i
    return inside


def generate_terrain_objs(artwork_dir: Path) -> Tuple[int, int, int]:
    """Generate playable curving-valley, lava brooks, and distant-horizon terrain OBJs."""
    models_dir = artwork_dir / "models" / "static"

    # Inset interior cutout polygons (~36u inside 32u concrete walls & y=-32..0 slabs)
    # so exterior terrain overlaps cleanly into all walls with ZERO chamfer holes!
    cutout_polys = [
        # Structure 1 main octagonal hall
        [(-132, -152), (132, -152), (248, -36), (248, 224), (132, 344), (-132, 344), (-248, 224), (-248, -36)],
        # Structure 1 north reactor annex
        [(-120, 420), (120, 420), (176, 512), (96, 584), (-96, 584), (-176, 512)],
        # Structure 2 front wing (Refinery Hall: x in [1024, 1488], z in [768, 1152])
        [(1060, 804), (1452, 804), (1452, 1020), (1336, 1112), (1148, 1112), (1060, 1020)],
        # Structure 2 rear wing (Canyon Turbine Bay: x in [1520, 1936], z in [416, 896])
        [(1500, 456), (1804, 426), (1896, 536), (1896, 756), (1792, 844), (1500, 844)],
        # Structure 3 Deep Canyon Citadel (x in [1760, 2368], z in [-1024, -480])
        [(1888, -984), (2240, -984), (2328, -880), (2328, -592), (2240, -516), (1888, -516), (1800, -592), (1800, -880)],
    ]

    def bunker_cutout(cx: float, cz: float) -> bool:
        for poly in cutout_polys:
            if _point_in_poly_xz(cx, cz, poly):
                return True
        if 348.0 < cx < 420.0 and -36.0 < cz < 356.0:
            return True
        return False

    _, n_play = export_heightfield_obj(
        models_dir / "crater_playable.obj",
        playable_height,
        x_min=HULL_X0,
        x_max=HULL_X1,
        z_min=HULL_Z0,
        z_max=HULL_Z1,
        nx=80,
        nz=74,
        flat_tex="stone/rock6_1",
        slope_tex="stone/rock2_1",
        cliff_tex="stone/rock1_1",
        uv_scale=224.0,
        cutout_fn=bunker_cutout,
    )

    def horizon_cutout(cx: float, cz: float) -> bool:
        return math.hypot(cx - HULL_CX, cz - HULL_CZ) > 17800.0

    _, n_horiz = export_heightfield_obj(
        models_dir / "crater_horizon.obj",
        horizon_height,
        x_min=HULL_CX - 18000.0,
        x_max=HULL_CX + 18000.0,
        z_min=HULL_CZ - 18000.0,
        z_max=HULL_CZ + 18000.0,
        nx=68,
        nz=68,
        flat_tex="stone/rock6_1",
        slope_tex="stone/rock1_1",
        cliff_tex="stone/rock1_1",
        uv_scale=1200.0,
        cutout_fn=horizon_cutout,
    )

    _, n_lava = export_lava_brooks_obj(
        models_dir / "crater_lava.obj",
        playable_height,
        LAVA_BROOKS,
        tex="env/lavaa",
        step=28.0,
        lift_above_bed=12.0,
        uv_scale=96.0,
    )

    return n_play, n_horiz, n_lava


def build_crater_outpost(atmosphere: str | None = None, horizon_model: str = "models/static/crater_horizon.obj") -> WireProject:
    proj = WireProject()

    # Palette: weathered Phobos brutalist concrete/steel vs dark basalt canyon & magma
    RUST_WALL = "wall/con1_4"          # rust-streaked concrete (3D meshtile)
    GRIME_WALL = "wall/wall5_1"        # moss/grime concrete panels (3D meshtile)
    DIRTY_WALL = "wall/dirty1_1"       # decayed dark concrete
    BRICK_MT = "brick/brick53_1"       # dark mortared industrial brick (3D meshtile)
    STEEL_MT = "metal/metal5_1"        # X-braced pressed steel (3D meshtile)
    SLAT_MT = "metal/metal11_8"        # corrugated brushed steel (3D meshtile)
    ARMOR_MT = "metal/metal8_3"        # stamped armor plates (3D meshtile)
    TRIM = "metal/metal11_3"           # dark rusted steel trim
    CEIL_DARK = "metal/metal13_1"      # dark industrial ceiling
    FLOOR_TECH = "floor/floor1"        # gridded techbase floor
    FLOOR_DARK = "stone/mar1_1"        # dark weathered stone
    ROCK_GRAVEL = "stone/rock6_1"      # dark canyon floor
    SLIME = "env/slimeb"               # radioactive green coolant
    LAVA = "env/lavaa"                 # glowing molten magma lake
    SKY = "sky/sky1"                   # opens to sky4_dark + 3D crater_horizon!
    BLUE_PANEL = "light/blue1_2"       # vivid cobalt computer glow
    RED_PANEL = "light/red1_3"         # crimson reactor glow
    AMBER_LAMP = "light/lamp4_1"       # warm beacon strip

    # =========================================================================
    # 1. SEALED OUTDOOR SKY HULL (Coarse 6-brush BSP enclosure)
    # =========================================================================
    T = 64
    YBOT, YTOP = -128, 1536
    proj.add_box((HULL_X0 - T, YBOT - T, HULL_Z0 - T), (HULL_X1 + T, YBOT,     HULL_Z1 + T), tex=ROCK_GRAVEL)
    proj.add_box((HULL_X0 - T, YTOP,     HULL_Z0 - T), (HULL_X1 + T, YTOP + T, HULL_Z1 + T), tex=SKY)
    proj.add_box((HULL_X0 - T, YBOT, HULL_Z0 - T), (HULL_X0,     YTOP, HULL_Z1 + T), tex=SKY)
    proj.add_box((HULL_X1,     YBOT, HULL_Z0 - T), (HULL_X1 + T, YTOP, HULL_Z1 + T), tex=SKY)
    proj.add_box((HULL_X0, YBOT, HULL_Z0 - T), (HULL_X1, YTOP, HULL_Z0),     tex=SKY)
    proj.add_box((HULL_X0, YBOT, HULL_Z1),     (HULL_X1, YTOP, HULL_Z1 + T), tex=SKY)

    # =========================================================================
    # 2. STRUCTURE 1 — ENTRY OUTPOST (Octagonal Bunker, Y in [0, 192])
    # =========================================================================
    bunker_pts = [
        (-160, -192), ( 160, -192), ( 288,  -64), ( 288,  256),
        ( 160,  384), (-160,  384), (-288,  256), (-288,  -64),
    ]
    add_poly_sector(
        proj,
        bunker_pts,
        floor_y=0,
        ceil_y=192,
        wall_thick=32,
        slab_thick=32,
        floor_tex=FLOOR_DARK,
        ceil_tex=CEIL_DARK,
        wall_tex=RUST_WALL,
        trim_tex=TRIM,
        edges={
            0: EdgeSpec(
                tex=GRIME_WALL,
                openings=[
                    WallOpening(20, 88, 36, 144, sill_tex=RUST_WALL, lintel_tex=TRIM),
                    WallOpening(112, 208, 0, 128, lintel_tex=TRIM),
                    WallOpening(232, 300, 36, 144, sill_tex=RUST_WALL, lintel_tex=TRIM),
                ],
            ),
            1: EdgeSpec(tex=TRIM, openings=[WallOpening(28, 152, 36, 148, sill_tex=RUST_WALL, lintel_tex=TRIM)]),
            2: EdgeSpec(
                tex=GRIME_WALL,
                openings=[
                    WallOpening(40, 144, 36, 144, sill_tex=RUST_WALL, lintel_tex=TRIM),
                    WallOpening(176, 280, 36, 144, sill_tex=RUST_WALL, lintel_tex=TRIM),
                ],
            ),
            3: EdgeSpec(tex=STEEL_MT),
            4: EdgeSpec(
                tex=ARMOR_MT,
                openings=[
                    WallOpening(32, 128, 36, 136, sill_tex=DIRTY_WALL, lintel_tex=TRIM),
                    WallOpening(160, 256, 0, 128, lintel_tex=TRIM),
                ],
            ),
            5: EdgeSpec(tex=STEEL_MT),
            6: EdgeSpec(
                tex=GRIME_WALL,
                openings=[
                    WallOpening(40, 144, 36, 144, sill_tex=RUST_WALL, lintel_tex=TRIM),
                    WallOpening(176, 280, 36, 144, sill_tex=RUST_WALL, lintel_tex=TRIM),
                ],
            ),
            7: EdgeSpec(tex=TRIM, openings=[WallOpening(28, 152, 36, 148, sill_tex=RUST_WALL, lintel_tex=TRIM)]),
        },
    )

    add_polygon_slab(proj, [(-72, -176), (72, -176), (96, 368), (-96, 368)], 0, 6, tex=TRIM, top_tex=FLOOR_TECH)
    for px, pz in ((-128, 0), (128, 0), (-128, 208), (128, 208)):
        proj.add_curved_pillar(px, pz, radius=20, y_min=16, y_max=192, tex="metal/metal11_1", shadow_core=True)
        proj.add_box((px - 26, 0, pz - 26), (px + 26, 16, pz + 26), tex=TRIM)
    add_angled_wall(proj, (-256, 240), (-168, 328), 0, 56, thick=24, tex=TRIM, top_tex=SLAT_MT, outward_side=1.0)
    add_angled_wall(proj, (-260, 248), (-176, 332), 60, 116, thick=8, tex=BLUE_PANEL, outward_side=1.0)

    # Structure 1 North Reactor Annex
    annex_pts = [(-160, 416), (160, 416), (224, 512), (128, 624), (-128, 624), (-224, 512)]
    add_poly_sector(
        proj,
        annex_pts,
        floor_y=0,
        ceil_y=176,
        wall_thick=32,
        slab_thick=32,
        floor_tex=FLOOR_TECH,
        ceil_tex=CEIL_DARK,
        wall_tex=ARMOR_MT,
        trim_tex=TRIM,
        edges={
            0: EdgeSpec(open=True),
            1: EdgeSpec(tex=STEEL_MT),
            2: EdgeSpec(tex=ARMOR_MT, openings=[WallOpening(26, 122, 0, 128, lintel_tex=TRIM)]),
            3: EdgeSpec(tex=DIRTY_WALL),
            4: EdgeSpec(tex=ARMOR_MT),
            5: EdgeSpec(tex=STEEL_MT),
        },
    )
    proj.add_cylinder(0, 528, radius=56, y_min=0, y_max=16, sides=8, tex=TRIM, top_tex="floor/penta1_1")
    proj.add_box((-24, 16, 560), (24, 160, 592), tex=RED_PANEL)

    # Structure 1 Rooftop: solid armored curved barrel dome + beacons
    proj.add_box((-192, 224, -224), (192, 244, -196), tex=TRIM)
    proj.add_box((-192, 224,  388), (192, 244,  416), tex=TRIM)
    proj.add_box((-320, 224,  -64), (-292, 244, 256), tex=TRIM)
    proj.add_box(( 292, 224,  -64), ( 320, 244, 256), tex=TRIM)
    proj.add_box((-108, 224, -96), (-84, 256, 288), tex=TRIM)
    proj.add_box((  84, 224, -96), (108, 256, 288), tex=TRIM)
    proj.add_box((-84, 224, -96), (84, 256, 288), tex=TRIM)
    proj.add_box((-56, 234, -98), (56, 248, -94), tex=AMBER_LAMP)
    proj.add_arch_soffit((0, 256, 96), span=168, rise=42, depth=384, axis="z", tex=STEEL_MT, cap_ends=False, flip=True)
    for z_end, nz in ((-96.0, -1.0), (288.0, 1.0)):
        proj.add_cpoly(
            [
                ((-84.0, 256.0, z_end), (-84.0, 298.0, z_end)),
                ((  0.0, 298.0, z_end), ( 84.0, 298.0, z_end)),
                (( 84.0, 256.0, z_end), None),
            ],
            norm=(0.0, 0.0, nz),
            tex=TRIM,
        )
    proj.add_box((-168, 224,  48), (-136, 240, 144), tex=TRIM, face_tex={"+y": BLUE_PANEL})
    proj.add_box(( 136, 224,  48), ( 168, 240, 144), tex=TRIM, face_tex={"+y": BLUE_PANEL})
    proj.add_box(( -48, 224, -168), ( 48, 236, -144), tex=TRIM, face_tex={"+y": AMBER_LAMP})
    proj.add_box((-56, 208, 488), (56, 228, 568), tex=TRIM, face_tex={"+y": RED_PANEL})

    # Structure 1 South Entry Forecourt & Sealed East Coolant Trench
    proj.add_box((-192, -32, -360), (192, 0, -192), tex=DIRTY_WALL, face_tex={"+y": FLOOR_DARK})
    proj.add_box((-48, 0, -240), (48, 2, -216), tex=AMBER_LAMP)
    for sx in (-168, 168):
        proj.add_box((sx - 16, 0, -344), (sx + 16, 96, -312), tex=TRIM)
        proj.add_box((sx - 12, 72, -348), (sx + 12, 92, -308), tex=AMBER_LAMP)

    proj.add_box((320, -48, -64), (448, -32, 384), tex=DIRTY_WALL)
    proj.add_box((448, -48, -96), (480,   8, 416), tex=DIRTY_WALL, face_tex={"+y": TRIM})
    proj.add_box((320, -48, -96), (448,   8, -64), tex=DIRTY_WALL, face_tex={"+y": TRIM})
    proj.add_box((320, -48, 384), (448,   8, 416), tex=DIRTY_WALL, face_tex={"+y": TRIM})
    proj.add_box((308, -48, 256), (324,   8, 416), tex=DIRTY_WALL, face_tex={"+y": TRIM})
    add_polygon_slab(proj, [(324, -60), (444, -60), (444, 380), (324, 380)], -32, -12, tex=SLIME, top_tex=SLIME, contents=BRUSH_LIQUID)

    # =========================================================================
    # 3. CURVING VALLEY CAUSEWAY (Structure 1 Annex -> Structure 2 West Entry)
    # =========================================================================
    add_polygon_slab(proj, [(160, 560), (260, 480), (720, 816), (620, 944)], -32, 0, tex=DIRTY_WALL, top_tex=FLOOR_DARK)
    add_polygon_slab(proj, [(620, 816), (1024, 816), (1024, 1008), (620, 1008)], -32, 0, tex=DIRTY_WALL, top_tex=FLOOR_TECH)
    for bx, bz in ((380, 620), (650, 824), (880, 832)):
        proj.add_box((bx - 12, 0, bz - 12), (bx + 12, 88, bz + 12), tex=TRIM)
        proj.add_box((bx - 10, 66, bz - 14), (bx + 10, 84, bz + 14), tex=AMBER_LAMP)

    # =========================================================================
    # 4. STRUCTURE 2 — LOWER REFINERY & HIDDEN TURBINE WING
    #    Shifted slightly NE for the 30% wider, more spacious valley!
    #    Front Wing: x in [1024, 1488], z in [768, 1152], Y in [0, 224]
    #    Rear Wing:  x in [1520, 1936], z in [416, 896],  Y in [0, 192]
    # =========================================================================
    s2_front_pts = [
        (1024,  768),
        (1488,  768),
        (1488, 1056),
        (1360, 1152),
        (1120, 1152),
        (1024, 1056),
    ]
    add_poly_sector(
        proj,
        s2_front_pts,
        floor_y=0,
        ceil_y=224,
        wall_thick=32,
        slab_thick=32,
        floor_tex=FLOOR_DARK,
        ceil_tex=CEIL_DARK,
        wall_tex=BRICK_MT,
        trim_tex=TRIM,
        edges={
            0: EdgeSpec(
                tex=GRIME_WALL,
                openings=[
                    WallOpening(48, 176, 40, 164, sill_tex=RUST_WALL, lintel_tex=TRIM),
                    WallOpening(240, 384, 40, 164, sill_tex=RUST_WALL, lintel_tex=TRIM),
                ],
            ),
            1: EdgeSpec(tex=STEEL_MT, openings=[WallOpening(16, 144, 0, 160, lintel_tex=TRIM)]),
            2: EdgeSpec(tex=ARMOR_MT),
            3: EdgeSpec(tex=BRICK_MT),
            4: EdgeSpec(tex=STEEL_MT),
            5: EdgeSpec(
                tex=RUST_WALL,
                openings=[
                    WallOpening(80, 192, 0, 136, lintel_tex=TRIM),
                    WallOpening(216, 268, 40, 164, sill_tex=RUST_WALL, lintel_tex=TRIM),
                ],
            ),
        },
    )

    add_polygon_slab(proj, [(1056, 864), (1472, 864), (1472, 992), (1056, 992)], 0, 8, tex=TRIM, top_tex=FLOOR_TECH)
    for px, pz in ((1184, 848), (1184, 1040), (1344, 848), (1344, 1040)):
        proj.add_curved_pillar(px, pz, radius=22, y_min=16, y_max=224, tex="metal/metal11_1", shadow_core=True)
        proj.add_box((px - 28, 0, pz - 28), (px + 28, 16, pz + 28), tex=TRIM)
    # Tall brutalist comms/refinery tower rising above Structure 2
    proj.add_box((1168, 256, 872), (1360, 344, 1048), tex=ARMOR_MT, face_tex={"+y": TRIM})
    proj.add_box((1200, 344, 904), (1328, 368, 1016), tex=TRIM, face_tex={"+y": CEIL_DARK})
    proj.add_box((1164, 296, 896), (1364, 324, 1024), tex=BLUE_PANEL)
    proj.add_box((1216, 356, 920), (1312, 376, 1000), tex=RED_PANEL)

    # Structure 2 Hidden Rear Wing ("Canyon Turbine Bay", overlooks the Molten Lava Pond!)
    s2_rear_pts = [
        (1520, 448),  # 0: South angled wall -> wide panoramic windows & exit doorway onto Lava Pond shore!
        (1840, 416),  # 1: SE wall -> doorway leading down to the Lava Pond & Islands!
        (1936, 544),  # 2: East
        (1936, 816),  # 3: NE
        (1824, 912),  # 4: North
        (1520, 912),  # 5: West (open portal from Front Wing)
    ]
    add_poly_sector(
        proj,
        s2_rear_pts,
        floor_y=0,
        ceil_y=192,
        wall_thick=32,
        slab_thick=32,
        floor_tex=FLOOR_TECH,
        ceil_tex=CEIL_DARK,
        wall_tex=STEEL_MT,
        trim_tex=TRIM,
        edges={
            0: EdgeSpec(
                tex=RUST_WALL,
                openings=[
                    WallOpening(28, 128, 36, 148, sill_tex=DIRTY_WALL, lintel_tex=TRIM),
                    WallOpening(156, 260, 0, 132, lintel_tex=TRIM),  # South exit directly toward Lava Pond islands!
                ],
            ),
            1: EdgeSpec(tex=TRIM, openings=[WallOpening(32, 128, 36, 144, sill_tex=RUST_WALL, lintel_tex=TRIM)]),
            2: EdgeSpec(tex=ARMOR_MT),
            3: EdgeSpec(tex=BRICK_MT),
            4: EdgeSpec(tex=STEEL_MT),
            5: EdgeSpec(tex=DIRTY_WALL, openings=[WallOpening(16, 144, 0, 160)]),
        },
    )
    proj.add_arch_soffit((1728, 152, 672), span=288, rise=38, depth=352, axis="z", tex=CEIL_DARK, cap_ends=True, cap_tex=TRIM)
    proj.add_cylinder(1728, 672, radius=64, y_min=0, y_max=18, sides=8, tex=TRIM, top_tex="floor/penta1_1")
    # Small weathered stone overlook dock on the north shore of the Molten Lava Pond
    proj.add_box((1672, -32, 240), (1848, 0, 424), tex=DIRTY_WALL, face_tex={"+y": FLOOR_DARK})

    # =========================================================================
    # 5. MOLTEN LAVA POND WITH 5 SCULPTED BASALT ISLANDS (Real BRUSH_LIQUID!)
    #    Flat incandescent magma surface at y = -18.0; the 5 basalt islands in
    #    crater_playable.obj pierce organically right up through y = -18 to y = 0..46!
    # =========================================================================
    add_polygon_slab(
        proj,
        [(1500, -470), (2420, -470), (2420, 290), (1500, 290)],
        -48,
        -18,
        tex=LAVA,
        top_tex=LAVA,
        contents=BRUSH_LIQUID,
    )

    # =========================================================================
    # 6. STRUCTURE 3 — THE DEEP CANYON CITADEL (At the Far End of the Valley!)
    #    Perched on the south shore of the Molten Lava Pond (x in [1760, 2368],
    #    z in [-1024, -480], Y in [0, 240]). Completely hidden from spawn!
    # =========================================================================
    # South lava-shore concrete landing apron leading into Structure 3's North Gate
    proj.add_box((1904, -32, -480), (2176, 0, -372), tex=DIRTY_WALL, face_tex={"+y": FLOOR_DARK})

    s3_pts = [
        (1888, -1024),  # 0: South back wall (deep canyon end)
        (2240, -1024),  # 1: SE chamfer
        (2368,  -896),  # 2: East wall
        (2368,  -608),  # 3: NE chamfer (wide window onto east lava islands!)
        (2240,  -480),  # 4: North front wall (Grand Gate + twin wide windows facing Lava Pond!)
        (1888,  -480),  # 5: NW chamfer (wide window onto west lava spire!)
        (1760,  -608),  # 6: West wall
        (1760,  -896),  # 7: SW chamfer
    ]
    add_poly_sector(
        proj,
        s3_pts,
        floor_y=0,
        ceil_y=240,
        wall_thick=32,
        slab_thick=32,
        floor_tex=FLOOR_DARK,
        ceil_tex=CEIL_DARK,
        wall_tex=BRICK_MT,
        trim_tex=TRIM,
        edges={
            0: EdgeSpec(tex=ARMOR_MT),
            1: EdgeSpec(tex=STEEL_MT),
            2: EdgeSpec(tex=BRICK_MT),
            3: EdgeSpec(tex=TRIM, openings=[WallOpening(28, 152, 40, 176, sill_tex=RUST_WALL, lintel_tex=TRIM)]),
            # Edge 4 (north wall (2240,-480)->(1888,-480), len=352): Grand Gate + flanking open windows!
            4: EdgeSpec(
                tex=ARMOR_MT,
                openings=[
                    WallOpening(24, 104, 40, 176, sill_tex=RUST_WALL, lintel_tex=TRIM),
                    WallOpening(128, 224, 0, 152, lintel_tex=TRIM),
                    WallOpening(248, 328, 40, 176, sill_tex=RUST_WALL, lintel_tex=TRIM),
                ],
            ),
            5: EdgeSpec(tex=TRIM, openings=[WallOpening(28, 152, 40, 176, sill_tex=RUST_WALL, lintel_tex=TRIM)]),
            6: EdgeSpec(tex=BRICK_MT),
            7: EdgeSpec(tex=STEEL_MT),
        },
    )

    # Structure 3 Interior Sanctum: grand stepped crimson/cobalt reactor dais, 4 towering columns, vaulted roof!
    add_polygon_slab(proj, [(1968, -960), (2160, -960), (2160, -512), (1968, -512)], 0, 8, tex=TRIM, top_tex=FLOOR_TECH)
    proj.add_cylinder(2064, -768, radius=96, y_min=8, y_max=28, sides=8, tex=TRIM, top_tex="floor/penta1_1")
    for px, pz in ((1920, -640), (2208, -640), (1920, -880), (2208, -880)):
        proj.add_curved_pillar(px, pz, radius=24, y_min=16, y_max=240, tex="metal/metal11_1", shadow_core=True)
        proj.add_box((px - 30, 0, pz - 30), (px + 30, 16, pz + 30), tex=TRIM)
    # Glowing crimson sanctuary monolith behind the dais
    proj.add_box((2032, 28, -992), (2096, 208, -960), tex=RED_PANEL)
    # Structure 3 Exterior Twin Rooftop Power Pylons + Armored Vault Crown (seen across the Lava Pond!)
    proj.add_box((1888, 272, -896), (2240, 304, -608), tex=TRIM)
    proj.add_arch_soffit((2064, 304, -752), span=224, rise=54, depth=288, axis="z", tex=STEEL_MT, cap_ends=False, flip=True)
    for z_end, nz in ((-896.0, -1.0), (-608.0, 1.0)):
        proj.add_cpoly(
            [
                ((1952.0, 304.0, z_end), (1952.0, 358.0, z_end)),
                ((2064.0, 358.0, z_end), (2176.0, 358.0, z_end)),
                ((2176.0, 304.0, z_end), None),
            ],
            norm=(0.0, 0.0, nz),
            tex=TRIM,
        )
    for px in (1896, 2232):
        proj.add_box((px - 24, 272, -544), (px + 24, 396, -496), tex=ARMOR_MT, face_tex={"+y": TRIM})
        proj.add_box((px - 28, 344, -548), (px + 28, 376, -492), tex=RED_PANEL)

    # =========================================================================
    # 7. STATIC TERRAIN, LAVA BROOKS, 3D DISTANT HORIZON & SLOTTED STEEL FENCES
    # =========================================================================
    proj.add_static_mesh(
        "models/static/crater_playable.obj",
        origin=(0, 0, 0),
        collision="tri_prism",
        cast_shadows=True,
        receive_sky_light=True,
    )
    proj.add_static_mesh(
        "models/static/crater_lava.obj",
        origin=(0, 0, 0),
        collision="none",
        cast_shadows=False,
        emissive=True,
    )
    proj.add_sky_mesh(
        horizon_model,
        origin=(0, 0, 0),
    )

    # Forecourt & coolant trench slotted steel fence1 barriers
    for fz in (-288, -224):
        for fx in (-188, 188):
            proj.add_static_mesh(
                "models/static/fence1.obj",
                origin=(fx, 0, fz),
                angles=(0, 90, 0),
                scale=(64, 52, 48),
                collision="bbox",
                cast_shadows=True,
                receive_sky_light=True,
            )
    for fz in (0, 80, 160, 240, 320):
        proj.add_static_mesh(
            "models/static/fence1.obj",
            origin=(464, 8, fz),
            angles=(0, 90, 0),
            scale=(80, 52, 48),
            collision="bbox",
            cast_shadows=True,
            receive_sky_light=True,
        )
    # 4 connected fence1 panels lining the south edge of the curving causeway around the bend!
    for fx in (668, 748, 828, 908):
        proj.add_static_mesh(
            "models/static/fence1.obj",
            origin=(fx, 0, 820),
            angles=(0, 0, 0),
            scale=(80, 52, 48),
            collision="bbox",
            cast_shadows=True,
            receive_sky_light=True,
        )
    # Connected fence1 panels flanking Structure 3's north lava-shore apron!
    for fx in (1908, 2172):
        proj.add_static_mesh(
            "models/static/fence1.obj",
            origin=(fx, 0, -424),
            angles=(0, 90, 0),
            scale=(96, 54, 48),
            collision="bbox",
            cast_shadows=True,
            receive_sky_light=True,
        )

    # Withered dead trees (tree3.obj salvaged from v2): stark silhouettes framing
    # the ridge hideout, western lava brook, valley bend, and west lava islet!
    withered_trees = [
        ( -540.0,  -955.0,  25.0, 195.0),  # Right-front shoulder of the 30m hideout
        ( -455.0,  -135.0, -60.0, 225.0),  # Beside the glowing western lava cascade
        (  510.0,   920.0, 115.0, 240.0),  # Leaning over the curving valley bend
        ( 1715.0,  -165.0,-125.0, 215.0),  # Solitary charred tree on the West Lava Islet (out of stepping path!)
        ( 1755.0,  -455.0,  40.0, 235.0),  # Framing Structure 3's lava shore approach
    ]
    for tx, tz, tyaw, tscl in withered_trees:
        ty = playable_height(tx, tz) - 14.0
        proj.add_static_mesh(
            "models/static/tree3.obj",
            origin=(tx, ty, tz),
            angles=(0.0, tyaw, 0.0),
            scale=(tscl, tscl, tscl),
            collision="none",
            cast_shadows=True,
            receive_sky_light=True,
        )

    # Faceted volcanic basalt boulders (rock1.obj salvaged from v2): framing the
    # hiding spot, anchoring the valley bend, and flanking Structure 3's shore
    # (keeping the lava pond stepping-stone islands clean & uncluttered!)
    basalt_boulders = [
        ( -875.0, -1040.0,  15.0, (210.0, 165.0, 180.0)),  # Hideout left cover rock
        ( -625.0, -1205.0, -40.0, (170.0, 130.0, 150.0)),  # Hideout right cover rock
        (  260.0, -1080.0,  75.0, (190.0, 145.0, 170.0)),  # Upper ridge trail marker
        ( -400.0,  -260.0, -25.0, (165.0, 115.0, 150.0)),  # West basin lava bank
        ( -360.0,   480.0, 110.0, (185.0, 130.0, 165.0)),  # NW flank of Structure 1
        (  720.0,   650.0,  50.0, (220.0, 160.0, 190.0)),  # Inner corner of basalt promontory
        ( 1835.0,  -395.0,  30.0, (165.0, 115.0, 145.0)),  # Flanking Structure 3's north shore
    ]
    for rx, rz, ryaw, rscl in basalt_boulders:
        ry = playable_height(rx, rz) - 14.0
        proj.add_static_mesh(
            "models/static/rock1.obj",
            origin=(rx, ry, rz),
            angles=(0.0, ryaw, 0.0),
            scale=rscl,
            collision="bbox",
            cast_shadows=True,
            receive_sky_light=True,
        )

    # =========================================================================
    # 8. DOORS
    # =========================================================================
    proj.add_door(origin=(0, 64, -208), size=(96, 128, 16), move_dir=(0, 1, 0), speed=130.0, wait=4.5, trigger="auto", key="none", style="metal")
    proj.add_door(origin=(-48, 64, 400), size=(96, 128, 16), move_dir=(0, 1, 0), speed=130.0, wait=4.5, trigger="auto", key="none", style="metal")
    proj.add_door(origin=(1008, 68, 920), size=(16, 136, 112), move_dir=(0, 1, 0), speed=130.0, wait=4.5, trigger="auto", key="none", style="metal")
    # Structure 3 Citadel Grand North Gate facing the Molten Lava Pond!
    proj.add_door(origin=(2064, 76, -464), size=(96, 152, 16), move_dir=(0, 1, 0), speed=120.0, wait=5.0, trigger="auto", key="none", style="metal")

    # =========================================================================
    # 9. SPAWN (30m UP IN DARK ROCKY HIDING SPOT!) & HIGH-CONTRAST NIGHT LIGHTING
    # =========================================================================
    proj.add_player_start((-760, 544, -1120), direction=(0.56, -0.30, 0.77))

    if atmosphere:
        proj.apply_atmosphere(
            atmosphere,
            origin=(0, 128, 0),
            name="sector_crater",
            add_sky_mesh=False,
            mist_scale=0.72,
            horizon_dist=16800.0,
        )
    else:
        proj.add_sector(
            (0, 128, 0),
            name="sector_crater",
            ambient=(0.032, 0.044, 0.088),
            sky="roerich_phobos",
            gloom=0.0,
            gloom_dist=4000.0,
            mist=0.68,
            mist_dist=4400.0,
            mist_color=(0.042, 0.060, 0.145),
            mist_height=720.0,
            # Note: r_sky.cpp rotates sky_matrix by (longitude + 180 deg), so roerich_phobos's
            # skybox moon at (+0.46, +0.34, +0.82) appears in world direction (-0.46, +0.34, -0.82).
            # sky_light_dir is ray travel direction (-world_moon_to) = (+0.46, -0.34, +0.82).
            sky_light_dir=(0.46, -0.34, 0.82),
            sky_light_color=(0.24, 0.29, 0.44),
            horizon_color=(0.042, 0.060, 0.145),
            horizon_dist=16800.0,
        )

    # --- Structure 1 Exterior & Interior ---
    proj.add_light((-168, 108, -328), value=210, color=(1.0, 0.72, 0.36), style="pulse_soft")
    proj.add_light(( 168, 108, -328), value=210, color=(1.0, 0.72, 0.36), style="pulse_soft")
    proj.add_light((   0, 136, -248), value=230, color=(1.0, 0.80, 0.50))
    proj.add_light((-152, 272,   96), value=210, color=(0.35, 0.62, 1.0))
    proj.add_light(( 152, 272,   96), value=210, color=(0.35, 0.62, 1.0))
    proj.add_light((   0, 310, -136), value=185, color=(1.0, 0.78, 0.48))
    proj.add_light((   0, 268,  528), value=200, color=(1.0, 0.26, 0.20), style="pulse_soft")
    proj.add_light((384, 36,  40), value=220, color=(0.24, 1.0, 0.30))
    proj.add_light((384, 36, 200), value=240, color=(0.22, 1.0, 0.28))
    proj.add_light((384, 36, 340), value=200, color=(0.26, 1.0, 0.32))

    proj.add_light((   0, 144,  -64), value=240, color=(1.0, 0.84, 0.58))
    proj.add_light((-196, 108,  252), value=210, color=(0.22, 0.54, 1.0))
    proj.add_light(( 168, 128,   96), value=190, color=(0.88, 0.92, 1.0))
    proj.add_light((-168, 128,   48), value=185, color=(1.0, 0.82, 0.56), style="neon_broken")
    proj.add_light((   0, 112,  520), value=230, color=(1.0, 0.24, 0.18), style="pulse_soft")

    # --- Curving Valley Causeway Guide Beacons ---
    proj.add_light((380, 112, 620), value=220, color=(1.0, 0.74, 0.38))
    proj.add_light((650, 112, 836), value=225, color=(1.0, 0.74, 0.38), style="pulse_soft")
    proj.add_light((880, 112, 848), value=225, color=(1.0, 0.74, 0.38))

    # --- Structure 2 (Refinery Hall + Tall Tower + Hidden Turbine Bay) ---
    proj.add_light((1264, 396,  960), value=330, color=(0.28, 0.58, 1.0))
    proj.add_light((1264, 412,  960), value=250, color=(1.0, 0.26, 0.18), style="pulse_soft")
    proj.add_light((1184, 136,  720), value=240, color=(1.0, 0.80, 0.48))
    proj.add_light((1184, 156,  908), value=270, color=(1.0, 0.82, 0.52))
    proj.add_light((1384, 156, 1008), value=240, color=(0.24, 0.56, 1.0))
    proj.add_light((1284, 156,  816), value=220, color=(1.0, 0.78, 0.46), style="neon_broken")
    proj.add_light((1704, 144,  672), value=260, color=(1.0, 0.26, 0.20), style="pulse_soft")
    proj.add_light((1780, 128,  500), value=220, color=(1.0, 0.80, 0.50))

    # --- Molten Lava Pond & Basalt Islands Fiery Glow! ---
    proj.add_light((1810,  48,   75), value=250, color=(1.0, 0.34, 0.06), style="fire1")
    proj.add_light((1975, 104,  -85), value=300, color=(1.0, 0.42, 0.10), style="pulse_soft")
    proj.add_light((2165,  52, -110), value=250, color=(1.0, 0.32, 0.05), style="fire1")
    proj.add_light((1730,  64, -170), value=240, color=(1.0, 0.30, 0.05))
    proj.add_light((1985,  48, -295), value=260, color=(1.0, 0.34, 0.06), style="pulse_soft")

    # --- Structure 3 (Deep Canyon Citadel — glowing dramatically across the Lava Pond!) ---
    proj.add_light((2064, 140, -420), value=280, color=(1.0, 0.78, 0.44))
    proj.add_light((1896, 412, -520), value=280, color=(1.0, 0.22, 0.14), style="pulse_soft")
    proj.add_light((2232, 412, -520), value=280, color=(1.0, 0.22, 0.14), style="pulse_soft")
    proj.add_light((2064, 384, -752), value=310, color=(0.30, 0.58, 1.0))
    # Citadel Interior Sanctum
    proj.add_light((2064, 176, -640), value=280, color=(1.0, 0.80, 0.52))
    proj.add_light((2064, 144, -848), value=300, color=(1.0, 0.20, 0.14), style="pulse_soft")
    proj.add_light((1900, 144, -768), value=220, color=(0.24, 0.56, 1.0))
    proj.add_light((2228, 144, -768), value=220, color=(0.24, 0.56, 1.0))

    # --- Fiery Magma Underglow along the 3 Lava Brooks ---
    for lx, lz in ((-1040, -210), (-740, -110), (-530, 140), (-510, 420), (-310, 780)):
        proj.add_light((lx, playable_height(lx, lz) + 38.0, lz), value=185, color=(1.0, 0.32, 0.06), style="fire1")
    for lx, lz in ((600, 680), (860, 740), (1180, 670), (1460, 460), (1640, 200)):
        proj.add_light((lx, playable_height(lx, lz) + 38.0, lz), value=190, color=(1.0, 0.30, 0.05), style="pulse_soft")
    for lx, lz in ((1600, 1480), (1600, 1180)):
        proj.add_light((lx, playable_height(lx, lz) + 40.0, lz), value=185, color=(1.0, 0.32, 0.06), style="fire1")

    # Subtle cold rim light in the rocky hiding spot
    proj.add_light((-760, 580, -1100), value=120, color=(0.25, 0.34, 0.50))

    # --- Pickups & Sparse Atmospheric Encounters ---
    proj.add_item((-708, 504, -1068), style="shotgun")
    proj.add_item((-732, 504, -1048), style="shells")
    proj.add_item((-192, 28, 128), style="armor")
    proj.add_item(( 192, 28, 160), style="rocket")
    proj.add_item((1264, 32, 960), style="health")
    # Reward perched right on the Central Basalt Island in the middle of the Molten Lava Pond!
    proj.add_item((1975, 36, -125), style="armor")
    proj.add_item((2165, 32, -110), style="health")
    # Ultimate sanctum relic inside Structure 3 at the far end of the valley!
    proj.add_item((2064, 58, -768), style="megahealth")

    # Sparse patrols across all 3 structures + lava lake islands
    proj.add_monster((   0, 64, -276), style="trooper", direction=(-0.5, 0.0, -0.86))
    proj.add_monster(( -96, 64,   48), style="trooper", direction=(-0.5, 0.0, -0.86), ambush=True)
    proj.add_monster(( 384, 96,  160), style="imp", direction=(-0.8, 0.0, -0.6), ambush=True)
    proj.add_monster(( 780, 64,  900), style="trooper", direction=(-0.9, 0.0, -0.3), ambush=True)
    proj.add_monster((1304, 64,  948), style="berserker", direction=(-1.0, 0.0, 0.0), ambush=True)
    proj.add_monster((1728, 96,  610), style="imp", direction=(-0.6, 0.0, 0.8), ambush=True)
    # Hovering Imp patrolling over the Molten Lava Pond & Islands!
    proj.add_monster((2020, 96, -160), style="imp", direction=(-0.2, 0.0, 0.98), ambush=True)
    # Citadel guardians inside Structure 3
    proj.add_monster((2064, 64, -640), style="berserker", direction=(0.0, 0.0, 1.0), ambush=True)
    proj.add_monster((1952, 64, -840), style="trooper", direction=(0.3, 0.0, 0.95), ambush=True)

    return proj


def main() -> int:
    ap = argparse.ArgumentParser(description="Generate extended crater_outpost OBJs and .wire")
    ap.add_argument("--out-wire", default="/tmp/crater_outpost/crater_outpost.wire")
    ap.add_argument("--atmosphere", default=None,
                    help="Optional unified Roerich-Bryce preset (e.g. roerich_shambhala, roerich_storm, bryce_eclipse)")
    ap.add_argument("--export-ref-obj", default="", help="Optional path to export BSP reference .obj for Blender")
    args = ap.parse_args()

    art_dir = default_artwork_dir()
    n_play, n_horiz, n_lava = generate_terrain_objs(art_dir)
    print(f"Generated terrain OBJs: crater_playable.obj ({n_play} tris), crater_horizon.obj ({n_horiz} tris), crater_lava.obj ({n_lava} tris)")

    horizon_model = "models/static/crater_horizon.obj"
    if args.atmosphere:
        from pywired.roerich_sky import PALETTES, export_matching_sky_mesh_obj
        if args.atmosphere in PALETTES:
            h_rel = f"models/static/horizon_crater_{args.atmosphere}.obj"
            n_painted = export_matching_sky_mesh_obj(
                art_dir / h_rel,
                PALETTES[args.atmosphere],
                seed=1998,
                hull_box=(HULL_X0, HULL_X1, HULL_Z0, HULL_Z1),
                height_scale=460.0,
                base_y=-240.0,
                rise_dist=3200.0,
                bake_vcol=True,
            )
            print(f"Generated Roerich-painted 3D sky_mesh: {h_rel} ({n_painted} tris)")
            horizon_model = h_rel

    proj = build_crater_outpost(atmosphere=args.atmosphere, horizon_model=horizon_model)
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
