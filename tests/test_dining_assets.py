#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Compare the rendered plate stages to pinned Java models and exact PNG pixels."""
import json
from pathlib import Path
import unittest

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

    def test_shared_plate_keeps_native_cargo_and_dining_collision(self):
        block = read(ROOT / "runtime/BP/blocks/food_plate_display.json")["minecraft:block"]
        components = block["components"]
        self.assertEqual(components["minecraft:block_entity"]["container"]["slot_count"], 1)
        self.assertIs(components["minecraft:collision_box"], False)
        dining = next(p["components"] for p in block["permutations"] if "minecraft:collision_box" in p["components"])
        self.assertEqual(dining["minecraft:collision_box"], [
            {"origin": [-7, 0, -7], "size": [14, 2, 14]},
            {"origin": [-5, 2, -5], "size": [10, 3, 10]},
        ])
        self.assertEqual(dining["minecraft:selection_box"], {"origin": [-7, 0, -7], "size": [14, 5, 14]})
        stages = {p["components"]["minecraft:geometry"] for p in block["permutations"]
                  if "minecraft:geometry" in p["components"]}
        self.assertEqual(stages, {f"geometry.ordertocook.food_plate_display_{i}" for i in range(1, 41)})

    def test_effect_reuses_the_placed_block_mesh_and_original_texture(self):
        block = read(ROOT / "runtime/BP/blocks/food_plate_display.json")["minecraft:block"]
        actor = read(ROOT / "runtime/RP/entity/dining_plate.entity.json")["minecraft:client_entity"]["description"]
        entity = read(ROOT / "runtime/BP/entities/dining_plate.json")["minecraft:entity"]
        self.assertEqual(actor["geometry"], {"default": block["components"]["minecraft:geometry"]["identifier"]})
        self.assertEqual(entity["components"]["minecraft:timer"]["time"], 0.5)
        self.assertEqual(entity["components"]["minecraft:loot"]["table"], "loot_tables/empty.json")
        self.assertNotIn("minecraft:inventory", entity["components"])
        for name in ("food_plate_placed", "food_plate_variants"):
            with self.subTest(texture=name):
                self.assertEqual((ROOT / f"runtime/RP/textures/ordertocook/block/{name}.png").read_bytes(),
                                 (ASSETS / f"textures/block/{name}.png").read_bytes())


if __name__ == "__main__":
    unittest.main()
