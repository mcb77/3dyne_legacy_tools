"""Parser and serializer for 3dyne HObj (.hobj / .class) files."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterator, List, Optional, Tuple


@dataclass
class HPair:
    type: str
    key: str
    value: str


@dataclass
class HObj:
    type: str
    name: str
    pairs: List[HPair] = field(default_factory=list)
    children: List["HObj"] = field(default_factory=list)

    def get_pair(self, key: str) -> Optional[HPair]:
        for p in self.pairs:
            if p.key == key:
                return p
        return None

    def get_value(self, key: str, default: Optional[str] = None) -> Optional[str]:
        p = self.get_pair(key)
        return p.value if p is not None else default

    def set_pair(self, ptype: str, key: str, value: str) -> None:
        for p in self.pairs:
            if p.key == key:
                p.type = ptype
                p.value = value
                return
        self.pairs.append(HPair(ptype, key, value))

    def iter_children(self, obj_type: Optional[str] = None) -> Iterator["HObj"]:
        for ch in self.children:
            if obj_type is None or obj_type == "*" or ch.type == obj_type:
                yield ch


def tokenize_hobj(text: str) -> List[str]:
    """Tokenize 3dyne tokenstream syntax (comments // or #, quoted strings, braces)."""
    tokens: List[str] = []
    i = 0
    n = len(text)
    while i < n:
        c = text[i]
        if c.isspace():
            i += 1
            continue
        if c == "#" or (c == "/" and i + 1 < n and text[i + 1] == "/"):
            nl = text.find("\n", i)
            i = n if nl == -1 else nl + 1
            continue
        if c == '"':
            j = i + 1
            buf = []
            while j < n and text[j] != '"':
                if text[j] == "\\" and j + 1 < n:
                    j += 1
                buf.append(text[j])
                j += 1
            tokens.append("".join(buf))
            i = j + 1 if j < n else n
            continue
        if c in "{}()":
            tokens.append(c)
            i += 1
            continue
        j = i
        while j < n and not text[j].isspace() and text[j] not in '{}()"':
            j += 1
        tokens.append(text[i:j])
        i = j
    return tokens


def parse_hobj(text: str) -> HObj:
    tokens = tokenize_hobj(text)
    pos = 0
    n = len(tokens)

    def parse_node() -> HObj:
        nonlocal pos
        if pos >= n or tokens[pos] not in ("obj", "class"):
            raise ValueError(f"Expected 'obj' or 'class' at token {pos}: {tokens[pos:pos+4]}")
        pos += 1
        obj_type = tokens[pos]
        obj_name = tokens[pos + 1]
        pos += 2
        if pos >= n or tokens[pos] != "{":
            raise ValueError(f"Expected '{{' after {obj_type} {obj_name}")
        pos += 1
        node = HObj(type=obj_type, name=obj_name)
        while pos < n and tokens[pos] != "}":
            if tokens[pos] in ("obj", "class"):
                node.children.append(parse_node())
            else:
                if pos + 2 >= n:
                    raise ValueError(f"Truncated pair inside {obj_type} {obj_name}")
                node.pairs.append(HPair(tokens[pos], tokens[pos + 1], tokens[pos + 2]))
                pos += 3
        if pos >= n or tokens[pos] != "}":
            raise ValueError(f"Missing '}}' for {obj_type} {obj_name}")
        pos += 1
        return node

    return parse_node()


def load_hobj(path: str | Path) -> HObj:
    return parse_hobj(Path(path).read_text(encoding="latin-1"))


def format_hobj(node: HObj, indent: int = 0) -> str:
    pad = "\t" * indent
    inner = "\t" * (indent + 1)
    lines = [f'{pad}obj "{node.type}" "{node.name}"', f"{pad}{{"]
    for p in node.pairs:
        lines.append(f'{inner}"{p.type}" "{p.key}" "{p.value}"')
    for ch in node.children:
        lines.append(format_hobj(ch, indent + 1))
    lines.append(f"{pad}}}")
    return "\n".join(lines) + ("\n" if indent == 0 else "")


def save_hobj(node: HObj, path: str | Path) -> None:
    Path(path).write_text(format_hobj(node), encoding="latin-1")
