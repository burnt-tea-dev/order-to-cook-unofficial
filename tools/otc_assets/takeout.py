# SPDX-License-Identifier: GPL-3.0-only
"""Placed takeout bag rig and container definition."""

from .blocks import block_definition
from .common import NS, record
from .equipment_visual import int_property, item_and_hidden_block, make_display, pose_clock, property_ref
from .models import normalize_geo, texture_tile


def separate_takeout_bag_folds(g):
    """Give the two crossing paper folds distinct north/south depth surfaces.

    The original +/-22.5 degree folds have identical Z bounds, so their
    differently textured faces compete above the body. Inset only the inner
    fold by 1/32 model pixel on each side before applying the original motion.
    Keep its X/Y outline, pivot, rotation, all UVs and the source alpha mask.
    The imported geometry archive stays an unmodified source reference.
    """
    group = next(bone for bone in g["minecraft:geometry"][0]["bones"]
                 if bone["name"] == "group")
    outer, inner = group["cubes"][1:3]
    if (outer.get("rotation") != [0, 0, 22.5]
            or inner.get("rotation") != [0, 0, -22.5]
            or outer["origin"][2] != inner["origin"][2]
            or outer["size"][2] != inner["size"][2]):
        raise ValueError("Placed bag fold topology changed; review its face ownership")
    inset = 1 / 32
    inner["origin"][2] += inset
    inner["size"][2] -= 2 * inset


def make_takeout_bag(ctx):
    name = "takeout_bag"
    source = ctx.assets / "geo/block/takeout_bag_placed.geo.json"
    animation = ctx.assets / "animations/takeout_bag_placed.animation.json"
    item = normalize_geo(source, f"geometry.{NS}.{name}_item")
    separate_takeout_bag_folds(item)
    materials = {"*": {"texture": texture_tile(f"{NS}:block/takeout_bag_placed"),
                        "render_method": "alpha_test", "ambient_occlusion": False}}
    hidden, item_visual = item_and_hidden_block(ctx, name, item, materials)
    record(ctx, source, ctx.rp / f"models/blocks/{name}_item.geo.json", "Settled bag with the original fold separation")
    block_definition(ctx, name, hidden, materials, {"frame": list(range(11))},
                     collision=False, selection={"origin": [-5, 0, -5], "size": [10, 10, 10]},
                     native_container={"slot_count": 1}, item_visual=item_visual)
    mesh = normalize_geo(source, f"geometry.{NS}.{name}_visual")
    separate_takeout_bag_folds(mesh)
    stage = property_ref("pose_age")
    make_display(ctx, name, source, mesh, animation, {"pose_age": int_property(10, 10), "pose_revision": int_property(65535)}, {
        "maked": ("1.0", "math.min(v.pose_time, 0.5)"),
    }, pose_clock(property_ref("pose_revision"), f"{stage} / 20"), {"default": f"textures/{NS}/block/takeout_bag_placed"})
