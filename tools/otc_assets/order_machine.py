# SPDX-License-Identifier: GPL-3.0-only
"""Printer item and placed paper motion."""

from .blocks import block_definition
from .common import NS, read_json, record, write_json
from .equipment_visual import int_property, item_and_hidden_block, make_display, pose_clock, property_ref
from .models import normalize_geo, texture_tile


def make_order_machine(ctx):
    name = "order_machine"
    source = ctx.assets / "geo/block/order_machine.geo.json"
    animation = ctx.assets / "animations/order_machine.animation.json"
    item = normalize_geo(source, f"geometry.{NS}.{name}_item")
    next(bone for bone in item["minecraft:geometry"][0]["bones"] if bone["name"] == "group").pop("cubes")
    materials = {"*": {"texture": texture_tile(f"{NS}:block/order_machine_geo"),
                        "render_method": "alpha_test", "ambient_occlusion": False}}
    hidden, item_visual = item_and_hidden_block(ctx, name, item, materials)
    record(ctx, source, ctx.rp / f"models/blocks/{name}_item.geo.json", "Printer item with no ticket")
    block_definition(ctx, name, hidden, materials,
                     {"mode": ["idle", "printing", "waiting"], "frame": list(range(16))},
                     collision={"origin": [-7, 0, -7], "size": [14, 14, 14]}, item_visual=item_visual)
    path = ctx.bp / f"blocks/{name}.json"
    block = read_json(path)
    block["minecraft:block"]["components"].update({
        "minecraft:tick": {"interval_range": [1, 1], "looping": True}, f"{NS}:machine_timing": {},
    })
    write_json(path, block)

    mesh = normalize_geo(source, f"geometry.{NS}.{name}_visual")
    mode = property_ref("mode")
    revision = property_ref("pose_revision")
    make_display(ctx, name, source, mesh, animation, {
        "mode": int_property(2), "pose_age": int_property(20), "pose_revision": int_property(65535),
    }, {
        "neworder": (f"{mode} != 0", f"{mode} == 2 ? 1.0 : math.min(v.pose_time, 1.0)"),
    }, pose_clock(revision, f"{property_ref('pose_age')} / 20"),
        {"default": f"textures/{NS}/block/order_machine_geo"}, {"group": f"{mode} != 0"})
