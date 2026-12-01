# SPDX-License-Identifier: GPL-3.0-only
"""Placed meal and dining plate assets."""

import copy
import math

from PIL import Image

from .blocks import NATIVE_CONTAINER_VERSION, block_definition, state_condition
from .common import NS, read_json, record, write_json
from .entity_defs import entity_base, write_entity
from .models import (
    convert_java_model,
    emit_geo,
    java_cube,
    normalize_geo,
    resolve_model,
    resolve_texture,
    texture_file,
    texture_tile,
)


def separate_plate_surface_layers(ctx, g, model):
    """Keep source stain texels without a second plate face behind opaque ones.

    Java's plate-wide stain is only 0.01563 model pixels above the plate. Cut
    the hidden plate top instead of increasing that gap or changing the stain.
    All source masks are binary alpha; transparent texels retain the plate.
    """
    plate = model["elements"][0]
    stain = next((element for element in model["elements"][1:]
                  if element["from"][1] == element["to"][1]
                  and element["from"][0] == plate["from"][0]
                  and element["to"][0] == plate["to"][0]
                  and set(element["faces"]) == {"up"}
                  and not element.get("rotation", {}).get("angle")), None)
    if stain is None:
        return
    texture = resolve_texture(stain["faces"]["up"]["texture"], model["textures"])
    image = Image.open(texture_file(ctx, texture)).convert("RGBA")
    u0, v0, u1, v1 = plate["faces"]["up"]["uv"]
    su0, sv0, su1, sv1 = stain["faces"]["up"]["uv"]
    x0, _, z0 = plate["from"]
    x1, y, z1 = plate["to"]
    columns = round(abs(u1-u0) * image.width / 16)
    rows = round(abs(v1-v0) * image.height / 16)
    dx, dz = (x1-x0)/columns, (z1-z0)/rows
    cubes = g["minecraft:geometry"][0]["bones"][0]["cubes"]
    cubes[0]["uv"].pop("up")
    for row in range(rows):
        start = None
        for column in range(columns+1):
            keep = False
            if column < columns:
                x, z = x0+(column+0.5)*dx, z0+(row+0.5)*dz
                sx0, _, sz0 = stain["from"]
                sx1, _, sz1 = stain["to"]
                keep = not (sx0 <= x < sx1 and sz0 <= z < sz1)
                if not keep:
                    # Source UP UV runs from min X/Z to max X/Z.
                    # java_cube and the Bedrock importer perform matching
                    # X reflections and UP endpoint swaps; do not apply those
                    # transforms again while sampling source-space texels.
                    u = su0+(x-sx0)/(sx1-sx0)*(su1-su0)
                    v = sv0+(z-sz0)/(sz1-sz0)*(sv1-sv0)
                    keep = image.getpixel((math.floor(u*image.width/16),
                                           math.floor(v*image.height/16)))[3] == 0
            if keep and start is None:
                start = column
            if not keep and start is not None:
                left, right = x0+start*dx, x0+column*dx
                near, far = z0+row*dz, z0+(row+1)*dz
                face = copy.deepcopy(plate["faces"]["up"])
                face["uv"] = [u0+(left-x0)/(x1-x0)*(u1-u0),
                              v0+(near-z0)/(z1-z0)*(v1-v0),
                              u0+(right-x0)/(x1-x0)*(u1-u0),
                              v0+(far-z0)/(z1-z0)*(v1-v0)]
                cubes.append(java_cube({"from": [left, y, near], "to": [right, y, far],
                                        "faces": {"up": face}}, model["textures"]))
                start = None
    identifier = g["minecraft:geometry"][0]["description"]["identifier"]
    sources, operation = ctx.geometry_sources[identifier]
    ctx.geometry_sources[identifier] = (sources + [texture_file(ctx, texture)],
        operation + "; plate top omitted only behind opaque source stain texels")


# These were generated before the block and placement effect shared a mesh.
RETIRED_PLATE_ASSETS = (
    "BP/blocks/dining_plate_block.json",
    "RP/models/blocks/dining_plate_empty.geo.json",
    "RP/models/entity/dining_plate.geo.json",
    "RP/render_controllers/dining_plate.render_controllers.json",
    f"RP/textures/{NS}/entity/dining_plate_atlas.png",
)
PLATE_ADAPTATION = ("The food plate display carries prepared meals and all forty dining stages. "
                    "The original half-second placement effect shares the block's placed mesh.")


def make_food_plate_display(ctx):
    blockstates_source = ctx.assets / "blockstates/food_plate_display.json"
    blockstates = read_json(blockstates_source)["variants"]
    placed_source = ctx.assets / "geo/block/food_plate_placed.geo.json"
    placed_id = f"geometry.{NS}.food_plate_display_0"
    placed = normalize_geo(placed_source, placed_id)
    tile = texture_tile(f"{NS}:block/food_plate_placed")
    placed_materials = {"*": {"texture": tile, "render_method": "alpha_test", "ambient_occlusion": 0, "face_dimming": True}}
    ctx.geometry_sources[placed_id] = ([placed_source], "Original placed meal, shared by the display and maked effect")
    emit_geo(ctx, "food_plate_display_0", placed)
    bones = [bone["name"] for bone in placed["minecraft:geometry"][0]["bones"]]
    variants = [{"condition": state_condition({"stage": 0}), "components": {"minecraft:material_instances": placed_materials}}]
    for stage in range(1, 41):
        spec = blockstates[f"facing=north,stage={stage}"]
        if isinstance(spec, list):
            spec = spec[0]
        g, materials = convert_java_model(ctx, spec["model"], f"geometry.{NS}.food_plate_display_{stage}")
        separate_plate_surface_layers(ctx, g, resolve_model(ctx, spec["model"]))
        identifier = emit_geo(ctx, f"food_plate_display_{stage}", g)
        variants.append({"condition": state_condition({"stage": stage}),
                         "components": {"minecraft:geometry": identifier, "minecraft:material_instances": materials}})

    collision = [{"origin": [-7, 0, -7], "size": [14, 2, 14]}, {"origin": [-5, 2, -5], "size": [10, 3, 10]}]
    selection = {"origin": [-7, 0, -7], "size": [14, 5, 14]}
    dining = state_condition({"dining": True})
    variants.extend([
        {"condition": dining, "components": {
            "minecraft:collision_box": collision,
            "minecraft:selection_box": selection,
            "minecraft:destructible_by_mining": {"seconds_to_destroy": 0.1},
            "minecraft:destruction_particles": {"texture": tile, "particle_count": 0},
        }},
        {"condition": f"{dining} && (q.block_state('{NS}:stage') == 0 || math.mod(q.block_state('{NS}:stage'), 4) != 0)",
         "components": {"minecraft:tick": {"interval_range": [1, 1], "looping": True}, f"{NS}:meal_tick": {}}},
    ])
    placed_geometry = {"identifier": placed_id, "bone_visibility": {
        name: state_condition({'placement_fx': False}) for name in bones}}
    block_definition(ctx, "food_plate_display", placed_geometry, materials,
                     {"stage": list(range(41)), "dining": [False, True], "placement_fx": [False, True]}, variants,
                     False, {"origin": [-6, 0, -6], "size": [12, 5, 12]}, native_container={"slot_count": 1})
    record(ctx, blockstates_source, ctx.bp / "blocks/food_plate_display.json",
           "Original food stages for the shared prepared and dining block")

    # Keep the ID and states readable until each saved meal's chunk loads.
    # An unregistered custom block cannot be identified safely by Script API.
    shared = read_json(ctx.bp / "blocks/food_plate_display.json")["minecraft:block"]
    legacy = {"format_version": NATIVE_CONTAINER_VERSION, "minecraft:block": {
        "description": {
            "identifier": f"{NS}:dining_plate_block",
            "menu_category": {"category": "none", "is_hidden_in_commands": True},
            "traits": shared["description"]["traits"],
            "states": {f"{NS}:{name}": shared["description"]["states"][f"{NS}:{name}"]
                       for name in ("stage", "stage_high")},
        },
        "components": {
            "minecraft:geometry": {"identifier": placed_id, "bone_visibility": dict.fromkeys(bones, False)},
            "minecraft:material_instances": placed_materials,
            "minecraft:collision_box": collision,
            "minecraft:selection_box": selection,
            "minecraft:destructible_by_mining": {"seconds_to_destroy": 0.1},
            "minecraft:destructible_by_explosion": {"explosion_resistance": 6},
            "minecraft:loot": "loot_tables/empty.json",
            "minecraft:destruction_particles": {"texture": tile, "particle_count": 0},
            "minecraft:light_dampening": 0,
            "minecraft:movable": {"movement_type": "immovable"},
            f"{NS}:interact": {},
        },
    }}
    write_json(ctx.bp / "blocks/legacy_dining_plate.json", legacy)

    make_placement_effect(ctx, placed_id)
    for path in RETIRED_PLATE_ASSETS:
        (ctx.out / path).unlink(missing_ok=True)


def make_placement_effect(ctx, placed_id):
    components = entity_base("ordertocook_dining_plate")
    components.update({
        "minecraft:collision_box": {"width": 0.01, "height": 0.01},
        "minecraft:loot": {"table": "loot_tables/empty.json"},
        "minecraft:timer": {"looping": False, "time": 0.5,
                            "time_down_event": {"event": f"{NS}:despawn", "target": "self"}},
    })
    write_entity(ctx, "dining_plate", components, {
        f"{NS}:placement_age": {"type": "float", "range": [0.0, 0.5], "default": 0.0, "client_sync": True},
    })
    write_json(ctx.rp / "entity/dining_plate.entity.json", {"format_version": "1.10.0", "minecraft:client_entity": {"description": {
        "identifier": f"{NS}:dining_plate", "materials": {"default": "entity_alphatest"},
        "textures": {"default": f"textures/{NS}/block/food_plate_placed"},
        "geometry": {"default": placed_id},
        "animations": {"placed": f"animation.{NS}.food_plate_placed.maked"},
        "scripts": {"animate": ["placed"]},
        "render_controllers": ["controller.render.default"],
    }}})
