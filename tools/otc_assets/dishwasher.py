# SPDX-License-Identifier: GPL-3.0-only
"""Dishwasher item and single placed rig with count-selected dishes."""

from .blocks import block_definition
from .common import NS, record
from .equipment_visual import int_property, item_and_hidden_block, make_display, pose_clock, property_ref
from .models import normalize_geo, texture_tile


def make_dishwasher(ctx):
    name = "dishwasher"
    source = ctx.assets / "geo/block/dishwasher.geo.json"
    animation = ctx.assets / "animations/dishwasher.animation.json"
    item = normalize_geo(source, f"geometry.{NS}.{name}_item")
    for bone in item["minecraft:geometry"][0]["bones"]:
        if bone["name"] in ("drity_dish", "clear_dish"):
            bone.pop("cubes")
    materials = {"*": {"texture": texture_tile(f"{NS}:block/{name}"),
                        "render_method": "alpha_test", "ambient_occlusion": False}}
    hidden, item_visual = item_and_hidden_block(ctx, name, item, materials)
    record(ctx, source, ctx.rp / f"models/blocks/{name}_item.geo.json", "Closed dishwasher item without dishes")
    # Old chunk palettes still contain these states. No permutation uses them.
    block_definition(ctx, name, hidden, materials,
                     {"phase": list(range(7)), "plates": list(range(4)), "frame": list(range(16))},
                     item_visual=item_visual)

    mesh = normalize_geo(source, f"geometry.{NS}.{name}_visual")
    bones = mesh["minecraft:geometry"][0]["bones"]
    phase = property_ref("phase")
    plates = property_ref("plates")
    visibility = {}
    for dish, shown in (("drity_dish", f"{phase} == 2"), ("clear_dish", f"{phase} == 4 || {phase} == 5")):
        parent = next(bone for bone in bones if bone["name"] == dish)
        for index, cube in enumerate(parent.pop("cubes"), 1):
            bone = f"{dish}_{index}"
            bones.append({"name": bone, "parent": dish, "pivot": parent["pivot"], "cubes": [cube]})
            count = 1 if index == 2 else 2 if index == 5 else 3
            visibility[bone] = f"({shown}) && {plates} >= {count}"
    make_display(ctx, name, source, mesh, animation,
                 {"phase": int_property(6), "plates": int_property(3), "pose_age": int_property(80), "pose_revision": int_property(65535)}, {
        "empty_in": (f"{phase} == 1", "math.min(v.pose_time * 0.6667 / 0.7, 0.6667)"),
        "dirty_in": (f"{phase} == 2", "math.min(v.pose_time, 1.5)"),
        "washing": (f"{phase} == 3", "math.mod(v.pose_time, 2.0)"),
        "clear_out": (f"{phase} == 4 || {phase} == 5", f"{phase} == 5 ? 1.1667 : math.min(v.pose_time * 1.1667 / 1.2, 1.1667)"),
        "empty_out": (f"{phase} == 6", "math.min(v.pose_time, 1.1667)"),
    }, pose_clock(property_ref("pose_revision"), f"{property_ref('pose_age')} / 20"),
        {"default": f"textures/{NS}/block/{name}"}, visibility)
