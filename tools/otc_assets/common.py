# SPDX-License-Identifier: GPL-3.0-only
"""Shared paths, JSON formatting and source provenance."""

import hashlib
import json
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path


NS = "ordertocook"
ROOT = Path(__file__).resolve().parents[2]
ASSET_REL = Path("common/src/main/resources/assets/ordertocook")
BLOCKBENCH = ROOT / "assets/blockbench"


@dataclass
class ConversionContext:
    """Paths and provenance shared by one asset generation run."""

    source: Path
    out: Path
    provenance: list[dict] = field(default_factory=list)
    geometry_sources: dict[str, tuple[list[Path], str]] = field(default_factory=dict)

    @property
    def assets(self) -> Path:
        return self.source / ASSET_REL

    @property
    def bp(self) -> Path:
        return self.out / "BP"

    @property
    def rp(self) -> Path:
        return self.out / "RP"


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json(path: Path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    if {"models", "animations"}.intersection(path.parent.parts):
        serialized = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    else:
        serialized = json.dumps(obj, ensure_ascii=False, indent=2)
    path.write_text(serialized + "\n", encoding="utf-8")


def rounded(value):
    if isinstance(value, float):
        return round(value, 6) + 0.0
    if isinstance(value, list):
        return [rounded(v) for v in value]
    if isinstance(value, dict):
        return {k: rounded(v) for k, v in value.items()}
    return value


def sid(name: str) -> str:
    return re.sub(r"[^a-z0-9_.]", "_", name.lower()).strip("_")


def record(ctx, source: Path, dest: Path, operation="copy"):
    ctx.provenance.append({"source": str(source.relative_to(ctx.source)), "output": str(dest.relative_to(ctx.out)),
                       "sha256": hashlib.sha256(source.read_bytes()).hexdigest(), "operation": operation})


def copy_asset(ctx, source: Path, dest: Path):
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, dest)
    record(ctx, source, dest)
