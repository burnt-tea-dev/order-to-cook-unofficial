# SPDX-License-Identifier: GPL-3.0-only
"""Refrigerator block, item and client-side door animation."""

import copy
import math
import re

from .animations import sample_channel
from .blocks import block_definition, state_condition
from .common import NS, read_json, record, rounded, write_json
from .models import assert_block_bounds, convert_java_model, emit_geo, normalize_geo, resolve_model, texture_tile


FRIDGE_ADAPTATION = "One original refrigerator rig; client interpolates GeckoLib-eased door and shared cabinet keyframes"
LEGACY_FRIDGE_ADAPTATIONS = ("Two-part refrigerator with complete independent doors", "Original GeckoLib elastic/bounce easing and appliance squash")
LEGACY_FRIDGE_MODEL = re.compile(r"refrigerator_(?:lower|upper)_(?:close_)?[0-9]+(?:_root_[0-9]+)?[.]geo[.]json")
FRIDGE_VISUAL = f"{NS}:fridge_visual"
DOORS = (("upper", "up"), ("lower", "down"))


def uv_crop_y(face, old_top, old_bottom, new_top, new_bottom):
    """Crop the vertical face UV rectangle used by the player pose converter."""
    result = copy.deepcopy(face)
    old_height = old_top-old_bottom
    if not old_height:
        return result
    t0 = (old_top-new_top)/old_height
    t1 = (old_top-new_bottom)/old_height
    result["uv"][1] += result["uv_size"][1] * t0
    result["uv_size"][1] *= t1-t0
    return result


def make_fridge_item_visual(ctx):
    """Use Java's complete block item, independently of the two placed halves."""
    model_name = f"{NS}:item/refrigerator"
    identifier = f"geometry.{NS}.refrigerator_item"
    g, materials = convert_java_model(ctx, model_name, identifier)
    entry = g["minecraft:geometry"][0]
    # The complete 32px cabinet exceeds the block-item geometry envelope.
    # Halve it around the item centre (0,8,0) to fit Bedrock. Apply the
    # original Java display transforms to this mesh for every item view.
    for cube in entry["bones"][0]["cubes"]:
        cube["origin"] = [cube["origin"][0]/2, 4+cube["origin"][1]/2, cube["origin"][2]/2]
        cube["size"] = [value/2 for value in cube["size"]]
    display = resolve_model(ctx, model_name)["display"]
    entry["item_display_transforms"] = {}
    for context in ("gui", "ground", "fixed", "firstperson_righthand", "firstperson_lefthand",
                    "thirdperson_righthand", "thirdperson_lefthand"):
        entry["item_display_transforms"][context] = copy.deepcopy(display[context])
    for material in materials.values():
        material["ambient_occlusion"] = 0
    sources, _ = ctx.geometry_sources[identifier]
    operation = "Complete Java refrigerator item parent, all faces/UVs; half-size mesh about item centre with original Java display transforms; independent of placed halves"
    ctx.geometry_sources[identifier] = (sources, operation)
    item_visual = {"geometry": emit_geo(ctx, "refrigerator_item", g), "material_instances": materials}
    for source in sources:
        record(ctx, source, ctx.bp / "blocks/refrigerator.json", operation)
    return item_visual


def bedrock_track(track):
    """Keep source keys and subdivide only the spans with GeckoLib easing."""
    keys = sorted((float(time), value) for time, value in track.items())
    times = []
    for index, (time, value) in enumerate(keys):
        if index and "easing" in value:
            start = keys[index - 1][0]
            steps = math.ceil((time - start) * 60)
            times.extend(start + (time - start) * step / steps for step in range(1, steps))
        times.append(time)
    return {str(rounded(time)): rounded(sample_channel(track, time, [])) for time in times}


def make_fridge_visual(ctx, source, geometry):
    identifier = geometry["minecraft:geometry"][0]["description"]["identifier"]
    path = ctx.rp / "models/entity/fridge_visual.geo.json"
    write_json(path, geometry)
    record(ctx, source, path, "Original full refrigerator rig, with signed cavity geometry normalized for Bedrock")

    animation = ctx.assets / "animations/refrigerator.animation.json"
    clips = read_json(animation)["animations"]
    shared_root = clips["up_close"]["bones"]["bone"]
    if shared_root != clips["down_close"]["bones"]["bone"]:
        raise ValueError("Refrigerator close clips disagree on the shared cabinet tracks")
    aliases = {}
    animations = {}

    def add_clip(name, bones, clock, length):
        aliases[name] = f"animation.{NS}.fridge.{name}"
        animations[aliases[name]] = {
            "loop": "hold_on_last_frame", "animation_length": length, "anim_time_update": clock,
            "bones": {bone: {channel: bedrock_track(track) for channel, track in channels.items()}
                      for bone, channels in bones.items()},
        }

    active_clips = []
    update = []
    for half, prefix in DOORS:
        target = f"v.{half}_target"
        closing = f"v.{half}_closing"
        phase = f"v.{half}_phase"
        update.extend([
            f"{target} = q.property('{NS}:{half}_open');",
            f"{closing} = v.fridge_initialized && ({closing} || ({phase} >= 1 && !{target}));",
            f"{phase} = v.fridge_initialized ? math.clamp({phase} + ({target} ? q.delta_time : -q.delta_time), 0, 1) : {target};",
            f"{closing} = {closing} && {phase} > 0 && {phase} < 1;",
        ])
        for mode, clock, weight in (("open", phase, f"!{closing}"), ("close", f"1 - {phase}", closing)):
            name = f"{prefix}_{mode}"
            clip = clips[name]
            add_clip(name, {bone: tracks for bone, tracks in clip["bones"].items() if bone != "bone"},
                     clock, clip["animation_length"])
            active_clips.append({name: weight})
    # A single cabinet track prevents two simultaneous closes applying squash
    # twice. The lower controller takes precedence, as it does in Java.
    add_clip("cabinet_close", {"bone": shared_root},
             "1 - (v.lower_closing ? v.lower_phase : v.upper_phase)", clips["down_close"]["animation_length"])
    active_clips.append({"cabinet_close": "v.upper_closing || v.lower_closing"})
    path = ctx.rp / "animations/refrigerator.animation.json"
    write_json(path, {"format_version": "1.8.0", "animations": animations})
    record(ctx, animation, path, "Original door and shared cabinet tracks; GeckoLib easing expanded into client-interpolated keys")

    controller = f"controller.animation.{NS}.fridge"
    path = ctx.rp / "animation_controllers/fridge.animation_controllers.json"
    write_json(path, {"format_version": "1.10.0", "animation_controllers": {
        controller: {"initial_state": "doors", "states": {"doors": {"animations": active_clips}}},
    }})
    record(ctx, animation, path, "Independent reversible source door clips with one shared cabinet track")
    path = ctx.rp / "entity/fridge_visual.entity.json"
    write_json(path, {"format_version": "1.10.0", "minecraft:client_entity": {"description": {
        "identifier": FRIDGE_VISUAL,
        "materials": {"default": "entity_alphatest"},
        "textures": {"default": f"textures/{NS}/block/refrigerator"},
        "geometry": {"default": identifier},
        "animations": {**aliases, "doors": controller},
        "scripts": {
            "initialize": ["v.fridge_initialized = 0;"],
            "pre_animation": [*update, "v.fridge_initialized = 1;"],
            "animate": ["doors"],
        },
        "render_controllers": ["controller.render.default"],
    }}})
    record(ctx, source, path, "Bind the source refrigerator rig and texture to the client-owned door animation")
    write_json(ctx.bp / "entities/fridge_visual.json", {"format_version": "1.26.60", "minecraft:entity": {
        "description": {
            "identifier": FRIDGE_VISUAL,
            "is_spawnable": False,
            "is_summonable": True,
            "properties": {f"{NS}:{half}_open": {"type": "bool", "default": False, "client_sync": True}
                           for half, _ in DOORS},
        },
        "components": {
            "minecraft:persistent": {},
            "minecraft:health": {"value": 20, "max": 20},
            "minecraft:physics": {"has_gravity": False, "has_collision": False},
            "minecraft:pushable": {"is_pushable": False, "is_pushable_by_piston": False},
            "minecraft:collision_box": {"width": 0, "height": 0},
            "minecraft:damage_sensor": {"triggers": [{"deals_damage": "no"}]},
        },
    }})


def make_fridge(ctx):
    source = ctx.assets / "geo/block/refrigerator.geo.json"
    geometry = normalize_geo(source, f"geometry.{NS}.fridge_visual")
    make_fridge_visual(ctx, source, geometry)

    # The whole original rig is visible on the entity. Keep one bounded
    # block geometry for both container cells so the cabinet is never drawn twice.
    bones = [{"name": bone["name"], "pivot": [0, 0, 0]} for bone in geometry["minecraft:geometry"][0]["bones"]]
    cabinet = copy.deepcopy(geometry["minecraft:geometry"][0]["bones"][0]["cubes"][0])
    cabinet["size"][1] = 16
    bones[0]["cubes"] = [cabinet]
    static = {"format_version": geometry["format_version"], "minecraft:geometry": [{
        "description": {"identifier": f"geometry.{NS}.refrigerator_static", "texture_width": 96, "texture_height": 96},
        "bones": bones,
    }]}
    assert_block_bounds(static)
    static_id = emit_geo(ctx, "refrigerator_static", static)
    record(ctx, source, ctx.rp / "models/blocks/refrigerator_static.geo.json", "One block-sized cabinet proxy; the display actor owns all visible surfaces")
    # The doors and cabinet are hidden on both blocks. The collision, selection,
    # particles and separate native inventories still belong to the blocks.
    block_geo = {"identifier": static_id, "bone_visibility": {bone["name"]: False for bone in bones}}
    mats = {"*": {"texture": texture_tile(f"{NS}:block/refrigerator"), "render_method": "alpha_test", "ambient_occlusion": 0}}
    block_definition(ctx, "refrigerator", block_geo, mats, {"half": ["lower", "upper"], "open": [False, True]},
                     native_container={"slot_count": 54, "title": f"container.{NS}.refrigerator.lower"},
                     item_visual=make_fridge_item_visual(ctx))
    lower_path = ctx.bp / "blocks/refrigerator.json"
    definition = read_json(lower_path)
    permutations = definition["minecraft:block"]["permutations"]
    # North is the identity. Use that slot for the legacy upper half's empty
    # loot so breaking an unmigrated two-block fridge cannot give two items.
    del permutations[0]
    permutations.append({"condition": state_condition({"half": "upper"}),
                         "components": {"minecraft:loot": "loot_tables/empty.json"}})
    write_json(lower_path, definition)
    block_definition(ctx, "refrigerator_upper", block_geo, mats, {"half": ["upper"], "open": [False, True]},
                     native_container={"slot_count": 27, "title": f"container.{NS}.refrigerator.upper"},
                     hidden=True, loot_table="loot_tables/empty.json")
    write_json(ctx.bp / "loot_tables/empty.json", {"pools": []})

    for path in (ctx.rp / "models/blocks").glob("refrigerator_*.geo.json"):
        if LEGACY_FRIDGE_MODEL.fullmatch(path.name):
            path.unlink()
    (ctx.bp / "scripts/appliance_pose_data.js").unlink(missing_ok=True)


def make_fridge_only(ctx):
    path = ctx.out / "asset_conversion_manifest.json"
    manifest = read_json(path)
    make_fridge(ctx)
    outputs = {entry["output"] for entry in ctx.provenance}
    manifest["assets"] = [
        entry for entry in manifest["assets"]
        if entry["output"] not in outputs
        and not (entry["output"].startswith("RP/models/blocks/") and LEGACY_FRIDGE_MODEL.fullmatch(entry["output"].rsplit("/", 1)[-1]))
        and entry["output"] != "BP/scripts/appliance_pose_data.js"
    ] + ctx.provenance
    manifest["adaptations"] = [FRIDGE_ADAPTATION, *(
        text for text in manifest["adaptations"] if text != FRIDGE_ADAPTATION and not text.startswith(LEGACY_FRIDGE_ADAPTATIONS)
    )]
    write_json(path, manifest)
