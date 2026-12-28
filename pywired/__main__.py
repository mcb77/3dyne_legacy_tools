"""CLI for inspecting, validating, snapshotting .wire projects, and browsing textures."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .textures import TextureCatalog
from .wirelib import WireProject, default_artwork_dir


def cmd_inspect(args: argparse.Namespace) -> int:
    proj = WireProject.load(args.wire)
    s = proj.summary()
    print(f"Project:    {args.wire}")
    print(f"Brushes:    {s['brushes']}  (by contents: {s['brushes_by_contents']})")
    print(f"Archetypes: {s['archetypes']}  (by type: {s['archetypes_by_type']})")
    print(f"CSurfaces:  {s['csurfaces']}")
    print(f"CPolys:     {s['cpolys']}")
    print(f"Bounds:     {s['bounds']}")
    print(f"Textures ({len(s['unique_textures'])}): {', '.join(s['unique_textures'][:25])}")
    if len(s["unique_textures"]) > 25:
        print(f"  ... (+{len(s['unique_textures']) - 25} more)")
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    proj = WireProject.load(args.wire)
    art = Path(args.artwork) if args.artwork else default_artwork_dir()
    cat = TextureCatalog(art) if art.is_dir() else None
    rep = proj.validate(cat)
    for err in rep.errors:
        print(f"ERROR:   {err}")
    for warn in rep.warnings:
        print(f"WARNING: {warn}")
    print(f"Validation {'PASSED' if rep.ok else 'FAILED'} ({len(rep.errors)} errors, {len(rep.warnings)} warnings)")
    return 0 if rep.ok else 1


def cmd_snapshot(args: argparse.Namespace) -> int:
    proj = WireProject.load(args.wire)
    w, h = (int(x) for x in args.size.lower().split("x", 1))
    cam = None
    if args.cam:
        c = [float(x) for x in args.cam]
        cam = ((c[0], c[1], c[2]), (c[3], c[4], c[5]))
    origin = tuple(float(x) for x in args.origin) if args.origin else None
    out = proj.snapshot(
        args.out,
        out_xz=args.out_xz,
        out_y=args.out_y,
        out_cam=args.out_cam,
        size=(w, h),
        cam=cam,
        cam_zoom=args.cam_zoom,
        cam_wire=args.cam_wire,
        origin=origin,
        zoom=args.zoom,
        grid=args.grid,
    )
    print(f"Snapshot saved to {out}")
    return 0


def cmd_compile(args: argparse.Namespace) -> int:
    proj = WireProject.load(args.wire)
    out = proj.compile(install_world_dir=args.install)
    print(f"Compiled successfully -> {out}")
    return 0


def cmd_textures(args: argparse.Namespace) -> int:
    art = Path(args.artwork) if args.artwork else default_artwork_dir()
    cat = TextureCatalog(art)
    if args.categories:
        for k, v in cat.categories().items():
            print(f"{k:16s} {v}")
        return 0
    entries = cat.list(category=args.category, query=args.query, only_existing=not args.all)
    for e in entries:
        tag = "[ml]" if e.kind == "multilayer" else "[gl]"
        miss = "" if e.exists else " (MISSING)"
        print(f"{tag} {e.ident}{miss}")
    print(f"Total: {len(entries)}")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python3 -m pywired", description="3dyne wired2 level tooling")
    sub = p.add_subparsers(dest="cmd", required=True)

    p_ins = sub.add_parser("inspect", help="Summarize a .wire project")
    p_ins.add_argument("wire")
    p_ins.set_defaults(func=cmd_inspect)

    p_val = sub.add_parser("validate", help="Validate brush geometry, entities, and textures")
    p_val.add_argument("wire")
    p_val.add_argument("--artwork", default=None)
    p_val.set_defaults(func=cmd_validate)

    p_snap = sub.add_parser("snapshot", help="Render headless 2D + 3D preview PNG via wired2")
    p_snap.add_argument("wire")
    p_snap.add_argument("--out", required=True)
    p_snap.add_argument("--out-xz", default=None)
    p_snap.add_argument("--out-y", default=None)
    p_snap.add_argument("--out-cam", default=None)
    p_snap.add_argument("--size", default="640x480")
    p_snap.add_argument("--cam", nargs=6, metavar=("X", "Y", "Z", "LX", "LY", "LZ"))
    p_snap.add_argument("--cam-zoom", type=float, default=4.0)
    p_snap.add_argument("--cam-wire", action="store_true")
    p_snap.add_argument("--origin", nargs=3, metavar=("X", "Y", "Z"))
    p_snap.add_argument("--zoom", type=float, default=None)
    p_snap.add_argument("--grid", type=int, default=64)
    p_snap.set_defaults(func=cmd_snapshot)

    p_cmp = sub.add_parser("compile", help="Run process3 pipeline and optionally install into dd1/world/<name>.d")
    p_cmp.add_argument("wire")
    p_cmp.add_argument("--install", default=None, help="Target world dir (e.g. run/dd1/world/demo_arena.d)")
    p_cmp.set_defaults(func=cmd_compile)

    p_tex = sub.add_parser("textures", help="List available textures from 3dyne_legacy_artwork")
    p_tex.add_argument("--artwork", default=None)
    p_tex.add_argument("--categories", action="store_true")
    p_tex.add_argument("--category", default=None)
    p_tex.add_argument("--query", default=None)
    p_tex.add_argument("--all", action="store_true", help="Include entries with missing TGA files")
    p_tex.set_defaults(func=cmd_textures)

    args = p.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
