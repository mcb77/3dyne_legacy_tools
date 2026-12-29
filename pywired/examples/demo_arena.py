#!/usr/bin/env python3
"""Example procedural level built with pywired: two-tier industrial arena."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from pywired import (
    BRUSH_LIQUID,
    Opening,
    TextureCatalog,
    WireProject,
    default_artwork_dir,
)


def build_demo_arena() -> WireProject:
    proj = WireProject()

    FLOOR = "floor/floor1"
    WALL = "wall/con1_2"
    WALL_TRIM = "metal/metal11_3"
    CEIL = "metal/metal13_1"
    PILLAR = "metal/metal11_1"
    STAIR = "stone/mar1_1"
    LIGHT_TEX = "light/lamp4_1"
    LAVA = "env/lava2_1"

    # Main hall: X in [-384, 384], Y in [0, 288], Z in [-384, 384]
    # Punched with a north doorway (+Z) to an upper-linked chamber and a floor pit for lava
    proj.add_room(
        (-384, 0, -384),
        (384, 288, 384),
        wall_thick=32,
        floor_tex=FLOOR,
        wall_tex=WALL,
        ceil_tex=CEIL,
        trim_tex=WALL_TRIM,
        openings=[
            Opening("+z", -96, 0, 96, 160),      # North doorway into corridor
            Opening("-y", -128, -128, 128, 128),  # Central sunken lava pit
        ],
    )

    # Sunken pit walls & floor below the central opening (-128..128, Y in [-64, 0])
    proj.add_box((-160, -80, -160), (160, -64, 160), tex="stone/rock2_1")
    proj.add_box((-160, -64, -160), (-128, 0, 160), tex=WALL_TRIM)
    proj.add_box((128, -64, -160), (160, 0, 160), tex=WALL_TRIM)
    proj.add_box((-128, -64, -160), (128, 0, -128), tex=WALL_TRIM)
    proj.add_box((-128, -64, 128), (128, 0, 160), tex=WALL_TRIM)
    # Liquid lava volume inside the pit
    proj.add_box((-128, -64, -128), (128, -16, 128), tex=LAVA, contents=BRUSH_LIQUID)

    # Graceful curved arch bridge crossing the lava pit (walkable csurf + underside + cface side cheeks)
    proj.add_curved_bridge(
        (-132, 0, 0),
        (132, 0, 0),
        width=76,
        arch_height=24,
        tex=FLOOR,
        underside_tex=WALL_TRIM,
        side_tex=WALL_TRIM,
        thickness=10.0,
    )

    # Raised south balcony (Y = 96, Z in [-384, -224])
    proj.add_box((-384, 0, -384), (384, 96, -224), tex=WALL_TRIM, face_tex={"+y": FLOOR})
    # Stairs on the west side up to the balcony
    proj.add_stairs((-384, 0, -224), (-256, 96, -96), steps=6, rise_dir="-z", tex=STAIR)
    # Smooth concave curved ramp on the east side up to the balcony (solid cface side cheeks to floor)
    proj.add_curved_bridge(
        (320, 0, -48),
        (320, 96, -224),
        width=128,
        arch_height=-12,
        tex=STAIR,
        side_tex=WALL_TRIM,
        solid_to_y=0.0,
    )

    # Four smooth circular curved pillars (4x 90-degree Bezier patches each) framing the central pit
    for px in (-192, 192):
        for pz in (-192, 192):
            proj.add_curved_pillar(px, pz, radius=28, y_min=24, y_max=264, tex=PILLAR, shadow_core=True)
            # Pedestal & capital trim
            proj.add_box((px - 36, 0, pz - 36), (px + 36, 24, pz + 36), tex=WALL_TRIM)
            proj.add_box((px - 36, 264, pz - 36), (px + 36, 288, pz + 36), tex=WALL_TRIM)

    # Two waving SurfaceDeform banners flanking the north corridor archway
    proj.add_banner((-144, 176, 376), width=56, height=96, axis="z", tex="flags/fake_z")
    proj.add_banner((144, 176, 376), width=56, height=96, axis="z", tex="flags/fake_z")

    # 3D relief meshtile wall panels (April 2000 original relief meshes via meshtile1!)
    # West wall: X-braced pressed-steel bulkhead panels (metal/metal5_1)
    proj.add_meshtile_panel("+x", -384, (-128, 128), (16, 144), "metal/metal5_1", depth=8.0, frame_tex=WALL_TRIM)
    # East wall: corrugated horizontal metal slats (metal/metal11_8)
    proj.add_meshtile_panel("-x", 384, (-64, 192), (16, 144), "metal/metal11_8", depth=8.0, frame_tex=WALL_TRIM)
    # South balcony back wall: stamped sci-fi armor plates (metal/metal8_3)
    proj.add_meshtile_panel("+z", -384, (-128, 128), (104, 232), "metal/metal8_3", depth=8.0, frame_tex=WALL_TRIM)

    # Ceiling cross-beams with recessed light fixtures
    for bz in (-192, 0, 192):
        proj.add_box((-384, 256, bz - 16), (384, 288, bz + 16), tex=WALL_TRIM)
    proj.add_box((-48, 280, -48), (48, 288, 48), tex=LIGHT_TEX)

    # North corridor & second chamber (Z in [384, 832])
    proj.add_room(
        (-96, 0, 384),
        (96, 160, 512),
        wall_thick=32,
        floor_tex=FLOOR,
        wall_tex=WALL_TRIM,
        ceil_tex=CEIL,
        openings=[
            Opening("-z", -96, 0, 96, 160),
            Opening("+z", -96, 0, 96, 160),
        ],
    )
    proj.add_room(
        (-256, 0, 512),
        (256, 224, 832),
        wall_thick=32,
        floor_tex="floor/penta1_1",
        wall_tex="wall/con2_1",
        ceil_tex=CEIL,
        trim_tex=WALL_TRIM,
        openings=[Opening("-z", -96, 0, 96, 160)],
    )
    # Curved barrel-vault arch lining the north corridor (between the two sliding doors) with cface spandrels
    proj.add_arch_soffit(
        (0, 112, 448),
        span=192,
        rise=48,
        depth=68,
        axis="z",
        tex=WALL_TRIM,
        cap_ends=True,
        cap_tex=WALL_TRIM,
    )

    # Dramatic curved barrel-vault ceiling spanning the north Quad Damage shrine
    proj.add_arch_soffit((0, 144, 672), span=512, rise=80, depth=316, axis="z", tex=CEIL)

    # 3D-mortared brickwork relief panels flanking the Quad Damage shrine
    proj.add_meshtile_panel("+x", -256, (576, 768), (8, 136), "brick/brick53_1", depth=6.0, frame_tex=WALL_TRIM)
    proj.add_meshtile_panel("-x", 256, (576, 768), (8, 136), "wall/wall5_2", depth=8.0, frame_tex=WALL_TRIM)

    # Pedestal in the north shrine room
    proj.add_cylinder(0, 672, radius=48, y_min=0, y_max=32, sides=8, tex=STAIR)

    # Archetypes: spawns (player eye origin sits 64 units above feet; use floor_y + 72)
    proj.add_player_start((0, 168, -320), direction=(0, -0.15, 1))
    proj.add_player_start((-288, 72, 160), direction=(1, 0, 0.2))
    proj.add_sector((0, 128, 0), name="sector_main", ambient=(0.18, 0.16, 0.15))

    proj.add_light((0, 240, 0), value=320, color=(1.0, 0.92, 0.8))
    proj.add_light((0, 32, 0), value=200, color=(1.0, 0.45, 0.1))  # Lava glow
    proj.add_light((-256, 192, -304), value=220, color=(0.85, 0.9, 1.0))
    proj.add_light((256, 192, -304), value=220, color=(0.85, 0.9, 1.0))
    proj.add_light((0, 136, 448), value=160, color=(1.0, 0.85, 0.7))
    proj.add_light((0, 180, 672), value=280, color=(1.0, 0.8, 0.5))

    # Powerups & Pickups showcase (origins placed ~28-36 units above floor/pedestal)
    # Hero Quad Damage hovering above the north shrine pedestal!
    proj.add_item((0, 68, 672), style="quad")
    # Megahealth hovering over the crest of the curved lava-pit arch bridge!
    proj.add_item((0, 58, 0), style="megahealth")
    # Green Combat Armor on the raised south balcony (right in front of player spawn)
    proj.add_item((-128, 130, -304), style="armor")
    # Medkits flanking the main arena floor
    proj.add_item((-288, 30, 0), style="health")
    proj.add_item((288, 30, 0), style="health")
    # Ammo & Weapon pickups
    proj.add_item((128, 130, -304), style="shells")
    proj.add_item((-288, 30, 256), style="rocket")
    proj.add_item((288, 30, 256), style="shotgun")
    # Three security keycards (one-shot by default) placed around the arena
    proj.add_item((-192, 30, 672), style="key_red")
    proj.add_item((192, 30, 672), style="key_blue")
    proj.add_item((0, 130, -256), style="key_yellow")

    # Solid Sliding Doors sealing the north corridor -> Quad Damage shrine!
    # 1) Corridor entrance: centered in the 32-thick wall pocket (Z in [384, 416])
    proj.add_door(
        origin=(0, 80, 400),
        size=(192, 160, 20),
        move_dir=(0, 1, 0),
        speed=180.0,
        wait=3.5,
        trigger="auto",
        key="none",
        style="metal",
    )
    # 2) Shrine entrance: centered in the 32-thick shrine wall pocket (Z in [480, 512])
    proj.add_door(
        origin=(0, 80, 496),
        size=(192, 160, 20),
        move_dir=(1, 0, 0),
        speed=160.0,
        wait=4.5,
        trigger="auto",
        key="yellow",
    )

    # Placed Doom/Quake enemy monsters (guarding until sight/gunshot, permanent death!)
    # Two Troopers flanking the northern pillars of the main hall
    proj.add_monster((-192, 72, 288), style="trooper", direction=(0, 0, -1))
    proj.add_monster((192, 72, 288), style="trooper", direction=(0, 0, -1))
    # Crimson Chainsaw Berserker guarding the east flank
    proj.add_monster((288, 72, 96), style="berserker", direction=(-1, 0, -0.3))
    # Hovering Horned Hell-Imp floating over the central lava pit!
    proj.add_monster((0, 144, 96), style="imp", direction=(0, 0, -1))
    # Hulking Rocket Heavy ambushing inside the locked Yellow Keycard Quad Shrine!
    proj.add_monster((0, 72, 752), style="heavy", direction=(0, 0, -1), ambush=True)

    return proj


def main() -> int:
    ap = argparse.ArgumentParser(description="Generate demo_arena.wire and optional snapshot")
    ap.add_argument("--out-wire", default="/tmp/demo_arena/demo_arena.wire")
    ap.add_argument("--snapshot", default="/tmp/demo_arena_preview.png")
    args = ap.parse_args()

    proj = build_demo_arena()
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
            size=(640, 480),
            cam=((0, 168, -336), (0, 88, 192)),
            cam_zoom=2.2,
        )
        print(f"Saved snapshot: {snap}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
