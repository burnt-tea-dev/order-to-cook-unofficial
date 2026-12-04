# SPDX-License-Identifier: GPL-3.0-only
"""Creative menu membership from the pinned Java item order."""

import json

from .common import NS, ROOT, read_json, write_json


# The owner plan contains literal Java displayItems order for each loader.
# No name, component or food/tool taxonomy decides creative membership.
CREATIVE_PLAN = json.loads((ROOT / "data/java-creative-tabs.json").read_text(encoding="utf-8"))


def creative_menu(name):
    item = f"{NS}:{name}"
    for tab in CREATIVE_PLAN["tabs"]:
        if any(entry.get("bedrock") == item for entry in tab["entries"]):
            return {"category": tab["category"], "group": tab["group"]}
    for entry in CREATIVE_PLAN.get("bedrock_additions", []):
        if entry["bedrock"] == item:
            return {"category": entry["category"]}
    return {"category": "none"}


def make_creative_catalog(ctx):
    categories = []
    for tab in CREATIVE_PLAN["tabs"]:
        categories.append({"category_name": tab["category"], "groups": [{
            "group_identifier": {"name": tab["group"], "icon": tab["icon"]},
            "items": [entry["bedrock"] for entry in tab["entries"] if entry.get("bedrock")]}]})
    for entry in CREATIVE_PLAN.get("bedrock_additions", []):
        category = next((row for row in categories if row["category_name"] == entry["category"]), None)
        if category is None:
            category = {"category_name": entry["category"], "groups": []}
            categories.append(category)
        category["groups"].append({"items": [entry["bedrock"]]})
    write_json(ctx.bp / "item_catalog/crafting_item_catalog.json", {
        "format_version": "1.21.60", "minecraft:crafting_items_catalog": {"categories": categories}})


def make_creative_metadata(ctx):
    """Regenerate only menus, catalog and group labels on existing definitions."""
    for folder, kind in (("items", "minecraft:item"), ("blocks", "minecraft:block")):
        for path in (ctx.bp / folder).glob("*.json"):
            document = read_json(path)
            desc = document[kind]["description"]
            # Hidden placed halves keep their category; only visible entry points move.
            if desc.get("menu_category", {}).get("category") in ("construction", "equipment", "items", "nature"):
                menu = creative_menu(desc["identifier"].split(":", 1)[1])
                desc["menu_category"] = {**desc["menu_category"], **menu}
                if "group" not in menu:
                    desc["menu_category"].pop("group", None)
                write_json(path, document)
    make_creative_catalog(ctx)
    for locale in ("en_US", "zh_CN", "zh_TW"):
        path = ctx.rp / "texts" / (locale + ".lang")
        # Retire the previous nine generated taxonomy labels, preserving tooltip keys.
        lines = [line for line in path.read_text(encoding="utf-8").splitlines()
                 if not line.startswith(f"{NS}:itemGroup.")]
        lines.extend(tab["group"] + "=" + tab["labels"][locale] for tab in CREATIVE_PLAN["tabs"])
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
