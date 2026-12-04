# SPDX-License-Identifier: GPL-3.0-only
"""Placed meal and dining plate assets."""

from .blocks import NATIVE_CONTAINER_VERSION, block_definition, state_condition
from .common import NS, read_json, record, write_json
from .entity_defs import entity_base, write_entity
from .models import (
    load_blockbench_model,
    emit_geo,
    normalize_geo,
    texture_tile,
)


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
        g, materials = load_blockbench_model(ctx, spec["model"], f"geometry.{NS}.food_plate_display_{stage}")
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
