# SPDX-License-Identifier: GPL-3.0-only
"""Place OTC action-form content over the original Java GUI art."""

from .common import write_json
from .ui import write_ui_definitions

GUI = "textures/ordertocook/gui/"
BUTTONS = "form_buttons"
MARKER = "§r§0§r"
SCREENS = {"machine": "1", "board": "2", "takeout": "3", "ranking": "4", "fridge": "5"}
TOP_LEFT = {"anchor_from": "top_left", "anchor_to": "top_left"}
DARK_TEXT = [0.25, 0.25, 0.25]
WHITE_TEXT = [1, 1, 1]


def collection(key, override=None):
    return {
        "binding_name": key,
        **({"binding_name_override": override} if override else {}),
        "binding_type": "collection",
        "binding_collection_name": BUTTONS,
    }


def view(expression, target):
    return {"binding_type": "view", "source_property_name": expression, "target_property_name": target}


def rectangle(x, y, width, height):
    return {**TOP_LEFT, "offset": [x, y], "size": [width, height]}


def image(name, texture, position, size, crop=None):
    return {name: {
        "type": "image", "texture": texture, **rectangle(*position, *size),
        **({"uv": [0, 0], "uv_size": crop} if crop else {}),
    }}


def text(name, binding, position, size, *, color=DARK_TEXT, strip=None, align="left"):
    result = {
        "type": "label", "layer": 1, **rectangle(*position, *size),
        "text": binding, "color": color, "shadow": False, "text_alignment": align,
        "bindings": [{"binding_name": binding}],
    }
    if strip:
        result["bindings"].append(view(f"({binding} - '{strip}')", "#text"))
        result["text"] = "#text"
    return {name: result}


def entry(index, x, y, width, height, *, template="button", **options):
    return {f"entry_{index}@server_form.otc_form_{template}": {
        **rectangle(x, y, width, height), "collection_index": index, **options,
    }}


def layout(marker, size, controls):
    return {
        "type": "panel", "size": size, "layer": 2, "collection_name": BUTTONS,
        "bindings": [
            {"binding_name": "#title_text"},
            view(f"(not ((#title_text - '{marker}') = #title_text))", "#visible"),
        ],
        "controls": controls,
    }


def machine(marker):
    return layout(marker, [244, 144], [
        image("case", GUI + "order_machine", (0, 0), (176, 76), [176, 76]),
        text("title", "#title_text", (8, 62), (160, 10), strip=marker),
        text("timer", "#form_text", (8, 6), (103, 27)),
        *[entry(slot, 4 + slot * 36, 32, 24, 26, template="art_button",
                **{"$icon_size": [14, 14], "$art_hover": "textures/ui/focus_border_white",
                   "$art_label_offset": [15, 0], "$art_color": WHITE_TEXT}) for slot in range(5)],
        *[entry(index, 184, y, 60, 20) for index, y in enumerate((20, 44, 74, 98, 122), 5)],
        entry(10, 116, 84, 60, 20),
        entry(11, 108, 6, 60, 28, template="value", **{"$value_alignment": "right"}),
    ])


def board(marker):
    return layout(marker, [248, 164], [
        image("case", GUI + "board_ui", (0, 0), (176, 137), [176, 137]),
        text("title", "#title_text", (8, 6), (75, 10), strip=marker),
        text("nutrition", "#form_text", (81, 6), (88, 10), align="right"),
        *[entry(slot, 8 + (slot % 4) * 38, 18 + (slot // 4) * 19, 37, 18,
                template="art_button", **{"$art_default": GUI + "board_item_bg",
                    "$art_hover": GUI + "board_highlight", "$art_label_offset": [1, 0]})
          for slot in range(24)],
        entry(24, 180, 18, 68, 20, template="art_button", **{
            "$icon_size": [14, 14], "$art_default": "textures/ui/NormalButtonNoStroke",
            "$art_hover": "textures/ui/focus_border_white", "$art_label_offset": [16, 0],
        }),
        entry(25, 180, 42, 68, 20),
        entry(26, 180, 68, 68, 28),
        entry(27, 8, 142, 50, 20),
        entry(28, 63, 142, 50, 20),
        entry(29, 118, 142, 50, 20),
    ])


def takeout(marker):
    return layout(marker, [176, 102], [
        image("case", GUI + "takeout_box", (0, 0), (176, 77), [176, 77]),
        text("title", "#title_text", (8, 5), (140, 10), strip=marker),
        image("ticket", "textures/ordertocook/item/order", (26, 20), (16, 16)),
        text("order", "#form_text", (8, 39), (50, 36)),
        entry(0, 134, 23, 38, 20),
        entry(1, 134, 45, 38, 20),
        entry(2, 153, 2, 22, 20, template="art_button", **{
            "$icon_size": [16, 16], "$art_default": GUI + "takeout_query_none",
            "$art_hover": GUI + "takeout_query_hover", "$show_art_label": False,
            "$icon_anchor": "center", "$icon_offset": [0, 0], "$art_size": [16, 16],
        }),
        entry(3, 116, 80, 60, 20),
        *[entry(4 + slot, 62 + slot % 4 * 18, 18 + slot // 4 * 18, 16, 16, template="value")
          for slot in range(12)],
    ])


def ranking(marker):
    widths = (24, 47, 47, 29, 41, 41, 44, 39)
    xs = [sum(widths[:index]) for index in range(len(widths))]
    width = sum(widths)
    return layout(marker, [width, 163], [
        {"table_back": {"type": "image", "texture": "textures/ui/Black", "size": [width, 163], "alpha": 0.65}},
        text("title", "#title_text", (0, 7), (width, 12), color=WHITE_TEXT, strip=marker, align="center"),
        text("position", "#form_text", (6, 52), (width - 12, 12), color=WHITE_TEXT, align="center"),
        {"position_heading": {"type": "label", "text": "#", "localize": False,
                              "color": WHITE_TEXT, **rectangle(7, 29, 10, 10)}},
        *[entry(index - 1, xs[index], 23, widths[index] - 1, 21) for index in range(1, 8)],
        *[entry(7 + row * 8 + column, xs[column], 47 + row * 13, column_width - 1, 13,
                template="value" if column else "art_button", **({"$value_color": WHITE_TEXT} if column else {
                    "$icon_size": [9, 9], "$art_color": WHITE_TEXT, "$art_label_offset": [11, 0],
                    "$art_hover": "textures/ui/focus_border_white",
                }))
          for row in range(7) for column, column_width in enumerate(widths)],
        entry(63, 65, 140, 54, 20),
        entry(64, 127, 140, 54, 20),
        entry(65, 190, 140, 54, 20),
    ])


def fridge(marker):
    return layout(marker, [176, 90], [
        {"background@common.dialog_background_opaque": {"size": [176, 90], "layer": 0}},
        text("title", "#title_text", (7, 8), (162, 12), strip=marker),
        entry(0, 70, 21, 36, 20, template="art_button", **{
            "$art_default": GUI + "refrigerator_sort", "$art_hover": GUI + "refrigerator_sort_hover",
            "$show_art_label": False, "$show_art_icon": False, "$art_size": [16, 16],
        }),
        text("hint", "#form_text", (8, 42), (160, 22), align="center"),
        entry(1, 62, 64, 52, 20),
    ])


def bound_icon():
    return {
        "type": "image", "layer": 2, "size": "$icon_size",
        "anchor_from": "$icon_anchor", "anchor_to": "$icon_anchor", "offset": "$icon_offset",
        "visible": "$show_art_icon", "bindings": [
            collection("#form_button_texture", "#texture"),
            collection("#form_button_texture_file_system", "#texture_file_system"),
            view("((not ((#texture = '') or (#texture = 'loading'))) and $show_art_icon)", "#visible"),
        ],
    }


def art_button(click):
    return {
        "$icon_size|default": [0, 0], "$art_size|default": ["100%", "100%"],
        "$icon_offset|default": [1, 0], "$icon_anchor|default": "left_middle",
        "$art_default|default": "",
        "$art_hover|default": "textures/ui/focus_border_white",
        "$art_label_offset|default": [0, 0], "$art_color|default": DARK_TEXT,
        "$show_art_label|default": True, "$show_art_icon|default": True,
        **click,
        "clip_children": True,
        "$button_tts_name": "#form_button_text",
        "controls": [
            {"default": {"type": "image", "texture": "$art_default", "size": "$art_size",
                         "ignored": "($art_default = '')"}},
            {"hover": {"type": "image", "texture": "$art_hover", "size": "$art_size", "layer": 3}},
            {"pressed": {"type": "image", "texture": "$art_hover", "size": "$art_size", "layer": 3}},
            {"icon": bound_icon()},
            {"label": {
                "type": "label", "layer": 4, "size": ["100% - 3px", 12], "font_scale_factor": 0.8,
                "anchor_from": "left_middle", "anchor_to": "left_middle", "offset": "$art_label_offset",
                "visible": "$show_art_label", "text": "#form_button_text", "color": "$art_color",
                "bindings": [collection("#form_button_text")],
            }},
        ],
    }


def make_forms_ui(ctx):
    # Inject a second listener for long forms and hide vanilla only for the OTC
    # title markers. The vanilla factory still owns all other form types.
    markers = {screen: MARKER + f"§{code}§r" for screen, code in SCREENS.items()}
    visible = [collection("#form_button_text"), view("(not (#form_button_text = ''))", "#visible")]
    click = {
        "$pressed_button_name": "button.form_button_click",
        "bindings": [*visible, {"binding_type": "collection_details", "binding_collection_name": BUTTONS}],
    }
    other_titles = " - ".join(f"'{marker}'" for marker in markers.values())
    ui = {
        "namespace": "server_form",
        "main_screen_content": {"modifications": [{
            "array_name": "controls", "operation": "insert_back", "value": [{
                "otc_form_factory": {"type": "panel", "factory": {
                    "name": "server_form_factory", "control_ids": {"long_form": "@server_form.otc_forms"},
                }},
            }],
        }]},
        "long_form": {"modifications": [{
            "array_name": "bindings", "operation": "insert_back", "value": [
                {"binding_name": "#title_text"},
                view(f"((#title_text - {other_titles}) = #title_text)", "#visible"),
            ],
        }]},
        "otc_forms": {"type": "panel", "controls": [
            {f"otc_{screen}_screen@server_form.otc_{screen}_layout": {}} for screen in markers
        ]},
        "otc_form_button@common_buttons.light_text_button": {
            **click, "$button_text": "#form_button_text", "$button_text_binding_type": "collection",
            "$button_text_grid_collection_name": BUTTONS, "$button_text_max_size": ["100% - 2px", 20],
        },
        "otc_form_art_button@common.button": art_button(click),
        "otc_form_value": {
            "type": "label", "text": "#form_button_text", "text_alignment": "$value_alignment",
            "$value_alignment|default": "center", "$value_color|default": DARK_TEXT,
            "layer": 1, "color": "$value_color", "bindings": visible,
        },
        **{f"otc_{build.__name__}_layout": build(markers[build.__name__])
           for build in (machine, board, takeout, ranking, fridge)},
    }
    write_json(ctx.rp / "ui/ordertocook_forms.json", ui)
    write_ui_definitions(ctx)
