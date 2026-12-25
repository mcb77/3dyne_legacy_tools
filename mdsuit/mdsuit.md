# mdsuit — 3dyne Legacy Model & Animation Suite

`mdsuit` ("Model Suite") is the original 1999–2000 OpenGL/GLUT C toolchain written for **3dyne Legacy Engine (*Darkest Days*)** to rig hierarchical skeletons, animate joints with spline curves, attach limb submodels, project UV texture coordinates, and bake animations into the engine's runtime format.

---

## 1. End-to-End Pipeline

```
Blender 1.x (VideoScape 3DG1 .obj)
        │
        ├──► skinned     (optional UV projection → test.tc)
        │
        ▼
     boned2              (skeleton coordsys.class + spline keyframes ipokey.class)
        │  ▲
        │  └── SIGHUP IPC via .PID_of_placement ('\' key live sync)
        ▼
   placement             (attach/scale/rotate limb .obj meshes → submodel.class)
        │
     boned2 ('w' key)    (bake animation curves → moves.asc)
        │
        ▼
     mdmove              (pack moves.asc → _moves.bin + _moves.class / _moves.hobj)
        │
        ▼
   3dyne_legacy_engine   (loaded via models/<name>.d/resources.hobj)
```

### Building

Requires OpenGL, GLU, and FreeGLUT (`sudo apt install freeglut3-dev` on Debian/Ubuntu):

```bash
cmake -S 3dyne_legacy_tools -B build/tools -DCMAKE_BUILD_TYPE=RelWithDebInfo
cmake --build build/tools -j$(nproc)
```

Binaries are written to `build/tools/bin/`:
- `boned2`
- `placement`
- `skinned`
- `mdmove`

---

## 2. Tool Reference & Controls

### 2.1 `boned2` — Skeleton & Keyframe Animation Editor

Opens two GLUT windows: **`boned - model`** (3D orthographic skeleton) and **`boned - keys`** (RGB spline curve & timeline editor).

**Launch:**
```bash
cd /path/to/model_dir   # e.g. art/mdsuit/testguy1.d
/path/to/build/tools/bin/boned2 [--locked-model] [-d <discret_prefix>]
```

**Files used in working directory:**
- `coordsys.class` — joint hierarchy (`root` and child `coordsys` nodes)
- `ipokey.class` — keyframe pool (per-frame, per-bone 6-DOF spline keys)
- `frame_base`, `frame_current`, `frames_active` — active/editable animation layers
- `frame.for_placement_only.asc` — written on `\` for live preview in `placement`
- `moves.asc` — exported on `w` for packing with `mdmove`

#### `boned - model` Window

| Input | Action |
| --- | --- |
| `1` / `2` / `3` | Switch view: **FRONT** / **LEFT** / **TOP** |
| `←` / `→` | Cycle selected bone (`Current Coordsys`) |
| Right-click | Pick a bone directly in the viewport |
| Left-drag | Rotate selected bone (**latitude / longitude**) at nearest keyframe |
| Hold `Space` + Left-drag | Rotate selected bone (**yaw**) at nearest keyframe |
| Middle-drag | Move selected bone's origin (**X / Y**) at nearest keyframe |
| Hold `Space` + Middle-drag | Move selected bone's origin (**Z**) at nearest keyframe |
| `c` | Create a new **child** bone under the current bone |
| `p` | Insert a new **parent** bone above the current bone |
| `\` | Save classes, bake `frame.for_placement_only.asc`, and send `SIGHUP` to `placement` |
| `w` | Bake & export all animations to `moves.asc` |
| `Esc` | Save `coordsys.class` + `ipokey.class` and exit |

#### `boned - keys` Window

Curves are color-coded: **Red** = latitude, **Green** = yaw, **Blue** = longitude.
Timeline markers: **Orange** = current time, **Yellow** = nearest key, **Cyan** = loop start, **Blue** = loop stop, **Green vertical line** = slave key.

| Input | Action |
| --- | --- |
| Left-drag | Scrub `current time` |
| Hold `d` or `s` + Left-drag | Move nearest keyframe in time |
| `←` / `→` | Jump `current time` to previous / next keyframe |
| `(` / `)` | Step playback backward / forward by `0.02` (wraps between start/stop) |
| `,` / `.` | Set loop **start** / **stop** time to `current time` |
| `k` | Insert new keyframe at `current time` for current bone & frame |
| `m` | Insert a **slave** keyframe linked to the nearest master key |
| `q` | Delete nearest keyframe |
| `s` | Snap `current time` to nearest keyframe |
| Hold `r` / `g` / `b` + Middle-drag | Edit **latitude (R)** / **yaw (G)** / **longitude (B)** of nearest key |
| Hold `r`/`g`/`b` + `h` / `v` / `l` | Set curve tangent on left/right side of nearest key (**horizontal** / **vertical** / **linear**) |

---

### 2.2 `placement` — Limb Submodel Placement & Preview Editor

Displays the skeleton overlaid with wireframe VideoScape (`3DG1`) submodels attached to each joint. Writes its PID to `.PID_of_placement` and reloads `coordsys` + baked frames live whenever `boned2` sends `SIGHUP` (via `\`).

**Launch:**
```bash
cd /path/to/model_dir
/path/to/build/tools/bin/placement -c coordsys.class -f frame.for_placement_only.asc -s submodel.class
```

#### `placement - model` Window

| Input | Action |
| --- | --- |
| `1` / `2` / `3` | Switch view: **FRONT** / **LEFT** / **TOP** |
| `←` / `→` | Step animation frame backward / forward |
| Right-click | Pick a submodel (or bone) directly in the viewport |
| Hold `s` + Left-drag | Scale selected submodel |
| Hold `d` + Left-drag (or Middle-drag) | Translate selected submodel origin |
| Hold `f` + Left-drag | Rotate selected submodel (hold `Space` for third axis) |
| `w` | Save `submodel.class` |
| `Esc` | Save `submodel.class` and exit |

---

### 2.3 `skinned` — UV Texture Projection & Skinning Editor

Opens two GLUT windows: **`skinned - model`** (3D shaded mesh) and **`skinned - texture`** (2D UV layout over TGA texture). Expects `./vsc.obj`, `./skin.tga`, and `./test.tc` in the current working directory (matching e.g. `3dyne_legacy_artwork/models/rocket1.d/submodel.d/`).

**Launch:**
```bash
cd /path/to/submodel.d   # containing vsc.obj and skin.tga
/path/to/build/tools/bin/skinned
```

#### `skinned - model` Window

| Input | Action |
| --- | --- |
| Right-click | Open GLUT menu: **load model** (`./vsc.obj`), **load texture** (`./skin.tga`), **load texcoords** (`./test.tc`), **save texcoords** (`./test.tc`), **quit** |
| Middle-drag | Rotate 3D model view |
| Left-click | Toggle face selection (and auto-project initial UVs if missing) |
| `d` | Deselect all faces |
| `r` | Reset UV projection on all selected faces |
| `x` / `z`, `c` / `v`, `b` / `n` | Rotate model by ±90° around X / Y / Z |
| `o` | Reset model rotation to `(0, 0, 0)` |

#### `skinned - texture` Window

| Input | Action |
| --- | --- |
| Left-click | Select UV vertex (hold `Shift` to add/toggle multi-selection) |
| Middle-drag | Move selected UV vertices |
| `a` | Invert UV vertex selection on selected faces |

---

### 2.4 `mdmove` — Animation Binary Packer

CLI tool (`move/move.c`) that reads `moves.asc` from the current directory and writes:
- `_moves.bin` — packed 32-bit float arrays (`step_num * 6` floats per track: `x, y, z, lat, lon, yaw`)
- `_moves.class` — class metadata indexing each `move` name, `ofs`, `step_num`, and `param_num` (6)

For the newer engine `.hobj` format, replace leading `class` with `obj` (or rename to `_moves.hobj`).

---

## 3. Notes on `testguy1`

`testguy1` (`3dyne_legacy_artwork/models/testguy1.d/` and original source in `3dyne_1996-2002/art/mdsuit/testguy1.d/`) is the 1999–2000 prototype humanoid character built with this exact pipeline:

- **Mesh origin:** Individual body-part meshes (`torso.obj`, `hip.obj`, `left/right_upper/lower_arm.obj`, `left/right_upper/lower_leg.obj`) modeled in **Blender 1.x** (Nov–Dec 1998, `.blend` sources in `3dyne_1996-2002/art/blender/`, including `torso1.blend`–`torso6.blend` and `head1.blend`–`head4fine.blend`) and exported in VideoScape `3DG1` format. No head submodel was attached in `testguy1.d/submodel.hobj`.
- **Skeleton (`coordsys.hobj`):** 16 joints — `root` → `lumber` → `neck` → `head`, left/right `shoulder` → `elbow` → `wrist`, and left/right `hip_joint` → `knee_joint` → `ankle_joint`.
- **Animations (`_moves.hobj` + `_moves.bin`):** 64-step baked tracks at `16 ms/step`, split into independent layers:
  - `base_frame.*` (all 16 joints)
  - `run1_lower_part.*` (`root`, hips, knees — note original typo `run1_lower_part.right_knee_join`)
  - `run1_upper_part.*` (shoulders, elbows)
- **Legacy schema differences vs `rocket1.d`:**
  - `testguy1.d/resources.hobj` used `"vsc_path"` instead of `"path_vsc"` and omitted `"path_tc"`.
  - `testguy1.d/submodel.hobj` omitted `"res_gltex"`.
  - The revived engine (`res_submd.cpp`, `dd1_cl/cl_model.cpp`, `g_model.cpp`) now handles all three automatically with planar UVs and fallback texturing.
- **Testing `testguy1` in-game:**
  1. Launch `dd` and enter a map.
  2. Press `b` (`adddummy`) to spawn a bot.
  3. Open the console (`` ` ``) and run `let cl_testguy 1` (`let cl_testguy 0` switches back to Smileys).

---

## 4. 2026 x86_64 Revival Notes

Changes made to get `mdsuit` running cleanly on modern 64-bit Linux:
1. **Legacy `class` / `obj` compatibility (`gs_upi/lib_hobj.c`):** `ReadClass` and `ReadClassRecursive` now accept both `"obj"` (2000+ `.hobj`) and `"class"` (1999 `.class`) tokens so `boned2` and `placement` can open original `art/mdsuit/` directories untouched.
2. **64-bit OpenGL selection fix (`boned2/modelwin.c`, `placement/modelwin.c`):** Replaced `glLoadName((int)ptr)` (which truncated 64-bit pointers to 32-bit on x86_64 and crashed on right-click) with a 1-based `PickRegister()` / `PickResolve()` lookup table.
3. **`boned2` live-sync fix (`boned2/modelwin.c`):** Removed an uninitialized `hobj_t *root` dereference in `WriteModelDKeyList()` so pressing `\` cleanly syncs `boned2` → `placement` via `SIGHUP`.
