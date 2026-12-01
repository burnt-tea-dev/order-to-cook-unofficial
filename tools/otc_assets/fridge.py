# SPDX-License-Identifier: GPL-3.0-only
"""Refrigerator geometry, pose data and native containers."""

import copy
import itertools
import json

from .animations import bake_pose, sample_channel
from .blocks import block_definition, state_condition
from .common import NS, read_json, record, rounded, write_json
from .models import (
    assert_block_bounds,
    convert_java_model,
    emit_geo,
    geometry_bounds,
    normalize_geo,
    resolve_model,
    texture_tile,
)


def uv_crop_y(face, old_top, old_bottom, new_top, new_bottom):
    # The refrigerator cut intersects only unrotated vertical UV rectangles.
    # Crop the actual texels instead of stretching the same door over both halves.
    result = copy.deepcopy(face)
    old_height = old_top-old_bottom
    if not old_height:
        return result
    t0 = (old_top-new_top)/old_height
    t1 = (old_top-new_bottom)/old_height
    result["uv"][1] += result["uv_size"][1] * t0
    result["uv_size"][1] *= t1-t0
    return result


def split_fridge_geo(g, half):
    """Split the cabinet at Y=16, but keep each entire door on one block.

    The lower door ends at Y=19.5. Clipping it at the cabinet seam makes
    independently opening compartments tear that door into two moving pieces.
    Its complete 19.5-pixel mesh still fits the stable block geometry bounds.
    """
    result = copy.deepcopy(g)
    lower, upper = (0, 16) if half == "lower" else (16, 32)
    offset = 0 if half == "lower" else 16
    for bone in result["minecraft:geometry"][0]["bones"]:
        kept = []
        for cube in bone.get("cubes", []):
            y0, y1 = cube["origin"][1], cube["origin"][1]+cube["size"][1]
            door_half = {"bone3": "lower", "bone2": "upper"}.get(bone["name"])
            if door_half and door_half != half:
                continue
            a, b = (y0, y1) if door_half else (max(y0, lower), min(y1, upper))
            if a >= b:
                continue
            part = copy.deepcopy(cube)
            part["origin"][1] = a-offset
            part["size"][1] = b-a
            for face_name, uv in list(part["uv"].items()):
                if face_name not in ("up", "down"):
                    part["uv"][face_name] = uv_crop_y(uv, y1, y0, b, a)
            if b < y1:
                part["uv"].pop("up", None)
            if a > y0:
                part["uv"].pop("down", None)
            if "pivot" in part:
                part["pivot"][1] -= offset
            kept.append(part)
        bone["cubes"] = kept
        bone["pivot"][1] -= offset
    return rounded(result)


def fridge_root_samples(clips):
    """Unique common-root transforms, in sampled close-clip time order.

    Open clips have no root channels. Both close controllers author the same
    root; runtime chooses the last active controller, including neutral poses.
    Keep full precision until geometry serialization, just like door sampling.
    """
    roots = []
    frame_roots = []
    for frame in range(11):
        sampled = []
        for prefix in ("up_", "down_"):
            tracks = clips[prefix+"close"]["bones"]["bone"]
            sampled.append({key: sample_channel(tracks.get(key), frame/10, default)
                            for key, default in (("position", [0]*3), ("scale", [1]*3), ("rotation", [0]*3))})
            if "bone" in clips[prefix+"open"]["bones"]:
                raise ValueError("Refrigerator open clip unexpectedly authors the common root")
        if sampled[0] != sampled[1]:
            raise ValueError("Refrigerator close roots differ; shared sample mapping needs review")
        root = sampled[0]
        if root["position"][:2] != [0, 0] or root["scale"][:2] != [1, 1] or root["rotation"] != [0]*3:
            raise ValueError("Refrigerator root no longer has only Z scale/translation")
        if root not in roots:
            roots.append(root)
        frame_roots.append(roots.index(root))
    if len(roots) != 4 or frame_roots != [0, 0, 0, 0, 1, 2, 3, 0, 0, 0, 0]:
        raise ValueError("Refrigerator common-root state contract changed")
    return roots, frame_roots


def fridge_pose_clip(clips, half, closing, root):
    """Combine one door's own source clip with the selected common root."""
    name = ("up_" if half == "upper" else "down_")+("close" if closing else "open")
    clip = copy.deepcopy(clips[name])
    # Preserve the existing opening meshes byte-for-byte at neutral root.
    if closing or root["scale"] != [1]*3 or root["position"] != [0]*3:
        clip["bones"]["bone"] = copy.deepcopy(root)
    return clip


def fridge_pose_name(half, closing, frame, root_frame):
    # Retain the existing neutral identifiers; additional root states are new.
    return f"refrigerator_{half}_{'close_' if closing else ''}{frame}" + (f"_root_{root_frame}" if root_frame else "")


def bound_fridge_swing(g, half):
    """Keep the complete door's sampled elastic sweep inside native bounds.

    The source door can exceed the 30px extent by under 0.126px at two points:
    depth near a right angle, and X near the upper door's elastic overshoot.
    Translate only that complete door by the excess; never resize it or crop
    its UV. Endpoints need no correction. The 1/1024px guard survives rounding.
    """
    low, high = geometry_bounds(g)
    guard = 1 / 1024
    correction = [0.0, 0.0, 0.0]
    correction[2] = max(0.0, high[2]-low[2]-(30-guard), (-22+guard)-low[2])
    correction[0] = -max(0.0, high[0]-low[0]-(30-guard), high[0]-(22-guard))
    if max(abs(value) for value in correction) > 0.126:
        raise ValueError(f"Unexpected refrigerator swing bound correction: {correction}")
    if any(correction):
        for bone in g["minecraft:geometry"][0]["bones"]:
            if bone["name"] == ("bone2" if half == "upper" else "bone3"):
                bone["pivot"] = [a+b for a, b in zip(bone["pivot"], correction)]
                for cube in bone.get("cubes", []):
                    cube["origin"] = [a+b for a, b in zip(cube["origin"], correction)]
                    if "pivot" in cube:
                        cube["pivot"] = [a+b for a, b in zip(cube["pivot"], correction)]
    return rounded(g)


def make_fridge_item_visual(ctx):
    """Use Java's complete block item, independently of the two placed halves."""
    model_name = f"{NS}:item/refrigerator"
    identifier = f"geometry.{NS}.refrigerator_item"
    g, materials = convert_java_model(ctx, model_name, identifier)
    entry = g["minecraft:geometry"][0]
    # The complete 32px cabinet exceeds the block-item geometry envelope.
    # Halve it around the item centre (0,8,0), then compensate in each source
    # display scale. Keep all faces/UVs; never clip it to a placed half.
    for cube in entry["bones"][0]["cubes"]:
        cube["origin"] = [cube["origin"][0]/2, 4+cube["origin"][1]/2, cube["origin"][2]/2]
        cube["size"] = [value/2 for value in cube["size"]]
    display = resolve_model(ctx, model_name)["display"]
    entry["item_display_transforms"] = {}
    for context in ("gui", "ground", "fixed", "firstperson_righthand", "firstperson_lefthand",
                    "thirdperson_righthand", "thirdperson_lefthand"):
        transform = copy.deepcopy(display[context])
        transform["scale"] = [value*2 for value in transform["scale"]]
        entry["item_display_transforms"][context] = transform
    for material in materials.values():
        material["ambient_occlusion"] = 0
    sources, _ = ctx.geometry_sources[identifier]
    operation = "Complete Java refrigerator item parent, all faces/UVs; half-size mesh about item centre with compensated source display scales; independent of placed halves"
    ctx.geometry_sources[identifier] = (sources, operation)
    item_visual = {"geometry": emit_geo(ctx, "refrigerator_item", g), "material_instances": materials}
    for source in sources:
        record(ctx, source, ctx.bp / "blocks/refrigerator.json", operation)
    return item_visual


def make_fridge(ctx):
    # Each complete door has its own frame, but both halves receive the same
    # selected common root. Prebake the cross product rather than introducing
    # an unverified native scale/translation order or changing collision.
    fridge_source = ctx.assets / "geo/block/refrigerator.geo.json"
    fridge_animation = ctx.assets / "animations/refrigerator.animation.json"
    fridge = normalize_geo(fridge_source, f"geometry.{NS}.refrigerator_source")
    fridge_clips = read_json(fridge_animation)["animations"]
    fridge_roots, root_frames = fridge_root_samples(fridge_clips)
    tile = texture_tile(f"{NS}:block/refrigerator")
    # Format >= 1.26.20 requires a numeric AO exponent; 0 disables the effect.
    mats = {"*": {"texture": tile, "render_method": "alpha_test", "ambient_occlusion": 0}}
    variants = []
    upper_variants = []
    for half, closing, frame, root_frame in itertools.product(("lower", "upper"), (False, True), range(11), range(len(fridge_roots))):
        name = fridge_pose_name(half, closing, frame, root_frame)
        clip = fridge_pose_clip(fridge_clips, half, closing, fridge_roots[root_frame])
        g = bound_fridge_swing(bake_pose(split_fridge_geo(fridge, half), clip, frame/10, f"geometry.{NS}.{name}"), half)
        assert_block_bounds(g)
        identifier = emit_geo(ctx, name, g)
        for source in (fridge_source, fridge_animation):
            record(ctx, source, ctx.rp / "models/blocks" / f"{name}.geo.json", "Complete independent door times four common-root samples; GeckoLib elastic opening/bounce closing sampled at 0.1s; signed interior UV preserved; shared cabinet squash; bounded hinge sweep")
        components = {"minecraft:geometry": identifier}
        if half == "upper":
            components["minecraft:loot"] = "loot_tables/empty.json"
        variant = {"condition": state_condition({"half": half, "closing": closing, "frame": frame, "root_frame": root_frame}), "components": components}
        variants.append(variant)
        if half == "upper":
            upper_variants.append(variant)
    # block_entity is not allowed in permutations. Two identifiers give each
    # compartment its actual capacity; the old upper state remains migratable.
    block_definition(ctx, "refrigerator", f"geometry.{NS}.refrigerator_lower_0", mats,
                     {"half": ["lower", "upper"], "open": [False, True], "closing": [False, True], "frame": list(range(11)), "root_frame": list(range(len(fridge_roots)))}, variants,
                     native_container={"slot_count": 54, "title": f"container.{NS}.refrigerator.lower"},
                     item_visual=make_fridge_item_visual(ctx))
    block_definition(ctx, "refrigerator_upper", f"geometry.{NS}.refrigerator_upper_0", mats,
                     {"half": ["upper"], "open": [False, True], "closing": [False, True], "frame": list(range(11)), "root_frame": list(range(len(fridge_roots)))}, upper_variants,
                     native_container={"slot_count": 27, "title": f"container.{NS}.refrigerator.upper"},
                     hidden=True, loot_table="loot_tables/empty.json")
    # Shared data keeps script reversal selection tied to the actual baked
    # source angles, rather than duplicating a second easing implementation.
    progress = {mode: [rounded(sample_channel(fridge_clips["down_"+mode]["bones"]["bone3"]["rotation"], frame/10, [0, 0, 0])[1]/-125)
                       for frame in range(11)] for mode in ("open", "close")}
    pose_data = ctx.bp / "scripts/appliance_pose_data.js"
    pose_data.parent.mkdir(parents=True, exist_ok=True)
    pose_data.write_text("// SPDX-License-Identifier: GPL-3.0-only\n// Generated from pinned refrigerator.animation.json by tools/convert_assets.py.\n"
                        + "export const FRIDGE_POSE_PROGRESS = " + json.dumps(progress, indent=2) + ";\n"
                        + "export const FRIDGE_ROOT_BY_CLOSE_FRAME = " + json.dumps(root_frames) + ";\n", encoding="utf-8")
    record(ctx, fridge_animation, pose_data, "Normalized source door angles and common-root sample mapping for runtime motion")
    write_json(ctx.bp / "loot_tables" / "empty.json", {"pools": []})
