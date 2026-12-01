# SPDX-License-Identifier: GPL-3.0-only
"""Localization from pinned source and port-owned text."""

from .common import NS, ROOT, read_json, record, write_json
from .creative import CREATIVE_PLAN


def item_display_key(name):
    return f"senluo.tooltip.item.{NS}:{name}.name"


def block_display_key(name):
    return f"senluo.tooltip.tile.{NS}:{name}.name"


def make_languages(ctx):
    traditional = {"order_machine":"訂單機","countertop":"料理檯","washingtable":"洗碗檯","chair":"椅子","shelf":"包裝架",
        "plate_shelf":"餐盤架","takeout_bag":"外賣袋","food_plate_display":"已擺放的餐盤","dining_plate_block":"用餐餐盤","board":"菜單板","dishwasher":"洗碗機",
        "refrigerator":"冰箱","refrigerator_upper":"冰箱上層","stove":"爐灶","clean_plate":"乾淨餐盤","dirty_plate":"髒餐盤","food_plate":"裝盤料理",
        "motorcycle":"外賣電單車","helmet":"外賣頭盔","order":"訂單","otc_upgrade_box":"設備升級工具箱","guide":"Order To Cook 使用指南","controller":"餐廳控制器"}
    for value in (1,5,20,100,10000):
        traditional[f"chef_coin_{value}"]=f"廚師幣（{value}）"
    english_extra = {"guide":"Order To Cook Guide", "controller":"Restaurant Controller"}
    simplified_extra = {"guide": "Order To Cook 使用指南", "controller": "餐厅控制器"}
    fridge_labels = {
        "en_US": {"upper": "Refrigerator — Upper (27 slots)", "lower": "Refrigerator — Lower (54 slots)", "block": "Upper Refrigerator"},
        "zh_CN": {"upper": "冰箱上层（27格）", "lower": "冰箱下层（54格）", "block": "冰箱上层"},
        "zh_TW": {"upper": "冰箱上層（27格）", "lower": "冰箱下層（54格）", "block": "冰箱上層"},
    }
    motorcycle_exit_hints = {
        "en_US": ("Sneak to dismount", "Press :_input_key.sneak: to dismount", "Tap dismount to get off"),
        "zh_CN": ("潜行下车", "按 :_input_key.sneak: 下车", "轻触离座按钮下车"),
        "zh_TW": ("蹲下離座", "按 :_input_key.sneak: 離座", "輕觸離座按鈕下車"),
    }
    entity_labels = {
        "en_US": ("Customer", "Delivery Motorcycle", "Dining Plate", "Check plate"),
        "zh_CN": ("顾客", "小电驴", "用餐餐盘", "查看餐盘"),
        "zh_TW": ("顧客", "外賣電單車", "用餐餐盤", "查看餐盤"),
    }
    blocks = {}
    for path in (ctx.bp / "blocks").glob("*.json"):
        description = read_json(path)["minecraft:block"]["description"]
        name = description["identifier"].split(":", 1)[1]
        blocks[name] = description
    for src_name, out_name in (("en_us","en_US"),("zh_cn","zh_CN"),("zh_cn","zh_TW")):
        lang = read_json(ctx.assets / "lang" / (src_name + ".json"))
        source_name = "下單了" if out_name == "zh_TW" else lang["modmenu.nameTranslation.ordertocook"]
        lines=["## Order To Cook — source translations by breezeth-CN; Bedrock additions by this port.","pack.name=Order To Cook Unofficial","pack.description=Unofficial Bedrock adaptation of Order To Cook."]
        for tab in CREATIVE_PLAN["tabs"]:
            lines.append(tab["group"] + "=" + tab["labels"][out_name])
        lines.append(f"container.{NS}.stove=" + {"en_US": "Stove", "zh_CN": "炉灶", "zh_TW": "爐灶"}[out_name])
        for name, description in sorted(blocks.items()):
            value=traditional[name] if out_name == "zh_TW" else lang.get(f"block.{NS}.{name}", name.replace("_"," ").title())
            if name == "dining_plate_block":
                value = "Dining Plate" if out_name == "en_US" else "用餐餐盤" if out_name == "zh_TW" else "用餐餐盘"
            if name == "refrigerator_upper":
                value = fridge_labels[out_name]["block"]
            lines.append(f"tile.{NS}:{name}.name={value}")
            if description.get("menu_category", {}).get("category", "none") != "none":
                lines.append(f"{block_display_key(name)}={value}\\n§9§o{source_name}§r")
        for half in ("upper", "lower"):
            lines.append(f"container.{NS}.refrigerator.{half}={fridge_labels[out_name][half]}")
        for path in sorted((ctx.bp / "items").glob("*.json")):
            name=path.stem
            fallback=english_extra.get(name,name.replace("_"," ").title())
            # Block-items use their upstream block label, rather than falling
            # through to the Traditional Chinese table for every Chinese locale.
            value=traditional[name] if out_name == "zh_TW" else lang.get(f"item.{NS}.{name}", lang.get(f"block.{NS}.{name}", fallback if out_name == "en_US" else simplified_extra.get(name, fallback)))
            lines.append(f"item.{NS}:{name}.name={value}")
            lines.append(f"{item_display_key(name)}={value}\\n§9§o{source_name}§r")
        customer, motorcycle, dining_plate, plate_action = entity_labels[out_name]
        lines += [f"entity.{NS}:customer.name={customer}", f"entity.{NS}:motorcycle.name={motorcycle}",
                  f"entity.{NS}:dining_plate.name={dining_plate}", f"action.interact.{NS}.plate={plate_action}"]
        for suffix, hint in zip(("", "console.", "scheme."), motorcycle_exit_hints[out_name]):
            lines.append(f"action.hint.exit.{suffix}{NS}:motorcycle={hint}")
        # Reuse the Java order names. The port's Traditional Chinese wording
        # and platform-specific UI text have one editable .lang source per locale.
        port_text = (ROOT / "assets/localization" / (out_name + ".lang")).read_text(encoding="utf-8")
        port_keys = {line.partition("=")[0] for line in port_text.splitlines() if "=" in line}
        lines += [f"{key}={value}" for key, value in lang.items()
                  if key.startswith(f"order.{NS}.name.") and key not in port_keys]
        lines += port_text.splitlines()
        dest=ctx.rp / "texts" / (out_name+".lang")
        # Handbook and runtime messages are maintained independently of Java
        # asset labels. Regeneration must retain those additional keys.
        guide_text = (ROOT / "assets/guidebook" / (out_name + ".lang")).read_text(encoding="utf-8")
        guide_keys = {line.partition("=")[0] for line in guide_text.splitlines() if "=" in line}
        previous = dest if dest.is_file() else ROOT / "runtime/RP/texts" / (out_name+".lang")
        if previous.is_file():
            generated_keys = {line.partition("=")[0] for line in lines if "=" in line}
            lines += [line for line in previous.read_text(encoding="utf-8").splitlines()
                      if line not in lines and line.partition("=")[0] not in generated_keys | guide_keys]
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_text("\n".join(lines)+"\n"+guide_text,encoding="utf-8")
        record(ctx, ctx.assets / "lang" / (src_name + ".json"), dest, "Bedrock localization keys; additional port labels and Traditional Chinese translations")
    write_json(ctx.rp / "texts/languages.json",["en_US","zh_CN","zh_TW"])
