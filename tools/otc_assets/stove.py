# SPDX-License-Identifier: GPL-3.0-only
"""Stove geometry and ignition and fuel states."""

import copy

from .animations import bake_pose
from .blocks import block_definition, state_condition
from .common import NS, read_json, record
from .models import assert_block_bounds, convert_java_model, emit_geo, normalize_geo, texture_tile
from .ui import make_stove_ui


def make_stove(ctx):
    g, mats = convert_java_model(ctx, f"{NS}:block/stove", f"geometry.{NS}.stove")
    emit_geo(ctx, "stove", g)
    # Each stove owns its ignition delay, burst and four 8-tick cycle frames.
    # A global atlas flipbook cannot preserve independent ignition/reload times.
    # Java's stove has no block light emission; retain lit only as saved state.
    variants = []
    for frame, texture in enumerate(("stove_fire", *(f"stove_fire_{n}" for n in range(4))), 1):
        frame_mats = copy.deepcopy(mats)
        for material in frame_mats.values():
            if material["texture"] == texture_tile(f"{NS}:block/stove"):
                material["texture"] = texture_tile(f"{NS}:block/{texture}")
        variants.append({"condition": state_condition({"fire_frame": frame}),
                         "components": {"minecraft:material_instances": frame_mats}})
    # Keep the canonical neutral/item mesh untouched. Active poses use the
    # registered Java GeoModel hierarchy, including its 17 original UV faces;
    # it omits the flattened model's wholly interior upper-lip south face.
    source = ctx.assets / "geo/block/stove.geo.json"
    animation_source = ctx.assets / "animations/stove.animation.json"
    base = normalize_geo(source, f"geometry.{NS}.stove_source")
    clip = read_json(animation_source)["animations"]["fire"]
    for age in range(1, 20):
        name = f"stove_ignition_{age}"
        pose = bake_pose(base, clip, age/20, f"geometry.{NS}.{name}")
        assert_block_bounds(pose)
        identifier = emit_geo(ctx, name, pose)
        for original in (source, animation_source):
            record(ctx, original, ctx.rp / "models/blocks" / f"{name}.geo.json",
                   f"Registered stove GeoModel fire clip at age {age}/20s; original 17 faces, hierarchy and UV; neutral keeps canonical idle mesh")
        variants.append({"condition": state_condition({"ignition_frame": age}),
                         "components": {"minecraft:geometry": identifier}})
    # The standard wide-state adapter splits 0..19 into a low nibble + bool.
    # Geometry is independent of texture so a short custom fuel can extinguish
    # before the source's 20-tick animation countdown finishes.
    block_definition(ctx, "stove", f"geometry.{NS}.stove", mats,
                     {"lit": [False, True], "fire_frame": list(range(6)),
                      "ignition_frame": list(range(20))}, variants,
                     native_container={"slot_count": 7, "title": "container.ordertocook.stove"})
    make_stove_ui(ctx)
