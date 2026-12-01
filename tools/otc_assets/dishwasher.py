# SPDX-License-Identifier: GPL-3.0-only
"""Dishwasher drawer, door and plate geometry and states."""

from .animations import bake_pose
from .blocks import block_definition, state_condition
from .common import NS, read_json, record
from .models import assert_block_bounds, emit_geo, normalize_geo, texture_tile


def make_dishwasher(ctx):
    # Source drawer/door keyframes plus the original empty_out preview. Preview
    # is visual phase 6 only; it never becomes a saved washing-machine phase.
    source = ctx.assets / "geo/block/dishwasher.geo.json"
    animation_source = ctx.assets / "animations/dishwasher.animation.json"
    dishwasher_clips = read_json(animation_source)["animations"]
    base = normalize_geo(source, f"geometry.{NS}.dishwasher")
    tile = texture_tile(f"{NS}:block/dishwasher")
    mats = {"*": {"texture": tile, "render_method": "alpha_test", "ambient_occlusion": False}}
    variants = []
    phase_clips = {0: None, 1: "empty_in", 2: "dirty_in", 3: "washing", 4: "clear_out", 5: "clear_out", 6: "empty_out"}
    # Java DishwasherRenderer: 1 plate -> cube 2, 2 -> cubes 2 and 5,
    # 3+ -> all six. Separate child bones keep the original cube transforms.
    plate_count = f"q.block_state('{NS}:plates')"
    visibility = {f"{dish}_{index}": f"{plate_count} >= {1 if index == 2 else 2 if index == 5 else 3}"
                  for dish in ("drity_dish", "clear_dish") for index in range(1, 7)}
    for old in (ctx.rp / "models/blocks").glob("dishwasher_[0-5].geo.json"):
        old.unlink()
    for phase in range(7):
        frames = [0] if phase in (0, 5) else range(16)
        for frame in frames:
            clip = dishwasher_clips[phase_clips[phase]] if phase_clips[phase] else {}
            # The 2s wash loop excludes its repeated endpoint; other phases
            # include the exact terminal keyframe, including the open ready pose.
            length = clip.get("animation_length", 0)
            seconds = length if phase == 5 else length*frame/(16 if phase == 3 else 15)
            name = f"dishwasher_{phase}_{frame}"
            g = bake_pose(base, clip, seconds, f"geometry.{NS}.{name}")
            bones = g["minecraft:geometry"][0]["bones"]
            dishes = []
            for bone in bones:
                if bone["name"] == "drity_dish" and phase != 2:
                    bone["cubes"] = []
                if bone["name"] == "clear_dish" and phase not in (4, 5):
                    bone["cubes"] = []
                if bone["name"] in ("drity_dish", "clear_dish"):
                    cubes = bone.get("cubes", [])
                    for index in range(1, 7):
                        dishes.append({"name": f"{bone['name']}_{index}", "parent": bone["name"],
                                       "pivot": list(bone["pivot"]), "cubes": cubes[index-1:index]})
                    bone["cubes"] = []
            bones.extend(dishes)
            assert_block_bounds(g)
            identifier = emit_geo(ctx, name, g)
            for original in (source, animation_source):
                record(ctx, original, ctx.rp / "models/blocks" / f"{name}.geo.json", f"Source phase {phase}, frame {frame}; per-axis squash, signed-cavity UV and count-selected plates; cuboid descendant-shear approximation")
            condition = {"phase": phase} if phase in (0, 5) else {"phase": phase, "frame": frame}
            variants.append({"condition": state_condition(condition), "components": {"minecraft:geometry": {"identifier": identifier, "bone_visibility": visibility}}})
    block_definition(ctx, "dishwasher", {"identifier": f"geometry.{NS}.dishwasher_0_0", "bone_visibility": visibility}, mats,
                     {"phase": list(range(7)), "plates": list(range(4)), "frame": list(range(16))}, variants)
