# SPDX-License-Identifier: GPL-3.0-only
"""Assets for a placed block whose model and motion belong to an actor."""

import math

from .animations import sample_channel, unwrap_vectors
from .common import NS, read_json, record, rounded, write_json
from .models import emit_geo


def source_track(track):
    if not isinstance(track, dict) or "vector" in track:
        return unwrap_vectors(track)
    keys = sorted((float(time), value) for time, value in track.items())
    result = {}
    for index, (time, key) in enumerate(keys):
        easing = key.get("easing") if isinstance(key, dict) else None
        if index and easing == "step":
            start = keys[index - 1][0]
            steps = int(key.get("easingArgs", [2])[0])
            for step in range(1, steps):
                edge = str(rounded(start + (time - start) * step / steps))
                # GeckoLib keeps the earlier pose through the exact tie.
                before_pose = sample_channel(track, start + (time - start) * (step - 0.5) / steps, [])
                after_pose = sample_channel(track, start + (time - start) * (step + 0.5) / steps, [])
                result[edge] = {"pre": rounded(before_pose), "post": rounded(before_pose)}
                result[str(rounded(float(edge) + 0.000001))] = {"pre": rounded(before_pose), "post": rounded(after_pose)}
            result[str(time)] = {"pre": rounded(sample_channel(track, math.nextafter(time, start), [])),
                                 "post": unwrap_vectors(key)}
        else:
            if index and easing not in (None, "none", "linear"):
                start = keys[index - 1][0]
                samples = math.ceil((time - start) * 60)
                for step in range(1, samples):
                    sample = start + (time - start) * step / samples
                    result[str(rounded(sample))] = rounded(sample_channel(track, sample, []))
            result[str(time)] = unwrap_vectors(key)
    return result


def pose_clock(phase, age):
    """Start at the synced age, then interpolate locally until the next phase."""
    return {
        "initialize": ["v.phase = -1;", "v.pose_time = 0;"],
        "pre_animation": [
            f"t.phase = {phase};",
            f"v.pose_time = v.phase == t.phase ? v.pose_time + q.delta_time : {age};",
            "v.phase = t.phase;",
        ],
    }


def property_ref(name):
    return f"q.property('{NS}:{name}')"


def int_property(maximum, default=0):
    return {"type": "int", "range": [0, maximum], "default": default, "client_sync": True}


def item_and_hidden_block(ctx, name, mesh, materials):
    identifier = emit_geo(ctx, f"{name}_item", mesh)
    hidden = {"identifier": identifier, "bone_visibility": {
        bone["name"]: False for bone in mesh["minecraft:geometry"][0]["bones"]
    }}
    return hidden, {"geometry": identifier, "material_instances": materials}


def make_display(ctx, name, source, mesh, animation_source, properties, clips, clock, textures,
                 visibility=None, texture_index=None):
    display = f"{name}_visual"
    identifier = f"{NS}:{display}"
    geometry = mesh["minecraft:geometry"][0]["description"]["identifier"]
    path = ctx.rp / f"models/entity/{display}.geo.json"
    write_json(path, mesh)
    record(ctx, source, path, "Original placed rig with Bedrock geometry normalization")

    source_clips = read_json(animation_source)["animations"]
    animations = {}
    aliases = {}
    for clip, (condition, time) in clips.items():
        body = source_clips[clip]
        aliases[clip] = f"animation.{NS}.{name}.{clip}"
        animations[aliases[clip]] = {
            "loop": body.get("loop", "hold_on_last_frame"),
            "animation_length": body["animation_length"],
            "anim_time_update": time,
            "bones": {bone: {channel: source_track(track) for channel, track in tracks.items()}
                      for bone, tracks in body["bones"].items()},
        }
    path = ctx.rp / f"animations/{name}.animation.json"
    write_json(path, {"format_version": "1.8.0", "animations": animations})
    record(ctx, animation_source, path, "Original skeletal channels and Molang expressions, with GeckoLib easing expanded")

    controller = f"controller.animation.{NS}.{name}"
    path = ctx.rp / f"animation_controllers/{name}.animation_controllers.json"
    write_json(path, {"format_version": "1.10.0", "animation_controllers": {
        controller: {"initial_state": "placed", "states": {"placed": {
            "animations": [{clip: condition} for clip, (condition, _) in clips.items()],
        }}},
    }})
    record(ctx, animation_source, path, "Select source clips from synced appliance properties")

    render = f"controller.render.{NS}.{name}"
    render_body = {"geometry": "Geometry.default", "materials": [{"*": "Material.default"}],
                   "textures": ["Texture.default"]}
    if visibility:
        render_body["part_visibility"] = [{bone: condition} for bone, condition in visibility.items()]
    if texture_index:
        render_body["arrays"] = {"textures": {"Array.fire": [f"Texture.{key}" for key in textures]}}
        render_body["textures"] = [f"Array.fire[{texture_index}]"]
    path = ctx.rp / f"render_controllers/{name}.render_controllers.json"
    write_json(path, {"format_version": "1.8.0", "render_controllers": {render: render_body}})
    record(ctx, source, path, "Render the placed mesh and property-selected parts")

    path = ctx.rp / f"entity/{display}.entity.json"
    write_json(path, {"format_version": "1.10.0", "minecraft:client_entity": {"description": {
        "identifier": identifier,
        "materials": {"default": "entity_alphatest"},
        "textures": textures,
        "geometry": {"default": geometry},
        "animations": {**aliases, "placed": controller},
        "scripts": {**clock, "animate": ["placed"]},
        "render_controllers": [render],
    }}})
    record(ctx, source, path, "Bind placed rig to its display actor")
    path = ctx.bp / f"entities/{display}.json"
    write_json(path, {"format_version": "1.26.60", "minecraft:entity": {
        "description": {
            "identifier": identifier,
            "is_spawnable": False,
            "is_summonable": True,
            "properties": {f"{NS}:{key}": value for key, value in properties.items()},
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
    record(ctx, animation_source, path, "Sync the animation state without moving equipment inventory into an actor")
