# pywired — Python Level Authoring & Inspection Toolkit for 3dyne `wired2`

Zero-dependency Python library and CLI for building, editing, validating, and headlessly rendering `.wire` levels.

## Quick CLI Usage

Run from `3dyne_legacy_tools` (or with `PYTHONPATH=3dyne_legacy_tools`):

```bash
# List available texture categories / textures in 3dyne_legacy_artwork
python3 -m pywired textures --categories
python3 -m pywired textures --category metal

# Inspect & validate an existing .wire project
python3 -m pywired inspect /path/to/level.wire
python3 -m pywired validate /path/to/level.wire

# Render a headless 2x2 composite PNG (XZ + XY + 3D Textured + 3D Wireframe)
python3 -m pywired snapshot /path/to/level.wire --out /tmp/preview.png
python3 -m pywired snapshot /path/to/level.wire --out /tmp/preview.png --cam 0 64 -200 0 64 200
```

## Programmatic Level Authoring

```python
from pywired import WireProject, Opening, TextureCatalog, default_artwork_dir

proj = WireProject()

# Build a watertight room with a doorway in the +Z wall
proj.add_room(
    (-256, 0, -256), (256, 192, 256),
    wall_thick=16,
    floor_tex="stone/stone1_1",
    wall_tex="wall/wall1_8",
    ceil_tex="metal/metal13_1",
    openings=[Opening("+z", -64, 0, 64, 128)],
)
proj.add_cylinder(0, 0, radius=32, y_min=0, y_max=192, sides=8, tex="metal/metal60_1")
proj.add_stairs((-256, 0, -256), (-128, 64, -128), steps=8, rise_dir="+z", tex="stone/stone1_1")
proj.add_player_start((0, 32, -160), direction=(0, 0, 1))
proj.add_light((0, 160, 0), value=250, color=(1.0, 0.9, 0.75))
proj.add_sector((0, 96, 0), ambient=(0.15, 0.15, 0.15))

report = proj.validate(TextureCatalog(default_artwork_dir()))
assert report.ok, report.errors

proj.save("/tmp/my_arena/my_arena.wire")
proj.snapshot("/tmp/my_arena_preview.png")
```

## Co-Editing with `wired2`

Keep your `.wire` open in `wired2` and press **`Ctrl+R`** (or *File → Reload*) after regenerating or modifying the level from Python.

## Roerich-Bryce 2026 Skybox & Distant Terrain Generator (`roerich_sky.py`)

Generates seamless 512×512 6-face cubemaps (`lt, ft, rt, bk, up, dn`) and matching 3D `sky_mesh` `.obj` mountain bowls:

```bash
# Fast panorama preview
python3 3dyne_legacy_tools/pywired/roerich_sky.py \
  --preset bryce4_dark --preview-only --preview /tmp/preview.png

# Full 512x512 cubemap + atmosphere.json + Roerich-painted 3D sky_mesh .obj
python3 3dyne_legacy_tools/pywired/roerich_sky.py \
  --preset roerich_shambhala \
  --out-dir 3dyne_legacy_artwork/sky/roerich_shambhala \
  --export-sky-mesh 3dyne_legacy_artwork/models/static/horizon_roerich_shambhala.obj

# Available presets (each emits sky/<preset>/atmosphere.json for proj.apply_atmosphere()):
#   bryce4_dark, bryce4_bright, bryce_eclipse,
#   roerich_monolith, roerich_phobos, roerich_dawn,
#   roerich_tibet, roerich_end, roerich_shambhala, roerich_storm
# Terrain style overrides (--terrain-style):
#   monolith | roerich_massif | himalaya | obelisk_plain

# Rebuild panoramic outpost with any unified atmosphere preset:
PYTHONPATH=3dyne_legacy_tools python3 3dyne_legacy_tools/pywired/examples/shambhala_ridge.py \
  --atmosphere roerich_shambhala
```
