# SPDX-License-Identifier: GPL-3.0-only
"""Stove item, placed rig, original fire textures, and progress gauge."""

from PIL import Image

from .blocks import block_definition
from .common import NS, record
from .equipment_visual import int_property, item_and_hidden_block, make_display, pose_clock, property_ref
from .models import load_blockbench_model, normalize_geo
from .ui import make_stove_ui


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
    return texture


def add_progress_bones(mesh):
    entry = mesh["minecraft:geometry"][0]
    root = entry["bones"][0]
    hood = root["cubes"][1]["origin"]
    pixel = 0.1875

    def sprite(name, left, bottom, u, v, width, height):
        return {"name": name, "parent": root["name"], "pivot": [0, 0, 0], "cubes": [{
            "origin": [left - width * pixel, round(hood[1] + bottom, 6), round(hood[2] - 0.02, 6)],
            "size": [width * pixel, height * pixel, 0],
            "uv": {"north": {"uv": [u, 64 + v], "uv_size": [width, height]}},
        }]}

    entry["description"]["texture_height"] = 128
    entry["bones"].append(sprite("cook_flame", 4, 0.75, 2, 1, 14, 13))
    for index in range(8):
        entry["bones"].append(sprite(f"cook_arrow_{index + 1}", 0.5 - index * 3 * pixel, 0.5,
                                     2 + index * 3, 16, 3, 16))


def make_visual_textures(ctx):
    progress = make_progress_texture(ctx)
    textures = {}
    for index, name in enumerate(("stove", "stove_fire", *(f"stove_fire_{n}" for n in range(4)))):
        source = ctx.assets / f"textures/block/{name}.png"
        path = f"textures/{NS}/block/{name}_visual"
        atlas = Image.new("RGBA", (64, 128))
        with Image.open(source) as image:
            atlas.paste(image.convert("RGBA"), (0, 0))
        atlas.paste(progress, (0, 64))
        dest = ctx.rp / f"{path}.png"
        dest.parent.mkdir(parents=True, exist_ok=True)
        atlas.save(dest)
        record(ctx, source, dest, "Original fire stage texture above the stove progress sprites")
        record(ctx, ctx.assets / "textures/gui/stove.png", dest, "Stove progress sprites share the placed rig's atlas")
        textures["default" if index == 0 else f"fire_{index}"] = path
    return textures


def make_stove(ctx):
    name = "stove"
    item, materials = load_blockbench_model(ctx, f"{NS}:block/stove", f"geometry.{NS}.{name}_item")
    hidden, item_visual = item_and_hidden_block(ctx, name, item, materials)
    block_definition(ctx, name, hidden, materials,
                     {"lit": [False, True], "fire_frame": list(range(6)),
                      "ignition_frame": list(range(20)), "cook_stage": list(range(9))},
                     native_container={"slot_count": 7, "title": f"container.{NS}.stove"}, item_visual=item_visual)

    source = ctx.assets / "geo/block/stove.geo.json"
    animation = ctx.assets / "animations/stove.animation.json"
    mesh = normalize_geo(source, f"geometry.{NS}.{name}_visual")
    add_progress_bones(mesh)
    revision = property_ref("pose_revision")
    cook_stage = property_ref("cook_stage")
    lit = property_ref("lit")
    make_display(ctx, name, source, mesh, animation, {
        "lit": {"type": "bool", "default": False, "client_sync": True},
        "fire_frame": int_property(5), "cook_stage": int_property(8),
        "pose_age": int_property(20, 20), "pose_revision": int_property(65535),
    }, {
        "fire": ("v.pose_time < 1.0", "math.min(v.pose_time, 1.0)"),
    }, pose_clock(revision, f"{property_ref('pose_age')} / 20"), make_visual_textures(ctx), {
        "cook_flame": lit,
        **{f"cook_arrow_{stage}": f"{cook_stage} >= {stage}" for stage in range(1, 9)},
    }, texture_index=property_ref("fire_frame"))
    make_stove_ui(ctx)
