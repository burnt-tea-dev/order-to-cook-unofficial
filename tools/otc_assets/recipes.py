# SPDX-License-Identifier: GPL-3.0-only
"""Survival crafting recipes."""

from .common import NS, read_json, record, write_json


def recipe(ctx, name, pattern, key, output=None, count=1):
    write_json(ctx.bp / "recipes" / (name + ".json"), {"format_version":"1.20.10","minecraft:recipe_shaped":{
        "description":{"identifier":f"{NS}:{name}"},"tags":["crafting_table"],"pattern":pattern,
        "key":{k:{"item":v} for k,v in key.items()},"unlock":{"context":"AlwaysUnlocked"},
        "result":{"item":output or f"{NS}:{name}","count":count}}})


def make_recipes(ctx):
    recipe(ctx, "guide", ["BP"], {"B":"minecraft:book","P":"minecraft:paper"})
    recipe(ctx, "order_machine", ["III","PRP","III"], {"I":"minecraft:iron_ingot","P":"minecraft:paper","R":"minecraft:redstone"})
    recipe(ctx, "board", ["PPP","SSS"], {"P":"minecraft:paper","S":"minecraft:stick"})
    recipe(ctx, "countertop", ["III","PPP"], {"I":"minecraft:iron_ingot","P":"minecraft:oak_planks"},count=2)
    recipe(ctx, "shelf", ["PPP","SSS"], {"P":"minecraft:oak_planks","S":"minecraft:stick"})
    recipe(ctx, "plate_shelf", ["P P","III"], {"P":"minecraft:oak_planks","I":"minecraft:iron_ingot"})
    recipe(ctx, "washingtable", ["I I","IBI","PPP"], {"I":"minecraft:iron_ingot","B":"minecraft:bucket","P":"minecraft:oak_planks"})
    recipe(ctx, "chair", ["P  ","PPP","S S"], {"P":"minecraft:oak_planks","S":"minecraft:stick"},count=2)
    recipe(ctx, "clean_plate", ["Q Q"," Q "], {"Q":"minecraft:quartz"},count=4)
    source = ctx.source / "common/src/main/resources/data/ordertocook/recipes/otc_upgrade_box.json"
    original = read_json(source)
    recipe(ctx, "otc_upgrade_box", original["pattern"], {k:v["item"] for k,v in original["key"].items()},
           original["result"]["item"], original["result"].get("count", 1))
    record(ctx, source, ctx.bp / "recipes/otc_upgrade_box.json", "Java shaped recipe converted to Bedrock; original ingredients and result retained")
