# SPDX-License-Identifier: GPL-3.0-only
"""Stove geometry and ignition and fuel states."""

import copy

from PIL import Image

from .animations import bake_pose
from .blocks import block_definition, state_condition
from .common import NS, read_json, record
from .models import assert_block_bounds, load_blockbench_model, emit_geo, normalize_geo, texture_tile
from .ui import make_stove_ui


STOVE_PROGRESS_TILE = f"{NS}_stove_progress"
STOVE_PROGRESS_TEXTURE = f"textures/{NS}/block/stove_progress"


def make_progress_texture(ctx):
    source = ctx.assets / "textures/gui/stove.png"
    texture = Image.new("RGBA", (32, 32))
    with Image.open(source) as original:
        for rect, offset in (((176, 0, 190, 13), (2, 1)), ((176, 14, 200, 30), (2, 16))):
            sprite = original.crop(rect).convert("RGBA")
            for y in range(sprite.height):
                for x in range(sprite.width):
                    if sprite.getpixel((x, y))[:3] == (198, 198, 198):
                        sprite.putpixel((x, y), (0, 0, 0, 0))
            texture.paste(sprite, offset)
    dest = ctx.rp / f"{STOVE_PROGRESS_TEXTURE}.png"
    dest.parent.mkdir(parents=True, exist_ok=True)
    texture.save(dest)
    record(ctx, source, dest, "Forge stove flame and arrow sprites with the GUI background removed")


def add_progress_bones(mesh):
    entry = mesh["minecraft:geometry"][0]
    # The existing hood is the first bone's second cube in both the neutral
    # and ignition meshes. Follow its baked front face through the wobble.
    hood = entry["bones"][0]["cubes"][1]["origin"]
    texture_width = entry["description"]["texture_width"]
    texture_height = entry["description"]["texture_height"]
    pixel = 0.1875

    def sprite(name, left, bottom, u, v, width, height):
        return {"name": name, "pivot": [0, 0, 0], "cubes": [{
            "origin": [left - width * pixel, round(hood[1] + bottom, 6), round(hood[2] - 0.02, 6)],
            "size": [width * pixel, height * pixel, 0],
            "uv": {"north": {
                "uv": [u * texture_width / 32, v * texture_height / 32],
                "uv_size": [width * texture_width / 32, height * texture_height / 32],
                "material_instance": STOVE_PROGRESS_TILE,
            }},
        }]}

    entry["bones"].append(sprite("cook_flame", 4, 0.75, 2, 1, 14, 13))
    # The north face is viewed from -Z. Each sliver extends from left to right.
    for index in range(8):
        entry["bones"].append(sprite(f"cook_arrow_{index + 1}", 0.5 - index * 3 * pixel, 0.5,
                                     2 + index * 3, 16, 3, 16))


def progress_geometry(identifier):
    return {"identifier": identifier, "bone_visibility": {
        "cook_flame": f"q.block_state('{NS}:lit')",
        **{f"cook_arrow_{stage}": f"q.block_state('{NS}:cook_stage') >= {stage}" for stage in range(1, 9)},
    }}


def make_stove(ctx):
    g, mats = load_blockbench_model(ctx, f"{NS}:block/stove", f"geometry.{NS}.stove")
    mats[STOVE_PROGRESS_TILE] = {"texture": STOVE_PROGRESS_TILE, "render_method": "alpha_test",
                                "ambient_occlusion": 0, "face_dimming": False}
    make_progress_texture(ctx)
    add_progress_bones(g)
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
        add_progress_bones(pose)
        assert_block_bounds(pose)
        identifier = emit_geo(ctx, name, pose)
        for original in (source, animation_source):
            record(ctx, original, ctx.rp / "models/blocks" / f"{name}.geo.json",
                   f"Registered stove GeoModel fire clip at age {age}/20s; original 17 faces, hierarchy and UV; neutral keeps canonical idle mesh")
        variants.append({"condition": state_condition({"ignition_frame": age}),
                         "components": {"minecraft:geometry": progress_geometry(identifier)}})
    # The standard wide-state adapter splits 0..19 into a low nibble + bool.
    # Geometry is independent of texture so a short custom fuel can extinguish
    # before the source's 20-tick animation countdown finishes.
    block_definition(ctx, "stove", progress_geometry(f"geometry.{NS}.stove"), mats,
                     {"lit": [False, True], "fire_frame": list(range(6)),
                      "ignition_frame": list(range(20)), "cook_stage": list(range(9))}, variants,
                     native_container={"slot_count": 7, "title": "container.ordertocook.stove"})
    make_stove_ui(ctx)
