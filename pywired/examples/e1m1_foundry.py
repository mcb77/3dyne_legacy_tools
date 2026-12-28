#!/usr/bin/env python3
"""E1M1: The Iron Foundry — Full multi-room single-player level built with pywired.

Pressure-tests all 3dyne legacy gameplay systems:
  - 6 interconnected themed rooms + switch-operated shortcut tunnel
  - Vertical & horizontal solid sliding doors (auto, red/blue/yellow keycard, switch)
  - Full Red -> Blue -> Yellow keycard progression loop
  - All 4 placed enemy classes (trooper, berserker, imp, heavy) + ambush encounters
  - All powerups & pickups (medkit, megahealth, armor, quad, weapons, ammo, keycards)
  - Multi-tier architecture (stairs, ramps, catwalks, lava & toxic slime vats, pillars)
"""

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


def build_e1m1_foundry() -> WireProject:
    proj = WireProject()

    # Palette of classic 3dyne textures per architectural wing
    FLOOR_TECH = "floor/floor1"
    FLOOR_GRATE = "floor/floor2"
    FLOOR_PENTA = "floor/penta1_1"

    WALL_MIL = "military/military1_1"
    WALL_MIL_TRIM = "military/military6_1"
    WALL_CON = "wall/con1_2"
    WALL_CON_DARK = "wall/con2_1"
    WALL_SLIME_CON = "wall/con51_1"
    WALL_BRICK = "brick/brick5_1"
    WALL_BRICK_RED = "brick/brick6_1"

    METAL_TRIM = "metal/metal11_3"
    METAL_PILLAR = "metal/metal11_1"
    METAL_BEAM = "metal/metal12_1"
    METAL_GOLD = "metal/metal13_1"
    CEIL_IND = "metal/metal11_8"
    CEIL_DARK = "wall/beton1_3"

    STONE_STEP = "stone/mar1_1"
    STONE_DARK = "stone/rock2_1"
    LIGHT_WARM = "light/lamp4_1"
    LIGHT_COOL = "light/blue1_1"
    LAVA = "env/lava2_1"
    SLIME = "env/slimeb"

    # =========================================================================
    # ROOM 1: MILITARY AIRLOCK ENTRY
    # Interior: X[-224, 224], Y[0, 192], Z[-256, 128]  (wall_thick=32)
    # =========================================================================
    proj.add_room(
        (-224, 0, -256),
        (224, 192, 128),
        wall_thick=32,
        floor_tex=FLOOR_GRATE,
        wall_tex=WALL_MIL,
        ceil_tex=CEIL_IND,
        trim_tex=METAL_TRIM,
        openings=[
            Opening("+z", -64, 0, 64, 144),    # North doorway -> Central Hub
            Opening("+x", -128, 0, 0, 144),    # East shortcut -> Crimson Armory
        ],
    )
    # Architectural details: ceiling cross-ribs, recessed ceiling light, supply crates
    for bz in (-160, -32, 80):
        proj.add_box((-224, 168, bz - 12), (224, 192, bz + 12), tex=METAL_BEAM)
    proj.add_box((-32, 184, -96), (32, 192, -32), tex=LIGHT_COOL)
    # Tactical waist-high cover crates flanking spawn
    proj.add_box((-192, 0, -96), (-128, 48, -32), tex=WALL_MIL_TRIM)
    proj.add_box((-192, 48, -96), (-144, 80, -48), tex=METAL_TRIM)
    proj.add_box((128, 0, 32), (192, 56, 96), tex=WALL_MIL_TRIM)

    # =========================================================================
    # ROOM 2: CENTRAL LAVA FOUNDRY HUB
    # Interior: X[-384, 384], Y[0, 320], Z[192, 768]  (wall_thick=32)
    # =========================================================================
    proj.add_room(
        (-384, 0, 192),
        (384, 320, 768),
        wall_thick=32,
        floor_tex=FLOOR_TECH,
        wall_tex=WALL_CON,
        ceil_tex=CEIL_DARK,
        trim_tex=METAL_TRIM,
        openings=[
            Opening("-z", -64, 0, 64, 144),      # South from Entry Airlock
            Opening("-x", 416, 0, 544, 144),     # West -> Slime Reactor
            Opening("+x", 416, 0, 544, 144),     # East -> Tech Command (RED KEY)
            Opening("+z", -80, 0, 80, 160),      # North -> Pentagram Sanctum (YELLOW KEY)
            Opening("-y", -160, 352, 160, 608),  # Central sunken lava pit
        ],
    )
    # Sunken molten lava pit below Hub (X[-160,160], Z[352,608], Y[-64,0])
    proj.add_box((-192, -80, 320), (192, -64, 640), tex=STONE_DARK)
    proj.add_box((-192, -64, 320), (-160, 0, 640), tex=METAL_TRIM)
    proj.add_box((160, -64, 320), (192, 0, 640), tex=METAL_TRIM)
    proj.add_box((-160, -64, 320), (160, 0, 352), tex=METAL_TRIM)
    proj.add_box((-160, -64, 608), (160, 0, 640), tex=METAL_TRIM)
    proj.add_box((-160, -64, 352), (160, -16, 608), tex=LAVA, contents=BRUSH_LIQUID)

    # Cruciform steel walkway crossing the lava pit (N-S + W-E + central island)
    proj.add_box((-40, -12, 352), (40, 0, 608), tex=METAL_TRIM, face_tex={"+y": FLOOR_GRATE})
    proj.add_box((-160, -12, 440), (-40, 0, 520), tex=METAL_TRIM, face_tex={"+y": FLOOR_GRATE})
    proj.add_box((40, -12, 440), (160, 0, 520), tex=METAL_TRIM, face_tex={"+y": FLOOR_GRATE})
    proj.add_box((-64, -12, 416), (64, 4, 544), tex=METAL_BEAM, face_tex={"+y": FLOOR_TECH})

    # Four octagonal foundry pillars around the lava pit
    for px in (-224, 224):
        for pz in (320, 640):
            proj.add_cylinder(px, pz, radius=30, y_min=0, y_max=320, sides=8, tex=METAL_PILLAR, angle_offset_deg=22.5)
            proj.add_box((px - 38, 0, pz - 38), (px + 38, 24, pz + 38), tex=METAL_TRIM)
            proj.add_box((px - 38, 296, pz - 38), (px + 38, 320, pz + 38), tex=METAL_TRIM)

    # Overhead industrial gantry beams & light strip
    for bz in (320, 480, 640):
        proj.add_box((-384, 288, bz - 16), (384, 320, bz + 16), tex=METAL_BEAM)
    proj.add_box((-48, 312, 432), (48, 320, 528), tex=LIGHT_WARM)

    # =========================================================================
    # ROOM 3: TOXIC SLIME REACTOR (WEST WING — holds RED KEYCARD)
    # Interior: X[-960, -448], Y[0, 256], Z[192, 768]  (wall_thick=32)
    # =========================================================================
    proj.add_room(
        (-960, 0, 192),
        (-448, 256, 768),
        wall_thick=32,
        floor_tex=FLOOR_GRATE,
        wall_tex=WALL_SLIME_CON,
        ceil_tex=CEIL_IND,
        trim_tex=METAL_TRIM,
        openings=[
            Opening("+x", 416, 0, 544, 144),      # East back to Hub
            Opening("-y", -800, 320, -576, 640),  # Sunken toxic slime vat
        ],
    )
    # Sunken toxic slime vat (X[-800,-576], Z[320,640], Y[-48,0])
    proj.add_box((-832, -64, 288), (-544, -48, 672), tex=STONE_DARK)
    proj.add_box((-832, -48, 288), (-800, 0, 672), tex=METAL_TRIM)
    proj.add_box((-576, -48, 288), (-544, 0, 672), tex=METAL_TRIM)
    proj.add_box((-800, -48, 288), (-576, 0, 320), tex=METAL_TRIM)
    proj.add_box((-800, -48, 640), (-576, 0, 672), tex=METAL_TRIM)
    proj.add_box((-800, -48, 320), (-576, -12, 640), tex=SLIME, contents=BRUSH_LIQUID)

    # Catwalk bridge straight over the slime vat
    proj.add_box((-800, -10, 448), (-576, 0, 512), tex=METAL_BEAM, face_tex={"+y": FLOOR_GRATE})

    # Raised west dais (Y=64) reached by stairs from north & south
    proj.add_box((-960, 0, 368), (-832, 64, 592), tex=METAL_TRIM, face_tex={"+y": FLOOR_TECH})
    proj.add_stairs((-960, 0, 272), (-832, 64, 368), steps=4, rise_dir="+z", tex=STONE_STEP)
    proj.add_stairs((-960, 0, 592), (-832, 64, 688), steps=4, rise_dir="-z", tex=STONE_STEP)
    # Reactor core column rising out of the north-west slime corner
    proj.add_cylinder(-688, 384, radius=24, y_min=-48, y_max=256, sides=8, tex=METAL_PILLAR)
    proj.add_cylinder(-688, 576, radius=24, y_min=-48, y_max=256, sides=8, tex=METAL_PILLAR)

    # =========================================================================
    # ROOM 4: TECH COMMAND DECK (EAST WING, behind RED DOOR — holds BLUE KEYCARD)
    # Interior: X[448, 960], Y[0, 256], Z[192, 768]  (wall_thick=32)
    # =========================================================================
    proj.add_room(
        (448, 0, 192),
        (960, 256, 768),
        wall_thick=32,
        floor_tex=FLOOR_TECH,
        wall_tex=WALL_MIL_TRIM,
        ceil_tex=CEIL_IND,
        trim_tex=METAL_TRIM,
        openings=[
            Opening("-x", 416, 0, 544, 144),     # West back to Hub (RED KEY)
            Opening("-z", 640, 0, 768, 144),     # South -> Crimson Armory (BLUE KEY)
        ],
    )
    # Raised north command balcony (Y=96, Z[592, 768])
    proj.add_box((448, 0, 592), (960, 96, 768), tex=METAL_TRIM, face_tex={"+y": FLOOR_GRATE})
    # Stairs up west side + ramp up east side
    proj.add_stairs((448, 0, 464), (576, 96, 592), steps=6, rise_dir="+z", tex=STONE_STEP)
    proj.add_wedge((832, 0, 448), (960, 96, 592), rise_dir="+z", tex=METAL_TRIM, slope_tex=STONE_STEP)
    # Central tech pillar & server banks
    proj.add_box((656, 0, 352), (752, 256, 448), tex=METAL_BEAM)
    # Keycard console pedestal on upper deck
    proj.add_box((664, 96, 656), (744, 112, 720), tex=METAL_GOLD)

    # =========================================================================
    # ROOM 5: CRIMSON ARMORY (SE WING, behind BLUE DOOR — holds YELLOW KEYCARD)
    # Interior: X[448, 960], Y[0, 224], Z[-384, 128]  (wall_thick=32)
    # =========================================================================
    proj.add_room(
        (448, 0, -384),
        (960, 224, 128),
        wall_thick=32,
        floor_tex=FLOOR_GRATE,
        wall_tex=WALL_BRICK_RED,
        ceil_tex=CEIL_DARK,
        trim_tex=METAL_BEAM,
        openings=[
            Opening("+z", 640, 0, 768, 144),     # North from Tech Command (BLUE KEY)
            Opening("-x", -128, 0, 0, 144),      # West shortcut back to Entry Airlock!
        ],
    )
    # Central stone weapon dais (Y=32)
    proj.add_cylinder(704, -144, radius=64, y_min=0, y_max=32, sides=8, tex=STONE_STEP)
    # Twin armory columns
    proj.add_box((528, 0, -288), (576, 224, -240), tex=METAL_PILLAR)
    proj.add_box((832, 0, -288), (880, 224, -240), tex=METAL_PILLAR)
    # Switch console pedestal beside the west shortcut bulkhead
    proj.add_box((448, 0, 16), (480, 56, 48), tex=METAL_GOLD)

    # =========================================================================
    # SHORTCUT TUNNEL: Entry Airlock (X=256) <-> Crimson Armory (X=416)
    # Interior: X[256, 416], Y[0, 144], Z[-128, 0]
    # =========================================================================
    proj.add_room(
        (256, 0, -128),
        (416, 144, 0),
        wall_thick=32,
        floor_tex=FLOOR_GRATE,
        wall_tex=WALL_CON_DARK,
        ceil_tex=CEIL_IND,
        trim_tex=METAL_TRIM,
        openings=[
            Opening("-x", -128, 0, 0, 144),
            Opening("+x", -128, 0, 0, 144),
        ],
    )

    # =========================================================================
    # ROOM 6: THE PENTAGRAM SANCTUM (NORTH BOSS VAULT, behind YELLOW DOOR)
    # Interior: X[-320, 320], Y[0, 304], Z[832, 1408]  (wall_thick=32)
    # =========================================================================
    proj.add_room(
        (-320, 0, 832),
        (320, 304, 1408),
        wall_thick=32,
        floor_tex=FLOOR_PENTA,
        wall_tex=WALL_BRICK,
        ceil_tex=CEIL_DARK,
        trim_tex=METAL_GOLD,
        openings=[
            Opening("-z", -80, 0, 80, 160),      # South from Hub (YELLOW KEY)
        ],
    )
    # Grand vaulted pillars
    for px in (-192, 192):
        for pz in (960, 1280):
            proj.add_cylinder(px, pz, radius=28, y_min=0, y_max=304, sides=8, tex=STONE_STEP, angle_offset_deg=22.5)
            proj.add_box((px - 36, 0, pz - 36), (px + 36, 20, pz + 36), tex=METAL_GOLD)
            proj.add_box((px - 36, 284, pz - 36), (px + 36, 304, pz + 36), tex=METAL_GOLD)
    # Raised central Pentagram Altar (Y=32) holding Quad Damage
    proj.add_cylinder(0, 1120, radius=64, y_min=0, y_max=32, sides=8, tex=METAL_GOLD)
    # Raised north throne dais (Y=48)
    proj.add_box((-160, 0, 1312), (160, 48, 1408), tex=STONE_DARK, face_tex={"+y": FLOOR_PENTA})
    proj.add_stairs((-96, 0, 1248), (96, 48, 1312), steps=3, rise_dir="+z", tex=STONE_STEP)

    # =========================================================================
    # SECTOR & PLAYER START
    # =========================================================================
    proj.add_sector((0, 128, 480), name="sector_foundry", ambient=(0.16, 0.15, 0.15))
    proj.add_player_start((0, 72, -176), direction=(0, 0, 1))

    # =========================================================================
    # LIGHTING (Themed per wing for rich late-90s atmosphere)
    # =========================================================================
    # Room 1: Cool military fluorescents
    proj.add_light((0, 156, -128), value=240, color=(0.82, 0.90, 1.0))
    proj.add_light((0, 156, 64), value=220, color=(0.85, 0.92, 1.0))

    # Room 2 (Hub): Warm molten lava glow below + bright overhead industrial lamps
    proj.add_light((0, 48, 480), value=260, color=(1.0, 0.42, 0.10))
    proj.add_light((0, 272, 480), value=340, color=(1.0, 0.92, 0.80))
    proj.add_light((-288, 224, 480), value=200, color=(0.70, 0.95, 0.72))  # West slime spill
    proj.add_light((288, 224, 480), value=200, color=(1.0, 0.45, 0.45))   # East red door spill
    proj.add_light((0, 200, 720), value=220, color=(1.0, 0.88, 0.35))     # North yellow door glow

    # Room 3 (West Slime Reactor): Eerie toxic green underglow + steel overhead
    proj.add_light((-688, 36, 480), value=250, color=(0.28, 1.0, 0.25))
    proj.add_light((-688, 220, 480), value=260, color=(0.75, 0.95, 0.80))
    proj.add_light((-896, 176, 480), value=220, color=(1.0, 0.50, 0.45))  # Red key spotlight

    # Room 4 (East Tech Command): Crisp sci-fi blue & white command lights
    proj.add_light((704, 210, 320), value=260, color=(0.75, 0.88, 1.0))
    proj.add_light((704, 210, 672), value=280, color=(0.55, 0.80, 1.0))
    proj.add_light((512, 192, 480), value=200, color=(0.85, 0.90, 1.0))

    # Room 5 (SE Crimson Armory): Warm amber/crimson forge lighting
    proj.add_light((704, 184, -144), value=300, color=(1.0, 0.68, 0.38))
    proj.add_light((704, 176, 64), value=200, color=(0.65, 0.82, 1.0))
    proj.add_light((512, 160, -64), value=180, color=(1.0, 0.85, 0.55))

    # Shortcut Tunnel
    proj.add_light((336, 112, -64), value=150, color=(1.0, 0.80, 0.50))

    # Room 6 (North Pentagram Sanctum): Dramatic infernal gold & crimson cathedral lighting
    proj.add_light((0, 240, 1120), value=340, color=(1.0, 0.78, 0.42))
    proj.add_light((0, 96, 1120), value=200, color=(0.45, 0.65, 1.0))     # Quad Damage aura
    proj.add_light((-224, 200, 960), value=210, color=(1.0, 0.42, 0.25))
    proj.add_light((224, 200, 960), value=210, color=(1.0, 0.42, 0.25))
    proj.add_light((0, 224, 1344), value=240, color=(1.0, 0.38, 0.20))

    # =========================================================================
    # SOLID SLIDING DOORS & SWITCH (All centered in 32-thick wall pockets!)
    # =========================================================================
    # Door 1: Entry -> Hub (auto vertical metal blast door)
    proj.add_door(
        origin=(0, 72, 144),
        size=(128, 144, 20),
        move_dir=(0, 1, 0),
        speed=180.0,
        wait=3.5,
        trigger="auto",
        key="none",
        style="metal",
    )
    # Door 2: Hub -> West Slime Reactor (auto horizontal metal blast door)
    proj.add_door(
        origin=(-400, 72, 480),
        size=(20, 144, 128),
        move_dir=(0, 0, 1),
        speed=175.0,
        wait=3.5,
        trigger="auto",
        key="none",
        style="metal",
    )
    # Door 3: Hub -> East Tech Command (RED KEYCARD vertical blast door)
    proj.add_door(
        origin=(400, 72, 480),
        size=(20, 144, 128),
        move_dir=(0, 1, 0),
        speed=170.0,
        wait=4.0,
        trigger="auto",
        key="red",
    )
    # Door 4: East Tech Command -> SE Crimson Armory (BLUE KEYCARD sideways blast door)
    proj.add_door(
        origin=(704, 72, 176),
        size=(128, 144, 20),
        move_dir=(1, 0, 0),
        speed=165.0,
        wait=4.0,
        trigger="auto",
        key="blue",
    )
    # Door 5: Hub -> North Pentagram Sanctum (YELLOW KEYCARD grand sideways blast door)
    proj.add_door(
        origin=(0, 80, 784),
        size=(160, 160, 20),
        move_dir=(1, 0, 0),
        speed=155.0,
        wait=5.0,
        trigger="auto",
        key="yellow",
    )
    # Door 6: Armory -> Entry Shortcut Bulkhead (SWITCH-operated permanent open!)
    sw_shortcut = proj.add_switch(origin=(464, 68, 32), dist=64.0, style="use", state=0)
    proj.add_door(
        origin=(432, 72, -64),
        size=(20, 144, 128),
        move_dir=(0, 1, 0),
        speed=150.0,
        wait=0.0,
        trigger="switch",
        key="none",
        style="metal",
        switch_ref=sw_shortcut.name,
    )

    # =========================================================================
    # PICKUPS & POWERUPS (One-shot single-player respawn=0.0!)
    # =========================================================================
    # Entry Airlock gear-up
    proj.add_item((-96, 28, -96), style="shotgun", respawn=0.0)
    proj.add_item((96, 28, -96), style="shells", respawn=0.0)
    proj.add_item((-160, 28, 64), style="health", respawn=0.0)

    # Central Lava Hub: Combat Armor on center bridge + side medkits/ammo
    proj.add_item((0, 36, 480), style="armor", respawn=0.0)
    proj.add_item((-320, 28, 256), style="health", respawn=0.0)
    proj.add_item((320, 28, 256), style="shells", respawn=0.0)
    proj.add_item((-320, 28, 704), style="rocket", respawn=0.0)
    proj.add_item((320, 28, 704), style="health", respawn=0.0)

    # West Slime Reactor: RED KEYCARD on raised dais + Chainsaw + supplies
    proj.add_item((-896, 94, 480), style="key_red", respawn=0.0)
    proj.add_item((-896, 94, 416), style="chainsaw", respawn=0.0)
    proj.add_item((-896, 94, 544), style="health", respawn=0.0)
    proj.add_item((-512, 28, 256), style="shells", respawn=0.0)

    # East Tech Command: BLUE KEYCARD on upper console + supplies
    proj.add_item((704, 142, 688), style="key_blue", respawn=0.0)
    proj.add_item((512, 126, 688), style="rocket", respawn=0.0)
    proj.add_item((896, 126, 688), style="health", respawn=0.0)
    proj.add_item((512, 28, 256), style="shells", respawn=0.0)

    # SE Crimson Armory: YELLOW KEYCARD + Rocket Launcher + Megahealth + Armor!
    proj.add_item((704, 62, -144), style="key_yellow", respawn=0.0)
    proj.add_item((704, 28, -288), style="rlaunch", respawn=0.0)
    proj.add_item((896, 28, -144), style="megahealth", respawn=0.0)
    proj.add_item((512, 28, -320), style="armor", respawn=0.0)
    proj.add_item((896, 28, 48), style="rocket", respawn=0.0)

    # North Pentagram Sanctum: QUAD DAMAGE on central altar + finale supplies!
    proj.add_item((0, 68, 1120), style="quad", respawn=0.0)
    proj.add_item((-256, 28, 1120), style="megahealth", respawn=0.0)
    proj.add_item((256, 28, 1120), style="armor", respawn=0.0)
    proj.add_item((-192, 28, 896), style="rocket", respawn=0.0)
    proj.add_item((192, 28, 896), style="shells", respawn=0.0)

    # =========================================================================
    # PLACED DOOM/QUAKE ENEMIES (Tactical encounters across all 6 rooms!)
    # =========================================================================
    # Room 1 (Entry): 1 lone guard Trooper facing the airlock
    proj.add_monster((0, 72, 64), style="trooper", direction=(0, 0, -1))

    # Room 2 (Central Hub): Hovering Hell-Imp over the lava pit + 2 Troopers + 1 Berserker
    proj.add_monster((0, 152, 480), style="imp", direction=(0, 0, -1))
    proj.add_monster((-272, 72, 480), style="trooper", direction=(1, 0, -0.4))
    proj.add_monster((272, 72, 480), style="trooper", direction=(-1, 0, -0.4))
    proj.add_monster((0, 72, 688), style="berserker", direction=(0, 0, -1), ambush=True)

    # Room 3 (West Slime Reactor): Trooper on high dais + Berserker on catwalk + hovering Imp
    proj.add_monster((-896, 136, 480), style="trooper", direction=(1, 0, 0), ambush=True)
    proj.add_monster((-528, 72, 688), style="berserker", direction=(0, 0, -1), ambush=True)
    proj.add_monster((-688, 140, 480), style="imp", direction=(1, 0, 0), ambush=True)

    # Room 4 (East Tech Command): Upper-deck Trooper + floor Berserker + ceiling Imp
    proj.add_monster((704, 168, 656), style="trooper", direction=(0, 0, -1), ambush=True)
    proj.add_monster((864, 72, 320), style="berserker", direction=(-1, 0, 0.3), ambush=True)
    proj.add_monster((704, 168, 288), style="imp", direction=(-1, 0, 0), ambush=True)

    # Room 5 (SE Crimson Armory): Ambush Rocket Heavy guarding the Yellow Keycard + Trooper
    proj.add_monster((704, 72, -256), style="heavy", direction=(0, 0, 1), ambush=True)
    proj.add_monster((528, 72, -144), style="trooper", direction=(1, 0, 0.5), ambush=True)

    # Room 6 (North Pentagram Sanctum — Final Boss Arena!):
    # 2 Rocket Heavies flanking the throne + 2 swooping Hell-Imps + 1 Berserker!
    proj.add_monster((-128, 72, 1248), style="heavy", direction=(0.2, 0, -1), ambush=True)
    proj.add_monster((128, 72, 1248), style="heavy", direction=(-0.2, 0, -1), ambush=True)
    proj.add_monster((-160, 176, 1088), style="imp", direction=(0.3, 0, -1), ambush=True)
    proj.add_monster((160, 176, 1088), style="imp", direction=(-0.3, 0, -1), ambush=True)
    proj.add_monster((0, 120, 1360), style="berserker", direction=(0, 0, -1), ambush=True)

    return proj


def main() -> int:
    ap = argparse.ArgumentParser(description="Generate E1M1: The Iron Foundry (.wire + optional snapshots)")
    ap.add_argument("--out-wire", default="/tmp/e1m1_foundry/e1m1_foundry.wire")
    ap.add_argument("--snapshot-dir", default="/tmp/e1m1_foundry")
    args = ap.parse_args()

    proj = build_e1m1_foundry()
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

    if args.snapshot_dir:
        sdir = Path(args.snapshot_dir)
        sdir.mkdir(parents=True, exist_ok=True)
        snap_hub = proj.snapshot(
            sdir / "snap_hub.png",
            size=(640, 480),
            cam=((0, 160, 224), (0, 88, 640)),
            cam_zoom=2.0,
        )
        print(f"Saved hub snapshot: {snap_hub}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
