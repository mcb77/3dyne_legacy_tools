#!/usr/bin/env python3
"""
roerich_sky.py — "Roerich-inspired Bryce 2026" 3D-raymarched procedural
terrain & 6-face cubemap generator for 3dyne Legacy Engine.

Terrain styles:
  - "monolith": Smooth, steep-sided towering domes & karst inselbergs rising
    30-42 deg above a dark undulating plain — faithfully reproducing & elevating
    the iconic late-90s Bryce 3D look of sky4_dark / sky4_bright.
  - "roerich_massif": Broad, monumental pyramidal Himalayan ridges with crisp
    planar facets, snow-draped summits, and sweeping glacial valleys inspired
    by Nicholas Roerich's Kangchenjunga & Tibet paintings.
  - "himalaya": Sharp alpine ridged multifractal spires.

Sky styles:
  - "overcast_bryce": Thick, moody billowing Bryce 3D stratus cloud deck with
    luminous hidden light breaks and heavy valley mist (sky4_dark / sky4_bright).
  - "twilight_roerich": Dramatic stratified Roerich color-band sky, perspective
    cloud ribbons, crisp starfield, and optional cratered moon/sun disc.

Outputs 6 seamless 24-bit uncompressed TGA faces (lt, ft, rt, bk, up, dn)
matching r_sky.cpp and res_gltex.cpp's exact cubemap conventions, plus an
optional equirectangular panoramic preview PNG.
"""

from __future__ import annotations

import argparse
import json
import math
import struct
from pathlib import Path
from typing import Dict, Optional, Tuple

import numpy as np
from PIL import Image


# ---------------------------------------------------------------------------
# Vectorized 2D / 3D procedural value noise & fBM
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


def _smax(a: np.ndarray, b: np.ndarray, k: float) -> np.ndarray:
    """Polynomial smooth maximum for organic overlapping Bryce mountain domes."""
    h = np.maximum(k - np.abs(a - b), 0.0) / k
    return np.maximum(a, b) + h * h * k * 0.25


def _tempera_step(x: np.ndarray, bands: float = 4.5, sharpness: float = 0.42) -> np.ndarray:
    """
    Nicholas Roerich tempera planar-facet tonal stepping:
    organizes smooth light gradients into bold, sculptural painterly registers
    without harsh 8-bit posterization.
    """
    xc = np.clip(x, 0.0, 1.0)
    s = xc * bands
    f = np.floor(s)
    frac = s - f
    stepped = (f + _smoothstep(0.16, 0.84, frac)) / bands
    return xc * (1.0 - sharpness) + stepped * sharpness


# ---------------------------------------------------------------------------
# Terrain Heightfields (3 selectable styles)
# ---------------------------------------------------------------------------

def _voronoi_domes(
    x: np.ndarray,
    z: np.ndarray,
    cell_size: float,
    min_h: float,
    max_h: float,
    rad_scale: float,
    seed: int,
    power: float = 1.55,
) -> np.ndarray:
    """
    Smooth monumental Bryce-style parabolic domes scattered on a jittered grid.
    Each dome has a steep, smooth rounded-parabolic silhouette (like sky4_dark / sky4_bright).
    """
    gx = x / cell_size
    gz = z / cell_size
    ix = np.floor(gx).astype(np.int64)
    iz = np.floor(gz).astype(np.int64)

    out = np.zeros_like(x, dtype=np.float32)
    for dz in (-1, 0, 1):
        for dx in (-1, 0, 1):
            cx = ix + dx
            cz = iz + dz
            # Jittered dome center inside cell (kept slightly inset so domes can overlap cleanly)
            jx = cx.astype(np.float32) + 0.16 + 0.68 * _hash2(cx, cz, seed + 11)
            jz = cz.astype(np.float32) + 0.16 + 0.68 * _hash2(cx, cz, seed + 29)
            # Random dome height, radius, and gentle elliptical aspect ratio
            h_rand = _hash2(cx, cz, seed + 53)
            r_rand = _hash2(cx, cz, seed + 97)
            ang_rand = _hash2(cx, cz, seed + 149) * np.float32(math.pi)
            ecc = 0.78 + 0.44 * _hash2(cx, cz, seed + 193)

            # ~20% of cells left low/open so valleys & passes reveal distant domes behind!
            present = (h_rand > 0.18).astype(np.float32)
            dome_h = (min_h + (max_h - min_h) * np.power(h_rand, 1.15)) * present
            dome_r = (0.48 + 0.42 * r_rand) * rad_scale

            ddx = gx - jx
            ddz = gz - jz
            ca = np.cos(ang_rand)
            sa = np.sin(ang_rand)
            u = (ddx * ca + ddz * sa) * ecc
            v = (-ddx * sa + ddz * ca) / ecc
            d2 = (u * u + v * v) / (dome_r * dome_r + 1e-6)

            # Smooth parabolic bell: steep flanks + rounded monolithic summit
            bell = np.power(np.maximum(0.0, 1.0 - d2), power) * dome_h
            out = _smax(out, bell, 0.32)

    return out


def height_monolith(x: np.ndarray, z: np.ndarray, seed: int, detail: bool = True) -> np.ndarray:
    """
    Classic Bryce 3D 'sky4' smooth high monolith domes rising dramatically
    around a gently undulating dark basalt foreground plain.
    Uses broad wide-shouldered inner & outer dome scales (no skinny stalagmites!)
    plus horizontal geological strata & weathered granite relief.
    """
    r = np.hypot(x, z)
    # Keep immediate central plain open (~r < 3.6 km) so dark basalt plain reads clearly
    ring_mask = _smoothstep(3.0, 6.2, r)
    far_mask = _smoothstep(8.5, 14.5, r)

    # Organic domain warp so monolith silhouettes have natural rocky asymmetry
    wx = (value_noise2(x * 0.16 + 4.1, z * 0.16 - 2.3, seed + 7) - 0.5) * 1.45
    wz = (value_noise2(x * 0.16 - 6.7, z * 0.16 + 3.9, seed + 13) - 0.5) * 1.45

    # Inner monumental broad domes (wide aspect like sky4_dark / sky4_bright!)
    d_inner = _voronoi_domes(
        x + wx, z + wz,
        cell_size=7.4, min_h=2.0, max_h=4.6, rad_scale=1.08, seed=seed + 100, power=1.22,
    ) * ring_mask
    # Far giant broad massif domes (scaled proportionally wider so distant peaks stay monumental, never skinny!)
    d_outer = _voronoi_domes(
        x - wz * 0.8, z + wx * 0.8,
        cell_size=12.5, min_h=3.4, max_h=6.8, rad_scale=1.12, seed=seed + 300, power=1.25,
    ) * far_mask
    domes = _smax(d_inner, d_outer, 0.75)

    # Rolling dark basalt foreground plain (visible below horizon just like sky4_dark / sky4_bright!)
    plain = 0.34 * fbm2(x * 0.44 + 1.2, z * 0.44 - 0.8, octaves=4 if detail else 3, seed=seed + 501)
    # Include macro rocky crags in BOTH coarse & fine marches so grazing silhouettes never step-alias!
    dome_amt = _smoothstep(0.35, 1.5, domes)
    crag = (fbm2(x * 0.55 + 7.3, z * 0.55 - 5.1, octaves=3, seed=seed + 701) - 0.5) * 0.48
    h = plain + domes + crag * dome_amt

    if detail:
        fine = (fbm2(x * 1.45 - 3.2, z * 1.45 + 6.4, octaves=3, seed=seed + 773) - 0.5) * 0.14
        strata = np.sin(domes * 4.2 + crag * 5.0) * 0.045
        h += (fine + strata) * dome_amt

    return h


def height_roerich_massif(x: np.ndarray, z: np.ndarray, seed: int, detail: bool = True) -> np.ndarray:
    """
    Broad, heroic Nicholas Roerich Himalayan pyramidal massifs (Kangchenjunga / Tibet):
    monumental triangular mountain architecture with broad sweeping flanks and deep
    mist-filled glacial valleys — grander & less spiky than raw multifractal needles.
    """
    r = np.hypot(x, z)
    basin_mask = _smoothstep(2.4, 6.0, r)
    dist_gain = 1.85 + 4.90 * _smoothstep(4.5, 24.0, r)

    # Low-frequency tectonic domain warp for long sweeping ridgelines
    wx = (value_noise2(x * 0.065 + 2.7, z * 0.065 - 3.1, seed + 19) - 0.5) * 3.2
    wz = (value_noise2(x * 0.065 - 4.9, z * 0.065 + 2.3, seed + 37) - 0.5) * 3.2
    px = (x + wx) * 0.115
    pz = (z + wz) * 0.115

    # Broad pyramidal base (tent ridges with gentler exponent -> wide heroic Roerich slopes!)
    h = np.zeros_like(x, dtype=np.float32)
    amp = 1.0
    norm = 0.0
    c, s = 0.80, 0.60
    octaves = 5 if detail else 4

    for o in range(octaves):
        n = value_noise2(px + 11.3 * o, pz - 7.9 * o, seed + 101 + o * 173)
        # Broad triangular pyramid tent (Roerich's iconic geometric mountain planes)
        ridge = 1.0 - np.abs(n * 2.0 - 1.0)
        ridge = np.power(np.clip(ridge, 0.0, 1.0), 1.35 if o == 0 else 1.55)
        h += amp * ridge
        norm += amp
        nx = (c * px - s * pz) * 2.02
        nz = (s * px + c * pz) * 2.02
        px, pz = nx, nz
        amp *= 0.44

    h = np.power(np.clip(h / norm, 0.0, 1.0), 1.18)

    # Blend in broad concentric massif shoulders so ranges read as monumental walls
    ring_wave = 0.70 + 0.30 * np.sin(r * 0.46 + value_noise2(x * 0.10, z * 0.10, seed + 881) * 3.0)
    plain = 0.18 * fbm2(x * 0.32, z * 0.32, octaves=3, seed=seed + 509)
    return plain + h * dist_gain * basin_mask * ring_wave


def height_himalaya(x: np.ndarray, z: np.ndarray, seed: int, detail: bool = True) -> np.ndarray:
    """Sharp crystalline alpine spires (ridged multifractal)."""
    r = np.hypot(x, z)
    basin_mask = _smoothstep(2.2, 6.2, r)
    dist_gain = 1.65 + 4.80 * _smoothstep(4.5, 24.0, r)

    wx = (value_noise2(x * 0.085 + 3.1, z * 0.085 - 2.7, seed + 19) - 0.5) * 2.4
    wz = (value_noise2(x * 0.085 - 5.3, z * 0.085 + 4.1, seed + 37) - 0.5) * 2.4
    px = (x + wx) * 0.145
    pz = (z + wz) * 0.145

    h = np.zeros_like(x, dtype=np.float32)
    amp = 1.0
    weight = np.ones_like(x, dtype=np.float32)
    norm = 0.0
    c, s = 0.80, 0.60
    octaves = 5 if detail else 4

    for o in range(octaves):
        n = value_noise2(px + 11.3 * o, pz - 7.9 * o, seed + 101 + o * 173)
        ridge = 1.0 - np.abs(n * 2.0 - 1.0)
        ridge = ridge * ridge * weight
        weight = np.clip(ridge * 1.65 + 0.25, 0.25, 1.0)
        h += amp * ridge
        norm += amp
        nx = (c * px - s * pz) * 2.06
        nz = (s * px + c * pz) * 2.06
        px, pz = nx, nz
        amp *= 0.47

    h = np.power(np.clip(h / norm, 0.0, 1.0), 1.32)
    ring_wave = 0.72 + 0.28 * np.sin(r * 0.52 + value_noise2(x * 0.12, z * 0.12, seed + 881) * 3.5)
    return h * dist_gain * basin_mask * ring_wave


def height_obelisk_plain(x: np.ndarray, z: np.ndarray, seed: int, detail: bool = True) -> np.ndarray:
    """
    Surreal crimson monolith desert (homage to 1999 Bryce sky_end1 + Beksiński/Roerich):
    vast dark volcanic pebble/ridge plain studded with jagged tilted obsidian-crimson
    crystal shards and two colossal distant vertical obelisks piercing the sky!
    """
    r = np.hypot(x, z)
    plain_mask = _smoothstep(1.8, 3.8, r)

    # Undulating alien basalt plain with subtle geometric terraced cracks
    plain = 0.22 * fbm2(x * 0.42 + 1.5, z * 0.42 - 2.1, octaves=4 if detail else 3, seed=seed + 501)
    if detail:
        # Subtle Bryce cobblestone / basalt micro-dunes on the near floor
        pebbles = np.abs(value_noise2(x * 2.8, z * 2.8, seed + 557) * 2.0 - 1.0)
        plain += (1.0 - pebbles) * 0.045 * (1.0 - _smoothstep(2.5, 11.0, r))

    # Scattered sharp tilted pyramidal obsidian shards across the desert!
    cell_size = 4.2
    gx = x / cell_size
    gz = z / cell_size
    ix = np.floor(gx).astype(np.int64)
    iz = np.floor(gz).astype(np.int64)
    shards = np.zeros_like(x, dtype=np.float32)

    for dz in (-1, 0, 1):
        for dx in (-1, 0, 1):
            cx = ix + dx
            cz = iz + dz
            present = (_hash2(cx, cz, seed + 41) > 0.56).astype(np.float32)
            jx = cx.astype(np.float32) + 0.22 + 0.56 * _hash2(cx, cz, seed + 61)
            jz = cz.astype(np.float32) + 0.22 + 0.56 * _hash2(cx, cz, seed + 79)
            ang = _hash2(cx, cz, seed + 103) * np.float32(math.pi * 2.0)
            sh_h = (0.75 + 1.55 * _hash2(cx, cz, seed + 131)) * present
            sh_r = 0.14 + 0.16 * _hash2(cx, cz, seed + 157)

            ddx = gx - jx
            ddz = gz - jz
            ca = np.cos(ang)
            sa = np.sin(ang)
            # Triangular/diamond sharp crystal prism footprint
            u = (ddx * ca + ddz * sa) * 1.45
            v = (-ddx * sa + ddz * ca) * 0.82
            d = np.maximum(np.abs(u) + np.abs(v) * 0.85, np.abs(v) * 1.35) / (sh_r + 1e-6)
            cone = np.maximum(0.0, 1.0 - d) * sh_h
            shards = np.maximum(shards, cone)

    # Low distant volcanic rim far out at the horizon
    far_rim = _smoothstep(14.0, 26.0, r) * (0.45 + 0.85 * fbm2(x * 0.14, z * 0.14, octaves=3, seed=seed + 823))

    return plain + shards * plain_mask + far_rim


def eval_terrain_height(x: np.ndarray, z: np.ndarray, style: str, seed: int, detail: bool = True) -> np.ndarray:
    if style == "monolith":
        return height_monolith(x, z, seed, detail=detail)
    elif style == "roerich_massif":
        return height_roerich_massif(x, z, seed, detail=detail)
    elif style == "obelisk_plain":
        return height_obelisk_plain(x, z, seed, detail=detail)
    return height_himalaya(x, z, seed, detail=detail)


# ---------------------------------------------------------------------------
# 3D Raymarching + Shading Engine
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# Shared Roerich-Bryce Terrain Point Shader (used by 2D raymarch & 3D sky_mesh)
# ---------------------------------------------------------------------------

def shade_terrain_points(
    hx: np.ndarray,
    hy: np.ndarray,
    hz: np.ndarray,
    nx: np.ndarray,
    ny: np.ndarray,
    nz: np.ndarray,
    tf: np.ndarray,
    hdx: np.ndarray,
    hdy: np.ndarray,
    hdz: np.ndarray,
    pal: dict,
    seed: int,
    cast_shadows: bool = True,
) -> np.ndarray:
    """
    Evaluate full Roerich-Bryce terrain shading (directional light, optional
    12-step cast shadows, tempera planar stepping, 3-band chromatic depth,
    snow-line marbling, ridge rim light, and stratified atmospheric perspective).
    Coordinates (hx, hy, hz) and ray dir (hdx, hdy, hdz) are in skybox km space.
    """
    style = pal.get("terrain_style", "roerich_massif")
    use_tempera = bool(pal.get("tempera", False))

    # Directional light & optional 12-step cast shadow march
    light_v = np.array(pal["moon_to"], dtype=np.float32)
    light_v /= np.linalg.norm(light_v)
    ndotl = np.clip(nx * light_v[0] + ny * light_v[1] + nz * light_v[2], 0.0, 1.0)

    shadow = np.ones_like(tf, dtype=np.float32)
    if cast_shadows:
        st_steps = np.geomspace(0.18, 9.0, 12).astype(np.float32)
        sh_str = float(pal.get("shadow_strength", 0.85))
        for st in st_steps:
            sx = hx + light_v[0] * st
            sy = hy + light_v[1] * st + 0.05
            sz = hz + light_v[2] * st
            sh = eval_terrain_height(sx, sz, style, seed, detail=False)
            occ = _smoothstep(-0.02, 0.28, sh - sy)
            shadow = np.minimum(shadow, 1.0 - occ * sh_str)

    # Soft hemisphere ambient fill (stronger on overcast Bryce skies!)
    hemi_fill = float(pal.get("hemi_fill", 0.12))
    lit_amt = np.clip(ndotl * shadow * 1.25 + hemi_fill * (0.45 + 0.55 * ny), 0.0, 1.0)
    if use_tempera:
        lit_amt = _smoothstep(0.04, 0.86, lit_amt)
        lit_amt = _tempera_step(
            lit_amt,
            bands=float(pal.get("tempera_bands", 4.5)),
            sharpness=float(pal.get("tempera_sharpness", 0.44)),
        )
    elif style != "monolith":
        lit_amt = _smoothstep(0.05, 0.84, lit_amt)

    # Rock mottling, geological strata & tempera canvas/pigment tooth
    mottle = fbm2(hx * 0.95 + 1.7, hz * 0.95 - 3.3, octaves=4, seed=seed + 607)
    strata_tex = fbm2(hx * 0.55 + hz * 0.35, hy * 2.8, octaves=4, seed=seed + 677)
    rock_vein = fbm2(hx * 1.85 - hy * 0.9, hz * 1.85 + hy * 0.9, octaves=4, seed=seed + 733)

    snow_base_y = float(pal.get("snow_line", 1.85))
    snow_slope = float(pal.get("snow_slope", 0.34))
    snow_line = snow_base_y + 0.85 * (mottle - 0.5) + 0.45 * (strata_tex - 0.5)
    if style != "monolith":
        snow_line -= 0.45 * _smoothstep(8.0, 28.0, tf)
    snow_mask = _smoothstep(snow_line - 0.55, snow_line + 0.65, hy) * _smoothstep(snow_slope, snow_slope + 0.38, ny)
    if style == "monolith":
        patch = _smoothstep(0.28, 0.72, mottle * 0.55 + rock_vein * 0.45)
        snow_mask = np.clip(snow_mask * (0.20 + 1.15 * patch), 0.0, 1.0)
        dark_crag = _smoothstep(0.58, 0.82, rock_vein) * (1.0 - ny * 0.5)
        snow_mask *= (1.0 - 0.65 * dark_crag)
    elif use_tempera:
        # Crisp painted snow-mantle edges & dramatic exposed shadowed rock ribs
        snow_mask = _smoothstep(0.22, 0.74, snow_mask + 0.14 * (mottle - 0.5))

    # Base rock & snow colors (with optional 3-band Roerich chromatic depth!)
    if use_tempera and "band_near_shadow" in pal:
        b_mid_t = _smoothstep(float(pal.get("band_mid_start", 5.5)), float(pal.get("band_mid_end", 13.0)), tf)
        b_far_t = _smoothstep(float(pal.get("band_far_start", 13.5)), float(pal.get("band_far_end", 24.5)), tf)
        sh_near = np.array(pal["band_near_shadow"], dtype=np.float32)
        sh_mid = np.array(pal["band_mid_shadow"], dtype=np.float32)
        sh_far = np.array(pal["band_far_shadow"], dtype=np.float32)
        lt_near = np.array(pal["band_near_lit"], dtype=np.float32)
        lt_mid = np.array(pal["band_mid_lit"], dtype=np.float32)
        lt_far = np.array(pal["band_far_lit"], dtype=np.float32)

        rock_sh = sh_near * (1.0 - b_mid_t)[..., None] + sh_mid * b_mid_t[..., None]
        rock_sh = rock_sh * (1.0 - b_far_t)[..., None] + sh_far * b_far_t[..., None]
        rock_lt = lt_near * (1.0 - b_mid_t)[..., None] + lt_mid * b_mid_t[..., None]
        rock_lt = rock_lt * (1.0 - b_far_t)[..., None] + lt_far * b_far_t[..., None]

        # Subtle tempera pigment brush-tooth variation
        tooth = 0.88 + 0.24 * (strata_tex * 0.6 + rock_vein * 0.4)
        l_t = np.clip(lit_amt * tooth, 0.0, 1.0)[..., None]
        rock_col = rock_sh * (1.0 - l_t) + rock_lt * l_t
    else:
        rock_var = 0.68 + 0.64 * (strata_tex * 0.55 + rock_vein * 0.45) if style == "monolith" else (0.82 + 0.36 * strata_tex)
        rock_col = _lerp3(pal["mtn_rock_shadow"], pal["mtn_rock_lit"], np.clip(lit_amt * rock_var, 0.0, 1.0))

    snow_col = _lerp3(pal["mtn_snow_shadow"], pal["mtn_snow_lit"], np.clip(lit_amt * (0.84 + 0.32 * mottle), 0.0, 1.0))
    col = rock_col * (1.0 - snow_mask)[..., None] + snow_col * snow_mask[..., None]

    # Foreground dark undulating plain tint (distinct from high monolith rock!)
    plain_col = pal.get("plain_color", None)
    if plain_col is not None:
        plain_t = 1.0 - _smoothstep(0.16, 0.46, hy)
        p_shade = (0.48 + 0.72 * lit_amt) * (0.76 + 0.48 * mottle)
        p_rgb = np.array(plain_col, dtype=np.float32) * p_shade[..., None]
        col = col * (1.0 - plain_t)[..., None] + p_rgb * plain_t[..., None]

    # Luminous high-ridge rim light (Roerich's signature glowing Himalayan crests)
    rim_amt = float(pal.get("rim_strength", 0.22))
    if rim_amt > 0.0:
        ridge_rim = _smoothstep(1.8, 5.0, hy) * (0.25 + 0.75 * lit_amt)
        if use_tempera:
            # Extra crisp summit rim highlight where snow/crest catches low sun
            crest = _smoothstep(0.35, 0.85, snow_mask) * _smoothstep(0.25, 0.85, ndotl * shadow)
            ridge_rim = np.clip(ridge_rim + 0.45 * crest, 0.0, 1.35)
        col += np.array(pal["mtn_rim"], dtype=np.float32) * (ridge_rim * rim_amt)[..., None]

    # --- Stratified Atmospheric Perspective & Crisp Bryce Haze ---
    mist_start = float(pal.get("mist_start", 3.0))
    mist_end = float(pal.get("mist_end", 26.0 if style == "monolith" else 34.0))
    valley_scale = float(pal.get("valley_mist_strength", 0.50))
    dist_scale = float(pal.get("dist_mist_strength", 0.76))
    haze_power = float(pal.get("haze_power", 1.0))

    dist_t = np.power(_smoothstep(mist_start, mist_end, tf), haze_power)
    valley_mist = np.exp(-np.maximum(hy - 0.12, 0.0) * float(pal.get("valley_decay", 0.78))) * _smoothstep(mist_start + 1.0, mist_start + 8.5, tf)

    az = np.arctan2(hdx, hdz)
    light_az = math.atan2(float(light_v[0]), float(light_v[2]))
    az_align = 0.5 + 0.5 * np.cos(az - light_az)

    mist_near = np.array(pal["mist_near"], dtype=np.float32)
    mist_far = _lerp3(pal["mist_far_cool"], pal["mist_far_warm"], np.power(az_align, 1.5))
    atm_col = mist_near * (1.0 - dist_t)[..., None] + mist_far * dist_t[..., None]

    peak_clarity = 1.0 - float(pal.get("peak_clarity", 0.38)) * _smoothstep(2.2, 5.6, hy)
    fog_amt = np.clip(dist_t * dist_scale * peak_clarity + valley_mist * valley_scale, 0.0, 0.92)
    near_clear = _smoothstep(mist_start * 0.75, mist_start + 2.8, tf)
    fog_amt *= near_clear
    col = col * (1.0 - fog_amt)[..., None] + atm_col * fog_amt[..., None]

    if plain_col is None:
        low_t = _smoothstep(-0.015, -0.11, np.arcsin(np.clip(hdy, -1.0, 1.0)))
        col = col * (1.0 - low_t)[..., None] + np.array(pal["ground_mist"], dtype=np.float32) * low_t[..., None]

    return np.clip(col, 0.0, 1.0)


def raymarch_mountains(
    dirs: np.ndarray,
    pal: dict,
    seed: int,
) -> Tuple[np.ndarray, np.ndarray]:
    h_img, w_img, _ = dirs.shape
    out_rgb = np.zeros((h_img, w_img, 3), dtype=np.float32)
    out_mask = np.zeros((h_img, w_img), dtype=np.float32)

    style = pal.get("terrain_style", "roerich_massif")
    max_el = float(pal.get("max_ray_dy", 0.58 if style == "monolith" else 0.36))
    cam_y = np.float32(pal.get("cam_y", 0.62 if style == "monolith" else 0.72))
    t_min = float(pal.get("t_min", 0.75 if style == "monolith" else 2.0))
    t_max = float(pal.get("t_max", 28.0 if style == "monolith" else 36.0))
    max_env_y = float(pal.get("max_env_y", 8.5))

    dx_all = dirs[..., 0]
    dy_all = dirs[..., 1]
    dz_all = dirs[..., 2]

    cand = dy_all < max_el
    if not np.any(cand):
        return out_rgb, out_mask

    dx = dx_all[cand]
    dy = dy_all[cand]
    dz = dz_all[cand]
    n_rays = dx.shape[0]

    n_steps = 88 if style == "monolith" else 78
    t_vals = np.geomspace(t_min, t_max, n_steps).astype(np.float32)

    hit = np.zeros(n_rays, dtype=bool)
    t_hit = np.full(n_rays, t_max, dtype=np.float32)
    t_prev = np.full(n_rays, t_min, dtype=np.float32)

    active = np.ones(n_rays, dtype=bool)
    prev_t = np.float32(t_min)
    for t_cur in t_vals:
        if not np.any(active):
            break
        idx = np.nonzero(active)[0]
        ry = cam_y + dy[idx] * t_cur
        below_env = ry < max_env_y
        if not np.any(below_env):
            prev_t = t_cur
            continue
        sub_idx = idx[below_env]
        th = eval_terrain_height(dx[sub_idx] * t_cur, dz[sub_idx] * t_cur, style, seed, detail=False)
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

    # 4-step binary refinement for crisp silhouettes and accurate normals
    h_idx = np.nonzero(hit)[0]
    lo = t_prev[h_idx].copy()
    hi = t_hit[h_idx].copy()
    hdx, hdy, hdz = dx[h_idx], dy[h_idx], dz[h_idx]

    for _ in range(4):
        mid = 0.5 * (lo + hi)
        ry = cam_y + hdy * mid
        th = eval_terrain_height(hdx * mid, hdz * mid, style, seed, detail=True)
        is_below = ry <= th
        hi = np.where(is_below, mid, hi)
        lo = np.where(is_below, lo, mid)

    tf = 0.5 * (lo + hi)
    hx = hdx * tf
    hz = hdz * tf
    hy = eval_terrain_height(hx, hz, style, seed, detail=True)

    # Exact 3D surface normal
    eps = np.maximum(0.030, tf * 0.0042)
    h_px = eval_terrain_height(hx + eps, hz, style, seed, detail=True)
    h_mx = eval_terrain_height(hx - eps, hz, style, seed, detail=True)
    h_pz = eval_terrain_height(hx, hz + eps, style, seed, detail=True)
    h_mz = eval_terrain_height(hx, hz - eps, style, seed, detail=True)
    nx = -(h_px - h_mx) / (2.0 * eps)
    nz = -(h_pz - h_mz) / (2.0 * eps)
    ny = np.ones_like(nx, dtype=np.float32)

    if style == "monolith":
        be = np.float32(0.06)
        b0 = (
            fbm2(hx * 1.6 + hy * 0.7, hz * 1.6 - hy * 0.7, octaves=4, seed=seed + 911) * 0.65
            + fbm2(hx * 0.85, hy * 3.2 + hz * 0.85, octaves=3, seed=seed + 947) * 0.35
        )
        bx = (
            fbm2((hx + be) * 1.6 + hy * 0.7, hz * 1.6 - hy * 0.7, octaves=4, seed=seed + 911) * 0.65
            + fbm2((hx + be) * 0.85, hy * 3.2 + hz * 0.85, octaves=3, seed=seed + 947) * 0.35
        )
        by = (
            fbm2(hx * 1.6 + (hy + be) * 0.7, hz * 1.6 - (hy + be) * 0.7, octaves=4, seed=seed + 911) * 0.65
            + fbm2(hx * 0.85, (hy + be) * 3.2 + hz * 0.85, octaves=3, seed=seed + 947) * 0.35
        )
        bz = (
            fbm2(hx * 1.6 + hy * 0.7, (hz + be) * 1.6 - hy * 0.7, octaves=4, seed=seed + 911) * 0.65
            + fbm2(hx * 0.85, hy * 3.2 + (hz + be) * 0.85, octaves=3, seed=seed + 947) * 0.35
        )
        bump_str = np.float32(0.42) * (1.0 - 0.55 * _smoothstep(8.0, 24.0, tf))
        nx -= ((bx - b0) / be) * bump_str
        ny -= ((by - b0) / be) * bump_str * 0.65
        nz -= ((bz - b0) / be) * bump_str

    nlen = np.sqrt(nx * nx + ny * ny + nz * nz)
    nx /= nlen
    ny /= nlen
    nz /= nlen

    col = shade_terrain_points(
        hx, hy, hz, nx, ny, nz, tf, hdx, hdy, hdz, pal, seed=seed, cast_shadows=True
    )

    cand_indices = np.nonzero(cand)
    out_rgb[cand_indices[0][h_idx], cand_indices[1][h_idx]] = col
    out_mask[cand_indices[0][h_idx], cand_indices[1][h_idx]] = 1.0
    return out_rgb, out_mask


# ---------------------------------------------------------------------------
# Presets: Bryce 3D 'sky4' homages + Nicholas Roerich masterpieces
# ---------------------------------------------------------------------------

PALETTES: Dict[str, dict] = {
    "bryce4_dark": {
        # Faithful 2026 512x512 Bryce 3D homage to sky4_dark:
        # Razor-crisp dark foreground monoliths, deep saturated midnight-cobalt haze
        # separating receding domes cleanly (no milky wash), brooding slate-indigo clouds!
        "terrain_style": "monolith",
        "sky_style": "overcast_bryce",
        "show_moon": False,
        "moon_to": (-0.62, 0.24, -0.74),
        "zenith": (0.095, 0.118, 0.220),
        "mid_sky": (0.140, 0.170, 0.300),
        "horizon_cool": (0.155, 0.190, 0.325),
        "horizon_twilight": (0.205, 0.260, 0.390),
        "horizon_gold": (0.330, 0.415, 0.490),   # eerie faint moonlight break behind peaks
        "ground_mist": (0.10, 0.10, 0.12),
        "cloud_dark": (0.055, 0.072, 0.158),
        "cloud_lit": (0.215, 0.240, 0.345),
        "cloud_rim": (0.315, 0.370, 0.470),
        "moon_color": (0.80, 0.88, 1.00),
        "moon_halo": (0.16, 0.22, 0.32),
        "star_density": 0.0,
        "hemi_fill": 0.14,
        "shadow_strength": 0.84,
        "snow_line": 2.45,
        "snow_slope": 0.32,
        "rim_strength": 0.12,
        "plain_color": (0.155, 0.145, 0.150),
        "mtn_rock_shadow": (0.032, 0.042, 0.118),
        "mtn_rock_lit": (0.190, 0.215, 0.345),
        "mtn_snow_shadow": (0.078, 0.105, 0.235),
        "mtn_snow_lit": (0.290, 0.330, 0.465),
        "mtn_rim": (0.26, 0.35, 0.54),
        "mist_near": (0.095, 0.128, 0.295),
        "mist_far_cool": (0.135, 0.175, 0.345),
        "mist_far_warm": (0.220, 0.285, 0.420),
        "mist_start": 6.2,
        "mist_end": 22.5,
        "haze_power": 0.78,
        "dist_mist_strength": 0.76,
        "valley_mist_strength": 0.14,
        "valley_decay": 1.15,
        "peak_clarity": 0.20,
    },
    "bryce4_bright": {
        # Faithful 2026 512x512 Bryce 3D homage to sky4_bright:
        # Massive smooth snow-mottled grey domes, thick pale steel-blue mist separating
        # ranges, cold brooding overcast pewter-cream cloud deck, dark volcanic plain!
        "terrain_style": "monolith",
        "sky_style": "overcast_bryce",
        "show_moon": False,
        "moon_to": (-0.62, 0.34, -0.70),
        "zenith": (0.44, 0.46, 0.48),
        "mid_sky": (0.58, 0.60, 0.61),
        "horizon_cool": (0.64, 0.68, 0.73),
        "horizon_twilight": (0.76, 0.78, 0.76),
        "horizon_gold": (0.86, 0.87, 0.82),
        "ground_mist": (0.13, 0.12, 0.11),
        "cloud_dark": (0.34, 0.37, 0.40),
        "cloud_lit": (0.74, 0.75, 0.73),
        "cloud_rim": (0.90, 0.90, 0.86),
        "moon_color": (0.95, 0.96, 0.92),
        "moon_halo": (0.24, 0.25, 0.24),
        "star_density": 0.0,
        "hemi_fill": 0.32,
        "shadow_strength": 0.68,
        "snow_line": 1.35,
        "snow_slope": 0.18,
        "rim_strength": 0.10,
        "plain_color": (0.135, 0.120, 0.105),
        "mtn_rock_shadow": (0.18, 0.22, 0.29),
        "mtn_rock_lit": (0.52, 0.53, 0.51),
        "mtn_snow_shadow": (0.34, 0.40, 0.50),
        "mtn_snow_lit": (0.76, 0.77, 0.74),
        "mtn_rim": (0.74, 0.78, 0.82),
        "mist_near": (0.34, 0.42, 0.54),
        "mist_far_cool": (0.48, 0.56, 0.68),
        "mist_far_warm": (0.66, 0.71, 0.75),
        "mist_start": 3.2,
        "mist_end": 21.0,
        "dist_mist_strength": 0.82,
        "valley_mist_strength": 0.56,
        "valley_decay": 0.68,
        "peak_clarity": 0.22,
    },
    "roerich_monolith": {
        # THE DREAM CROSSOVER: Massive smooth sky4-scale Bryce monolith domes
        # painted in Nicholas Roerich's surreal Himalayan twilight palette!
        # Deep lapis-ultramarine shadows, rose-ochre & lavender sunlit shoulders,
        # luminous twilight mist pooling between towering domes.
        "terrain_style": "monolith",
        "sky_style": "twilight_roerich",
        "show_moon": True,
        "moon_to": (0.46, 0.34, 0.82),
        "zenith": (0.018, 0.032, 0.105),
        "mid_sky": (0.055, 0.095, 0.250),
        "horizon_cool": (0.125, 0.175, 0.365),
        "horizon_twilight": (0.440, 0.255, 0.385),
        "horizon_gold": (0.620, 0.390, 0.305),
        "ground_mist": (0.042, 0.060, 0.145),
        "cloud_dark": (0.045, 0.058, 0.155),
        "cloud_lit": (0.460, 0.350, 0.485),
        "cloud_rim": (0.760, 0.510, 0.470),
        "moon_color": (0.94, 0.94, 1.00),
        "moon_halo": (0.24, 0.24, 0.46),
        "star_density": 0.85,
        "hemi_fill": 0.16,
        "shadow_strength": 0.84,
        "snow_line": 2.00,
        "snow_slope": 0.26,
        "rim_strength": 0.24,
        "plain_color": (0.070, 0.072, 0.125),
        "mtn_rock_shadow": (0.038, 0.058, 0.175),
        "mtn_rock_lit": (0.310, 0.245, 0.405),
        "mtn_snow_shadow": (0.140, 0.175, 0.385),
        "mtn_snow_lit": (0.720, 0.585, 0.680),
        "mtn_rim": (0.76, 0.48, 0.56),
        "mist_near": (0.065, 0.095, 0.235),
        "mist_far_cool": (0.165, 0.215, 0.425),
        "mist_far_warm": (0.420, 0.275, 0.415),
        "mist_start": 3.4,
        "mist_end": 23.0,
        "dist_mist_strength": 0.78,
        "valley_mist_strength": 0.54,
        "valley_decay": 0.72,
        "peak_clarity": 0.34,
    },
    "roerich_phobos": {
        # Nocturnal Himalayan Lapis / Ultramarine with broader monumental Roerich massifs
        # — tuned to match crater_outpost's opening view & directional moonlight!
        "terrain_style": "roerich_massif",
        "sky_style": "twilight_roerich",
        "show_moon": True,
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
        "hemi_fill": 0.10,
        "shadow_strength": 0.88,
        "snow_line": 2.05,
        "snow_slope": 0.32,
        "rim_strength": 0.22,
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
        # vivid ultramarine & rose-gold monumental pyramidal massifs.
        "terrain_style": "roerich_massif",
        "sky_style": "twilight_roerich",
        "show_moon": True,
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
        "hemi_fill": 0.12,
        "shadow_strength": 0.86,
        "snow_line": 2.00,
        "snow_slope": 0.32,
        "rim_strength": 0.24,
        "mtn_rock_shadow": (0.065, 0.085, 0.235),
        "mtn_rock_lit": (0.480, 0.295, 0.380),
        "mtn_snow_shadow": (0.220, 0.215, 0.460),
        "mtn_snow_lit": (0.980, 0.720, 0.520),
        "mtn_rim": (1.00, 0.62, 0.38),
        "mist_near": (0.100, 0.105, 0.225),
        "mist_far_cool": (0.220, 0.195, 0.390),
        "mist_far_warm": (0.640, 0.340, 0.320),
    },
    "roerich_tibet": {
        # Classic Nicholas Roerich Tibet / Himalayas high-altitude daylight:
        # luminous cerulean-turquoise sky, rich burnt-ochre & deep ultramarine faceted
        # massifs, stark glacier-white peaks, golden-silver cloud strata!
        "terrain_style": "roerich_massif",
        "sky_style": "twilight_roerich",
        "show_moon": False,
        "moon_to": (0.58, 0.48, 0.66),
        "zenith": (0.055, 0.185, 0.420),
        "mid_sky": (0.145, 0.365, 0.585),
        "horizon_cool": (0.420, 0.640, 0.760),
        "horizon_twilight": (0.680, 0.720, 0.740),
        "horizon_gold": (0.920, 0.800, 0.580),
        "ground_mist": (0.165, 0.195, 0.340),
        "cloud_dark": (0.340, 0.420, 0.560),
        "cloud_lit": (0.920, 0.890, 0.820),
        "cloud_rim": (1.000, 0.960, 0.860),
        "moon_color": (1.00, 0.96, 0.85),
        "moon_halo": (0.38, 0.34, 0.24),
        "star_density": 0.0,
        "hemi_fill": 0.22,
        "shadow_strength": 0.84,
        "snow_line": 2.25,
        "snow_slope": 0.30,
        "rim_strength": 0.16,
        "plain_color": (0.28, 0.22, 0.24),
        "mtn_rock_shadow": (0.095, 0.145, 0.375),
        "mtn_rock_lit": (0.640, 0.440, 0.340),
        "mtn_snow_shadow": (0.320, 0.440, 0.700),
        "mtn_snow_lit": (0.980, 0.960, 0.910),
        "mtn_rim": (0.95, 0.90, 0.82),
        "mist_near": (0.180, 0.260, 0.480),
        "mist_far_cool": (0.320, 0.480, 0.700),
        "mist_far_warm": (0.620, 0.660, 0.740),
    },
    "roerich_end": {
        # Surreal crimson obelisk void (homage to 1999 Bryce sky_end1 + Beksiński/Roerich):
        # vast crimson-scarlet atmospheric void, twin infinite horizon obelisks,
        # obsidian-crimson desert shards, dim pale blood-sun, dark basalt plain!
        "terrain_style": "obelisk_plain",
        "sky_style": "crimson_void",
        "show_moon": True,
        "moon_to": (0.20, 0.14, 0.97),
        "zenith": (0.180, 0.012, 0.042),
        "mid_sky": (0.580, 0.028, 0.105),
        "horizon_cool": (0.860, 0.055, 0.155),
        "horizon_twilight": (0.980, 0.120, 0.180),
        "horizon_gold": (1.000, 0.340, 0.240),
        "ground_mist": (0.280, 0.032, 0.058),
        "cloud_dark": (0.260, 0.018, 0.052),
        "cloud_lit": (0.760, 0.075, 0.145),
        "cloud_rim": (0.980, 0.260, 0.240),
        "moon_color": (1.00, 0.68, 0.62),
        "moon_halo": (0.55, 0.08, 0.10),
        "star_density": 0.0,
        "hemi_fill": 0.14,
        "shadow_strength": 0.92,
        "snow_line": 9.9,
        "snow_slope": 0.95,
        "rim_strength": 0.26,
        "plain_color": (0.185, 0.048, 0.062),
        "mtn_rock_shadow": (0.045, 0.010, 0.018),
        "mtn_rock_lit": (0.420, 0.065, 0.085),
        "mtn_snow_shadow": (0.12, 0.03, 0.04),
        "mtn_snow_lit": (0.65, 0.16, 0.16),
        "mtn_rim": (1.00, 0.20, 0.22),
        "mist_near": (0.520, 0.042, 0.095),
        "mist_far_cool": (0.760, 0.055, 0.140),
        "mist_far_warm": (0.940, 0.125, 0.175),
        "mist_start": 5.5,
        "mist_end": 26.0,
        "haze_power": 0.85,
        "dist_mist_strength": 0.85,
        "valley_mist_strength": 0.18,
        "valley_decay": 1.4,
        "peak_clarity": 0.35,
        "cam_y": 0.52,
        "t_min": 0.65,
        "t_max": 28.0,
        "max_ray_dy": 0.32,
    },
    "roerich_shambhala": {
        # Masterwork Nicholas Roerich 'Song of Shambhala' / Himalayan Twilight:
        # Cerulean-turquoise zenith melting into molten saffron-amber & coral-rose horizon,
        # planar tempera-stepped peaks with 3-band chromatic depth:
        #   Near ridges: deep plum-indigo shadows & warm burnt-ochre sunlit rock
        #   Mid massifs: vivid lapis-ultramarine & amethyst-violet planes
        #   Far Himalayan spires: luminous rose-gold & glacier-white crests above lavender mist!
        "terrain_style": "roerich_massif",
        "sky_style": "twilight_roerich",
        "tempera": True,
        "tempera_bands": 4.5,
        "tempera_sharpness": 0.46,
        "show_moon": True,
        "moon_to": (0.52, 0.26, 0.81),
        "zenith": (0.028, 0.138, 0.285),
        "mid_sky": (0.085, 0.285, 0.425),
        "horizon_cool": (0.310, 0.340, 0.485),
        "horizon_twilight": (0.900, 0.405, 0.310),
        "horizon_gold": (1.000, 0.700, 0.280),
        "ground_mist": (0.115, 0.115, 0.265),
        "cloud_dark": (0.125, 0.140, 0.295),
        "cloud_lit": (0.920, 0.530, 0.335),
        "cloud_rim": (1.000, 0.835, 0.485),
        "moon_color": (1.00, 0.93, 0.76),
        "moon_halo": (0.76, 0.40, 0.22),
        "star_density": 0.28,
        "hemi_fill": 0.15,
        "shadow_strength": 0.88,
        "snow_line": 1.92,
        "snow_slope": 0.30,
        "rim_strength": 0.28,
        "mtn_rock_shadow": (0.068, 0.072, 0.245),
        "mtn_rock_lit": (0.520, 0.300, 0.340),
        # 3-band Roerich chromatic depth pigment chords
        "band_near_shadow": (0.072, 0.052, 0.175),
        "band_near_lit": (0.560, 0.315, 0.235),
        "band_mid_shadow": (0.068, 0.108, 0.345),
        "band_mid_lit": (0.495, 0.295, 0.485),
        "band_far_shadow": (0.155, 0.175, 0.445),
        "band_far_lit": (0.885, 0.520, 0.460),
        "band_mid_start": 5.5,
        "band_mid_end": 12.5,
        "band_far_start": 13.0,
        "band_far_end": 23.5,
        "mtn_snow_shadow": (0.205, 0.235, 0.520),
        "mtn_snow_lit": (1.000, 0.840, 0.640),
        "mtn_rim": (1.00, 0.66, 0.36),
        "mist_near": (0.115, 0.135, 0.310),
        "mist_far_cool": (0.240, 0.255, 0.495),
        "mist_far_warm": (0.720, 0.405, 0.365),
        "mist_start": 3.8,
        "mist_end": 30.0,
        "dist_mist_strength": 0.68,
        "valley_mist_strength": 0.48,
        "valley_decay": 0.82,
        "peak_clarity": 0.48,
        "world_ambient": (0.105, 0.112, 0.185),
        "world_sky_light_color": (0.88, 0.64, 0.46),
        "world_mist_dist": 4600.0,
        "world_mist_height": 640.0,
    },
    "roerich_storm": {
        # Brooding Himalayan Thunderhead (Roerich 'Sanctuaries & Citadels' storm study):
        # Deep emerald-slate storm canopy, icy glacier-cyan lightning break at the horizon,
        # obsidian-teal foreground ridges, saturated Prussian-blue mid slopes,
        # stark electric silver-white snow spires cutting through dark turquoise mist!
        "terrain_style": "roerich_massif",
        "sky_style": "overcast_bryce",
        "tempera": True,
        "tempera_bands": 4.2,
        "tempera_sharpness": 0.44,
        "show_moon": False,
        "moon_to": (-0.54, 0.28, 0.79),
        "zenith": (0.025, 0.068, 0.095),
        "mid_sky": (0.048, 0.125, 0.175),
        "horizon_cool": (0.095, 0.220, 0.295),
        "horizon_twilight": (0.220, 0.435, 0.495),
        "horizon_gold": (0.580, 0.840, 0.880),
        "ground_mist": (0.048, 0.095, 0.145),
        "cloud_dark": (0.022, 0.052, 0.088),
        "cloud_lit": (0.135, 0.255, 0.325),
        "cloud_rim": (0.520, 0.785, 0.835),
        "moon_color": (0.86, 0.96, 1.00),
        "moon_halo": (0.18, 0.42, 0.48),
        "star_density": 0.0,
        "hemi_fill": 0.16,
        "shadow_strength": 0.88,
        "snow_line": 1.80,
        "snow_slope": 0.28,
        "rim_strength": 0.26,
        "mtn_rock_shadow": (0.025, 0.055, 0.115),
        "mtn_rock_lit": (0.165, 0.295, 0.385),
        "band_near_shadow": (0.022, 0.048, 0.078),
        "band_near_lit": (0.145, 0.235, 0.265),
        "band_mid_shadow": (0.028, 0.078, 0.185),
        "band_mid_lit": (0.175, 0.345, 0.485),
        "band_far_shadow": (0.068, 0.155, 0.285),
        "band_far_lit": (0.385, 0.625, 0.725),
        "band_mid_start": 5.0,
        "band_mid_end": 12.0,
        "band_far_start": 12.5,
        "band_far_end": 23.0,
        "mtn_snow_shadow": (0.105, 0.215, 0.345),
        "mtn_snow_lit": (0.820, 0.945, 0.985),
        "mtn_rim": (0.62, 0.90, 0.96),
        "mist_near": (0.058, 0.125, 0.195),
        "mist_far_cool": (0.115, 0.245, 0.345),
        "mist_far_warm": (0.340, 0.560, 0.625),
        "mist_start": 4.2,
        "mist_end": 27.0,
        "dist_mist_strength": 0.72,
        "valley_mist_strength": 0.44,
        "valley_decay": 0.85,
        "peak_clarity": 0.44,
        "world_ambient": (0.070, 0.108, 0.145),
        "world_sky_light_color": (0.58, 0.78, 0.86),
        "world_mist_dist": 4200.0,
        "world_mist_height": 620.0,
    },
    "bryce_eclipse": {
        # Surreal Bryce 3D Solar Eclipse over Obsidian Monoliths:
        # Deep indigo-black velvet sky, blazing pearlescent-copper solar eclipse corona
        # + tilted planetary ring arc, crisp stars, dark smooth monolith domes rim-lit
        # in molten copper-violet!
        "terrain_style": "monolith",
        "sky_style": "eclipse_bryce",
        "tempera": False,
        "show_moon": True,
        "moon_to": (0.40, 0.40, 0.82),
        "zenith": (0.008, 0.008, 0.028),
        "mid_sky": (0.032, 0.024, 0.088),
        "horizon_cool": (0.095, 0.062, 0.165),
        "horizon_twilight": (0.365, 0.165, 0.225),
        "horizon_gold": (0.720, 0.365, 0.195),
        "ground_mist": (0.042, 0.028, 0.068),
        "cloud_dark": (0.025, 0.018, 0.058),
        "cloud_lit": (0.320, 0.165, 0.245),
        "cloud_rim": (0.860, 0.490, 0.285),
        "moon_color": (1.00, 0.86, 0.64),
        "moon_halo": (0.68, 0.34, 0.20),
        "star_density": 1.15,
        "hemi_fill": 0.10,
        "shadow_strength": 0.90,
        "snow_line": 2.65,
        "snow_slope": 0.34,
        "rim_strength": 0.34,
        "plain_color": (0.085, 0.062, 0.095),
        "mtn_rock_shadow": (0.022, 0.016, 0.055),
        "mtn_rock_lit": (0.285, 0.165, 0.245),
        "mtn_snow_shadow": (0.085, 0.068, 0.165),
        "mtn_snow_lit": (0.640, 0.440, 0.420),
        "mtn_rim": (0.96, 0.52, 0.28),
        "mist_near": (0.068, 0.045, 0.125),
        "mist_far_cool": (0.135, 0.085, 0.215),
        "mist_far_warm": (0.440, 0.205, 0.215),
        "mist_start": 5.2,
        "mist_end": 23.0,
        "haze_power": 0.85,
        "dist_mist_strength": 0.78,
        "valley_mist_strength": 0.26,
        "valley_decay": 0.95,
        "peak_clarity": 0.36,
        "world_ambient": (0.075, 0.055, 0.105),
        "world_sky_light_color": (0.82, 0.48, 0.34),
        "world_mist_dist": 4400.0,
        "world_mist_height": 580.0,
    },
}


# ---------------------------------------------------------------------------
# Full Sky + Clouds + Moon + 3D Raymarched Mountains Evaluator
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

    sky_style = pal.get("sky_style", "twilight_roerich")

    # Note on 3dyne world alignment: render3.cpp sets sky_matrix yaw to (longitude + 180 deg),
    # so a skybox direction (x, y, z) appears in world space at (-x, +y, -z).
    # Therefore, to match a skybox's moon_to=(mx, my, mz) in shapelight, set the map sector's
    # sky_light_dir (ray travel direction) to (+mx, -my, +mz)!
    sky_top = _lerp3(pal["mid_sky"], pal["zenith"], _smoothstep(0.18, 0.88, dy))
    sky_low = _lerp3(pal["horizon_cool"], pal["mid_sky"], _smoothstep(0.0, 0.36, dy))
    blend_y = _smoothstep(0.16, 0.50, dy)[..., None]
    col = sky_low * (1.0 - blend_y) + sky_top * blend_y

    if sky_style == "crimson_void":
        # Surreal Beksiński / sky_end1 scarlet void: radiant crimson horizon band,
        # subtle dark smoky cloud wisps, small pale blood-sun, and twin colossal
        # infinite vertical obelisk pillars piercing straight into the zenith!
        glow = np.exp(-np.power((el - 0.03) / 0.16, 2.0))
        col = col * (1.0 - 0.55 * glow)[..., None] + np.array(pal["horizon_twilight"], dtype=np.float32) * (0.55 * glow)[..., None]
        # Subtle high crimson smoke veil
        plane_y = np.maximum(dy, 0.02) + 0.18
        cu = (dx / plane_y) * 0.55
        cv = (dz / plane_y) * 0.55
        smoke = fbm2(cu * 1.1 + 3.4, cv * 1.1 - 2.2, octaves=4, seed=seed + 317)
        s_mask = _smoothstep(0.45, 0.82, smoke) * _smoothstep(0.08, 0.55, dy) * 0.35
        col = col * (1.0 - s_mask)[..., None] + np.array(pal["cloud_dark"], dtype=np.float32) * s_mask[..., None]

        # Small pale blood-sun & crimson halo
        moon_ang = np.arccos(np.clip(moon_dot, -1.0, 1.0))
        halo = np.exp(-moon_ang / 0.26) * 0.35 + np.exp(-moon_ang / 0.045) * 0.55
        col += np.array(pal["moon_halo"], dtype=np.float32) * halo[..., None] * _smoothstep(-0.02, 0.05, dy)[..., None]
        sun_disc = 1.0 - _smoothstep(0.015, 0.019, moon_ang)
        col = col * (1.0 - sun_disc)[..., None] + np.array(pal["moon_color"], dtype=np.float32) * sun_disc[..., None]

        # Twin colossal vertical obelisks rising infinitely into the crimson sky (sky_end1 homage!)
        for ob_az, ob_half_w, ob_col in (
            (moon_az - 0.16, 0.011, (0.44, 0.08, 0.11)),
            (moon_az + 0.13, 0.011, (0.44, 0.08, 0.11)),
        ):
            d_az = np.abs(np.arctan2(np.sin(theta - ob_az), np.cos(theta - ob_az)))
            # Perspective taper slightly with elevation and fade cleanly into dark zenith void
            eff_w = ob_half_w * np.maximum(0.35, np.cos(el))
            zenith_fade = 1.0 - _smoothstep(0.78, 1.25, el)
            ob_mask = (1.0 - _smoothstep(eff_w * 0.85, eff_w * 1.15, d_az)) * _smoothstep(-0.02, 0.01, el) * zenith_fade
            # Subtle vertical mist gradient on the twin towers
            ob_rgb = np.array(ob_col, dtype=np.float32) * (0.65 + 0.45 * _smoothstep(0.0, 0.55, el))[..., None]
            ob_rgb = ob_rgb * (1.0 - 0.45 * glow)[..., None] + np.array(pal["horizon_cool"], dtype=np.float32) * (0.45 * glow)[..., None]
            col = col * (1.0 - ob_mask)[..., None] + ob_rgb * ob_mask[..., None]

    elif sky_style == "overcast_bryce":
        # Thick brooding Bryce 3D overcast stratus cloud canopy (covers whole dome seamlessly!)
        # Use 3D sphere-projected coordinates + gentle plane perspective so zenith has zero pole seam
        plane_y = np.maximum(dy, 0.02) + 0.24
        cu = (dx / plane_y) * 0.58
        cv = (dz / plane_y) * 0.58
        w1 = fbm2(cu * 0.65 + 1.9, cv * 0.65 - 3.4, octaves=4, seed=seed + 301)
        w2 = fbm2(cu * 0.65 - 5.2, cv * 0.65 + 2.7, octaves=4, seed=seed + 409)
        c_billow = fbm2(cu * 0.95 + (w1 - 0.5) * 1.1, cv * 0.95 + (w2 - 0.5) * 1.1, octaves=5, seed=seed + 521)
        c_fine = fbm2(cu * 2.1 + 4.3, cv * 2.1 - 6.1, octaves=4, seed=seed + 613)
        cloud_val = np.clip(c_billow * 0.78 + c_fine * 0.22, 0.0, 1.0)

        # Hidden sun/moon glow filtering through thinner cloud breaks near horizon/light direction
        break_glow = np.power(np.clip(moon_dot * 0.5 + 0.5, 0.0, 1.0), 3.2) * _smoothstep(0.45, 0.85, cloud_val)
        horiz_glow = np.exp(-np.power((el - 0.09) / 0.18, 2.0)) * (0.35 + 0.65 * np.power(az_align, 2.0))

        c_col = _lerp3(pal["cloud_dark"], pal["cloud_lit"], _smoothstep(0.24, 0.78, cloud_val))
        c_col = c_col * (1.0 - 0.55 * break_glow)[..., None] + np.array(pal["cloud_rim"], dtype=np.float32) * (0.55 * break_glow)[..., None]
        c_col = c_col * (1.0 - 0.45 * horiz_glow)[..., None] + np.array(pal["horizon_gold"], dtype=np.float32) * (0.45 * horiz_glow)[..., None]

        # Smooth blend into misty horizon band near el = 0
        cloud_mask = _smoothstep(-0.02, 0.14, dy)
        col = col * (1.0 - cloud_mask * 0.88)[..., None] + c_col * (cloud_mask * 0.88)[..., None]

    elif sky_style == "eclipse_bryce":
        # Surreal Bryce 3D Solar Eclipse sky: twilight copper-violet horizon band,
        # rich starfield, dramatic tilted planetary ring arc, black eclipsed sun disc
        # with blazing pearlescent-amber corona streamers!
        twi_band = np.exp(-np.power((el - 0.04) / 0.12, 2.0)) * (0.45 + 0.55 * az_align)
        gold_band = np.exp(-np.power((el - 0.02) / 0.07, 2.0)) * np.power(az_align, 2.4)
        col = col * (1.0 - 0.65 * twi_band)[..., None] + np.array(pal["horizon_twilight"], dtype=np.float32) * (0.65 * twi_band)[..., None]
        col += np.array(pal["horizon_gold"], dtype=np.float32) * (0.42 * gold_band)[..., None]

        # Crisp starfield
        star_vis = _smoothstep(0.05, 0.28, dy) * float(pal.get("star_density", 1.0))
        for scale, thresh, boost in ((115.0, 0.9964, 0.98), (210.0, 0.9975, 0.58)):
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
            col += np.array([0.92, 0.88, 1.00], dtype=np.float32) * dot[..., None]

        # Sweeping translucent planetary ring band arcing across the upper sky
        ring_axis = np.array([-0.34, 0.88, 0.33], dtype=np.float32)
        ring_axis /= np.linalg.norm(ring_axis)
        ring_d = np.abs(dx * ring_axis[0] + dy * ring_axis[1] + dz * ring_axis[2] - 0.14)
        ring_bands = 0.55 + 0.45 * np.sin(ring_d * 145.0) * np.cos(ring_d * 62.0)
        ring_mask = np.exp(-np.power(ring_d / 0.052, 2.0)) * _smoothstep(0.04, 0.24, dy) * (0.28 + 0.72 * az_align)
        col += np.array([0.42, 0.26, 0.46], dtype=np.float32) * (ring_mask * ring_bands * 0.44)[..., None]

        # Black eclipsed sun disc + blazing filamentous corona!
        moon_ang = np.arccos(np.clip(moon_dot, -1.0, 1.0))
        up_ref = np.array([0.0, 1.0, 0.0], dtype=np.float32)
        m_right = np.cross(up_ref, moon_v)
        m_right /= np.linalg.norm(m_right)
        m_up = np.cross(moon_v, m_right)
        mu = dx * m_right[0] + dy * m_right[1] + dz * m_right[2]
        mv = dx * m_up[0] + dy * m_up[1] + dz * m_up[2]
        c_ang = np.arctan2(mv, mu)
        # Equatorial corona streamers (stretched along tilted eclipse axis)
        streamer = 0.55 + 0.45 * np.power(np.abs(np.cos(c_ang - 0.32)), 2.5)
        rays = 0.82 + 0.18 * np.sin(c_ang * 13.0 + 1.2) * np.cos(c_ang * 7.0 - 0.8)
        ecl_r = 0.036
        outer_d = np.maximum(moon_ang - ecl_r, 0.0)
        corona = (
            np.exp(-outer_d / (0.016 * streamer)) * 1.15
            + np.exp(-outer_d / (0.068 * streamer)) * 0.55 * rays
            + np.exp(-outer_d / 0.24) * 0.28
        ) * _smoothstep(-0.04, 0.06, dy)
        col += np.array(pal["moon_halo"], dtype=np.float32) * corona[..., None]
        # Diamond-ring blazing rim right around the lunar silhouette
        rim_ring = np.exp(-np.power((moon_ang - ecl_r * 1.02) / 0.0055, 2.0)) * (0.75 + 0.75 * np.exp(-np.power(c_ang - 0.55, 2.0) / 0.22))
        col += np.array(pal["moon_color"], dtype=np.float32) * (rim_ring * 1.25)[..., None]
        # Pitch-black eclipsing moon body
        black_disc = 1.0 - _smoothstep(ecl_r * 0.94, ecl_r * 1.02, moon_ang)
        col = col * (1.0 - black_disc)[..., None] + np.array([0.012, 0.010, 0.024], dtype=np.float32) * black_disc[..., None]

        # Subtle dark wispy twilight clouds framing the eclipse
        cloud_plane_y = np.maximum(dy, 0.015) + 0.16
        cu = (dx / cloud_plane_y) * 0.65
        cv = (dz / cloud_plane_y) * 0.65
        c_raw = fbm2(cu * 1.25 + 2.1, cv * 1.75 - 4.3, octaves=5, seed=seed + 521)
        c_alpha = np.clip(_smoothstep(0.52, 0.80, c_raw) * _smoothstep(0.02, 0.16, dy) * 0.58 * (1.0 - black_disc), 0.0, 0.62)
        c_col = _lerp3(pal["cloud_dark"], pal["cloud_lit"], np.power(az_align, 1.5))
        c_col += np.array(pal["cloud_rim"], dtype=np.float32) * (np.exp(-moon_ang / 0.22) * 0.55)[..., None]
        col = col * (1.0 - c_alpha)[..., None] + c_col * c_alpha[..., None]
    else:
        # Roerich twilight horizon glow band
        twi_band = np.exp(-np.power((el - 0.045) / 0.115, 2.0)) * (0.45 + 0.55 * az_align)
        gold_band = np.exp(-np.power((el - 0.025) / 0.075, 2.0)) * np.power(az_align, 2.2)
        col = col * (1.0 - 0.65 * twi_band)[..., None] + np.array(pal["horizon_twilight"], dtype=np.float32) * (0.65 * twi_band)[..., None]
        col += np.array(pal["horizon_gold"], dtype=np.float32) * (0.42 * gold_band)[..., None]

        # Subtle cosmic nebula ribbon on dark skies
        if pal["star_density"] > 0.3:
            neb = fbm2(dx * 2.1 + dz * 1.4 + 3.1, dz * 2.1 - dx * 1.4 - 4.7, octaves=4, seed=seed + 17)
            neb_mask = _smoothstep(0.48, 0.78, neb) * _smoothstep(0.12, 0.65, dy)
            col += np.array([0.040, 0.052, 0.125], dtype=np.float32) * neb_mask[..., None]

        # Crisp procedural starfield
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

        # Optional cratered moon / sun disc + halo
        disc = np.zeros_like(dy, dtype=np.float32)
        moon_ang = np.arccos(np.clip(moon_dot, -1.0, 1.0))
        halo_wide = np.exp(-moon_ang / 0.24) * 0.42 + np.exp(-moon_ang / 0.072) * 0.55
        col += np.array(pal["moon_halo"], dtype=np.float32) * halo_wide[..., None] * _smoothstep(-0.04, 0.08, dy)[..., None]

        if pal.get("show_moon", True):
            moon_radius = 0.035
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

        # Perspective Bryce volumetric cloud strata
        cloud_plane_y = np.maximum(dy, 0.015) + 0.145
        cu = (dx / cloud_plane_y) * 0.72
        cv = (dz / cloud_plane_y) * 0.72
        w1 = fbm2(cu * 0.85 + 2.3, cv * 0.85 - 5.1, octaves=4, seed=seed + 301)
        w2 = fbm2(cu * 0.85 - 6.7, cv * 0.85 + 1.9, octaves=4, seed=seed + 409)
        c_raw = fbm2(cu * 1.35 + (w1 - 0.5) * 1.35, cv * 1.95 + (w2 - 0.5) * 1.15, octaves=5, seed=seed + 521)
        c_high = fbm2(cu * 2.4 + 9.2, cv * 3.1 - 3.4, octaves=4, seed=seed + 613)
        c_dens = _smoothstep(0.47, 0.76, c_raw) * 0.75 + _smoothstep(0.56, 0.82, c_high) * 0.26
        c_fade = _smoothstep(0.01, 0.16, dy) * (1.0 - 0.35 * _smoothstep(0.55, 0.95, dy))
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

    # Below-horizon fallback before 3D mountain raymarch
    ground_t = _smoothstep(0.01, -0.09, el)
    col = col * (1.0 - ground_t)[..., None] + np.array(pal["ground_mist"], dtype=np.float32) * ground_t[..., None]

    # 3D Raymarched Mountains + Undulating Foreground Plain
    mtn_rgb, mtn_mask = raymarch_mountains(dirs, pal, seed=seed)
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
    el = (0.58 - vv * 0.86) * (math.pi * 0.5)
    dx = np.cos(el) * np.sin(theta)
    dy = np.sin(el)
    dz = np.cos(el) * np.cos(theta)
    dirs = np.stack([dx, dy, dz], axis=-1)
    rgb = evaluate_sky(dirs, pal, seed=seed)
    u8 = np.clip(np.round(rgb * 255.0), 0, 255).astype(np.uint8)
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(u8, mode="RGB").save(path)


def compute_atmosphere_dict(
    preset: str,
    pal: dict,
    sky_mesh: Optional[str] = None,
) -> dict:
    """
    Build a unified world-atmosphere metadata dictionary for a skybox preset.
    Compensates automatically for render3.cpp's +180 deg sky_matrix yaw offset:
      skybox moon_to = (mx, my, mz) -> world ray travel sky_light_dir = (+mx, -my, +mz).
    """
    mv = np.array(pal["moon_to"], dtype=np.float64)
    mv /= np.linalg.norm(mv)
    sky_light_dir = [round(float(mv[0]), 4), round(float(-mv[1]), 4), round(float(mv[2]), 4)]

    if "world_ambient" in pal:
        ambient = [round(float(c), 4) for c in pal["world_ambient"]]
    else:
        mn = pal["mist_near"]
        ambient = [
            round(max(0.045, min(0.24, mn[0] * 0.55 + 0.025)), 4),
            round(max(0.045, min(0.24, mn[1] * 0.55 + 0.025)), 4),
            round(max(0.055, min(0.28, mn[2] * 0.55 + 0.035)), 4),
        ]

    if "world_sky_light_color" in pal:
        sky_light_col = [round(float(c), 4) for c in pal["world_sky_light_color"]]
    else:
        ml = pal["mtn_snow_lit"]
        sky_light_col = [
            round(min(0.95, max(0.22, ml[0] * 0.85)), 4),
            round(min(0.95, max(0.22, ml[1] * 0.85)), 4),
            round(min(0.95, max(0.25, ml[2] * 0.85)), 4),
        ]

    mist_col = [round(float(c), 4) for c in pal["mist_near"]]
    horiz_col = [round(float(c), 4) for c in pal["mist_far_cool"]]

    data = {
        "preset": preset,
        "sky": preset,
        "sky_light_dir": sky_light_dir,
        "sky_light_color": sky_light_col,
        "ambient": ambient,
        "mist": 1,
        "mist_dist": float(pal.get("world_mist_dist", 4400.0)),
        "mist_color": mist_col,
        "mist_height": float(pal.get("world_mist_height", 600.0)),
        "horizon_color": horiz_col,
        "horizon_dist": 14000.0,
    }
    if sky_mesh:
        data["sky_mesh"] = sky_mesh
    return data


def write_atmosphere_json(
    out_dir: Path,
    preset: str,
    pal: dict,
    sky_mesh: Optional[str] = None,
) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    meta = compute_atmosphere_dict(preset, pal, sky_mesh=sky_mesh)
    json_path = out_dir / "atmosphere.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)
        f.write("\n")
    return json_path


def generate_skybox(
    out_dir: Path,
    preset: str = "roerich_phobos",
    size: int = 512,
    seed: int = 1998,
    preview_path: Path | None = None,
    terrain_style: str | None = None,
    sky_mesh_rel: str | None = None,
) -> None:
    if preset not in PALETTES:
        raise ValueError(f"Unknown preset '{preset}'. Available: {sorted(PALETTES)}")
    pal = dict(PALETTES[preset])
    if terrain_style is not None:
        pal["terrain_style"] = terrain_style
    out_dir.mkdir(parents=True, exist_ok=True)

    for face in ("lt", "ft", "rt", "bk", "up", "dn"):
        dirs = face_ray_dirs(face, size)
        rgb = evaluate_sky(dirs, pal, seed=seed)
        write_3dyne_tga(out_dir / f"{face}.tga", rgb)
        print(f"  wrote {out_dir / f'{face}.tga'} ({size}x{size})")

    atm_path = write_atmosphere_json(out_dir, preset, pal, sky_mesh=sky_mesh_rel)
    print(f"  wrote atmosphere metadata {atm_path}")

    if preview_path is not None:
        render_panorama_preview(preview_path, pal, seed=seed)
        print(f"  wrote panorama preview {preview_path}")


def export_matching_sky_mesh_obj(
    out_obj: Path,
    pal: dict,
    seed: int = 1998,
    radius: float = 18000.0,
    grid_n: int = 84,
    hull_box: Tuple[float, float, float, float] = (-1920.0, 2944.0, -1792.0, 2688.0),
    world_scale_km: float = 1000.0,
    height_scale: float = 720.0,
    base_y: float = -180.0,
    rise_dist: float = 2400.0,
    bake_vcol: bool = True,
    flat_tex: str = "sky/tempera_rock",
    cliff_tex: str = "sky/tempera_rock",
) -> int:
    """
    Export a matching 3D distant `sky_mesh` Wavefront .obj directly from the
    exact same Roerich-Bryce terrain style, aligned to 3dyne's +180 deg skybox
    yaw offset so 3D foothills align azimuth-for-azimuth with the cubemap!
    When `bake_vcol=True`, evaluates full Roerich tempera shading (planar steps,
    3-band chromatic depth, cast shadows, snow line, rim light, and seamless
    outer-horizon fade) per vertex and writes `v x y z r g b`.
    """
    style = pal.get("terrain_style", "roerich_massif")
    hx0, hx1, hz0, hz1 = hull_box
    cx = 0.5 * (hx0 + hx1)
    cz = 0.5 * (hz0 + hz1)
    half_x = 0.5 * (hx1 - hx0) + 420.0
    half_z = 0.5 * (hz1 - hz0) + 420.0

    xs = np.linspace(cx - radius, cx + radius, grid_n + 1, dtype=np.float32)
    zs = np.linspace(cz - radius, cz + radius, grid_n + 1, dtype=np.float32)
    xx, zz = np.meshgrid(xs, zs)

    # Negate XZ when sampling skybox km space to match render3.cpp's +180 deg sky_matrix yaw!
    sx_km = -(xx - cx) / world_scale_km
    sz_km = -(zz - cz) / world_scale_km
    h_km = eval_terrain_height(sx_km, sz_km, style, seed, detail=True)

    ox = np.maximum(0.0, np.abs(xx - cx) - half_x)
    oz = np.maximum(0.0, np.abs(zz - cz) - half_z)
    d_out = np.hypot(ox, oz)
    r_world = np.hypot(xx - cx, zz - cz)

    t_rise = _smoothstep(0.0, rise_dist, d_out)
    outer_drop = 1.0 - 0.55 * _smoothstep(radius * 0.68, radius * 0.99, r_world)
    yy = base_y + t_rise * (h_km * height_scale) * outer_drop
    yy = np.where(d_out <= 0.0, base_y, yy)

    # World-space vertex normals from central differences on the grid
    step = (2.0 * radius) / float(grid_n)
    dy_dx = np.gradient(yy, step, axis=1)
    dy_dz = np.gradient(yy, step, axis=0)
    nx = -dy_dx
    ny = np.ones_like(yy)
    nz = -dy_dz
    nlen = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-8
    nx /= nlen
    ny /= nlen
    nz /= nlen

    vcols = None
    if bake_vcol:
        # Shade in skybox space (XZ negated to align with skybox sun/moon & ridges)
        tf_km = np.hypot(sx_km, sz_km).astype(np.float32)
        hy_km = np.maximum(0.0, (yy - base_y) / max(height_scale, 1.0)).astype(np.float32)
        # Convert world normal back to skybox space (-nx, +ny, -nz)
        snx = -nx.astype(np.float32)
        sny = ny.astype(np.float32)
        snz = -nz.astype(np.float32)
        # View ray from player center to vertex in skybox space
        vlen = np.sqrt(sx_km * sx_km + hy_km * hy_km + sz_km * sz_km) + 1e-5
        hdx = sx_km / vlen
        hdy = (hy_km - 0.35) / vlen
        hdz = sz_km / vlen

        flat_col = shade_terrain_points(
            sx_km.ravel(), hy_km.ravel(), sz_km.ravel(),
            snx.ravel(), sny.ravel(), snz.ravel(),
            tf_km.ravel(), hdx.ravel(), hdy.ravel(), hdz.ravel(),
            pal, seed=seed, cast_shadows=True,
        )
        # Match evaluate_sky's 0.95 tonal lift and blend outer skirt cleanly into horizon mist
        flat_col = np.power(np.clip(flat_col, 0.0, 1.0), 0.95)
        vcols = flat_col.reshape(grid_n + 1, grid_n + 1, 3)

        # Seamless outer skirt melt into azimuth-matched sky horizon mist
        light_v = np.array(pal["moon_to"], dtype=np.float32)
        light_v /= np.linalg.norm(light_v)
        az = np.arctan2(hdx, hdz)
        az_align = 0.5 + 0.5 * np.cos(az - math.atan2(float(light_v[0]), float(light_v[2])))
        outer_mist = _lerp3(pal["mist_far_cool"], pal["mist_far_warm"], np.power(az_align, 1.5))
        outer_mist = np.power(np.clip(outer_mist, 0.0, 1.0), 0.95)
        skirt_t = _smoothstep(radius * 0.72, radius * 0.98, r_world)[..., None]
        vcols = vcols * (1.0 - skirt_t) + outer_mist * skirt_t

    out_obj.parent.mkdir(parents=True, exist_ok=True)
    uv_scale = 1200.0
    tris_flat = []
    tris_cliff = []

    for iz in range(grid_n):
        for ix in range(grid_n):
            mx = 0.5 * (xs[ix] + xs[ix + 1])
            mz = 0.5 * (zs[iz] + zs[iz + 1])
            if math.hypot(mx - cx, mz - cz) > radius * 0.99:
                continue
            v00 = iz * (grid_n + 1) + ix + 1
            v10 = v00 + 1
            v01 = (iz + 1) * (grid_n + 1) + ix + 1
            v11 = v01 + 1
            if flat_tex == cliff_tex:
                target = tris_flat
            else:
                avg_ny = 0.25 * (ny[iz, ix] + ny[iz, ix + 1] + ny[iz + 1, ix] + ny[iz + 1, ix + 1])
                target = tris_flat if avg_ny > 0.78 else tris_cliff
            target.append((v00, v01, v11))
            target.append((v00, v11, v10))

    with open(out_obj, "w", encoding="utf-8") as f:
        f.write(f"# Roerich-Bryce 2026 matching 3D sky_mesh ({style}, seed={seed}, vcol={bake_vcol})\n")
        for iz in range(grid_n + 1):
            for ix in range(grid_n + 1):
                if vcols is not None:
                    r, g, b = vcols[iz, ix]
                    f.write(
                        f"v {xx[iz, ix]:.3f} {yy[iz, ix]:.3f} {zz[iz, ix]:.3f} "
                        f"{r:.4f} {g:.4f} {b:.4f}\n"
                    )
                else:
                    f.write(f"v {xx[iz, ix]:.3f} {yy[iz, ix]:.3f} {zz[iz, ix]:.3f}\n")
        for iz in range(grid_n + 1):
            for ix in range(grid_n + 1):
                f.write(f"vt {xx[iz, ix] / uv_scale:.4f} {zz[iz, ix] / uv_scale:.4f}\n")
        for iz in range(grid_n + 1):
            for ix in range(grid_n + 1):
                f.write(f"vn {nx[iz, ix]:.5f} {ny[iz, ix]:.5f} {nz[iz, ix]:.5f}\n")
        for mat, tlist in ((flat_tex, tris_flat), (cliff_tex, tris_cliff)):
            if not tlist:
                continue
            f.write(f"usemtl {mat}\n")
            for a, b, c in tlist:
                f.write(f"f {a}/{a}/{a} {b}/{b}/{b} {c}/{c}/{c}\n")

    return len(tris_flat) + len(tris_cliff)


def export_midground_crags_obj(
    out_obj: Path,
    pal: dict,
    seed: int = 1998,
    inner_radius: float = 1320.0,
    outer_radius: float = 13800.0,
    n_theta: int = 200,
    n_r: int = 56,
    hull_box: Tuple[float, float, float, float] = (-1408.0, 1408.0, -1408.0, 1408.0),
    base_y: float = -184.0,
    valley_y: float = -340.0,
    peak_scale: float = 1850.0,
    pass_azimuths_deg: Tuple[Tuple[float, float], ...] = (
        (-147.0, 30.0),  # Grand SW Moon & Sunset Gorge (frames the glowing twilight orb!)
        ( 176.0, 24.0),  # South Watch-Crypt Panoramic Valley Pass
        (  34.0, 24.0),  # NE Arrival Overlook High Saddle
        ( -62.0, 22.0),  # WNW Citadel Window Alpine Pass
    ),
    flanking_horns: Tuple[Tuple[float, float, float, float, float], ...] = (
        # (az_deg, radius_u, az_width_deg, r_width_u, peak_height_u)
        (-102.0, 5200.0, 22.0, 2600.0, 1520.0),  # West Flanking Horn (right frame of Moon Pass!)
        ( 130.0, 5600.0, 25.0, 2900.0, 1680.0),  # SE Sentinel Massif (left frame of Crypt & Shrine!)
        ( -18.0, 6200.0, 26.0, 3100.0, 1780.0),  # NW Glacier Citadel Peak (North window vista!)
        (  78.0, 5000.0, 21.0, 2500.0, 1380.0),  # East Abyssal Spire (beyond Sky-Bridge!)
        (-172.0, 9600.0, 18.0, 2600.0,  760.0),  # Distant low foothill shoulder inside far S pass
        (  -9.0, 9800.0, 22.0, 2800.0, 1420.0),  # Secondary far North twin horn
        ( 104.0, 9200.0, 22.0, 2700.0, 1340.0),  # Secondary far ESE massif wing
    ),
    tex_name: str = "sky/tempera_rock",
) -> int:
    """
    Export a high-resolution smooth polar log-radial 3D mid-ground `sky_mesh`
    featuring sculptural Nicholas Roerich flanking mountain horns separated by
    deep carved glacial V-passes (so the distant skybox Himalayas and moon/sun
    soar dramatically through the gaps while near/mid-ground crags shift with
    strong 3D parallax!).

    Uses shared smooth vertices (22k+ tris), fine-step analytical heightfield
    normals for razor-sharp ridge shading without low-poly triangle faceting,
    and baked Roerich tempera vertex colors (`v x y z r g b`) aligned to
    3dyne's +180 deg sky_matrix yaw offset.
    """
    hx0, hx1, hz0, hz1 = hull_box
    cx = 0.5 * (hx0 + hx1)
    cz = 0.5 * (hz0 + hz1)
    half_x = 0.5 * (hx1 - hx0) + 220.0
    half_z = 0.5 * (hz1 - hz0) + 220.0

    def _ang_diff(a: np.ndarray, b_rad: float) -> np.ndarray:
        return np.abs(np.arctan2(np.sin(a - b_rad), np.cos(a - b_rad)))

    def _eval_mg_height(x_arr: np.ndarray, z_arr: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        dx_c = x_arr - cx
        dz_c = z_arr - cz
        r_loc = np.hypot(dx_c, dz_c)
        ox = np.maximum(0.0, np.abs(dx_c) - half_x)
        oz = np.maximum(0.0, np.abs(dz_c) - half_z)
        d_out_loc = np.hypot(ox, oz)
        az_loc = np.arctan2(dx_c, dz_c)

        # 1. Carve deep V-shaped glacial passes along key scenic sightlines
        pass_keep = np.ones_like(r_loc, dtype=np.float32)
        for p_deg, p_w_deg in pass_azimuths_deg:
            da = _ang_diff(az_loc, math.radians(p_deg))
            pw = math.radians(p_w_deg)
            keep = _smoothstep(pw * 0.22, pw * 1.15, da)
            pass_keep = np.minimum(pass_keep, keep)

        # 2. Sculpt monumental pyramidal flanking horns between the passes
        horn_env = np.zeros_like(r_loc, dtype=np.float32)
        for h_az_deg, h_r, h_aw_deg, h_rw, h_pk in flanking_horns:
            da = _ang_diff(az_loc, math.radians(h_az_deg)) / math.radians(h_aw_deg)
            dr = (r_loc - h_r) / h_rw
            d_pyr = np.sqrt(da * da * 1.05 + dr * dr * 0.95) + 0.22 * np.abs(da)
            cone = np.power(np.maximum(0.0, 1.0 - d_pyr), 1.35) * h_pk
            horn_env = _smax(horn_env, cone, 180.0)

        # 3. Sharp angular crystalline alpine ridge multifractal (skybox-aligned km coords)
        sx = -dx_c / 1150.0
        sz = -dz_c / 1150.0
        wx = (value_noise2(sx * 0.35 + 2.1, sz * 0.35 - 3.7, seed + 41) - 0.5) * 1.35
        wz = (value_noise2(sx * 0.35 - 4.3, sz * 0.35 + 1.9, seed + 67) - 0.5) * 1.35
        px = (sx + wx) * 0.42
        pz = (sz + wz) * 0.42

        crag = np.zeros_like(r_loc, dtype=np.float32)
        amp = 1.0
        norm = 0.0
        c_rot, s_rot = 0.80, 0.60
        for o in range(4):
            n = value_noise2(px + 9.7 * o, pz - 6.3 * o, seed + 211 + o * 149)
            r_tent = 1.0 - np.abs(n * 2.0 - 1.0)
            crag += amp * np.power(np.clip(r_tent, 0.0, 1.0), 1.25 if o == 0 else 1.45)
            norm += amp
            nx_p = (c_rot * px - s_rot * pz) * 2.05
            nz_p = (s_rot * px + c_rot * pz) * 2.05
            px, pz = nx_p, nz_p
            amp *= 0.46
        crag = crag / norm

        t_clear = _smoothstep(0.0, 1350.0, d_out_loc)
        t_gorge = _smoothstep(0.0, 1100.0, d_out_loc)
        t_outer = 1.0 - _smoothstep(outer_radius * 0.68, outer_radius * 0.99, r_loc)

        pass_floor = base_y * (1.0 - t_gorge) + valley_y * t_gorge
        ridge_body = horn_env * (0.58 + 0.72 * crag) + (crag * crag) * peak_scale * 0.36 * pass_keep
        ridge_body *= (0.12 + 0.88 * pass_keep)
        gorge_spur = crag * 165.0 * (1.0 - pass_keep) * _smoothstep(900.0, 3200.0, d_out_loc)

        h_out = pass_floor + t_clear * t_outer * (ridge_body + gorge_spur)
        h_out = np.where(d_out_loc <= 0.0, base_y, h_out).astype(np.float32)
        return h_out, d_out_loc.astype(np.float32)

    # Polar log-radial grid: dense near playable ridge (high parallax!), smooth taper outward
    thetas = np.linspace(0.0, 2.0 * math.pi, n_theta, endpoint=False, dtype=np.float32)
    radii = np.geomspace(inner_radius, outer_radius, n_r, dtype=np.float32)
    rr, tt = np.meshgrid(radii, thetas)  # shape (n_theta, n_r)

    xx = cx + rr * np.sin(tt)
    zz = cz + rr * np.cos(tt)
    yy, d_out = _eval_mg_height(xx, zz)

    # Analytical fine-step surface normals (sharp ridge shading without low-poly triangle edges!)
    eps = np.float32(28.0)
    h_px, _ = _eval_mg_height(xx + eps, zz)
    h_mx, _ = _eval_mg_height(xx - eps, zz)
    h_pz, _ = _eval_mg_height(xx, zz + eps)
    h_mz, _ = _eval_mg_height(xx, zz - eps)
    nx_w = -(h_px - h_mx) / (2.0 * eps)
    nz_w = -(h_pz - h_mz) / (2.0 * eps)
    ny_w = np.ones_like(nx_w, dtype=np.float32)
    nlen = np.sqrt(nx_w * nx_w + ny_w * ny_w + nz_w * nz_w) + 1e-8
    nx_w /= nlen
    ny_w /= nlen
    nz_w /= nlen

    # Evaluate smooth Roerich tempera vertex colors across the shared polar vertices
    # Map mid-ground world radii (1.3k..13.8k) into the heart of the skybox's mid-to-far
    # Roerich chromatic bands (tf ~ 6..21 km) so the 3D flanking horns carry the exact
    # amethyst-violet / lapis-ultramarine mountain pigments & lavender haze of the skybox!
    km_scale = 850.0
    sx_v = -(xx - cx) / km_scale
    sz_v = -(zz - cz) / km_scale
    hy_v = np.maximum(0.0, (yy - valley_y) / 460.0).astype(np.float32)
    tf_v = (4.2 + np.hypot(sx_v, sz_v) * 1.05).astype(np.float32)

    snx_v = -nx_w
    sny_v =  ny_w
    snz_v = -nz_w

    vlen = np.sqrt(sx_v * sx_v + hy_v * hy_v + sz_v * sz_v) + 1e-5
    hdx_v = sx_v / vlen
    hdy_v = (hy_v - 0.55) / vlen
    hdz_v = sz_v / vlen

    mg_pal = dict(pal)
    mg_pal["mist_start"] = 5.0
    mg_pal["mist_end"] = 22.0
    mg_pal["dist_mist_strength"] = 0.60
    mg_pal["valley_mist_strength"] = 0.56
    mg_pal["valley_decay"] = 0.95
    mg_pal["peak_clarity"] = 0.52
    mg_pal["snow_line"] = 2.25
    mg_pal["snow_slope"] = 0.30
    mg_pal["tempera"] = True
    mg_pal["tempera_bands"] = 4.5
    mg_pal["tempera_sharpness"] = 0.44

    vcols = shade_terrain_points(
        sx_v.ravel(), hy_v.ravel(), sz_v.ravel(),
        snx_v.ravel(), sny_v.ravel(), snz_v.ravel(),
        tf_v.ravel(), hdx_v.ravel(), hdy_v.ravel(), hdz_v.ravel(),
        mg_pal, seed=seed, cast_shadows=False,
    )
    vcols = np.power(np.clip(vcols, 0.0, 1.0), 0.95).reshape(n_theta, n_r, 3)

    # Extra abyssal valley mist pooling deep below y = -120 so the gorge looks deep & cohesive
    abyss_t = _smoothstep(-90.0, -340.0, yy)[..., None]
    abyss_col = np.power(np.array(pal["mist_near"], dtype=np.float32), 0.95) * np.float32(0.85)
    vcols = vcols * (1.0 - 0.58 * abyss_t) + abyss_col * (0.58 * abyss_t)

    # Seamless near-hull floor color transition so the playable basalt floor (-180) blends
    # organically into the surrounding 3D valley without a sharp rectangular border!
    near_floor_t = (1.0 - _smoothstep(0.0, 950.0, d_out))[..., None]
    basalt_match = np.array([0.088, 0.082, 0.112], dtype=np.float32)
    vcols = vcols * (1.0 - near_floor_t) + basalt_match * near_floor_t

    # Seamless outer skirt melt into azimuth-matched sky horizon mist at outer_radius
    light_v = np.array(pal["moon_to"], dtype=np.float32)
    light_v /= np.linalg.norm(light_v)
    az_v = np.arctan2(hdx_v, hdz_v)
    az_align = 0.5 + 0.5 * np.cos(az_v - math.atan2(float(light_v[0]), float(light_v[2])))
    outer_mist = _lerp3(pal["mist_far_cool"], pal["mist_far_warm"], np.power(az_align, 1.5))
    outer_mist = np.power(np.clip(outer_mist, 0.0, 1.0), 0.95)
    skirt_t = _smoothstep(outer_radius * 0.72, outer_radius * 0.98, rr)[..., None]
    vcols = vcols * (1.0 - skirt_t) + outer_mist * skirt_t

    # Build shared-vertex OBJ (vertex 1 = center cap point, vertices 2..1+n_theta*n_r = polar grid)
    out_obj.parent.mkdir(parents=True, exist_ok=True)
    uv_scale = 480.0
    tris = []

    def _vid(it: int, ir: int) -> int:
        return 2 + (it % n_theta) * n_r + ir

    # Center cap fan (upward CCW winding)
    for it in range(n_theta):
        tris.append((1, _vid(it, 0), _vid(it + 1, 0)))

    # Polar quad rings (verified upward CCW winding for (sin(t), cos(t)))
    for ir in range(n_r - 1):
        for it in range(n_theta):
            v00 = _vid(it, ir)
            v10 = _vid(it, ir + 1)
            v01 = _vid(it + 1, ir)
            v11 = _vid(it + 1, ir + 1)
            tris.append((v00, v11, v10))
            tris.append((v00, v01, v11))

    with open(out_obj, "w", encoding="utf-8") as f:
        f.write(
            f"# Roerich-Bryce 2026 High-Res Smooth Mid-Ground Flanking Crags & Carved Passes "
            f"(seed={seed}, tris={len(tris)})\n"
        )
        # Vertex 1: hull-floor center
        f.write(
            f"v {cx:.2f} {base_y:.2f} {cz:.2f} "
            f"{basalt_match[0]:.4f} {basalt_match[1]:.4f} {basalt_match[2]:.4f}\n"
        )
        for it in range(n_theta):
            for ir in range(n_r):
                r_c, g_c, b_c = vcols[it, ir]
                f.write(
                    f"v {xx[it, ir]:.2f} {yy[it, ir]:.2f} {zz[it, ir]:.2f} "
                    f"{r_c:.4f} {g_c:.4f} {b_c:.4f}\n"
                )
        f.write(f"vt {cx / uv_scale:.4f} {cz / uv_scale:.4f}\n")
        for it in range(n_theta):
            for ir in range(n_r):
                f.write(f"vt {xx[it, ir] / uv_scale:.4f} {zz[it, ir] / uv_scale:.4f}\n")
        f.write("vn 0.00000 1.00000 0.00000\n")
        for it in range(n_theta):
            for ir in range(n_r):
                f.write(f"vn {nx_w[it, ir]:.5f} {ny_w[it, ir]:.5f} {nz_w[it, ir]:.5f}\n")
        f.write(f"usemtl {tex_name}\n")
        for a, b, c in tris:
            f.write(f"f {a}/{a}/{a} {b}/{b}/{b} {c}/{c}/{c}\n")

    return len(tris)


def main() -> None:
    ap = argparse.ArgumentParser(description="Roerich-inspired Bryce 2026 3D-raymarched cubemap generator")
    ap.add_argument("--preset", default="roerich_phobos", choices=sorted(PALETTES))
    ap.add_argument("--terrain-style", default=None, choices=["monolith", "roerich_massif", "himalaya", "obelisk_plain"],
                    help="Override the preset's terrain geometry style")
    ap.add_argument("--out-dir", type=Path, default=None, help="Output directory for 6 TGA cubemap faces")
    ap.add_argument("--size", type=int, default=512)
    ap.add_argument("--seed", type=int, default=1998)
    ap.add_argument("--preview", type=Path, default=None, help="Optional equirectangular panorama PNG")
    ap.add_argument("--preview-only", action="store_true", help="Only render panorama preview (fast iteration)")
    ap.add_argument("--export-sky-mesh", type=Path, default=None, help="Optional matching 3D sky_mesh .obj output path")
    ap.add_argument("--sky-mesh-rel", type=str, default=None, help="Relative model path stored in atmosphere.json")
    ap.add_argument("--height-scale", type=float, default=720.0, help="Vertical scale for --export-sky-mesh")
    ap.add_argument("--base-y", type=float, default=-180.0, help="Floor/skirt Y height inside hull box for --export-sky-mesh")
    ap.add_argument("--rise-dist", type=float, default=2400.0, help="Horizontal ramp distance outside hull box")
    ap.add_argument("--no-vcol", action="store_true", help="Disable baked Roerich RGB vertex colors on sky_mesh")
    ap.add_argument("--hull-box", type=float, nargs=4, default=[-1920.0, 2944.0, -1792.0, 2688.0],
                    metavar=("X0", "X1", "Z0", "Z1"), help="Playable hull clearance bounds for --export-sky-mesh")
    ap.add_argument("--write-atmosphere-only", action="store_true",
                    help="Only write atmosphere.json into --out-dir without re-rendering cubemap faces")
    args = ap.parse_args()

    pal = dict(PALETTES[args.preset])
    if args.terrain_style is not None:
        pal["terrain_style"] = args.terrain_style

    if args.export_sky_mesh is not None:
        ntris = export_matching_sky_mesh_obj(
            args.export_sky_mesh,
            pal,
            seed=args.seed,
            hull_box=tuple(args.hull_box),
            height_scale=args.height_scale,
            base_y=args.base_y,
            rise_dist=args.rise_dist,
            bake_vcol=not args.no_vcol,
        )
        print(f"  wrote matching 3D sky_mesh {args.export_sky_mesh} ({ntris} tris)")

    if args.write_atmosphere_only:
        if not args.out_dir:
            raise SystemExit("--write-atmosphere-only requires --out-dir")
        atm_path = write_atmosphere_json(args.out_dir, args.preset, pal, sky_mesh=args.sky_mesh_rel)
        print(f"  wrote atmosphere metadata {atm_path}")
    elif args.preview_only:
        if not args.preview:
            raise SystemExit("--preview-only requires --preview PATH")
        render_panorama_preview(args.preview, pal, seed=args.seed)
        print(f"  wrote panorama preview {args.preview}")
    elif args.out_dir is not None:
        generate_skybox(
            args.out_dir,
            preset=args.preset,
            size=args.size,
            seed=args.seed,
            preview_path=args.preview,
            terrain_style=args.terrain_style,
            sky_mesh_rel=args.sky_mesh_rel,
        )
    elif args.export_sky_mesh is None:
        raise SystemExit("Specify --out-dir, --preview-only, --export-sky-mesh, or --write-atmosphere-only")


if __name__ == "__main__":
    main()
