# SPDX-License-Identifier: GPL-3.0-only
"""Placed takeout bag frames and container definition."""

from .animations import bake_pose
from .blocks import block_definition, state_condition
from .common import NS, read_json, record
from .models import assert_block_bounds, emit_geo, normalize_geo, texture_tile


def separate_takeout_bag_folds(g):
    """Give the two crossing paper folds distinct north/south depth surfaces.

    The original +/-22.5 degree folds have identical Z bounds, so their
    differently textured faces compete above the body. Inset only the inner
    fold by 1/32 model pixel on each side before sampling the original motion.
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


def make_takeout_bag(ctx, *, include_block_definition=True):
    # Java's placed bag has an empty block model and a complete Geo renderer.
    # Keep frame zero settled for existing worlds; frames 1..10 play maked at
    # one source tick each. Only an active placement requests native block ticks.
    bag_source = ctx.assets / "geo/block/takeout_bag_placed.geo.json"
    bag_animation = ctx.assets / "animations/takeout_bag_placed.animation.json"
    bag = normalize_geo(bag_source, f"geometry.{NS}.takeout_bag_source")
    separate_takeout_bag_folds(bag)
    bag_clip = read_json(bag_animation)["animations"]["maked"]
    bag_tile = texture_tile(f"{NS}:block/takeout_bag_placed")
    mats = {"*": {"texture": bag_tile, "render_method": "alpha_test", "ambient_occlusion": False}}
    variants = []
    for frame in range(11):
        name = "takeout_bag" if frame == 0 else f"takeout_bag_{frame}"
        seconds = .5 if frame == 0 else (frame-1)/20
        g = bake_pose(bag, bag_clip, seconds, f"geometry.{NS}.{name}")
        assert_block_bounds(g)
        identifier = emit_geo(ctx, name, g)
        for source in (bag_source, bag_animation):
            record(ctx, source, ctx.rp / "models/blocks" / f"{name}.geo.json", "Original placed-bag Geo, UVs and material; only the overlapping inner rim has 1/32px face separation; original 0.5s maked rise/scale/wobble sampled every tick; frame zero is the settled endpoint")
        variants.append({"condition": state_condition({"frame": frame}), "components": {"minecraft:geometry": identifier}})
    if not include_block_definition:
        return
    variants.append({"condition": f"q.block_state('{NS}:frame') > 0", "components": {
        "minecraft:tick": {"interval_range": [1, 1], "looping": True}, f"{NS}:bag_motion": {}}})
    block_definition(ctx, "takeout_bag", f"geometry.{NS}.takeout_bag", mats, {"frame": list(range(11))}, variants,
                     False, {"origin": [-5, 0, -5], "size": [10, 10, 10]}, native_container={"slot_count": 1})
