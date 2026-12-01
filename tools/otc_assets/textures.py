# SPDX-License-Identifier: GPL-3.0-only
"""Shared texture, sound and feedback particle resources."""

import copy

from .common import NS, copy_asset, read_json, record, write_json
from .models import texture_tile
from .motorcycle import make_motorcycle_emissive_texture
from .stove import STOVE_PROGRESS_TILE, STOVE_PROGRESS_TEXTURE


def make_feedback_particles(ctx):
    """One-shot OTC cues using vanilla particle-atlas sprites, never new art.

    The vanilla endrod/happy/mob_portal/smoke definitions use manual emitters;
    spawnParticle does not supply their native emitter data. Explicit instant
    emitters make Java packet counts, Gaussian spread and velocity observable.
    Sprite UVs: Mojang/bedrock-samples resource_pack/particles (see audio audit).
    """
    gaussian = "(math.sqrt(-2 * math.ln(math.max(0.000001, math.random(0, 1)))) * math.cos(360 * math.random(0, 1)))"
    smoke_uv = {"texture_width":128,"texture_height":128,"uv":[0,0],"uv_size":[1,1],
                "flipbook":{"base_UV":[56,0],"size_UV":[8,8],"step_UV":[-8,0],"frames_per_second":8,"max_frame":8,"stretch_to_lifetime":True}}
    specs = {
        "sparkle": {"uv": {**copy.deepcopy(smoke_uv), "flipbook": {**smoke_uv["flipbook"], "base_UV":[56,88]}},
                    "size":"0.1 + variable.particle_random_1 * 0.1", "life":"math.random(3, 3.6)", "color":[1,1,1,"1 - 0.6 * math.max(0, 2 * variable.particle_age / variable.particle_lifetime - 1)"], "gravity":-0.2},
        "cloud": {"uv":smoke_uv,"size":"0.15 + variable.particle_random_1 * 0.15","life":"math.random(0.6, 1.4)","color":[1,1,1,"1 - variable.particle_age / variable.particle_lifetime"],"gravity":0.1},
        "smoke": {"uv":smoke_uv,"size":0.1,"life":"math.random(0.4, 1.4)","color":["variable.particle_random_1 * 0.5"]*3+[1],"gravity":0.1},
        "large_smoke": {"uv":smoke_uv,"size":0.25,"life":"math.random(0.4, 1.4)","color":["variable.particle_random_1 * 0.5"]*3+[1],"gravity":0.1},
        "poof": {"uv":smoke_uv,"size":"0.1 + variable.particle_random_1 * 0.2","life":"math.random(0.3, 0.7)","color":[1,1,1,"1 - variable.particle_age / variable.particle_lifetime"],"gravity":0},
        "happy": {"uv":{"texture_width":128,"texture_height":128,"uv":[16,40],"uv_size":[8,8]},"size":0.14,"life":"math.random(1, 1.5)","color":[1,1,1,1],"gravity":0},
        "portal": {"uv":{"texture_width":128,"texture_height":128,"uv":["math.floor(variable.particle_random_3 * 8) * 8",0],"uv_size":[8,8]},
                   "size":"(0.05 + 0.02 * variable.particle_random_2) * (1 - math.pow(1 - variable.particle_age / variable.particle_lifetime, 2))", "life":"math.random(2, 2.45)",
                   "color":["variable.particle_random_1 * 0.6 + 0.4","(variable.particle_random_1 * 0.6 + 0.4) * 0.3","(variable.particle_random_1 * 0.6 + 0.4) * 0.9",1],"gravity":0},
        "bubble_pop": {"uv":{"texture_width":128,"texture_height":128,"uv":[0,16],"uv_size":[8,8]},"size":"0.06 * (1 - variable.particle_age / variable.particle_lifetime)","life":0.2,"color":[1,1,1,1],"gravity":0},
        "splash": {"uv":{"texture_width":128,"texture_height":128,"uv":["24 + math.floor(variable.particle_random_1 * 4) * 8",8],"uv_size":[8,8]},"size":0.1,"life":"math.random(0.2, 0.5)","color":[1,1,1,1],"gravity":-4},
    }
    # The client only accepts direct variables on the left of ??. Keep this
    # scalar contract in sync with audiovisual.playEffects' MolangVariableMap.
    defaults = "variable.count = variable.count ?? 1; variable.spread_x = variable.spread_x ?? 0; variable.spread_y = variable.spread_y ?? 0; variable.spread_z = variable.spread_z ?? 0; variable.speed = variable.speed ?? 0;"
    for name, spec in specs.items():
        components = {
            "minecraft:emitter_initialization":{"creation_expression":defaults},
            "minecraft:emitter_lifetime_once":{"active_time":0.05},
            "minecraft:emitter_rate_instant":{"num_particles":"variable.count"},
            "minecraft:emitter_shape_point":{"offset":[f"variable.spread_{axis} * {gaussian}" for axis in "xyz"]},
            "minecraft:particle_initial_speed":[f"variable.speed * {gaussian}" for _ in range(3)],
            "minecraft:particle_lifetime_expression":{"max_lifetime":spec["life"]},
            "minecraft:particle_motion_dynamic":{"linear_acceleration":[0,spec["gravity"],0],"linear_drag_coefficient":0.49},
            "minecraft:particle_appearance_billboard":{"size":[spec["size"],spec["size"]],"facing_camera_mode":"lookat_xyz","uv":copy.deepcopy(spec["uv"])},
            "minecraft:particle_appearance_tinting":{"color":spec["color"]},
        }
        if name == "splash":
            components["minecraft:particle_initial_speed"] = ["math.random(-0.4, 0.4)", "math.random(0.5, 1)", "math.random(-0.4, 0.4)"]
        if name not in ("sparkle", "portal"):
            components["minecraft:particle_appearance_lighting"] = {}
        write_json(ctx.rp / "particles" / (name + ".json"), {"format_version":"1.10.0","particle_effect":{
            "description":{"identifier":f"{NS}:{name}","basic_render_parameters":{"material":"particles_blend","texture":"textures/particle/particles"}},"components":components}})
    # Java EXPLOSION_EMITTER is one short-lived emitter, not one smoke mote.
    write_json(ctx.rp / "particles/explosion.json", {"format_version":"1.10.0","particle_effect":{
        "description":{"identifier":f"{NS}:explosion","basic_render_parameters":{"material":"particles_alpha","texture":"textures/particle/particles"}},
        "components":{
            "minecraft:emitter_lifetime_once":{"active_time":0.4},
            "minecraft:emitter_rate_steady":{"spawn_rate":120,"max_particles":50},
            "minecraft:emitter_shape_point":{"offset":["math.random(-4, 4)"]*3},
            "minecraft:particle_lifetime_expression":{"max_lifetime":"math.random(0.3, 0.5)"},
            "minecraft:particle_appearance_billboard":{"size":[1,1],"facing_camera_mode":"lookat_xyz","uv":{
                "texture_width":128,"texture_height":128,"uv":[0,0],"uv_size":[1,1],"flipbook":{"base_UV":[0,80],"size_UV":[8,8],"step_UV":[8,0],"frames_per_second":8,"max_frame":16,"stretch_to_lifetime":True}}},
            "minecraft:particle_appearance_tinting":{"color":["0.4 + variable.particle_random_1 * 0.6"]*3+[1]}
        }}})


def make_textures_and_sounds(ctx):
    terrain = {}
    for source in sorted((ctx.assets / "textures").rglob("*.png")):
        rel = source.relative_to(ctx.assets / "textures")
        dest = ctx.rp / "textures" / NS / rel
        copy_asset(ctx, source, dest)
        if rel.parts[0] in ("block", "item"):
            tex = str(rel.with_suffix(""))
            terrain[texture_tile(NS + ":" + tex)] = {"textures": f"textures/{NS}/{tex}"}
    make_motorcycle_emissive_texture(ctx)
    # Original stove.png, stove_fire.png and stove_fire_0..3.png are already
    # copied above and selected by each stove's explicit fire_frame block state.
    (ctx.rp / "textures" / NS / "block/stove_fire_flipbook.png").unlink(missing_ok=True)
    terrain[STOVE_PROGRESS_TILE] = {"textures": STOVE_PROGRESS_TEXTURE}
    terrain[f"{NS}_dining_plate"] = {"textures": f"textures/{NS}/entity/dining_plate_atlas"}
    write_json(ctx.rp / "textures/terrain_texture.json", {"resource_pack_name":"Order To Cook Unofficial","texture_name":"atlas.terrain","padding":8,"num_mip_levels":4,"texture_data":terrain})
    write_json(ctx.rp / "textures/flipbook_textures.json", [])
    for source in sorted((ctx.assets / "sounds").rglob("*.ogg")):
        copy_asset(ctx, source, ctx.rp / "sounds" / NS / source.relative_to(ctx.assets / "sounds"))
    sounddefs = {}
    for name, spec in read_json(ctx.assets / "sounds.json").items():
        sounddefs[f"{NS}:{name}"] = {"category":"player" if name == "horn" else "block","sounds":["sounds/"+NS+"/"+s.split(":",1)[1] for s in spec["sounds"]]}
    write_json(ctx.rp / "sounds/sound_definitions.json", {"format_version":"1.14.0","sound_definitions":sounddefs})
    record(ctx, ctx.assets / "sounds.json", ctx.rp / "sounds/sound_definitions.json", "Original sound event aliases registered in the Bedrock sound schema")
    block_sounds = {"format_version":"1.1.0"}
    # Preserve the block sound families inherited in pinned ModBlocks.java.
    sound_families = {"order_machine":"stone","countertop":"wood","washingtable":"stone",
        "chair":"wood","shelf":"wood","plate_shelf":"wood","takeout_bag":"cloth",
        "food_plate_display":"cloth","board":"wood","dishwasher":"metal","refrigerator":"metal","refrigerator_upper":"metal","stove":"wood"}
    for name, sound_family in sound_families.items():
        block_sounds[f"{NS}:{name}"]={"sound":sound_family}
    write_json(ctx.rp / "blocks.json", block_sounds)
    make_feedback_particles(ctx)
    copy_asset(ctx, ctx.assets / "icon.png", ctx.rp / "pack_icon.png")
    copy_asset(ctx, ctx.assets / "icon.png", ctx.bp / "pack_icon.png")
