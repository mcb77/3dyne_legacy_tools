"""Doom-style non-rectangular 2D polygonal sector builder for pywired.

Allows authoring arbitrary angled, chamfered, octagonal, zig-zag, and irregular
2D floorplans (convex or concave) with per-edge windows, doorways, stepped
heights, and open-sky courtyards, compiling cleanly into watertight convex BSP
brushes.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

from .wirelib import BRUSH_SOLID, SURF_DEFAULT, Vec2, WireProject


def _signed_area_xz(pts: Sequence[Vec2]) -> float:
    area = 0.0
    n = len(pts)
    for i in range(n):
        x0, z0 = pts[i]
        x1, z1 = pts[(i + 1) % n]
        area += x0 * z1 - x1 * z0
    return 0.5 * area


def _ensure_ccw_xz(pts: Sequence[Vec2]) -> List[Vec2]:
    out = [(float(x), float(z)) for x, z in pts]
    if _signed_area_xz(out) < 0.0:
        out.reverse()
    return out


def _point_in_tri_2d(p: Vec2, a: Vec2, b: Vec2, c: Vec2) -> bool:
    def cross(u: Vec2, v: Vec2, w: Vec2) -> float:
        return (v[0] - u[0]) * (w[1] - u[1]) - (v[1] - u[1]) * (w[0] - u[0])

    c1 = cross(a, b, p)
    c2 = cross(b, c, p)
    c3 = cross(c, a, p)
    return c1 >= -1e-6 and c2 >= -1e-6 and c3 >= -1e-6


def triangulate_polygon_xz(pts: Sequence[Vec2]) -> List[Tuple[Vec2, Vec2, Vec2]]:
    """Ear-clip a simple 2D polygon (convex or concave) in XZ into CCW triangles."""
    poly = _ensure_ccw_xz(pts)
    if len(poly) < 3:
        return []
    tris: List[Tuple[Vec2, Vec2, Vec2]] = []
    work = list(poly)
    guard = 0
    while len(work) > 3 and guard < 10000:
        guard += 1
        clipped = False
        n = len(work)
        for i in range(n):
            a = work[(i - 1) % n]
            b = work[i]
            c = work[(i + 1) % n]
            # Must be convex (CCW turn)
            cross = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
            if cross <= 1e-6:
                continue
            # No other vertex strictly inside triangle (a, b, c)
            inside = False
            for j in range(n):
                if j in ((i - 1) % n, i, (i + 1) % n):
                    continue
                if _point_in_tri_2d(work[j], a, b, c):
                    inside = True
                    break
            if not inside:
                tris.append((a, b, c))
                work.pop(i)
                clipped = True
                break
        if not clipped:
            break
    if len(work) == 3:
        tris.append((work[0], work[1], work[2]))
    return tris


def is_convex_xz(pts: Sequence[Vec2]) -> bool:
    poly = _ensure_ccw_xz(pts)
    n = len(poly)
    if n < 3:
        return False
    for i in range(n):
        a = poly[i]
        b = poly[(i + 1) % n]
        c = poly[(i + 2) % n]
        cross = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
        if cross < -1e-5:
            return False
    return True


def _edge_outward_normal_ccw(a: Vec2, b: Vec2) -> Vec2:
    """For a CCW polygon in XZ, right-hand normal (dz, -dx) points outward."""
    dx, dz = b[0] - a[0], b[1] - a[1]
    l = math.hypot(dx, dz)
    if l < 1e-9:
        return (0.0, 0.0)
    return (dz / l, -dx / l)


def offset_polygon_outward_xz(pts: Sequence[Vec2], dist: float) -> List[Vec2]:
    """Compute mitered outward offset vertices of a CCW polygon in XZ."""
    poly = _ensure_ccw_xz(pts)
    n = len(poly)
    out: List[Vec2] = []
    for i in range(n):
        p_prev = poly[(i - 1) % n]
        p_cur = poly[i]
        p_next = poly[(i + 1) % n]
        n1 = _edge_outward_normal_ccw(p_prev, p_cur)
        n2 = _edge_outward_normal_ccw(p_cur, p_next)
        # Solve intersection of offset lines: dot(x, n1) = dot(p_cur, n1) + dist, dot(x, n2) = dot(p_cur, n2) + dist
        det = n1[0] * n2[1] - n1[1] * n2[0]
        if abs(det) < 1e-4:
            out.append((p_cur[0] + n1[0] * dist, p_cur[1] + n1[1] * dist))
        else:
            # Offset delta satisfies dot(delta, n1) = dist, dot(delta, n2) = dist
            dx = (dist * n2[1] - n1[1] * dist) / det
            dz = (n1[0] * dist - dist * n2[0]) / det
            mlen = math.hypot(dx, dz)
            if mlen > dist * 2.5:
                scale = (dist * 2.5) / mlen
                dx *= scale
                dz *= scale
            out.append((p_cur[0] + dx, p_cur[1] + dz))
    return out


def add_polygon_slab(
    proj: WireProject,
    points_xz: Sequence[Vec2],
    y_min: float,
    y_max: float,
    tex: str = "default",
    top_tex: Optional[str] = None,
    bottom_tex: Optional[str] = None,
    contents: int = BRUSH_SOLID,
    surf_contents: int = SURF_DEFAULT,
) -> None:
    """Extrude ANY simple 2D polygon (convex or concave) into watertight convex prism(s)."""
    poly = _ensure_ccw_xz(points_xz)
    if is_convex_xz(poly):
        proj.add_prism(
            poly,
            y_min,
            y_max,
            tex=tex,
            top_tex=top_tex,
            bottom_tex=bottom_tex,
            contents=contents,
            surf_contents=surf_contents,
        )
    else:
        for tri in triangulate_polygon_xz(poly):
            proj.add_prism(
                tri,
                y_min,
                y_max,
                tex=tex,
                top_tex=top_tex,
                bottom_tex=bottom_tex,
                contents=contents,
                surf_contents=surf_contents,
            )


def add_angled_wall(
    proj: WireProject,
    p0: Vec2,
    p1: Vec2,
    y_min: float,
    y_max: float,
    thick: float = 24.0,
    tex: str = "default",
    top_tex: Optional[str] = None,
    bottom_tex: Optional[str] = None,
    outward_side: float = 1.0,
    contents: int = BRUSH_SOLID,
) -> None:
    """Build a solid wall prism along segment p0->p1 extruded outward by `thick`.

    outward_side=+1 extrudes along right-hand normal (dz, -dx) (outward for CCW rooms);
    outward_side=0 centers the wall thickness symmetrically on segment p0->p1.
    """
    nx, nz = _edge_outward_normal_ccw(p0, p1)
    if nx == 0.0 and nz == 0.0:
        return
    if outward_side == 0.0:
        ht = 0.5 * thick
        quad = [
            (p0[0] - nx * ht, p0[1] - nz * ht),
            (p1[0] - nx * ht, p1[1] - nz * ht),
            (p1[0] + nx * ht, p1[1] + nz * ht),
            (p0[0] + nx * ht, p0[1] + nz * ht),
        ]
    else:
        s = thick * (1.0 if outward_side > 0 else -1.0)
        quad = [
            p0,
            p1,
            (p1[0] + nx * s, p1[1] + nz * s),
            (p0[0] + nx * s, p0[1] + nz * s),
        ]
    proj.add_prism(
        quad,
        y_min,
        y_max,
        tex=tex,
        top_tex=top_tex,
        bottom_tex=bottom_tex,
        contents=contents,
    )


@dataclass
class WallOpening:
    """Window or doorway cutout along a polygonal sector edge.

    u0, u1: horizontal distance from edge start p0 (or fraction in [0,1] if fractional=True).
    y0, y1: vertical opening span in world Y.
    """
    u0: float
    u1: float
    y0: float
    y1: float
    sill_tex: Optional[str] = None
    lintel_tex: Optional[str] = None
    fractional: bool = False


@dataclass
class EdgeSpec:
    """Per-edge overrides for a polygonal Sector."""
    tex: Optional[str] = None
    open: bool = False
    sky_above_y: Optional[float] = None
    sky_tex: str = "sky/sky1"
    parapet_tex: Optional[str] = None
    openings: List[WallOpening] = field(default_factory=list)
    wall_thick: Optional[float] = None


def add_poly_sector(
    proj: WireProject,
    points_xz: Sequence[Vec2],
    floor_y: float,
    ceil_y: float,
    *,
    wall_thick: float = 32.0,
    slab_thick: float = 32.0,
    floor_tex: str = "floor/floor1",
    ceil_tex: str = "metal/metal13_1",
    wall_tex: str = "wall/con1_2",
    trim_tex: Optional[str] = None,
    sky_ceil: bool = False,
    sky_tex: str = "sky/sky1",
    emit_floor: bool = True,
    emit_ceil: bool = True,
    edges: Optional[Dict[int, EdgeSpec]] = None,
) -> List[Vec2]:
    """Build a watertight Doom-style non-rectangular polygonal sector in XZ.

    Points may be given in CW or CCW order (normalized to CCW; edge index `i`
    corresponds to `(pts[i], pts[i+1])` AFTER normalizing to CCW, or pass CCW
    explicitly so edge indices match your input order).

    Returns the normalized CCW vertex list.
    """
    pts = _ensure_ccw_xz(points_xz)
    outer = offset_polygon_outward_xz(pts, wall_thick)
    n = len(pts)
    edge_map = edges or {}

    if emit_floor:
        add_polygon_slab(
            proj,
            outer,
            floor_y - slab_thick,
            floor_y,
            tex=trim_tex or floor_tex,
            top_tex=floor_tex,
            bottom_tex=trim_tex or floor_tex,
        )

    if emit_ceil:
        ctex = sky_tex if sky_ceil else ceil_tex
        add_polygon_slab(
            proj,
            outer,
            ceil_y,
            ceil_y + slab_thick,
            tex=ctex if sky_ceil else (trim_tex or ceil_tex),
            top_tex=ctex,
            bottom_tex=ctex,
        )

    for i in range(n):
        spec = edge_map.get(i, EdgeSpec())
        if spec.open:
            continue

        p0 = pts[i]
        p1 = pts[(i + 1) % n]
        q0 = outer[i]
        q1 = outer[(i + 1) % n]
        wtex = spec.tex or wall_tex
        wt = spec.wall_thick if spec.wall_thick is not None else wall_thick

        dx, dz = p1[0] - p0[0], p1[1] - p0[1]
        elen = math.hypot(dx, dz)
        if elen < 1e-4:
            continue
        ux, uz = dx / elen, dz / elen
        nx, nz = _edge_outward_normal_ccw(p0, p1)

        if spec.sky_above_y is not None:
            py = spec.sky_above_y
            # Solid lower wall / parapet up to py
            if py > floor_y:
                proj.add_prism(
                    [p0, p1, q1, q0],
                    floor_y - slab_thick,
                    py,
                    tex=spec.parapet_tex or wtex,
                    top_tex=trim_tex or spec.parapet_tex or wtex,
                )
            # Sky seal wall from py to ceil_y + slab_thick
            if py < ceil_y + slab_thick:
                proj.add_prism(
                    [p0, p1, q1, q0],
                    py,
                    ceil_y + slab_thick,
                    tex=spec.sky_tex,
                )
            continue

        if not spec.openings:
            # Simple watertight mitered wall prism
            proj.add_prism(
                [p0, p1, q1, q0],
                floor_y - slab_thick,
                ceil_y + slab_thick,
                tex=wtex,
                top_tex=trim_tex or wtex,
                bottom_tex=trim_tex or wtex,
            )
            continue

        # Wall with one or more window/doorway openings: split horizontally along [0, elen]
        resolved: List[Tuple[float, float, float, float, WallOpening]] = []
        for op in spec.openings:
            u0 = op.u0 * elen if op.fractional else op.u0
            u1 = op.u1 * elen if op.fractional else op.u1
            u0 = max(0.0, min(elen, u0))
            u1 = max(0.0, min(elen, u1))
            if u1 - u0 > 1.0:
                resolved.append((u0, u1, op.y0, op.y1, op))
        resolved.sort(key=lambda r: r[0])

        def _seg_quad(s0: float, s1: float) -> List[Vec2]:
            a = (p0[0] + ux * s0, p0[1] + uz * s0)
            b = (p0[0] + ux * s1, p0[1] + uz * s1)
            # Use mitered outer corners at ends s0==0 / s1==elen so room corners remain watertight
            oa = q0 if s0 <= 1e-3 else (a[0] + nx * wt, a[1] + nz * wt)
            ob = q1 if s1 >= elen - 1e-3 else (b[0] + nx * wt, b[1] + nz * wt)
            return [a, b, ob, oa]

        cursor = 0.0
        for u0, u1, y0, y1, op in resolved:
            if u0 - cursor > 1.0:
                proj.add_prism(
                    _seg_quad(cursor, u0),
                    floor_y - slab_thick,
                    ceil_y + slab_thick,
                    tex=wtex,
                    top_tex=trim_tex or wtex,
                )
            # Lower sill apron
            if y0 > floor_y:
                proj.add_prism(
                    _seg_quad(u0, u1),
                    floor_y - slab_thick,
                    y0,
                    tex=op.sill_tex or wtex,
                    top_tex=trim_tex or op.sill_tex or wtex,
                )
            # Upper lintel apron
            if y1 < ceil_y:
                proj.add_prism(
                    _seg_quad(u0, u1),
                    y1,
                    ceil_y + slab_thick,
                    tex=op.lintel_tex or wtex,
                    bottom_tex=trim_tex or op.lintel_tex or wtex,
                )
            cursor = u1

        if elen - cursor > 1.0:
            proj.add_prism(
                _seg_quad(cursor, elen),
                floor_y - slab_thick,
                ceil_y + slab_thick,
                tex=wtex,
                top_tex=trim_tex or wtex,
            )

    return pts
