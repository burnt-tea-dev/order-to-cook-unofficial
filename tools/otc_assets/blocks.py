# SPDX-License-Identifier: GPL-3.0-only
"""Common Bedrock block definitions and state conditions."""

import copy

from .common import NS, write_json
from .creative import creative_menu
from .languages import block_display_key


BLOCK_VERSION = "1.21.100"
NATIVE_CONTAINER_VERSION = "1.26.60"


def state_condition(states):
    return " && ".join(f"q.block_state('{NS}:{key}') == " + (f"'{value}'" if isinstance(value, str) else str(value).lower()) for key, value in states.items())


def block_definition(ctx, name, base_geo, materials, states=None, variants=(), collision=True, selection=None,
                     native_container=None, hidden=False, loot_table=None, item_visual=None):
    if native_container is not None:
        materials, variants = copy.deepcopy(materials), copy.deepcopy(variants)
        # Native containers require 1.26.60; since 1.26.20 material occlusion is
        # numeric. Preserve the old false/true lighting meaning as 0/1.
        material_sets = [materials, *(variant.get("components", {}).get("minecraft:material_instances", {}) for variant in variants)]
        for entries in material_sets:
            for material in entries.values():
                if isinstance(material.get("ambient_occlusion"), bool):
                    material["ambient_occlusion"] = int(material["ambient_occlusion"])
    description = {"identifier": f"{NS}:{name}", "menu_category": creative_menu(name),
                   "traits": {"minecraft:placement_direction": {"enabled_states": ["minecraft:cardinal_direction"], "y_rotation_offset": 180}}}
    if hidden:
        description["menu_category"] = {"category": "none", "is_hidden_in_commands": True}
    if states:
        description["states"] = {}
        for key, values in states.items():
            if len(values) > 16:
                assert values == list(range(len(values))), "Wide state must be contiguous integer range"
                description["states"][f"{NS}:{key}"] = list(range(16))
                high = (len(values)-1)//16
                description["states"][f"{NS}:{key}_high"] = [False, True] if high == 1 else list(range(high+1))
                for variant in variants:
                    variant["condition"] = variant["condition"].replace(
                        f"q.block_state('{NS}:{key}')",
                        f"(q.block_state('{NS}:{key}') + 16 * q.block_state('{NS}:{key}_high'))")
            else:
                description["states"][f"{NS}:{key}"] = values
    particle = materials["*"]["texture"]
    components = {"minecraft:geometry": base_geo, "minecraft:material_instances": materials,
        "minecraft:collision_box": collision, "minecraft:selection_box": selection if selection is not None else collision,
        "minecraft:destructible_by_mining": {"seconds_to_destroy": 1.5},
        "minecraft:destructible_by_explosion": {"explosion_resistance": 6},
        "minecraft:loot": loot_table if loot_table is not None else f"loot_tables/blocks/{name}.json",
        "minecraft:destruction_particles": {"texture": particle, "particle_count": 50},
        "minecraft:light_dampening": 0, "minecraft:map_color": "#9b9286",
        "minecraft:movable": {"movement_type": "immovable"}, f"{NS}:interact": {}}
    if description["menu_category"].get("category", "none") != "none":
        components["minecraft:display_name"] = block_display_key(name)
    if native_container is not None:
        components["minecraft:block_entity"] = {"dynamic_properties": True, "container": native_container}
    if item_visual is not None:
        components["minecraft:item_visual"] = item_visual
    permutations = [{"condition": f"q.block_state('minecraft:cardinal_direction') == '{direction}'",
                     "components": {"minecraft:transformation": {"rotation": [0, rotation, 0]}}}
                    for direction, rotation in (("north", 0), ("south", 180), ("west", 90), ("east", -90))]
    permutations.extend(variants)
    version = NATIVE_CONTAINER_VERSION if native_container is not None else BLOCK_VERSION
    result = {"format_version": version, "minecraft:block": {"description": description, "components": components, "permutations": permutations}}
    write_json(ctx.bp / "blocks" / (name + ".json"), result)
    drop = "dirty_plate" if name == "food_plate_display" else name
    loot = {"pools": [{"rolls": 1, "entries": [{"type": "item", "name": f"{NS}:{drop}", "weight": 1}]}]}
    if name in ("food_plate_display", "takeout_bag", "board", "order_machine"):
        loot = {"pools": []}  # Script returns the unique signed stack, never an unbound duplicate.
    if loot_table is None:
        write_json(ctx.bp / "loot_tables" / "blocks" / (name + ".json"), loot)
