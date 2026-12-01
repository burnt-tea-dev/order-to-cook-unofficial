# SPDX-License-Identifier: GPL-3.0-only
"""Furniture and washing table assets, and block generation order."""

import re
from pathlib import Path

from .blocks import block_definition, state_condition
from .common import NS, record
from .dishwasher import make_dishwasher
from .fridge import make_fridge
from .models import convert_java_model, emit_geo, model_path, texture_tile
from .order_machine import make_order_machine
from .plate import make_food_plate_display
from .stove import make_stove
from .takeout import make_takeout_bag


WASHING_WATER_RENDERER = Path("forge-1.20.1/src/client/java/cn/breezeth/ordertocook/client/renderer/WashingTableWaterRenderer.java")
WASHING_WATER_OPERATION = "Static renderer water quad; reflected X, full original UV on both sides, shared block blend material"


def add_washingtable_water(ctx, g, materials):
    """Include the pinned Java renderer's quad, which is absent from its model.

    This is a narrow source parser, not a Java evaluator. Refuse a changed
    vertex/UV contract rather than silently applying the current projection.
    """
    source = ctx.source / WASHING_WATER_RENDERER
    text = source.read_text(encoding="utf-8")
    constants = {name: float(value) for name, value in re.findall(
        r"private static final float (X0|X1|Z0|Z1|Y) = ([\d.]+)f / 16f;", text)}
    vertices = re.findall(r"emitVertex\(buffer, posMat, entry, (X[01]), Y, (Z[01]), ([01])f, ([01])f,", text)
    expected = [("X0", "Z0", "0", "0"), ("X1", "Z0", "1", "0"),
                ("X1", "Z1", "1", "1"), ("X0", "Z1", "0", "1")]
    texture = re.search(r'new ResourceLocation\(ModConstants.MOD_ID, "textures/(block/[^"\n]+)\.png"\)', text)
    if (set(constants) != {"X0", "X1", "Z0", "Z1", "Y"} or vertices != expected or texture is None
            or "RenderType.entityTranslucent(WATER_TEXTURE)" not in text or "RenderSystem.disableCull()" not in text):
        raise ValueError("Unsupported WashingTableWaterRenderer quad/material contract")
    x0, x1, z0, z1, y = (constants[key] for key in ("X0", "X1", "Z0", "Z1", "Y"))
    if not (0 <= x0 < x1 <= 16 and 0 <= z0 < z1 <= 16 and 0 <= y <= 16):
        raise ValueError("WashingTableWaterRenderer quad is outside its block")
    tile = texture_tile(f"{NS}:" + texture[1])
    if tile not in materials:
        raise ValueError("WashingTableWaterRenderer texture is not declared by its block model")
    # Bedrock up/down faces have opposite vertex orders. The reverse-winding
    # underside retains the SAME physical UV corners as the Java no-cull quad.
    # Both faces have real area; no side faces, depth, UV inset or new pixels.
    g["minecraft:geometry"][0]["bones"][0]["cubes"].append({
        "origin": [8-x1, y, z0-8], "size": [x1-x0, 0, z1-z0], "uv": {
            "up": {"uv": [16, 16], "uv_size": [-16, -16], "material_instance": tile},
            "down": {"uv": [16, 0], "uv_size": [-16, 16], "material_instance": tile}}})
    # Material Instance's render_method must be shared by EVERY material on
    # one block. alpha_test cannot represent the original water alpha (133).
    for material in materials.values():
        material["render_method"] = "blend"
        if material["texture"] == tile:
            material["face_dimming"] = False
    return source


def remove_duplicate_chair_leg(g):
    """Drop only the pinned chair's second identical leg, without moving faces."""
    cubes = g["minecraft:geometry"][0]["bones"][0]["cubes"]
    if len(cubes) != 7 or cubes[2] != cubes[3]:
        raise ValueError("Changed chair duplicate-leg source contract")
    del cubes[3]


def simple_block(ctx, name, model, collision=True, selection=None):
    g, mats = convert_java_model(ctx, NS + ":block/" + model, f"geometry.{NS}.{name}")
    if name == "chair":
        remove_duplicate_chair_leg(g)
        sources, operation = ctx.geometry_sources[g["minecraft:geometry"][0]["description"]["identifier"]]
        ctx.geometry_sources[g["minecraft:geometry"][0]["description"]["identifier"]] = (sources, operation + '; one exact duplicate chair leg removed')
    emit_geo(ctx, name, g)
    block_definition(ctx, name, g["minecraft:geometry"][0]["description"]["identifier"], mats, collision=collision, selection=selection)


def make_blocks(ctx):
    simple_block(ctx, "board", "board", False, {"origin": [-8, 0, 4], "size": [16, 16, 4]})
    simple_block(ctx, "countertop", "countertop")
    simple_block(ctx, "chair", "chair", {"origin": [-5, 0, -5], "size": [10, 8, 10]}, {"origin": [-5, 0, -5], "size": [10, 16, 10]})
    make_takeout_bag(ctx)
    for name, state, maximum in (("shelf", "papers", 10), ("plate_shelf", "plates", 18), ("washingtable", "plates", 10)):
        item_visual = None
        if name == "washingtable":
            # Java's block-entity renderer does not run for its item. The
            # separate dry item uses the source parent and alpha-test materials.
            item_g, item_mats = convert_java_model(ctx, f"{NS}:item/washingtable", f"geometry.{NS}.washingtable_item")
            item_visual = {"geometry": emit_geo(ctx, "washingtable_item", item_g), "material_instances": item_mats}
        variants = []
        for count in range(maximum+1):
            extra = (f"{NS}:block/{name}_{count}",) if count else ()
            g, mats = convert_java_model(ctx, f"{NS}:block/{name}_idle", f"geometry.{NS}.{name}_{count}", extra)
            if name == "washingtable":
                renderer_source = add_washingtable_water(ctx, g, mats)
            identifier = emit_geo(ctx, f"{name}_{count}", g)
            if name == "washingtable":
                record(ctx, renderer_source, ctx.rp / "models/blocks" / f"{name}_{count}.geo.json", WASHING_WATER_OPERATION)
            variants.append({"condition": state_condition({state: count}), "components": {"minecraft:geometry": identifier, "minecraft:material_instances": mats}})
        coll = True if name == "washingtable" else {"origin": [-8, 0, 0], "size": [16, 16, 8]}
        block_definition(ctx, name, f"geometry.{NS}.{name}_0", mats, {state: list(range(maximum+1))}, variants, coll,
                         item_visual=item_visual)
        if name == "washingtable":
            record(ctx, renderer_source, ctx.bp / "blocks/washingtable.json", WASHING_WATER_OPERATION)
            record(ctx, model_path(ctx, f"{NS}:item/washingtable"), ctx.bp / "blocks/washingtable.json", "Dry block-item geometry and alpha-test material kept separate from the placed water renderer")
    make_food_plate_display(ctx)
    make_order_machine(ctx)
    make_fridge(ctx)
    make_dishwasher(ctx)
    make_stove(ctx)
