#!/usr/bin/env python3
"""crater_outpost ("Phobos Crater Overlook" — The 1998 Dream Prototype).

Inspired by WHY.md §B:
  - Spawn ~30m up in the dark hills inside a rocky basalt hiding spot,
    looking down into a cold Phobos crater basin where a dimly lit,
    high-contrast brutalist outpost glows against the surrounding darkness.
  - Zone 1 (sky_mesh): Vast 28,000-unit 3D distant crater mountain ring
    rendered in its own depth pass behind the playable world with full
    3D parallax and atmospheric horizon fade into `sky4_dark`.
  - Zone 2 (playable heightfield -> .obj): Sculpted walkable crater basin
    + 30m SW overlook ridge + winding descent trail down to the outpost
    forecourt, exported as standard Wavefront .obj (openable/sculptable
    in Blender alongside an exported BSP outpost reference shell!).
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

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
    carve_trail_height,
    default_artwork_dir,
    export_heightfield_obj,
    export_wire_brushes_obj,
    fbm2,
    ridged_fbm2,
)


def _smoothstep(edge0: float, edge1: float, x: float) -> float:
    if edge1 == edge0:
        return 0.0 if x < edge0 else 1.0
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


# Winding walkable ridge trail from the SW rocky hiding spot (~y=460)
# smoothly down to the Outpost's illuminated South Forecourt (y=0).
TRAIL_WAYPOINTS = [
    (-640.0, 460.0, -960.0),   # 0: Rocky hiding spot 30m above basin floor
    (-220.0, 380.0, -1080.0),  # 1: Upper dark ridge crest
    ( 360.0, 270.0, -1020.0),  # 2: Sweeping SE overlook shoulder
    ( 640.0, 150.0, -680.0),   # 3: East descent slope
    ( 400.0,  46.0, -450.0),   # 4: Lower crater approach
    (   0.0,   0.0, -340.0),   # 5: Outpost South Entry Forecourt
]


def playable_height(x: float, z: float) -> float:
    """Sculptural Phobos crater basin + 30m SW hiding-spot ridge + walkable trail."""
    # Center the basin around the outpost at (0, 112)
    bx = x
    bz = z - 112.0
    r = math.hypot(bx, bz)
    ang = math.atan2(bz, bx)

    # Irregular volcanic crater rim wall rising around the flat central basin
    rim_warp = 1.0 + 0.14 * math.sin(ang * 2.0 + 0.6) + 0.09 * math.cos(ang * 3.0 - 0.9)
    r_eff = r * rim_warp

    bowl = _smoothstep(430.0, 1160.0, r_eff)
    ridge = ridged_fbm2(x / 820.0 + 3.1, z / 820.0 - 1.7, octaves=4, seed=1998)
    detail = fbm2(x / 320.0 - 2.3, z / 320.0 + 4.5, octaves=3, seed=1993)

    # Base dark crater slopes climbing to ~480..740 around the outer rim
    h = bowl * (440.0 + 280.0 * ridge) + bowl * 48.0 * detail

    # Carve the walkable switchback ridge trail down from the SW hiding spot
    h = carve_trail_height(x, z, h, TRAIL_WAYPOINTS, half_width=92.0, blend_margin=170.0)

    # Flatten a cozy rocky hiding-spot shelf at (-640, -960, y=460)
    d_hide = math.hypot(x + 640.0, z + 960.0)
    w_hide = 1.0 - _smoothstep(76.0, 185.0, d_hide)
    h = h * (1.0 - w_hide) + 460.0 * w_hide

    # Two jagged basalt rock shoulders cradling the hiding spot on left (W) and right (SE),
    # framing the downward sightline onto the dimly lit outpost without blocking it!
    d_rock_l = math.hypot((x + 830.0) / 135.0, (z + 860.0) / 155.0)
    h += 115.0 * (1.0 - _smoothstep(0.25, 1.15, d_rock_l))
    d_rock_r = math.hypot((x + 440.0) / 120.0, (z + 1090.0) / 115.0)
    h += 95.0 * (1.0 - _smoothstep(0.25, 1.15, d_rock_r))

    # Keep the sightline corridor directly between hiding spot (-640,-960) and outpost (0,64)
    # slightly scooped so no stray bump blocks the view down into the lit bunker!
    # Line from (-560, -820) -> (-120, -240)
    ax, az, bx2, bz2 = -520.0, -780.0, -80.0, -260.0
    dx, dz = bx2 - ax, bz2 - az
    t = max(0.0, min(1.0, ((x - ax) * dx + (z - az) * dz) / (dx * dx + dz * dz)))
    d_sight = math.hypot(x - (ax + t * dx), z - (az + t * dz))
    sight_cap = 390.0 * (1.0 - t) + 16.0 * t
    if d_sight < 220.0 and h > sight_cap:
        w_s = 1.0 - _smoothstep(80.0, 220.0, d_sight)
        h = h * (1.0 - w_s) + sight_cap * w_s

    # Analytical outpost basin flattening: crater gravel sits cleanly at y = -6
    # so the concrete forecourt & bunker slabs (top at y = 0) form a crisp 6-unit
    # plinth with zero coplanar z-fighting!
    outpost_dist = max(
        max(-340.0 - x, x - 480.0, 0.0),
        max(-360.0 - z, z - 640.0, 0.0),
    )
    w_flat = 1.0 - _smoothstep(24.0, 220.0, outpost_dist)
    h = h * (1.0 - w_flat) + (-6.0) * w_flat

    # Carve east coolant trench depression cleanly beneath the glowing slime slab
    if 320.0 <= x <= 448.0 and -64.0 <= z <= 384.0:
        h = -40.0

    return h


def horizon_height(x: float, z: float) -> float:
    """Vast 28,000-unit surrounding Phobos crater mountain ring for the 3D sky_mesh pass."""
    r = math.hypot(x, z)
    ang = math.atan2(z, x)

    # Seamless skirt rising just outside the playable rim (r ~ 1400 -> 13500)
    t_inner = _smoothstep(1350.0, 2800.0, r)
    # Dramatic concentric crater rims at r ~ 4200 and r ~ 8800
    rim1 = math.exp(-((r - 4200.0) / 1700.0) ** 2)
    rim2 = math.exp(-((r - 8800.0) / 2600.0) ** 2)

    ridges_lg = ridged_fbm2(x / 3600.0 + 1.4, z / 3600.0 - 2.2, octaves=4, seed=2001)
    ridges_sm = ridged_fbm2(x / 1500.0 - 3.7, z / 1500.0 + 1.9, octaves=3, seed=1993)

    # Taller dramatic mountain massif behind the outpost (north / NW / NE) so the
    # dark Phobos peaks tower majestically behind the glowing bunker!
    north_boost = 0.65 + 0.55 * _smoothstep(-0.4, 0.85, math.sin(ang))

    base = 420.0 + 180.0 * t_inner
    peaks = (1350.0 * rim1 + 2150.0 * rim2) * (0.45 + 0.75 * ridges_lg) * north_boost
    crags = 420.0 * t_inner * ridges_sm

    # Dip outer skirt down toward the dark horizon edge
    outer_drop = 1.0 - 0.55 * _smoothstep(9500.0, 13800.0, r)
    return (base + peaks + crags) * outer_drop - 160.0 * _smoothstep(10500.0, 13800.0, r)


def generate_terrain_objs(artwork_dir: Path) -> Tuple[int, int]:
    """Generate both playable & horizon terrain .obj files into artwork/models/static/."""
    models_dir = artwork_dir / "models" / "static"

    def bunker_cutout(cx: float, cz: float) -> bool:
        # Omit terrain strictly inside the sealed bunker interior, north annex, and east slime trench
        if -296.0 < cx < 296.0 and -168.0 < cz < 424.0:
            return True
        if -160.0 < cx < 160.0 and 416.0 <= cz < 608.0:
            return True
        if 324.0 < cx < 444.0 and -60.0 < cz < 380.0:
            return True
        return False

    _, n_play = export_heightfield_obj(
        models_dir / "crater_playable.obj",
        playable_height,
        x_min=-1536.0,
        x_max=1536.0,
        z_min=-1536.0,
        z_max=1536.0,
        nx=42,
        nz=42,
        flat_tex="stone/rock6_1",
        slope_tex="stone/rock2_1",
        cliff_tex="stone/rock1_1",
        uv_scale=224.0,
        cutout_fn=bunker_cutout,
    )

    _, n_horiz = export_heightfield_obj(
        models_dir / "crater_horizon.obj",
        horizon_height,
        x_min=-14000.0,
        x_max=14000.0,
        z_min=-14000.0,
        z_max=14000.0,
        nx=64,
        nz=64,
        flat_tex="stone/rock6_1",
        slope_tex="stone/rock1_1",
        cliff_tex="stone/rock1_1",
        uv_scale=1024.0,
        radial_ring=(1320.0, 13800.0),
    )

    return n_play, n_horiz


def build_crater_outpost() -> WireProject:
    proj = WireProject()

    # Palette: solemn weathered Phobos industrial bunker vs dark basalt crater rock
    RUST_WALL = "wall/con1_4"          # rust-streaked concrete (3D meshtile)
    GRIME_WALL = "wall/wall5_1"        # moss/grime concrete panels (3D meshtile)
    DIRTY_WALL = "wall/dirty1_1"       # decayed dark concrete
    STEEL_MT = "metal/metal5_1"        # X-braced pressed steel (3D meshtile)
    SLAT_MT = "metal/metal11_8"        # corrugated brushed steel (3D meshtile)
    ARMOR_MT = "metal/metal8_3"        # stamped armor plates (3D meshtile)
    TRIM = "metal/metal11_3"           # dark rusted steel trim
    CEIL_DARK = "metal/metal13_1"      # dark industrial ceiling
    FLOOR_TECH = "floor/floor1"        # gridded techbase floor
    FLOOR_DARK = "stone/mar1_1"        # dark weathered stone
    ROCK_GRAVEL = "stone/rock6_1"      # dark crater floor
    SLIME = "env/slimeb"               # radioactive green coolant
    SKY = "sky/sky1"                   # punches open to sky4_dark + 3D crater_horizon!
    BLUE_PANEL = "light/blue1_2"       # vivid cobalt computer glow
    RED_PANEL = "light/red1_3"         # crimson reactor glow
    AMBER_LAMP = "light/lamp4_1"       # warm doorway/skylight beacon

    # =========================================================================
    # 1. SEALED OUTDOOR SKY HULL (Coarse 6-brush BSP enclosure: zero BSP bloat!)
    # =========================================================================
    HULL_XY = 1536
    HULL_T = 64
    HULL_BOT = -128
    HULL_TOP = 1408
    # Safety bedrock floor strictly beneath terrain
    proj.add_box((-HULL_XY - HULL_T, HULL_BOT - HULL_T, -HULL_XY - HULL_T),
                 ( HULL_XY + HULL_T, HULL_BOT,           HULL_XY + HULL_T), tex=ROCK_GRAVEL)
    # Open sky ceiling
    proj.add_box((-HULL_XY - HULL_T, HULL_TOP,          -HULL_XY - HULL_T),
                 ( HULL_XY + HULL_T, HULL_TOP + HULL_T,  HULL_XY + HULL_T), tex=SKY)
    # 4 outer sky walls
    proj.add_box((-HULL_XY - HULL_T, HULL_BOT, -HULL_XY - HULL_T), (-HULL_XY, HULL_TOP,  HULL_XY + HULL_T), tex=SKY)
    proj.add_box(( HULL_XY,          HULL_BOT, -HULL_XY - HULL_T), ( HULL_XY + HULL_T, HULL_TOP, HULL_XY + HULL_T), tex=SKY)
    proj.add_box((-HULL_XY, HULL_BOT, -HULL_XY - HULL_T), ( HULL_XY, HULL_TOP, -HULL_XY), tex=SKY)
    proj.add_box((-HULL_XY, HULL_BOT,  HULL_XY),          ( HULL_XY, HULL_TOP,  HULL_XY + HULL_T), tex=SKY)

    # =========================================================================
    # 2. MAIN BRUTALIST OUTPOST BUNKER (Octagonal Non-Rectangular Core, Y in [0, 192])
    #    Wide, glassless Doom windows facing South / SW / SE straight toward the
    #    30m rocky hiding spot so the warmly/cobalt-lit interior pops against dark hills!
    # =========================================================================
    bunker_pts = [
        (-160, -192),  # 0: S-west -> 1: S-east (South entrance wall!)
        ( 160, -192),  # 1: S-east -> 2: E-south (SE 45-deg panoramic window!)
        ( 288,  -64),  # 2: E-south -> 3: E-north (East wall overlooking green coolant trench!)
        ( 288,  256),  # 3: E-north -> 4: NE (NE chamfer)
        ( 160,  384),  # 4: NE -> 5: NW (North wall -> doorway to Reactor Alcove!)
        (-160,  384),  # 5: NW -> 6: W-north (NW chamfer)
        (-288,  256),  # 6: W-north -> 7: W-south (West window bay facing the dark SW ridge!)
        (-288,  -64),  # 7: W-south -> 0: S-west (SW 45-deg panoramic window!)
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
            # Edge 0 (south wall (-160,-192)->(160,-192), len=320):
            #   Central doorway u=112..208 (x=-48..48), flanked by two open viewing slits!
            0: EdgeSpec(
                tex=GRIME_WALL,
                openings=[
                    WallOpening(20, 88, 36, 144, sill_tex=RUST_WALL, lintel_tex=TRIM),
                    WallOpening(112, 208, 0, 128, lintel_tex=TRIM),
                    WallOpening(232, 300, 36, 144, sill_tex=RUST_WALL, lintel_tex=TRIM),
                ],
            ),
            # Edge 1 (SE 45-deg chamfer (160,-192)->(288,-64), len=181): wide open window!
            1: EdgeSpec(
                tex=TRIM,
                openings=[WallOpening(28, 152, 36, 148, sill_tex=RUST_WALL, lintel_tex=TRIM)],
            ),
            # Edge 2 (east wall (288,-64)->(288,256), len=320): wide window onto green coolant trench!
            2: EdgeSpec(
                tex=GRIME_WALL,
                openings=[
                    WallOpening(40, 144, 36, 144, sill_tex=RUST_WALL, lintel_tex=TRIM),
                    WallOpening(176, 280, 36, 144, sill_tex=RUST_WALL, lintel_tex=TRIM),
                ],
            ),
            3: EdgeSpec(tex=STEEL_MT),
            # Edge 4 (north wall (160,384)->(-160,384), len=320): doorway + wide window to Reactor Bay!
            4: EdgeSpec(
                tex=ARMOR_MT,
                openings=[
                    WallOpening(32, 128, 36, 136, sill_tex=DIRTY_WALL, lintel_tex=TRIM),
                    WallOpening(160, 256, 0, 128, lintel_tex=TRIM),
                ],
            ),
            5: EdgeSpec(tex=STEEL_MT),
            # Edge 6 (west wall (-288,256)->(-288,-64), len=320): wide open windows toward dark SW ridge!
            6: EdgeSpec(
                tex=GRIME_WALL,
                openings=[
                    WallOpening(40, 144, 36, 144, sill_tex=RUST_WALL, lintel_tex=TRIM),
                    WallOpening(176, 280, 36, 144, sill_tex=RUST_WALL, lintel_tex=TRIM),
                ],
            ),
            # Edge 7 (SW 45-deg chamfer (-288,-64)->(-160,-192), len=181): wide open window facing hiding spot!
            7: EdgeSpec(
                tex=TRIM,
                openings=[WallOpening(28, 152, 36, 148, sill_tex=RUST_WALL, lintel_tex=TRIM)],
            ),
        },
    )

    # Interior floor runner & structural columns + cobalt computer terminal bay
    add_polygon_slab(proj, [(-72, -176), (72, -176), (96, 368), (-96, 368)], 0, 6, tex=TRIM, top_tex=FLOOR_TECH)
    for px, pz in ((-128, 0), (128, 0), (-128, 208), (128, 208)):
        proj.add_curved_pillar(px, pz, radius=20, y_min=16, y_max=192, tex="metal/metal11_1", shadow_core=True)
        proj.add_box((px - 26, 0, pz - 26), (px + 26, 16, pz + 26), tex=TRIM)

    # Glowing cobalt computer console bank inside the NW chamfer (clearly visible through SW windows!)
    add_angled_wall(proj, (-256, 240), (-168, 328), 0, 56, thick=24, tex=TRIM, top_tex=SLAT_MT, outward_side=1.0)
    add_angled_wall(proj, (-260, 248), (-176, 332), 60, 116, thick=8, tex=BLUE_PANEL, outward_side=1.0)

    # =========================================================================
    # 3. NORTH REACTOR ANNEX (Glowing Crimson Core, Y in [0, 176], Z in [416, 624])
    # =========================================================================
    annex_pts = [
        (-160, 416),
        ( 160, 416),
        ( 224, 512),
        ( 128, 624),
        (-128, 624),
        (-224, 512),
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
            # Edge 0 (south wall meets Main Bunker's north wall at z=416): open!
            0: EdgeSpec(open=True),
            1: EdgeSpec(tex=STEEL_MT),
            2: EdgeSpec(tex=ARMOR_MT),
            3: EdgeSpec(tex=DIRTY_WALL),
            4: EdgeSpec(tex=ARMOR_MT),
            5: EdgeSpec(tex=STEEL_MT),
        },
    )
    # Glowing crimson reactor column in center of North Annex
    proj.add_cylinder(0, 528, radius=56, y_min=0, y_max=16, sides=8, tex=TRIM, top_tex="floor/penta1_1")
    proj.add_box((-24, 16, 560), (24, 160, 592), tex=RED_PANEL)

    # =========================================================================
    # 4. ROOFTOP LANDMARKS (Sculpted silhouette seen from 30m up in the dark hills!)
    # =========================================================================
    # Low weathered parapet wall around the main octagonal roof (y in [224, 244])
    proj.add_box((-192, 224, -224), (192, 244, -196), tex=TRIM)
    proj.add_box((-192, 224,  388), (192, 244,  416), tex=TRIM)
    proj.add_box((-320, 224,  -64), (-292, 244, 256), tex=TRIM)
    proj.add_box(( 292, 224,  -64), ( 320, 244, 256), tex=TRIM)

    # Solid armored rooftop turbine/Quonset barrel dome (convex exterior csurf + closed semicircular end caps!)
    proj.add_box((-108, 224, -96), (-84, 256, 288), tex=TRIM)
    proj.add_box((  84, 224, -96), (108, 256, 288), tex=TRIM)
    # Solid lower core housing beneath the curved barrel shell
    proj.add_box((-84, 224, -96), (84, 256, 288), tex=TRIM)
    # Glowing amber exhaust louvers recessed into the front (south) turbine bulkhead
    proj.add_box((-56, 234, -98), (56, 248, -94), tex=AMBER_LAMP)
    # Exterior convex curved metal barrel roof (flip=True -> outward/upward normal!)
    proj.add_arch_soffit((0, 256, 96), span=168, rise=42, depth=384, axis="z", tex=STEEL_MT, cap_ends=False, flip=True)
    # Closed semicircular cpoly end caps sealing front (z=-96) and back (z=+288) of the barrel dome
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

    # Glowing rooftop beacon strips & exhaust vents — makes the dimly lit rooftop
    # stand out sharply against the surrounding darkness from 30m above!
    proj.add_box((-168, 224,  48), (-136, 240, 144), tex=TRIM, face_tex={"+y": BLUE_PANEL})
    proj.add_box(( 136, 224,  48), ( 168, 240, 144), tex=TRIM, face_tex={"+y": BLUE_PANEL})
    proj.add_box(( -48, 224, -168), ( 48, 236, -144), tex=TRIM, face_tex={"+y": AMBER_LAMP})
    # Crimson rooftop vent over North Reactor Annex
    proj.add_box((-56, 208, 488), (56, 228, 568), tex=TRIM, face_tex={"+y": RED_PANEL})

    # =========================================================================
    # 5. SOUTH ENTRY FORECOURT DECK & EAST RADIOACTIVE COOLANT TRENCH
    # =========================================================================
    # Weathered concrete entry pad right outside the South Doorway (y in [-16, 0])
    proj.add_box((-192, -32, -360), (192, 0, -192), tex=DIRTY_WALL, face_tex={"+y": FLOOR_DARK})
    # Glowing amber entry threshold strip & twin steel light pylons flanking the forecourt
    proj.add_box((-48, 0, -240), (48, 2, -216), tex=AMBER_LAMP)
    for sx in (-168, 168):
        proj.add_box((sx - 16, 0, -344), (sx + 16, 96, -312), tex=TRIM)
        proj.add_box((sx - 12, 72, -348), (sx + 12, 92, -308), tex=AMBER_LAMP)

    # Open-air recessed concrete trench along the east bunker wall filled with glowing green slime!
    proj.add_box((320, -48, -64), (448, -32, 384), tex=DIRTY_WALL)  # trench bottom
    proj.add_box((448, -48, -96), (480,   8, 416), tex=DIRTY_WALL, face_tex={"+y": TRIM})  # east lip
    proj.add_box((320, -48, -96), (448,   8, -64), tex=DIRTY_WALL, face_tex={"+y": TRIM})  # south lip
    proj.add_box((320, -48, 384), (448,   8, 416), tex=DIRTY_WALL, face_tex={"+y": TRIM})  # north lip
    add_polygon_slab(
        proj,
        [(324, -60), (444, -60), (444, 380), (324, 380)],
        -32,
        -12,
        tex=SLIME,
        top_tex=SLIME,
        contents=BRUSH_LIQUID,
    )

    # =========================================================================
    # 6. STATIC TERRAIN, 3D DISTANT HORIZON & PERIMETER FENCES
    # =========================================================================
    # Playable crater basin + 30m SW hiding-spot ridge + walkable winding trail
    proj.add_static_mesh(
        "models/static/crater_playable.obj",
        origin=(0, 0, 0),
        collision="tri_prism",
        cast_shadows=False,
        receive_sky_light=True,
    )
    # Vast 28,000-unit 3D distant crater mountain ring (rendered in sky_mesh pass!)
    proj.add_sky_mesh(
        "models/static/crater_horizon.obj",
        origin=(0, 0, 0),
    )

    # Connected slotted steel fence1 perimeter barriers flanking the South Forecourt & Coolant Trench
    for fz in (-288, -224):
        proj.add_static_mesh(
            "models/static/fence1.obj",
            origin=(-188, 0, fz),
            angles=(0, 90, 0),
            scale=(64, 52, 48),
            collision="bbox",
            cast_shadows=True,
            receive_sky_light=True,
        )
        proj.add_static_mesh(
            "models/static/fence1.obj",
            origin=(188, 0, fz),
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

    # =========================================================================
    # 7. DOORS
    # =========================================================================
    # South main bulkhead entrance
    proj.add_door(
        origin=(0, 64, -208),
        size=(96, 128, 16),
        move_dir=(0, 1, 0),
        speed=130.0,
        wait=4.5,
        trigger="auto",
        key="none",
        style="metal",
    )
    # Inner door from Main Hall to Crimson Reactor Annex
    proj.add_door(
        origin=(-48, 64, 400),
        size=(96, 128, 16),
        move_dir=(0, 1, 0),
        speed=130.0,
        wait=4.5,
        trigger="auto",
        key="none",
        style="metal",
    )

    # =========================================================================
    # 8. SPAWN (IN THE 30m DARK ROCKY HIDING SPOT!) & HIGH-CONTRAST NIGHT LIGHTING
    # =========================================================================
    # Spawn at (-640, 460+60, -960) looking straight down-NE toward the dimly lit outpost!
    proj.add_player_start((-640, 524, -960), direction=(0.48, -0.35, 0.80))

    # Dark Phobos night sky (sky4_dark), deep cold ambient, faint moonlight rim on hills,
    # and smooth atmospheric horizon fade on the 3D distant mountains!
    proj.add_sector(
        (0, 128, 0),
        name="sector_crater",
        ambient=(0.03, 0.038, 0.055),
        sky="sky4_dark",
        gloom=0.22,
        gloom_dist=2600.0,
        sky_light_dir=(-0.48, -0.52, -0.70),
        sky_light_color=(0.15, 0.20, 0.30),
        horizon_color=(0.025, 0.032, 0.050),
        horizon_dist=12500.0,
    )

    # --- High-Contrast Outpost Exterior Lighting (makes the bunker POP against dark hills!) ---
    # Warm amber entry forecourt beacons (illuminating the pad, fences & nearby crater rock!)
    proj.add_light((-168, 108, -328), value=210, color=(1.0, 0.72, 0.36), style="pulse_soft")
    proj.add_light(( 168, 108, -328), value=210, color=(1.0, 0.72, 0.36), style="pulse_soft")
    proj.add_light((   0, 136, -248), value=230, color=(1.0, 0.80, 0.50))
    # Dim cool rooftop wash so the bunker's brutalist concrete silhouette & vault stand out cleanly
    proj.add_light((-152, 272,  96), value=210, color=(0.35, 0.62, 1.0))
    proj.add_light(( 152, 272,  96), value=210, color=(0.35, 0.62, 1.0))
    proj.add_light((   0, 296, -156), value=180, color=(1.0, 0.78, 0.48))
    proj.add_light((   0, 268, 528), value=200, color=(1.0, 0.26, 0.20), style="pulse_soft")
    # Glowing green radioactive coolant trench lighting up the east wall & dark east crater cliff!
    proj.add_light((384, 36,  40), value=220, color=(0.24, 1.0, 0.30))
    proj.add_light((384, 36, 200), value=240, color=(0.22, 1.0, 0.28))
    proj.add_light((384, 36, 340), value=200, color=(0.26, 1.0, 0.32))

    # --- Brightly Contrasted Outpost Interior Lighting (spilling OUT through wide glassless windows!) ---
    proj.add_light((   0, 144,  -64), value=240, color=(1.0, 0.84, 0.58))
    proj.add_light((-196, 108,  252), value=210, color=(0.22, 0.54, 1.0))   # Vivid cobalt console glow
    proj.add_light(( 168, 128,   96), value=190, color=(0.88, 0.92, 1.0))
    proj.add_light((-168, 128,   48), value=185, color=(1.0, 0.82, 0.56), style="neon_broken")
    proj.add_light((   0, 112,  520), value=230, color=(1.0, 0.24, 0.18), style="pulse_soft")  # Crimson core

    # Subtle cold rim light near the rocky hiding spot so the dark basalt boulders beside you
    # read softly in silhouette without breaking the night-stealth atmosphere!
    proj.add_light((-640, 560, -940), value=115, color=(0.25, 0.34, 0.50))

    # --- Pickups & Sparse Atmospheric Encounters ---
    # Shotgun resting beside you in the rocky hiding spot up on the ridge!
    proj.add_item((-592, 484, -912), style="shotgun")
    proj.add_item((-616, 484, -892), style="shells")
    # Glowing Megahealth inside the Crimson Reactor Annex
    proj.add_item((0, 48, 528), style="megahealth")
    # Armor & rockets inside the Main Operations Hall
    proj.add_item((-192, 28, 128), style="armor")
    proj.add_item(( 192, 28, 160), style="rocket")

    # 1) Lone patrol silhouetted in the warm amber forecourt pool below — visible from the hiding spot!
    proj.add_monster((0, 64, -276), style="trooper", direction=(-0.5, 0.0, -0.86))
    # 2) Interior guard visible through the glowing open windows
    proj.add_monster((-96, 64, 48), style="trooper", direction=(-0.5, 0.0, -0.86), ambush=True)
    # 3) Hovering Imp lurking above the glowing green coolant trench!
    proj.add_monster((384, 96, 160), style="imp", direction=(-0.8, 0.0, -0.6), ambush=True)

    return proj


def main() -> int:
    ap = argparse.ArgumentParser(description="Generate crater_outpost terrain OBJs and .wire")
    ap.add_argument("--out-wire", default="/tmp/crater_outpost/crater_outpost.wire")
    ap.add_argument("--export-ref-obj", default="", help="Optional path to export BSP outpost reference .obj for Blender")
    args = ap.parse_args()

    art_dir = default_artwork_dir()
    n_play, n_horiz = generate_terrain_objs(art_dir)
    print(f"Generated terrain OBJs: crater_playable.obj ({n_play} tris), crater_horizon.obj ({n_horiz} tris)")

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
        print(f"Exported Blender reference outpost shell -> {ref}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
