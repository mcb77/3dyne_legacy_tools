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


def carve_brook_height(
    x: float,
    z: float,
    base_y: float,
    streams: Sequence[Sequence[Tuple[float, float, float]]],
    base_height_fn: Optional[Callable[[float, float], float]] = None,
    depth: float = 28.0,
    bank_margin: float = 64.0,
) -> float:
    """Carve flat-bottomed rocky gullies along 2D streams [(x, z, half_width), ...].

    When `base_height_fn` is provided, each cross-section is leveled horizontally
    to `min(base_y, base_height_fn(cx, cz)) - depth` so steep side-sloping hillsides
    never leave the downhill bank lower than the stream bed (preventing floating water/lava!).
    """
    best_w = 0.0
    best_target = base_y

    for pts in streams:
        for i in range(len(pts) - 1):
            ax, az, aw = pts[i]
            bx, bz, bw = pts[i + 1]
            d, t = dist_point_to_segment_xz(x, z, ax, az, bx, bz)
            hw = aw + (bw - aw) * t
            if d < hw + bank_margin:
                w = 1.0 - _smoothstep(hw * 0.55, hw + bank_margin, d)
                if w > best_w:
                    best_w = w
                    if base_height_fn is not None:
                        cx = ax + (bx - ax) * t
                        cz = az + (bz - az) * t
                        # Anchor bed to the lower of centerline & local slope so BOTH banks rise above the brook
                        y_ref = min(base_y, base_height_fn(cx, cz))
                        best_target = y_ref - depth
                    else:
                        best_target = base_y - depth

    if best_w <= 0.0:
        return base_y
    return base_y * (1.0 - best_w) + best_target * best_w


def export_lava_brooks_obj(
    out_path: str | Path,
    height_fn: Callable[[float, float], float],
    streams: Sequence[Sequence[Tuple[float, float, float]]],
    *,
    tex: str = "env/lavaa",
    step: float = 32.0,
    lift_above_bed: float = 12.0,
    uv_scale: float = 96.0,
) -> Tuple[Path, int]:
    """Generate continuous 3D molten lava ribbons tucked cleanly inside carved basalt gullies.

    - Clamps each cross-section below both left & right rocky bank elevations so lava
      never floats in mid-air on steep hillsides.
    - Adds downward-tucked outer skirts (-14 units) into both banks for zero edge gaps.
    - Uses continuous arc-length V and centered width U so texture coordinates never jump.
    """
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    lines: List[str] = [
        "# 3dyne 3D flowing lava brooks (Y-up, standard Wavefront OBJ)\n",
        f"usemtl {tex}\n",
    ]
    vid = 1
    total_tris = 0

    def emit_tri(p0: Vec3, p1: Vec3, p2: Vec3, uv0: Vec2, uv1: Vec2, uv2: Vec2) -> None:
        nonlocal vid, total_tris
        e1 = (p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2])
        e2 = (p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2])
        nx = e1[1] * e2[2] - e1[2] * e2[1]
        ny = e1[2] * e2[0] - e1[0] * e2[2]
        nz = e1[0] * e2[1] - e1[1] * e2[0]
        nl = math.sqrt(nx * nx + ny * ny + nz * nz)
        if nl < 1e-5:
            return
        if ny < 0.0:
            nx, ny, nz = -nx, -ny, -nz
        nx, ny, nz = nx / nl, ny / nl, nz / nl

        for p, uv in ((p0, uv0), (p1, uv1), (p2, uv2)):
            lines.append(f"v {p[0]:.3f} {p[1]:.3f} {p[2]:.3f}\n")
            lines.append(f"vt {uv[0]:.5f} {uv[1]:.5f}\n")
            lines.append(f"vn {nx:.5f} {ny:.5f} {nz:.5f}\n")
        lines.append(f"f {vid}/{vid}/{vid} {vid+1}/{vid+1}/{vid+1} {vid+2}/{vid+2}/{vid+2}\n")
        vid += 3
        total_tris += 1

    for pts in streams:
        samples: List[Tuple[float, float, float, float]] = []
        s_acc = 0.0
        for i in range(len(pts) - 1):
            ax, az, aw = pts[i]
            bx, bz, bw = pts[i + 1]
            seg_len = math.hypot(bx - ax, bz - az)
            n_sub = max(1, int(math.ceil(seg_len / step)))
            for k in range(n_sub):
                t = k / float(n_sub)
                samples.append((ax + (bx - ax) * t, az + (bz - az) * t, aw + (bw - aw) * t, s_acc + seg_len * t))
            s_acc += seg_len
        samples.append((pts[-1][0], pts[-1][1], pts[-1][2], s_acc))

        if len(samples) < 2:
            continue

        # 5-point cross-section per sample: [left_tuck, left_surf, center_surf, right_surf, right_tuck]
        # Hugging local gully floor on steep slopes while staying dead-level on flat valley beds!
        rings: List[Tuple[Vec3, Vec3, Vec3, Vec3, Vec3, float, float]] = []

        for idx, (sx, sz, hw, sd) in enumerate(samples):
            if idx == 0:
                tx, tz = samples[1][0] - sx, samples[1][1] - sz
            elif idx == len(samples) - 1:
                tx, tz = sx - samples[-2][0], sz - samples[-2][1]
            else:
                tx, tz = samples[idx + 1][0] - samples[idx - 1][0], samples[idx + 1][1] - samples[idx - 1][1]
            tl = math.hypot(tx, tz)
            tx, tz = (1.0, 0.0) if tl < 1e-5 else (tx / tl, tz / tl)
            rx, rz = -tz, tx

            w_surf = hw * 0.85
            w_tuck = hw * 1.25

            lx_s, lz_s = sx - rx * w_surf, sz - rz * w_surf
            rx_s, rz_s = sx + rx * w_surf, sz + rz * w_surf
            lx_t, lz_t = sx - rx * w_tuck, sz - rz * w_tuck
            rx_t, rz_t = sx + rx * w_tuck, sz + rz * w_tuck

            yc_bed = height_fn(sx, sz)
            yl_bed = height_fn(lx_s, lz_s)
            yr_bed = height_fn(rx_s, rz_s)

            # On flat ground, yl_bed == yc_bed == yr_bed -> flat level river at +lift_above_bed.
            # On steep side slopes, clamp each edge strictly within +lift_above_bed of local rock!
            y_mid = yc_bed + lift_above_bed
            y_ls = min(y_mid, yl_bed + lift_above_bed * 0.85)
            y_rs = min(y_mid, yr_bed + lift_above_bed * 0.85)
            # Keep edges slightly above local rock so lava never disappears under the bed either
            if y_ls < yl_bed + 3.0:
                y_ls = yl_bed + 3.0
            if y_rs < yr_bed + 3.0:
                y_rs = yr_bed + 3.0

            y_lt = height_fn(lx_t, lz_t) - 8.0
            y_rt = height_fn(rx_t, rz_t) - 8.0

            rings.append((
                (lx_t, y_lt, lz_t),
                (lx_s, y_ls, lz_s),
                (sx,   y_mid, sz),
                (rx_s, y_rs, rz_s),
                (rx_t, y_rt, rz_t),
                w_surf,
                sd,
            ))

        for idx in range(len(rings) - 1):
            lt0, ls0, c0, rs0, rt0, w0, s0 = rings[idx]
            lt1, ls1, c1, rs1, rt1, w1, s1 = rings[idx + 1]

            v0 = s0 / uv_scale
            v1 = s1 / uv_scale
            # Continuous centered U coordinates across width changes!
            ul0, ur0 = -w0 / uv_scale, w0 / uv_scale
            ul1, ur1 = -w1 / uv_scale, w1 / uv_scale
            ult0, urt0 = -(w0 * 1.45) / uv_scale, (w0 * 1.45) / uv_scale
            ult1, urt1 = -(w1 * 1.45) / uv_scale, (w1 * 1.45) / uv_scale

            # Left half of glowing surface
            emit_tri(ls0, ls1, c1, (ul0, v0), (ul1, v1), (0.0, v1))
            emit_tri(ls0, c1,  c0, (ul0, v0), (0.0, v1), (0.0, v0))
            # Right half of glowing surface
            emit_tri(c0,  c1,  rs1, (0.0, v0), (0.0, v1), (ur1, v1))
            emit_tri(c0,  rs1, rs0, (0.0, v0), (ur1, v1), (ur0, v0))
            # Left tucked skirt cleanly buried into basalt bank
            emit_tri(lt0, lt1, ls1, (ult0, v0), (ult1, v1), (ul1, v1))
            emit_tri(lt0, ls1, ls0, (ult0, v0), (ul1, v1), (ul0, v0))
            # Right tucked skirt cleanly buried into basalt bank
            emit_tri(rs0, rs1, rt1, (ur0, v0), (ur1, v1), (urt1, v1))
            emit_tri(rs0, rt1, rt0, (ur0, v0), (urt1, v1), (urt0, v0))

    out.write_text("".join(lines), encoding="utf-8")
    return out, total_tris
