#!/usr/bin/env python3
"""Reference item-stat generator for Space Rangers HD 2.1.2500a.

Re-implements the formulas from aItem.pas/aConst.pas for the parametric item
classes: equipment (engine/tank/radar/scanner/droid/hook/def generator),
weapons, and hulls. Micromodules and artifacts are static templates and are
not generated here.

This is a clean-room reference implementation for analysis; it is not part of
the game and does not read/write saves. Values are derived from Lang.dat
configs and source constants. Use --demo or import the functions.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
from typing import Any

DATA = Path(__file__).resolve().parent


# ---------------------------------------------------------------------------
# Numeric helpers matching Delphi code
# ---------------------------------------------------------------------------

def delphi_round(v: float) -> int:
    # Delphi Round is round-to-nearest-even for .5 (same as Python 3 round).
    return int(round(v))


def round_and_truncate_to_tens(v: float) -> int:
    # (Round(Value) div 10) * 10, with Delphi div truncating toward zero.
    n = delphi_round(v)
    return int(n / 10) * 10


def remap_clamped(value: float, in_min: float, in_max: float, out_min: float, out_max: float) -> float:
    if not (value > in_min):
        return out_min
    if not (value < in_max):
        return out_max
    return ((value - in_min) / (in_max - in_min)) * (out_max - out_min) + out_min


def num(v: Any, default: float = 0.0) -> float:
    if v is None or v == "":
        return default
    return float(str(v).strip().replace(",", "."))


def int_num(v: Any, default: int = 0) -> int:
    if v is None or v == "":
        return default
    return int(round(float(str(v).strip().replace(",", "."))))


def parse_list(v: Any) -> list[float]:
    if isinstance(v, list):
        return [float(x) for x in v]
    if not v:
        return []
    return [float(x.strip().replace(",", ".")) for x in str(v).split(",") if x.strip()]


# ---------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------

def load_json(name: str) -> dict:
    return json.loads((DATA / name).read_text(encoding="utf-8"))


EQUIP = load_json("equipment_config.json")
HULL = load_json("hull_config.json")
WEAPON = load_json("weapon_config.json")
META = load_json("meta.json")


def owner_factor(owner: int | str) -> float:
    if isinstance(owner, str):
        owner = EQUIP["owner_names"].index(owner)
    return float(EQUIP["owner_fuel_factors"][EQUIP["owner_names"][owner]])


def owner_index(owner: int | str) -> int:
    if isinstance(owner, int):
        return owner
    names = {n.lower(): i for i, n in enumerate(EQUIP["owner_names"])}
    return names[str(owner).lower()]


# ---------------------------------------------------------------------------
# Equipment
# ---------------------------------------------------------------------------

def generate_equipment(cls: str, weight: int, level: int, owner: int | str = "People") -> dict:
    """Generate one equipment item instance.

    cls: engine | fuel_tank | radar | scanner | repair_robot | cargo_hook | def_generator
    weight: input size/weight; level 1..8; owner = 0..7 or owner name.
    """
    if cls not in EQUIP["classes"]:
        raise ValueError(f"unknown equipment class: {cls}")
    if not 1 <= level <= 8:
        raise ValueError("level must be 1..8")
    if weight <= 0:
        raise ValueError("weight must be positive")
    owner_i = owner_index(owner)
    factor = owner_factor(owner_i)
    cfg = EQUIP["classes"][cls]
    arrays = cfg["arrays"]
    base = float(cfg["base_size"])
    lv = level - 1
    typ = cfg["types_ru"][str(level)]
    typ_en = cfg["types_en"][str(level)]
    name = cfg["name_template_ru"].replace("<Type>", typ)
    name_en = cfg["name_template_en"].replace("<Type>", typ_en)

    stat: dict[str, Any] = {}
    if cls == "engine":
        stat = {"speed": int_num(arrays["mSpeed"][lv]), "jump": int_num(arrays["mJump"][lv])}
        cost = round_and_truncate_to_tens(
            remap_clamped(base / weight, 0.5, 2, 1, 2) * (level * level) * 500 * factor)
    elif cls == "fuel_tank":
        base_cap = int_num(arrays["mCapacity"][lv])
        cap = delphi_round(weight / base * 20 + base_cap)
        stat = {"capacity": cap, "capacity_base": base_cap}
        cost = round_and_truncate_to_tens(weight / base * (level * level) * 500 * factor)
    elif cls == "radar":
        stat = {"range": int_num(arrays["mRadius"][lv])}
        cost = round_and_truncate_to_tens(
            remap_clamped(base / weight, 0.5, 2, 1, 2) * (level * level) * 500 * factor)
    elif cls == "scanner":
        dg = EQUIP["classes"]["def_generator"]["arrays"]["mDef"][lv]
        # TScaner.CalculateGeneratedScanPower = DefenseDamageFactorToPercent(GetGeneratedDefenseDamageFactor(level)) + 1
        # GetGeneratedDefenseDamageFactor(level) = 1 - mDef[level]
        # DefenseDamageFactorToPercent(f) = Round((1 - f) * 100)
        scan_power = delphi_round((1 - (1 - dg)) * 100) + 1
        stat = {"scan_power": scan_power, "mDef_at_level": dg}
        cost = round_and_truncate_to_tens(
            remap_clamped(base / weight, 0.5, 2, 1, 2) * (level * level) * 500 * factor)
    elif cls == "repair_robot":
        stat = {"repair_points": int_num(arrays["mRepair"][lv])}
        cost = round_and_truncate_to_tens(
            remap_clamped(base / weight, 0.5, 2, 1, 2) * (level * level) * 500 * factor)
    elif cls == "cargo_hook":
        stat = {
            "pickup_power": int_num(arrays["mMass"][lv]),
            "range": int_num(arrays["mRadius"][lv]),
            "min_pull_speed": num(arrays["mSpeedFar"][lv]),
            "max_pull_speed": num(arrays["mSpeedClose"][lv]),
        }
        cost = round_and_truncate_to_tens(
            remap_clamped(base / weight, 0.5, 2, 1, 2) * (level * level) * 500 * factor)
    elif cls == "def_generator":
        mdef = num(arrays["mDef"][lv])
        stat = {"damage_reduction_percent": delphi_round(mdef * 100), "damage_factor": 1 - mdef}
        cost = round_and_truncate_to_tens(
            remap_clamped(base / weight, 0.5, 2, 1, 2) * (level * level) * 500 * factor)
    else:
        raise AssertionError(cls)

    return {
        "kind": "equipment", "class": cls, "config_name": cfg["item_type_enum"],
        "name_ru": name, "name_en": name_en, "level": level, "letter": EQUIP["level_letters"][lv],
        "weight": weight, "owner": EQUIP["owner_names"][owner_i], "cost": cost, **stat,
    }


# ---------------------------------------------------------------------------
# Weapons
# ---------------------------------------------------------------------------

def generate_weapon(n: int, weight: int, level: int, owner: int | str = "People") -> dict:
    """Generate one weapon instance. n = 1..18 (W01..W18)."""
    if not 1 <= n <= 18:
        raise ValueError("weapon n must be 1..18")
    if not 1 <= level <= 8:
        raise ValueError("level must be 1..8")
    if weight <= 0:
        raise ValueError("weight must be positive")
    owner_i = owner_index(owner)
    factor = owner_factor(owner_i)
    cfg = WEAPON["weapons"][f"W{n:02d}"]
    st = cfg["stats"]
    base_min = num(st["MinDamage"])
    base_max = num(st["MaxDamage"])
    avg_size = num(st["AverageSize"])
    avg_range = num(st["AverageRadius"])
    cost_factor = num(st["kCost"])
    scales = parse_list(st["mWeaponDamage"])
    min_dmg = delphi_round(base_min * scales[level - 1])
    max_dmg = delphi_round(base_max * scales[level - 1])
    rng = delphi_round(avg_range * WEAPON["range_level_factors"][level - 1])
    level_cost = remap_clamped(level, 1, 8, 1, 4) * cost_factor
    cost = round_and_truncate_to_tens(
        remap_clamped(avg_size / weight, 0.5, 2, 1, 2) * level_cost * 250 * factor)
    shot_type = str(st.get("ShotType", ""))
    ammo = level * 5 + 25 if any(x in shot_type for x in ("Torpedo", "Missile", "Rocket")) else None
    return {
        "kind": "weapon", "n": n, "config_name": f"W{n:02d}",
        "name_ru": cfg.get("name_ru", ""), "name_en": cfg.get("name_en", ""),
        "level": level, "weight": weight, "owner": EQUIP["owner_names"][owner_i],
        "min_damage": min_dmg, "max_damage": max_dmg, "range": rng,
        "ammo_capacity": ammo, "cost": cost,
        "availability": cfg.get("availability", "waFree"),
    }


# ---------------------------------------------------------------------------
# Hulls
# ---------------------------------------------------------------------------

def _load_series() -> list[dict]:
    rows: list[dict] = []
    with (DATA / "hull_series.csv").open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if r["is_hull_oldfag"] == "1":
                continue
            rows.append({
                "series_index": int(r["series_index"]),
                "key": r["key"],
                "name_ru": r["name_ru"],
                "name_en": r["name_en"],
                "radar": int(r["radar"] or 0), "scanner": int(r["scanner"] or 0),
                "droid": int(r["droid"] or 0), "hook": int(r["hook"] or 0),
                "def": int(r["def"] or 0), "weapon": int(r["weapon"] or 0),
                "artefact": int(r["artefact"] or 0), "forsage": int(r["forsage"] or 0),
                "size_percent": int(r["size_percent"] or 100),
                "cost_percent": int(r["cost_percent"] or 100),
                "fragility_percent": int(r["fragility_percent"] or 100),
                "fragility_energy_percent": int(r["fragility_energy_percent"] or r["fragility_percent"] or 100),
                "fragility_splinter_percent": int(r["fragility_splinter_percent"] or r["fragility_percent"] or 100),
                "fragility_missile_percent": int(r["fragility_missile_percent"] or r["fragility_percent"] or 100),
            })
    rows.sort(key=lambda r: r["series_index"])
    return rows


HULL_SERIES = _load_series()
HULL_SLOTS = HULL["hull_slot_tables"]
SLOT_KINDS = HULL_SLOTS["slot_kinds"]
MIN_SLOTS = HULL_SLOTS["minimum_hull_slot_counts"]
MAX_SLOTS = HULL_SLOTS["default_hull_slot_counts"]
CATEGORY_KEYS = {int(k): v for k, v in HULL_SLOTS["hull_categories"].items()}
CATEGORY_INDEX = {v: k for k, v in CATEGORY_KEYS.items()}


def base_hull_slots(category: str, owner: int) -> list[int]:
    tables = HULL_SLOTS["tables"]
    if category in ("Ranger", "Warrior", "Pirate", "Transport", "Liner", "Diplomat"):
        return list(tables[category][owner])
    if category in ("Dominator", "Kling"):
        return list(tables["Dominator"][0])
    if category == "Tranclucator":
        return list(tables["Tranclucator"][0])
    if category == "Station":
        return list(tables["Station"][0])
    if category == "Special":
        return list(tables["Special"][0])
    if category == "Flagship":
        return list(tables["Flagship"][0])
    raise ValueError(f"unknown hull category: {category}")


def generate_hull(capacity: int, level: int, owner: int | str = "People",
                  category: str = "Ranger", series_index: int | None = None,
                  pirate_built: bool = False) -> dict:
    """Generate one hull instance from THull.Init + CalculateGenerated*.

    capacity = input Weight/HullPoints (before series SizePercent);
    category = ht* hull category name (Ranger, Warrior, Pirate, Transport,
               Liner, Diplomat, Kling, Tranclucator, Station, Special, Flagship);
    series_index = 0-based index into the 89 numeric HullType series, or None.
    """
    if not 1 <= level <= 8:
        raise ValueError("level must be 1..8")
    if capacity <= 0:
        raise ValueError("capacity must be positive")
    owner_i = owner_index(owner)
    if category not in CATEGORY_INDEX:
        raise ValueError(f"unknown hull category: {category}")
    cat_idx = CATEGORY_INDEX[category]
    base_slots = base_hull_slots(category, owner_i)
    series = None
    if series_index is not None:
        if not 0 <= series_index < len(HULL_SERIES):
            raise ValueError(f"series_index must be 0..{len(HULL_SERIES)-1} or None")
        series = HULL_SERIES[series_index]

    # --- cost factor from missing/high base slots (CalculateGeneratedHullCost) ---
    factor = 1.0
    if 0 <= cat_idx <= 5:  # htRanger..htDiplomat
        for kind in range(2, 10):  # sskRadar..sskAfterburner
            c = base_slots[kind]
            if kind == 2 and c == 0:
                factor *= 0.7
            elif kind == 3 and c == 0:
                factor *= 0.9
            elif kind == 4 and c == 0:
                factor *= 0.7
            elif kind == 5 and c == 0:
                factor *= 0.6
            elif kind == 6 and c == 0:
                factor *= 0.7
            elif kind == 7:
                factor *= remap_clamped(c, 2, 5, 0.5, 1)
            elif kind == 8:
                factor *= remap_clamped(c, 0, 4, 0.7, 1)
            elif kind == 9 and c == 0:
                factor *= 0.85
        if factor < 0.2:
            factor = 0.2
    elif category == "Flagship":
        factor = 0.05

    def calc_cost(cap: int) -> int:
        return round_and_truncate_to_tens(
            remap_clamped(level, 1, 8, 1, 8) * 2000 * factor
            * (max(cap, 250) * 0.01 - 0.006)
            * (max(cap, 1000) * 0.002 - 0.001)
            * (max(cap, 2000) * 0.0005))

    weight = capacity
    cost = calc_cost(weight)
    while cost < 0:
        weight = abs(delphi_round(weight / 2))
        cost = calc_cost(weight)
    hull_points = weight

    # --- ApplySeriesSizeAndCost ---
    if series is not None:
        new_weight = delphi_round(weight / 100 * series["size_percent"])
        if new_weight < weight:
            new_weight = min(weight, max(250, new_weight))
        weight = new_weight
        hull_points = weight
        cost = round_and_truncate_to_tens(cost / 100 * series["cost_percent"])
        if cost < 0 or cost > 100000000:
            cost = 100000000

    # --- slots: base + series bonuses, clamped to [min, default] ---
    slots: dict[str, int] = {}
    series_bonus_by_kind = {
        0: 0, 1: 0, 2: series["radar"] if series else 0,
        3: series["scanner"] if series else 0, 4: series["droid"] if series else 0,
        5: series["hook"] if series else 0, 6: series["def"] if series else 0,
        7: series["weapon"] if series else 0, 8: series["artefact"] if series else 0,
        9: series["forsage"] if series else 0, 10: 0,
    }
    for kind, name in enumerate(SLOT_KINDS):
        v = base_slots[kind]
        if series is not None:
            v += series_bonus_by_kind.get(kind, 0)
            v = min(MAX_SLOTS[kind], max(MIN_SLOTS[kind], v))
        slots[name] = v

    # --- armor, mass, fragility ---
    lvl = HULL["levels"][level - 1]
    armor = lvl["armor"]
    mass = delphi_round(remap_clamped(level, 1, 8, weight * 0.6, weight * 0.8))

    frag_level = {
        "energy": lvl["fragility_energy"], "splinter": lvl["fragility_splinter"],
        "missile": lvl["fragility_missile"],
    }
    frag_owner = {
        "energy": HULL["fragility_by_owner"]["energy"][owner_i],
        "splinter": HULL["fragility_by_owner"]["splinter"][owner_i],
        "missile": HULL["fragility_by_owner"]["missile"][owner_i],
    }
    frag_type = HULL["fragility_by_ship_type"][cat_idx]
    fragility = {}
    for k in ("energy", "splinter", "missile"):
        f = frag_type * frag_level[k] * frag_owner[k]
        if pirate_built:
            f *= HULL["fragility_by_owner"][k][7]
        if series is not None:
            f *= series[f"fragility_{k}_percent"] / 100.0
        fragility[k] = f

    cat_info = HULL["hull_categories"].get(category, {})
    type_ru = lvl["type_ru"]
    type_en = lvl["type_en"]
    ship_ru = cat_info.get("ship_type_name_ru", category)
    ship_en = cat_info.get("ship_type_name_en", category)
    name_ru = HULL["name_template_ru"].replace("<Type>", type_ru).replace("<ShipType>", ship_ru)
    name_en = HULL["name_template_en"].replace("<Type>", type_en).replace("<ShipType>", ship_en)

    return {
        "kind": "hull", "name_ru": name_ru, "name_en": name_en,
        "category": category, "level": level, "owner": EQUIP["owner_names"][owner_i],
        "capacity_input": capacity, "capacity": hull_points, "mass": mass,
        "armor": armor, "cost": cost, "pirate_built": bool(pirate_built),
        "series_index": series_index,
        "series_name_ru": series["name_ru"] if series else "",
        "series_name_en": series["name_en"] if series else "",
        "slots": slots,
        "fragility_energy": fragility["energy"],
        "fragility_splinter": fragility["splinter"],
        "fragility_missile": fragility["missile"],
    }


# ---------------------------------------------------------------------------
# Output helpers
# ---------------------------------------------------------------------------

def write_csv(path: Path, rows: list[dict], cols: list[str]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)


def build_weapon_levels() -> list[dict]:
    rows = []
    for n in range(1, 19):
        cfg = WEAPON["weapons"][f"W{n:02d}"]
        avg_size = int_num(cfg["stats"]["AverageSize"])
        for level in range(1, 9):
            g = generate_weapon(n, avg_size, level, "People")
            rows.append({
                "n": n, "config_name": g["config_name"], "name_ru": g["name_ru"],
                "level": level, "letter": EQUIP["level_letters"][level - 1],
                "weight_reference": avg_size, "min_damage": g["min_damage"],
                "max_damage": g["max_damage"], "range": g["range"],
                "ammo_capacity": g["ammo_capacity"], "cost_reference": g["cost"],
                "availability": g["availability"],
            })
    return rows


def build_equipment_generated() -> list[dict]:
    rows = []
    for cls in ["engine", "fuel_tank", "radar", "scanner", "repair_robot", "cargo_hook", "def_generator"]:
        base = int(EQUIP["classes"][cls]["base_size"])
        for level in range(1, 9):
            g = generate_equipment(cls, base, level, "People")
            rows.append({
                "class": cls, "name_ru": g["name_ru"], "level": level,
                "letter": g["letter"], "weight_reference": base, "cost_reference": g["cost"],
                "stats": {k: v for k, v in g.items() if k not in {
                    "kind", "class", "config_name", "name_ru", "name_en", "level", "letter",
                    "weight", "owner", "cost"}},
            })
    return rows


def demo() -> None:
    print("=== equipment (weight=base size, owner=People) ===")
    for cls in ["engine", "fuel_tank", "radar", "scanner", "repair_robot", "cargo_hook", "def_generator"]:
        base = int(EQUIP["classes"][cls]["base_size"])
        g = generate_equipment(cls, base, 3, "People")
        print(f"{cls:14} L{g['level']} {g['name_ru']}: cost={g['cost']} " +
              ", ".join(f"{k}={v}" for k, v in g.items() if k in
                        ("speed", "jump", "capacity", "range", "scan_power", "repair_points",
                         "pickup_power", "min_pull_speed", "max_pull_speed", "damage_reduction_percent")))
    print("\n=== weapons (weight=AverageSize, owner=People) ===")
    for n in (1, 4, 10, 15, 18):
        g = generate_weapon(n, int_num(WEAPON["weapons"][f"W{n:02d}"]["stats"]["AverageSize"]), 5, "People")
        print(f"W{n:02d} L5 {g['name_ru']}: dmg={g['min_damage']}-{g['max_damage']} range={g['range']} "
              f"ammo={g['ammo_capacity']} cost={g['cost']}")
    print("\n=== hulls (capacity=500, level=5, owner=People, category=Ranger) ===")
    for s in (None, 0, 2):
        g = generate_hull(500, 5, "People", "Ranger", s)
        print(f"series={g['series_index']} {g['name_ru']} [{g['series_name_ru']}]: "
              f"cap={g['capacity']} mass={g['mass']} armor={g['armor']} cost={g['cost']} "
              f"weapon_slots={g['slots']['Weapon']} art_slots={g['slots']['Artefact']}")


def main() -> int:
    ap = argparse.ArgumentParser(description="Generate/reference SR HD item stats")
    ap.add_argument("--demo", action="store_true", help="print sample generated items")
    ap.add_argument("--write-tables", action="store_true", help="write weapon_levels.csv / equipment_generated.csv")
    args = ap.parse_args()
    if args.write_tables:
        write_csv(DATA / "weapon_levels.csv", build_weapon_levels(), [
            "n", "config_name", "name_ru", "level", "letter", "weight_reference",
            "min_damage", "max_damage", "range", "ammo_capacity", "cost_reference", "availability",
        ])
        write_csv(DATA / "equipment_generated.csv", build_equipment_generated(), [
            "class", "name_ru", "level", "letter", "weight_reference", "cost_reference", "stats",
        ])
        print("wrote weapon_levels.csv, equipment_generated.csv")
    if args.demo or not args.write_tables:
        demo()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
