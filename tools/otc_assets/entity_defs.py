# SPDX-License-Identifier: GPL-3.0-only
"""Common Bedrock entity definitions."""

from .blocks import BLOCK_VERSION
from .common import NS, write_json


def entity_description(name, properties=None):
    d = {"identifier": f"{NS}:{name}", "is_spawnable": name in ("customer", "motorcycle"), "is_summonable": True, "is_experimental": False}
    if properties:
        d["properties"] = properties
    return d


def entity_base(family, gravity=False, collision=False):
    return {"minecraft:type_family": {"family": [family, NS]}, "minecraft:persistent": {},
        "minecraft:health": {"value": 20, "max": 20}, "minecraft:physics": {"has_gravity": gravity, "has_collision": collision},
        "minecraft:damage_sensor": {"triggers": [{"deals_damage": "no"}]},
        "minecraft:pushable": {"is_pushable": False, "is_pushable_by_piston": False}}


def write_entity(ctx, name, components, properties=None, events=None, groups=None):
    write_json(ctx.bp / "entities" / (name + ".json"), {"format_version": BLOCK_VERSION, "minecraft:entity": {
        "description": entity_description(name, properties), "components": components,
        "component_groups": {f"{NS}:despawn": {"minecraft:instant_despawn": {}}, **(groups or {})},
        "events": {f"{NS}:despawn": {"add": {"component_groups": [f"{NS}:despawn"]}}, **(events or {})}}})
