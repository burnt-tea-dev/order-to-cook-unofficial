# SPDX-License-Identifier: GPL-3.0-only
"""Build Bedrock definitions from the pinned Order To Cook source assets.

This is an offline, deterministic converter. It does not download dependencies,
execute upstream code, or modify the Java checkout. Pillow is only used for
mechanical texture-sheet/alpha conversion and original-model thumbnails.
"""

import argparse
import hashlib
import re
import shutil
import subprocess
from pathlib import Path

from ..customer_skins import make_customer_skin_resources
from .animations import convert_animations
from .common import ConversionContext, ROOT, read_json, write_json
from .creative import make_creative_catalog, make_creative_metadata
from .entities import make_customer_animation_controller, make_customer_names, make_entities
from .furniture import make_blocks
from .items import make_display_names, make_guide_icons, make_helmet_attachable, make_items
from .languages import make_languages
from .plate import PLATE_ADAPTATION, RETIRED_PLATE_ASSETS, make_food_plate_display
from .player_poses import (
    make_player_chair_clap_animation,
    make_player_handwashing_animation,
    make_segmented_player_source,
    native_player_variants,
    preserve_imported_geometry,
)
from .recipes import make_recipes
from .riding import make_player_riding_source
from .takeout import make_takeout_bag
from .textures import make_textures_and_sounds
from .ui import make_stove_ui


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",type=Path,default=ROOT / "upstream/reference",help="Bundled upstream/reference source subset (default), or a local OrdertoCook checkout")
    parser.add_argument("--output",type=Path,default=ROOT / "runtime")
    parser.add_argument("--customer-skins-only", action="store_true", help="Regenerate customer appearance bindings and supplied skin resources only")
    parser.add_argument("--customer-controller-only", action="store_true", help="Regenerate only the customer idle/action animation controller")
    parser.add_argument("--creative-only", action="store_true", help="Regenerate only creative menus, catalog and group labels")
    parser.add_argument("--languages-only", action="store_true", help="Regenerate only language files from upstream and owned localization sources")
    parser.add_argument("--item-names-only", action="store_true", help="Regenerate only native item/block-item display bindings and language files")
    parser.add_argument("--bag-only", action="store_true", help="Regenerate only the placed bag frames and their existing provenance entries")
    parser.add_argument("--plates-only", action="store_true", help="Regenerate only placed meal geometry and its existing provenance entries")
    parser.add_argument("--stove-ui-only", action="store_true", help="Generate only native stove UI routing/layout and its RP UI definitions")
    parser.add_argument("--segmented-player-native", type=Path, help="External native input for local model-source prototypes only")
    parser.add_argument("--segmented-player-slim", type=Path, help="External legacy mobs.json containing standalone native customSlim")
    parser.add_argument("--segmented-camera-frames", type=Path, help="Explicit right/left model-space camera frames for that prototype")
    parser.add_argument("--player-riding-only", action="store_true", help="Generate only the local shared-composer riding input; requires both native bases and their license")
    parser.add_argument("--native-player-license", type=Path, help="License accompanying the supplied native player geometry")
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
    if args.creative_only:
        make_creative_metadata(ctx)
        return
    if args.languages_only:
        make_languages(ctx)
        return
    if args.item_names_only:
        make_display_names(ctx)
        make_languages(ctx)
        return
    if args.bag_only:
        make_takeout_bag(ctx, include_block_definition=False)
        manifest_path = ctx.out / "asset_conversion_manifest.json"
        manifest = read_json(manifest_path)
        outputs = {entry["output"] for entry in ctx.provenance}
        manifest["assets"] = [entry for entry in manifest["assets"] if entry["output"] not in outputs] + ctx.provenance
        write_json(manifest_path, manifest)
        print("Generated placed bag frames; no pack identity or other asset families changed")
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
    if args.player_riding_only:
        if not (args.segmented_player_native and args.segmented_player_slim and args.native_player_license):
            parser.error("Riding needs separate native classic/slim inputs and their license")
        if ctx.out.is_relative_to(ROOT / 'runtime'):
            parser.error("Native-derived player geometry is a user-local assembly input; choose an output outside runtime")
        natives = native_player_variants(read_json(args.segmented_player_native), read_json(args.segmented_player_slim))
        make_player_riding_source(ctx, natives)
        shutil.copyfile(args.native_player_license, ctx.out / 'MOJANG-VANILLA-LICENSE.md')
        return
    if args.segmented_player_native or args.segmented_player_slim or args.segmented_camera_frames:
        if not (args.segmented_player_native and args.segmented_player_slim and args.segmented_camera_frames):
            parser.error("Segmented prototypes need separate native classic/slim inputs and explicit camera frames")
        if ctx.out.is_relative_to(ROOT / 'runtime'):
            parser.error("Segmented prototype output must be outside runtime; no player selector is installed")
        natives = native_player_variants(read_json(args.segmented_player_native), read_json(args.segmented_player_slim))
        make_segmented_player_source(ctx, natives, read_json(args.segmented_camera_frames))
        print('Generated local model-source prototype; no player, selector, pack or release identity')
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
    make_blocks(ctx)
    make_customer_names(ctx)
    make_items(ctx)
    make_creative_catalog(ctx)
    make_guide_icons(ctx)
    make_helmet_attachable(ctx)
    make_entities(ctx, animations)
    make_customer_skin_resources(ROOT, ctx.bp, ctx.rp)
    preserve_imported_geometry(ctx)
    make_recipes(ctx)
    make_languages(ctx)
    write_json(ctx.out / "asset_conversion_manifest.json", {"upstream":"https://github.com/breezeth-CN/OrdertoCook","revision":revision,
        "license":"GPL-3.0", "assets":ctx.provenance,
        "port_assets": [{"source": str(path.relative_to(ROOT)), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
                        for path in sorted([*(ROOT / "assets/guidebook").glob("*"), *(ROOT / "assets/localization").glob("*.lang")]) if path.suffix in (".png", ".lang")],
        "adaptations":["Two-part refrigerator with complete independent doors; separate 11-pose open/close source clips; at most 0.126px intermediate hinge translation bounds the sweep",
            "Washing table includes the source renderer's static translucent water quad in all 11 plate states; whole-block blend and reverse-winding underside require native sorting/backface review",
            "Original GeckoLib elastic/bounce easing and appliance squash retained in sampled static cuboids; refrigerator halves share four common-root samples with active-lower controller priority; residual descendant shear, reversal/STOP adaptation and non-atomic block writes remain documented",
            "Stove keeps six original textures and fuel phases; independent source 20-tick ignition countdown selects finite source-Geo wobble/squash poses at integer ages, published by the existing 10Hz service; neutral/item mesh unchanged; not continuous Java/client-packet or STOP-reset parity",
            "Dishwasher drawer, door, plate-count visibility and wash vibration sampled into 82 poses including look-target preview; preview geometry is shared rather than per-client",
            PLATE_ADAPTATION,
            "Seven original customer actions seek from canonical elapsed time; weighted idle variation changes only between completed clips",
            "Ordinary skins plus seven dated Mojang profile snapshots; optional registered custom lists; separate external-skin provenance, no runtime web skin lookup", "Source-model inventory thumbnails", "Early-game furniture recipes added for survival access"]})
    print(f"Converted {len(ctx.provenance)} source resource references; {len(list(ctx.bp.rglob('*.json')))} BP JSON, {len(list(ctx.rp.rglob('*.json')))} RP JSON")
