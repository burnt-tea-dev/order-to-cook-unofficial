#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Refresh the checked-in Bedrock models using Blockbench 5.2.2."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.otc_assets.common import BLOCKBENCH, NS, ROOT, ConversionContext, read_json, rounded, write_json
from tools.otc_assets.models import model_path, resolve_model, resolve_texture, texture_tile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT / "upstream/reference")
    args = parser.parse_args()
    ctx = ConversionContext(args.source.resolve(), BLOCKBENCH / "models")
    java_models = ctx.assets / "models"
    paths = sorted(set((java_models / "block").rglob("*.json")) | {
        model_path(ctx, f"{NS}:item/{name}") for name in ("helmet", "refrigerator", "washingtable")
    })
    models = []
    for path in paths:
        name = path.relative_to(java_models).with_suffix("")
        model = resolve_model(ctx, f"{NS}:{name.as_posix()}")
        authored = BLOCKBENCH / "source" / name.with_suffix(".json")
        if authored.is_file():
            model.update(read_json(authored))
        textures = model.get("textures", {})
        model["textures"] = {key: resolve_texture(value, textures) for key, value in textures.items()}
        models.append({"name": name.as_posix(), "model": model})

    result = subprocess.run(["node", ROOT / "tools/blockbench_export.mjs"], input=json.dumps(models),
                            text=True, stdout=subprocess.PIPE, check=True)
    exports = json.loads(result.stdout)
    for name, exported in exports.items():
        for bone in exported["minecraft:geometry"][0].get("bones", []):
            for cube in bone.get("cubes", []):
                for face in cube["uv"].values():
                    face["material_instance"] = texture_tile(face["material_instance"])
        write_json(ctx.out / f"{name}.geo.json", rounded(exported))
    print(f"Exported {len(exports)} Bedrock models with Blockbench 5.2.2")


if __name__ == "__main__":
    main()
