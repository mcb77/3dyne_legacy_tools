#!/usr/bin/env python3
"""crater_outpost ("Phobos Crater Valley" — The 1998 Dream Prototype).

Inspired by WHY.md §B:
  - Spawn ~30m up in the dark hills inside a rocky basalt hiding spot,
    looking down into a sweeping, shadowed Phobos canyon valley that
    curves around a dark basalt promontory.
  - Directly below sits Structure 1 (Entry Outpost); from it, a dimly lit
    industrial causeway & glowing green coolant channel bend around the
    valley curve into Structure 2 (the larger Refinery / Processing Plant),
    whose rear turbine wing disappears completely behind the dark rock bend!
  - Zone 1 (sky_mesh): Vast 3D distant crater mountain ring rendered in
    its own depth pass behind the playable world with full 3D parallax.
  - Zone 2 (playable heightfield -> .obj): Sculpted walkable curving valley
    + 30m SW overlook ridge + winding descent trail, exported as standard
    Wavefront .obj (openable/sculptable in Blender anytime).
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


# Playable sky-hull bounds (expanded NE for the curving canyon valley & Structure 2)
HULL_X0, HULL_X1 = -1536.0, 2304.0
HULL_Z0, HULL_Z1 = -1536.0, 2304.0
HULL_CX = 0.5 * (HULL_X0 + HULL_X1)  # 384.0
HULL_CZ = 0.5 * (HULL_Z0 + HULL_Z1)  # 384.0

# Winding walkable ridge trail from the SW rocky hiding spot (~y=460)
# smoothly down to Structure 1's illuminated South Forecourt (y=0).
TRAIL_WAYPOINTS = [
    (-640.0, 460.0, -960.0),   # 0: Rocky hiding spot 30m above valley floor
    (-220.0, 380.0, -1080.0),  # 1: Upper dark ridge crest
    ( 320.0, 265.0, -1000.0),  # 2: Sweeping SE overlook shoulder
    ( 520.0, 145.0, -680.0),   # 3: East descent slope
    ( 340.0,  42.0, -450.0),   # 4: Lower valley approach
    (   0.0,  -6.0, -340.0),   # 5: Structure 1 South Entry Forecourt
]

# Curving canyon valley floor spine (sweeps from Structure 1 NE around the
# dark basalt promontory at (780, 140), through Structure 2, and disappears
# SE behind the rocky curve into the hidden canyon cul-de-sac!)
VALLEY_SPINE = [
    (   0.0, -340.0, 310.0),   # Forecourt approach
    (   0.0,  120.0, 420.0),   # Structure 1 main basin
    ( 240.0,  540.0, 340.0),   # NE valley neck leaving Structure 1
    ( 640.0,  780.0, 310.0),   # Rounding the north side of the basalt promontory
    (1120.0,  820.0, 380.0),   # Structure 2 Front Wing (Refinery Hall)
    (1560.0,  560.0, 360.0),   # Structure 2 Rear Wing (curving behind the promontory!)
    (1820.0,  140.0, 280.0),   # Hidden deep canyon dead-end behind the rock bend
]

# Three glowing molten lava brooks carving through the dark Phobos canyon:
#  1) Western Ridge Cascade: pours down the dark basalt slope left of Structure 1
#     and skirts its western flank (immediately visible from the 30m hideout!)
#  2) Valley Bend Lava Stream: winds around the dark basalt promontory under the
#     curving causeway and vanishes behind the bend along Structure 2!
#  3) Far Canyon Seep: glowing molten vein trickling down the steep NE canyon wall
#     behind Structure 2's tower!
LAVA_BROOKS = [
    [
        (-1020.0, -240.0, 24.0),
        ( -780.0, -160.0, 30.0),
        ( -560.0,  -80.0, 34.0),
        ( -430.0,  120.0, 38.0),
        ( -420.0,  360.0, 36.0),
        ( -330.0,  590.0, 34.0),
        ( -160.0,  820.0, 28.0),
    ],
    [
        ( 460.0, 480.0, 28.0),
        ( 520.0, 580.0, 36.0),
        ( 700.0, 635.0, 40.0),
        ( 900.0, 585.0, 38.0),
        (1140.0, 560.0, 38.0),
        (1320.0, 470.0, 36.0),
        (1340.0, 260.0, 34.0),
        (1540.0, 140.0, 32.0),
    ],
    [
        (1480.0, 1420.0, 22.0),
        (1440.0, 1200.0, 26.0),
        (1460.0,  980.0, 30.0),
        (1580.0,  850.0, 28.0),
    ],
]


def _dist_to_valley_spine(x: float, z: float) -> Tuple[float, float]:
    """Return (min_dist_to_spine, interpolated_half_width)."""
    best_d = 1e18
    best_w = 320.0
    for i in range(len(VALLEY_SPINE) - 1):
        ax, az, aw = VALLEY_SPINE[i]
        bx, bz, bw = VALLEY_SPINE[i + 1]
        d, t = dist_point_to_segment_xz(x, z, ax, az, bx, bz)
        if d < best_d:
            best_d = d
            best_w = aw + (bw - aw) * t
    return best_d, best_w


def _base_playable_height(x: float, z: float) -> float:
    """Uncarved sculptural curving Phobos crater valley + 30m SW hiding spot + dark basalt bend."""
    d_val, w_val = _dist_to_valley_spine(x, z)

    # Canyon walls rise steeply outside the curving valley floor
    wall_t = _smoothstep(w_val * 0.72, w_val + 640.0, d_val)
    ridge = ridged_fbm2(x / 840.0 + 3.1, z / 840.0 - 1.7, octaves=4, seed=1998)
    detail = fbm2(x / 340.0 - 2.3, z / 340.0 + 4.5, octaves=3, seed=1993)

    h = -6.0 + wall_t * (470.0 + 290.0 * ridge) + wall_t * 46.0 * detail

    # Dramatic dark basalt promontory jutting out at (820, 120) inside the inner bend
    # of the curve! From the SW hiding spot (-640, 524, -960), Structure 2's front
    # towers & glowing windows curve right up to this cliff and its rear wing
    # physically DISAPPEARS behind it!
    d_prom = math.hypot((x - 820.0) / 310.0, (z - 120.0) / 330.0)
    prom_h = 460.0 * (1.0 - _smoothstep(0.28, 1.12, d_prom))
    prom_h *= (0.82 + 0.30 * ridge)
    h = max(h, -6.0 + prom_h)

    # Second outer framing rock buttress on the far north-west side of the bend
    d_nw = math.hypot((x - 160.0) / 340.0, (z - 1260.0) / 320.0)
    h = max(h, -6.0 + 540.0 * (1.0 - _smoothstep(0.2, 1.1, d_nw)) * (0.85 + 0.25 * ridge))

    # Carve the walkable switchback ridge trail down from the SW hiding spot
    h = carve_trail_height(x, z, h, TRAIL_WAYPOINTS, half_width=92.0, blend_margin=165.0)

    # Flatten the rocky hiding-spot shelf at (-640, -960, y=460)
    d_hide = math.hypot(x + 640.0, z + 960.0)
    w_hide = 1.0 - _smoothstep(76.0, 185.0, d_hide)
    h = h * (1.0 - w_hide) + 460.0 * w_hide

    # Two jagged basalt rock shoulders cradling the hiding spot on left (W) and right (SE)
    d_rock_l = math.hypot((x + 830.0) / 135.0, (z + 860.0) / 155.0)
    h += 115.0 * (1.0 - _smoothstep(0.25, 1.15, d_rock_l))
    d_rock_r = math.hypot((x + 440.0) / 120.0, (z + 1090.0) / 115.0)
    h += 95.0 * (1.0 - _smoothstep(0.25, 1.15, d_rock_r))

    # Keep sightline from hiding spot (-640, -960) cleanly open toward BOTH
    # Structure 1 (0, 64) AND the valley curve leading to Structure 2 (760, 740)
    for (ax, az, bx2, bz2, cap0, cap1, rad) in (
        (-520.0, -780.0, -80.0, -260.0, 390.0, 16.0, 220.0),
        (-480.0, -720.0, 440.0,  520.0, 385.0, 90.0, 210.0),
    ):
        dx, dz = bx2 - ax, bz2 - az
        t = max(0.0, min(1.0, ((x - ax) * dx + (z - az) * dz) / (dx * dx + dz * dz)))
        d_s = math.hypot(x - (ax + t * dx), z - (az + t * dz))
        scap = cap0 * (1.0 - t) + cap1 * t
        if d_s < rad and h > scap:
            w_s = 1.0 - _smoothstep(rad * 0.35, rad, d_s)
            h = h * (1.0 - w_s) + scap * w_s

    # Analytical flat basin carving at y = -6.0 under ALL structures & causeway
    pad_rects = [
        (-340.0,  475.0, -360.0,  640.0),
        ( 200.0,  900.0,  500.0,  920.0),
        ( 840.0, 1380.0,  610.0, 1060.0),
        (1320.0, 1840.0,  260.0,  800.0),
        (1580.0, 1980.0,   40.0,  340.0),
    ]
    min_pad_d = 1e18
    for x0, x1, z0, z1 in pad_rects:
        dp = max(max(x0 - x, x - x1, 0.0), max(z0 - z, z - z1, 0.0))
        if dp < min_pad_d:
            min_pad_d = dp
    w_flat = 1.0 - _smoothstep(18.0, 175.0, min_pad_d)
    h = h * (1.0 - w_flat) + (-6.0) * w_flat

    # Carve east coolant trench & hidden canyon pool cleanly beneath their glowing slime slabs
    if 320.0 <= x <= 448.0 and -64.0 <= z <= 384.0:
        h = -40.0
    if 1640.0 <= x <= 1920.0 and 80.0 <= z <= 272.0:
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
    """Vast surrounding 3D Phobos crater mountain ring for the sky_mesh pass."""
    dx = x - HULL_CX
    dz = z - HULL_CZ
    r = math.hypot(dx, dz)
    ang = math.atan2(dz, dx)

    t_inner = _smoothstep(1900.0, 3400.0, r)
    rim1 = math.exp(-((r - 5200.0) / 1900.0) ** 2)
    rim2 = math.exp(-((r - 10400.0) / 2900.0) ** 2)

    ridges_lg = ridged_fbm2(x / 3800.0 + 1.4, z / 3800.0 - 2.2, octaves=4, seed=2001)
    ridges_sm = ridged_fbm2(x / 1600.0 - 3.7, z / 1600.0 + 1.9, octaves=3, seed=1993)

    # Tall dark mountain massif behind the outpost & curving canyon (north / NE / E)
    north_boost = 0.65 + 0.58 * _smoothstep(-0.35, 0.85, math.sin(ang - 0.25))

    base = 440.0 + 200.0 * t_inner
    peaks = (1450.0 * rim1 + 2350.0 * rim2) * (0.45 + 0.75 * ridges_lg) * north_boost
    crags = 440.0 * t_inner * ridges_sm

    outer_drop = 1.0 - 0.55 * _smoothstep(11500.0, 16200.0, r)
    return (base + peaks + crags) * outer_drop - 180.0 * _smoothstep(12500.0, 16200.0, r)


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

    # Inset interior cutout polygons by ~36 units (well inside the 32-unit walls &
    # y=-32..0 concrete floor slabs) so exterior terrain overlaps cleanly into the
    # walls with ZERO holes at any chamfered corner!
    cutout_polys = [
        # Structure 1 main octagonal hall
        [(-132, -152), (132, -152), (248, -36), (248, 224), (132, 344), (-132, 344), (-248, 224), (-248, -36)],
        # Structure 1 north reactor annex
        [(-120, 420), (120, 420), (176, 512), (96, 584), (-96, 584), (-176, 512)],
        # Structure 2 front wing (Refinery Hall)
        [(920, 680), (1304, 680), (1304, 896), (1188, 984), (1004, 984), (920, 896)],
        # Structure 2 rear wing (Canyon Turbine Bay)
        [(1360, 356), (1660, 326), (1752, 436), (1752, 656), (1648, 744), (1360, 744)],
    ]

    def bunker_cutout(cx: float, cz: float) -> bool:
        for poly in cutout_polys:
            if _point_in_poly_xz(cx, cz, poly):
                return True
        if 348.0 < cx < 420.0 and -36.0 < cz < 356.0:
            return True
        if 1668.0 < cx < 1892.0 and 108.0 < cz < 244.0:
            return True
        return False

    _, n_play = export_heightfield_obj(
        models_dir / "crater_playable.obj",
        playable_height,
        x_min=HULL_X0,
        x_max=HULL_X1,
        z_min=HULL_Z0,
        z_max=HULL_Z1,
        nx=72,
        nz=72,
        flat_tex="stone/rock6_1",
        slope_tex="stone/rock2_1",
        cliff_tex="stone/rock1_1",
        uv_scale=224.0,
        cutout_fn=bunker_cutout,
    )

    def horizon_cutout(cx: float, cz: float) -> bool:
        # Stay strictly outside the playable [-1536, 2304] x [-1536, 2304] sky hull
        if (HULL_X0 + 64.0) < cx < (HULL_X1 - 64.0) and (HULL_Z0 + 64.0) < cz < (HULL_Z1 - 64.0):
            return True
        return math.hypot(cx - HULL_CX, cz - HULL_CZ) > 16200.0

    _, n_horiz = export_heightfield_obj(
        models_dir / "crater_horizon.obj",
        horizon_height,
        x_min=HULL_CX - 16400.0,
        x_max=HULL_CX + 16400.0,
        z_min=HULL_CZ - 16400.0,
        z_max=HULL_CZ + 16400.0,
        nx=66,
        nz=66,
        flat_tex="stone/rock6_1",
        slope_tex="stone/rock1_1",
        cliff_tex="stone/rock1_1",
        uv_scale=1152.0,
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


def build_crater_outpost() -> WireProject:
    proj = WireProject()

    # Palette: weathered Phobos brutalist concrete/steel vs dark basalt canyon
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
    SKY = "sky/sky1"                   # opens to sky4_dark + 3D crater_horizon!
    BLUE_PANEL = "light/blue1_2"       # vivid cobalt computer glow
    RED_PANEL = "light/red1_3"         # crimson reactor glow
    AMBER_LAMP = "light/lamp4_1"       # warm beacon strip

    # =========================================================================
    # 1. SEALED OUTDOOR SKY HULL (Coarse 6-brush BSP enclosure)
    # =========================================================================
    T = 64
    YBOT, YTOP = -128, 1408
    proj.add_box((HULL_X0 - T, YBOT - T, HULL_Z0 - T), (HULL_X1 + T, YBOT,     HULL_Z1 + T), tex=ROCK_GRAVEL)
    proj.add_box((HULL_X0 - T, YTOP,     HULL_Z0 - T), (HULL_X1 + T, YTOP + T, HULL_Z1 + T), tex=SKY)
    proj.add_box((HULL_X0 - T, YBOT, HULL_Z0 - T), (HULL_X0,     YTOP, HULL_Z1 + T), tex=SKY)
    proj.add_box((HULL_X1,     YBOT, HULL_Z0 - T), (HULL_X1 + T, YTOP, HULL_Z1 + T), tex=SKY)
    proj.add_box((HULL_X0, YBOT, HULL_Z0 - T), (HULL_X1, YTOP, HULL_Z0),     tex=SKY)
    proj.add_box((HULL_X0, YBOT, HULL_Z1),     (HULL_X1, YTOP, HULL_Z1 + T), tex=SKY)

    # =========================================================================
    # 2. STRUCTURE 1 — ENTRY OUTPOST (Octagonal Bunker, Y in [0, 192])
    #    Directly visible below your 30m SW hiding spot!
    # =========================================================================
    bunker_pts = [
        (-160, -192),  # 0: South entrance wall
        ( 160, -192),  # 1: SE 45-deg panoramic window
        ( 288,  -64),  # 2: East wall overlooking green coolant trench
        ( 288,  256),  # 3: NE chamfer
        ( 160,  384),  # 4: North wall -> doorway & window into Reactor Annex
        (-160,  384),  # 5: NW chamfer
        (-288,  256),  # 6: West windows facing dark SW ridge
        (-288,  -64),  # 7: SW 45-deg panoramic window facing hiding spot!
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

    # Interior floor runner, pillars & cobalt console bank
    add_polygon_slab(proj, [(-72, -176), (72, -176), (96, 368), (-96, 368)], 0, 6, tex=TRIM, top_tex=FLOOR_TECH)
    for px, pz in ((-128, 0), (128, 0), (-128, 208), (128, 208)):
        proj.add_curved_pillar(px, pz, radius=20, y_min=16, y_max=192, tex="metal/metal11_1", shadow_core=True)
        proj.add_box((px - 26, 0, pz - 26), (px + 26, 16, pz + 26), tex=TRIM)
    add_angled_wall(proj, (-256, 240), (-168, 328), 0, 56, thick=24, tex=TRIM, top_tex=SLAT_MT, outward_side=1.0)
    add_angled_wall(proj, (-260, 248), (-176, 332), 60, 116, thick=8, tex=BLUE_PANEL, outward_side=1.0)

    # Structure 1 North Reactor Annex (with an EAST-NORTH-EAST exit door leading out
    # onto the curving valley causeway toward Structure 2!)
    annex_pts = [
        (-160, 416),  # 0: South (open into Main Bunker)
        ( 160, 416),  # 1: SE angled wall
        ( 224, 512),  # 2: NE angled wall -> EXIT DOORWAY to the Curving Valley Causeway!
        ( 128, 624),  # 3: North back wall
        (-128, 624),  # 4: NW wall
        (-224, 512),  # 5: SW wall
    ]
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
            # Edge 2: (224,512)->(128,624), len=147.5 -> doorway u=26..122 out to valley causeway!
            2: EdgeSpec(
                tex=ARMOR_MT,
                openings=[WallOpening(26, 122, 0, 128, lintel_tex=TRIM)],
            ),
            3: EdgeSpec(tex=DIRTY_WALL),
            4: EdgeSpec(tex=ARMOR_MT),
            5: EdgeSpec(tex=STEEL_MT),
        },
    )
    proj.add_cylinder(0, 528, radius=56, y_min=0, y_max=16, sides=8, tex=TRIM, top_tex="floor/penta1_1")
    proj.add_box((-24, 16, 560), (24, 160, 592), tex=RED_PANEL)

    # Structure 1 Rooftop: solid armored curved barrel dome + cobalt/amber beacons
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

    # Structure 1 South Entry Forecourt & East Coolant Trench
    proj.add_box((-192, -32, -360), (192, 0, -192), tex=DIRTY_WALL, face_tex={"+y": FLOOR_DARK})
    proj.add_box((-48, 0, -240), (48, 2, -216), tex=AMBER_LAMP)
    for sx in (-168, 168):
        proj.add_box((sx - 16, 0, -344), (sx + 16, 96, -312), tex=TRIM)
        proj.add_box((sx - 12, 72, -348), (sx + 12, 92, -308), tex=AMBER_LAMP)

    proj.add_box((320, -48, -64), (448, -32, 384), tex=DIRTY_WALL)
    proj.add_box((448, -48, -96), (480,   8, 416), tex=DIRTY_WALL, face_tex={"+y": TRIM})
    proj.add_box((320, -48, -96), (448,   8, -64), tex=DIRTY_WALL, face_tex={"+y": TRIM})
    proj.add_box((320, -48, 384), (448,   8, 416), tex=DIRTY_WALL, face_tex={"+y": TRIM})
    # West retaining curb along the chamfered NE section (z=256..416) so slime is sealed on all 4 sides
    proj.add_box((308, -48, 256), (324,   8, 416), tex=DIRTY_WALL, face_tex={"+y": TRIM})
    add_polygon_slab(proj, [(324, -60), (444, -60), (444, 380), (324, 380)], -32, -12, tex=SLIME, top_tex=SLIME, contents=BRUSH_LIQUID)

    # =========================================================================
    # 3. CURVING VALLEY CAUSEWAY (Dimly lit concrete/steel road sweeping around
    #    the north side of the dark basalt promontory into Structure 2!)
    # =========================================================================
    # Two angled concrete deck segments connecting Annex NE exit -> Structure 2 West Entry
    add_polygon_slab(proj, [(160, 560), (260, 480), (640, 700), (540, 820)], -32, 0, tex=DIRTY_WALL, top_tex=FLOOR_DARK)
    add_polygon_slab(proj, [(540, 700), (880, 700), (880, 880), (540, 880)], -32, 0, tex=DIRTY_WALL, top_tex=FLOOR_TECH)
    # Spaced warm industrial beacon pylons marking the curving valley road —
    # visible from 30m up as a glowing trail curving into the dark canyon!
    for bx, bz in ((340, 560), (560, 700), (760, 716)):
        proj.add_box((bx - 12, 0, bz - 12), (bx + 12, 88, bz + 12), tex=TRIM)
        proj.add_box((bx - 10, 66, bz - 14), (bx + 10, 84, bz + 14), tex=AMBER_LAMP)

    # =========================================================================
    # 4. STRUCTURE 2 — LOWER REFINERY & HIDDEN TURBINE WING
    #    Front Wing (Refinery Hall, x in [880, 1344], z in [640, 1024], Y in [0, 224]):
    #      Partially visible from the 30m ridge, glowing with cobalt/amber windows
    #      and a tall beacon tower right beside the bend of the valley!
    #    Rear Wing (Turbine Bay, x in [1344, 1792], z in [288, 768], Y in [0, 192]):
    #      Curves SE BEHIND the dark basalt promontory at (820, 120) — completely
    #      hidden from the hiding spot until you walk around the curve of the valley!
    # =========================================================================
    s2_front_pts = [
        ( 880,  640),  # 0: SW -> 1: SE (south wall facing the dark basalt promontory!)
        (1344,  640),  # 1: SE -> 2: NE-south (east wall -> wide portal into Hidden Rear Wing!)
        (1344,  928),  # 2: NE-south -> 3: NE chamfer
        (1216, 1024),  # 3: NE -> 4: NW (north wall)
        ( 976, 1024),  # 4: NW -> 5: W-north chamfer
        ( 880,  928),  # 5: W-north -> 0: SW (west wall facing the curving causeway!)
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
            # Edge 0 (south wall x=880..1344, z=640, len=464): wide glowing windows visible from ridge!
            0: EdgeSpec(
                tex=GRIME_WALL,
                openings=[
                    WallOpening(48, 176, 40, 164, sill_tex=RUST_WALL, lintel_tex=TRIM),
                    WallOpening(240, 384, 40, 164, sill_tex=RUST_WALL, lintel_tex=TRIM),
                ],
            ),
            # Edge 1 (east wall x=1344, z=640..928, len=288): huge open industrial portal (z=656..768 -> u=16..128)
            # into the Hidden Rear Wing curving SE!
            1: EdgeSpec(
                tex=STEEL_MT,
                openings=[WallOpening(16, 144, 0, 160, lintel_tex=TRIM)],
            ),
            2: EdgeSpec(tex=ARMOR_MT),
            3: EdgeSpec(tex=BRICK_MT),
            4: EdgeSpec(tex=STEEL_MT),
            # Edge 5 (west wall x=880, z=928..640, len=288): doorway from causeway at z=848..736 -> u=80..192!
            5: EdgeSpec(
                tex=RUST_WALL,
                openings=[
                    WallOpening(80, 192, 0, 136, lintel_tex=TRIM),
                    WallOpening(216, 268, 40, 164, sill_tex=RUST_WALL, lintel_tex=TRIM),
                ],
            ),
        },
    )

    # Structure 2 Front Wing interior details & tall illuminated industrial superstructure tower!
    add_polygon_slab(proj, [(912, 736), (1328, 736), (1328, 864), (912, 864)], 0, 8, tex=TRIM, top_tex=FLOOR_TECH)
    for px, pz in ((1040, 720), (1040, 912), (1200, 720), (1200, 912)):
        proj.add_curved_pillar(px, pz, radius=22, y_min=16, y_max=224, tex="metal/metal11_1", shadow_core=True)
        proj.add_box((px - 28, 0, pz - 28), (px + 28, 16, pz + 28), tex=TRIM)
    # Tall brutalist control/comms tower rising above Structure 2's roof (Y in [256, 360]) —
    # dramatically silhouettes right against the dark curving valley wall from 30m up!
    proj.add_box((1024, 256, 744), (1216, 344, 920), tex=ARMOR_MT, face_tex={"+y": TRIM})
    proj.add_box((1056, 344, 776), (1184, 368, 888), tex=TRIM, face_tex={"+y": CEIL_DARK})
    # Glowing cobalt & crimson beacon bands wrapping the tower crown
    proj.add_box((1020, 296, 768), (1220, 324, 896), tex=BLUE_PANEL)
    proj.add_box((1072, 356, 792), (1168, 376, 872), tex=RED_PANEL)

    # Structure 2 Hidden Rear Wing ("Canyon Turbine Bay", x in [1376, 1792], z in [288, 768], Y in [0, 192])
    # Curves SE BEHIND the dark basalt promontory at (820, 120) — invisible from spawn!
    s2_rear_pts = [
        (1376, 320),  # 0: S-west -> 1: S-east (south panoramic windows overlooking hidden canyon pool!)
        (1696, 288),  # 1: S-east -> 2: East wall (doorway out to hidden canyon sluice deck!)
        (1792, 416),  # 2: East -> 3: NE
        (1792, 688),  # 3: NE -> 4: North chamfer
        (1680, 784),  # 4: North -> 5: NW (meets Front Wing east wall at x=1376)
        (1376, 784),  # 5: West wall -> open portal connecting from Front Wing!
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
            # Edge 0 (south angled wall (1376,320)->(1696,288), len=321.6): wide glassless canyon windows!
            0: EdgeSpec(
                tex=RUST_WALL,
                openings=[
                    WallOpening(32, 136, 36, 148, sill_tex=DIRTY_WALL, lintel_tex=TRIM),
                    WallOpening(176, 288, 36, 148, sill_tex=DIRTY_WALL, lintel_tex=TRIM),
                ],
            ),
            # Edge 1 (SE wall (1696,288)->(1792,416), len=160): doorway out to hidden canyon!
            1: EdgeSpec(tex=TRIM, openings=[WallOpening(32, 128, 0, 128, lintel_tex=TRIM)]),
            2: EdgeSpec(tex=ARMOR_MT),
            3: EdgeSpec(tex=BRICK_MT),
            4: EdgeSpec(tex=STEEL_MT),
            # Edge 5 (west wall x=1376, z=784..320, len=464): open for z=768..640 (u=16..144) into Front Wing!
            5: EdgeSpec(
                tex=DIRTY_WALL,
                openings=[WallOpening(16, 144, 0, 160)],
            ),
        },
    )
    # Curved ceiling vault ribs & glowing green-lit sluice basin in the hidden canyon behind the curve!
    proj.add_arch_soffit((1584, 152, 544), span=288, rise=38, depth=352, axis="z", tex=CEIL_DARK, cap_ends=True, cap_tex=TRIM)
    proj.add_cylinder(1584, 544, radius=64, y_min=0, y_max=18, sides=8, tex=TRIM, top_tex="floor/penta1_1")
    # Glowing radioactive green coolant pool tucked in the hidden canyon cul-de-sac behind the bend!
    proj.add_box((1640, -48, 80), (1920, -32, 272), tex=DIRTY_WALL)
    add_polygon_slab(proj, [(1644, 84), (1916, 84), (1916, 268), (1644, 268)], -32, -12, tex=SLIME, top_tex=SLIME, contents=BRUSH_LIQUID)

    # =========================================================================
    # 5. STATIC TERRAIN, 3D DISTANT HORIZON & SLOTTED STEEL FENCES
    # =========================================================================
    proj.add_static_mesh(
        "models/static/crater_playable.obj",
        origin=(0, 0, 0),
        collision="tri_prism",
        cast_shadows=False,
        receive_sky_light=True,
    )
    # Emissive 3D flowing molten lava brooks nested inside the carved basalt gullies!
    proj.add_static_mesh(
        "models/static/crater_lava.obj",
        origin=(0, 0, 0),
        collision="none",
        cast_shadows=False,
        emissive=True,
    )
    proj.add_sky_mesh(
        "models/static/crater_horizon.obj",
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
    for fx in (580, 660, 740, 820):
        proj.add_static_mesh(
            "models/static/fence1.obj",
            origin=(fx, 0, 704),
            angles=(0, 0, 0),
            scale=(80, 52, 48),
            collision="bbox",
            cast_shadows=True,
            receive_sky_light=True,
        )

    # =========================================================================
    # 6. DOORS
    # =========================================================================
    # Structure 1 South main entrance
    proj.add_door(origin=(0, 64, -208), size=(96, 128, 16), move_dir=(0, 1, 0), speed=130.0, wait=4.5, trigger="auto", key="none", style="metal")
    # Structure 1 -> North Reactor Annex
    proj.add_door(origin=(-48, 64, 400), size=(96, 128, 16), move_dir=(0, 1, 0), speed=130.0, wait=4.5, trigger="auto", key="none", style="metal")
    # Structure 2 West Refinery entrance from the curving causeway
    proj.add_door(origin=(864, 68, 792), size=(16, 136, 112), move_dir=(0, 1, 0), speed=130.0, wait=4.5, trigger="auto", key="none", style="metal")

    # =========================================================================
    # 7. SPAWN (30m UP IN DARK ROCKY HIDING SPOT!) & HIGH-CONTRAST NIGHT LIGHTING
    # =========================================================================
    # Slightly yawed right to frame BOTH Structure 1 below AND the curving valley + Structure 2 vanishing around the bend!
    proj.add_player_start((-640, 524, -960), direction=(0.56, -0.32, 0.76))

    proj.add_sector(
        (0, 128, 0),
        name="sector_crater",
        ambient=(0.028, 0.036, 0.052),
        sky="sky4_dark",
        gloom=0.18,
        gloom_dist=3400.0,
        sky_light_dir=(-0.48, -0.52, -0.70),
        sky_light_color=(0.15, 0.20, 0.30),
        horizon_color=(0.022, 0.030, 0.048),
        horizon_dist=15000.0,
    )

    # --- Structure 1 Exterior & Rooftop Lighting ---
    proj.add_light((-168, 108, -328), value=210, color=(1.0, 0.72, 0.36), style="pulse_soft")
    proj.add_light(( 168, 108, -328), value=210, color=(1.0, 0.72, 0.36), style="pulse_soft")
    proj.add_light((   0, 136, -248), value=230, color=(1.0, 0.80, 0.50))
    proj.add_light((-152, 272,   96), value=210, color=(0.35, 0.62, 1.0))
    proj.add_light(( 152, 272,   96), value=210, color=(0.35, 0.62, 1.0))
    proj.add_light((   0, 310, -136), value=185, color=(1.0, 0.78, 0.48))
    proj.add_light((   0, 268,  528), value=200, color=(1.0, 0.26, 0.20), style="pulse_soft")
    # Glowing green east coolant trench
    proj.add_light((384, 36,  40), value=220, color=(0.24, 1.0, 0.30))
    proj.add_light((384, 36, 200), value=240, color=(0.22, 1.0, 0.28))
    proj.add_light((384, 36, 340), value=200, color=(0.26, 1.0, 0.32))

    # --- Structure 1 Interior ---
    proj.add_light((   0, 144,  -64), value=240, color=(1.0, 0.84, 0.58))
    proj.add_light((-196, 108,  252), value=210, color=(0.22, 0.54, 1.0))
    proj.add_light(( 168, 128,   96), value=190, color=(0.88, 0.92, 1.0))
    proj.add_light((-168, 128,   48), value=185, color=(1.0, 0.82, 0.56), style="neon_broken")
    proj.add_light((   0, 112,  520), value=230, color=(1.0, 0.24, 0.18), style="pulse_soft")

    # --- Curving Valley Causeway Guide Beacons (lures the eye around the rocky bend!) ---
    proj.add_light((340, 112, 560), value=210, color=(1.0, 0.74, 0.38))
    proj.add_light((560, 112, 700), value=220, color=(1.0, 0.74, 0.38), style="pulse_soft")
    proj.add_light((760, 112, 736), value=225, color=(1.0, 0.74, 0.38))

    # --- Structure 2 (Refinery Hall + Tall Tower + Hidden Turbine Bay behind the bend!) ---
    # Exterior rooftop & tower glow (clearly visible rising around the valley bend!)
    proj.add_light((1120, 396, 832), value=320, color=(0.28, 0.58, 1.0))
    proj.add_light((1120, 412, 832), value=240, color=(1.0, 0.26, 0.18), style="pulse_soft")
    proj.add_light((1040, 136, 592), value=240, color=(1.0, 0.80, 0.48))
    # Structure 2 Front Wing interior (spilling warm amber/cobalt out of wide south windows!)
    proj.add_light((1040, 156, 780), value=270, color=(1.0, 0.82, 0.52))
    proj.add_light((1240, 156, 880), value=240, color=(0.24, 0.56, 1.0))
    proj.add_light((1140, 156, 688), value=220, color=(1.0, 0.78, 0.46), style="neon_broken")
    # Structure 2 Hidden Rear Wing & Deep Canyon Coolant Pool (revealed once you round the bend!)
    proj.add_light((1560, 144, 544), value=260, color=(1.0, 0.26, 0.20), style="pulse_soft")
    proj.add_light((1680, 128, 420), value=220, color=(1.0, 0.80, 0.50))
    proj.add_light((1780,  48, 180), value=280, color=(0.22, 1.0, 0.30))  # Hidden canyon green pool!

    # Subtle cold rim light in the rocky hiding spot
    proj.add_light((-640, 560, -940), value=115, color=(0.25, 0.34, 0.50))

    # --- Fiery Molten Magma Underglow along the 3 Lava Brooks! ---
    # Brook 1 (Western Ridge Cascade — warm volcanic glow climbing up the dark left cliff!)
    for lx, lz in ((-840, -180), (-600, -95), (-430, 120), (-420, 380), (-260, 680)):
        ly = playable_height(lx, lz) + 38.0
        proj.add_light((lx, ly, lz), value=175, color=(1.0, 0.32, 0.06), style="fire1")
    # Brook 2 (Valley Bend Stream — lights the dark underside of the basalt promontory!)
    for lx, lz in ((520, 580), (720, 630), (960, 575), (1220, 520), (1380, 240)):
        ly = playable_height(lx, lz) + 38.0
        proj.add_light((lx, ly, lz), value=185, color=(1.0, 0.30, 0.05), style="pulse_soft")
    # Brook 3 (Far NE Canyon Cliff Seep behind Structure 2)
    for lx, lz in ((1460, 1300), (1460, 1040)):
        ly = playable_height(lx, lz) + 40.0
        proj.add_light((lx, ly, lz), value=175, color=(1.0, 0.32, 0.06), style="fire1")

    # --- Pickups & Sparse Atmospheric Encounters ---
    proj.add_item((-592, 484, -912), style="shotgun")
    proj.add_item((-616, 484, -892), style="shells")
    proj.add_item((-192, 28, 128), style="armor")
    proj.add_item(( 192, 28, 160), style="rocket")
    proj.add_item((1120, 32, 832), style="health")
    # Ultimate payoff relic tucked in Structure 2's Hidden Rear Wing behind the curve!
    proj.add_item((1584, 52, 544), style="megahealth")

    # Sparse patrols (solemn, readable silhouettes at distance!)
    proj.add_monster((   0, 64, -276), style="trooper", direction=(-0.5, 0.0, -0.86))
    proj.add_monster(( -96, 64,   48), style="trooper", direction=(-0.5, 0.0, -0.86), ambush=True)
    proj.add_monster(( 384, 96,  160), style="imp", direction=(-0.8, 0.0, -0.6), ambush=True)
    proj.add_monster(( 680, 64,  780), style="trooper", direction=(-0.9, 0.0, -0.3), ambush=True)
    proj.add_monster((1160, 64,  820), style="berserker", direction=(-1.0, 0.0, 0.0), ambush=True)
    proj.add_monster((1584, 96,  480), style="imp", direction=(-0.6, 0.0, 0.8), ambush=True)

    return proj


def main() -> int:
    ap = argparse.ArgumentParser(description="Generate crater_outpost curving valley OBJs and .wire")
    ap.add_argument("--out-wire", default="/tmp/crater_outpost/crater_outpost.wire")
    ap.add_argument("--export-ref-obj", default="", help="Optional path to export BSP reference .obj for Blender")
    args = ap.parse_args()

    art_dir = default_artwork_dir()
    n_play, n_horiz, n_lava = generate_terrain_objs(art_dir)
    print(f"Generated terrain OBJs: crater_playable.obj ({n_play} tris), crater_horizon.obj ({n_horiz} tris), crater_lava.obj ({n_lava} tris)")

    proj = build_crater_outpost()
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
