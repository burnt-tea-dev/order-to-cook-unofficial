# SPDX-License-Identifier: GPL-3.0-only
"""Customer and helper entities and shared render controller output."""

import copy
import json

from .common import NS, read_json, record, write_json
from .entity_defs import entity_base, write_entity
from .models import geometry, normalize_geo
from .motorcycle import (
    make_motorcycle_client_entity,
    make_motorcycle_drive_animation,
    make_motorcycle_entity,
    make_motorcycle_geo,
)


def make_customer_names(ctx):
    """NpcNames.java trims and deduplicates each locale in insertion order."""
    destination = ctx.bp / "scripts/customer_names.js"
    destination.parent.mkdir(parents=True, exist_ok=True)
    source = "// SPDX-License-Identifier: GPL-3.0-only\n// Generated from pinned upstream npc_names*.json by tools/convert_assets.py.\n"
    for key, filename in (("DEFAULT_CUSTOMER_NAMES", "npc_names.json"), ("ENGLISH_CUSTOMER_NAMES", "npc_names_en_us.json")):
        path = ctx.assets / filename
        names = list(dict.fromkeys(name.strip() for name in read_json(path)["npc_names"] if isinstance(name, str) and name.strip()))
        source += f"export const {key} = Object.freeze(" + json.dumps(names, ensure_ascii=False) + ");\n"
        record(ctx, path, destination, "Original customer names; Java insertion-order deduplication and trimming")
    destination.write_text(source, encoding="utf-8")


def customer_reaction_clock(durations=None):
    """Native one-tick event counter; entity properties retain progress on disk."""
    durations = durations or {1: 12, 2: 12, 3: 40, 4: 60, 5: 120, 6: 110, 7: 10}
    age, done, elapsed = (f"{NS}:reaction_tick", f"{NS}:reaction_done", f"{NS}:action_elapsed")
    properties = {
        age: {"type": "int", "range": [0, max(durations.values())], "default": 0},
        done: {"type": "bool", "default": False},
        elapsed: {"type": "float", "range": [0.0, max(durations.values()) / 20], "default": 0.0, "client_sync": True},
    }
    groups = {}; events = {}
    group_names = [f"{NS}:reaction_clock_{action}" for action in durations]
    for action, ticks in durations.items():
        group = f"{NS}:reaction_clock_{action}"
        tick = f"{NS}:reaction_tick_{action}"
        groups[group] = {"minecraft:timer": {"looping": True, "time": 0.05,
            "time_down_event": {"event": tick, "target": "self"}}}
        events[f"{NS}:reaction_start_{action}"] = {"sequence": [
            {"remove": {"component_groups": group_names}},
            {"add": {"component_groups": [group]}},
            {"set_property": {age: 0, done: False, elapsed: 0}},
        ]}
        events[f"{NS}:reaction_resume_{action}"] = {"sequence": [
            {"remove": {"component_groups": group_names}},
            {"add": {"component_groups": [group]}},
        ]}
        events[tick] = {"sequence": [
            {"filters": {"test": "int_property", "domain": age, "operator": ">=", "value": ticks - 1},
             "remove": {"component_groups": [group]},
             "set_property": {age: ticks, done: True, elapsed: ticks / 20},
             "queue_command": {"command": f"scriptevent {NS}:reaction_finished {action}"}},
            {"filters": {"test": "int_property", "domain": age, "operator": "<", "value": ticks - 1},
             "set_property": {age: f"q.property('{age}') + 1", elapsed: f"(q.property('{age}') + 1) / 20"}},
        ]}
    return properties, groups, events


def make_customer_animation_controller(ctx):
    """Regenerate the idle/action controller independently of entity assets."""
    stages = {}
    action_transitions = [{f"action_{action}": f"q.property('{NS}:action') == {action}"} for action in range(1, 8)]
    idle_transitions = [{"idle": f"q.property('{NS}:action') == 0"}]
    riding = f"q.is_riding_any_entity_of_type('{NS}:seat')"
    source_idles = read_json(ctx.assets / "animations/npc.animation.json")["animations"]
    idle_length = "0"
    for stage, clip in (("waiting", "wait"), ("seated", "sit")):
        for index in range(1, 5):
            length = source_idles[f"customer_{clip}_{index}"]["animation_length"]
            condition = f"{'v.idle_seated' if stage == 'seated' else '!v.idle_seated'} && v.idle_variant == {index}"
            idle_length = f"({condition} ? {length} : {idle_length})"
    for state, other in (("idle", "idle_next"), ("idle_next", "idle")):
        # Both cycle states play a complete original clip. The native state
        # clock resets on entry even if the same variant was selected again.
        # Ride ownership, as in CustomerEntity.isChairCustomer(), selects the
        # pose; the order's eating/leaving label is not a seating decision.
        stages[state] = {
            "on_entry": [f"v.idle_seated = {riding};",
                         f"v.idle_length = {idle_length};"],
            "animations": [{f"{stage}{index}": f"{'v.idle_seated' if stage == 'seated' else '!v.idle_seated'} && v.idle_variant == {index}"}
                           for stage in ("waiting", "seated") for index in range(1, 5)],
            "blend_transition": 0,
            "transitions": copy.deepcopy(action_transitions) + [
                {other: f"(v.idle_seated != {riding}) ? {{ v.idle_variant = q.property('{NS}:animation_variant'); return 1; }}; "
                        "(q.state_time < v.idle_length) ? { return 0; }; "
                        "v.idle_roll = math.random(0, 1); "
                        "v.idle_variant = v.idle_roll < 0.55 ? 1 : (v.idle_roll < 0.7 ? 2 : (v.idle_roll < 0.85 ? 3 : 4)); return 1;"}]}
    for action in range(1, 8):
        # Authoritative server action/timer decides completion. Never loop a
        # completed eating/arrival effect simply because the clip ended locally.
        transitions = [entry for entry in action_transitions if f"action_{action}" not in entry]+copy.deepcopy(idle_transitions)
        stages[f"action_{action}"] = {"animations": [f"action{action}"], "blend_transition": 0,
            "on_exit": [f"v.idle_variant = q.property('{NS}:animation_variant');"], "transitions": transitions}
    write_json(ctx.rp / "animation_controllers/customer.animation_controllers.json", {"format_version":"1.10.0","animation_controllers":{
        f"controller.animation.{NS}.customer":{"initial_state":"idle","states":stages}}})
    return riding, idle_length


def make_entities(ctx, animation_names):
    customer = entity_base("ordertocook_customer", True, True)
    customer.update({"minecraft:collision_box": {"width": .6, "height": 1.8}, "minecraft:movement": {"value": 0},
        "minecraft:movement.basic": {}, "minecraft:navigation.walk": {"can_walk": True, "can_open_doors": True},
        "minecraft:jump.static": {}, "minecraft:nameable": {"always_show": True, "allow_name_tag_renaming": False},
        "minecraft:behavior.look_at_player": {"priority": 8, "look_distance": 8, "probability": 0.02},
        "minecraft:behavior.random_look_around": {"priority": 9}})
    props = {f"{NS}:stage": {"type": "enum", "values": ["waiting","seated","eating","leaving"], "default": "waiting", "client_sync": True},
             f"{NS}:variant": {"type": "int", "range": [0,1], "default": 0, "client_sync": True},
             f"{NS}:action": {"type": "int", "range": [0,7], "default": 0, "client_sync": True},
             f"{NS}:action_elapsed": {"type": "float", "range": [0.0,6.0], "default": 0.0, "client_sync": True},
             f"{NS}:animation_variant": {"type": "int", "range": [1,4], "default": 1, "client_sync": True}}
    clock_props, clock_groups, clock_events = customer_reaction_clock()
    props.update(clock_props)
    write_entity(ctx, "customer", customer, props, clock_events, clock_groups)
    for name in ("storage", "seat"):
        components = entity_base(f"ordertocook_{name}")
        components["minecraft:collision_box"] = {"width": .01, "height": .01}
        if name == "storage":
            components["minecraft:inventory"] = {"inventory_size": 81, "container_type": "inventory", "private": True, "can_be_siphoned_from": False}
        else:
            components["minecraft:rideable"] = {"seat_count": 1, "family_types": ["player", "ordertocook_customer"],
                "interact_text": "action.interact.sit", "pull_in_entities": False, "seats": [{"position": [0,0,0], "lock_rider_rotation": 45}]}
        write_entity(ctx, name, components)
    make_motorcycle_entity(ctx)
    make_motorcycle_geo(ctx)
    for original, short in (("drive_idle", "customer"), ("drive_idle_alex", "customer_slim")):
        source = ctx.assets / "geo" / (original + ".geo.json")
        dest = ctx.rp / "models/entity" / (short + ".geo.json")
        write_json(dest, normalize_geo(source, f"geometry.{NS}.{short}"))
        record(ctx, source, dest, "Geometry identifier and version normalization")
    write_json(ctx.rp / "models/entity/invisible.geo.json", geometry(f"geometry.{NS}.invisible", [{"name":"root", "pivot":[0,0,0]}]))
    action_clips = {1: "npc_sitspawn", 2: "npc_standspawn", 3: "npc_sittake", 4: "npc_standtake",
                    5: "npc_eat&boom", 6: "npc_eat&scale", 7: "npc_eat&scale_interrupt"}
    anims = {f"action{action}": animation_names[("npc_transition", clip)] for action, clip in action_clips.items()}
    for index in range(1,5):
        anims[f"waiting{index}"] = animation_names[("npc",f"customer_wait_{index}")]
        anims[f"seated{index}"] = animation_names[("npc",f"customer_sit_{index}")]
    # Customers use the original idle/action clips exclusively. They have zero
    # movement in Java; the old synthetic customer walk has no runtime caller.
    make_motorcycle_drive_animation(ctx)
    riding, idle_length = make_customer_animation_controller(ctx)
    anims["controller"] = f"controller.animation.{NS}.customer"
    # Entity variables are lost when the client unloads the actor. Create every
    # idle variable before any controller state is evaluated, independently of
    # initial-state entry events; state entry only updates an existing cycle.
    write_json(ctx.rp / "entity/customer.entity.json", {"format_version":"1.10.0","minecraft:client_entity":{"description":{
        "identifier":f"{NS}:customer", "materials":{"default":"entity_alphatest"},
        "textures":{"wide":f"textures/{NS}/entity/otc_zombie_custom","slim":f"textures/{NS}/entity/otc_zombie_custom2"},
        "geometry":{"wide":f"geometry.{NS}.customer","slim":f"geometry.{NS}.customer_slim"},
        "animations":anims,"scripts":{
            "initialize":[f"v.idle_variant = q.property('{NS}:animation_variant');",
                          f"v.idle_seated = {riding};",
                          f"v.idle_length = {idle_length};",
                          "v.idle_roll = 0;"],
            "animate":["controller"]},"render_controllers":[f"controller.render.{NS}.customer"],
        "spawn_egg":{"base_color":"c89d5a","overlay_color":"f3e3ca"}}}})
    for name in ("seat","storage"):
        write_json(ctx.rp / "entity" / (name + ".entity.json"), {"format_version":"1.10.0","minecraft:client_entity":{"description":{
            "identifier":f"{NS}:{name}","materials":{"default":"entity_alphatest"},
            "textures":{"default":f"textures/{NS}/entity/otc_zombie_custom"},"geometry":{"default":f"geometry.{NS}.invisible"},
            "render_controllers":[f"controller.render.{NS}.helper"]}}})
    make_motorcycle_client_entity(ctx)
    write_json(ctx.rp / "render_controllers/ordertocook.render_controllers.json", {"format_version":"1.10.0","render_controllers":{
        f"controller.render.{NS}.customer":{"arrays":{"textures":{"Array.skins":["Texture.wide","Texture.slim"]},
            "geometries":{"Array.models":["Geometry.wide","Geometry.slim"]}},
            "geometry":f"Array.models[q.property('{NS}:variant')]","materials":[{"*":"Material.default"}],"textures":[f"Array.skins[q.property('{NS}:variant')]"]},
        f"controller.render.{NS}.helper":{"geometry":"Geometry.default","materials":[{"*":"Material.default"}],"textures":["Texture.default"]},
        f"controller.render.{NS}.motorcycle":{"arrays":{"textures":{"Array.colors":["Texture.white","Texture.red","Texture.blue","Texture.yellow"]}},
            "geometry":"Geometry.default","materials":[{"*":"Material.default"}],"textures":[f"Array.colors[q.property('{NS}:color')]"]},
        f"controller.render.{NS}.motorcycle_light":{"geometry":"Geometry.default","materials":[{"*":"Material.light"}],"textures":["Texture.light"]}}})
