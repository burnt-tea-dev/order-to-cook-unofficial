# SPDX-License-Identifier: GPL-3.0-only
"""Item definitions, display bindings, thumbnails and attachables."""

import math
import shutil

from PIL import Image

from .blocks import BLOCK_VERSION
from .common import NS, ROOT, read_json, record, write_json
from .creative import creative_menu
from .languages import block_display_key, item_display_key
from .models import (
    auto_uv,
    geometry,
    inset_cube_axis,
    java_cube,
    model_path,
    resolve_model,
    resolve_texture,
    texture_file,
    texture_tile,
    transform3,
)


def render_item_icon(ctx, model_name, dest):
    """Orthographic, textured model thumbnail; no substitute artwork."""
    model = resolve_model(ctx, model_name)
    quads = []
    textures = {}
    for element in model.get("elements", []):
        low, high = element["from"], element["to"]
        x0, y0, z0 = low
        x1, y1, z1 = high
        positions = {
            "north": [[x1,y1,z0],[x0,y1,z0],[x0,y0,z0],[x1,y0,z0]],
            "south": [[x0,y1,z1],[x1,y1,z1],[x1,y0,z1],[x0,y0,z1]],
            "east": [[x1,y1,z1],[x1,y1,z0],[x1,y0,z0],[x1,y0,z1]],
            "west": [[x0,y1,z0],[x0,y1,z1],[x0,y0,z1],[x0,y0,z0]],
            "up": [[x0,y1,z0],[x1,y1,z0],[x1,y1,z1],[x0,y1,z1]],
            "down": [[x0,y0,z1],[x1,y0,z1],[x1,y0,z0],[x0,y0,z0]],
        }
        for direction, face in element.get("faces", {}).items():
            tex_name = resolve_texture(face["texture"], model.get("textures", {}))
            path = texture_file(ctx, tex_name)
            if not path.is_file():
                continue
            textures.setdefault(tex_name, Image.open(path).convert("RGBA"))
            vertices = positions[direction]
            rotation = element.get("rotation", {})
            if rotation.get("angle"):
                angles = [0, 0, 0]
                angles["xyz".index(rotation["axis"])] = rotation["angle"]
                if rotation.get("rescale"):
                    p = rotation["origin"]
                    factor = 1/math.cos(math.radians(rotation["angle"]))
                    vertices = [[p[i]+(v[i]-p[i])*(1 if i == "xyz".index(rotation["axis"]) else factor) for i in range(3)] for v in vertices]
                vertices = [transform3(v, angles, rotation["origin"]) for v in vertices]
            # Camera yaw then pitch keeps the upper surface facing the viewer.
            # Applying pitch before yaw would rotate its normal away and render
            # the underside of shallow plates as their inventory thumbnail.
            vertices = [transform3(transform3(v, [0, 135, 0], [8, 8, 8]), [25, 0, 0], [8, 8, 8]) for v in vertices]
            uv = face.get("uv", auto_uv(direction, low, high))
            texcoords = [[uv[0],uv[1]],[uv[2],uv[1]],[uv[2],uv[3]],[uv[0],uv[3]]]
            shift = face.get("rotation", 0)//90
            texcoords = texcoords[-shift:]+texcoords[:-shift] if shift else texcoords
            quads.append((vertices, texcoords, tex_name, direction))
    if not quads:
        raise ValueError("No renderable model for " + model_name)
    points = [v for quad in quads for v in quad[0]]
    minx, maxx = min(v[0] for v in points), max(v[0] for v in points)
    miny, maxy = min(v[1] for v in points), max(v[1] for v in points)
    size, padding = 128, 10
    scale = (size-2*padding)/max(maxx-minx, maxy-miny, 1)
    midx, midy = (minx+maxx)/2, (miny+maxy)/2
    canvas = Image.new("RGBA", (size, size))
    pixels = canvas.load()
    depth = [[float("-inf")]*size for _ in range(size)]
    for vertices, coords, texture, direction in quads:
        projected = [[(v[0]-midx)*scale+size/2, size/2-(v[1]-midy)*scale, v[2]] for v in vertices]
        tex = textures[texture]
        texpx = tex.load()
        shade = {"up": 1, "down": .68, "north": .9, "south": .9, "east": .79, "west": .79}[direction]
        for ia, ib, ic in ((0,1,2),(0,2,3)):
            a,b,c = [projected[i] for i in (ia,ib,ic)]
            denom = (b[1]-c[1])*(a[0]-c[0])+(c[0]-b[0])*(a[1]-c[1])
            if abs(denom)<1e-8:
                continue
            for y in range(max(0, math.floor(min(a[1],b[1],c[1]))), min(size, math.ceil(max(a[1],b[1],c[1])))):
                for x in range(max(0, math.floor(min(a[0],b[0],c[0]))), min(size, math.ceil(max(a[0],b[0],c[0])))):
                    aa=((b[1]-c[1])*(x+.5-c[0])+(c[0]-b[0])*(y+.5-c[1]))/denom
                    bb=((c[1]-a[1])*(x+.5-c[0])+(a[0]-c[0])*(y+.5-c[1]))/denom
                    cc=1-aa-bb
                    if min(aa,bb,cc)<-1e-6:
                        continue
                    zz=aa*a[2]+bb*b[2]+cc*c[2]
                    if zz<depth[y][x]-1e-6:
                        continue
                    uv=[aa*coords[ia][i]+bb*coords[ib][i]+cc*coords[ic][i] for i in range(2)]
                    tx=min(tex.width-1,max(0,int(uv[0]*tex.width/16)))
                    ty=min(tex.height-1,max(0,int(uv[1]*tex.height/16)))
                    color=texpx[tx,ty]
                    if color[3]<15:
                        continue
                    depth[y][x]=zz
                    pixels[x,y]=tuple(round(v*shade) for v in color[:3])+(color[3],)
    dest.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(dest)
    record(ctx, model_path(ctx, model_name), dest, "Orthographic thumbnail rendered from original model and texture pixels")


def make_guide_icons(ctx):
    """Forms need a rendered item view, not the model's unfolded UV atlas."""
    for name in ('countertop', 'refrigerator', 'stove'):
        render_item_icon(ctx, f'{NS}:block/{name}', ctx.rp / 'textures/guide' / (name+'.png'))


def make_display_names(ctx):
    """Regenerate native item and obtainable block-item display bindings."""
    for path in sorted((ctx.bp / "items").glob("*.json")):
        definition = read_json(path)
        name = definition["minecraft:item"]["description"]["identifier"].split(":", 1)[1]
        definition["minecraft:item"]["components"]["minecraft:display_name"]["value"] = item_display_key(name)
        write_json(path, definition)
    for path in sorted((ctx.bp / "blocks").glob("*.json")):
        definition = read_json(path)
        block = definition["minecraft:block"]
        if block["description"].get("menu_category", {}).get("category", "none") == "none":
            continue
        name = block["description"]["identifier"].split(":", 1)[1]
        block["components"]["minecraft:display_name"] = block_display_key(name)
        write_json(path, definition)


def make_items(ctx):
    flat = {f"chef_coin_{n}": f"item/chef_coin_{n}" for n in (1,5,20,100,10000)}
    flat.update({"order": "item/order", "otc_upgrade_box": "item/otc_upgrade_box", "guide": "item/guide_book", "controller": "item/order"})
    # The existing port-authored pixel book is an editable input too. Rebuilding
    # upstream models must not silently revert it to the printer ticket icon.
    guide_dest = ctx.rp / "textures" / NS / "item/guide_book.png"
    guide_dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / "assets/guidebook/guide_book.png", guide_dest)
    models = {"clean_plate": "block/clean_plate", "dirty_plate": "block/dirty_plate_item", "food_plate": "block/food_plate", "takeout_bag": "block/takeout_bag",
              "motorcycle": "block/motorcycle", "helmet": "item/helmet"}
    icon_map = {}
    for name, tex in flat.items():
        icon_map[f"{NS}_{name}"] = {"textures": f"textures/{NS}/{tex}"}
    for name, model in models.items():
        dest = ctx.rp / "textures" / "items" / (name + ".png")
        render_item_icon(ctx, f"{NS}:{model}", dest)
        icon_map[f"{NS}_{name}"] = {"textures": f"textures/items/{name}"}
    for name in (*flat, *models):
        components = {"minecraft:display_name": {"value": item_display_key(name)},
            "minecraft:icon": {"textures": {"default": f"{NS}_{name}"}},
            "minecraft:max_stack_size": 1 if name in ("guide","controller","order","food_plate","takeout_bag","motorcycle","helmet") else 64}
        if name == "dirty_plate":
            # WashingTableBlock.use also accepts a plate held in the offhand.
            components["minecraft:allow_off_hand"] = True
        if name in ("guide", "controller", "order", "food_plate", "takeout_bag", "motorcycle", "otc_upgrade_box"):
            components[f"{NS}:use"] = {}
            components["minecraft:interact_button"] = True
            components["minecraft:use_modifiers"] = {"use_duration": .1, "movement_modifier": 1}
        if name == "takeout_bag":
            components[f"{NS}:consume_bag"] = {}
            components["minecraft:block_placer"] = {"block": f"{NS}:takeout_bag", "replace_block_item": True}
            # Java's expired branch shrinks the bag without applying food stats.
            components["minecraft:food"] = {"nutrition": 0, "saturation_modifier": 0, "can_always_eat": True}
            components["minecraft:use_animation"] = "eat"
            components["minecraft:use_modifiers"] = {"use_duration": 1.6, "movement_modifier": .35}
        if name == "helmet":
            components["minecraft:wearable"] = {"slot": "slot.armor.head", "protection": 2}
        write_json(ctx.bp / "items" / (name + ".json"), {"format_version": BLOCK_VERSION, "minecraft:item": {
            "description": {"identifier": f"{NS}:{name}", "menu_category": creative_menu(name)}, "components": components}})
    # Native ItemStack dynamic properties require a non-stackable item. Keep
    # the block's native item rendering while carrying its saved device data.
    for name in ("board", "order_machine"):
        write_json(ctx.bp / "items" / (name + ".json"), {"format_version": BLOCK_VERSION, "minecraft:item": {
            "description": {"identifier": f"{NS}:{name}", "menu_category": creative_menu(name)},
            "components": {"minecraft:display_name": {"value": item_display_key(name)}, "minecraft:max_stack_size": 1,
                "minecraft:block_placer": {"block": f"{NS}:{name}", "replace_block_item": True}}}})
    write_json(ctx.rp / "textures/item_texture.json", {"resource_pack_name": "Order To Cook Unofficial", "texture_name": "atlas.items", "texture_data": icon_map})


def make_helmet_attachable(ctx):
    """Original shell and visor on the armor head bone, without player.json."""
    model = resolve_model(ctx, f"{NS}:item/helmet")
    geometries, textures = {}, {}
    controllers = {}
    for part, texture in (("shell", f"{NS}:item/delivery_helmet"), ("visor", f"{NS}:item/delivery_helmet_glass")):
        cubes = []
        for element in model["elements"]:
            cube = java_cube(element, model["textures"])
            cube["uv"] = {direction: {k:v for k,v in face.items() if k != "material_instance"}
                          for direction,face in cube["uv"].items() if face["material_instance"] == texture_tile(texture)}
            if not cube["uv"]:
                continue
            cube["origin"][1] += 24
            if "pivot" in cube:
                cube["pivot"][1] += 24
            cubes.append(cube)
        if part == "visor":
            # Side panels overlap 1/16px into the front pane at both corners.
            # Trim the front pane to their inner edges, without changing the
            # outer silhouette, source pixels, or the side-panel dimensions.
            if (len(cubes) != 3 or cubes[0]['origin'] != [-5.2,29.1,-6.3]
                    or cubes[0]['size'] != [10.4,3.4,.0625]):
                raise ValueError('Changed helmet visor source contract')
            inset_cube_axis(cubes[0],0,.0625)
        identifier = f"geometry.{NS}.helmet_{part}"
        dest = ctx.rp / "models/entity" / f"helmet_{part}.geo.json"
        write_json(dest, geometry(identifier, [{"name":"head","pivot":[0,24,0],"cubes":cubes}]))
        operation = "Head armor attachment; source shell/visor materials retained"
        if part == "visor":
            operation += "; front visor joins side panels without overlap, UV cropped"
        record(ctx, model_path(ctx, f"{NS}:item/helmet"), dest, operation)
        geometries[part] = identifier
        textures[part] = "textures/" + NS + "/" + texture.split(":",1)[1]
        controllers[f"controller.render.{NS}.helmet_{part}"] = {"geometry": f"Geometry.{part}",
            "materials":[{"*":f"Material.{part}"}],"textures":[f"Texture.{part}"]}
    write_json(ctx.rp / "attachables/helmet.attachable.json", {"format_version":"1.10.0","minecraft:attachable":{"description":{
        "identifier":f"{NS}:helmet", "materials":{"shell":"armor","visor":"entity_alphablend"},
        "textures":textures,"geometry":geometries,"scripts":{"parent_setup":"variable.helmet_layer_visible = 0.0;"},
        "render_controllers":list(controllers)}}})
    write_json(ctx.rp / "render_controllers/helmet.render_controllers.json", {"format_version":"1.10.0","render_controllers":controllers})
