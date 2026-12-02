# SPDX-License-Identifier: GPL-3.0-only
"""Build Bedrock definitions from the pinned Order To Cook source assets.

This is an offline, deterministic converter. It does not download dependencies,
execute upstream code, or modify the Java checkout. Pillow is only used for
mechanical texture-sheet/alpha conversion and original-model thumbnails.
"""

import argparse
import hashlib
import re
import subprocess
from pathlib import Path

from ..customer_skins import make_customer_skin_resources
from .animations import convert_animations
from .common import ConversionContext, ROOT, read_json, write_json
from .creative import make_creative_catalog, make_creative_metadata
from .dishwasher import make_dishwasher
from .entities import make_customer_animation_controller, make_customer_names, make_entities
from .form_ui import make_forms_ui
from .fridge import FRIDGE_ADAPTATION, make_fridge_only
from .furniture import make_blocks
from .items import make_display_names, make_guide_icons, make_helmet_attachable, make_items
from .languages import make_languages
from .order_machine import make_order_machine
from .plate import PLATE_ADAPTATION, RETIRED_PLATE_ASSETS, make_food_plate_display
from .player_poses import (
    make_player_chair_clap_animation,
    make_player_handwashing_animation,
    make_player_drive_animation,
)
from .recipes import make_recipes
from .stove import make_stove
from .takeout import make_takeout_bag
from .textures import make_textures_and_sounds
from .ui import make_stove_ui


EQUIPMENT_ADAPTATION = "Dishwasher, printer, takeout bag and stove use original placed rigs and client-interpolated clips; dishwasher preview is shared"
OLD_EQUIPMENT_MODELS = re.compile(
    r"RP/models/blocks/(?:dishwasher_[0-6](?:_[0-9]+)?|order_machine_(?:idle|printing|waiting)_[0-9]+|"
    r"takeout_bag(?:_[0-9]+)?|stove(?:_ignition_[0-9]+)?)[.]geo[.]json")


def make_equipment_only(ctx, factories, *, bag_only=False):
    manifest_path = ctx.out / "asset_conversion_manifest.json"
    manifest = read_json(manifest_path)
    for factory in factories:
        factory(ctx)
    old_outputs = {
        str(path.relative_to(ctx.out)) for path in (ctx.rp / "models/blocks").glob("*.geo.json")
        if OLD_EQUIPMENT_MODELS.fullmatch(str(path.relative_to(ctx.out)))
        and (not bag_only or path.name.startswith("takeout_bag"))
    }
    if make_stove in factories:
        old_outputs.add("RP/textures/ordertocook/block/stove_progress.png")
        terrain_path = ctx.rp / "textures/terrain_texture.json"
        terrain = read_json(terrain_path)
        terrain["texture_data"].pop("ordertocook_stove_progress", None)
        write_json(terrain_path, terrain)
    for output in old_outputs:
        (ctx.out / output).unlink(missing_ok=True)
    generated = {entry["output"] for entry in ctx.provenance}
    manifest["assets"] = [
        entry for entry in manifest["assets"]
        if entry["output"] not in generated and entry["output"] not in old_outputs
    ] + ctx.provenance
    if not bag_only:
        manifest["adaptations"] = [EQUIPMENT_ADAPTATION, *(
            entry for entry in manifest["adaptations"]
            if entry != EQUIPMENT_ADAPTATION and not entry.startswith((
                "Stove keeps six original textures", "Dishwasher drawer, door",
            ))
        )]
    write_json(manifest_path, manifest)


def port_asset_entries():
    paths = sorted([*(ROOT / "assets/guidebook").glob("*"), *(ROOT / "assets/localization").glob("*.lang")])
    return [{"source": str(path.relative_to(ROOT)), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
            for path in paths if path.suffix in (".png", ".lang")]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",type=Path,default=ROOT / "upstream/reference",help="Bundled upstream/reference source subset (default), or a local OrdertoCook checkout")
    parser.add_argument("--output",type=Path,default=ROOT / "runtime")
    parser.add_argument("--customer-skins-only", action="store_true", help="Regenerate customer appearance bindings and supplied skin resources only")
    parser.add_argument("--customer-controller-only", action="store_true", help="Regenerate only the customer idle/action animation controller")
    parser.add_argument("--creative-only", action="store_true", help="Regenerate only creative menus, catalog and group labels")
    parser.add_argument("--languages-only", action="store_true", help="Regenerate only language files from upstream and owned localization sources")
    parser.add_argument("--item-names-only", action="store_true", help="Regenerate only native item/block-item display bindings and language files")
    parser.add_argument("--fridge-only", action="store_true", help="Regenerate only refrigerator blocks, display actor, item and provenance")
    parser.add_argument("--equipment-only", action="store_true", help="Regenerate only the dishwasher, printer, takeout bag and stove")
    parser.add_argument("--bag-only", action="store_true", help="Regenerate only the placed bag and its source references")
    parser.add_argument("--plates-only", action="store_true", help="Regenerate only placed meal geometry and its existing provenance entries")
    parser.add_argument("--stove-ui-only", action="store_true", help="Generate only native stove UI routing/layout and its RP UI definitions")
    parser.add_argument("--forms-ui-only", action="store_true", help="Generate only the OTC action-form layouts and RP UI definitions")
    parser.add_argument("--player-poses-only", action="store_true", help="Regenerate only the three standard-bone player animation assets and their provenance")
    args=parser.parse_args()
    ctx = ConversionContext(args.source.resolve(), args.output.resolve())
    if not (ctx.source / "LICENSE.txt").is_file() or not ctx.assets.is_dir():
        parser.error("Expected OrdertoCook source inputs with LICENSE.txt and common resources")
    if args.customer_skins_only:
        make_customer_skin_resources(ROOT, ctx.bp, ctx.rp)
        return
    if args.customer_controller_only:
        make_customer_animation_controller(ctx)
        return
    if args.stove_ui_only:
        make_stove_ui(ctx)
        return
    if args.forms_ui_only:
        make_forms_ui(ctx)
        return
    if args.creative_only:
        make_creative_metadata(ctx)
        return
    if args.languages_only:
        make_languages(ctx)
        manifest_path = ctx.out / "asset_conversion_manifest.json"
        if manifest_path.is_file():
            manifest = read_json(manifest_path)
            manifest["port_assets"] = port_asset_entries()
            write_json(manifest_path, manifest)
        return
    if args.item_names_only:
        make_display_names(ctx)
        make_languages(ctx)
        return
    if args.fridge_only:
        make_fridge_only(ctx)
        return
    if args.equipment_only:
        make_equipment_only(ctx, (make_dishwasher, make_order_machine, make_takeout_bag, make_stove))
        return
    if args.bag_only:
        make_equipment_only(ctx, (make_takeout_bag,), bag_only=True)
        return
    if args.plates_only:
        make_food_plate_display(ctx)
        manifest_path = ctx.out / "asset_conversion_manifest.json"
        manifest = read_json(manifest_path)
        outputs = {}
        for entry in ctx.provenance:
            outputs.setdefault(entry["output"], []).append(entry)
        assets = []
        written = set()
        for entry in manifest["assets"]:
            path = entry["output"]
            if path in outputs:
                if path not in written:
                    assets.extend(outputs[path])
                    written.add(path)
            elif path not in RETIRED_PLATE_ASSETS:
                assets.append(entry)
        manifest["assets"] = assets + [entry for entry in ctx.provenance if entry["output"] not in written]
        manifest["adaptations"] = [
            PLATE_ADAPTATION if entry.startswith("Native dining plate uses ") else entry
            for entry in manifest["adaptations"]
        ]
        write_json(manifest_path, manifest)
        terrain_path = ctx.rp / "textures/terrain_texture.json"
        terrain = read_json(terrain_path)
        if terrain["texture_data"].pop("ordertocook_dining_plate", None) is not None:
            write_json(terrain_path, terrain)
        print('Generated placed meal assets; no pack identity or other asset families changed')
        return
    if args.player_poses_only:
        manifest_path = ctx.out / "asset_conversion_manifest.json"
        manifest = read_json(manifest_path)
        make_player_handwashing_animation(ctx)
        make_player_chair_clap_animation(ctx)
        make_player_drive_animation(ctx)
        outputs = {entry["output"] for entry in ctx.provenance}
        retired = {"RP/models/entity/imported/drive_idle.geo.json",
                   "RP/models/entity/imported/drive_idle_alex.geo.json"}
        assets = manifest["assets"]
        first = next((i for i, entry in enumerate(assets) if entry["output"] in outputs), len(assets))
        manifest["assets"] = [entry for entry in assets[:first] if entry["output"] not in retired]
        manifest["assets"].extend(ctx.provenance)
        manifest["assets"].extend(entry for entry in assets[first:] if entry["output"] not in outputs | retired)
        for output in retired:
            (ctx.out / output).unlink(missing_ok=True)
        write_json(manifest_path, manifest)
        print("Generated standard-bone player animations")
        return
    metadata = ctx.source / "UPSTREAM.json"
    if metadata.is_file():
        revision = read_json(metadata).get("commit")
        if not isinstance(revision, str) or not re.fullmatch(r"[0-9a-fA-F]{40}", revision):
            parser.error("UPSTREAM.json must contain the full 40-character upstream commit")
    else:
        try:
            revision=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ctx.source,text=True).strip()
        except (OSError,subprocess.CalledProcessError):
            revision="unknown"
    make_textures_and_sounds(ctx)
    animations=convert_animations(ctx)
    make_player_handwashing_animation(ctx)
    make_player_chair_clap_animation(ctx)
    make_player_drive_animation(ctx)
    make_blocks(ctx)
    make_customer_names(ctx)
    make_items(ctx)
    make_creative_catalog(ctx)
    make_guide_icons(ctx)
    make_helmet_attachable(ctx)
    make_entities(ctx, animations)
    make_customer_skin_resources(ROOT, ctx.bp, ctx.rp)
    make_recipes(ctx)
    make_languages(ctx)
    make_forms_ui(ctx)
    write_json(ctx.out / "asset_conversion_manifest.json", {"upstream":"https://github.com/breezeth-CN/OrdertoCook","revision":revision,
        "license":"GPL-3.0", "assets":ctx.provenance,
        "port_assets": port_asset_entries(),
        "adaptations":[FRIDGE_ADAPTATION,
            "Washing table includes the source renderer's static translucent water quad in all 11 plate states; whole-block blend and reverse-winding underside require native sorting/backface review",
            EQUIPMENT_ADAPTATION,
            PLATE_ADAPTATION,
            "Seven original customer actions seek from canonical elapsed time; weighted idle variation changes only between completed clips",
            "Ordinary skins plus seven dated Mojang profile snapshots; optional registered custom lists; separate external-skin provenance, no runtime web skin lookup", "Source-model inventory thumbnails", "Early-game furniture recipes added for survival access"]})
    print(f"Converted {len(ctx.provenance)} source resource references; {len(list(ctx.bp.rglob('*.json')))} BP JSON, {len(list(ctx.rp.rglob('*.json')))} RP JSON")
