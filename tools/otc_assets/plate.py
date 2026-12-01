# SPDX-License-Identifier: GPL-3.0-only
"""Placed meal and dining plate assets."""

import copy
import math

from PIL import Image

from .blocks import NATIVE_CONTAINER_VERSION, block_definition, state_condition
from .common import NS, read_json, record, rounded, write_json
from .entity_defs import entity_base, write_entity
from .models import (
    GEOMETRY_VERSION,
    convert_java_model,
    emit_geo,
    geometry,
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


def make_food_plate_display(ctx):
    # Stage zero is drawn by Java's placed-meal renderer. The block fallback
    # retains its terminal geometry; the dining entity plays the actual clip.
    blockstates_source = ctx.assets / "blockstates" / "food_plate_display.json"
    blockstates = read_json(blockstates_source)["variants"]
    variants = []
    for stage in range(41):
        spec = blockstates[f"facing=north,stage={stage}"]
        if isinstance(spec, list):
            spec = spec[0]
        if stage == 0:
            source = ctx.assets / "geo/block/food_plate_placed.geo.json"
            geometry_id = f"geometry.{NS}.food_plate_display_{stage}"
            g = normalize_geo(source, geometry_id)
            tile = texture_tile(f"{NS}:block/food_plate_placed")
            mats = {"*": {"texture": tile, "render_method": "alpha_test", "ambient_occlusion": False, "face_dimming": True}}
            ctx.geometry_sources[geometry_id] = ([source], "Original placed-meal renderer terminal pose for the static block display")
        else:
            g, mats = convert_java_model(ctx, spec["model"], f"geometry.{NS}.food_plate_display_{stage}")
            separate_plate_surface_layers(ctx, g, resolve_model(ctx, spec["model"]))
        identifier = emit_geo(ctx, f"food_plate_display_{stage}", g)
        variants.append({"condition": state_condition({"stage": stage}), "components": {"minecraft:geometry": identifier, "minecraft:material_instances": mats}})
    block_definition(ctx, "food_plate_display", f"geometry.{NS}.food_plate_display_0", mats, {"stage": list(range(41))}, variants,
                     False, {"origin": [-6, 0, -6], "size": [12, 5, 12]}, native_container={"slot_count": 1})
    record(ctx, blockstates_source, ctx.bp / "blocks/food_plate_display.json", "Original stage1..40 mapping with original placed-meal renderer geometry at stage zero")


def make_dining_plate(ctx):
    """Cosmetic meal entity with 41 source-derived stages and one real atlas.

    Entity render controllers bind one texture; block material_instance names
    cannot select different source PNGs there. Remap every face into the atlas
    using its actual source resolution, retaining pixels and UV rotations.
    """
    blockstates_source = ctx.assets / "blockstates/food_plate_display.json"
    variants = read_json(blockstates_source)["variants"]
    meshes, textures = [], {}
    for stage in range(41):
        spec = variants[f"facing=north,stage={stage}"]
        if isinstance(spec, list):
            spec = spec[0]
        identifier = f"geometry.{NS}.dining_plate_{stage}"
        if stage == 0:
            # Java's blockstate is empty here because its Gecko renderer draws
            # the original placed meal during ticks 0..14. A clean plate is not
            # that render: preserve the food, hierarchy, pixels and maked clip.
            source = ctx.assets / "geo/block/food_plate_placed.geo.json"
            g = normalize_geo(source, identifier)
            tile = texture_tile(f"{NS}:block/food_plate_placed")
            textures[tile] = texture_file(ctx, f"{NS}:block/food_plate_placed")
            ctx.geometry_sources[identifier] = ([source], "Original stage-zero placed meal geometry and hierarchy")
            for bone in g["minecraft:geometry"][0]["bones"]:
                for cube in bone.setdefault("cubes", []):
                    for face in cube["uv"].values():
                        # Native geo UVs use 32px; the common atlas conversion
                        # below takes normalized Java 16-unit UV coordinates.
                        face["uv"] = [value / 2 for value in face["uv"]]
                        face["uv_size"] = [value / 2 for value in face["uv_size"]]
                        face["material_instance"] = tile
        else:
            model_name = spec["model"]
            g, _ = convert_java_model(ctx, model_name, identifier)
            model = resolve_model(ctx, model_name)
            separate_plate_surface_layers(ctx, g, model)
            for value in model.get("textures", {}).values():
                name = resolve_texture(value, model["textures"])
                textures[texture_tile(name)] = texture_file(ctx, name)
        meshes.append(g["minecraft:geometry"][0])
    images = {name: Image.open(path).convert("RGBA") for name, path in sorted(textures.items())}
    padding = 2
    raw_width = sum(img.width+2*padding for img in images.values())
    raw_height = max(img.height+2*padding for img in images.values())
    width = 1 << (raw_width-1).bit_length()
    height = 1 << (raw_height-1).bit_length()
    atlas = Image.new("RGBA", (width, height))
    mapping = {}
    x = padding
    for name, img in images.items():
        atlas.paste(img, (x, padding))
        # Extrude boundary texels mechanically to prevent atlas-edge bleeding.
        atlas.paste(img.crop((0, 0, 1, img.height)).resize((padding, img.height)), (x-padding, padding))
        atlas.paste(img.crop((img.width-1, 0, img.width, img.height)).resize((padding, img.height)), (x+img.width, padding))
        atlas.paste(img.crop((0, 0, img.width, 1)).resize((img.width, padding)), (x, 0))
        atlas.paste(img.crop((0, img.height-1, img.width, img.height)).resize((img.width, padding)), (x, padding+img.height))
        mapping[name] = (x, padding, img.width/16, img.height/16)
        x += img.width+2*padding
    atlas_path = ctx.rp / f"textures/{NS}/entity/dining_plate_atlas.png"
    atlas_path.parent.mkdir(parents=True, exist_ok=True)
    atlas.save(atlas_path)
    for name, path in textures.items():
        record(ctx, path, atlas_path, f"Exact source pixels placed in a single entity atlas; x,y,UV scales={mapping[name]}")
    for mesh in meshes:
        mesh["description"]["texture_width"] = width
        mesh["description"]["texture_height"] = height
        mesh["description"]["visible_bounds_width"] = 2
        mesh["description"]["visible_bounds_height"] = 1
        mesh["description"]["visible_bounds_offset"] = [0, 0.25, 0]
        for bone in mesh["bones"]:
            for cube in bone.get("cubes", []):
                for face in cube["uv"].values():
                    x, y, sx, sy = mapping[face.pop("material_instance")]
                    face["uv"] = [x+face["uv"][0]*sx, y+face["uv"][1]*sy]
                    face["uv_size"] = [face["uv_size"][0]*sx, face["uv_size"][1]*sy]
    geometry_path = ctx.rp / "models/entity/dining_plate.geo.json"
    write_json(geometry_path, {"format_version": GEOMETRY_VERSION, "minecraft:geometry": rounded(meshes)})
    record(ctx, blockstates_source, geometry_path, "Original stage1..40 mapping; stage0 uses the original FoodPlatePlacedRenderer meal")
    for path in sorted({source for mesh in meshes for source in ctx.geometry_sources[mesh['description']['identifier']][0]}):
        record(ctx, path, geometry_path, "Source food stages with explicit cap clearance and plate tops cut behind opaque stain texels, remapped to the exact-pixel entity atlas")
    components = entity_base("ordertocook_dining_plate")
    components.update({
        "minecraft:collision_box": {"width": 0.01, "height": 0.01},
        "minecraft:loot": {"table": "loot_tables/empty.json"},
    })
    write_entity(ctx, "dining_plate", components, {
        f"{NS}:stage": {"type": "int", "range": [0, 40], "default": 0, "client_sync": True},
        f"{NS}:placement_age": {"type": "float", "range": [0.0, 0.5], "default": 0.0, "client_sync": True},
    }, {})
    write_json(ctx.rp / "entity/dining_plate.entity.json", {"format_version": "1.10.0", "minecraft:client_entity": {"description": {
        "identifier": f"{NS}:dining_plate", "materials": {"default": "entity_alphatest"},
        "textures": {"default": f"textures/{NS}/entity/dining_plate_atlas"},
        "geometry": {"stage0": f"geometry.{NS}.dining_plate_0"},
        "animations": {"placed": f"animation.{NS}.food_plate_placed.maked"},
        "scripts": {"animate": [{"placed": f"q.property('{NS}:stage') == 0"}]},
        "render_controllers": [{f"controller.render.{NS}.dining_plate": f"q.property('{NS}:stage') == 0"}],
    }}})
    write_json(ctx.rp / "render_controllers/dining_plate.render_controllers.json", {"format_version": "1.10.0", "render_controllers": {
        f"controller.render.{NS}.dining_plate": {
            "geometry": "Geometry.stage0", "materials": [{"*": "Material.default"}], "textures": ["Texture.default"],
        },
    }})

    # FoodPlateBlock.SHAPE: the rim and raised food are separate colliders.
    # The existing visual actor is needed only for the stage-zero maked clip.
    empty = f"geometry.{NS}.dining_plate_empty"
    # A zero-cube model has no finite mesh bounds in the client block loader.
    # Keep a legal in-unit mesh and hide its bone through the native component.
    write_json(ctx.rp / "models/blocks/dining_plate_empty.geo.json",
               geometry(empty, [{"name": "root", "pivot": [0, 0, 0],
                                  "cubes": [{"origin": [-.5, 0, -.5], "size": [1, 1, 1], "uv": [0, 0]}]}]))
    meal_tick = {"minecraft:tick": {"interval_range": [1, 1], "looping": True}, f"{NS}:meal_tick": {}}
    variants = [{"condition": f"q.block_state('{NS}:stage') == 0", "components": meal_tick}]
    variants.extend({"condition": f"q.block_state('{NS}:stage') == {stage}",
                     "components": {"minecraft:geometry": f"geometry.{NS}.dining_plate_{stage}",
                                    **(meal_tick if stage % 4 != 0 else {})}}
                    for stage in range(1, 41))
    block_definition(ctx, 'dining_plate_block', empty,
                     {"*": {"texture": f"{NS}_dining_plate", "render_method": "alpha_test"}},
                     states={"stage": list(range(41))}, variants=variants,
                     collision=[{"origin": [-7, 0, -7], "size": [14, 2, 14]},
                                {"origin": [-5, 2, -5], "size": [10, 3, 10]}],
                     selection={"origin": [-7, 0, -7], "size": [14, 5, 14]},
                     hidden=True, loot_table="loot_tables/empty.json")
    path = ctx.bp / "blocks/dining_plate_block.json"
    definition = read_json(path)
    definition['format_version'] = NATIVE_CONTAINER_VERSION
    component = definition['minecraft:block']['components']
    component['minecraft:geometry'] = {'identifier': empty, 'bone_visibility': {'root': False}}
    component['minecraft:destructible_by_mining'] = {'seconds_to_destroy': 0.1}
    component['minecraft:destruction_particles']['particle_count'] = 0
    write_json(path, definition)
