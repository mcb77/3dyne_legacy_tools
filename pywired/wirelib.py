"""Core .wire level project reader, writer, procedural builder, and validator."""

from __future__ import annotations

import json
import math
import os
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from .hobj import HObj, HPair, load_hobj, save_hobj, tokenize_hobj
from .textures import TextureCatalog

# Brush contents (Customize.hh)
BRUSH_SOLID = 16
BRUSH_LIQUID = 8
BRUSH_DECO = 6
BRUSH_LOCAL = 4
BRUSH_SUBSTRUCT = 5

# Surface contents (Customize.hh)
SURF_OPEN = 1
SURF_CLOSE = 2
SURF_TEXTURE = 4
SURF_WINDOW = 8
SURF_SF_CLOSE = 16
SURF_SUBSTRUCT = 32
SURF_DEFAULT = SURF_CLOSE | SURF_TEXTURE

ON_EPSILON = 0.01
BASE_POLY_EXTENT = 32768.0

Vec2 = Tuple[float, float]
Vec3 = Tuple[float, float, float]


def _default_workspace_root() -> Path:
    # pywired lives in <workspace>/3dyne_legacy_tools/pywired
    return Path(__file__).resolve().parents[2]


def default_artwork_dir() -> Path:
    return _default_workspace_root() / "3dyne_legacy_artwork"


def default_cdb_path() -> Path:
    return _default_workspace_root() / "3dyne_legacy_tools" / ".gsconf.cdb"


def default_wired_bin() -> Path:
    return _default_workspace_root() / "build" / "tools" / "bin" / "wired"


def load_atmosphere(preset: str, artwork_dir: Optional[Path] = None) -> Dict[str, Any]:
    """Load unified world-atmosphere metadata for a skybox preset.

    Reads `<artwork_dir>/sky/<preset>/atmosphere.json` when present, or falls
    back to computing it directly from `pywired.roerich_sky.PALETTES[preset]`.
    """
    art = Path(artwork_dir) if artwork_dir is not None else default_artwork_dir()
    json_path = art / "sky" / preset / "atmosphere.json"
    if json_path.is_file():
        with open(json_path, "r", encoding="utf-8") as f:
            return json.load(f)
    from .roerich_sky import PALETTES, compute_atmosphere_dict
    if preset not in PALETTES:
        raise FileNotFoundError(
            f"Atmosphere preset '{preset}' not found at {json_path} and not in roerich_sky.PALETTES"
        )
    return compute_atmosphere_dict(preset, PALETTES[preset])


def _fmt_num(val: float) -> str:
    if abs(val - round(val)) < 1e-6:
        return str(int(round(val)))
    return f"{val:.6f}"


def _v_dot(a: Vec3, b: Vec3) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _v_sub(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _v_add(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _v_scale(s: float, v: Vec3) -> Vec3:
    return (s * v[0], s * v[1], s * v[2])


def _v_cross(a: Vec3, b: Vec3) -> Vec3:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _v_len(v: Vec3) -> float:
    return math.sqrt(_v_dot(v, v))


def _v_norm(v: Vec3) -> Vec3:
    l = _v_len(v)
    if l < 1e-12:
        raise ValueError(f"Zero-length vector: {v}")
    return (v[0] / l, v[1] / l, v[2] / l)


def _base_polygon_for_plane(norm: Vec3, dist: float) -> List[Vec3]:
    ax, ay, az = abs(norm[0]), abs(norm[1]), abs(norm[2])
    if ax >= ay and ax >= az:
        vup: Vec3 = (0.0, 0.0, 1.0)
    elif ay >= ax and ay >= az:
        vup = (0.0, 0.0, 1.0)
    else:
        vup = (1.0, 0.0, 0.0)
    d = _v_dot(vup, norm)
    vup = _v_norm(_v_sub(vup, _v_scale(d, norm)))
    org = _v_scale(dist, norm)
    vright = _v_cross(norm, vup)
    vup = _v_scale(BASE_POLY_EXTENT, vup)
    vright = _v_scale(BASE_POLY_EXTENT, vright)
    return [
        _v_sub(_v_sub(org, vright), vup),
        _v_add(_v_sub(org, vright), vup),
        _v_add(_v_add(org, vright), vup),
        _v_sub(_v_add(org, vright), vup),
    ]


def _clip_polygon_by_plane(poly: List[Vec3], norm: Vec3, dist: float) -> Optional[List[Vec3]]:
    dists = [_v_dot(p, norm) - dist for p in poly]
    sides = [1 if d > ON_EPSILON else (-1 if d < -ON_EPSILON else 0) for d in dists]
    has_back = any(s == -1 for s in sides)
    has_front = any(s == 1 for s in sides)
    if not has_back:
        return None
    if not has_front:
        return poly

    n = len(poly)
    out: List[Vec3] = []
    for i in range(n):
        p0 = poly[i]
        s0 = sides[i]
        if s0 == 0:
            out.append(p0)
            continue
        if s0 == -1:
            out.append(p0)
        nxt = (i + 1) % n
        s1 = sides[nxt]
        if s1 == 0 or s1 == s0:
            continue
        p1 = poly[nxt]
        t = dists[i] / (dists[i] - dists[nxt])
        pt = []
        for j in range(3):
            if norm[j] == 1.0:
                pt.append(dist)
            elif norm[j] == -1.0:
                pt.append(-dist)
            else:
                pt.append(p0[j] + t * (p1[j] - p0[j]))
        out.append((pt[0], pt[1], pt[2]))
    return out if len(out) >= 3 else None


@dataclass
class TexDef:
    ident: str = "default"
    rotate: float = 0.0
    scale: Vec2 = (1.0, 1.0)
    shift: Vec2 = (0.0, 0.0)


@dataclass
class Face:
    norm: Vec3
    dist: float
    texdef: TexDef = field(default_factory=TexDef)
    contents: int = SURF_DEFAULT
    id: Optional[int] = None


@dataclass
class Brush:
    faces: List[Face]
    contents: int = BRUSH_SOLID
    id: Optional[int] = None

    def compute_polygons(self) -> List[Optional[List[Vec3]]]:
        polys: List[Optional[List[Vec3]]] = [
            _base_polygon_for_plane(f.norm, f.dist) for f in self.faces
        ]
        for i, f in enumerate(self.faces):
            poly = polys[i]
            for j, cf in enumerate(self.faces):
                if i == j or poly is None:
                    continue
                poly = _clip_polygon_by_plane(poly, cf.norm, cf.dist)
            polys[i] = poly
        return polys

    def compute_bounds(self) -> Optional[Tuple[Vec3, Vec3]]:
        mn = [1e18, 1e18, 1e18]
        mx = [-1e18, -1e18, -1e18]
        any_pt = False
        for poly in self.compute_polygons():
            if not poly:
                continue
            for p in poly:
                any_pt = True
                for k in range(3):
                    if p[k] < mn[k]:
                        mn[k] = p[k]
                    if p[k] > mx[k]:
                        mx[k] = p[k]
        if not any_pt:
            return None
        return ((mn[0], mn[1], mn[2]), (mx[0], mx[1], mx[2]))

    def contains_point(self, pt: Vec3, eps: float = ON_EPSILON) -> bool:
        return all(_v_dot(pt, f.norm) - f.dist < -eps for f in self.faces)


@dataclass
class Archetype:
    type: str
    pairs: List[HPair] = field(default_factory=list)
    id: Optional[int] = None
    name: Optional[str] = None

    def get_value(self, key: str, default: Optional[str] = None) -> Optional[str]:
        for p in self.pairs:
            if p.key == key:
                return p.value
        return default

    def set_pair(self, ptype: str, key: str, value: str) -> None:
        for p in self.pairs:
            if p.key == key:
                p.type = ptype
                p.value = value
                return
        self.pairs.append(HPair(ptype, key, value))

    def origin(self) -> Optional[Vec3]:
        raw = self.get_value("origin")
        if not raw:
            return None
        parts = raw.split()
        if len(parts) != 3:
            return None
        return (float(parts[0]), float(parts[1]), float(parts[2]))


@dataclass
class CSurface:
    upointnum: int
    vpointnum: int
    ctrl_points: Dict[Tuple[int, int], Vec3]
    ident: str = "default"
    shift: Vec2 = (0.0, 0.0)
    scale: Vec2 = (1.0, 1.0)
    vecs: Tuple[Vec2, Vec2, Vec2] = ((64.0, 0.0), (64.0, 64.0), (0.0, 64.0))
    id: Optional[int] = None
    name: Optional[str] = None

    def to_hobj(self, obj_name: str) -> HObj:
        node = HObj("csurface", obj_name)
        for (u, v), pt in sorted(self.ctrl_points.items()):
            node.pairs.append(HPair("vec3d", f"u{u}_v{v}", f"{pt[0]:.6f} {pt[1]:.6f} {pt[2]:.6f}"))
        node.pairs.append(HPair("vec2d", "scale", f"{self.scale[0]:.6f} {self.scale[1]:.6f}"))
        node.pairs.append(HPair("vec2d", "vec2", f"{self.vecs[2][0]:.6f} {self.vecs[2][1]:.6f}"))
        node.pairs.append(HPair("vec2d", "vec1", f"{self.vecs[1][0]:.6f} {self.vecs[1][1]:.6f}"))
        node.pairs.append(HPair("vec2d", "vec0", f"{self.vecs[0][0]:.6f} {self.vecs[0][1]:.6f}"))
        node.pairs.append(HPair("vec2d", "shift", f"{self.shift[0]:.6f} {self.shift[1]:.6f}"))
        node.pairs.append(HPair("string", "ident", self.ident))
        node.pairs.append(HPair("int", "vpointnum", str(self.vpointnum)))
        node.pairs.append(HPair("int", "upointnum", str(self.upointnum)))
        return node

    @classmethod
    def from_hobj(cls, node: HObj) -> "CSurface":
        up = int(node.get_value("upointnum", "3") or 3)
        vp = int(node.get_value("vpointnum", "3") or 3)
        pts: Dict[Tuple[int, int], Vec3] = {}
        for p in node.pairs:
            if p.key.startswith("u") and "_v" in p.key:
                us, vs = p.key[1:].split("_v", 1)
                coords = [float(x) for x in p.value.split()]
                if len(coords) == 3:
                    pts[(int(us), int(vs))] = (coords[0], coords[1], coords[2])

        def _v2(key: str, default: Vec2) -> Vec2:
            raw = node.get_value(key)
            if not raw:
                return default
            c = [float(x) for x in raw.split()]
            return (c[0], c[1]) if len(c) == 2 else default

        obj_id = int(node.name[1:]) if node.name.startswith("#") and node.name[1:].isdigit() else None
        return cls(
            upointnum=up,
            vpointnum=vp,
            ctrl_points=pts,
            ident=node.get_value("ident", "default") or "default",
            shift=_v2("shift", (0.0, 0.0)),
            scale=_v2("scale", (1.0, 1.0)),
            vecs=(_v2("vec0", (64.0, 0.0)), _v2("vec1", (64.0, 64.0)), _v2("vec2", (0.0, 64.0))),
            id=obj_id,
            name=node.name,
        )


@dataclass
class CPoly:
    raw: HObj


@dataclass
class Opening:
    """Rectangular opening punched through one face of a room."""

    wall: str  # "-x", "+x", "-z", "+z", "-y", "+y"
    u0: float  # along first tangent axis (X for +/-z,+/-y; Z for +/-x)
    v0: float  # along second tangent axis (Y for walls; Z for floor/ceil)
    u1: float
    v1: float


@dataclass
class ValidationReport:
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return len(self.errors) == 0


def _split_rect_around_holes(
    u_min: float,
    v_min: float,
    u_max: float,
    v_max: float,
    holes: List[Tuple[float, float, float, float]],
) -> List[Tuple[float, float, float, float]]:
    """Subtract axis-aligned 2D holes from a rectangle, returning non-overlapping rectangles."""
    rects = [(u_min, v_min, u_max, v_max)]
    for hu0, hv0, hu1, hv1 in holes:
        hu0, hu1 = min(hu0, hu1), max(hu0, hu1)
        hv0, hv1 = min(hv0, hv1), max(hv0, hv1)
        next_rects: List[Tuple[float, float, float, float]] = []
        for ru0, rv0, ru1, rv1 in rects:
            iu0 = max(ru0, hu0)
            iv0 = max(rv0, hv0)
            iu1 = min(ru1, hu1)
            iv1 = min(rv1, hv1)
            if iu0 >= iu1 or iv0 >= iv1:
                next_rects.append((ru0, rv0, ru1, rv1))
                continue
            # Left strip
            if ru0 < iu0:
                next_rects.append((ru0, rv0, iu0, rv1))
            # Right strip
            if iu1 < ru1:
                next_rects.append((iu1, rv0, ru1, rv1))
            # Bottom strip (between iu0 and iu1)
            if rv0 < iv0:
                next_rects.append((iu0, rv0, iu1, iv0))
            # Top strip (between iu0 and iu1)
            if iv1 < rv1:
                next_rects.append((iu0, iv1, iu1, rv1))
        rects = next_rects
    return rects


class WireProject:
    """In-memory representation of a wired2 level project (.wire + .d/)."""

    def __init__(self, next_free_id: int = 1):
        self.next_free_id: int = next_free_id
        self.brushes: List[Brush] = []
        self.archetypes: List[Archetype] = []
        self.csurfaces: List[CSurface] = []
        self.cpolys: List[CPoly] = []
        self.wire_path: Optional[Path] = None
        self.prodir: Optional[str] = None
        self.outdir: Optional[str] = None

    def alloc_id(self) -> int:
        val = self.next_free_id
        self.next_free_id += 1
        return val

    def register_id(self, val: Optional[int]) -> None:
        if val is not None and val >= self.next_free_id:
            self.next_free_id = val + 1

    def ensure_ids(self) -> None:
        for b in self.brushes:
            self.register_id(b.id)
            for f in b.faces:
                self.register_id(f.id)
        for a in self.archetypes:
            self.register_id(a.id)
            if a.name and a.name.startswith("#") and a.name[1:].isdigit():
                self.register_id(int(a.name[1:]))
        for cs in self.csurfaces:
            self.register_id(cs.id)

        for b in self.brushes:
            if b.id is None:
                b.id = self.alloc_id()
            for f in b.faces:
                if f.id is None:
                    f.id = self.alloc_id()
        for a in self.archetypes:
            if a.id is None:
                if a.name and a.name.startswith("#") and a.name[1:].isdigit():
                    a.id = int(a.name[1:])
                else:
                    a.id = self.alloc_id()
            if not a.name:
                a.name = f"#{a.id}"
            a.set_pair("STRING", "type", a.type)
            if a.get_value("name") is None:
                a.set_pair("STRING", "name", a.name)
        for cs in self.csurfaces:
            if cs.id is None:
                cs.id = self.alloc_id()
            if not cs.name:
                cs.name = f"#{cs.id}"

    # ------------------------------------------------------------------
    # Architectural / brush builders
    # ------------------------------------------------------------------

    def add_brush(
        self,
        faces: List[Face],
        contents: int = BRUSH_SOLID,
        brush_id: Optional[int] = None,
    ) -> Brush:
        b = Brush(faces=faces, contents=contents, id=brush_id)
        self.brushes.append(b)
        return b

    def add_box(
        self,
        bmin: Vec3,
        bmax: Vec3,
        tex: str = "default",
        contents: int = BRUSH_SOLID,
        surf_contents: Optional[int] = None,
        face_tex: Optional[Dict[str, str]] = None,
        tex_scale: Vec2 = (1.0, 1.0),
        tex_shift: Vec2 = (0.0, 0.0),
        tex_rotate: float = 0.0,
    ) -> Brush:
        x0, y0, z0 = min(bmin[0], bmax[0]), min(bmin[1], bmax[1]), min(bmin[2], bmax[2])
        x1, y1, z1 = max(bmin[0], bmax[0]), max(bmin[1], bmax[1]), max(bmin[2], bmax[2])
        if x1 - x0 <= 0 or y1 - y0 <= 0 or z1 - z0 <= 0:
            raise ValueError(f"Degenerate box: min={bmin}, max={bmax}")

        if surf_contents is None:
            if contents == BRUSH_LIQUID:
                surf_contents = SURF_OPEN | SURF_TEXTURE | SURF_WINDOW
            elif contents == BRUSH_LOCAL:
                surf_contents = SURF_OPEN
            elif contents == BRUSH_SUBSTRUCT:
                surf_contents = SURF_CLOSE | SURF_TEXTURE | SURF_SUBSTRUCT
            else:
                surf_contents = SURF_DEFAULT

        ft = face_tex or {}
        plane_specs: List[Tuple[str, Vec3, float]] = [
            ("+x", (1.0, 0.0, 0.0), x1),
            ("-x", (-1.0, 0.0, 0.0), -x0),
            ("+y", (0.0, 1.0, 0.0), y1),
            ("-y", (0.0, -1.0, 0.0), -y0),
            ("+z", (0.0, 0.0, 1.0), z1),
            ("-z", (0.0, 0.0, -1.0), -z0),
        ]
        faces = [
            Face(
                norm=norm,
                dist=dist,
                texdef=TexDef(
                    ident=ft.get(key, tex),
                    rotate=tex_rotate,
                    scale=tex_scale,
                    shift=tex_shift,
                ),
                contents=surf_contents,
            )
            for key, norm, dist in plane_specs
        ]
        return self.add_brush(faces, contents=contents)

    def add_meshtile_box(
        self,
        bmin: Vec3,
        bmax: Vec3,
        tex: str,
        *,
        meshtile_faces: Optional[Sequence[str]] = None,
        tex_scale: Vec2 = (1.0, 1.0),
        tex_shift: Vec2 = (0.0, 0.0),
        tex_rotate: float = 0.0,
    ) -> Brush:
        """Add a BRUSH_SUBSTRUCT (c5) meshtile brush.

        Only faces listed in `meshtile_faces` (e.g. ('+x',)) receive SURF_SUBSTRUCT (32)
        so `meshtile1` generates 3D relief geometry solely on visible faces. If omitted,
        all 6 faces receive SURF_SUBSTRUCT.
        """
        x0, y0, z0 = min(bmin[0], bmax[0]), min(bmin[1], bmax[1]), min(bmin[2], bmax[2])
        x1, y1, z1 = max(bmin[0], bmax[0]), max(bmin[1], bmax[1]), max(bmin[2], bmax[2])
        if x1 - x0 <= 0 or y1 - y0 <= 0 or z1 - z0 <= 0:
            raise ValueError(f"Degenerate meshtile box: min={bmin}, max={bmax}")

        mt_set = set(meshtile_faces) if meshtile_faces is not None else {"+x", "-x", "+y", "-y", "+z", "-z"}
        plane_specs: List[Tuple[str, Vec3, float]] = [
            ("+x", (1.0, 0.0, 0.0), x1),
            ("-x", (-1.0, 0.0, 0.0), -x0),
            ("+y", (0.0, 1.0, 0.0), y1),
            ("-y", (0.0, -1.0, 0.0), -y0),
            ("+z", (0.0, 0.0, 1.0), z1),
            ("-z", (0.0, 0.0, -1.0), -z0),
        ]
        faces = [
            Face(
                norm=norm,
                dist=dist,
                texdef=TexDef(ident=tex, rotate=tex_rotate, scale=tex_scale, shift=tex_shift),
                contents=(SURF_CLOSE | SURF_TEXTURE | SURF_SUBSTRUCT) if key in mt_set else SURF_DEFAULT,
            )
            for key, norm, dist in plane_specs
        ]
        return self.add_brush(faces, contents=BRUSH_SUBSTRUCT)

    def add_meshtile_panel(
        self,
        wall_face: str,
        wall_coord: float,
        u_range: Tuple[float, float],
        v_range: Tuple[float, float],
        tex: str,
        *,
        depth: float = 8.0,
        frame_width: float = 4.0,
        frame_tex: str = "metal/metal11_3",
        tex_scale: Vec2 = (1.0, 1.0),
        tex_shift: Optional[Vec2] = None,
    ) -> Brush:
        """Mount a framed 3D relief meshtile panel proud of an axial wall.

        `wall_face` is the outward normal into the room: '+x', '-x', '+z', or '-z'.
        For '+x'/'-x', u_range is Z and v_range is Y.
        For '+z'/'-z', u_range is X and v_range is Y.
        When `tex_shift` is None, automatically aligns the tile grid to `(u0, v0)`.
        Adds perimeter solid trim strips so the recessed relief panel is watertight from all angles.
        """
        u0, u1 = min(u_range), max(u_range)
        v0, v1 = min(v_range), max(v_range)
        fw = float(frame_width)
        d = float(depth)
        sh = tex_shift if tex_shift is not None else (float(u0), float(v0))

        if wall_face == "+x":
            x0, x1 = wall_coord, wall_coord + d
            mt = self.add_meshtile_box((x0, v0, u0), (x1, v1, u1), tex, meshtile_faces=("+x",), tex_scale=tex_scale, tex_shift=sh)
            if fw > 0:
                self.add_box((x0, v0 - fw, u0 - fw), (x1, v0, u1 + fw), tex=frame_tex)
                self.add_box((x0, v1, u0 - fw), (x1, v1 + fw, u1 + fw), tex=frame_tex)
                self.add_box((x0, v0, u0 - fw), (x1, v1, u0), tex=frame_tex)
                self.add_box((x0, v0, u1), (x1, v1, u1 + fw), tex=frame_tex)
            return mt
        elif wall_face == "-x":
            x0, x1 = wall_coord - d, wall_coord
            mt = self.add_meshtile_box((x0, v0, u0), (x1, v1, u1), tex, meshtile_faces=("-x",), tex_scale=tex_scale, tex_shift=sh)
            if fw > 0:
                self.add_box((x0, v0 - fw, u0 - fw), (x1, v0, u1 + fw), tex=frame_tex)
                self.add_box((x0, v1, u0 - fw), (x1, v1 + fw, u1 + fw), tex=frame_tex)
                self.add_box((x0, v0, u0 - fw), (x1, v1, u0), tex=frame_tex)
                self.add_box((x0, v0, u1), (x1, v1, u1 + fw), tex=frame_tex)
            return mt
        elif wall_face == "+z":
            z0, z1 = wall_coord, wall_coord + d
            mt = self.add_meshtile_box((u0, v0, z0), (u1, v1, z1), tex, meshtile_faces=("+z",), tex_scale=tex_scale, tex_shift=sh)
            if fw > 0:
                self.add_box((u0 - fw, v0 - fw, z0), (u1 + fw, v0, z1), tex=frame_tex)
                self.add_box((u0 - fw, v1, z0), (u1 + fw, v1 + fw, z1), tex=frame_tex)
                self.add_box((u0 - fw, v0, z0), (u0, v1, z1), tex=frame_tex)
                self.add_box((u1, v0, z0), (u1 + fw, v1, z1), tex=frame_tex)
            return mt
        elif wall_face == "-z":
            z0, z1 = wall_coord - d, wall_coord
            mt = self.add_meshtile_box((u0, v0, z0), (u1, v1, z1), tex, meshtile_faces=("-z",), tex_scale=tex_scale, tex_shift=sh)
            if fw > 0:
                self.add_box((u0 - fw, v0 - fw, z0), (u1 + fw, v0, z1), tex=frame_tex)
                self.add_box((u0 - fw, v1, z0), (u1 + fw, v1 + fw, z1), tex=frame_tex)
                self.add_box((u0 - fw, v0, z0), (u0, v1, z1), tex=frame_tex)
                self.add_box((u1, v0, z0), (u1 + fw, v1, z1), tex=frame_tex)
            return mt
        else:
            raise ValueError(f"Unsupported wall_face '{wall_face}' (expected '+x', '-x', '+z', '-z')")

    def add_prism(
        self,
        points_xz: Sequence[Vec2],
        y_min: float,
        y_max: float,
        tex: str = "default",
        top_tex: Optional[str] = None,
        bottom_tex: Optional[str] = None,
        contents: int = BRUSH_SOLID,
        surf_contents: int = SURF_DEFAULT,
    ) -> Brush:
        """Extrude a convex 2D polygon in XZ vertically over [y_min, y_max]."""
        if len(points_xz) < 3:
            raise ValueError("Prism requires at least 3 XZ vertices")
        y0, y1 = min(y_min, y_max), max(y_min, y_max)
        cx = sum(p[0] for p in points_xz) / len(points_xz)
        cz = sum(p[1] for p in points_xz) / len(points_xz)

        faces: List[Face] = [
            Face((0.0, 1.0, 0.0), y1, TexDef(top_tex or tex), surf_contents),
            Face((0.0, -1.0, 0.0), -y0, TexDef(bottom_tex or tex), surf_contents),
        ]
        n = len(points_xz)
        for i in range(n):
            ax, az = points_xz[i]
            bx, bz = points_xz[(i + 1) % n]
            dx, dz = bx - ax, bz - az
            l = math.hypot(dx, dz)
            if l < 1e-6:
                continue
            nx, nz = dz / l, -dx / l
            # Ensure normal points outward (away from centroid)
            if (cx - ax) * nx + (cz - az) * nz > 0:
                nx, nz = -nx, -nz
            dist = ax * nx + az * nz
            faces.append(Face((nx, 0.0, nz), dist, TexDef(tex), surf_contents))
        return self.add_brush(faces, contents=contents)

    def add_cylinder(
        self,
        cx: float,
        cz: float,
        radius: float,
        y_min: float,
        y_max: float,
        sides: int = 8,
        tex: str = "default",
        top_tex: Optional[str] = None,
        bottom_tex: Optional[str] = None,
        contents: int = BRUSH_SOLID,
        angle_offset_deg: float = 0.0,
    ) -> Brush:
        pts: List[Vec2] = []
        off = math.radians(angle_offset_deg)
        for i in range(sides):
            ang = off + 2.0 * math.pi * i / sides
            pts.append((cx + radius * math.cos(ang), cz + radius * math.sin(ang)))
        return self.add_prism(pts, y_min, y_max, tex=tex, top_tex=top_tex, bottom_tex=bottom_tex, contents=contents)

    def add_wedge(
        self,
        bmin: Vec3,
        bmax: Vec3,
        rise_dir: str = "+z",
        tex: str = "default",
        slope_tex: Optional[str] = None,
        contents: int = BRUSH_SOLID,
        surf_contents: int = SURF_DEFAULT,
    ) -> Brush:
        """Create a 5-plane solid ramp rising from y0 to y1 along rise_dir ('+x','-x','+z','-z')."""
        x0, y0, z0 = min(bmin[0], bmax[0]), min(bmin[1], bmax[1]), min(bmin[2], bmax[2])
        x1, y1, z1 = max(bmin[0], bmax[0]), max(bmin[1], bmax[1]), max(bmin[2], bmax[2])
        dx, dy, dz = x1 - x0, y1 - y0, z1 - z0
        faces: List[Face] = [Face((0.0, -1.0, 0.0), -y0, TexDef(tex), surf_contents)]

        if rise_dir == "+z":
            faces.append(Face((1.0, 0.0, 0.0), x1, TexDef(tex), surf_contents))
            faces.append(Face((-1.0, 0.0, 0.0), -x0, TexDef(tex), surf_contents))
            faces.append(Face((0.0, 0.0, 1.0), z1, TexDef(tex), surf_contents))
            n = _v_norm((0.0, dz, -dy))
            d = _v_dot(n, (x0, y0, z0))
            faces.append(Face(n, d, TexDef(slope_tex or tex), surf_contents))
        elif rise_dir == "-z":
            faces.append(Face((1.0, 0.0, 0.0), x1, TexDef(tex), surf_contents))
            faces.append(Face((-1.0, 0.0, 0.0), -x0, TexDef(tex), surf_contents))
            faces.append(Face((0.0, 0.0, -1.0), -z0, TexDef(tex), surf_contents))
            n = _v_norm((0.0, dz, dy))
            d = _v_dot(n, (x0, y0, z1))
            faces.append(Face(n, d, TexDef(slope_tex or tex), surf_contents))
        elif rise_dir == "+x":
            faces.append(Face((0.0, 0.0, 1.0), z1, TexDef(tex), surf_contents))
            faces.append(Face((0.0, 0.0, -1.0), -z0, TexDef(tex), surf_contents))
            faces.append(Face((1.0, 0.0, 0.0), x1, TexDef(tex), surf_contents))
            n = _v_norm((-dy, dx, 0.0))
            d = _v_dot(n, (x0, y0, z0))
            faces.append(Face(n, d, TexDef(slope_tex or tex), surf_contents))
        elif rise_dir == "-x":
            faces.append(Face((0.0, 0.0, 1.0), z1, TexDef(tex), surf_contents))
            faces.append(Face((0.0, 0.0, -1.0), -z0, TexDef(tex), surf_contents))
            faces.append(Face((-1.0, 0.0, 0.0), -x0, TexDef(tex), surf_contents))
            n = _v_norm((dy, dx, 0.0))
            d = _v_dot(n, (x1, y0, z0))
            faces.append(Face(n, d, TexDef(slope_tex or tex), surf_contents))
        else:
            raise ValueError(f"Invalid rise_dir '{rise_dir}', expected +x/-x/+z/-z")
        return self.add_brush(faces, contents=contents)

    def add_stairs(
        self,
        bmin: Vec3,
        bmax: Vec3,
        steps: int,
        rise_dir: str = "+z",
        tex: str = "default",
        top_tex: Optional[str] = None,
        contents: int = BRUSH_SOLID,
    ) -> List[Brush]:
        """Build a flight of solid convex stair steps rising along rise_dir."""
        x0, y0, z0 = min(bmin[0], bmax[0]), min(bmin[1], bmax[1]), min(bmin[2], bmax[2])
        x1, y1, z1 = max(bmin[0], bmax[0]), max(bmin[1], bmax[1]), max(bmin[2], bmax[2])
        if steps < 1:
            raise ValueError("steps must be >= 1")
        out: List[Brush] = []
        ft = {"+y": top_tex} if top_tex else None
        for i in range(steps):
            sy1 = y0 + (y1 - y0) * (i + 1) / steps
            if rise_dir == "+z":
                sz0 = z0 + (z1 - z0) * i / steps
                sz1 = z0 + (z1 - z0) * (i + 1) / steps
                out.append(self.add_box((x0, y0, sz0), (x1, sy1, sz1), tex=tex, face_tex=ft, contents=contents))
            elif rise_dir == "-z":
                sz1 = z1 - (z1 - z0) * i / steps
                sz0 = z1 - (z1 - z0) * (i + 1) / steps
                out.append(self.add_box((x0, y0, sz0), (x1, sy1, sz1), tex=tex, face_tex=ft, contents=contents))
            elif rise_dir == "+x":
                sx0 = x0 + (x1 - x0) * i / steps
                sx1 = x0 + (x1 - x0) * (i + 1) / steps
                out.append(self.add_box((sx0, y0, z0), (sx1, sy1, z1), tex=tex, face_tex=ft, contents=contents))
            elif rise_dir == "-x":
                sx1 = x1 - (x1 - x0) * i / steps
                sx0 = x1 - (x1 - x0) * (i + 1) / steps
                out.append(self.add_box((sx0, y0, z0), (sx1, sy1, z1), tex=tex, face_tex=ft, contents=contents))
            else:
                raise ValueError(f"Invalid rise_dir '{rise_dir}'")
        return out

    def add_room(
        self,
        interior_min: Vec3,
        interior_max: Vec3,
        wall_thick: float = 16.0,
        floor_tex: str = "default",
        wall_tex: str = "default",
        ceil_tex: str = "default",
        openings: Optional[Sequence[Opening]] = None,
        trim_tex: Optional[str] = None,
    ) -> List[Brush]:
        """Build a watertight 6-sided room with optional rectangular openings in any wall/floor/ceil.

        Opening coordinates are in world space along the wall's tangent axes:
          - wall '-x' or '+x': u = Z, v = Y
          - wall '-z' or '+z': u = X, v = Y
          - wall '-y' or '+y': u = X, v = Z
        """
        x0, y0, z0 = interior_min
        x1, y1, z1 = interior_max
        t = wall_thick
        by_wall: Dict[str, List[Tuple[float, float, float, float]]] = {
            "-x": [], "+x": [], "-z": [], "+z": [], "-y": [], "+y": []
        }
        for op in openings or []:
            if op.wall not in by_wall:
                raise ValueError(f"Unknown wall '{op.wall}'")
            by_wall[op.wall].append((op.u0, op.v0, op.u1, op.v1))

        created: List[Brush] = []
        edge_tex = trim_tex or wall_tex

        # Floor (-y): spans outer X/Z [x0-t, x1+t] x [z0-t, z1+t]
        for ru0, rv0, ru1, rv1 in _split_rect_around_holes(x0 - t, z0 - t, x1 + t, z1 + t, by_wall["-y"]):
            created.append(self.add_box((ru0, y0 - t, rv0), (ru1, y0, rv1), tex=floor_tex))

        # Ceiling (+y)
        for ru0, rv0, ru1, rv1 in _split_rect_around_holes(x0 - t, z0 - t, x1 + t, z1 + t, by_wall["+y"]):
            created.append(self.add_box((ru0, y1, rv0), (ru1, y1 + t, rv1), tex=ceil_tex))

        # -Z wall (spans outer X [x0-t, x1+t], interior Y [y0, y1])
        for ru0, rv0, ru1, rv1 in _split_rect_around_holes(x0 - t, y0, x1 + t, y1, by_wall["-z"]):
            created.append(
                self.add_box((ru0, rv0, z0 - t), (ru1, rv1, z0), tex=edge_tex, face_tex={"+z": wall_tex, "-z": wall_tex})
            )

        # +Z wall
        for ru0, rv0, ru1, rv1 in _split_rect_around_holes(x0 - t, y0, x1 + t, y1, by_wall["+z"]):
            created.append(
                self.add_box((ru0, rv0, z1), (ru1, rv1, z1 + t), tex=edge_tex, face_tex={"+z": wall_tex, "-z": wall_tex})
            )

        # -X wall (spans interior Z [z0, z1], interior Y [y0, y1])
        for ru0, rv0, ru1, rv1 in _split_rect_around_holes(z0, y0, z1, y1, by_wall["-x"]):
            created.append(
                self.add_box((x0 - t, rv0, ru0), (x0, rv1, ru1), tex=edge_tex, face_tex={"+x": wall_tex, "-x": wall_tex})
            )

        # +X wall
        for ru0, rv0, ru1, rv1 in _split_rect_around_holes(z0, y0, z1, y1, by_wall["+x"]):
            created.append(
                self.add_box((x1, rv0, ru0), (x1 + t, rv1, ru1), tex=edge_tex, face_tex={"+x": wall_tex, "-x": wall_tex})
            )

        return created

    # ------------------------------------------------------------------
    # Archetype helpers
    # ------------------------------------------------------------------

    def add_archetype(
        self,
        arche_type: str,
        origin: Vec3,
        extra_pairs: Optional[Sequence[Tuple[str, str, str]]] = None,
        arche_id: Optional[int] = None,
    ) -> Archetype:
        pairs = [
            HPair("STRING", "type", arche_type),
            HPair("VEC3D", "origin", f"{origin[0]:.3f} {origin[1]:.3f} {origin[2]:.3f}"),
        ]
        for ptype, key, val in extra_pairs or []:
            pairs.append(HPair(ptype, key, val))
        a = Archetype(type=arche_type, pairs=pairs, id=arche_id)
        self.archetypes.append(a)
        return a

    def add_player_start(self, origin: Vec3, direction: Vec3 = (0.0, 0.0, 1.0)) -> Archetype:
        """Add a canonical pos_player spawn.

        Note: The engine's player bounding box spans rel_min.y = -64 to rel_max.y = +16,
        so `origin.y` is eye height and must be at least `floor_y + 68` (e.g. `floor_y + 72`)
        to avoid spawning embedded in the floor.
        """
        d = _v_norm(direction)
        return self.add_archetype(
            "pos_player",
            origin,
            [("VEC3D", "dir", f"{d[0]:.3f} {d[1]:.3f} {d[2]:.3f}")],
        )

    def add_item(
        self,
        origin: Vec3,
        style: str = "health",
        respawn: Optional[float] = None,
    ) -> Archetype:
        """Add a pickup/powerup item archetype.

        Supported styles:
          health, megahealth, armor, quad, shells, rocket, rlaunch, shotgun,
          chainsaw, key_red, key_blue, key_yellow.
        Set respawn=0.0 for one-shot single-player pickups, or positive seconds
        for arena respawn (omit to use engine defaults per item type).
        """
        pairs: List[Tuple[str, str, str]] = [("STRING", "style", style)]
        if respawn is not None:
            pairs.append(("FLOAT", "respawn", f"{respawn:.2f}"))
        return self.add_archetype("item", origin, pairs)

    def add_switch(
        self,
        origin: Vec3,
        dist: float = 48.0,
        style: str = "use",
        state: int = 0,
        arche_id: Optional[int] = None,
    ) -> Archetype:
        """Add an interactive switch archetype (usable as a door or light trigger).

        Returns the created Archetype (pass its `.name` as `switch_ref` to `add_door`).
        """
        a = self.add_archetype(
            "switch",
            origin,
            [
                ("FLOAT", "dist", f"{dist:.2f}"),
                ("STRING", "style", style),
                ("INT", "state", str(int(state))),
            ],
            arche_id=arche_id,
        )
        if a.id is None:
            a.id = self.alloc_id()
            a.name = f"#{a.id}"
        return a

    def add_door(
        self,
        origin: Vec3,
        size: Vec3 = (128.0, 128.0, 24.0),
        move_dir: Vec3 = (0.0, 1.0, 0.0),
        move_dist: Optional[float] = None,
        speed: float = 180.0,
        wait: float = 3.5,
        trigger: str = "auto",
        key: str = "none",
        style: Optional[str] = None,
        switch_ref: Optional[str] = None,
    ) -> Archetype:
        """Add a solid sliding door archetype.

        - `origin`: closed center of the door slab.
        - `size`: full extents `(width, height, thickness)`.
        - `move_dir`: slide direction (default `(0, 1, 0)` slides up; `(1, 0, 0)` slides sideways).
        - `trigger`: `'auto'` (proximity/use), `'use'` (use key), or `'switch'` (linked `switch_ref`).
        - `key`: `'none'`, `'red'`, `'blue'`, or `'yellow'`.
        - `style`: `'metal'`, `'red'`, `'blue'`, `'yellow'` (defaults to key color or `'metal'`).
        """
        d = _v_norm(move_dir)
        pairs: List[Tuple[str, str, str]] = [
            ("VEC3D", "size", f"{size[0]:.3f} {size[1]:.3f} {size[2]:.3f}"),
            ("VEC3D", "move_dir", f"{d[0]:.3f} {d[1]:.3f} {d[2]:.3f}"),
            ("FLOAT", "speed", f"{speed:.2f}"),
            ("FLOAT", "wait", f"{wait:.2f}"),
            ("STRING", "trigger", trigger),
            ("STRING", "key", key),
        ]
        if move_dist is not None:
            pairs.append(("FLOAT", "move_dist", f"{move_dist:.2f}"))
        if style is not None:
            pairs.append(("STRING", "style", style))
        if switch_ref is not None:
            pairs.append(("CLSREF", "switch", switch_ref))
        return self.add_archetype("door", origin, pairs)

    def add_monster(
        self,
        origin: Vec3,
        style: str = "trooper",
        direction: Vec3 = (0.0, 0.0, 1.0),
        ambush: bool = False,
    ) -> Archetype:
        """Add a placed Doom/Quake enemy monster spawn.

        Supported styles:
          - 'trooper':   Armored guard with shotgun (85 HP)
          - 'berserker': Fast crimson psycho with chainsaw (125 HP)
          - 'heavy':     Hulking rocket juggernaut (240 HP)
          - 'imp':       Hovering horned hell-fiend firing fireballs (110 HP)

        Note: Grounded monsters have rel_min.y = -64 (use floor_y + 72);
        flying 'imp' uses origin as its hover center.
        """
        d = _v_norm(direction)
        pairs: List[Tuple[str, str, str]] = [
            ("STRING", "style", style),
            ("VEC3D", "dir", f"{d[0]:.3f} {d[1]:.3f} {d[2]:.3f}"),
        ]
        if ambush:
            pairs.append(("INT", "ambush", "1"))
        return self.add_archetype("monster", origin, pairs)

    def add_light(
        self,
        origin: Vec3,
        value: float = 150.0,
        color: Vec3 = (1.0, 1.0, 1.0),
        style: str = "default",
    ) -> Archetype:
        return self.add_archetype(
            "light",
            origin,
            [
                ("FLOAT", "value", f"{value:.2f}"),
                ("VEC3D", "color", f"{color[0]:.3f} {color[1]:.3f} {color[2]:.3f}"),
                ("STRING", "style", style),
            ],
        )

    def add_spotlight(
        self,
        origin: Vec3,
        direction: Vec3 = (0.0, -1.0, 0.0),
        value: float = 300.0,
        angle: float = 45.0,
        falloff: float = 0.8,
        color: Vec3 = (1.0, 0.9, 0.8),
        style: str = "default",
    ) -> Archetype:
        return self.add_archetype(
            "spotlight",
            origin,
            [
                ("VEC3D", "direction", f"{direction[0]:.3f} {direction[1]:.3f} {direction[2]:.3f}"),
                ("FLOAT", "value", f"{value:.2f}"),
                ("FLOAT", "angle", f"{angle:.2f}"),
                ("FLOAT", "falloff", f"{falloff:.3f}"),
                ("VEC3D", "color", f"{color[0]:.3f} {color[1]:.3f} {color[2]:.3f}"),
                ("STRING", "style", style),
            ],
        )

    def add_sector(
        self,
        origin: Vec3,
        name: str = "sector0",
        ambient: Vec3 = (0.15, 0.15, 0.15),
        fog: Vec3 = (0.0, 0.0, 0.0),
        fog_dense: float = 0.0,
        sky: Optional[str] = None,
        gloom: Optional[float] = None,
        gloom_dist: Optional[float] = None,
        mist: Optional[float] = None,
        mist_dist: Optional[float] = None,
        mist_color: Optional[Vec3] = None,
        mist_height: Optional[float] = None,
        sky_light_dir: Optional[Vec3] = None,
        sky_light_color: Optional[Vec3] = None,
        horizon_color: Optional[Vec3] = None,
        horizon_dist: Optional[float] = None,
    ) -> Archetype:
        pairs = [
            ("STRING", "name", name),
            ("VEC3D", "ambient", f"{ambient[0]:.3f} {ambient[1]:.3f} {ambient[2]:.3f}"),
            ("VEC3D", "fog", f"{fog[0]:.3f} {fog[1]:.3f} {fog[2]:.3f}"),
            ("FLOAT", "fog_dense", f"{fog_dense:.3f}"),
        ]
        if sky:
            pairs.append(("STRING", "sky", sky))
        if gloom is not None:
            pairs.append(("FLOAT", "gloom", f"{gloom:.3f}"))
        if gloom_dist is not None:
            pairs.append(("FLOAT", "gloom_dist", f"{gloom_dist:.1f}"))
        if mist is not None:
            pairs.append(("FLOAT", "mist", f"{mist:.3f}"))
        if mist_dist is not None:
            pairs.append(("FLOAT", "mist_dist", f"{mist_dist:.1f}"))
        if mist_color is not None:
            pairs.append(("VEC3D", "mist_color", f"{mist_color[0]:.3f} {mist_color[1]:.3f} {mist_color[2]:.3f}"))
        if mist_height is not None:
            pairs.append(("FLOAT", "mist_height", f"{mist_height:.1f}"))
        if sky_light_dir is not None:
            pairs.append(("VEC3D", "sky_light_dir", f"{sky_light_dir[0]:.4f} {sky_light_dir[1]:.4f} {sky_light_dir[2]:.4f}"))
        if sky_light_color is not None:
            pairs.append(("VEC3D", "sky_light_color", f"{sky_light_color[0]:.3f} {sky_light_color[1]:.3f} {sky_light_color[2]:.3f}"))
        if horizon_color is not None:
            pairs.append(("VEC3D", "horizon_color", f"{horizon_color[0]:.3f} {horizon_color[1]:.3f} {horizon_color[2]:.3f}"))
        if horizon_dist is not None:
            pairs.append(("FLOAT", "horizon_dist", f"{horizon_dist:.1f}"))
        return self.add_archetype("sector", origin, pairs)

    def apply_atmosphere(
        self,
        preset: str,
        origin: Vec3 = (0.0, 128.0, 0.0),
        name: str = "sector0",
        artwork_dir: Optional[Path] = None,
        add_sky_mesh: bool = True,
        sky_mesh: Optional[str] = None,
        sky_mesh_origin: Vec3 = (0.0, 0.0, 0.0),
        gloom: Optional[float] = 0.0,
        gloom_dist: Optional[float] = 4000.0,
        ambient_scale: float = 1.0,
        sky_light_scale: float = 1.0,
        mist_scale: float = 1.0,
        **sector_overrides: Any,
    ) -> Archetype:
        """Apply a unified Roerich-Bryce world atmosphere preset in one call.

        Loads `<artwork_dir>/sky/<preset>/atmosphere.json` (which already accounts
        for 3dyne's +180 deg sky_matrix yaw offset) and emits the synced `sector`
        archetype (sky, ambient, directional sky_light_dir/color, outdoor mist,
        horizon_color/dist) plus optional matching 3D `sky_mesh`.
        """
        meta = load_atmosphere(preset, artwork_dir=artwork_dir)
        amb = tuple(float(c) * ambient_scale for c in meta["ambient"])
        sl_dir = tuple(float(c) for c in meta["sky_light_dir"])
        sl_col = tuple(float(c) * sky_light_scale for c in meta["sky_light_color"])
        m_col = tuple(float(c) for c in meta["mist_color"])
        h_col = tuple(float(c) for c in meta["horizon_color"])

        kwargs: Dict[str, Any] = dict(
            name=name,
            ambient=amb,
            sky=str(meta.get("sky", preset)),
            gloom=gloom,
            gloom_dist=gloom_dist,
            mist=float(meta.get("mist", 0.72)) * mist_scale,
            mist_dist=float(meta.get("mist_dist", 4400.0)),
            mist_color=m_col,
            mist_height=float(meta.get("mist_height", 620.0)),
            sky_light_dir=sl_dir,
            sky_light_color=sl_col,
            horizon_color=h_col,
            horizon_dist=float(meta.get("horizon_dist", 14000.0)),
        )
        kwargs.update(sector_overrides)
        sec = self.add_sector(origin, **kwargs)

        eff_mesh = sky_mesh if sky_mesh is not None else meta.get("sky_mesh")
        if add_sky_mesh and eff_mesh:
            self.add_sky_mesh(str(eff_mesh), origin=sky_mesh_origin)
        return sec

    def add_psys(self, origin: Vec3, style: str = "fire2") -> Archetype:
        return self.add_archetype("psys", origin, [("STRING", "style", style)])

    def add_static_mesh(
        self,
        model: str,
        origin: Vec3,
        angles: Vec3 = (0.0, 0.0, 0.0),
        scale: Vec3 = (1.0, 1.0, 1.0),
        collision: str = "bbox",
        cast_shadows: bool = True,
        receive_sky_light: bool = False,
        emissive: bool = False,
        material: Optional[str] = None,
    ) -> Archetype:
        """Place a static 3D environment model (.obj under artwork/models/static/).

        Compiled by meshtile1 into _glmesh_meshtile.bin, vertex-lit (and optional
        shadow-casting) by shapelight, rendered via the shape/shader PVS pipeline,
        and added to blockmap according to `collision` ('none', 'bbox', 'tri_prism').
        """
        pairs = [
            ("STRING", "model", model),
            ("VEC3D", "angles", f"{angles[0]:.3f} {angles[1]:.3f} {angles[2]:.3f}"),
            ("VEC3D", "scale", f"{scale[0]:.3f} {scale[1]:.3f} {scale[2]:.3f}"),
            ("STRING", "collision", collision),
            ("INT", "cast_shadows", "1" if cast_shadows else "0"),
            ("INT", "receive_sky_light", "1" if receive_sky_light else "0"),
            ("INT", "emissive", "1" if emissive else "0"),
        ]
        if material:
            pairs.append(("STRING", "material", material))
        return self.add_archetype("static_mesh", origin, pairs)

    def add_sky_mesh(
        self,
        model: str,
        origin: Vec3 = (0.0, 0.0, 0.0),
        angles: Vec3 = (0.0, 0.0, 0.0),
        scale: Vec3 = (1.0, 1.0, 1.0),
        material: Optional[str] = None,
    ) -> Archetype:
        """Place a distant 3D skybox backdrop model (.obj under artwork/models/static/).

        Rendered after the skybox cube and before sky_mask/world geometry with its
        own depth pass, giving full 3D parallax for distant crater mountains & ridges
        outside the playable BSP hull.
        """
        pairs = [
            ("STRING", "model", model),
            ("VEC3D", "angles", f"{angles[0]:.3f} {angles[1]:.3f} {angles[2]:.3f}"),
            ("VEC3D", "scale", f"{scale[0]:.3f} {scale[1]:.3f} {scale[2]:.3f}"),
        ]
        if material:
            pairs.append(("STRING", "material", material))
        return self.add_archetype("sky_mesh", origin, pairs)

    # ------------------------------------------------------------------
    # Curved Surface (csurf) builders
    # ------------------------------------------------------------------

    def add_csurface(
        self,
        grid: Sequence[Sequence[Vec3]],
        tex: str = "default",
        *,
        u_texels: Optional[float] = None,
        v_texels: Optional[float] = None,
        shift: Vec2 = (0.0, 0.0),
        scale: Vec2 = (1.0, 1.0),
        flip: bool = False,
    ) -> CSurface:
        """Add a Bezier CSurface from an MxN grid of control points grid[u][v].

        Note on 3dyne lib_bezier + shapelight orientation:
        EvalBezierSurfaceVec3d evaluates (u, v) transposed relative to SetSurfaceCtrlPoint,
        so shapelight's lit/front normal (and engine collision front) is +(dP/du x dP/dv).
        Pass flip=True to reverse the U direction and invert the front normal.
        """
        rows = [list(row) for row in grid]
        if flip:
            rows.reverse()
        up = len(rows)
        vp = len(rows[0]) if up else 0
        if up < 2 or vp < 2 or any(len(r) != vp for r in rows):
            raise ValueError("CSurface grid must be a rectangular MxN array with M,N >= 2")

        # Estimate world arc length along U and V for 1:1 texel scaling when omitted
        if u_texels is None:
            u_lens = [
                sum(_v_len(_v_sub(rows[u + 1][v], rows[u][v])) for u in range(up - 1))
                for v in range(vp)
            ]
            u_texels = max(16.0, max(u_lens))
        if v_texels is None:
            v_lens = [
                sum(_v_len(_v_sub(rows[u][v + 1], rows[u][v])) for v in range(vp - 1))
                for u in range(up)
            ]
            v_texels = max(16.0, max(v_lens))

        ctrl_points: Dict[Tuple[int, int], Vec3] = {}
        for u in range(up):
            for v in range(vp):
                p = rows[u][v]
                ctrl_points[(u, v)] = (float(p[0]), float(p[1]), float(p[2]))

        cs_id = self.alloc_id()
        cs = CSurface(
            upointnum=up,
            vpointnum=vp,
            ctrl_points=ctrl_points,
            ident=tex,
            shift=shift,
            scale=scale,
            vecs=((u_texels, 0.0), (u_texels, v_texels), (0.0, v_texels)),
            id=cs_id,
            name=f"#{cs_id}",
        )
        self.csurfaces.append(cs)
        return cs

    def add_curved_wall(
        self,
        p0: Tuple[float, float],
        p1: Tuple[float, float],
        p2: Tuple[float, float],
        y_min: float,
        y_max: float,
        *,
        tex: str = "default",
        u_texels: Optional[float] = None,
        v_texels: Optional[float] = None,
        shift: Vec2 = (0.0, 0.0),
        flip: bool = False,
    ) -> CSurface:
        """Add a vertical quadratic Bezier wall extruded from y_min to y_max.

        p0, p1, p2 are (x, z) points defining the horizontal Bezier curve.
        """
        y_mid = 0.5 * (y_min + y_max)
        ys = (y_min, y_mid, y_max)
        xzs = (p0, p1, p2)
        grid = [[(x, y, z) for y in ys] for (x, z) in xzs]
        return self.add_csurface(grid, tex=tex, u_texels=u_texels, v_texels=v_texels, shift=shift, flip=flip)

    def add_curved_pillar(
        self,
        cx: float,
        cz: float,
        radius: float,
        y_min: float,
        y_max: float,
        *,
        tex: str = "default",
        u_texels_per_quarter: Optional[float] = None,
        v_texels: Optional[float] = None,
        tile_width: Optional[int] = None,
        shadow_core: bool = True,
        core_tex: Optional[str] = None,
    ) -> List[CSurface]:
        """Add a smooth circular pillar built from 4 C1-continuous 90-degree Bezier patches.

        Automatically snaps the total circumference UV span to an exact integer multiple of
        the texture's pixel width (detected from artwork TGA or `tile_width`) so the texture
        wraps seamlessly all 360 degrees around the cylinder with zero seams.
        Optionally inserts an internal solid core brush so shapelight casts floor shadows.
        """
        r = float(radius)
        # Sweep u clockwise in XZ (+X -> -Z -> -X -> +Z) with v upward (+Y)
        # so front normal +(dP/du x dP/dv) points radially outward.
        quarters = [
            ((cx + r, cz), (cx + r, cz - r), (cx, cz - r)),
            ((cx, cz - r), (cx - r, cz - r), (cx - r, cz)),
            ((cx - r, cz), (cx - r, cz + r), (cx, cz + r)),
            ((cx, cz + r), (cx + r, cz + r), (cx + r, cz)),
        ]
        if u_texels_per_quarter is not None:
            arc_len = float(u_texels_per_quarter)
        else:
            tw = tile_width
            if tw is None:
                tga_path = default_artwork_dir() / "textures" / f"{tex}.tga"
                if tga_path.is_file():
                    hdr = tga_path.read_bytes()[:18]
                    if len(hdr) >= 14:
                        w = int.from_bytes(hdr[12:14], "little")
                        if w > 0:
                            tw = w
            circumference = 2.0 * math.pi * r
            if tw and tw > 0:
                tiles = max(1, int(round(circumference / float(tw))))
                circumference = float(tiles * tw)
            arc_len = 0.25 * circumference

        out: List[CSurface] = []
        for idx, (p0, p1, p2) in enumerate(quarters):
            out.append(
                self.add_curved_wall(
                    p0, p1, p2, y_min, y_max,
                    tex=tex,
                    u_texels=arc_len,
                    v_texels=v_texels if v_texels is not None else (y_max - y_min),
                    shift=(idx * arc_len, 0.0),
                )
            )
        if shadow_core and r > 8.0:
            cr = r * 0.55
            self.add_box(
                (cx - cr, y_min + 1.0, cz - cr),
                (cx + cr, y_max - 1.0, cz + cr),
                tex=core_tex or tex,
            )
        return out

    def add_cpoly(
        self,
        edges: Sequence[Tuple[Vec3, Optional[Vec3]]],
        norm: Vec3,
        tex: str = "default",
        *,
        rotate: float = 0.0,
        scale: Vec2 = (1.0, 1.0),
        shift: Vec2 = (0.0, 0.0),
    ) -> CPoly:
        """Add a planar curved-edge face (cpoly / cface).

        `edges` is a closed ring of `(start_pt, mid_ctrl_pt)` entries:
          - If `mid_ctrl_pt` is None, the edge to the next corner is straight (midpoint auto-filled).
          - Otherwise `start_pt -> mid_ctrl_pt -> next_start_pt` is a quadratic Bezier edge
            matching csurf tessellation vertex-for-vertex at every r_lod.

        Automatically enforces CW winding viewed from `+norm` as required by Trify_ClipEar.
        """
        n = _v_norm(norm)
        edgenum = len(edges)
        if edgenum < 3:
            raise ValueError("CPoly requires at least 3 edges")

        pts: List[Vec3] = []
        for i in range(edgenum):
            p0 = tuple(float(c) for c in edges[i][0])
            p2 = tuple(float(c) for c in edges[(i + 1) % edgenum][0])
            mid = edges[i][1]
            if mid is None:
                p1 = (0.5 * (p0[0] + p2[0]), 0.5 * (p0[1] + p2[1]), 0.5 * (p0[2] + p2[2]))
            else:
                p1 = tuple(float(c) for c in mid)
            pts.append(p0)
            pts.append(p1)

        # Sample boundary points along quadratic Bezier edges to compute signed area against n
        sampled: List[Vec3] = []
        for i in range(0, len(pts), 2):
            p0 = pts[i]
            p1 = pts[i + 1]
            p2 = pts[(i + 2) % len(pts)]
            sampled.append(p0)
            # Midpoint of quadratic Bezier at t = 0.5
            sampled.append((
                0.25 * p0[0] + 0.5 * p1[0] + 0.25 * p2[0],
                0.25 * p0[1] + 0.5 * p1[1] + 0.25 * p2[1],
                0.25 * p0[2] + 0.5 * p1[2] + 0.25 * p2[2],
            ))
        ref = sampled[0]
        area2 = 0.0
        for i in range(1, len(sampled) - 1):
            e1 = _v_sub(sampled[i], ref)
            e2 = _v_sub(sampled[i + 1], ref)
            area2 += _v_dot(n, _v_cross(e1, e2))

        # Trify_ClipEar requires CCW viewed from +n (signed area > 0)
        if area2 < 0.0:
            # Reverse ring while keeping even indices as corners and odd indices as edge midpoints
            rev_pts: List[Vec3] = []
            for i in range(edgenum):
                # Walk backwards from corner 0 -> corner N-1 -> ...
                c_idx = (edgenum - i) % edgenum
                prev_c_idx = (c_idx - 1) % edgenum
                rev_pts.append(pts[c_idx * 2])
                rev_pts.append(pts[prev_c_idx * 2 + 1])
            pts = rev_pts

        dist = _v_dot(n, pts[0])
        mn = [min(p[k] for p in pts) - 1.0 for k in range(3)]
        mx = [max(p[k] for p in pts) + 1.0 for k in range(3)]

        cp_id = self.alloc_id()
        node = HObj("cpoly", f"#{cp_id}")
        node.pairs.append(HPair("int", "edgenum", str(edgenum)))
        node.pairs.append(HPair("int", "pointnum", str(len(pts))))
        for i, p in enumerate(pts):
            node.pairs.append(HPair("vec3d", f"u{i}_v0", f"{p[0]:.6f} {p[1]:.6f} {p[2]:.6f}"))
        node.pairs.append(HPair("string", "ident", tex))
        node.pairs.append(HPair("float", "rotate", f"{rotate:.6f}"))
        node.pairs.append(HPair("vec2d", "scale", f"{scale[0]:.6f} {scale[1]:.6f}"))
        node.pairs.append(HPair("vec2d", "shift", f"{shift[0]:.6f} {shift[1]:.6f}"))
        node.pairs.append(HPair("vec3d", "norm", f"{n[0]:.6f} {n[1]:.6f} {n[2]:.6f}"))
        node.pairs.append(HPair("float", "dist", f"{dist:.6f}"))
        node.pairs.append(HPair("vec3d", "min", f"{mn[0]:.6f} {mn[1]:.6f} {mn[2]:.6f}"))
        node.pairs.append(HPair("vec3d", "max", f"{mx[0]:.6f} {mx[1]:.6f} {mx[2]:.6f}"))

        cp = CPoly(raw=node)
        self.cpolys.append(cp)
        return cp

    def add_arch_soffit(
        self,
        center: Vec3,
        span: float,
        rise: float,
        depth: float,
        *,
        axis: str = "z",
        tex: str = "default",
        cap_ends: bool = False,
        cap_tex: Optional[str] = None,
        flip: bool = False,
    ) -> List[CSurface]:
        """Add a 180-degree semicircular arch soffit (two C1-continuous 90-degree Bezier patches).

        center is (cx, spring_y, cz): the center at the arch springing line.
        The arch curves upward by `rise` above spring_y across total horizontal `span`,
        and extends `depth` along `axis` ('z' or 'x'). Front normal points inward/downward.
        If `cap_ends=True`, also adds matching curved-edge `cpoly` spandrel faces closing
        the front and back arch corners up to `(spring_y + rise)`.
        """
        cx, cy, cz = float(center[0]), float(center[1]), float(center[2])
        rx = 0.5 * float(span)
        hd = 0.5 * float(depth)
        rise = float(rise)
        arc_len = 0.5 * math.pi * 0.5 * (rx + rise)

        out: List[CSurface] = []
        if axis == "z":
            zs = (cz - hd, cz, cz + hd)
            # Sweep u left-to-right (-X -> top -> +X) with v along +Z so +(du x dv) points inward/downward
            arcs = [
                ((cx - rx, cy), (cx - rx, cy + rise), (cx, cy + rise)),
                ((cx, cy + rise), (cx + rx, cy + rise), (cx + rx, cy)),
            ]
            for a0, a1, a2 in arcs:
                grid = [[(x, y, z) for z in zs] for (x, y) in (a0, a1, a2)]
                out.append(self.add_csurface(grid, tex=tex, u_texels=arc_len, v_texels=depth, flip=flip))
            if cap_ends:
                ctex = cap_tex or tex
                for z_end, nz in ((cz - hd, -1.0), (cz + hd, 1.0)):
                    # Left spandrel: (cx-rx, cy) --arc--> (cx, cy+rise) --straight--> (cx-rx, cy+rise)
                    self.add_cpoly(
                        [
                            ((cx - rx, cy, z_end), (cx - rx, cy + rise, z_end)),
                            ((cx, cy + rise, z_end), None),
                            ((cx - rx, cy + rise, z_end), None),
                        ],
                        norm=(0.0, 0.0, nz),
                        tex=ctex,
                    )
                    # Right spandrel: (cx, cy+rise) --arc--> (cx+rx, cy) --straight--> (cx+rx, cy+rise)
                    self.add_cpoly(
                        [
                            ((cx, cy + rise, z_end), (cx + rx, cy + rise, z_end)),
                            ((cx + rx, cy, z_end), None),
                            ((cx + rx, cy + rise, z_end), None),
                        ],
                        norm=(0.0, 0.0, nz),
                        tex=ctex,
                    )
        elif axis == "x":
            xs = (cx - hd, cx, cx + hd)
            # Sweep u (+Z -> top -> -Z) with v along +X so +(du x dv) points inward/downward
            arcs = [
                ((cz + rx, cy), (cz + rx, cy + rise), (cz, cy + rise)),
                ((cz, cy + rise), (cz - rx, cy + rise), (cz - rx, cy)),
            ]
            for a0, a1, a2 in arcs:
                grid = [[(x, y, z) for x in xs] for (z, y) in (a0, a1, a2)]
                out.append(self.add_csurface(grid, tex=tex, u_texels=arc_len, v_texels=depth, flip=flip))
            if cap_ends:
                ctex = cap_tex or tex
                for x_end, nx in ((cx - hd, -1.0), (cx + hd, 1.0)):
                    self.add_cpoly(
                        [
                            ((x_end, cy, cz + rx), (x_end, cy + rise, cz + rx)),
                            ((x_end, cy + rise, cz), None),
                            ((x_end, cy + rise, cz + rx), None),
                        ],
                        norm=(nx, 0.0, 0.0),
                        tex=ctex,
                    )
                    self.add_cpoly(
                        [
                            ((x_end, cy + rise, cz), (x_end, cy + rise, cz - rx)),
                            ((x_end, cy, cz - rx), None),
                            ((x_end, cy + rise, cz - rx), None),
                        ],
                        norm=(nx, 0.0, 0.0),
                        tex=ctex,
                    )
        else:
            raise ValueError(f"Unsupported arch axis '{axis}' (expected 'x' or 'z')")
        return out

    def add_curved_bridge(
        self,
        start: Vec3,
        end: Vec3,
        width: float,
        arch_height: float,
        *,
        tex: str = "default",
        underside_tex: Optional[str] = None,
        side_tex: Optional[str] = None,
        cap_sides: bool = True,
        solid_to_y: Optional[float] = None,
        thickness: float = 8.0,
    ) -> List[CSurface]:
        """Add a walkable curved arch bridge or solid curved ramp from `start` to `end`.

        The Bezier curve apex rises exactly `arch_height` above the midpoint of start..end
        (can be negative for a concave curved ramp). Automatically orients the top surface
        normal upward (+Y) for lighting and walkable collision.

        - If `solid_to_y` is set (e.g. floor Y for a grounded ramp), adds solid curved-edge
          `cpoly` side cheeks extending from the curved deck straight down to `solid_to_y`.
        - Otherwise, if `underside_tex` is set, adds a matching curved underside `thickness`
          units below the deck plus curved-band `cpoly` side cheeks closing both edges.
        """
        sx, sy, sz = float(start[0]), float(start[1]), float(start[2])
        ex, ey, ez = float(end[0]), float(end[1]), float(end[2])
        dx, dz = ex - sx, ez - sz
        horiz = math.hypot(dx, dz)
        if horiz < 1e-3:
            raise ValueError("Bridge start and end must differ horizontally")

        # Perpendicular vector in XZ so front normal +(du x dv) points +Y (upward):
        # du = (dx, 0, dz), dv = (dz/h, 0, -dx/h) -> (du x dv).y = dz*dz/h + dx*dx/h = +h > 0
        px = dz / horiz
        pz = -dx / horiz
        hw = 0.5 * float(width)

        # Quadratic Bezier midpoint at t=0.5 is 0.25*p0 + 0.5*p1 + 0.25*p2 -> p1_y = mid_y + 2*arch_height
        mx = 0.5 * (sx + ex)
        mz = 0.5 * (sz + ez)
        my = 0.5 * (sy + ey) + 2.0 * float(arch_height)

        spine = ((sx, sy, sz), (mx, my, mz), (ex, ey, ez))
        offsets = (-hw, 0.0, hw)
        top_grid = [
            [(x + px * off, y, z + pz * off) for off in offsets]
            for (x, y, z) in spine
        ]

        out: List[CSurface] = [self.add_csurface(top_grid, tex=tex)]
        stex = side_tex or underside_tex or tex

        if solid_to_y is not None:
            by = float(solid_to_y)
            if cap_sides:
                for off, sign in ((-hw, -1.0), (hw, 1.0)):
                    t0 = (sx + px * off, sy, sz + pz * off)
                    tm = (mx + px * off, my, mz + pz * off)
                    t2 = (ex + px * off, ey, ez + pz * off)
                    b2 = (ex + px * off, by, ez + pz * off)
                    b0 = (sx + px * off, by, sz + pz * off)
                    edges: List[Tuple[Vec3, Optional[Vec3]]] = [(t0, tm), (t2, None)]
                    if abs(ey - by) > 0.5:
                        edges.append((b2, None))
                    if abs(sy - by) > 0.5:
                        edges.append((b0, None))
                    if len(edges) >= 3:
                        self.add_cpoly(edges, norm=(px * sign, 0.0, pz * sign), tex=stex)
        elif underside_tex is not None and thickness > 0.0:
            bot_grid = [
                [(x + px * off, y - thickness, z + pz * off) for off in offsets]
                for (x, y, z) in spine
            ]
            out.append(self.add_csurface(bot_grid, tex=underside_tex, flip=True))
            if cap_sides:
                for off, sign in ((-hw, -1.0), (hw, 1.0)):
                    t0 = (sx + px * off, sy, sz + pz * off)
                    tm = (mx + px * off, my, mz + pz * off)
                    t2 = (ex + px * off, ey, ez + pz * off)
                    b2 = (ex + px * off, ey - thickness, ez + pz * off)
                    bm = (mx + px * off, my - thickness, mz + pz * off)
                    b0 = (sx + px * off, sy - thickness, sz + pz * off)
                    self.add_cpoly(
                        [(t0, tm), (t2, None), (b2, bm), (b0, None)],
                        norm=(px * sign, 0.0, pz * sign),
                        tex=stex,
                    )
        return out

    def add_banner(
        self,
        center: Vec3,
        width: float,
        height: float,
        *,
        axis: str = "z",
        tex: str = "flags/fake_z",
        flip: bool = False,
    ) -> CSurface:
        """Add a vertical 3x3 curved-surface banner (works with SurfaceDeform multilayers)."""
        cx, cy, cz = float(center[0]), float(center[1]), float(center[2])
        hw = 0.5 * float(width)
        hh = 0.5 * float(height)
        ys = (cy - hh, cy, cy + hh)
        if axis == "z":
            # Sweep u (+X -> -X) with v upward (+Y) so front normal +(du x dv) faces -Z
            xs = (cx + hw, cx, cx - hw)
            grid = [[(x, y, cz) for y in ys] for x in xs]
        elif axis == "x":
            # Sweep u (-Z -> +Z) with v upward (+Y) so front normal +(du x dv) faces -X
            zs = (cz - hw, cz, cz + hw)
            grid = [[(cx, y, z) for y in ys] for z in zs]
        else:
            raise ValueError(f"Unsupported banner axis '{axis}' (expected 'x' or 'z')")
        return self.add_csurface(grid, tex=tex, u_texels=width, v_texels=height, flip=flip)

    # ------------------------------------------------------------------
    # Load / Save
    # ------------------------------------------------------------------

    @classmethod
    def load(cls, wire_path: str | Path) -> "WireProject":
        wp = Path(wire_path).resolve()
        lines = [ln.strip() for ln in wp.read_text(encoding="latin-1").splitlines() if ln.strip()]
        if len(lines) < 2:
            raise ValueError(f"Invalid .wire file (expected 2 lines): {wp}")
        prodir_rel, outdir_rel = lines[0], lines[1]
        prodir = (wp.parent / prodir_rel).resolve()

        proj = cls()
        proj.wire_path = wp
        proj.prodir = prodir_rel
        proj.outdir = outdir_rel

        ids_file = prodir / "ids"
        if ids_file.is_file():
            toks = tokenize_hobj(ids_file.read_text(encoding="latin-1"))
            if toks:
                proj.next_free_id = max(1, int(toks[0]))

        sbrush_file = prodir / "sbrush"
        if sbrush_file.is_file():
            proj._parse_sbrush(sbrush_file.read_text(encoding="latin-1"))

        ats_hobj = prodir / "ats.hobj"
        ats_class = prodir / "ats.class"
        ats_old = prodir / "ats"
        if ats_hobj.is_file():
            proj._load_arche_hobj(ats_hobj)
        elif ats_class.is_file():
            proj._load_arche_hobj(ats_class)
        elif ats_old.is_file():
            proj._load_arche_old(ats_old)

        cs_hobj = prodir / "csurfaces.hobj"
        cs_class = prodir / "csurfaces.class"
        if cs_hobj.is_file():
            proj._load_csurfaces(cs_hobj)
        elif cs_class.is_file():
            proj._load_csurfaces(cs_class)

        cp_hobj = prodir / "cpolys.hobj"
        cp_class = prodir / "cpolys.class"
        if cp_hobj.is_file():
            proj._load_cpolys(cp_hobj)
        elif cp_class.is_file():
            proj._load_cpolys(cp_class)

        return proj

    def _parse_sbrush(self, text: str) -> None:
        toks = tokenize_hobj(text)
        pos = 0
        n = len(toks)
        if pos + 2 >= n or toks[pos] != "WireType" or toks[pos + 1] != "2" or toks[pos + 2] != "{":
            raise ValueError("Invalid sbrush header (expected WireType 2 {)")
        pos += 3

        while pos < n:
            if toks[pos] == "}":
                break
            if toks[pos] != "{":
                raise ValueError(f"Expected '{{' for brush at token {pos}: {toks[pos]}")
            pos += 1
            bid: Optional[int] = None
            bcontents = BRUSH_SOLID
            if pos < n and toks[pos].startswith("*"):
                bid = int(toks[pos][1:])
                self.register_id(bid)
                pos += 1
            if pos < n and toks[pos].startswith("b"):
                bcontents = int(toks[pos][1:]) or BRUSH_SOLID
                pos += 1

            faces: List[Face] = []
            while pos < n and toks[pos] != "}":
                if toks[pos] != "{":
                    raise ValueError(f"Expected '{{' for face at token {pos}: {toks[pos]}")
                pos += 1
                if toks[pos] != "(":
                    raise ValueError(f"Expected '(' at token {pos}")
                pos += 1
                norm = (float(toks[pos]), float(toks[pos + 1]), float(toks[pos + 2]))
                pos += 3
                if toks[pos] != ")":
                    raise ValueError(f"Expected ')' at token {pos}")
                pos += 1
                dist = float(toks[pos])
                ident = toks[pos + 1]
                rotate = float(toks[pos + 2])
                sx, sy = float(toks[pos + 3]), float(toks[pos + 4])
                shx, shy = float(toks[pos + 5]), float(toks[pos + 6])
                pos += 7

                scontents = SURF_DEFAULT
                if pos < n and toks[pos].startswith("s"):
                    scontents = int(toks[pos][1:]) or SURF_DEFAULT
                    if bcontents == BRUSH_SOLID and scontents == (SURF_OPEN | SURF_TEXTURE):
                        scontents = SURF_DEFAULT
                    pos += 1

                fid: Optional[int] = None
                if pos < n and toks[pos].startswith("*"):
                    fid = int(toks[pos][1:])
                    self.register_id(fid)
                    pos += 1

                if pos >= n or toks[pos] != "}":
                    raise ValueError(f"Expected '}}' at end of face token {pos}")
                pos += 1
                faces.append(
                    Face(
                        norm=norm,
                        dist=dist,
                        texdef=TexDef(ident=ident, rotate=rotate, scale=(sx, sy), shift=(shx, shy)),
                        contents=scontents,
                        id=fid,
                    )
                )
            pos += 1  # closing '}' of brush
            self.brushes.append(Brush(faces=faces, contents=bcontents, id=bid))

    def _load_arche_hobj(self, path: Path) -> None:
        root = load_hobj(path)
        for ch in root.iter_children("*"):
            aid = int(ch.name[1:]) if ch.name.startswith("#") and ch.name[1:].isdigit() else None
            self.register_id(aid)
            pairs = list(ch.pairs)
            a = Archetype(type=ch.type, pairs=pairs, id=aid, name=ch.name)
            if a.get_value("type") is None:
                a.set_pair("STRING", "type", ch.type)
            if a.get_value("name") is None:
                a.set_pair("STRING", "name", ch.name)
            self.archetypes.append(a)

    def _load_arche_old(self, path: Path) -> None:
        toks = tokenize_hobj(path.read_text(encoding="latin-1"))
        pos = 0
        n = len(toks)
        if n < 3 or toks[0] != "ArcheType" or toks[1] != "1" or toks[2] != "{":
            return
        pos = 3
        while pos < n and toks[pos] != "}":
            if toks[pos] != "{":
                break
            pos += 1
            pairs: List[HPair] = []
            while pos < n and toks[pos] != "}":
                if toks[pos] != "{":
                    break
                pos += 1
                pairs.append(HPair(toks[pos], toks[pos + 1], toks[pos + 2]))
                pos += 3
                if pos < n and toks[pos] == "}":
                    pos += 1
            if pos < n and toks[pos] == "}":
                pos += 1
            atype = "generic"
            for p in pairs:
                if p.key == "type":
                    atype = p.value
                    break
            self.archetypes.append(Archetype(type=atype, pairs=pairs))

    def _load_csurfaces(self, path: Path) -> None:
        root = load_hobj(path)
        for ch in root.iter_children("csurface"):
            cs = CSurface.from_hobj(ch)
            self.register_id(cs.id)
            self.csurfaces.append(cs)

    def _load_cpolys(self, path: Path) -> None:
        root = load_hobj(path)
        for ch in root.iter_children("cpoly"):
            self.cpolys.append(CPoly(raw=ch))

    def save(self, wire_path: str | Path) -> Path:
        """Write .wire and complete .d/ project directory (compatible with wired2 and process3)."""
        self.ensure_ids()
        wp = Path(wire_path).resolve()
        if wp.suffix != ".wire":
            wp = wp.with_suffix(".wire")
        prodir_rel = wp.stem + ".d"
        prodir = wp.parent / prodir_rel
        prodir.mkdir(parents=True, exist_ok=True)

        wp.write_text(f"{prodir_rel}\n{prodir_rel}\n", encoding="latin-1")
        (prodir / "ids").write_text(f"{self.next_free_id}\n", encoding="latin-1")

        # Write sbrush (WireType 2)
        sb_lines = ["WireType 2", "{"]
        for b in self.brushes:
            sb_lines.append(" {")
            sb_lines.append(f" *{b.id}")
            sb_lines.append(f" b{b.contents}")
            for f in b.faces:
                nstr = " ".join(_fmt_num(c) for c in f.norm)
                td = f.texdef
                sb_lines.append(
                    f"\t{{ ( {nstr} ) {f.dist:.6f} {td.ident} "
                    f"{_fmt_num(td.rotate)} {_fmt_num(td.scale[0])} {_fmt_num(td.scale[1])} "
                    f"{_fmt_num(td.shift[0])} {_fmt_num(td.shift[1])} "
                    f"s{f.contents} *{f.id}  }}"
                )
            sb_lines.append(" }")
        sb_lines.append("}\n")
        (prodir / "sbrush").write_text("\n".join(sb_lines), encoding="latin-1")

        # Write sbrush.hobj (matching Test_WriteHObj in WWM.cc)
        sb_root = HObj("sbrushes", "sbrush0")
        for b in self.brushes:
            bobj = HObj("brush", f"#{b.id}")
            bobj.pairs.append(HPair("int", "content", str(b.contents)))
            for f in b.faces:
                fobj = HObj("face", f"#{f.id}")
                fobj.pairs.append(HPair("vec3d", "norm", f"{f.norm[0]:.6f} {f.norm[1]:.6f} {f.norm[2]:.6f}"))
                fobj.pairs.append(HPair("float", "dist", f"{f.dist:.6f}"))
                fobj.pairs.append(HPair("int", "content", str(f.contents)))
                fobj.pairs.append(HPair("string", "ident", f.texdef.ident))
                fobj.pairs.append(HPair("float", "rotate", f"{f.texdef.rotate:.6f}"))
                fobj.pairs.append(HPair("vec2d", "shift", f"{f.texdef.shift[0]:.6f} {f.texdef.shift[1]:.6f}"))
                fobj.pairs.append(HPair("vec2d", "scale", f"{f.texdef.scale[0]:.6f} {f.texdef.scale[1]:.6f}"))
                bobj.children.append(fobj)
            sb_root.children.append(bobj)
        save_hobj(sb_root, prodir / "sbrush.hobj")

        # Write ats.hobj
        at_root = HObj("archetypes", "archetypes0")
        for a in self.archetypes:
            aname = a.name or f"#{a.id}"
            aobj = HObj(a.type, aname)
            for p in a.pairs:
                if p.key in ("type", "name"):
                    continue
                aobj.pairs.append(HPair(p.type, p.key, p.value))
            at_root.children.append(aobj)
        save_hobj(at_root, prodir / "ats.hobj")

        # Write csurfaces.hobj
        cs_root = HObj("csurfaces", "csurface0")
        for cs in self.csurfaces:
            cs_root.children.append(cs.to_hobj(cs.name or f"#{cs.id}"))
        save_hobj(cs_root, prodir / "csurfaces.hobj")

        # Write cpolys.hobj
        cp_root = HObj("cpolys", "cpolys0")
        for cp in self.cpolys:
            cp_root.children.append(cp.raw)
        save_hobj(cp_root, prodir / "cpolys.hobj")

        self.wire_path = wp
        self.prodir = prodir_rel
        self.outdir = prodir_rel
        return wp

    # ------------------------------------------------------------------
    # Inspection, validation & snapshot rendering
    # ------------------------------------------------------------------

    def bounds(self) -> Optional[Tuple[Vec3, Vec3]]:
        mn = [1e18, 1e18, 1e18]
        mx = [-1e18, -1e18, -1e18]
        any_b = False
        for b in self.brushes:
            bb = b.compute_bounds()
            if not bb:
                continue
            any_b = True
            for k in range(3):
                mn[k] = min(mn[k], bb[0][k])
                mx[k] = max(mx[k], bb[1][k])
        if not any_b:
            return None
        return ((mn[0], mn[1], mn[2]), (mx[0], mx[1], mx[2]))

    def summary(self) -> Dict[str, object]:
        by_contents: Dict[int, int] = {}
        textures = set()
        for b in self.brushes:
            by_contents[b.contents] = by_contents.get(b.contents, 0) + 1
            for f in b.faces:
                textures.add(f.texdef.ident)
        by_arche: Dict[str, int] = {}
        for a in self.archetypes:
            by_arche[a.type] = by_arche.get(a.type, 0) + 1
        return {
            "brushes": len(self.brushes),
            "brushes_by_contents": by_contents,
            "archetypes": len(self.archetypes),
            "archetypes_by_type": by_arche,
            "csurfaces": len(self.csurfaces),
            "cpolys": len(self.cpolys),
            "unique_textures": sorted(textures),
            "bounds": self.bounds(),
        }

    def validate(self, catalog: Optional[TextureCatalog] = None) -> ValidationReport:
        rep = ValidationReport()
        seen_ids = set()
        solid_brushes: List[Tuple[int, Brush]] = []

        for idx, b in enumerate(self.brushes):
            if b.id is not None:
                if b.id in seen_ids:
                    rep.warnings.append(f"Duplicate brush ID {b.id}")
                seen_ids.add(b.id)
            if len(b.faces) < 4:
                rep.errors.append(f"Brush #{b.id or idx} has fewer than 4 faces ({len(b.faces)})")
                continue

            for fidx, f in enumerate(b.faces):
                nlen = _v_len(f.norm)
                if abs(nlen - 1.0) > 1e-2:
                    rep.errors.append(f"Brush #{b.id or idx} face {fidx} has non-unit normal len={nlen:.4f}")
                if catalog is not None and f.texdef.ident != "default" and not catalog.has(f.texdef.ident):
                    rep.warnings.append(f"Brush #{b.id or idx} uses unknown/missing texture '{f.texdef.ident}'")

            bb = b.compute_bounds()
            if bb is None:
                rep.errors.append(f"Brush #{b.id or idx} is degenerate (all faces clipped away)")
            else:
                for k in range(3):
                    if abs(bb[0][k]) >= BASE_POLY_EXTENT * 0.9 or abs(bb[1][k]) >= BASE_POLY_EXTENT * 0.9:
                        rep.errors.append(
                            f"Brush #{b.id or idx} is unbounded (extends to ±{BASE_POLY_EXTENT:.0f} on axis {k})"
                        )
                        break
                if b.contents == BRUSH_SOLID:
                    solid_brushes.append((idx, b))

        arche_types = {a.type for a in self.archetypes}
        if not (arche_types & {"pos_player_start", "pos_player", "spectator"}):
            rep.warnings.append("No player spawn archetype (pos_player_start / pos_player / spectator)")
        if "sector" not in arche_types:
            rep.warnings.append("No 'sector' archetype (needed by process3 leafflood/gather)")
        if not (arche_types & {"light", "spotlight", "dlight", "facelight"}):
            rep.warnings.append("No light archetypes")

        for aidx, a in enumerate(self.archetypes):
            org = a.origin()
            if org is None:
                rep.warnings.append(f"Archetype {a.type} ({a.name or aidx}) missing valid 'origin'")
                continue
            for bidx, b in solid_brushes:
                if b.contains_point(org):
                    rep.errors.append(
                        f"Archetype {a.type} ({a.name or aidx}) at {org} is inside solid brush #{b.id or bidx}"
                    )
                    break

        return rep

    def snapshot(
        self,
        out_path: str | Path,
        *,
        out_xz: Optional[str | Path] = None,
        out_y: Optional[str | Path] = None,
        out_cam: Optional[str | Path] = None,
        size: Tuple[int, int] = (640, 480),
        cam: Optional[Tuple[Vec3, Vec3]] = None,
        cam_zoom: float = 4.0,
        cam_wire: bool = False,
        origin: Optional[Vec3] = None,
        zoom: Optional[float] = None,
        grid: int = 64,
        wired_bin: Optional[str | Path] = None,
        cdb_path: Optional[str | Path] = None,
    ) -> Path:
        if not self.wire_path:
            raise RuntimeError("Project must be saved to a .wire path before calling snapshot()")

        wb = Path(wired_bin) if wired_bin else default_wired_bin()
        cdb = Path(cdb_path) if cdb_path else default_cdb_path()
        out = Path(out_path).resolve()
        out.parent.mkdir(parents=True, exist_ok=True)

        cmd = [str(wb), "--snapshot", "--size", f"{size[0]}x{size[1]}", "--grid", str(grid), "--cam-zoom", str(cam_zoom)]
        if out_path:
            cmd += ["--out", str(out)]
        if out_xz:
            cmd += ["--out-xz", str(Path(out_xz).resolve())]
        if out_y:
            cmd += ["--out-y", str(Path(out_y).resolve())]
        if out_cam:
            cmd += ["--out-cam", str(Path(out_cam).resolve())]
        if cam is not None:
            f, t = cam
            cmd += ["--cam", str(f[0]), str(f[1]), str(f[2]), str(t[0]), str(t[1]), str(t[2])]
        if cam_wire:
            cmd.append("--cam-wire")
        if origin is not None:
            cmd += ["--origin", str(origin[0]), str(origin[1]), str(origin[2])]
        if zoom is not None:
            cmd += ["--zoom", str(zoom)]
        cmd.append(str(self.wire_path))

        env = os.environ.copy()
        env["QT_QPA_PLATFORM"] = "offscreen"
        env["LC_NUMERIC"] = "C"
        if cdb.is_file():
            env["GSCONF_CDB"] = str(cdb)

        res = subprocess.run(cmd, env=env, capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"wired --snapshot failed (exit {res.returncode}):\n{res.stdout}\n{res.stderr}")
        return out

    def compile(
        self,
        *,
        install_world_dir: Optional[str | Path] = None,
        tools_bin_dir: Optional[str | Path] = None,
        cdb_path: Optional[str | Path] = None,
        process3_script: Optional[str | Path] = None,
    ) -> Path:
        """Run the full process3 BSP/portal/PVS/lightmap/tjfix pipeline and optionally install into run/dd1/world/<name>.d."""
        if not self.wire_path or not self.prodir:
            raise RuntimeError("Project must be saved before calling compile()")

        prodir = (self.wire_path.parent / self.prodir).resolve()
        ws = _default_workspace_root()
        tbin = Path(tools_bin_dir) if tools_bin_dir else (ws / "build" / "tools" / "bin")
        cdb = Path(cdb_path) if cdb_path else default_cdb_path()
        p3 = Path(process3_script) if process3_script else (ws / "3dyne_legacy_tools" / "process3" / "_process3")

        env = os.environ.copy()
        env["PATH"] = f"{tbin}:{env.get('PATH', '')}"
        env["LC_NUMERIC"] = "C"
        if cdb.is_file():
            env["GSCONF_CDB"] = str(cdb)

        res = subprocess.run(["bash", str(p3)], cwd=str(prodir), env=env, capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"_process3 failed (exit {res.returncode}):\n{res.stdout[-4000:]}\n{res.stderr[-2000:]}")

        if install_world_dir is not None:
            import shutil

            dst = Path(install_world_dir).resolve()
            fake = dst / "fake"
            fake.mkdir(parents=True, exist_ok=True)
            fake_files = [
                "_tjfix_shape.hobj",
                "_glmesh_meshtile.bin",
                "_mapnode.hobj",
                "_plane.hobj",
                "_pvsout_visleaf.hobj",
                "_texdef.hobj",
                "_texture.hobj",
                "_blockmap_bspbrush.hobj",
                "_lightmap.hobj",
                "_lightmap.bin",
                "_light_source.hobj",
            ]
            for fn in fake_files:
                src = prodir / fn
                if src.is_file():
                    shutil.copy2(src, fake / fn)
            for ats_name in ("ats.hobj", "ats.class"):
                src = prodir / ats_name
                if src.is_file():
                    shutil.copy2(src, dst / "ats.hobj")
                    break
            return dst

        return prodir
