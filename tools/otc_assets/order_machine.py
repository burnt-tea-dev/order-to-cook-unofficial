# SPDX-License-Identifier: GPL-3.0-only
"""Order machine geometry, printing frames and block definition."""

import re

from .animations import bake_pose
from .blocks import block_definition, state_condition
from .common import NS, read_json, record, write_json
from .models import assert_block_bounds, emit_geo, normalize_geo, texture_tile


def make_order_machine(ctx):
    # Fixed Java blockstates are empty; the Geo renderer owns the entire
    # printer. Sample its real 1s neworder rise/squash/wobble, then hold the
    # terminal paper pose until all pending machine orders are taken.
    printer_source = ctx.assets / "geo/block/order_machine.geo.json"
    printer_animation = ctx.assets / "animations/order_machine.animation.json"
    printer = normalize_geo(printer_source, f"geometry.{NS}.order_machine_source")
    printer_clip = read_json(printer_animation)["animations"]["neworder"]
    printer_tile = texture_tile(f"{NS}:block/order_machine_geo")
    mats = {"*": {"texture": printer_tile, "render_method": "alpha_test", "ambient_occlusion": False}}
    variants = []
    for old in (ctx.rp / "models/blocks").glob("order_machine_*.geo.json"):
        if re.fullmatch(r"order_machine_(idle|waiting)_[12]\.geo\.json", old.name):
            old.unlink()
    for mode in ("idle", "printing", "waiting"):
        for frame in (range(16) if mode == "printing" else (0,)):
            name = f"order_machine_{mode}_{frame}"
            clip = {} if mode == "idle" else printer_clip
            seconds = frame/15 if mode == "printing" else 1
            g = bake_pose(printer, clip, seconds, f"geometry.{NS}.{name}")
            if mode == "idle":
                next(bone for bone in g["minecraft:geometry"][0]["bones"] if bone["name"] == "group")["cubes"] = []
            assert_block_bounds(g)
            identifier = emit_geo(ctx, name, g)
            for source in (printer_source, printer_animation):
                record(ctx, source, ctx.rp / "models/blocks" / f"{name}.geo.json", "Complete original Geo printer; original neworder 1s rise/squash/wobble sampled into 16 poses; idle paper hidden and waiting endpoint held")
            condition = {"mode": mode, "frame": frame} if mode == "printing" else {"mode": mode}
            variants.append({"condition": state_condition(condition), "components": {"minecraft:geometry": identifier}})
    block_definition(ctx, "order_machine", f"geometry.{NS}.order_machine_idle_0", mats,
                     {"mode": ["idle", "printing", "waiting"], "frame": list(range(16))}, variants,
                     {"origin": [-7, 0, -7], "size": [14, 14, 14]})
    machine_path = ctx.bp / 'blocks/order_machine.json'
    machine = read_json(machine_path)
    machine['minecraft:block']['components'].update({
        'minecraft:tick': {'interval_range': [1, 1], 'looping': True}, f'{NS}:machine_timing': {}})
    write_json(machine_path, machine)
