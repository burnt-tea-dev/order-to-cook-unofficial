#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Exercise the actual offline converter against its pinned source and outputs."""
import copy
import importlib.util
import hashlib
import json
import math
import itertools
import re
import sys
from pathlib import Path
import unittest
from tempfile import TemporaryDirectory
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.otc_assets import (
    animations, blocks, creative, fridge, furniture, models, player_poses, textures,
)
from tools.otc_assets.common import ASSET_REL, ConversionContext, read_json, write_json

SOURCE = ROOT / "upstream/reference"
ASSETS = SOURCE / ASSET_REL



class ApplianceGeometryTests(unittest.TestCase):
    def test_creative_catalog_groups_real_entries_and_hides_internal_display(self):
        with TemporaryDirectory() as temp:
            ctx = ConversionContext(SOURCE, Path(temp))
            output = ctx.bp
            # Use the real definitions, including the two
            # block-item replacements; do not invent a second item inventory.
            for folder in ("blocks", "items"):
                for source in (ROOT / "runtime/BP" / folder).glob("*.json"):
                    target = output / folder / source.name
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(source.read_bytes())
            creative.make_creative_catalog(ctx)
            catalog = read_json(output / "item_catalog/crafting_item_catalog.json")
            self.assertEqual(catalog, read_json(ROOT / "runtime/BP/item_catalog/crafting_item_catalog.json"))
            visible = {}
            for folder, kind in (("blocks", "minecraft:block"), ("items", "minecraft:item")):
                for path in (output / folder).glob("*.json"):
                    desc = read_json(path)[kind]["description"]
                    menu = desc.get("menu_category", {})
                    if menu.get("category", "none") != "none":
                        visible[desc["identifier"]] = menu
            entries = {}
            for page in catalog["minecraft:crafting_items_catalog"]["categories"]:
                for group in page["groups"]:
                    menu = {"category": page["category_name"]}
                    if "group_identifier" in group:
                        menu["group"] = group["group_identifier"]["name"]
                    for item in group["items"]:
                        self.assertNotIn(item, entries, "a visible item must have only one group")
                        entries[item] = menu
            self.assertEqual(entries, visible)
            for item in ("stove", "chair", "helmet"):
                self.assertEqual(entries[f"ordertocook:{item}"], {
                    "category": "items", "group": "ordertocook:itemGroup.order_group"})
            for item in ("guide", "controller"):
                self.assertEqual(entries[f"ordertocook:{item}"], {"category": "items"})
            self.assertIn("ordertocook:food_plate", entries)
            self.assertNotIn("ordertocook:food_plate_display", entries)
            for language in ("en_US", "zh_CN", "zh_TW"):
                translations = dict(line.split("=", 1) for line in (ROOT / f"runtime/RP/texts/{language}.lang").read_text().splitlines()
                                    if "=" in line and not line.startswith("#"))
                for entry in entries.values():
                    if "group" in entry:
                        self.assertTrue(translations[entry["group"]])

    def test_feedback_factory_emits_scalar_defaults_and_matches_shipped_particles(self):
        defaults = ("variable.count = variable.count ?? 1; "
                    "variable.spread_x = variable.spread_x ?? 0; "
                    "variable.spread_y = variable.spread_y ?? 0; "
                    "variable.spread_z = variable.spread_z ?? 0; "
                    "variable.speed = variable.speed ?? 0;")
        with TemporaryDirectory() as temp:
            ctx = ConversionContext(SOURCE, Path(temp))
            output = ctx.rp
            textures.make_feedback_particles(ctx)
            for path in sorted((output / 'particles').glob('*.json')):
                with self.subTest(particle=path.name):
                    generated = read_json(path)
                    self.assertEqual(generated, read_json(ROOT / 'runtime/RP/particles' / path.name))
                    components = generated['particle_effect']['components']
                    if path.stem == 'explosion':
                        continue  # This fixed emitter has no caller-provided spread or defaults.
                    # The client rejects a struct member on the left of ??.
                    # Assert the actual factory output, not extracted Python source.
                    self.assertEqual(components['minecraft:emitter_initialization']['creation_expression'], defaults)
                    for axis, expression in zip('xyz', components['minecraft:emitter_shape_point']['offset']):
                        self.assertTrue(expression.startswith(f'variable.spread_{axis} * '), expression)

    def test_native_block_factory_converts_legacy_material_occlusion_in_base_and_permutations(self):
        materials = {"*": {"texture": "test", "render_method": "alpha_test", "ambient_occlusion": False}}
        variants = [{"condition": "1", "components": {"minecraft:material_instances": copy.deepcopy(materials)}}]
        with TemporaryDirectory() as temp:
            ctx = ConversionContext(SOURCE, Path(temp))
            blocks.block_definition(ctx, "native_material_probe", "geometry.test", materials, variants=variants,
                                       native_container={"slot_count": 1})
            doc = read_json(ctx.bp / "blocks/native_material_probe.json")
        self.assertEqual(doc["format_version"], "1.26.60")
        block = doc["minecraft:block"]
        self.assertEqual(block["components"]["minecraft:block_entity"]["container"]["slot_count"], 1)
        values = [block["components"]["minecraft:material_instances"]["*"]["ambient_occlusion"],
                  block["permutations"][-1]["components"]["minecraft:material_instances"]["*"]["ambient_occlusion"]]
        self.assertEqual(values, [0, 0])
        self.assertTrue(all(type(value) is int for value in values))
        self.assertIs(materials["*"]["ambient_occlusion"], False)

    def test_player_poses_keep_source_keys_and_use_rigid_standard_bones(self):
        families = (
            ('player_wash', 'handwashing_player', player_poses.make_player_handwashing_animation,
             {'player_wash': 'handwash'}),
            ('player', 'chair_clap_player', player_poses.make_player_chair_clap_animation,
             {'player_sit': 'chair_idle', 'player_sit&clap': 'chair_clap'}),
            ('drive', 'motorcycle_rider', player_poses.make_player_drive_animation,
             {name: name for name in ('drive_idle', 'drive_back', 'drive_didi',
                                      'drive_didi_repeat', 'drive_didi_light')}),
        )
        standard_bones = {'body', 'head', 'rightArm', 'leftArm', 'rightLeg', 'leftLeg'}
        with TemporaryDirectory() as temp:
            ctx = ConversionContext(SOURCE, Path(temp))
            for source, destination, generate, names in families:
                generate(ctx)
                relative = Path('animations') / f'{destination}.animation.json'
                output = read_json(ctx.rp / relative)
                self.assertEqual(output, read_json(ROOT / 'runtime/RP' / relative))
                clips = output['animations']
                for animation, clip in clips.items():
                    for bone, channels in clip.get('bones', {}).items():
                        self.assertIn(bone, standard_bones, animation)
                        self.assertNotIn('scale', channels, animation)
                        for channel in channels.values():
                            self.assertTrue(all(key['lerp_mode'] == 'catmullrom' for key in channel.values()),
                                            animation)
                originals = read_json(ASSETS / 'animations' / f'{source}.animation.json')['animations']
                for source_name, target_name in names.items():
                    original = originals[source_name]
                    target_id = f'animation.ordertocook.player.{target_name}'
                    parts = [clip for key, clip in clips.items() if key == target_id or key.startswith(target_id + '.')]
                    self.assertTrue(parts, target_id)
                    source_times = {0.0}
                    for channel in original['bones'].values():
                        for track in channel.values():
                            if isinstance(track, dict) and 'vector' not in track:
                                source_times.update(map(float, track))
                    target_times = {float(time) for part in parts for channels in part['bones'].values()
                                    for track in channels.values() for time in track}
                    self.assertTrue(source_times <= target_times, (target_name, source_times - target_times))
                    self.assertLessEqual(len(target_times) - len(source_times), 2, target_name)
                    self.assertEqual(clips[target_id]['animation_length'], original['animation_length'])
                    if target_name in ('handwash', 'chair_clap'):
                        first_person = clips[target_id + '_first_person']
                        self.assertEqual(set(first_person['bones']), {'leftArm', 'rightArm'})
                        for side in ('left', 'right'):
                            source_arms = [original['bones'][side + '_' + segment] for segment in ('arm', 'hand')]
                            arm_times = {0.0}
                            for arm in source_arms:
                                for track in arm.values():
                                    if isinstance(track, dict) and 'vector' not in track:
                                        arm_times.update(map(float, track))
                            self.assertEqual(set(map(float, first_person['bones'][side + 'Arm']['rotation'])),
                                             arm_times, target_name)

    def test_native_block_geometry_checks_extent_and_position(self):
        for axis in range(3):
            origin = [0, 0, 0]
            origin[axis] = -7 if axis == 1 else -15
            size = [1, 1, 1]
            size[axis] = 30
            cube = {"origin": origin, "size": size, "uv": [0, 0]}
            model = models.geometry("geometry.limit", [{"name": "root", "pivot": [0, 0, 0], "cubes": [cube]}])
            with self.subTest(axis=axis):
                models.assert_block_bounds(model)
                model["minecraft:geometry"][0]["bones"][0]["cubes"][0]["size"][axis] += 0.000001
                with self.assertRaises(ValueError):
                    models.assert_block_bounds(model)
        for axis, value in ((0, -23), (0, 22.1), (1, -15), (1, 30.1), (2, -23), (2, 22.1)):
            origin = [0, 0, 0]; origin[axis] = value
            model = models.geometry("geometry.invalid", [{"name": "root", "pivot": [0,0,0], "cubes": [{"origin": origin, "size": [0.5]*3, "uv": {}}]}])
            with self.subTest(axis=axis, value=value), self.assertRaises(ValueError):
                models.assert_block_bounds(model)

    def test_geometry_rotation_matches_the_blockbench_loader_coordinate_conversion(self):
        # Official loader reflects X positions/pivots and negates X/Y angles.
        vertex = [3, 9, -5]; pivot = [1, 2, -3]; declared = [23, -47, 15]
        rendered = models.transform3([-vertex[0],*vertex[1:]],
                                       [-declared[0],-declared[1],declared[2]],
                                       [-pivot[0],*pivot[1:]])
        expected = [-rendered[0],*rendered[1:]]
        for actual,reference in zip(models.geometry_transform3(vertex,declared,pivot),expected):
            self.assertAlmostEqual(actual,reference)
        # A positive-X appliance hinge opens forwards (-Z), not into the body.
        self.assertEqual([round(v,6) for v in models.geometry_transform3([0,1,0],[90,0,0])], [0,0,-1])

    def test_fridge_visual_generated_assets_use_original_bones_and_interpolated_keys(self):
        with TemporaryDirectory() as temp:
            ctx = ConversionContext(SOURCE, Path(temp))
            fridge.make_fridge(ctx)
            for path in ctx.out.rglob("*.json"):
                self.assertEqual(read_json(path), read_json(ROOT / "runtime" / path.relative_to(ctx.out)))
            lower = read_json(ctx.bp / "blocks/refrigerator.json")["minecraft:block"]
            upper = read_json(ctx.bp / "blocks/refrigerator_upper.json")["minecraft:block"]
            geometry = lower["components"]["minecraft:geometry"]
            self.assertEqual(geometry, upper["components"]["minecraft:geometry"])
            self.assertFalse(geometry["bone_visibility"]["bone2"])
            self.assertFalse(geometry["bone_visibility"]["bone3"])
            for block in (lower, upper):
                self.assertLessEqual(len(block["permutations"]), 4)
                states = block["description"]["states"]
                self.assertEqual(states["ordertocook:closing"], [False, True])
                self.assertEqual(states["ordertocook:frame"], list(range(11)))
                self.assertEqual(states["ordertocook:root_frame"], list(range(4)))
                for permutation in block["permutations"]:
                    for state in ("closing", "frame", "root_frame"):
                        self.assertNotIn(f"ordertocook:{state}", permutation["condition"])
            self.assertEqual(sorted(p.name for p in (ROOT / "runtime/RP/models/blocks").glob("refrigerator_*.geo.json")),
                             ["refrigerator_item.geo.json", "refrigerator_static.geo.json"])
            entity = read_json(ctx.bp / "entities/fridge_visual.json")["minecraft:entity"]["description"]
            client = read_json(ctx.rp / "entity/fridge_visual.entity.json")["minecraft:client_entity"]["description"]
            for half in ("upper", "lower"):
                self.assertTrue(entity["properties"][f"ordertocook:{half}_open"]["client_sync"])
            self.assertEqual(client["identifier"], entity["identifier"])
            geometry_path = ASSETS / "geo/block/refrigerator.geo.json"
            visual_model = read_json(ctx.rp / "models/entity/fridge_visual.geo.json")
            self.assertEqual(visual_model, models.normalize_geo(geometry_path, client["geometry"]["default"]))
            controller = read_json(ctx.rp / "animation_controllers/fridge.animation_controllers.json")
            controller = controller["animation_controllers"][client["animations"]["doors"]]
            animations_file = read_json(ctx.rp / "animations/refrigerator.animation.json")["animations"]
            self.assertEqual({client["animations"][alias] for entry in controller["states"]["doors"]["animations"]
                              for alias in entry}, set(animations_file))

            source = read_json(ASSETS / "animations/refrigerator.animation.json")["animations"]
            for name, bone in (("up_open", "bone2"), ("up_close", "bone2"), ("down_open", "bone3"), ("down_close", "bone3")):
                converted = animations_file[client["animations"][name]]["bones"][bone]["rotation"]
                track = source[name]["bones"][bone]["rotation"]
                self.assertGreater(len(converted), len(track))
                for time in (0.0, 0.2, 0.5, 0.6, 1.0):
                    self.assertAlmostEqual(converted[str(time)][1], animations.sample_channel(track, time, [])[1], places=5)
            cabinet = animations_file[client["animations"]["cabinet_close"]]["bones"]["bone"]
            self.assertEqual(cabinet["scale"]["0.5"], [1, 1, 0.95])
            self.assertEqual(cabinet["position"]["0.5"], [0, 0, 0.25])

    def test_fridge_item_all_display_transforms_use_java_scales(self):
        item = read_json(ROOT / "runtime/RP/models/blocks/refrigerator_item.geo.json")["minecraft:geometry"][0]
        source = read_json(ASSETS / "models/block/refrigerator.json")["display"]
        display = item["item_display_transforms"]
        for view in ("firstperson_righthand", "firstperson_lefthand"):
            self.assertEqual(display[view]["scale"], [0.4, 0.4, 0.4])
        self.assertEqual(display, {view: transform for view, transform in source.items() if view != "on_shelf"})

    def test_signed_cavity_normalization_preserves_every_physical_texel_corner_in_four_facings(self):
        # Independent GeckoLib VertexSet quad order, including the reflected X.
        # Compare spatial UV corners, not converter-produced JSON to itself.
        indices = {"west": (3,2,0,1), "east": (4,5,7,6),
                   "north": (2,4,6,0), "south": (5,3,1,7),
                   "up": (3,5,4,2), "down": (0,6,7,1)}
        def corners(cube, facing):
            x0 = -(cube["origin"][0]+cube["size"][0]); x1 = x0+cube["size"][0]
            y0,z0 = cube["origin"][1:]; y1 = y0+cube["size"][1]; z1 = z0+cube["size"][2]
            vertices = ((x0,y0,z0),(x0,y0,z1),(x0,y1,z0),(x0,y1,z1),
                        (x1,y1,z0),(x1,y1,z1),(x1,y0,z0),(x1,y0,z1))
            result = []
            for face, uv in cube["uv"].items():
                u,v = uv["uv"]; du,dv = uv["uv_size"]
                coords = ((u+du,v),(u,v),(u,v+dv),(u+du,v+dv))
                for index, texel in zip(indices[face], coords):
                    point = vertices[index]
                    for _ in range(facing): point = (point[2],point[1],-point[0])
                    result.append((*point,*texel))
            return sorted(result)
        affected = 0
        for name in ("refrigerator", "dishwasher"):
            raw = read_json(ASSETS / f"geo/block/{name}.geo.json")
            for bone in raw["minecraft:geometry"][0]["bones"]:
                for cube in bone.get("cubes", []):
                    if min(cube["size"]) >= 0: continue
                    affected += 1
                    fixed = models.normalize_signed_cube(copy.deepcopy(cube))
                    for facing in range(4):
                        with self.subTest(machine=name, bone=bone["name"], facing=facing):
                            self.assertEqual(corners(cube,facing),corners(fixed,facing))
        self.assertEqual(affected,4)


class EquipmentVisualAssetTests(unittest.TestCase):
    def test_four_original_rigs_replace_frame_files(self):
        runtime = ROOT / "runtime"
        clips = {
            "dishwasher": ("dishwasher", {"clear_out", "dirty_in", "empty_out", "empty_in", "washing"}),
            "order_machine": ("order_machine", {"neworder"}),
            "takeout_bag": ("takeout_bag_placed", {"maked"}),
            "stove": ("stove", {"fire"}),
        }
        model_paths = {
            file.relative_to(runtime / "RP/models").as_posix()
            for file in (runtime / "RP/models").rglob("*.geo.json")
            if file.name.startswith(tuple(clips))
        }
        self.assertEqual(model_paths, {
            f"{folder}/{name}_{kind}.geo.json" for name in clips
            for folder, kind in (("blocks", "item"), ("entity", "visual"))
        })
        for name, (source_name, source_clips) in clips.items():
            source = read_json(ASSETS / f"animations/{source_name}.animation.json")["animations"]
            target = read_json(runtime / f"RP/animations/{name}.animation.json")["animations"]
            entity = read_json(runtime / f"BP/entities/{name}_visual.json")["minecraft:entity"]
            block = read_json(runtime / f"BP/blocks/{name}.json")["minecraft:block"]
            self.assertEqual(set(target), {f"animation.ordertocook.{name}.{key}" for key in source_clips})
            self.assertTrue(all(props["client_sync"] for props in entity["description"]["properties"].values()))
            self.assertTrue(all(value is False for value in block["components"]["minecraft:geometry"]["bone_visibility"].values()))
            for key in source_clips:
                clip = target[f"animation.ordertocook.{name}.{key}"]
                self.assertEqual(clip["animation_length"], source[key]["animation_length"])
                self.assertEqual(set(clip["bones"]), set(source[key]["bones"]))

    def test_stove_converts_the_elastic_span_and_holds_each_side_of_the_step(self):
        clips = read_json(ROOT / "runtime/RP/animations/stove.animation.json")["animations"]
        track = clips["animation.ordertocook.stove.fire"]["bones"]["group2"]["scale"]
        self.assertGreater(len([time for time in track if 0.75 < float(time) < 0.875]), 1)
        self.assertEqual(track["0.875"], [1, 1.05, 1.1])
        self.assertEqual(track["0.9375"]["post"], [1, 1.05, 1.1])
        self.assertEqual(track["0.937501"]["post"], [1, 1.025, 1.05])
        self.assertEqual(track["1.0"]["post"], [1, 1, 1])


class WashingTableWaterTests(unittest.TestCase):
    """Source renderer vertices are the oracle, not the converter's UV output."""
    source = ROOT / 'upstream/reference'
    renderer = source / furniture.WASHING_WATER_RENDERER

    @classmethod
    def setUpClass(cls):
        cls.temp = TemporaryDirectory()
        cls.output = Path(cls.temp.name)
        ctx = ConversionContext(cls.source, cls.output)
        furniture.make_storage_furniture(ctx)
        cls.provenance = ctx.provenance
        cls.block = read_json(cls.output/'BP/blocks/washingtable.json')['minecraft:block']

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_pinned_renderer_bytes_and_all_outputs_have_provenance(self):
        data = self.renderer.read_bytes()
        self.assertEqual(hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest(),
                         'a47acf4717344c0196066cccbf199c8c21347585')
        self.assertEqual(hashlib.sha256(data).hexdigest(),
                         'f6f7b7b7781e30acded9d3e2cf17ad6d8ab01d234dd1e2b2d517fd4ea9130d1d')
        subset = read_json(self.source / 'UPSTREAM.json')['subset']
        self.assertTrue(any(Path(entry) in furniture.WASHING_WATER_RENDERER.parents for entry in subset))
        rows = [row for row in self.provenance if row['source'] == str(furniture.WASHING_WATER_RENDERER)]
        self.assertEqual({row['output'] for row in rows}, {'BP/blocks/washingtable.json'} |
                         {f'RP/models/blocks/washingtable_{count}.geo.json' for count in range(11)})
        shipped = read_json(ROOT/'runtime/asset_conversion_manifest.json')['assets']
        for row in rows:
            self.assertEqual(row['sha256'], hashlib.sha256(data).hexdigest())
            self.assertIn(row, shipped)

    def test_factory_matches_shipped_states_and_keeps_original_body_and_plate_cubes(self):
        relative_paths = ['BP/blocks/washingtable.json', 'RP/models/blocks/washingtable_item.geo.json']
        for count in range(11):
            path = f'RP/models/blocks/washingtable_{count}.geo.json'
            relative_paths.append(path)
            generated = read_json(self.output/path)['minecraft:geometry'][0]
            cubes = generated['bones'][0]['cubes']
            self.assertEqual(len(cubes), 11+count)
            self.assertEqual(cubes[-1]['size'], [10, 0, 9])
            self.assertEqual(set(cubes[-1]['uv']), {'up', 'down'})
            models.assert_block_bounds({'minecraft:geometry': [generated]})
        for path in relative_paths:
            with self.subTest(path=path):
                self.assertEqual(read_json(self.output/path), read_json(ROOT/'runtime'/path))

    def test_independent_renderer_corner_uv_contract_for_both_sides_and_four_facings(self):
        # Source emitVertex calls in order, with UVs normalized to 0..1.
        java = [(3, 15.08, 3, 0, 0), (13, 15.08, 3, 1, 0),
                (13, 15.08, 12, 1, 1), (3, 15.08, 12, 0, 1)]
        text = self.renderer.read_text()
        source_rotations = {name.lower(): int(angle) for name, angle in
                            re.findall(r'case (NORTH|EAST|SOUTH|WEST) -> (\d+)f;', text)}
        def turn(point, degrees):
            # Quarter turns around block center. Compare dispatch and physical
            # source corners; this is not a claim about engine render behavior.
            x, y, z, u, v = point
            for _ in range((degrees % 360)//90):
                x, z = z, -x
            return (round(x, 6), round(y, 6), round(z, 6), u, v)
        for count in range(11):
            entry = read_json(self.output/f'RP/models/blocks/washingtable_{count}.geo.json')['minecraft:geometry'][0]
            cube = entry['bones'][0]['cubes'][-1]
            # Decode Bedrock's reflected X and face vertex order independently
            # (GeoQuad/VertexSet). This catches mirrors hidden by flat water.png.
            ox, y, z0 = cube['origin']; dx, _, dz = cube['size']
            x0, x1, z1 = -ox-dx, -ox, z0+dz
            positions = {'up': [(x0,y,z1),(x1,y,z1),(x1,y,z0),(x0,y,z0)],
                         'down': [(x0,y,z0),(x1,y,z0),(x1,y,z1),(x0,y,z1)]}
            for direction, source_rotation in source_rotations.items():
                states = {'ordertocook:plates': count, 'minecraft:cardinal_direction': direction}
                components = copy.deepcopy(self.block['components'])
                for row in self.block['permutations']:
                    if eval(row['condition'], {'__builtins__': {}}, {'q': SimpleNamespace(block_state=states.__getitem__)}):
                        components.update(row['components'])
                self.assertEqual(components['minecraft:geometry'], f'geometry.ordertocook.washingtable_{count}')
                rotation = components['minecraft:transformation']['rotation'][1]
                self.assertEqual(rotation % 360, source_rotation)
                expected = sorted(turn((x-8,y,z-8,u,v), source_rotation) for x,y,z,u,v in java)
                for side, vertices in positions.items():
                    face = cube['uv'][side]
                    u,v = face['uv']; du,dv = face['uv_size']
                    texture_corners = [(u+du,v),(u,v),(u,v+dv),(u+du,v+dv)]
                    actual = sorted(turn((*point, tx/16, ty/16), rotation)
                                    for point,(tx,ty) in zip(vertices, texture_corners))
                    with self.subTest(count=count, direction=direction, side=side):
                        self.assertEqual(actual, expected)
                        self.assertTrue(all(-8 <= p[0] <= 8 and -8 <= p[2] <= 8 for p in actual))
                        self.assertEqual(face['material_instance'], 'ordertocook_block_water')

    def test_all_world_materials_blend_original_alpha_but_item_stays_dry(self):
        for components in [self.block['components'], *[p['components'] for p in self.block['permutations']]]:
            materials = components.get('minecraft:material_instances')
            if materials is None:
                continue
            self.assertEqual({m['render_method'] for m in materials.values()}, {'blend'})
            self.assertFalse(materials['ordertocook_block_water']['face_dimming'])
        item = self.block['components']['minecraft:item_visual']
        self.assertEqual(item['geometry'], 'geometry.ordertocook.washingtable_item')
        self.assertEqual({m['render_method'] for m in item['material_instances'].values()}, {'alpha_test'})
        mesh = read_json(self.output/'RP/models/blocks/washingtable_item.geo.json')['minecraft:geometry'][0]
        self.assertEqual(len(mesh['bones'][0]['cubes']), 10)
        self.assertEqual({f['material_instance'] for c in mesh['bones'][0]['cubes'] for f in c['uv'].values()},
                         {'ordertocook_block_washingtable'})
        self.assertEqual(read_json(ASSETS/'models/item/washingtable.json'),
                         {'parent': 'ordertocook:block/washingtable_idle'})
        from PIL import Image
        for name, size, alpha in [('water', (32,32), {133}), ('washingtable', (64,64), {0,255})]:
            source = ASSETS/f'textures/block/{name}.png'
            self.assertEqual(source.read_bytes(), (ROOT/f'runtime/RP/textures/ordertocook/block/{name}.png').read_bytes())
            with Image.open(source) as image:
                self.assertEqual(image.size, size)
                self.assertEqual(set(image.getchannel('A').tobytes()), alpha)

    def test_source_parser_uses_renderer_dimensions_and_refuses_changed_uv_or_material(self):
        original = self.renderer.read_text()
        with TemporaryDirectory() as temp:
            source = Path(temp)
            target = source/furniture.WASHING_WATER_RENDERER
            target.parent.mkdir(parents=True)
            for old, new, valid in [('15.08f / 16f', '14.75f / 16f', True),
                                    ('X0, Y, Z0, 0f, 0f', 'X0, Y, Z0, 1f, 0f', False),
                                    ('entityTranslucent', 'entityCutout', False)]:
                target.write_text(original.replace(old,new))
                g, mats = models.load_blockbench_model(ConversionContext(self.source, self.output),
                                                      'ordertocook:block/washingtable_idle', 'geometry.test')
                ctx = ConversionContext(source, self.output)
                if valid:
                    furniture.add_washingtable_water(ctx, g, mats)
                    self.assertEqual(g['minecraft:geometry'][0]['bones'][0]['cubes'][-1]['origin'][1], 14.75)
                else:
                    with self.assertRaisesRegex(ValueError, 'quad/material contract'):
                        furniture.add_washingtable_water(ctx, g, mats)


if __name__ == "__main__":
    unittest.main()
