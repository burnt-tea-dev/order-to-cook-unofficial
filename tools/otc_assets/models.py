# SPDX-License-Identifier: GPL-3.0-only
"""Java model and Bedrock geometry conversion helpers."""

import copy
import itertools
import math
from pathlib import Path

from .common import NS, read_json, record, rounded, sid, write_json


GEOMETRY_VERSION = "1.21.0"
FACES = ("north", "east", "south", "west", "up", "down")


def geometry(identifier, bones, width=16, height=16):
    return {"format_version": GEOMETRY_VERSION, "minecraft:geometry": [{
        "description": {"identifier": identifier, "texture_width": width, "texture_height": height,
                        "visible_bounds_width": 4, "visible_bounds_height": 4,
                        "visible_bounds_offset": [0, 1, 0]}, "bones": rounded(bones)}]}


def model_path(ctx, name):
    namespace, name = name.split(":", 1) if ":" in name else (NS, name)
    if namespace != NS:
        raise ValueError(f"Unexpected external model {namespace}:{name}")
    return ctx.assets / "models" / (name + ".json")


def resolve_model(ctx, name, visited=()):
    if name in visited:
        raise ValueError("Cyclic Java model parent: " + name)
    path = model_path(ctx, name)
    child = read_json(path)
    if child.get("parent", "").startswith(NS + ":"):
        result = resolve_model(ctx, child["parent"], (*visited, name))
        result.update({k: v for k, v in child.items() if k != "textures"})
        result["textures"] = {**result.get("textures", {}), **child.get("textures", {})}
        return result
    return child


def resolve_texture(name, textures):
    visited = set()
    while name.startswith("#"):
        if name in visited:
            raise ValueError("Cyclic texture: " + name)
        visited.add(name)
        name = textures[name[1:]]
    return name


def texture_tile(name):
    return NS + "_" + sid(name.split(":", 1)[-1].replace("/", "_"))


def texture_file(ctx, name):
    return ctx.assets / "textures" / (name.split(":", 1)[-1] + ".png")


def auto_uv(face, low, high):
    x0, y0, z0 = low
    x1, y1, z1 = high
    return {"down": [x0, 16-z1, x1, 16-z0], "up": [x0, z0, x1, z1],
            "north": [16-x1, 16-y1, 16-x0, 16-y0], "south": [x0, 16-y1, x1, 16-y0],
            "west": [z0, 16-y1, z1, 16-y0], "east": [16-z1, 16-y1, 16-z0, 16-y0]}[face]


def java_cube(element, textures):
    # Bedrock uses the reflected X axis. This is the coordinate transform used
    # by Blockbench's Bedrock exporter after centering a Java model at 8,0,8.
    raw_from, raw_to = element["from"], element["to"]
    low = [min(a, b) for a, b in zip(raw_from, raw_to)]
    high = [max(a, b) for a, b in zip(raw_from, raw_to)]
    rotation = element.get("rotation", {})
    pivot = rotation.get("origin", [8, 8, 8])
    axis, angle = rotation.get("axis", "y"), rotation.get("angle", 0)
    if rotation.get("rescale") and angle:
        factor = 1 / math.cos(math.radians(angle))
        for index in range(3):
            if index != "xyz".index(axis):
                low[index] = pivot[index] + (low[index]-pivot[index]) * factor
                high[index] = pivot[index] + (high[index]-pivot[index]) * factor
    cube = {"origin": [8-high[0], low[1], low[2]-8],
            "size": [b-a for a, b in zip(low, high)], "uv": {}}
    for direction, face in element.get("faces", {}).items():
        uv = face.get("uv", auto_uv(direction, raw_from, raw_to))
        u0, v0, u1, v1 = uv
        if direction in ("up", "down"):
            u0, v0, u1, v1 = u1, v1, u0, v0
        texture = resolve_texture(face["texture"], textures)
        cube["uv"][direction] = {"uv": [u0, v0], "uv_size": [u1-u0, v1-v0],
                                  "material_instance": texture_tile(texture)}
        if face.get("rotation"):
            cube["uv"][direction]["uv_rotation"] = face["rotation"]
    if angle:
        cube["pivot"] = [8-pivot[0], pivot[1], pivot[2]-8]
        cube["rotation"] = [0, 0, 0]
        cube["rotation"]["xyz".index(axis)] = angle * (-1 if axis != "z" else 1)
    return rounded(cube)


def inset_cube_axis(cube, axis, amount):
    """Symmetric inset with side UV cropping, retaining surviving texel density."""
    size = cube['size'][axis]
    if size <= 2*amount:
        raise ValueError('Overlap inset would remove the cube')
    fraction = amount/size
    # Bedrock face coordinates: X spans north/south U and top/bottom U;
    # Z spans east/west U and top/bottom V. Symmetric cropping is sign-safe.
    uv_axes = ({'north':0,'south':0,'up':0,'down':0},
               {'north':1,'south':1,'east':1,'west':1},
               {'east':0,'west':0,'up':1,'down':1})[axis]
    for name, uv_axis in uv_axes.items():
        if name not in cube['uv']:
            continue
        face = cube['uv'][name]
        if face.get('uv_rotation',0) % 180:
            uv_axis = 1-uv_axis
        face['uv'][uv_axis] += face['uv_size'][uv_axis]*fraction
        face['uv_size'][uv_axis] *= 1-2*fraction
    cube['origin'][axis] += amount
    cube['size'][axis] -= 2*amount


def separate_food_cap_faces(name, cubes):
    """Two pinned food stages have rotated caps coplanar with their center bar."""
    indices = {'ordertocook:block/food_plate_anim/2_1':(3,4,5,6),
               'ordertocook:block/food_plate_anim/2_2':(3,4)}.get(name)
    if indices is None:
        return False
    if len(cubes) != (10 if len(indices) == 4 else 8):
        raise ValueError('Changed food cap source contract')
    for index in indices:
        cube = cubes[index]
        if cube['size'] != [2,2,2] or cube.get('rotation') not in ([0,0,22.5],[0,0,-22.5]):
            raise ValueError('Changed food cap source contract')
        inset_cube_axis(cube,2,.015)
    return True


def convert_java_model(ctx, name, identifier, extra_models=()):
    cubes, materials = [], {}
    sources = []
    food_caps_adapted = False
    for model_name in (name, *extra_models):
        parent_name = model_name
        while parent_name.startswith(NS + ":"):
            source_path = model_path(ctx, parent_name)
            sources.append(source_path)
            parent_name = read_json(source_path).get("parent", "")
        model = resolve_model(ctx, model_name)
        converted = [java_cube(cube, model.get("textures", {})) for cube in model.get("elements", [])]
        food_caps_adapted = separate_food_cap_faces(model_name, converted) or food_caps_adapted
        cubes.extend(converted)
        for tex in model.get("textures", {}).values():
            resolved = resolve_texture(tex, model["textures"])
            if texture_file(ctx, resolved).is_file():
                materials[texture_tile(resolved)] = {"texture": texture_tile(resolved),
                    "render_method": "alpha_test", "ambient_occlusion": False, "face_dimming": True}
    if not materials:
        materials[NS + "_block_order_machine"] = {"texture": NS + "_block_order_machine", "render_method": "alpha_test"}
    materials["*"] = copy.deepcopy(next(iter(materials.values())))
    operation = "Java elements, rescale, reflected coordinates and per-face UV conversion"
    if food_caps_adapted:
        operation += "; food cap Z inset 0.015px with side UV crop"
    ctx.geometry_sources[identifier] = (list(dict.fromkeys(sources)), operation)
    return geometry(identifier, [{"name": "root", "pivot": [0, 0, 0], "cubes": cubes}]), materials


def normalize_signed_cube(cube):
    """Keep the physical face/texel mapping when making signed sizes legal.

    The source uses negative X/Z cubes for the dishwasher/fridge inner walls.
    Taking abs(size) alone moves their opaque rear face over the open front.
    These face/UV reflections follow GeckoLib's VertexSet/GeoQuad ordering,
    which is also used by Blockbench's Bedrock codec.
    """
    for axis in range(3):
        if cube["size"][axis] >= 0:
            continue
        cube["origin"][axis] += cube["size"][axis]
        cube["size"][axis] *= -1
        if not isinstance(cube.get("uv"), dict):
            raise ValueError("Signed source cubes require explicit per-face UVs")
        opposite = (("east", "west"), ("up", "down"), ("north", "south"))[axis]
        faces = cube["uv"]
        cube["uv"] = {}
        for name, face in faces.items():
            target = opposite[1-opposite.index(name)] if name in opposite else name
            flip = 0 if axis == 0 or (axis == 2 and name not in ("up", "down")) else 1
            # For quarter-turned UVs, the reflected texture axis is exchanged.
            if face.get("uv_rotation", 0) % 180:
                flip = 1-flip
            uv = copy.deepcopy(face)
            uv["uv"][flip] += uv["uv_size"][flip]
            uv["uv_size"][flip] *= -1
            cube["uv"][target] = uv
    return cube


def normalize_geo(source: Path, identifier: str):
    g = copy.deepcopy(read_json(source))
    g["format_version"] = GEOMETRY_VERSION
    for entry in g["minecraft:geometry"]:
        entry["description"]["identifier"] = identifier
        for bone in entry["bones"]:
            for cube in bone.get("cubes", []):
                normalize_signed_cube(cube)
    return g


def geometry_bounds(g):
    """Measure transformed corners, including every cube and parent rotation."""
    entry = g["minecraft:geometry"][0]
    bones = {bone["name"]: bone for bone in entry["bones"]}
    points = []
    for bone in bones.values():
        for cube in bone.get("cubes", []):
            for factors in itertools.product((0, 1), repeat=3):
                point = [cube["origin"][axis]+cube["size"][axis]*factors[axis] for axis in range(3)]
                point = geometry_transform3(point, cube.get("rotation", [0, 0, 0]), cube.get("pivot", [0, 0, 0]))
                current = bone
                while True:
                    point = geometry_transform3(point, current.get("rotation", [0, 0, 0]), current["pivot"])
                    if "parent" not in current:
                        break
                    current = bones[current["parent"]]
                points.append(point)
    return ([min(point[axis] for point in points) for axis in range(3)],
            [max(point[axis] for point in points) for axis in range(3)])


def assert_block_bounds(g):
    # Native content-log envelope (-0.875..1.875 blocks) converted to model
    # pixels: X/Z are centred at 8, whereas Y starts at the block bottom.
    # An epsilon must not bless a serialized corner outside this envelope.
    low, high = geometry_bounds(g)
    minimum, maximum = (-22, -14, -22), (22, 30, 22)
    if any(high[i]-low[i] > 30 or low[i] < minimum[i] or high[i] > maximum[i] for i in range(3)):
        raise ValueError(f"Baked block pose exceeds stable bounds: {g['minecraft:geometry'][0]['description']['identifier']} {low} {high}")


def emit_geo(ctx, name, g):
    dest = ctx.rp / "models" / "blocks" / (name + ".geo.json")
    write_json(dest, g)
    identifier = g["minecraft:geometry"][0]["description"]["identifier"]
    if identifier in ctx.geometry_sources:
        sources, operation = ctx.geometry_sources[identifier]
        for source in sources:
            record(ctx, source, dest, operation)
    return identifier


def transform3(v, rotation, pivot=(0, 0, 0)):
    x, y, z = (v[i]-pivot[i] for i in range(3))
    for axis, degrees in enumerate(rotation):
        a = math.radians(degrees)
        c, s = math.cos(a), math.sin(a)
        if axis == 0:
            y, z = y*c-z*s, y*s+z*c
        elif axis == 1:
            x, z = x*c+z*s, -x*s+z*c
        else:
            x, y = x*c-y*s, x*s+y*c
    return [x+pivot[0], y+pivot[1], z+pivot[2]]


def geometry_transform3(v, rotation, pivot=(0, 0, 0)):
    """Rotate JSON-space geometry using the actual Bedrock/GeckoLib axes.

    Both loaders reflect X and negate declared X/Y angles in render space.
    Conjugating that operation back into JSON coordinates negates X/Z angles.
    Java thumbnail transforms instead use the conventional transform3 above.
    """
    return transform3(v, [-rotation[0], rotation[1], -rotation[2]], pivot)
