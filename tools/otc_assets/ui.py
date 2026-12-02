# SPDX-License-Identifier: GPL-3.0-only
"""Native stove container screens."""

from .common import NS, write_json


def write_ui_definitions(ctx):
    layouts = ("ui/ordertocook_stove.json", "ui/ordertocook_forms.json")
    write_json(ctx.rp / "ui/_ui_defs.json", {
        "ui_defs": [layout for layout in layouts if (ctx.rp / layout).is_file()],
    })


def make_stove_ui(ctx):
    """Add stove content to the native data-driven container screen."""
    stove_match = "(($container_size = 7) and ($otc_title_copy = 'container.ordertocook.stove'))"
    # Forge StoveScreenHandler (e59e3dbc) places the 16px item inside an 18px cell.
    java_rows = (("inputs", 0, 3, 38, 17), ("fuel", 3, 1, 56, 53),
                 ("outputs", 4, 3, 116, 35))

    def slots(template, crop_origin=(0, 0)):
        # Like the vanilla furnace, use individually placed native controls.
        # The groups share one collection and advance one 18px cell at a time.
        return [{name: {
            "type": "stack_panel", "orientation": "horizontal", "size": [18 * count, 18],
            "anchor_from": "top_left", "anchor_to": "top_left",
            "offset": [x - 1 - crop_origin[0], y - 1 - crop_origin[1]],
            "collection_name": "container_items",
            "controls": [{f"slot_{index}@{template}": {
                "collection_index": index, "$item_collection_name": "container_items",
                "$background_images": "common.empty_panel",
            }} for index in range(first, first + count)],
        }} for name, first, count, x, y in java_rows]

    # Pocket keeps the native inventory half, using just the part of the art
    # containing the stove cells so it fits beside that inventory.
    pocket_origin = (32, 12)
    ui = {
        "namespace": "data_driven_container",
        "screen": {
            # The client exposes the engine title for comparison through a local alias.
            "$otc_title_copy": "$container_title",
            "modifications": [{"array_name": "variables", "operation": "insert_back", "value": [
                {"requires": f"($desktop_screen and {stove_match})",
                 "$screen_content": "data_driven_container.otc_stove_desktop_panel"},
                {"requires": f"($pocket_screen and {stove_match})",
                 "$screen_content": "data_driven_container.otc_stove_pocket_panel"},
            ]}]},
        "otc_stove_background": {
            "type": "image", "texture": f"textures/{NS}/gui/stove",
            "uv": [0, 0], "uv_size": [176, 166], "size": [176, 166]},
        "otc_stove_slots": {
            "type": "panel", "size": ["100%", "100%"],
            "controls": slots("chest.chest_grid_item")},
        "otc_stove_desktop_panel": {
            "type": "panel", "controls": [
                {"container_gamepad_helpers@common.container_gamepad_helpers": {}},
                {"selected_item_details_factory@common.selected_item_details_factory": {
                    "control_name": "@data_driven_container.selected_item_details"}},
                {"item_lock_notification_factory@common.item_lock_notification_factory": {
                    "control_name": "@common.item_lock_notification"}},
                {"root_panel@common.root_panel": {
                    "size": [176, 166], "layer": 1, "controls": [
                        {"common_panel@common.common_panel": {
                            "$dialog_background": "data_driven_container.otc_stove_background"}},
                        {"container_panel": {
                            "type": "panel", "layer": 5, "controls": [
                                {"container_label@data_driven_container.container_label": {
                                    "offset": [7, 6]}},
                                {"stove_slots@data_driven_container.otc_stove_slots": {}},
                                # Native inventory/cursor/button implementations remain in
                                # charge. Offsets align their cells with the Java PNG.
                                {"inventory_panel_bottom_half_with_label@common.inventory_panel_bottom_half_with_label": {
                                    "offset": [0, -3]}},
                                {"hotbar_grid@common.hotbar_grid_template": {"offset": [0, -7]}},
                                {"inventory_take_progress_icon_button@common.inventory_take_progress_icon_button": {}},
                                {"flying_item_renderer@common.flying_item_renderer": {"layer": 15}}]}},
                        {"inventory_selected_icon_button@common.inventory_selected_icon_button": {}},
                        {"gamepad_cursor@common.gamepad_cursor_button": {}}]}}]},
        "otc_stove_pocket_cell@common.pocket_ui_container_item": {
            "size": [18, 18], "$cell_image_size": [18, 18],
            "$item_renderer_panel_size": [18, 18], "$item_renderer_size": [16, 16]},
        "otc_stove_pocket_slots": {
            "type": "panel", "size": [144, 64],
            "controls": [
                {"background@data_driven_container.otc_stove_background": {
                    "uv": list(pocket_origin), "uv_size": [144, 64], "size": [144, 64]}},
                *slots("data_driven_container.otc_stove_pocket_cell", pocket_origin),
            ]},
        "otc_stove_pocket_panel@pocket_containers.data_driven_container_panel": {
            "controls": [
                {"container_gamepad_helpers@common.container_gamepad_helpers": {"layer": 3}},
                {"header@pocket_containers.header_area": {"layer": 2}},
                {"bg@pocket_containers.background_panel": {"layer": 0}},
                {"inventory@pocket_containers.half_screen": {
                    "$container_size": 36, "$pane_collection": "combined_hotbar_and_inventory_items"}},
                {"container@pocket_containers.half_screen": {
                    "anchor_from": "top_middle",
                    "controls": [{"stove_slots@data_driven_container.otc_stove_pocket_slots": {
                        "anchor_from": "center", "anchor_to": "center"}}]}},
                {"selected_item_details_factory@common.selected_item_details_factory": {}},
                {"item_lock_notification_factory@common.item_lock_notification_factory": {"$offset": [0, "85%"]}},
                {"gamepad_cursor@common.gamepad_cursor_button": {}},
                {"inventory_selected_icon_button@common.inventory_selected_icon_button": {}},
                {"hold_icon@common.inventory_take_progress_icon_button": {}},
                {"flying_item_renderer@common.flying_item_renderer": {"layer": 12}}]}}
    write_json(ctx.rp / "ui/ordertocook_stove.json", ui)
    write_ui_definitions(ctx)
    for replaced in ("data_driven_container_screen.json", "ordertocook_stove_pocket.json"):
        (ctx.rp / "ui" / replaced).unlink(missing_ok=True)
