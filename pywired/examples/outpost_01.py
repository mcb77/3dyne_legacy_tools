#!/usr/bin/env python3
"""outpost_01 ("Phobos Perimeter") — Atmospheric Doom-spirited Outpost Study.

Built around WHY.md:
  - Non-rectangular 2D polygonal sectors (no symmetrical Quake arenas)
  - Opening angled panoramic windows looking out onto a cold, unreachable
    Phobos crater courtyard and overcast mountain horizon (sky4_bright)
  - Bold color contrast & sector-style darkness + distance gloom (r_gloom)
  - E1M3-style interior window peering into an adjacent monster room before
    the connecting door opens
  - Sunken glowing green nukage channel with crooked zig-zag walkway & curved
    vault ribs, lit by narrow cold skylight slits from the courtyard
  - Stepping outside through a keyed bulkhead into the courtyard seen at start
"""

from __future__ import annotations

import argparse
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
    default_artwork_dir,
)


def build_outpost_01() -> WireProject:
    proj = WireProject()

    # Palette: weathered decay + bold Doom color accents
    RUST_WALL = "wall/con1_4"          # rust-streaked weathered concrete (first-class 3D meshtile!)
    GRIME_WALL = "wall/wall5_1"        # moss/grime concrete panels (first-class 3D meshtile!)
    DIRTY_WALL = "wall/dirty1_1"       # decayed dark mossy concrete
    CONCRETE = "wall/con1_2"           # weathered concrete
    HEX_WALL = "wall/con2_1"           # hexagonal Phobos concrete
    BRICK_MT = "brick/brick53_1"       # 3D mortared brickwork (first-class meshtile!)
    STEEL_MT = "metal/metal5_1"        # X-braced pressed steel (first-class meshtile!)
    SLAT_MT = "metal/metal11_8"        # corrugated brushed steel (first-class meshtile!)
    ARMOR_MT = "metal/metal8_3"        # stamped armor plates (first-class meshtile!)
    TRIM = "metal/metal11_3"           # dark rusted steel trim
    CEIL_DARK = "metal/metal13_1"      # dark industrial ceiling
    FLOOR_TECH = "floor/floor1"        # gridded techbase floor
    FLOOR_DARK = "stone/mar1_1"        # dark weathered stone/marble
    ROCK_DARK = "stone/rock1_1"        # craggy crater rock
    ROCK_LIGHT = "stone/rock2_1"       # weathered stone
    ROCK_GRAVEL = "stone/rock6_1"      # cold dark outdoor ground
    SLIME = "env/slimeb"               # radioactive green nukage (emits green radiosity!)
    SKY = "sky/sky1"                   # punches open to sky4_bright
    BLUE_PANEL = "light/blue1_2"       # vibrant blue computer glow
    BLUE_STRIP = "light/lamp3_3"       # cobalt tech light
    RED_PANEL = "light/red1_3"         # crimson maintenance glow
    AMBER_LAMP = "light/lamp4_1"       # warm overhead strip

    # =========================================================================
    # S1: ENTRY HANGAR — Chamfered 8-sided hall (Y in [0, 192])
    # North & NE/NW chamfered walls have wide windows looking directly into S5
    # Courtyard and the cold sky4_bright mountains!
    # =========================================================================
    s1_pts = [
        (-160, -256),  # 0: SW -> 1: SE (south back wall)
        ( 160, -256),  # 1: SE -> 2: E-south (45-deg chamfer: blue computer bay!)
        ( 288, -128),  # 2: E-south -> 3: E-north (east wall -> doorway to S2)
        ( 288,   96),  # 3: E-north -> 4: NE (NE chamfer window onto courtyard!)
        ( 160,  192),  # 4: NE -> 5: NW (WIDE panoramic north window onto courtyard!)
        (-160,  192),  # 5: NW -> 6: W-north (NW chamfer window onto courtyard!)
        (-288,   96),  # 6: W-north -> 7: W-south (west wall -> doorway to S4)
        (-288, -128),  # 7: W-south -> 0: SW (SW chamfer: rusted steel relief)
    ]
    add_poly_sector(
        proj,
        s1_pts,
        floor_y=0,
        ceil_y=192,
        wall_thick=32,
        slab_thick=32,
        floor_tex=FLOOR_DARK,
        ceil_tex=CEIL_DARK,
        wall_tex=RUST_WALL,
        trim_tex=TRIM,
        edges={
            # Edge 0 (south back wall): pressed steel meshtile
            0: EdgeSpec(tex=STEEL_MT),
            # Edge 1 (SE 45-deg chamfer): dark hex concrete with recessed blue computer panel
            1: EdgeSpec(tex=HEX_WALL),
            # Edge 2 (east wall x=288, z=-128..96, len=224): doorway to S2 at z=-48..48 -> u=80..176
            2: EdgeSpec(
                tex=CONCRETE,
                openings=[WallOpening(80, 176, 0, 128, lintel_tex=TRIM)],
            ),
            # Edge 3 (NE 3:4 chamfer (288,96)->(160,192), len=160): angled viewing window!
            3: EdgeSpec(
                tex=TRIM,
                openings=[WallOpening(24, 136, 36, 144, sill_tex=RUST_WALL, lintel_tex=TRIM)],
            ),
            # Edge 4 (wide north wall (160,192)->(-160,192), len=320): panoramic 2-bay window!
            4: EdgeSpec(
                tex=TRIM,
                openings=[
                    WallOpening(24, 148, 32, 152, sill_tex=RUST_WALL, lintel_tex=TRIM),
                    WallOpening(172, 296, 32, 152, sill_tex=RUST_WALL, lintel_tex=TRIM),
                ],
            ),
            # Edge 5 (NW 3:4 chamfer (-160,192)->(-288,96), len=160): angled viewing window!
            5: EdgeSpec(
                tex=TRIM,
                openings=[WallOpening(24, 136, 36, 144, sill_tex=RUST_WALL, lintel_tex=TRIM)],
            ),
            # Edge 6 (west wall x=-288, z=96..-128, len=224): doorway to S4 at z=48..-48 -> u=48..144
            6: EdgeSpec(
                tex=CONCRETE,
                openings=[WallOpening(48, 144, 0, 128, lintel_tex=TRIM)],
            ),
            # Edge 7 (SW 45-deg chamfer): weathered grime panels
            7: EdgeSpec(tex=GRIME_WALL),
        },
    )

    # S1 architectural details:
    # Subtle stepped central walkway (2 units high? Better: clean 8-unit sunken side borders or raised carpet!)
    # Raised angled dark-blue-accented central runner leading straight toward the front window (E1M1 homage!)
    add_polygon_slab(
        proj,
        [(-56, -240), (56, -240), (80, 168), (-80, 168)],
        0,
        4,
        tex=TRIM,
        top_tex=FLOOR_TECH,
    )
    # Recessed ceiling soffit framing + structurally supported curved barrel vault overhead in S1
    proj.add_box((-288, 156, -256), (288, 192, -160), tex=TRIM)
    # Longitudinal steel haunch beams carrying the barrel vault's springlines from the south soffit to the north window wall
    proj.add_box((-168, 156, -160), (-136, 192, 192), tex=TRIM)
    proj.add_box(( 136, 156, -160), ( 168, 192, 192), tex=TRIM)
    proj.add_arch_soffit(
        (0, 156, 16),
        span=272,
        rise=36,
        depth=352,
        axis="z",
        tex=CEIL_DARK,
        cap_ends=True,
        cap_tex=TRIM,
    )

    # Glowing blue computer console bank mounted along SE 45-deg chamfer wall (p1=(160,-256) -> p2=(288,-128))
    add_angled_wall(
        proj,
        (176, -224),
        (256, -144),
        0,
        56,
        thick=24,
        tex=TRIM,
        top_tex=SLAT_MT,
        outward_side=1.0,
    )
    # Glowing cobalt computer screen strip above the console desk
    add_angled_wall(
        proj,
        (188, -228),
        (260, -156),
        60,
        104,
        thick=8,
        tex=BLUE_PANEL,
        outward_side=1.0,
    )

    # Two slender circular structural columns directly supporting the vault's steel haunch beams!
    for px in (-152, 152):
        proj.add_curved_pillar(px, 112, radius=18, y_min=16, y_max=156, tex="metal/metal11_1", shadow_core=True)
        proj.add_box((px - 24, 0, 88), (px + 24, 16, 136), tex=TRIM)
        proj.add_box((px - 24, 144, 88), (px + 24, 156, 136), tex=TRIM)

    # =========================================================================
    # S2: CROOKED TECH CORRIDOR (East of S1, Y in [0, 144])
    # Connects S1's east doorway (x=320, z=-48..48) diagonally NE to S3's
    # E1M3 interior window & sliding door at z=192!
    # =========================================================================
    s2_pts = [
        (320, -64),   # 0: SW -> 1: SE-mid (angled south wall)
        (480, -96),   # 1: SE-mid -> 2: E-south (45-deg angled wall)
        (640,  48),   # 2: E-south -> 3: NE (east wall)
        (640, 192),   # 3: NE -> 4: N-west (NORTH wall -> window + door into S3!)
        (416, 192),   # 4: N-west -> 5: W-north (angled NW wall along courtyard flank!)
        (320,  80),   # 5: W-north -> 0: SW (west wall -> open portal into S1!)
    ]
    add_poly_sector(
        proj,
        s2_pts,
        floor_y=0,
        ceil_y=144,
        wall_thick=32,
        slab_thick=32,
        floor_tex=FLOOR_TECH,
        ceil_tex=CEIL_DARK,
        wall_tex=CONCRETE,
        trim_tex=TRIM,
        edges={
            0: EdgeSpec(tex=SLAT_MT),
            1: EdgeSpec(tex=GRIME_WALL),
            2: EdgeSpec(tex=STEEL_MT),
            # Edge 3 (north wall (640,192)->(416,192), len=224):
            #   - Doorway at x=608..528 -> u=32..112, y=0..128 (sliding door to S3!)
            #   - E1M3 Interior Window at x=504..432 -> u=136..208, y=36..112 (shoot into S3!)
            3: EdgeSpec(
                tex=TRIM,
                openings=[
                    WallOpening(32, 112, 0, 128, lintel_tex=TRIM),
                    WallOpening(136, 208, 36, 112, sill_tex=ARMOR_MT, lintel_tex=TRIM),
                ],
            ),
            # Edge 4 (NW angled wall (416,192)->(320,64)): dark rusted concrete
            4: EdgeSpec(tex=RUST_WALL),
            # Edge 5 (west portal (320,64)->(320,-64)): open into S1's east doorway!
            5: EdgeSpec(open=True),
        },
    )

    # S2 floor step & blue tech computer alcove
    add_polygon_slab(proj, [(416, 48), (640, 48), (640, 192), (416, 192)], 0, 16, tex=TRIM, top_tex=FLOOR_DARK)
    # Recessed glowing blue tech strip on S2's east wall
    proj.add_box((632, 56, 64), (640, 104, 144), tex=BLUE_PANEL)
    # Overhead rib beam in S2
    proj.add_box((416, 128, 88), (640, 144, 112), tex=TRIM)

    # =========================================================================
    # S3: SHADOWED PUMP CHAMBER (North of S2, East of S5 Courtyard, Y in [16, 176])
    # Has E1M3 interior window facing S2, sliding door from S2, and a wide
    # west window looking across S5 Courtyard!
    # =========================================================================
    s3_pts = [
        (320, 224),   # 0: SW -> 1: SE (south wall -> meets S2's outer wall at z=224!)
        (640, 224),   # 1: SE -> 2: E-north (east wall)
        (640, 448),   # 2: E-north -> 3: NE chamfer
        (512, 576),   # 3: NE -> 4: NW (north back wall)
        (320, 576),   # 4: NW -> 0: SW (west wall x=320 -> window into S5 Courtyard!)
    ]
    add_poly_sector(
        proj,
        s3_pts,
        floor_y=16,
        ceil_y=176,
        wall_thick=32,
        slab_thick=32,
        floor_tex=FLOOR_DARK,
        ceil_tex=CEIL_DARK,
        wall_tex=ARMOR_MT,
        trim_tex=TRIM,
        edges={
            # Edge 0 (south wall z=224, x=320..640, len=320):
            # Solid for x=320..416 (u=0..96); OPEN for x=416..640 (sealed by S2's north wall!)
            0: EdgeSpec(
                tex=DIRTY_WALL,
                openings=[WallOpening(96, 320, 16, 176)],
            ),
            1: EdgeSpec(tex=RUST_WALL),
            2: EdgeSpec(tex=STEEL_MT),
            3: EdgeSpec(tex=ARMOR_MT),
            # Edge 4 (west wall (320,576)->(320,224), len=352):
            # Wide courtyard viewing window at z=480..320 -> u=96..256, y=44..136!
            4: EdgeSpec(
                tex=TRIM,
                openings=[WallOpening(96, 256, 44, 136, sill_tex=RUST_WALL, lintel_tex=TRIM)],
            ),
        },
    )

    # S3 interior details: raised keycard control dais & glowing red maintenance lamp
    add_polygon_slab(proj, [(480, 448), (608, 448), (512, 544), (448, 544)], 16, 32, tex=TRIM, top_tex=FLOOR_TECH)
    proj.add_box((632, 64, 304), (640, 128, 368), tex=RED_PANEL)
    # Seal the 16-unit step inside S2->S3 doorway (floor rises 0->16 at z=192..224)
    proj.add_box((528, 0, 192), (608, 16, 224), tex=TRIM, face_tex={"+y": FLOOR_DARK})

    # =========================================================================
    # S4: SUNKEN NUKAGE VAULT (West of S1 & S5 Courtyard, Y in [-48, 192])
    # Glowing green slimeb channel, crooked zig-zag concrete walkway, curved
    # csurf vault arches, decayed brickwork, narrow cold skylight slits onto
    # S5 Courtyard, and the Yellow-Keyed bulkhead door leading OUTSIDE!
    # =========================================================================
    s4_pts = [
        (-448, -128),  # 0: S-west -> 1: SE (angled south wall)
        (-320,  -96),  # 1: SE -> 2: NE (east wall x=-320: doorway from S1, slits to S5, exit to S5!)
        (-320,  544),  # 2: NE -> 3: N-west (north wall kept <= 544 so S4 stays cleanly behind NW cliff)
        (-480,  544),  # 3: N-west -> 4: NW chamfer
        (-576,  464),  # 4: NW -> 5: SW (west brick wall)
        (-576,  -32),  # 5: SW -> 0: S-west (SW chamfer)
    ]
    add_poly_sector(
        proj,
        s4_pts,
        floor_y=-48,
        ceil_y=192,
        wall_thick=32,
        slab_thick=32,
        floor_tex=DIRTY_WALL,
        ceil_tex=CEIL_DARK,
        wall_tex=BRICK_MT,
        trim_tex=TRIM,
        edges={
            0: EdgeSpec(tex=DIRTY_WALL),
            # Edge 1 (east wall x=-320, z=-96..544, len=640):
            #   - S1 west doorway: z=-48..48 -> u=48..144, y=0..128
            #   - Narrow cold slit 1 onto S5: z=240..272 -> u=336..368, y=36..140
            #   - Narrow cold slit 2 onto S5: z=320..352 -> u=416..448, y=36..140
            #   - Yellow-keyed bulkhead exit to S5: z=416..512 -> u=512..608, y=0..128
            1: EdgeSpec(
                tex=GRIME_WALL,
                openings=[
                    WallOpening(48, 144, 0, 128, sill_tex=DIRTY_WALL, lintel_tex=TRIM),
                    WallOpening(336, 368, 36, 140, sill_tex=RUST_WALL, lintel_tex=TRIM),
                    WallOpening(416, 448, 36, 140, sill_tex=RUST_WALL, lintel_tex=TRIM),
                    WallOpening(512, 608, 0, 128, sill_tex=DIRTY_WALL, lintel_tex=TRIM),
                ],
            ),
            2: EdgeSpec(tex=RUST_WALL),
            3: EdgeSpec(tex=DIRTY_WALL),
            4: EdgeSpec(tex=BRICK_MT),
            5: EdgeSpec(tex=GRIME_WALL),
        },
    )

    # Radioactive glowing green slime volume filling S4's sunken channel (Y in [-48, -20])
    add_polygon_slab(
        proj,
        [(-568, -24), (-328, -88), (-328, 536), (-476, 536), (-568, 458)],
        -48,
        -20,
        tex=SLIME,
        top_tex=SLIME,
        contents=BRUSH_LIQUID,
    )

    # Crooked Doom-style zig-zag concrete walkway spanning S4's nukage channel (Y in [-48, 0])!
    # Landing 1 at S1 doorway (x=-320..-424, z=-64..64)
    add_polygon_slab(proj, [(-424, -64), (-320, -64), (-320, 64), (-424, 64)], -48, 0, tex=DIRTY_WALL, top_tex=FLOOR_DARK)
    # Diagonal zig segment 1 heading NW toward west wall
    add_polygon_slab(proj, [(-424, 48), (-360, 48), (-464, 240), (-528, 240)], -48, 0, tex=DIRTY_WALL, top_tex=FLOOR_TECH)
    # Mid platform near west brick wall
    add_polygon_slab(proj, [(-544, 224), (-448, 224), (-448, 320), (-544, 320)], -48, 0, tex=DIRTY_WALL, top_tex=FLOOR_DARK)
    # Diagonal zag segment 2 heading NE to the Yellow-Keyed exit bulkhead
    add_polygon_slab(proj, [(-504, 304), (-440, 304), (-360, 432), (-424, 432)], -48, 0, tex=DIRTY_WALL, top_tex=FLOOR_TECH)
    # Landing 2 at Yellow-Keyed exit bulkhead (z=400..528)
    add_polygon_slab(proj, [(-432, 400), (-320, 400), (-320, 528), (-432, 528)], -48, 0, tex=DIRTY_WALL, top_tex=FLOOR_DARK)

    # Three curved csurf vault ribs spanning S4's nukage hall
    for vz in (128, 272, 416):
        proj.add_arch_soffit((-448, 128, vz), span=256, rise=62, depth=32, axis="z", tex=TRIM, cap_ends=True, cap_tex=DIRTY_WALL)

    # =========================================================================
    # S5: COLD PHOBOS CRATER COURTYARD (Open Sky sky4_bright, Y in [-16, 320])
    # Framed by S1 (south), S3 (east), S4 (west), and a low craggy rocky cliff
    # rim on the north opening wide to the cold misty mountain skybox!
    # =========================================================================
    # Courtyard floor slab covering the entire basin + outer rim cleanly
    # South boundary hugs S1's exact outer perimeter (including NE/NW angled bays!)
    s5_floor_pts = [
        (-288,  96),   # hugs S1 NW chamfer exterior
        (-160, 192),
        ( 160, 192),
        ( 288,  96),   # hugs S1 NE chamfer exterior
        ( 320, 224),
        ( 320, 576),
        ( 192, 704),
        (-192, 704),
        (-320, 576),
        (-320, 224),
    ]
    add_polygon_slab(proj, s5_floor_pts, -48, -16, tex=ROCK_DARK, top_tex=ROCK_GRAVEL)

    # Open-sky ceiling cap over S5 (Y in [320, 352])
    s5_sky_pts = [
        (-352,  64),
        ( 352,  64),
        ( 352, 608),
        ( 208, 736),
        (-208, 736),
        (-352, 608),
    ]
    add_polygon_slab(proj, s5_sky_pts, 320, 352, tex=SKY, top_tex=SKY, bottom_tex=SKY)

    # S5 perimeter sealing walls:
    # 1) North craggy rocky rim:
    #    - NW and NE diagonal cliff walls rise up to y=208 where the outpost bunkers embed into
    #      the crater rock (completely occluding S4/S3's backs behind real rocky cliffs!),
    #    - Wide north horizon parapet (x in [-160, 160]) stays low at y=48 for the full sky4_bright vista!
    north_rim_segs = [
        ((-288, 576), (-160, 704), 208),
        ((-160, 704), ( 160, 704),  48),
        (( 160, 704), ( 288, 576), 208),
    ]
    for a, b, py in north_rim_segs:
        add_angled_wall(proj, b, a, -48, py, thick=48, tex=ROCK_DARK, top_tex=ROCK_LIGHT, outward_side=1.0)
        add_angled_wall(proj, b, a, py, 352, thick=48, tex=SKY, outward_side=1.0)

    # 2) Seal exterior gap between S4's north end (z=544) and S5's NW cliff (z=576)
    proj.add_box((-320, -48, 544), (-288, 208, 576), tex=GRIME_WALL, face_tex={"+y": TRIM})
    proj.add_box((-320, 208, 544), (-288, 352, 608), tex=SKY)
    # 3) Seal tiny exterior corner behind S3's NW corner (strictly z >= 576, OUTSIDE S3!)
    proj.add_box((288, -48, 576), (320, 208, 608), tex=ROCK_DARK, face_tex={"+y": ROCK_LIGHT})
    proj.add_box((288, 208, 576), (320, 352, 608), tex=SKY)
    # Fill exterior nook between S1's NE chamfer (288,96), S2's NW wall, and S3's SW corner (320,224)
    proj.add_box((288, -48, 96), (320, 208, 224), tex=RUST_WALL, face_tex={"+y": TRIM})
    # Fill exterior nook on west side between S1's NW chamfer (-288,96) and S4's east wall (-320)
    proj.add_box((-320, -48, 96), (-288, 208, 224), tex=RUST_WALL, face_tex={"+y": TRIM})

    # 4) Skybox vertical walls rising ABOVE the outpost roofs around S5 (y in [208, 352])
    #    South sky wall above S1 roof (z=64..96)
    proj.add_box((-352, 208, 64), (352, 352, 96), tex=SKY)
    #    East sky wall above S3 roof (x=288..352)
    proj.add_box((288, 208, 96), (352, 352, 608), tex=SKY)
    #    West sky wall above S4 roof (x=-352..-288)
    proj.add_box((-352, 208, 96), (-288, 352, 608), tex=SKY)

    # Low weathered outpost roof parapets visible from inside the courtyard when looking back!
    proj.add_box((-320, 192, 96), (-288, 208, 544), tex=TRIM)
    proj.add_box((288, 176, 224), (320, 208, 576), tex=TRIM)
    proj.add_box((-192, 192, 192), (192, 208, 224), tex=TRIM)

    # S5 Courtyard Sculpted Landscape Details:
    # Central octagonal weathered stone dais directly in S1's opening window sightline!
    proj.add_cylinder(0, 448, radius=80, y_min=-16, y_max=0, sides=8, tex=ROCK_LIGHT, top_tex=FLOOR_DARK)
    proj.add_cylinder(0, 448, radius=48, y_min=0, y_max=12, sides=8, tex=TRIM, top_tex="floor/penta1_1")

    # Stepped weathered stone landing outside S4's Yellow-Keyed exit door (x=-288, z=416..512)
    proj.add_box((-288, -16, 408), (-256, 0, 520), tex=ROCK_LIGHT, face_tex={"+y": FLOOR_DARK})
    proj.add_box((-256, -16, 420), (-224, -8, 508), tex=ROCK_LIGHT, face_tex={"+y": FLOOR_DARK})

    # Craggy rocky outcrops in the NW/NE courtyard corners for organic Phobos silhouette
    proj.add_prism([(-288, 520), (-208, 560), (-240, 640), (-288, 608)], -16, 44, tex=ROCK_DARK, top_tex=ROCK_LIGHT)
    proj.add_prism([(208, 552), (288, 512), (288, 608), (232, 648)], -16, 52, tex=ROCK_DARK, top_tex=ROCK_LIGHT)
    proj.add_prism([(-144, 640), (-48, 672), (-80, 704), (-160, 696)], -16, 36, tex=ROCK_DARK, top_tex=ROCK_LIGHT)

    # =========================================================================
    # STATIC ENVIRONMENT MODELS (.obj -> glmesh + shadow casting + vertex lighting)
    # =========================================================================
    # 1) Stone coping ledge (z in [692, 704]) + four connected slotted steel
    #    fence1 panels spanning the entire 320-unit north crater rim parapet
    #    (x in [-160, 160], y = 48, z = 698 — strictly in front of the z=704 sky mask!)
    proj.add_box((-160, -16, 692), (160, 48, 704), tex=ROCK_DARK, face_tex={"+y": ROCK_LIGHT})
    for fx in (-120, -40, 40, 120):
        proj.add_static_mesh(
            "models/static/fence1.obj",
            origin=(fx, 48, 698),
            angles=(0, 0, 0),
            scale=(80, 56, 56),
            collision="bbox",
            cast_shadows=True,
        )

    # 2) S4 Nukage Vault: industrial fence1 screens on concrete landings overlooking
    #    the glowing green slime channel!
    proj.add_static_mesh(
        "models/static/fence1.obj",
        origin=(-372, 0, -60),
        angles=(0, 0, 0),
        scale=(96, 56, 48),
        collision="bbox",
        cast_shadows=True,
    )
    proj.add_static_mesh(
        "models/static/fence1.obj",
        origin=(-376, 0, 524),
        angles=(0, 0, 0),
        scale=(96, 56, 48),
        collision="bbox",
        cast_shadows=True,
    )

    # =========================================================================
    # DOORS (Solid sliding bulkheads!)
    # =========================================================================
    # 1) S2 -> S3 sliding steel door (in S2 north wall z=192..224, x=528..608)
    proj.add_door(
        origin=(568, 64, 208),
        size=(80, 128, 16),
        move_dir=(0, 1, 0),
        speed=140.0,
        wait=4.0,
        trigger="auto",
        key="none",
        style="metal",
    )
    # 2) S4 -> S5 Yellow-Keyed heavy exit bulkhead leading OUTSIDE into the courtyard!
    proj.add_door(
        origin=(-304, 64, 464),
        size=(16, 128, 96),
        move_dir=(0, 1, 0),
        speed=120.0,
        wait=5.0,
        trigger="auto",
        key="yellow",
        style="metal",
    )

    # =========================================================================
    # ARCHETYPES: Spawn, Sector Mood (sky4_bright + distance gloom!), Lights,
    # Pickups, and Deliberate Lonely Encounters
    # =========================================================================
    # Spawn in S1 Entry Hangar facing straight NORTH (+z) through the wide angled windows
    # out onto the cold courtyard, glowing relic dais, and overcast Phobos mountains!
    proj.add_player_start((0, 72, -176), direction=(0.0, -0.04, 1.0))

    # Deep, solemn cold ambient + sky4_bright + subtle Doom COLORMAP distance gloom!
    proj.add_sector(
        (0, 96, 0),
        name="sector_outpost",
        ambient=(0.06, 0.07, 0.09),
        sky="sky4_bright",
        gloom=0.52,
        gloom_dist=1150.0,
    )

    # --- S1 Entry Hangar Lighting (bold contrast: cold window shafts vs deep shadow & cobalt console) ---
    # Cool pale overcast skylight spilling diagonally IN through the north & chamfer windows!
    proj.add_spotlight((0, 152, 232), direction=(0.0, -0.52, -0.85), value=320, angle=62, falloff=0.65, color=(0.76, 0.86, 1.0))
    proj.add_spotlight((-208, 152, 232), direction=(0.55, -0.45, -0.70), value=240, angle=58, falloff=0.68, color=(0.75, 0.86, 1.0))
    proj.add_spotlight((208, 152, 232), direction=(-0.55, -0.45, -0.70), value=240, angle=58, falloff=0.68, color=(0.75, 0.86, 1.0))
    # Subtle warm overhead ceiling pool near south entry
    proj.add_light((0, 156, -184), value=135, color=(1.0, 0.84, 0.62))
    # Vivid cobalt-blue bounce from the SE computer console alcove
    proj.add_light((204, 84, -172), value=145, color=(0.22, 0.48, 1.0))

    # --- S2 Crooked Tech Corridor Lighting ---
    proj.add_light((368, 112, 8), value=115, color=(0.82, 0.88, 0.96))
    proj.add_light((584, 88, 104), value=155, color=(0.25, 0.55, 1.0))  # Cobalt console glow
    proj.add_light((480, 120, 144), value=105, color=(0.95, 0.82, 0.65), style="neon_broken")  # Sputtering corridor fluorescent!

    # --- S3 Shadowed Pump Chamber Lighting (crimson industrial contrast + cold west window!) ---
    proj.add_light((584, 104, 336), value=190, color=(1.0, 0.24, 0.18), style="pulse_soft")  # Solemn crimson maintenance pulse!
    proj.add_light((472, 136, 488), value=130, color=(0.95, 0.78, 0.52))  # Warm keycard dais pool
    proj.add_spotlight((296, 136, 400), direction=(0.78, -0.62, 0.0), value=220, angle=58, falloff=0.7, color=(0.76, 0.86, 1.0))

    # --- S4 Sunken Nukage Vault Lighting (radioactive green below + cold skylight slits!) ---
    proj.add_light((-456, 28, 112), value=155, color=(0.25, 1.0, 0.30))
    proj.add_light((-480, 28, 288), value=175, color=(0.22, 1.0, 0.28))
    proj.add_light((-424, 28, 448), value=145, color=(0.28, 1.0, 0.32))
    # Cold blue-white skylight shafts slicing across the green hall from the narrow east slits!
    proj.add_spotlight((-296, 124, 256), direction=(-0.82, -0.57, 0.0), value=210, angle=46, falloff=0.75, color=(0.78, 0.88, 1.0))
    proj.add_spotlight((-296, 124, 336), direction=(-0.82, -0.57, 0.0), value=210, angle=46, falloff=0.75, color=(0.78, 0.88, 1.0))

    # --- S5 Cold Phobos Courtyard Lighting (cool overcast sky + eerie relic glow!) ---
    proj.add_light((0, 248, 448), value=420, color=(0.78, 0.86, 0.96))    # Cold overcast sky fill
    proj.add_light((-160, 224, 320), value=260, color=(0.75, 0.84, 0.96))
    proj.add_light((160, 224, 544), value=260, color=(0.75, 0.84, 0.96))
    # Eerie luminous cold-cyan glow directly around the courtyard Relic on the dais!
    proj.add_light((0, 56, 448), value=165, color=(0.35, 0.78, 1.0), style="pulse_soft")

    # --- Pickups (placed with visual storytelling & foreshadowing!) ---
    # The iconic "Soul Sphere in E1M2's courtyard" sightline: glowing Megahealth hovering over the dais!
    proj.add_item((0, 46, 448), style="megahealth")
    # Combat Armor tucked into the shadowed north rocky alcove of the courtyard
    proj.add_item((0, 14, 656), style="armor")
    # Shotgun resting near S2's blue computer alcove (right before the E1M3 window!)
    proj.add_item((560, 42, 96), style="shotgun")
    proj.add_item((520, 42, 40), style="shells")
    # Yellow Keycard on S3's raised dais (unlocks S4's bulkhead out into the courtyard!)
    proj.add_item((512, 62, 488), style="key_yellow")
    # Medkit on S4's mid-channel concrete platform
    proj.add_item((-496, 28, 272), style="health")
    # Rocket Launcher + Rockets waiting near S4's north landing
    proj.add_item((-384, 28, 496), style="rocket")

    # --- Deliberate, Sparse, Atmospheric Encounters (NOT wave arenas!) ---
    # 1) E1M3 Window Guard: visible from S2 through the interior window into S3's red gloom!
    proj.add_monster((456, 88, 304), style="trooper", direction=(0.0, 0.0, -1.0))
    # 2) Quiet ambush guarding the Yellow Keycard in S3's shadowed corner
    proj.add_monster((416, 88, 488), style="berserker", direction=(1.0, 0.0, -0.4), ambush=True)
    # 3) Lonely Trooper patrolling S4's green-lit zig-zag nukage bridge
    proj.add_monster((-488, 72, 288), style="trooper", direction=(0.4, 0.0, -0.9))
    # 4) Hovering Hell-Imp waiting out above the cold Phobos courtyard crags!
    proj.add_monster((112, 96, 560), style="imp", direction=(-0.4, 0.0, -0.9), ambush=True)

    return proj


def main() -> int:
    ap = argparse.ArgumentParser(description="Generate outpost_01.wire and optional snapshot")
    ap.add_argument("--out-wire", default="/tmp/outpost_01/outpost_01.wire")
    ap.add_argument("--snapshot", default="/tmp/outpost_01_preview.png")
    args = ap.parse_args()

    proj = build_outpost_01()
    cat = TextureCatalog(default_artwork_dir())
    rep = proj.validate(cat)
    for w in rep.warnings:
        print(f"WARNING: {w}")
    for e in rep.errors:
        print(f"ERROR:   {e}")
    if not rep.ok:
        return 1

    wp = proj.save(args.out_wire)
    print(f"Wrote {wp} ({len(proj.brushes)} brushes, {len(proj.archetypes)} archetypes)")

    if args.snapshot:
        snap = proj.snapshot(
            args.snapshot,
            size=(720, 540),
            cam=((0, 680, -320), (0, 64, 280)),
            cam_zoom=1.3,
        )
        print(f"Saved snapshot: {snap}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
