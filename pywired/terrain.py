"""Heightfield-to-OBJ sculptural crater terrain generator for 3dyne.

Produces clean, multi-material Wavefront .obj terrain meshes ready for:
  1. Playable crater ridges & basins (`add_static_mesh(..., collision='tri_prism', receive_sky_light=True)`)
  2. Distant 3D skybox mountain rings (`add_sky_mesh(...)`)
  3. Direct import / hand-sculpting in Blender (alongside `export_wire_brushes_obj`)
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Tuple

Vec2 = Tuple[float, float]
Vec3 = Tuple[float, float, float]


def _smoothstep(edge0: float, edge1: float, x: float) -> float:
    if edge1 == edge0:
        return 0.0 if x < edge0 else 1.0
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def _hash2(ix: int, iz: int, seed: int) -> float:
    n = (ix * 374761393 + iz * 668265263 + seed * 1442695041) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    n = n ^ (n >> 16)
    return (n & 0xFFFFFF) / float(0x1000000)


def value_noise2(x: float, z: float, seed: int = 1998) -> float:
    """Smooth 2D value noise in [0, 1]."""
    ix = math.floor(x)
    iz = math.floor(z)
    fx = x - ix
    fz = z - iz
    ux = fx * fx * (3.0 - 2.0 * fx)
    uz = fz * fz * (3.0 - 2.0 * fz)

    a = _hash2(ix, iz, seed)
    b = _hash2(ix + 1, iz, seed)
    c = _hash2(ix, iz + 1, seed)
    d = _hash2(ix + 1, iz + 1, seed)

    ab = a + (b - a) * ux
    cd = c + (d - c) * ux
    return ab + (cd - ab) * uz


def fbm2(x: float, z: float, octaves: int = 4, seed: int = 1998) -> float:
    """Standard fractional Brownian motion in [-1, 1]."""
    total = 0.0
    amp = 0.5
    freq = 1.0
    norm = 0.0
    for i in range(octaves):
        n = value_noise2(x * freq, z * freq, seed + i * 97) * 2.0 - 1.0
        total += n * amp
        norm += amp
        amp *= 0.5
        freq *= 2.03
    return total / norm if norm > 0.0 else 0.0


def ridged_fbm2(x: float, z: float, octaves: int = 4, seed: int = 1998) -> float:
    """Sharp volcanic/crater ridged multifractal in [0, 1]."""
    total = 0.0
    amp = 0.55
    freq = 1.0
    norm = 0.0
    for i in range(octaves):
        n = value_noise2(x * freq, z * freq, seed + i * 131) * 2.0 - 1.0
        r = 1.0 - abs(n)
        r = r * r
        total += r * amp
        norm += amp
        amp *= 0.48
        freq *= 2.07
    return total / norm if norm > 0.0 else 0.0


def dist_point_to_segment_xz(px: float, pz: float, ax: float, az: float, bx: float, bz: float) -> Tuple[float, float]:
    """Returns (distance, t in [0, 1]) from (px, pz) to segment A->B."""
    dx = bx - ax
    dz = bz - az
    len2 = dx * dx + dz * dz
    if len2 < 1e-8:
        return math.hypot(px - ax, pz - az), 0.0
    t = max(0.0, min(1.0, ((px - ax) * dx + (pz - az) * dz) / len2))
    cx = ax + t * dx
    cz = az + t * dz
    return math.hypot(px - cx, pz - cz), t


def carve_trail_height(
    x: float,
    z: float,
    base_y: float,
    waypoints: Sequence[Vec3],
    half_width: float = 96.0,
    blend_margin: float = 160.0,
) -> float:
    """Smoothly blend heightfield toward a walkable 3D ridge trail."""
    best_dist = 1e18
    best_y = base_y
    for i in range(len(waypoints) - 1):
        ax, ay, az = waypoints[i]
        bx, by, bz = waypoints[i + 1]
        d, t = dist_point_to_segment_xz(x, z, ax, az, bx, bz)
        if d < best_dist:
            best_dist = d
            # Smooth Hermite interpolation along waypoint heights
            st = t * t * (3.0 - 2.0 * t)
            best_y = ay + (by - ay) * st
    if best_dist >= half_width + blend_margin:
        return base_y
    w = 1.0 - _smoothstep(half_width, half_width + blend_margin, best_dist)
    return base_y * (1.0 - w) + best_y * w


def _tri_uv(v: Vec3, n: Vec3, uv_scale: float) -> Vec2:
    """Tri-planar UV projection so steep crater cliffs never stretch textures."""
    ax, ay, az = abs(n[0]), abs(n[1]), abs(n[2])
    if ay >= ax and ay >= az:
        return (v[0] / uv_scale, v[2] / uv_scale)
    elif ax >= az:
        return (v[2] / uv_scale, v[1] / uv_scale)
    else:
        return (v[0] / uv_scale, v[1] / uv_scale)


def export_heightfield_obj(
    out_path: str | Path,
    height_fn: Callable[[float, float], float],
    *,
    x_min: float,
    x_max: float,
    z_min: float,
    z_max: float,
    nx: int,
    nz: int,
    flat_tex: str = "stone/rock6_1",
    slope_tex: str = "stone/rock2_1",
    cliff_tex: str = "stone/rock1_1",
    uv_scale: float = 192.0,
    cutout_fn: Optional[Callable[[float, float], bool]] = None,
    radial_ring: Optional[Tuple[float, float]] = None,
) -> Tuple[Path, int]:
    """Sample `height_fn(x, z)` onto a grid and write a multi-material Wavefront .obj.

    - `cutout_fn(cx, cz)` -> if True, omit that quad (e.g. inside a BSP bunker footprint).
    - `radial_ring = (r_inner, r_outer)` -> omit quads whose center lies inside `r_inner`
      or outside `r_outer` (ideal for distant 3D crater rings).
    Returns `(path, num_triangles)`.
    """
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    dx = (x_max - x_min) / float(nx)
    dz = (z_max - z_min) / float(nz)

    # Sample heights on (nx+1) x (nz+1) grid
    ys: List[List[float]] = [
        [height_fn(x_min + ix * dx, z_min + iz * dz) for ix in range(nx + 1)]
        for iz in range(nz + 1)
    ]

    # Smooth central-difference vertex normals
    vnorms: List[List[Vec3]] = []
    for iz in range(nz + 1):
        row: List[Vec3] = []
        iz0 = max(0, iz - 1)
        iz1 = min(nz, iz + 1)
        dz_span = max(1e-5, (iz1 - iz0) * dz)
        for ix in range(nx + 1):
            ix0 = max(0, ix - 1)
            ix1 = min(nx, ix + 1)
            dx_span = max(1e-5, (ix1 - ix0) * dx)
            dhdx = (ys[iz][ix1] - ys[iz][ix0]) / dx_span
            dhdz = (ys[iz1][ix] - ys[iz0][ix]) / dz_span
            nxv, nyv, nzv = -dhdx, 1.0, -dhdz
            ln = math.sqrt(nxv * nxv + nyv * nyv + nzv * nzv)
            row.append((nxv / ln, nyv / ln, nzv / ln))
        vnorms.append(row)

    # Collect triangles grouped by material
    groups: Dict[str, List[Tuple[Tuple[Vec3, Vec3, Vec3], Tuple[Vec3, Vec3, Vec3], Vec3]]] = {
        flat_tex: [],
        slope_tex: [],
        cliff_tex: [],
    }

    def add_tri(p0: Vec3, p1: Vec3, p2: Vec3, n0: Vec3, n1: Vec3, n2: Vec3) -> None:
        e1 = (p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2])
        e2 = (p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2])
        fn = (
            e1[1] * e2[2] - e1[2] * e2[1],
            e1[2] * e2[0] - e1[0] * e2[2],
            e1[0] * e2[1] - e1[1] * e2[0],
        )
        fl = math.sqrt(fn[0] * fn[0] + fn[1] * fn[1] + fn[2] * fn[2])
        if fl < 1e-4:
            return
        fn = (fn[0] / fl, fn[1] / fl, fn[2] / fl)
        if fn[1] < 0.0:
            fn = (-fn[0], -fn[1], -fn[2])

        # Slope-based material assignment
        ny = fn[1]
        if ny >= 0.86:
            mtl = flat_tex
        elif ny >= 0.68:
            mtl = slope_tex
        else:
            mtl = cliff_tex

        groups[mtl].append(((p0, p1, p2), (n0, n1, n2), fn))

    for iz in range(nz):
        z0 = z_min + iz * dz
        z1 = z0 + dz
        cz = 0.5 * (z0 + z1)
        for ix in range(nx):
            x0 = x_min + ix * dx
            x1 = x0 + dx
            cx = 0.5 * (x0 + x1)

            if cutout_fn is not None and cutout_fn(cx, cz):
                continue
            if radial_ring is not None:
                r = math.hypot(cx, cz)
                if r < radial_ring[0] or r > radial_ring[1]:
                    continue

            p00 = (x0, ys[iz][ix], z0)
            p10 = (x1, ys[iz][ix + 1], z0)
            p11 = (x1, ys[iz + 1][ix + 1], z1)
            p01 = (x0, ys[iz + 1][ix], z1)

            n00 = vnorms[iz][ix]
            n10 = vnorms[iz][ix + 1]
            n11 = vnorms[iz + 1][ix + 1]
            n01 = vnorms[iz + 1][ix]

            # Alternate diagonal split for more organic, non-striped crater ridges
            if (ix + iz) & 1:
                add_tri(p00, p01, p11, n00, n01, n11)
                add_tri(p00, p11, p10, n00, n11, n10)
            else:
                add_tri(p00, p01, p10, n00, n01, n10)
                add_tri(p10, p01, p11, n10, n01, n11)

    lines: List[str] = [
        "# 3dyne heightfield terrain (Y-up, standard Wavefront OBJ — Blender-ready)\n"
    ]
    vid = 1
    total_tris = 0
    for mtl, tris in groups.items():
        if not tris:
            continue
        lines.append(f"usemtl {mtl}\n")
        for (p0, p1, p2), (n0, n1, n2), fn in tris:
            for p, n in ((p0, n0), (p1, n1), (p2, n2)):
                u, v = _tri_uv(p, fn, uv_scale)
                lines.append(f"v {p[0]:.3f} {p[1]:.3f} {p[2]:.3f}\n")
                lines.append(f"vt {u:.5f} {v:.5f}\n")
                lines.append(f"vn {n[0]:.5f} {n[1]:.5f} {n[2]:.5f}\n")
            lines.append(f"f {vid}/{vid}/{vid} {vid+1}/{vid+1}/{vid+1} {vid+2}/{vid+2}/{vid+2}\n")
            vid += 3
            total_tris += 1

    out.write_text("".join(lines), encoding="utf-8")
    return out, total_tris


def export_wire_brushes_obj(proj, out_path: str | Path, skip_sky: bool = True) -> Path:
    """Export a WireProject's exact convex brush polygons as a reference .obj for Blender sculpting."""
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    lines: List[str] = ["# 3dyne WireProject exact brush polygons for Blender reference\n"]
    vid = 1
    for b_idx, br in enumerate(proj.brushes):
        if skip_sky and any("sky" in (f.texdef.ident or "") for f in br.faces):
            continue
        polys = br.compute_polygons()
        valid = [p for p in polys if p and len(p) >= 3]
        if not valid:
            continue
        lines.append(f"o brush_{b_idx}\n")
        for poly in valid:
            for pt in poly:
                lines.append(f"v {pt[0]:.3f} {pt[1]:.3f} {pt[2]:.3f}\n")
            idxs = " ".join(str(vid + k) for k in range(len(poly)))
            lines.append(f"f {idxs}\n")
            vid += len(poly)

    out.write_text("".join(lines), encoding="utf-8")
    return out
