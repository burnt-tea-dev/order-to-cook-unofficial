#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Compare the rendered plate stages to pinned Java models and exact PNG pixels."""
import json
from pathlib import Path
import unittest

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "upstream/reference/common/src/main/resources/assets/ordertocook"


def read(path):
    return json.loads(path.read_text())


class DiningAssetTests(unittest.TestCase):
    def test_client_synced_elapsed_properties_use_native_float_literals(self):
        # BDS rejects an integer JSON default (0) for a float property and
        # consequently fails to load the actor's properties. Python's JSON
        # decoder preserves the distinction between 0 and the required 0.0.
        for actor, name, maximum in (("customer", "action_elapsed", 6.0),
                                     ("dining_plate", "placement_age", 0.5)):
            with self.subTest(actor=actor, property=name):
                entity = read(ROOT / f"runtime/BP/entities/{actor}.json")["minecraft:entity"]
                prop = entity["description"]["properties"][f"ordertocook:{name}"]
                self.assertEqual(prop["type"], "float")
                self.assertIs(prop["client_sync"], True)
                self.assertIs(type(prop["default"]), float)
                self.assertEqual(prop["default"], 0.0)
                self.assertEqual(prop["range"], [0.0, maximum])
                for bound in prop["range"]:
                    self.assertIs(type(bound), float)

    def test_native_plate_keeps_java_collision_and_all_stable_models(self):
        block = read(ROOT / "runtime/BP/blocks/dining_plate_block.json")["minecraft:block"]
        components = block["components"]
        # FoodPlateBlock.SHAPE: box(1,0,1,15,2,15) + box(3,2,3,13,5,13).
        self.assertEqual(components["minecraft:collision_box"], [
            {"origin": [-7, 0, -7], "size": [14, 2, 14]},
            {"origin": [-5, 2, -5], "size": [10, 3, 10]},
        ])
        self.assertEqual(components["minecraft:selection_box"],
                         {"origin": [-7, 0, -7], "size": [14, 5, 14]})
        # Stage zero has a legal finite placeholder mesh hidden by the native
        # component. A string-only reference would expose that placeholder.
        self.assertEqual(components["minecraft:geometry"], {
            "identifier": "geometry.ordertocook.dining_plate_empty",
            "bone_visibility": {"root": False},
        })
        stages = {p["components"]["minecraft:geometry"] for p in block["permutations"]
                  if "minecraft:geometry" in p["components"]}
        self.assertEqual(stages, {f"geometry.ordertocook.dining_plate_{i}" for i in range(1, 41)})

    def test_actor_draws_only_stage_zero_and_block_models_still_resolve(self):
        actor = read(ROOT / "runtime/RP/entity/dining_plate.entity.json")["minecraft:client_entity"]["description"]
        self.assertEqual(actor["geometry"], {"stage0": "geometry.ordertocook.dining_plate_0"})
        controller_id = "controller.render.ordertocook.dining_plate"
        self.assertEqual(actor["render_controllers"], [{controller_id: "q.property('ordertocook:stage') == 0"}])
        controllers = read(ROOT / "runtime/RP/render_controllers/dining_plate.render_controllers.json")["render_controllers"]
        self.assertEqual(controllers[controller_id]["geometry"], "Geometry.stage0")
        meshes = read(ROOT / "runtime/RP/models/entity/dining_plate.geo.json")["minecraft:geometry"]
        identifiers = {mesh["description"]["identifier"] for mesh in meshes}
        self.assertEqual(identifiers, {f"geometry.ordertocook.dining_plate_{i}" for i in range(41)})

    def test_stage_zero_and_food_atlas_pixels_are_exact_upstream_pixels(self):
        atlas = Image.open(ROOT / "runtime/RP/textures/ordertocook/entity/dining_plate_atlas.png").convert("RGBA")
        for name, x in (("food_plate_placed", 2), ("food_plate_variants", 38)):
            with self.subTest(texture=name):
                original = Image.open(ASSETS / f"textures/block/{name}.png").convert("RGBA")
                restored = atlas.crop((x, 2, x + original.width, 2 + original.height))
                self.assertEqual(restored.tobytes(), original.tobytes())
        # Both bundled customer skins remain the original pixel art as well.
        for name in ("otc_zombie_custom", "otc_zombie_custom2"):
            self.assertEqual((ROOT / f"runtime/RP/textures/ordertocook/entity/{name}.png").read_bytes(),
                             (ASSETS / f"textures/entity/{name}.png").read_bytes())


if __name__ == "__main__":
    unittest.main()
