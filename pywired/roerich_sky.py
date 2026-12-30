#!/usr/bin/env python3
"""
roerich_sky.py — "Roerich-inspired Bryce 2026" 3D-raymarched procedural
6-face cubemap generator for 3dyne Legacy Engine.

Combines:
  - Nicholas Roerich's Himalayan mountainscapes: monumental 3D crystalline
    pyramidal massifs, real cast mountain shadows, stratified lapis /
    ultramarine / indigo aerial perspective, luminous glacier-snow ridges,
    and surreal twilight amethyst-rose & glacier-silver horizon bands.
  - Bryce 3D's dramatic procedural sky domes: perspective-projected volumetric
    cloud strata, crisp starfield, and a cratered moon aligned with the map's
    directional sky_light_dir.

Outputs 6 seamless 24-bit uncompressed TGA faces (lt, ft, rt, bk, up, dn)
matching r_sky.cpp and res_gltex.cpp's exact cubemap conventions, plus an
optional equirectangular panoramic preview PNG.
"""

from __future__ import annotations

import argparse
import math
import struct
from pathlib import Path
from typing import Dict, Tuple

import numpy as np
from PIL import Image


# ---------------------------------------------------------------------------
# Vectorized 2D / 3D procedural value noise & rotated ridged multifractals
# ---------------------------------------------------------------------------

def _hash2(ix: np.ndarray, iy: np.ndarray, seed: int) -> np.ndarray:
    n = (
        ix.astype(np.int64) * 374761393
        + iy.astype(np.int64) * 668265263
        + int(seed) * 1442695041
    )
    n = (n ^ (n >> 13)) * 1274126177
    n = n ^ (n >> 16)
    return (n & 0x7FFFFFFF).astype(np.float32) / float(0x7FFFFFFF)


def _hash3(ix: np.ndarray, iy: np.ndarray, iz: np.ndarray, seed: int) -> np.ndarray:
    n = (
        ix.astype(np.int64) * 374761393
        + iy.astype(np.int64) * 668265263
        + iz.astype(np.int64) * 2147483647
        + int(seed) * 1442695041
    )
    n = (n ^ (n >> 13)) * 1274126177
    n = n ^ (n >> 16)
    return (n & 0x7FFFFFFF).astype(np.float32) / float(0x7FFFFFFF)


def value_noise2(x: np.ndarray, y: np.ndarray, seed: int = 0) -> np.ndarray:
    ix = np.floor(x).astype(np.int64)
    iy = np.floor(y).astype(np.int64)
    fx = (x - ix).astype(np.float32)
    fy = (y - iy).astype(np.float32)
    ux = fx * fx * (3.0 - 2.0 * fx)
    uy = fy * fy * (3.0 - 2.0 * fy)

    v00 = _hash2(ix, iy, seed)
    v10 = _hash2(ix + 1, iy, seed)
    v01 = _hash2(ix, iy + 1, seed)
    v11 = _hash2(ix + 1, iy + 1, seed)

    nx0 = v00 + (v10 - v00) * ux
    nx1 = v01 + (v11 - v01) * ux
    return nx0 + (nx1 - nx0) * uy


def fbm2(x: np.ndarray, y: np.ndarray, octaves: int = 5, seed: int = 0) -> np.ndarray:
    val = np.zeros_like(x, dtype=np.float32)
    amp = 0.5
    freq = 1.0
    norm = 0.0
    # Rotate each octave to eliminate axis-aligned grid artifacts
    c, s = 0.80, 0.60
    px, py = x, y
    for o in range(octaves):
        val += amp * value_noise2(px * freq, py * freq, seed + o * 131)
        norm += amp
        nx = c * px - s * py
        ny = s * px + c * py
        px, py = nx, ny
        freq *= 2.03
        amp *= 0.5
    return val / norm


def _smoothstep(e0: float, e1: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _lerp3(a: Tuple[float, float, float], b: Tuple[float, float, float], t: np.ndarray) -> np.ndarray:
    t = np.clip(t, 0.0, 1.0)[..., None]
    aa = np.array(a, dtype=np.float32)
    bb = np.array(b, dtype=np.float32)
    return aa * (1.0 - t) + bb * t


# ---------------------------------------------------------------------------
# 3D Roerich Himalayan Heightfield (vectorized for fast raymarching)
# ---------------------------------------------------------------------------

def himalayan_height(x: np.ndarray, z: np.ndarray, seed: int, octaves: int = 5) -> np.ndarray:
    """
    Monumental Nicholas Roerich Himalayan massif heightfield in km units.
    Camera sits at (0, 0.72, 0) surrounded by concentric crystalline peaks
    and deep mist-filled valleys.
    """
    r = np.hypot(x, z)
    # Keep immediate central basin clear so surrounding ranges rise dramatically
    basin_mask = _smoothstep(2.2, 6.2, r)
    # Progressive altitude growth with distance so far Himalayan spires tower behind near ridges
    dist_gain = 1.65 + 4.80 * _smoothstep(4.5, 24.0, r)

    # Gentle domain warp for natural curved tectonic ridges
    wx = (value_noise2(x * 0.085 + 3.1, z * 0.085 - 2.7, seed + 19) - 0.5) * 2.4
    wz = (value_noise2(x * 0.085 - 5.3, z * 0.085 + 4.1, seed + 37) - 0.5) * 2.4
    px = (x + wx) * 0.145
    pz = (z + wz) * 0.145

    h = np.zeros_like(x, dtype=np.float32)
    amp = 1.0
    weight = np.ones_like(x, dtype=np.float32)
    norm = 0.0
    c, s = 0.80, 0.60

    for o in range(octaves):
        n = value_noise2(px + 11.3 * o, pz - 7.9 * o, seed + 101 + o * 173)
        # Sharp ridged tent (pyramidal Himalayan arêtes!)
        ridge = 1.0 - np.abs(n * 2.0 - 1.0)
        ridge = ridge * ridge
        # Multifractal sharpening: ridges grow finer ribs along upper slopes
        ridge *= weight
        weight = np.clip(ridge * 1.65 + 0.25, 0.25, 1.0)
        h += amp * ridge
        norm += amp
        # Rotate & scale octave
        nx = (c * px - s * pz) * 2.06
        nz = (s * px + c * pz) * 2.06
        px, pz = nx, nz
        amp *= 0.47

    h = h / norm
    # Carve deep dramatic glacial valleys between towering pyramidal peaks
    h = np.power(np.clip(h, 0.0, 1.0), 1.32)

    # Broad concentric range waves (creates distinct overlapping Roerich mountain walls!)
    ring_wave = 0.72 + 0.28 * np.sin(r * 0.52 + value_noise2(x * 0.12, z * 0.12, seed + 881) * 3.5)

    return h * dist_gain * basin_mask * ring_wave


def raymarch_roerich_mountains(
    dirs: np.ndarray,
    pal: dict,
    seed: int,
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Vectorized 3D raymarch of the surrounding Himalayan mountainscape.
    Returns (mountain_rgb, hit_mask) of shapes (H, W, 3) and (H, W).
    """
    h_img, w_img, _ = dirs.shape
    out_rgb = np.zeros((h_img, w_img, 3), dtype=np.float32)
    out_mask = np.zeros((h_img, w_img), dtype=np.float32)

    dx_all = dirs[..., 0]
    dy_all = dirs[..., 1]
    dz_all = dirs[..., 2]

    # Only rays that can possibly intersect terrain (below max mountain elevation ~0.30)
    cand = dy_all < 0.30
    if not np.any(cand):
        return out_rgb, out_mask

    dx = dx_all[cand]
    dy = dy_all[cand]
    dz = dz_all[cand]
    n_rays = dx.shape[0]

    cam_y = np.float32(0.72)
    t_min = 2.0
    t_max = 36.0
    n_steps = 76
    # Logarithmic step table: fine resolution near foothills, wide reach to 36 km spires
    t_vals = np.geomspace(t_min, t_max, n_steps).astype(np.float32)

    hit = np.zeros(n_rays, dtype=bool)
    t_hit = np.full(n_rays, t_max, dtype=np.float32)
    t_prev = np.full(n_rays, t_min, dtype=np.float32)

    # Coarse logarithmic march
    active = np.ones(n_rays, dtype=bool)
    prev_t = np.float32(t_min)
    for t_cur in t_vals:
        if not np.any(active):
            break
        idx = np.nonzero(active)[0]
        rx = dx[idx] * t_cur
        ry = cam_y + dy[idx] * t_cur
        rz = dz[idx] * t_cur
        # Quick upper-envelope cull (max possible terrain height ~ 6.8 km)
        below_env = ry < 6.8
        if not np.any(below_env):
            prev_t = t_cur
            continue
        sub_idx = idx[below_env]
        th = himalayan_height(rx[below_env], rz[below_env], seed, octaves=4)
        crossed = ry[below_env] <= th
        if np.any(crossed):
            hit_idx = sub_idx[crossed]
            hit[hit_idx] = True
            t_hit[hit_idx] = t_cur
            t_prev[hit_idx] = prev_t
            active[hit_idx] = False
        prev_t = t_cur

    if not np.any(hit):
        return out_rgb, out_mask

    # 4-step binary refinement for razor-sharp silhouettes and accurate normals
    h_idx = np.nonzero(hit)[0]
    lo = t_prev[h_idx].copy()
    hi = t_hit[h_idx].copy()
    hdx, hdy, hdz = dx[h_idx], dy[h_idx], dz[h_idx]

    for _ in range(4):
        mid = 0.5 * (lo + hi)
        ry = cam_y + hdy * mid
        th = himalayan_height(hdx * mid, hdz * mid, seed, octaves=5)
        is_below = ry <= th
        hi = np.where(is_below, mid, hi)
        lo = np.where(is_below, lo, mid)

    tf = 0.5 * (lo + hi)
    hx = hdx * tf
    hz = hdz * tf
    hy = himalayan_height(hx, hz, seed, octaves=5)

    # Exact 3D surface normal via central finite differences (scale eps with distance)
    eps = np.maximum(0.035, tf * 0.0045)
    h_px = himalayan_height(hx + eps, hz, seed, octaves=5)
    h_mx = himalayan_height(hx - eps, hz, seed, octaves=5)
    h_pz = himalayan_height(hx, hz + eps, seed, octaves=5)
    h_mz = himalayan_height(hx, hz - eps, seed, octaves=5)
    nx = -(h_px - h_mx) / (2.0 * eps)
    nz = -(h_pz - h_mz) / (2.0 * eps)
    ny = np.ones_like(nx, dtype=np.float32)
    nlen = np.sqrt(nx * nx + ny * ny + nz * nz)
    nx /= nlen
    ny /= nlen
    nz /= nlen

    # Directional light & 12-step cast shadow march toward moon/sun!
    moon_v = np.array(pal["moon_to"], dtype=np.float32)
    moon_v /= np.linalg.norm(moon_v)
    ndotl = np.clip(nx * moon_v[0] + ny * moon_v[1] + nz * moon_v[2], 0.0, 1.0)

    # Cast soft/crisp mountain shadows from neighboring massifs
    shadow = np.ones_like(tf, dtype=np.float32)
    st_steps = np.geomspace(0.18, 9.5, 12).astype(np.float32)
    for st in st_steps:
        sx = hx + moon_v[0] * st
        sy = hy + moon_v[1] * st + 0.04
        sz = hz + moon_v[2] * st
        sh = himalayan_height(sx, sz, seed, octaves=4)
        occ = _smoothstep(-0.02, 0.22, sh - sy)
        shadow = np.minimum(shadow, 1.0 - occ * 0.88)

    # Nicholas Roerich painterly faceted shading:
    # - Shadow planes sink into saturated deep lapis/ultramarine (never flat grey!)
    # - Lit planes catch stark crisp directional light with subtle micro-strata
    lit_amt = np.clip(ndotl * shadow * 1.35, 0.0, 1.0)
    # Slight sculptural facet sharpening (Roerich planar mountain brushwork)
    lit_amt = _smoothstep(0.06, 0.82, lit_amt)

    # Snow & glacier frost on high peaks, ridges, and less-vertical shoulders
    snow_noise = fbm2(hx * 0.55, hz * 0.55, octaves=3, seed=seed + 607)
    snow_line = 2.05 + 0.75 * snow_noise - 0.55 * _smoothstep(8.0, 28.0, tf)
    snow_mask = _smoothstep(snow_line - 0.45, snow_line + 0.55, hy) * _smoothstep(0.32, 0.74, ny)
    snow_mask = np.clip(snow_mask, 0.0, 1.0)

    # Rock + Snow base colors
    rock_col = _lerp3(pal["mtn_rock_shadow"], pal["mtn_rock_lit"], lit_amt)
    snow_col = _lerp3(pal["mtn_snow_shadow"], pal["mtn_snow_lit"], lit_amt)
    col = rock_col * (1.0 - snow_mask)[..., None] + snow_col * snow_mask[..., None]

    # Subtle icy/twilight rim bounce along high ridge crests facing the sky
    ridge_rim = _smoothstep(1.8, 5.2, hy) * (0.25 + 0.75 * lit_amt)
    col += np.array(pal["mtn_rim"], dtype=np.float32) * (ridge_rim * 0.22)[..., None]

    # --- Iconic Nicholas Roerich Stratified Aerial Perspective ---
    # 1) Valley-floor mist fills low troughs between ranges, separating ridges into clear depth planes!
    valley_mist = np.exp(-np.maximum(hy - 0.15, 0.0) * 0.82) * _smoothstep(2.5, 11.0, tf)
    # 2) Distance color-band progression: near obsidian -> mid lapis -> far violet-amethyst haze
    dist_t = _smoothstep(3.0, 34.0, tf)
    az = np.arctan2(hdx, hdz)
    moon_az = math.atan2(float(moon_v[0]), float(moon_v[2]))
    az_align = 0.5 + 0.5 * np.cos(az - moon_az)

    mist_near = np.array(pal["mist_near"], dtype=np.float32)
    mist_far = _lerp3(pal["mist_far_cool"], pal["mist_far_warm"], np.power(az_align, 1.6))
    atm_col = mist_near * (1.0 - dist_t)[..., None] + mist_far * dist_t[..., None]

    # Combine distance haze + valley mist (high summits stay crisp against the twilight sky!)
    peak_clarity = 1.0 - 0.42 * _smoothstep(2.4, 5.8, hy)
    fog_amt = np.clip(dist_t * 0.74 * peak_clarity + valley_mist * 0.52, 0.0, 0.90)
    col = col * (1.0 - fog_amt)[..., None] + atm_col * fog_amt[..., None]

    # Blend lower basin cleanly into ground_mist below horizon (-0.02..-0.12)
    low_t = _smoothstep(-0.015, -0.11, np.arcsin(np.clip(hdy, -1.0, 1.0)))
    col = col * (1.0 - low_t)[..., None] + np.array(pal["ground_mist"], dtype=np.float32) * low_t[..., None]

    # Scatter back into full (H, W) buffers
    cand_indices = np.nonzero(cand)
    out_rgb[cand_indices[0][h_idx], cand_indices[1][h_idx]] = col
    out_mask[cand_indices[0][h_idx], cand_indices[1][h_idx]] = 1.0
    return out_rgb, out_mask


# ---------------------------------------------------------------------------
# Palettes
# ---------------------------------------------------------------------------

PALETTES: Dict[str, dict] = {
    "roerich_phobos": {
        # Nocturnal Himalayan Lapis / Ultramarine with surreal twilight amethyst-rose
        # & cold glacier-silver horizon — aligned with crater_outpost's opening view!
        "moon_to": (0.46, 0.34, 0.82),
        "zenith": (0.010, 0.016, 0.052),
        "mid_sky": (0.032, 0.058, 0.160),
        "horizon_cool": (0.072, 0.112, 0.255),
        "horizon_twilight": (0.255, 0.175, 0.285),
        "horizon_gold": (0.330, 0.225, 0.220),
        "ground_mist": (0.042, 0.060, 0.145),
        "cloud_dark": (0.022, 0.036, 0.092),
        "cloud_lit": (0.285, 0.295, 0.435),
        "cloud_rim": (0.460, 0.355, 0.450),
        "moon_color": (0.90, 0.93, 1.00),
        "moon_halo": (0.16, 0.22, 0.42),
        "star_density": 1.0,
        # 3D Mountain shading (Roerich nocturnal Himalayan lapis + silver frost)
        "mtn_rock_shadow": (0.022, 0.036, 0.105),
        "mtn_rock_lit": (0.145, 0.185, 0.340),
        "mtn_snow_shadow": (0.095, 0.135, 0.295),
        "mtn_snow_lit": (0.520, 0.555, 0.750),
        "mtn_rim": (0.45, 0.38, 0.62),
        "mist_near": (0.042, 0.060, 0.145),
        "mist_far_cool": (0.095, 0.135, 0.290),
        "mist_far_warm": (0.235, 0.185, 0.315),
    },
    "roerich_dawn": {
        # Kangchenjunga Dawn: fiery crimson-gold horizon, surreal turquoise upper sky,
        # vivid ultramarine & violet-rose faceted Himalayan spires.
        "moon_to": (0.55, 0.24, 0.62),
        "zenith": (0.042, 0.112, 0.215),
        "mid_sky": (0.105, 0.238, 0.355),
        "horizon_cool": (0.335, 0.255, 0.330),
        "horizon_twilight": (0.760, 0.320, 0.245),
        "horizon_gold": (0.960, 0.660, 0.330),
        "ground_mist": (0.100, 0.105, 0.225),
        "cloud_dark": (0.155, 0.122, 0.228),
        "cloud_lit": (0.860, 0.455, 0.325),
        "cloud_rim": (1.000, 0.790, 0.490),
        "moon_color": (1.00, 0.90, 0.70),
        "moon_halo": (0.72, 0.36, 0.22),
        "star_density": 0.25,
        # 3D Mountain shading (Roerich Kangchenjunga ultramarine + fiery crimson-gold snow!)
        "mtn_rock_shadow": (0.065, 0.085, 0.235),
        "mtn_rock_lit": (0.480, 0.295, 0.380),
        "mtn_snow_shadow": (0.220, 0.215, 0.460),
        "mtn_snow_lit": (0.980, 0.720, 0.520),
        "mtn_rim": (1.00, 0.62, 0.38),
        "mist_near": (0.100, 0.105, 0.225),
        "mist_far_cool": (0.220, 0.195, 0.390),
        "mist_far_warm": (0.640, 0.340, 0.320),
    },
}


# ---------------------------------------------------------------------------
# Full Sky + Clouds + Moon + 3D Raymarched Roerich Himalayas Evaluator
# ---------------------------------------------------------------------------

def evaluate_sky(dirs: np.ndarray, pal: dict, seed: int = 1998) -> np.ndarray:
    dx = dirs[..., 0]
    dy = dirs[..., 1]
    dz = dirs[..., 2]

    moon_v = np.array(pal["moon_to"], dtype=np.float32)
    moon_v /= np.linalg.norm(moon_v)
    moon_az = math.atan2(float(moon_v[0]), float(moon_v[2]))

    theta = np.arctan2(dx, dz)
    el = np.arcsin(np.clip(dy, -1.0, 1.0))
    moon_dot = np.clip(dx * moon_v[0] + dy * moon_v[1] + dz * moon_v[2], -1.0, 1.0)
    az_align = 0.5 + 0.5 * np.cos(theta - moon_az)

    # 1. Sky dome gradient
    sky_top = _lerp3(pal["mid_sky"], pal["zenith"], _smoothstep(0.18, 0.85, dy))
    sky_low = _lerp3(pal["horizon_cool"], pal["mid_sky"], _smoothstep(0.0, 0.34, dy))
    blend_y = _smoothstep(0.16, 0.48, dy)[..., None]
    col = sky_low * (1.0 - blend_y) + sky_top * blend_y

    # Roerich twilight horizon glow band
    twi_band = np.exp(-np.power((el - 0.045) / 0.115, 2.0)) * (0.45 + 0.55 * az_align)
    gold_band = np.exp(-np.power((el - 0.025) / 0.075, 2.0)) * np.power(az_align, 2.2)
    col = col * (1.0 - 0.65 * twi_band)[..., None] + np.array(pal["horizon_twilight"], dtype=np.float32) * (0.65 * twi_band)[..., None]
    col += np.array(pal["horizon_gold"], dtype=np.float32) * (0.42 * gold_band)[..., None]

    # Subtle cosmic lapis-violet nebula ribbon high in the night sky
    neb_u = dx * 2.1 + dz * 1.4
    neb_v = dz * 2.1 - dx * 1.4
    neb = fbm2(neb_u + 3.1, neb_v - 4.7, octaves=4, seed=seed + 17)
    neb_mask = _smoothstep(0.48, 0.78, neb) * _smoothstep(0.12, 0.65, dy)
    col += np.array([0.040, 0.052, 0.125], dtype=np.float32) * neb_mask[..., None]

    # 2. Crisp procedural starfield (3D direction hash -> zero zenith pinching)
    if pal["star_density"] > 0.0:
        star_vis = _smoothstep(0.06, 0.32, dy) * pal["star_density"]
        for scale, thresh, boost in ((115.0, 0.9968, 0.95), (210.0, 0.9978, 0.55)):
            sx = np.floor(dx * scale)
            sy = np.floor(dy * scale)
            sz = np.floor(dz * scale)
            h_s = _hash3(sx, sy, sz, seed + int(scale))
            fx = (dx * scale - sx) - 0.5
            fy = (dy * scale - sy) - 0.5
            fz = (dz * scale - sz) - 0.5
            r2 = fx * fx + fy * fy + fz * fz
            bright = np.clip((h_s - thresh) / (1.0 - thresh), 0.0, 1.0)
            dot = np.exp(-r2 * 22.0) * bright * boost * star_vis
            temp = _hash3(sx + 19, sy - 7, sz + 31, seed + 555)
            star_rgb = np.stack([
                0.78 + 0.22 * temp,
                0.86 + 0.10 * (1.0 - np.abs(temp - 0.5) * 2.0),
                1.00 - 0.24 * temp,
            ], axis=-1)
            col += star_rgb * dot[..., None]

    # 3. Cratered Moon / Phobos Disc + Atmospheric Halo
    moon_ang = np.arccos(np.clip(moon_dot, -1.0, 1.0))
    moon_radius = 0.035
    halo_wide = np.exp(-moon_ang / 0.24) * 0.42 + np.exp(-moon_ang / 0.072) * 0.55
    col += np.array(pal["moon_halo"], dtype=np.float32) * halo_wide[..., None] * _smoothstep(-0.04, 0.08, dy)[..., None]

    disc = 1.0 - _smoothstep(moon_radius * 0.92, moon_radius * 1.05, moon_ang)
    if np.any(disc > 0.001):
        up_ref = np.array([0.0, 1.0, 0.0], dtype=np.float32)
        m_right = np.cross(up_ref, moon_v)
        m_right /= np.linalg.norm(m_right)
        m_up = np.cross(moon_v, m_right)
        mu = (dx * m_right[0] + dy * m_right[1] + dz * m_right[2]) / moon_radius
        mv = (dx * m_up[0] + dy * m_up[1] + dz * m_up[2]) / moon_radius
        r_disc = np.clip(mu * mu + mv * mv, 0.0, 1.0)
        limb = 0.82 + 0.18 * np.sqrt(1.0 - r_disc * 0.80)
        mare = 0.80 + 0.20 * fbm2(mu * 3.4 + 4.1, mv * 3.4 - 2.3, octaves=4, seed=seed + 77)
        moon_rgb = np.array(pal["moon_color"], dtype=np.float32) * (limb * mare)[..., None]
        col = col * (1.0 - disc)[..., None] + moon_rgb * disc[..., None]

    # 4. Bryce 3D Volumetric Perspective Cloud Strata
    cloud_plane_y = np.maximum(dy, 0.015) + 0.145
    cu = (dx / cloud_plane_y) * 0.72
    cv = (dz / cloud_plane_y) * 0.72
    w1 = fbm2(cu * 0.85 + 2.3, cv * 0.85 - 5.1, octaves=4, seed=seed + 301)
    w2 = fbm2(cu * 0.85 - 6.7, cv * 0.85 + 1.9, octaves=4, seed=seed + 409)
    c_raw = fbm2(cu * 1.35 + (w1 - 0.5) * 1.35, cv * 1.95 + (w2 - 0.5) * 1.15, octaves=5, seed=seed + 521)
    c_high = fbm2(cu * 2.4 + 9.2, cv * 3.1 - 3.4, octaves=4, seed=seed + 613)
    c_dens = _smoothstep(0.47, 0.76, c_raw) * 0.75 + _smoothstep(0.56, 0.82, c_high) * 0.26
    c_fade = _smoothstep(0.01, 0.16, dy) * (1.0 - 0.35 * _smoothstep(0.55, 0.95, dy))
    # Let the moon shine softly through thin clouds
    c_alpha = np.clip(c_dens * c_fade * 0.80 * (1.0 - 0.45 * disc), 0.0, 0.85)

    c_lit_sample = fbm2(
        cu * 1.35 + (w1 - 0.5) * 1.35 + moon_v[0] * 0.14,
        cv * 1.95 + (w2 - 0.5) * 1.15 + moon_v[2] * 0.14,
        octaves=4,
        seed=seed + 521,
    )
    c_edge = np.clip((c_raw - c_lit_sample) * 3.5 + 0.35, 0.0, 1.0)
    silver_lining = np.power(np.clip(moon_dot * 0.5 + 0.5, 0.0, 1.0), 3.0)
    c_col = _lerp3(pal["cloud_dark"], pal["cloud_lit"], c_edge * (0.45 + 0.55 * silver_lining))
    c_col += np.array(pal["cloud_rim"], dtype=np.float32) * (c_edge * silver_lining * 0.65)[..., None]
    col = col * (1.0 - c_alpha)[..., None] + c_col * c_alpha[..., None]

    # Below horizon fallback before mountain raymarch
    ground_t = _smoothstep(0.01, -0.09, el)
    col = col * (1.0 - ground_t)[..., None] + np.array(pal["ground_mist"], dtype=np.float32) * ground_t[..., None]

    # 5. Real 3D Raymarched Nicholas Roerich Himalayan Mountains!
    mtn_rgb, mtn_mask = raymarch_roerich_mountains(dirs, pal, seed=seed)
    col = col * (1.0 - mtn_mask)[..., None] + mtn_rgb * mtn_mask[..., None]

    col = np.clip(col, 0.0, 1.0)
    col = np.power(col, 0.95)
    return col


# ---------------------------------------------------------------------------
# 3dyne cubemap face definitions (exact match to r_sky.cpp & res_gltex.cpp)
# ---------------------------------------------------------------------------

def face_ray_dirs(face: str, size: int) -> np.ndarray:
    lin = (np.arange(size, dtype=np.float32) + 0.5) / float(size)
    u, v = np.meshgrid(lin, lin)

    if face == "lt":
        x = np.full_like(u, -1.0)
        y = 1.0 - 2.0 * v
        z = -1.0 + 2.0 * u
    elif face == "ft":
        x = -1.0 + 2.0 * u
        y = 1.0 - 2.0 * v
        z = np.full_like(u, 1.0)
    elif face == "rt":
        x = np.full_like(u, 1.0)
        y = 1.0 - 2.0 * v
        z = 1.0 - 2.0 * u
    elif face == "bk":
        x = 1.0 - 2.0 * u
        y = 1.0 - 2.0 * v
        z = np.full_like(u, -1.0)
    elif face == "up":
        x = -1.0 + 2.0 * u
        y = np.full_like(u, 1.0)
        z = -1.0 + 2.0 * v
    elif face == "dn":
        x = -1.0 + 2.0 * u
        y = np.full_like(u, -1.0)
        z = 1.0 - 2.0 * v
    else:
        raise ValueError(f"Unknown face: {face}")

    d = np.stack([x, y, z], axis=-1)
    d /= np.linalg.norm(d, axis=-1, keepdims=True)
    return d


def write_3dyne_tga(path: Path, rgb_f32: np.ndarray) -> None:
    h, w, _ = rgb_f32.shape
    u8 = np.clip(np.round(rgb_f32 * 255.0), 0, 255).astype(np.uint8)
    bgr = u8[::-1, :, ::-1].copy()
    header = struct.pack(
        "<BBBHHBHHHHBB",
        0, 0, 2,
        0, 0, 0,
        0, 0,
        w, h,
        24, 0x20,
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as f:
        f.write(header)
        f.write(bgr.tobytes())


def render_panorama_preview(path: Path, pal: dict, width: int = 1024, height: int = 448, seed: int = 1998) -> None:
    u = (np.arange(width, dtype=np.float32) + 0.5) / float(width)
    v = (np.arange(height, dtype=np.float32) + 0.5) / float(height)
    uu, vv = np.meshgrid(u, v)
    theta = (uu - 0.5) * 2.0 * math.pi
    el = (0.55 - vv * 0.80) * (math.pi * 0.5)
    dx = np.cos(el) * np.sin(theta)
    dy = np.sin(el)
    dz = np.cos(el) * np.cos(theta)
    dirs = np.stack([dx, dy, dz], axis=-1)
    rgb = evaluate_sky(dirs, pal, seed=seed)
    u8 = np.clip(np.round(rgb * 255.0), 0, 255).astype(np.uint8)
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(u8, mode="RGB").save(path)


def generate_skybox(
    out_dir: Path,
    preset: str = "roerich_phobos",
    size: int = 512,
    seed: int = 1998,
    preview_path: Path | None = None,
) -> None:
    if preset not in PALETTES:
        raise ValueError(f"Unknown preset '{preset}'. Available: {sorted(PALETTES)}")
    pal = PALETTES[preset]
    out_dir.mkdir(parents=True, exist_ok=True)

    for face in ("lt", "ft", "rt", "bk", "up", "dn"):
        dirs = face_ray_dirs(face, size)
        rgb = evaluate_sky(dirs, pal, seed=seed)
        write_3dyne_tga(out_dir / f"{face}.tga", rgb)
        print(f"  wrote {out_dir / f'{face}.tga'} ({size}x{size})")

    if preview_path is not None:
        render_panorama_preview(preview_path, pal, seed=seed)
        print(f"  wrote panorama preview {preview_path}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Roerich-inspired Bryce 2026 3D-raymarched cubemap generator")
    ap.add_argument("--preset", default="roerich_phobos", choices=sorted(PALETTES))
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--size", type=int, default=512)
    ap.add_argument("--seed", type=int, default=1998)
    ap.add_argument("--preview", type=Path, default=None)
    args = ap.parse_args()
    generate_skybox(args.out_dir, preset=args.preset, size=args.size, seed=args.seed, preview_path=args.preview)


if __name__ == "__main__":
    main()
