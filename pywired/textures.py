"""Texture catalog loader for 3dyne_legacy_artwork (gltex_res + multilayer)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

from .hobj import load_hobj


@dataclass
class TextureEntry:
    ident: str
    category: str
    name: str
    kind: str  # "gltex" or "multilayer"
    path: Optional[Path] = None
    exists: bool = True


def _ident_from_res_name(res_name: str) -> str:
    dot = res_name.find(".")
    if dot == -1:
        return ""
    return res_name[dot + 1 :].replace(".", "/")


class TextureCatalog:
    def __init__(self, artwork_root: str | Path):
        self.artwork_root = Path(artwork_root)
        self.entries: Dict[str, TextureEntry] = {}
        self._load()

    def _load(self) -> None:
        gltex_path = self.artwork_root / "res" / "gltex_res.hobj"
        if gltex_path.is_file():
            root = load_hobj(gltex_path)
            for res in root.iter_children("resource"):
                if res.name != "gltex":
                    continue
                rname = res.get_value("name")
                rpath = res.get_value("path")
                if not rname:
                    continue
                ident = _ident_from_res_name(rname)
                if "/" not in ident:
                    continue
                cat, name = ident.split("/", 1)
                full_path = self.artwork_root / rpath if rpath else None
                exists = full_path.is_file() if full_path else False
                self.entries[ident] = TextureEntry(
                    ident=ident,
                    category=cat,
                    name=name,
                    kind="gltex",
                    path=full_path,
                    exists=exists,
                )

        ml_path = self.artwork_root / "shape_config" / "multilayer.hobj"
        if ml_path.is_file():
            root = load_hobj(ml_path)
            for ml in root.iter_children("multilayer"):
                ident = ml.name
                if "/" not in ident:
                    continue
                cat, name = ident.split("/", 1)
                self.entries[ident] = TextureEntry(
                    ident=ident,
                    category=cat,
                    name=name,
                    kind="multilayer",
                    path=None,
                    exists=True,
                )

    def has(self, ident: str, require_file: bool = True) -> bool:
        entry = self.entries.get(ident)
        if not entry:
            return False
        return entry.exists if require_file else True

    def categories(self) -> Dict[str, int]:
        counts: Dict[str, int] = {}
        for e in self.entries.values():
            if not e.exists:
                continue
            counts[e.category] = counts.get(e.category, 0) + 1
        return dict(sorted(counts.items()))

    def list(
        self,
        category: Optional[str] = None,
        query: Optional[str] = None,
        only_existing: bool = True,
    ) -> List[TextureEntry]:
        out = []
        q = query.lower() if query else None
        for ident in sorted(self.entries):
            e = self.entries[ident]
            if only_existing and not e.exists:
                continue
            if category and e.category != category:
                continue
            if q and q not in ident.lower():
                continue
            out.append(e)
        return out
