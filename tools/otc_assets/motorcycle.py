# SPDX-License-Identifier: GPL-3.0-only
"""Motorcycle entity, model, wheel animation and lamp overlay."""

import math
import re

from PIL import Image

from .common import NS, record, write_json
from .entity_defs import entity_base, write_entity
from .models import geometry


def make_motorcycle_geo(ctx):
    """Convert this pinned motorcycle's neutral model, not a general Java codec.

    See docs/MOTORCYCLE_SOURCE_MAPPING.md for the registered renderer frame,
    physical-corner UV contract and independent regeneration regression.
    """
    source = ctx.source / "forge-1.20.1/src/client/java/cn/breezeth/ordertocook/client/render/model/MotorcycleModel.java"
    text = source.read_text(encoding="utf-8")
    # Consume the complete bounded layer body, not a search for familiar calls.
    # Unrecognized builder state (including whitespace-spelled mirror calls),
    # extra statements and pose suffixes must never be silently discarded.
    root_marker = "PartDefinition partdefinition = meshdefinition.getRoot();"
    return_marker = "return LayerDefinition.create"
    if text.count(root_marker) != 1 or text.count(return_marker) != 1:
        raise ValueError("Unsupported motorcycle layer grammar")
    body, return_text = text.split(root_marker, 1)[1].split(return_marker, 1)
    if not re.match(r'\s*\(\s*meshdefinition\s*,\s*128\s*,\s*128\s*\)\s*;', return_text):
        raise ValueError("Unsupported motorcycle layer return grammar")
    number = r'[+-]?(?:\d+(?:\.\d*)?|\.\d+)[Ff]?'
    statement_pattern = re.compile(
        r'(?:PartDefinition\s+(\w+)\s*=\s*)?(\w+)\s*\.\s*addOrReplaceChild\s*'
        r'\(\s*"(\w+)"\s*,\s*CubeListBuilder\s*\.\s*create\s*\(\s*\)'
        r'(.*),\s*PartPose\s*\.\s*(offset(?:AndRotation)?)\s*\(([^()]*)\)\s*\)', re.S)
    cube_pattern = re.compile(
        r'\s*\.\s*texOffs\s*\(\s*(\d+)\s*,\s*(\d+)\s*\)\s*\.\s*addBox\s*\(\s*'
        + ''.join('(' + number + r')\s*,\s*' for _ in range(6))
        + r'new\s+CubeDeformation\s*\(\s*(' + number + r')\s*\)\s*\)')
    bones, pivots = [], {"partdefinition": [0,0,0]}
    statements = body.strip().split(';')
    if statements[-1].strip():
        raise ValueError("Unsupported motorcycle statement grammar: missing terminator")
    for statement in statements[:-1]:
        match = statement_pattern.fullmatch(statement.strip())
        if match is None:
            raise ValueError("Unsupported motorcycle statement or pose grammar")
        alias, parent, name, cubes_text, pose_type, pose_text = match.groups()
        if (alias and alias != name) or name in pivots or parent not in pivots:
            raise ValueError("Unsupported motorcycle hierarchy grammar")
        pose_tokens = [x.strip() for x in pose_text.split(',')]
        if len(pose_tokens) != (6 if pose_type == "offsetAndRotation" else 3) or not all(
                re.fullmatch(number, token) for token in pose_tokens):
            raise ValueError("Unsupported motorcycle pose grammar")
        pose = [float(x.rstrip("Ff")) for x in pose_tokens]
        parent_offset = pivots[parent]
        origin = [parent_offset[i]+pose[i] for i in range(3)]
        pivots[name] = origin
        pivot = [-origin[0], 24-origin[1], origin[2]]
        bone = {"name": name, "pivot": pivot, "cubes": []}
        if parent != "partdefinition":
            bone["parent"] = parent
        if pose_type == "offsetAndRotation":
            # Only single-axis X/Y rotations occur in the pinned source. Do not
            # silently extend this repair to unverified Euler orders or Z poses.
            if pose[5] or sum(angle != 0 for angle in pose[3:]) > 1:
                raise ValueError("Motorcycle supports reviewed single-axis X/Y poses only; Z requires review")
            bone["rotation"] = [math.degrees(pose[3]), -math.degrees(pose[4]), 0.0]
        position = 0
        while cubes_text[position:].strip():
            cm = cube_pattern.match(cubes_text, position)
            if cm is None:
                raise ValueError("Unsupported motorcycle builder grammar (including mirror calls)")
            position = cm.end()
            uv = [int(cm.group(1)), int(cm.group(2))]
            vals = [float(v.rstrip("Ff")) for v in cm.groups()[2:8]]
            x,y,z,sx,sy,sz = vals
            # The retained authored X reflection needs U inversion and an
            # east/west face exchange: Bedrock box mirror supplies both.
            cube = {"origin": [-(origin[0]+x+sx), 24-(origin[1]+y+sy), origin[2]+z], "size": [sx,sy,sz], "uv": uv, "mirror": True}
            inflate = float(cm.group(9).rstrip("Ff"))
            if inflate:
                cube["inflate"] = inflate
            bone["cubes"].append(cube)
        bones.append(bone)
    if len(bones) != 16 or sum(len(b["cubes"]) for b in bones) != 41:
        raise ValueError(f"Upstream motorcycle model changed: {len(bones)} bones / {sum(len(b['cubes']) for b in bones)} cubes; inspect converter")
    connector = next(b for b in bones if b['name'] == 'chest')['cubes'][4]
    if (connector['origin'] != [-2,18,21.75] or connector['size'] != [4,1,2]
            or connector.get('inflate') != .015 or connector['uv'] != [77,7]):
        raise ValueError('Changed motorcycle chest connector source contract')
    # Its source inflation overlaps both flanking pads on their bottom plane.
    # A translation preserves box-UV dimensions and all four source palettes.
    connector['origin'][1] += .015
    dest = ctx.rp / "models/entity/motorcycle.geo.json"
    write_json(dest, geometry(f"geometry.{NS}.motorcycle", bones, 128, 128))
    record(ctx, source, dest, "CubeListBuilder hierarchy, PartPose and box-UV conversion; chest connector Y+0.015px separates inflated bottom faces")


def make_motorcycle_entity(ctx):
    motorcycle = entity_base("ordertocook_motorcycle", True, True)
    # Java positionRider uses +Z behind its -Z forward vector. Bedrock's
    # native actor faces +Z; the unchanged -Z-front mesh is turned by the
    # client renderer, so its seat must be behind the actor at -Z too.
    motorcycle.update({"minecraft:collision_box": {"width": 1.2, "height": 1.2}, "minecraft:movement": {"value": .35},
        "minecraft:movement.basic": {}, "minecraft:input_ground_controlled": {}, "minecraft:jump.static": {},
        "minecraft:variable_max_auto_step": {"base_value":1, "controlled_value":1, "jump_prevented_value":.5625},
        "minecraft:rideable": {"seat_count": 1, "controlling_seat": 0, "crouching_skip_interact": True,
            "family_types": ["player"], "interact_text": "action.interact.ride.horse", "pull_in_entities": False,
            "seats": [{"position": [0,.6,-.45]}]},
        "minecraft:inventory": {"inventory_size": 54, "container_type": "inventory", "private": True, "can_be_siphoned_from": False}})
    write_entity(ctx, "motorcycle", motorcycle, {
        f"{NS}:color": {"type":"int","range":[0,3],"default":0,"client_sync":True},
        f"{NS}:light": {"type":"bool","default":True,"client_sync":True}})


def make_motorcycle_drive_animation(ctx):
    write_json(ctx.rp / "animations/runtime.animation.json", {"format_version":"1.8.0","animations":{
        f"animation.{NS}.motorcycle.drive": {"loop":True,"bones":{
            "front_t":{"rotation":["q.modified_distance_moved * 114.6",0,0]},
            "rear_t":{"rotation":["q.modified_distance_moved * 114.6",0,0]}}}}})


def make_motorcycle_client_entity(ctx):
    write_json(ctx.rp / "entity/motorcycle.entity.json", {"format_version":"1.10.0","minecraft:client_entity":{"description":{
        "identifier":f"{NS}:motorcycle","materials":{"default":"entity_alphatest","light":"entity_emissive_alpha"},
        "textures":{"white":f"textures/{NS}/entity/motorcycle","red":f"textures/{NS}/entity/electric_motorcycle_red",
            "blue":f"textures/{NS}/entity/electric_motorcycle_blue","yellow":f"textures/{NS}/entity/electric_motorcycle_yellow",
            "light":f"textures/{NS}/entity/electric_motorcycle_light_emissive"},"geometry":{"default":f"geometry.{NS}.motorcycle"},
        "animations":{"drive":f"animation.{NS}.motorcycle.drive"},"scripts":{"animate":["drive"]},
        "render_controllers":[f"controller.render.{NS}.motorcycle",{f"controller.render.{NS}.motorcycle_light":f"q.property('{NS}:light')"}],
        "spawn_egg":{"base_color":"efe3d2","overlay_color":"bd4c37"}}}})


def make_motorcycle_emissive_texture(ctx):
    # Bedrock emissive materials use alpha to encode emissiveness. The Java
    # light layer is fully opaque at nine lamp texels; preserve its RGB/mask
    # and lower only those alpha values for the native emissive overlay.
    light_source = ctx.assets / "textures/entity/electric_motorcycle_light.png"
    light = Image.open(light_source).convert("RGBA")
    light.putalpha(light.getchannel("A").point(lambda a: 64 if a else 0))
    light_dest = ctx.rp / "textures" / NS / "entity/electric_motorcycle_light_emissive.tga"
    light.save(light_dest)
    record(ctx, light_source, light_dest, "Original lamp RGB and transparency mask; nonzero alpha encoded as 64 for Bedrock emissiveness")
