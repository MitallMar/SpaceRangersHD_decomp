#!/usr/bin/env python3
"""Extract Space Rangers HD 2.1.2500a item catalogues from Lang.dat.

Read-only: decodes CFG/<lang>/Lang.dat, writes derived JSON/CSV. No game files
are copied. Usage:
    python extract_items.py [--game DIR] [--out DIR] [--source-decomp DIR]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
import sys
import zlib
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# .dat decoder (BlockPar container)
# ---------------------------------------------------------------------------

BLOCK_DAT_SEED_KEY = 0xB1E8C689
BLOCK_DAT_CRC_KEY1 = 0x7DB6C99D
BLOCK_DAT_CRC_KEY2 = 0xC83FCBF3


def xor_decrypt(buf: bytes, seed: int) -> bytes:
    state = seed if seed <= 0x7FFFFFFF else seed - 0x100000000
    out = bytearray(buf)
    for i in range(len(out)):
        state = 16807 * (state % 127773) - 2836 * (state // 127773)
        if state <= 0:
            state += 0x7FFFFFFF
        out[i] ^= (state - 1) & 0xFF
    return bytes(out)


def decode_dat(path: Path, seed_key: int = BLOCK_DAT_SEED_KEY) -> tuple[dict, bytes]:
    b = path.read_bytes()
    outer_size_raw, _outer_crc = struct.unpack_from("<II", b, 0)
    outer_size = outer_size_raw ^ (BLOCK_DAT_CRC_KEY1 ^ BLOCK_DAT_CRC_KEY2)
    crc, seed = struct.unpack_from("<Ii", b, 8)
    seed ^= seed_key
    dec = xor_decrypt(b[16:], seed)
    crc_ok = (zlib.crc32(dec) & 0xFFFFFFFF) == crc
    if dec[:4] != b"ZL01":
        raise ValueError(f"{path}: bad compression magic {dec[:4]!r}")
    declared = struct.unpack_from("<I", dec, 4)[0]
    raw = zlib.decompress(dec[8:])
    info = {
        "file": str(path),
        "size": len(b),
        "outer_size_matches": outer_size == len(b) - 8,
        "payload_crc_ok": crc_ok,
        "declared_uncompressed": declared,
        "uncompressed": len(raw),
    }
    return info, raw


class BlockReader:
    def __init__(self, data: bytes):
        self.data = data
        self.pos = 0

    def u8(self) -> int:
        v = self.data[self.pos]
        self.pos += 1
        return v

    def i32(self) -> int:
        v = struct.unpack_from("<i", self.data, self.pos)[0]
        self.pos += 4
        return v

    def wstrz(self) -> str:
        start = self.pos
        while self.pos + 1 < len(self.data):
            if self.data[self.pos] == 0 and self.data[self.pos + 1] == 0:
                s = self.data[start:self.pos].decode("utf-16-le", errors="replace")
                self.pos += 2
                return s
            self.pos += 2
        raise ValueError("unterminated UTF-16 string")

    def block(self) -> dict:
        sorted_index = bool(self.u8())
        count = self.i32()
        entries = []
        for _ in range(count):
            group_index = group_count = None
            if sorted_index:
                group_index = self.i32()
                group_count = self.i32()
            kind = self.u8()
            name = self.wstrz()
            if kind == 1:
                entries.append({"kind": "string", "name": name, "value": self.wstrz()})
            elif kind == 2:
                entries.append({"kind": "block", "name": name, "block": self.block()})
            else:
                entries.append({"kind": f"other:{kind}", "name": name})
        return {"entries": entries}


def block_to_simple(node: dict) -> dict:
    out: dict = {}
    for e in node["entries"]:
        if e["kind"] == "string":
            v = e["value"]
        elif e["kind"] == "block":
            v = block_to_simple(e["block"])
        else:
            v = None
        if e["name"] in out:
            if not isinstance(out[e["name"]], list):
                out[e["name"]] = [out[e["name"]]]
            out[e["name"]].append(v)
        else:
            out[e["name"]] = v
    return out


def load_lang(path: Path) -> tuple[dict, dict]:
    info, raw = decode_dat(path)
    tree = block_to_simple(BlockReader(raw).block())
    return info, tree


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def wr(x: Any) -> str:
    """JSON-ish representation for string cells (arrays/dicts kept readable)."""
    if isinstance(x, (dict, list)):
        return json.dumps(x, ensure_ascii=False)
    return "" if x is None else str(x)


def ints(s: str | None) -> list[int]:
    if not s:
        return []
    return [int(round(float(x.strip()))) for x in str(s).split(",") if x.strip()]


def floats(s: str | None) -> list[float]:
    if not s:
        return []
    return [float(x.strip()) for x in str(s).split(",") if x.strip()]


def parse_int(v: Any, default: int | None = 0) -> int | None:
    if v is None or v == "":
        return default
    return int(round(float(str(v).strip())))


def parse_float(v: Any, default: float | None = 0.0) -> float | None:
    if v is None or v == "":
        return default
    return float(str(v).strip())


def write_csv(path: Path, rows: list[dict], cols: list[str]) -> None:
    def esc(v: Any) -> str:
        if v is None:
            return ""
        s = v if isinstance(v, str) else json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else str(v)
        return '"' + s.replace('"', '""') + '"' if any(c in s for c in ',"\r\n') else s

    path.write_text("\ufeff" + ",".join(cols) + "\n" + "\n".join(",".join(esc(r.get(c)) for c in cols) for r in rows) + "\n", encoding="utf-8")


def text_of(v: Any) -> str:
    if isinstance(v, list):
        return "\n".join(str(x) for x in v)
    return "" if v is None else str(v)


# ---------------------------------------------------------------------------
# Item type enumerations (from aConst.pas)
# ---------------------------------------------------------------------------

GOOD_KEYS = ["Food", "Medicine", "Technics", "Luxury", "Minerals", "Alcohol", "Arms", "Narcotics"]
ARTIFACT_KEYS = [
    "ArtHull", "ArtFuel", "ArtSpeed", "ArtPower", "ArtRadar", "ArtScaner", "ArtDroid",
    "ArtNano", "ArtHook", "ArtDef", "ArtAnalyzer", "ArtMiniExpl", "ArtAntigrav",
    "ArtTransmitter", "ArtBomb", "ArtTranclucator", "ArtDefToEnergy", "ArtEnergyPulse",
    "ArtEnergyDef", "ArtSplinter", "ArtDecelerate", "ArtMissileDef", "ArtForsage",
    "ArtWeaponToSpeed", "ArtGiperJump", "ArtBlackHole", "ArtDefToArms1", "ArtDefToArms2",
    "ArtArtefactor", "ArtBio", "ArtPDTurret", "ArtFastRacks",
]
WEAPON_KEYS = [f"W{i:02d}" for i in range(1, 19)]
ENUM_NAMES = (
    ["t_Food", "t_Medicine", "t_Technics", "t_Luxury", "t_Minerals", "t_Alcohol", "t_Arms", "t_Narcotics"]
    + ["t_Artefact", "t_Artefact2"]
    + ["t_ArtefactHull", "t_ArtefactFuel", "t_ArtefactSpeed", "t_ArtefactPower", "t_ArtefactRadar",
       "t_ArtefactScaner", "t_ArtefactDroid", "t_ArtefactNano", "t_ArtefactHook", "t_ArtefactDef",
       "t_ArtefactAnalyzer", "t_ArtefactMiniExpl", "t_ArtefactAntigrav", "t_ArtefactTransmitter",
       "t_ArtefactBomb", "t_ArtefactTranclucator", "t_ArtDefToEnergy", "t_ArtEnergyPulse",
       "t_ArtEnergyDef", "t_ArtSplinter", "t_ArtDecelerate", "t_ArtMissileDef", "t_ArtForsage",
       "t_ArtWeaponToSpeed", "t_ArtGiperJump", "t_ArtBlackHole", "t_ArtDefToArms1",
       "t_ArtDefToArms2", "t_ArtArtefactor", "t_ArtBio", "t_ArtPDTurret", "t_ArtFastRacks"]
    + ["t_Hull", "t_FuelTanks", "t_Engine", "t_Radar", "t_Scaner", "t_RepairRobot", "t_CargoHook",
       "t_DefGenerator"]
    + [f"t_Weapon{i}" for i in range(1, 19)]
    + ["t_CustomWeapon", "t_Protoplasm", "t_UselessItem", "t_MicroModule", "t_Cistern",
       "t_Satellite", "t_TreasureMap", "t_UselessCountableItem"]
)
CONFIG_NAMES = (
    GOOD_KEYS + ["Artefact", "Artefact2"] + ARTIFACT_KEYS
    + ["Hull", "FuelTanks", "Engine", "Radar", "Scaner", "RepairRobot", "CargoHook", "DefGenerator"]
    + WEAPON_KEYS
    + ["CustomWeapon", "Protoplasm", "UselessItem", "Nod", "Cistern", "Satellite", "TreasureMap",
       "UselessCountableItem"]
)
assert len(ENUM_NAMES) == len(CONFIG_NAMES) == 76

ARTIFACT_TYPE_INDEX = {k: 10 + i for i, k in enumerate(ARTIFACT_KEYS)}

HULL_CATEGORIES = [
    ("Ranger", 0, "рейнджера"), ("Warrior", 1, "воина"), ("Pirate", 2, "пирата"),
    ("Transport", 3, "транспорта"), ("Liner", 4, "лайнера"), ("Diplomat", 5, "дипломата"),
    ("Kling", 6, "доминатора"), ("Tranclucator", 7, "транклокатора"),
    ("Station", 8, "станции"), ("Special", 9, "спецкорпус"), ("Flagship", 10, "флагмана"),
]
OWNER_NAMES = ["Maloc", "Peleng", "People", "Fei", "Gaal", "Kling", "None", "PirateClan"]
OWNER_FUEL_FACTORS = [0.7, 0.9, 1.0, 1.15, 1.3, 1.0, 1.0, 0.8]
EQUIPMENT_SIZE_FACTORS = [2.0, 1.5, 1.0, 0.7, 0.5]  # indices 1..5
WEAPON_RANGE_LEVEL_FACTORS = [0.9, 0.95, 0.95, 1.0, 1.0, 1.05, 1.05, 1.1]
LEVEL_LETTERS = list("ABCDEFGH")

EQUIPMENT_CLASSES = [
    ("engine", "Engine", "Двигатель", "t_Engine", 44, "speed"),
    ("fuel_tank", "FuelTanks", "Топливный бак", "t_FuelTanks", 43, "capacity"),
    ("radar", "Radar", "Радар", "t_Radar", 45, "range"),
    ("scanner", "Scaner", "Сканер", "t_Scaner", 46, "scan_power"),
    ("repair_robot", "RepairRobot", "Дроид", "t_RepairRobot", 47, "repair_points"),
    ("cargo_hook", "CargoHook", "Захват", "t_CargoHook", 48, "pickup_power"),
    ("def_generator", "DefGenerator", "Генератор защиты", "t_DefGenerator", 49, "damage_reduction_percent"),
]

# ---------------------------------------------------------------------------
# Hull slot tables from aConst.pas
# ---------------------------------------------------------------------------

def parse_hull_slots(source: Path) -> dict:
    src = source.read_text(encoding="utf-8", errors="replace")

    def matrix(name: str) -> list[list[int]]:
        m = re.search(rf"{name}\s*:\s*array\[0\.\.(\d+)\]\s+of\s+array\[0\.\.(\d+)\]\s+of\s+Integer\s*=\s*\((.*?)\);", src, re.S)
        if not m:
            raise ValueError(f"array {name} not found")
        rows = []
        for row in re.findall(r"\(([^()]*)\)", m.group(3)):
            vals = [int(x) for x in re.findall(r"-?\d+", row)]
            if vals:
                rows.append(vals)
        return rows

    def vector(name: str) -> list[int]:
        m = re.search(rf"{name}\s*:\s*array\[0\.\.(\d+)\]\s+of\s+Integer\s*=\s*\((.*?)\);", src, re.S)
        if not m:
            raise ValueError(f"array {name} not found")
        return [int(x) for x in re.findall(r"-?\d+", m.group(2))]

    def const_vector(name: str) -> list[int]:
        m = re.search(rf"{name}\s*:\s*array\[0\.\.(\d+)\]\s+of\s+Integer\s*=\s*\((.*?)\);", src, re.S)
        if not m:
            raise ValueError(f"array {name} not found")
        return [int(x) for x in re.findall(r"-?\d+", m.group(2))]

    return {
        "slot_kinds": ["FuelTanks", "Engine", "Radar", "Scanner", "RepairRobot", "CargoHook",
                       "DefGenerator", "Weapon", "Artefact", "Afterburner", "Unsupported"],
        "hull_categories": {str(idx): key for key, idx, _ in HULL_CATEGORIES},
        "tables": {
            "Ranger": matrix("RangerHullSlots"),
            "Warrior": matrix("WarriorHullSlots"),
            "Pirate": matrix("PirateHullSlots"),
            "Transport": matrix("TransportHullSlots"),
            "Liner": matrix("LinerHullSlots"),
            "Diplomat": matrix("DiplomatHullSlots"),
            "Tranclucator": [vector("TranclucatorHullSlots")],
            "Station": matrix("StationHullSlots"),
            "Dominator": matrix("DominatorHullSlots"),
            "Special": [vector("HullType9Slots")],
            "Flagship": [vector("HullType10Slots")],
        },
        "default_hull_slot_counts": const_vector("DefaultHullSlotCounts"),
        "minimum_hull_slot_counts": const_vector("MinimumHullSlotCounts"),
        "hull_slot_bonus_kinds": [
            "bonNull", "bonNull", "bonSlotRadar", "bonSlotScaner", "bonSlotDroid", "bonSlotHook",
            "bonSlotDef", "bonSlotWeapon", "bonSlotArt", "bonSlotForsage", "bonNull"],
    }


# ---------------------------------------------------------------------------
# Main extraction
# ---------------------------------------------------------------------------

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--game", default=r"C:\Deepseek\sr_hd_ref\game")
    ap.add_argument("--out", default=r"C:\Deepseek\sr_hd_ref\items_export")
    ap.add_argument("--source-decomp", default=r"C:\Deepseek\sr_hd_ref\decomp")
    args = ap.parse_args()
    game = Path(args.game)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    ru_info, ru = load_lang(game / "CFG" / "Rus" / "Lang.dat")
    en_info, en = load_lang(game / "CFG" / "Eng" / "Lang.dat")
    for info, rel in ((ru_info, "CFG/Rus/Lang.dat"), (en_info, "CFG/Eng/Lang.dat")):
        info["sha256"] = hashlib.sha256((game / rel).read_bytes()).hexdigest()
    items_ru, items_en = ru["Items"], en["Items"]

    # ---------------- item types ----------------
    goods_ru, goods_en = items_ru["Goods"], items_en["Goods"]
    artifact_raw = ru.get("Artefacts", {})
    artifact_en = en.get("Artefacts", {})
    weapon_names_ru = items_ru["Weapon"]["Name"]
    weapon_names_en = items_en["Weapon"]["Name"]
    full_names_ru = {
        "Hull": "Корпус", "FuelTanks": "Топливный бак", "Engine": "Двигатель", "Radar": "Радар",
        "Scaner": "Сканер", "RepairRobot": "Дроид", "CargoHook": "Захват",
        "DefGenerator": "Генератор защиты", "MicroModule": "Микромодуль", "Cistern": "Цистерна",
        "Satellite": "Зонд", "TreasureMap": "Карта сокровищ", "Nod": "Ноды",
        "UselessItem": "Бесполезный предмет", "UselessCountableItem": "Счётный бесполезный предмет",
        "CustomWeapon": "Пользовательское оружие", "Protoplasm": "Протоплазма",
    }
    item_type_rows = []
    for idx, enum_name in enumerate(ENUM_NAMES):
        cfg_name = CONFIG_NAMES[idx]
        if idx < 8:
            label = goods_ru["Name"].get(str(idx + 1), "")
            label_en = goods_en["Name"].get(str(idx + 1), "")
            category = "goods"
            in_scope = False
        elif 10 <= idx <= 41:
            a = artifact_raw.get(cfg_name, {})
            label = a.get("Name", "") if isinstance(a, dict) else ""
            label_en = artifact_en.get(cfg_name, {}).get("Name", "") if isinstance(artifact_en.get(cfg_name, {}), dict) else ""
            category = "artifact"
            in_scope = True
        elif idx in (8, 9):
            label, label_en, category, in_scope = "Артефакт (служебный)", "Artifact (service)", "artifact", False
        elif 42 <= idx <= 49:
            label = full_names_ru.get(cfg_name, cfg_name)
            label_en = cfg_name
            category = "hull" if idx == 42 else "equipment"
            in_scope = True
        elif 50 <= idx <= 67:
            n = idx - 49
            label = weapon_names_ru.get(str(n), "")
            label_en = weapon_names_en.get(str(n), "")
            category = "weapon"
            in_scope = True
        elif idx == 71:
            label, label_en, category, in_scope = "Микромодуль", "Micromodule", "micromodule", True
        else:
            label = full_names_ru.get(enum_name.replace("t_", ""), "")
            if idx == 69:
                label, label_en = "Протоплазма", "Protoplasm"
            elif idx == 70:
                label, label_en = "Бесполезный предмет", "Useless item"
            elif idx == 72:
                label, label_en = "Цистерна", "Cistern"
            elif idx == 73:
                label, label_en = "Зонд", "Satellite"
            elif idx == 74:
                label, label_en = "Карта сокровищ", "Treasure map"
            elif idx == 75:
                label, label_en = "Счётный бесполезный предмет", "Useless countable item"
            elif idx == 68:
                label, label_en = "Пользовательское оружие", "Custom weapon"
            category = "other"
            in_scope = False
        note = ""
        if idx == 71:
            note = "enum t_MicroModule; ItemTypeNames[71] == 'Nod' (legacy config-name mismatch)"
        if idx in (8, 9):
            note = "no Artefacts.<key> definition found in build"
        item_type_rows.append({
            "index": idx, "enum_name": enum_name, "config_name": cfg_name, "category": category,
            "label_ru": label, "label_en": label_en, "in_scope": int(in_scope), "note": note,
        })
    write_csv(out / "item_types.csv", item_type_rows,
              ["index", "enum_name", "config_name", "category", "label_ru", "label_en", "in_scope", "note"])

    # ---------------- hull series (Lang.dat / HullType) ----------------
    hull_series_ru = ru["HullType"]
    hull_series_en = en["HullType"]
    series_rows = []
    series_index = 0
    for key, raw in hull_series_ru.items():
        if not isinstance(raw, dict):
            continue
        is_oldfag = key == "HullOldfag"
        sort_key = int("".join(re.findall(r"\d+", key)) or 0)
        en_raw = hull_series_en.get(key, {}) if isinstance(hull_series_en.get(key, {}), dict) else {}
        row = {
            "series_index": None if is_oldfag else series_index,
            "key": key,
            "sort_key": sort_key,
            "is_hull_oldfag": int(is_oldfag),
            "name_ru": raw.get("Name", ""),
            "name_en": en_raw.get("Name", ""),
            "text_ru": raw.get("Text", ""),
            "text_en": en_raw.get("Text", ""),
            "race_raw": raw.get("Race", ""),
            "ship_type_raw": raw.get("ShipType", ""),
            "radar": parse_int(raw.get("Radar"), 0),
            "scanner": parse_int(raw.get("Scaner"), 0),
            "droid": parse_int(raw.get("Droid"), 0),
            "hook": parse_int(raw.get("Hook"), 0),
            "def": parse_int(raw.get("Def"), 0),
            "weapon": parse_int(raw.get("Weapon"), 0),
            "artefact": parse_int(raw.get("Artefact"), 0),
            "forsage": parse_int(raw.get("Forsage"), 0),
            "size_percent": parse_int(raw.get("Size"), 100),
            "cost_percent": parse_int(raw.get("Cost"), 100),
            "fragility_percent": parse_int(raw.get("Fragility"), 100),
            "fragility_energy_percent": parse_int(raw.get("FragilityEnergy"), parse_int(raw.get("Fragility"), 100)),
            "fragility_splinter_percent": parse_int(raw.get("FragilitySplinter"), parse_int(raw.get("Fragility"), 100)),
            "fragility_missile_percent": parse_int(raw.get("FragilityMissile"), parse_int(raw.get("Fragility"), 100)),
            "year": parse_int(raw.get("Year"), 0),
            "probability": parse_int(raw.get("Probability"), 1),
        }
        race_raw = str(raw.get("Race", "")).strip()
        ships_raw = str(raw.get("ShipType", "")).strip()
        row["allowed_owners"] = "Maloc,Peleng,People,Fei,Gaal" if race_raw in ("", "Any") else race_raw
        row["allowed_ship_types"] = "Ranger,Warrior,Pirate,Transport,Liner,Diplomat" if ships_raw in ("", "Any") else ships_raw
        series_rows.append(row)
        if not is_oldfag:
            series_index += 1
    series_rows.sort(key=lambda r: (r["is_hull_oldfag"], r["sort_key"]))
    # Recompute series indices after sort (HullOldfag kept at the end).
    si = 0
    for r in series_rows:
        if r["is_hull_oldfag"]:
            r["series_index"] = None
        else:
            r["series_index"] = si
            si += 1
    write_csv(out / "hull_series.csv", series_rows, [
        "series_index", "key", "sort_key", "name_ru", "name_en", "race_raw", "ship_type_raw",
        "allowed_owners", "allowed_ship_types",
        "radar", "scanner", "droid", "hook", "def", "weapon", "artefact", "forsage",
        "size_percent", "cost_percent", "fragility_percent", "fragility_energy_percent",
        "fragility_splinter_percent", "fragility_missile_percent", "year", "probability",
        "is_hull_oldfag", "text_ru", "text_en",
    ])

    # ---------------- hull config + names + levels ----------------
    hull_cfg_ru, hull_cfg_en = items_ru["Hull"], items_en["Hull"]
    hull_categories = {
        key: {"index": idx, "ship_type_name_ru": hull_cfg_ru["ShipType"].get(key, ""),
              "ship_type_name_en": hull_cfg_en["ShipType"].get(key, "")}
        for key, idx, _ in HULL_CATEGORIES if key in hull_cfg_ru["ShipType"]
    }
    hull_type_names_ru = hull_cfg_ru["Type"]
    hull_type_names_en = hull_cfg_en["Type"]
    hull_levels = []
    for level in range(1, 9):
        hull_levels.append({
            "level": level,
            "letter": LEVEL_LETTERS[level - 1],
            "type_ru": hull_type_names_ru[str(level)],
            "type_en": hull_type_names_en[str(level)],
            "armor": parse_int(floats(hull_cfg_ru["mAlloy"])[level - 1]),
            "fragility_energy": floats(hull_cfg_ru["mFragilityByLevelEnergy"])[level - 1],
            "fragility_splinter": floats(hull_cfg_ru["mFragilityByLevelSplinter"])[level - 1],
            "fragility_missile": floats(hull_cfg_ru["mFragilityByLevelMissile"])[level - 1],
            "mass_factor_min": 0.6,
            "mass_factor_max": 0.8,
        })
    hull_name_rows = []
    for level in range(1, 9):
        for key, idx, _ in HULL_CATEGORIES:
            if key not in hull_cfg_ru["ShipType"]:
                continue
            ru_type = hull_type_names_ru[str(level)]
            en_type = hull_type_names_en[str(level)]
            ru_ship = hull_cfg_ru["ShipType"][key]
            en_ship = hull_cfg_en["ShipType"][key]
            full_ru = hull_cfg_ru["Name"].replace("<Type>", ru_type).replace("<ShipType>", ru_ship)
            full_en = hull_cfg_en["Name"].replace("<Type>", en_type).replace("<ShipType>", en_ship)
            hull_name_rows.append({
                "level": level, "letter": LEVEL_LETTERS[level - 1], "hull_category": key,
                "hull_category_index": idx, "type_ru": ru_type, "ship_type_ru": ru_ship,
                "full_name_ru": full_ru, "type_en": en_type, "ship_type_en": en_ship,
                "full_name_en": full_en,
            })
    write_csv(out / "hull_names.csv", hull_name_rows, [
        "level", "letter", "hull_category", "hull_category_index", "type_ru", "ship_type_ru",
        "full_name_ru", "type_en", "ship_type_en", "full_name_en",
    ])

    hull_slots = parse_hull_slots(Path(args.source_decomp) / "source" / "game" / "aConst.pas")
    hull_config = {
        "source": {"ru": ru_info, "en": en_info},
        "base_size": parse_int(hull_cfg_ru["AverageSize"]),
        "name_template_ru": hull_cfg_ru.get("Name", ""),
        "name_template_en": hull_cfg_en.get("Name", ""),
        "short_name_ru": hull_cfg_ru.get("ShortName", ""),
        "levels": hull_levels,
        "fragility_by_owner": {
            "energy": floats(hull_cfg_ru["mFragilityByOwnerEnergy"]),
            "splinter": floats(hull_cfg_ru["mFragilityByOwnerSplinter"]),
            "missile": floats(hull_cfg_ru["mFragilityByOwnerMissile"]),
        },
        "fragility_by_ship_type": floats(hull_cfg_ru["mFragilityByShipType"]),
        "hull_categories": hull_categories,
        "hull_slot_tables": hull_slots,
        "cost_formula": "RoundAndTruncateToTens(RemapClamped(level,1,8,1,8) * 2000 * slotFactor * (max(cap,250)*0.01-0.006) * (max(cap,1000)*0.002-0.001) * (max(cap,2000)*0.0005))",
        "mass_formula": "Round(RemapClamped(level,1,8,weight*0.6,weight*0.8))",
        "series_apply_formula": "newWeight=Round(weight/100*SizePercent); if newWeight<weight then newWeight=min(weight,max(250,newWeight)); cost=RoundAndTruncateToTens(cost/100*CostPercent)",
        "owner_fuel_factors": dict(zip(OWNER_NAMES, OWNER_FUEL_FACTORS)),
    }
    (out / "hull_config.json").write_text(json.dumps(hull_config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (out / "hull_slots.json").write_text(json.dumps(hull_slots, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # ---------------- equipment configs ----------------
    equip_config = {
        "equipment_size_factors": EQUIPMENT_SIZE_FACTORS,
        "equipment_size_factor_note": "indices 1..5; typical generated Weight = round(base_size * factor), often 0.5x..2.0x base",
        "level_letters": LEVEL_LETTERS,
        "owner_names": OWNER_NAMES,
        "owner_fuel_factors": dict(zip(OWNER_NAMES, OWNER_FUEL_FACTORS)),
        "classes": {},
    }
    equipment_level_rows = []
    for cls, cfg_name, label, enum_name, type_idx, primary in EQUIPMENT_CLASSES:
        raw = items_ru[cfg_name]
        raw_en = items_en[cfg_name]
        types_ru = raw["Type"]
        types_en = raw_en["Type"]
        arrays = {k: v for k, v in raw.items() if isinstance(v, str) and (k.startswith("m") or k == "ForsageCoef")}
        parsed_arrays = {}
        for k, v in arrays.items():
            if k == "ForsageCoef":
                parsed_arrays[k] = parse_float(v)
            elif "," in v:
                parsed_arrays[k] = floats(v)
            else:
                parsed_arrays[k] = parse_float(v) if "." in v else parse_int(v)
        cls_cfg = {
            "label_ru": label, "label_en": cfg_name, "item_type_index": type_idx,
            "item_type_enum": enum_name, "base_size": parse_int(raw["AverageSize"]),
            "name_template_ru": raw.get("Name", ""), "name_template_en": raw_en.get("Name", ""),
            "short_name_ru": raw.get("ShortName", ""), "text_ru": text_of(raw.get("Text")),
            "types_ru": types_ru, "types_en": types_en, "arrays": parsed_arrays,
            "arrays_raw": arrays,
        }
        equip_config["classes"][cls] = cls_cfg
        for level in range(1, 9):
            ru_type, en_type = types_ru[str(level)], types_en[str(level)]
            full_ru = raw["Name"].replace("<Type>", ru_type)
            full_en = raw_en["Name"].replace("<Type>", en_type)
            extra: dict[str, Any] = {}
            primary_name = primary
            primary_value: Any = None
            if cls == "engine":
                primary_value = int(round(parsed_arrays["mSpeed"][level - 1]))
                extra = {"jump": int(round(parsed_arrays["mJump"][level - 1])), "speed": primary_value,
                         "afterburner_coefficient": parsed_arrays.get("ForsageCoef")}
            elif cls == "fuel_tank":
                primary_name = "capacity_base"
                primary_value = int(round(parsed_arrays["mCapacity"][level - 1]))
                extra = {"base_capacity": primary_value,
                         "capacity_at_base_weight_40": int(round(primary_value + 20)),
                         "capacity_formula": "Round(weight/40*20 + mCapacity[level])"}
            elif cls == "radar":
                primary_value = int(round(parsed_arrays["mRadius"][level - 1]))
                extra = {"range": primary_value}
            elif cls == "scanner":
                defs = parsed_arrays.get("mDef") or equip_config["classes"].get("def_generator", {}).get("arrays", {}).get("mDef", [])
                # DefGenerator is parsed in a later iteration for classes list; ensure it is available.
                dg_raw = items_ru["DefGenerator"]
                mdef = floats(dg_raw["mDef"])
                primary_value = int(round((1 - (1 - mdef[level - 1])) * 100)) + 1
                extra = {"scan_power": primary_value, "formula": "Round((1 - DefGeneratorLevelFactors[level])*100) + 1; DefGeneratorLevelFactors[level] = 1 - mDef[level]",
                         "def_generator_mdef_at_level": mdef[level - 1]}
            elif cls == "repair_robot":
                primary_value = int(round(parsed_arrays["mRepair"][level - 1]))
                extra = {"repair_points": primary_value}
            elif cls == "cargo_hook":
                primary_value = int(round(parsed_arrays["mMass"][level - 1]))
                extra = {"pickup_power": primary_value, "range": int(round(parsed_arrays["mRadius"][level - 1])),
                         "min_pull_speed": parsed_arrays["mSpeedFar"][level - 1],
                         "max_pull_speed": parsed_arrays["mSpeedClose"][level - 1]}
            elif cls == "def_generator":
                mdef = parsed_arrays["mDef"][level - 1]
                primary_value = int(round(mdef * 100))
                extra = {"damage_reduction_percent": primary_value, "damage_factor": 1 - mdef, "mDef": mdef}
            equipment_level_rows.append({
                "class": cls, "config_name": cfg_name, "item_type_index": type_idx, "level": level,
                "letter": LEVEL_LETTERS[level - 1], "type_ru": ru_type, "type_en": en_type,
                "full_name_ru": full_ru, "full_name_en": full_en,
                "primary_stat": primary_name, "primary_value": primary_value,
                "base_size": cls_cfg["base_size"], "extra": extra,
            })
    write_csv(out / "equipment_levels.csv", equipment_level_rows, [
        "class", "config_name", "item_type_index", "level", "letter", "type_ru", "type_en",
        "full_name_ru", "full_name_en", "primary_stat", "primary_value", "base_size", "extra",
    ])
    equip_config["cost_formulas"] = {
        "engine": "RoundAndTruncateToTens(RemapClamped(EngineBaseSize/Weight,0.5,2,1,2) * (Level*Level) * 500 * OwnerInfo[Owner].FuelPriceFactor)",
        "fuel_tank": "RoundAndTruncateToTens(Weight/FuelTanksBaseSize * (Level*Level) * 500 * OwnerInfo[Owner].FuelPriceFactor)",
        "radar": "RoundAndTruncateToTens(RemapClamped(RadarBaseSize/Weight,0.5,2,1,2) * (Level*Level) * 500 * OwnerInfo[Owner].FuelPriceFactor)",
        "scanner": "RoundAndTruncateToTens(RemapClamped(ScannerBaseSize/Weight,0.5,2,1,2) * (Level*Level) * 500 * OwnerInfo[Owner].FuelPriceFactor)",
        "repair_robot": "RoundAndTruncateToTens(RemapClamped(RepairRobotBaseSize/Weight,0.5,2,1,2) * (Level*Level) * 500 * OwnerInfo[Owner].FuelPriceFactor)",
        "cargo_hook": "RoundAndTruncateToTens(RemapClamped(CargoHookBaseSize/Weight,0.5,2,1,2) * (Level*Level) * 500 * OwnerInfo[Owner].FuelPriceFactor)",
        "def_generator": "RoundAndTruncateToTens(RemapClamped(DefGeneratorBaseSize/Weight,0.5,2,1,2) * (Level*Level) * 500 * OwnerInfo[Owner].FuelPriceFactor)",
        "weapon": "RoundAndTruncateToTens(RemapClamped(Weapon.AverageSize/Weight,0.5,2,1,2) * RemapClamped(Level,1,8,1,4) * Weapon.CostFactor * 250 * OwnerInfo[Owner].FuelPriceFactor)",
    }
    (out / "equipment_config.json").write_text(json.dumps(equip_config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # ---------------- weapons ----------------
    weapon_stats = items_ru["Weapon"]["Stats"]
    weapon_texts = items_ru["Weapon"]["Text"]
    weapon_texts_en = items_en["Weapon"]["Text"]
    availability_by_n = {13: "waNotSoldAndNodeRepair", 14: "waNotSoldAndNodeRepair",
                         15: "waNotSoldAndNodeRepair", 16: "waPirateOnly", 17: "waPirateOnly",
                         18: "waPirateOnly"}
    invention_by_n = {1: 8, 2: 9, 3: 10, 4: 11, 5: 12, 6: 13, 7: 14, 8: 15, 9: 16, 10: 17,
                      11: 18, 12: 19, 13: 19, 14: 19, 15: 19, 16: 16, 17: 10, 18: 11}
    weapon_rows = []
    weapon_config = {
        "range_level_factors": WEAPON_RANGE_LEVEL_FACTORS,
        "damage_scale_by_level_source": "Items.Weapon.Stats.<n>.mWeaponDamage (per weapon, 8 values)",
        "ammo_capacity_formula": "if ShotType in [Torpedo, Missile, Rocket]: TechLevel*5+25",
        "cost_formula": "RoundAndTruncateToTens(RemapClamped(weapon.AverageSize/Weight,0.5,2,1,2) * RemapClamped(Level,1,8,1,4) * kCost * 250 * OwnerInfo[Owner].FuelPriceFactor)",
        "availability_by_n": availability_by_n,
        "weapons": {},
    }
    for n in range(1, 19):
        st = weapon_stats[str(n)]
        name_ru = weapon_names_ru[str(n)]
        name_en = weapon_names_en[str(n)]
        desc = text_of(weapon_texts.get(str(n), ""))
        desc_en = text_of(weapon_texts_en.get(str(n), ""))
        cfg = f"W{n:02d}"
        row = {
            "n": n, "item_type_index": 49 + n, "config_name": cfg, "name_ru": name_ru,
            "name_en": name_en, "base_tech_level": parse_int(st.get("TechLevel")),
            "cost_factor": parse_float(st.get("kCost")),
            "min_damage": parse_int(st.get("MinDamage")), "max_damage": parse_int(st.get("MaxDamage")),
            "average_size": parse_int(st.get("AverageSize")),
            "average_range": parse_int(st.get("AverageRadius")),
            "shot_speed_percent": parse_int(st.get("Speed")),
            "mining_factor": parse_float(st.get("MiningFactor")),
            "damage_set": st.get("DamageSet", ""), "shot_type": st.get("ShotType", ""),
            "shot_count": parse_int("".join(re.findall(r"\d+", st.get("ShotType", ""))), 1),
            "attack_count": parse_int(st.get("AttackCount"), 1),
            "secondary_damage_radius": parse_int(st.get("SecondaryDamageRadius"), None),
            "ammo_capacity_formula": "TechLevel*5+25" if any(x in st.get("ShotType", "") for x in ("Torpedo", "Missile", "Rocket")) else "",
            "damage_scale_by_level": st.get("mWeaponDamage", ""),
            "availability": availability_by_n.get(n, "waFree"),
            "invention_index": invention_by_n[n],
            "description_ru": desc, "description_en": desc_en,
            "extra": {k: v for k, v in st.items() if k not in {
                "TechLevel", "kCost", "MinDamage", "MaxDamage", "AverageSize", "AverageRadius",
                "Speed", "MiningFactor", "DamageSet", "ShotType", "AttackCount",
                "SecondaryDamageRadius", "mWeaponDamage"}},
        }
        weapon_rows.append(row)
        weapon_config["weapons"][cfg] = {
            "n": n, "item_type_index": 49 + n, "name_ru": name_ru, "name_en": name_en,
            "stats": {k: parse_float(v) if k in ("kCost",) else v for k, v in st.items()},
            "availability": row["availability"],
        }
    write_csv(out / "weapons.csv", weapon_rows, [
        "n", "item_type_index", "config_name", "name_ru", "name_en", "base_tech_level", "cost_factor",
        "min_damage", "max_damage", "average_size", "average_range", "shot_speed_percent",
        "mining_factor", "damage_set", "shot_type", "shot_count", "attack_count",
        "secondary_damage_radius", "ammo_capacity_formula", "damage_scale_by_level", "availability",
        "invention_index", "description_ru", "description_en", "extra",
    ])
    (out / "weapon_config.json").write_text(json.dumps(weapon_config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # ---------------- micromodules ----------------
    mm_ru, mm_en = ru["MicroModuls"], en["MicroModuls"]
    meta_keys = [k for k, v in mm_ru.items() if not isinstance(v, dict) or "Name" not in v or "Equipments" not in v]
    mm_rows = []
    mm_keys: set[str] = set()
    mm_meta = {k: mm_ru[k] for k in meta_keys}
    for key, raw in mm_ru.items():
        if key in meta_keys:
            continue
        for k in raw:
            mm_keys.add(k)
    bon_keys = sorted(k for k in mm_keys if k.startswith("bon"))
    standard_keys = [
        "index", "name_ru", "name_en", "equipments", "owner", "priority", "cost_percent",
        "size_percent", "fragility_percent", "special", "kind_graph", "ruins", "level_hint",
        "custom_tag", "on_planets", "shot_visual", "weapon_mods", "hull_graph_size",
        "block_mm", "block_imp", "racial_restriction", "separated_numbers", "name_prefix",
        "color", "text_replace", "custom_faction", "text_ru",
    ]
    for key, raw in mm_ru.items():
        if key in meta_keys:
            continue
        en_raw = mm_en.get(key, {}) if isinstance(mm_en.get(key, {}), dict) else {}
        text_ru = text_of(raw.get("Text"))
        m = re.search(r"Микромодуль\s+(первого|второго|третьего)\s+уровня", text_ru, re.I)
        lvl = {"первого": 1, "второго": 2, "третьего": 3}.get(m.group(1).lower()) if m else None
        row: dict[str, Any] = {
            "index": key,
            "name_ru": raw.get("Name", ""),
            "name_en": en_raw.get("Name", ""),
            "equipments": raw.get("Equipments", ""),
            "owner": raw.get("Owner", ""),
            "priority": parse_int(raw.get("Priority"), 100),
            "cost_percent": parse_int(raw.get("Cost"), 100),
            "size_percent": parse_int(raw.get("Size"), 100),
            "fragility_percent": parse_int(raw.get("Fragility"), 100),
            "special": parse_int(raw.get("Special"), 0),
            "kind_graph": raw.get("KindGraph", ""),
            "ruins": raw.get("Ruins", ""),
            "level_hint": lvl,
            "custom_tag": raw.get("CustomTag", ""),
            "on_planets": raw.get("OnPlanets", ""),
            "shot_visual": raw.get("ShotVisual", ""),
            "weapon_mods": raw.get("WeaponMods", ""),
            "hull_graph_size": raw.get("HullGraphSize", ""),
            "block_mm": raw.get("BlockMM", ""),
            "block_imp": raw.get("BlockImp", ""),
            "racial_restriction": raw.get("RacialRestriction", ""),
            "separated_numbers": raw.get("SeparatedNumbers", ""),
            "name_prefix": raw.get("NamePrefix", ""),
            "color": raw.get("Color", ""),
            "text_replace": raw.get("TextReplace", ""),
            "custom_faction": raw.get("CustomFaction", ""),
            "text_ru": text_ru,
        }
        for k in bon_keys:
            row[k] = raw.get(k, "")
        mm_rows.append(row)
    # Sort numerically by block key where possible, otherwise lexicographically.
    mm_rows.sort(key=lambda r: (0, int(r["index"])) if str(r["index"]).isdigit() else (1, str(r["index"])))
    mm_cols = standard_keys + bon_keys
    for r in mm_rows:
        for c in standard_keys:
            r.setdefault(c, "")
    write_csv(out / "micromodules.csv", mm_rows, mm_cols)
    (out / "micromodule_meta.json").write_text(json.dumps({
        "config_entry_count": len(mm_ru), "item_count": len(mm_rows),
        "metadata_entries": mm_meta,
        "defaults": {"priority": 100, "cost_percent": 100, "size_percent": 100, "fragility_percent": 100},
        "semantics": {
            "cost_percent": "percent multiplier applied to host equipment cost; 100 = no change; default 100",
            "size_percent": "percent multiplier applied to host equipment weight/size; 100 = no change; default 100",
            "fragility_percent": "percent multiplier applied to host equipment fragility; 100 = no change; default 100",
            "priority": "selection weight / node-value input; default 100",
            "special": "1 marks a special-slot module / special hull tuning",
            "bonus_columns": bon_keys,
        },
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # ---------------- artifacts ----------------
    source_text = (Path(args.source_decomp) / "source" / "game" / "aItem.pas").read_text(encoding="utf-8", errors="replace")
    # Average item size from GetAverageItemSize (aConst.pas) — used by TArtefact.Init.
    const_text = (Path(args.source_decomp) / "source" / "game" / "aConst.pas").read_text(encoding="utf-8", errors="replace")
    avg_size_by_enum = {
        enum_name: int(size)
        for enum_name, size in re.findall(r"Ord\((t_[A-Za-z0-9]+)\)\s*:\s*Result\s*:=\s*(\d+);", const_text)
    }
    # Per-artifact Min/Max weight-scale, extra-weight and cost-scale ranges from TArtefact.Init.
    init_start = source_text.index("procedure TArtefact.Init")
    init_end = source_text.index("end;\n{ @end $74CB68 }", init_start)
    init_body = source_text[init_start:init_end]
    artifact_range_by_enum: dict[str, dict[str, int]] = {}
    for m in re.finditer(r"\bt_(Art[A-Za-z0-9]+):\s*\n?\s*begin(.*?)\n\s*end;", init_body, re.S):
        enum_name = "t_" + m.group(1)
        vals = {k: int(v) for k, v in re.findall(
            r"(MinExtraWeight|MaxExtraWeight|MinWeightScale|MaxWeightScale|MinCostScale|MaxCostScale|MinCost|MaxCost)\s*:=\s*(\d+)",
            m.group(2))}
        if vals:
            artifact_range_by_enum[enum_name] = vals
    art_key_to_enum = {CONFIG_NAMES[i]: ENUM_NAMES[i] for i in range(10, 42)}
    artifact_rows = []
    known_artifact_fields = [
        "Name", "Description", "Text", "Broken", "BrokenInBattle", "BrokenInUse", "OnUseCode",
        "RepairItem", "AttackDomik", "AttackPirates", "KellerHole", "TextToRadar", "TechLevelUp",
        "TechLevelDown", "TextOld",
    ]
    for key in ARTIFACT_KEYS:
        raw = artifact_raw.get(key, {})
        en_raw = artifact_en.get(key, {}) if isinstance(artifact_en.get(key, {}), dict) else {}
        if not isinstance(raw, dict):
            raw = {}
        enum_name = art_key_to_enum[key]
        rng = artifact_range_by_enum.get(enum_name, {})
        row = {
            "key": key, "item_type_index": ARTIFACT_TYPE_INDEX[key], "config_name": key,
            "enum_name": enum_name,
            "name_ru": raw.get("Name", ""), "name_en": en_raw.get("Name", ""),
            "description_ru": raw.get("Description", ""),
            "text_ru": text_of(raw.get("Text")),
            "text_en": text_of(en_raw.get("Text")),
            "broken_ru": raw.get("Broken", ""),
            "broken_in_battle_ru": raw.get("BrokenInBattle", ""),
            "broken_in_use_ru": raw.get("BrokenInUse", ""),
            "on_use_code": raw.get("OnUseCode", ""),
            "repair_item": raw.get("RepairItem", ""),
            "attack_domik": raw.get("AttackDomik", ""),
            "attack_pirates": raw.get("AttackPirates", ""),
            "keller_hole": raw.get("KellerHole", ""),
            "text_to_radar": raw.get("TextToRadar", ""),
            "tech_level_up": raw.get("TechLevelUp", ""),
            "tech_level_down": raw.get("TechLevelDown", ""),
            "text_old_ru": raw.get("TextOld", ""),
            "average_weight": avg_size_by_enum.get(enum_name, ""),
            "min_extra_weight": rng.get("MinExtraWeight", ""),
            "max_extra_weight": rng.get("MaxExtraWeight", ""),
            "min_weight_scale": rng.get("MinWeightScale", ""),
            "max_weight_scale": rng.get("MaxWeightScale", ""),
            "min_cost": rng.get("MinCost", ""),
            "max_cost": rng.get("MaxCost", ""),
            "min_cost_scale": rng.get("MinCostScale", ""),
            "max_cost_scale": rng.get("MaxCostScale", ""),
            "extra": {k: text_of(v) if isinstance(v, list) else v for k, v in raw.items() if k not in known_artifact_fields},
        }
        artifact_rows.append(row)
    write_csv(out / "artifacts.csv", artifact_rows, [
        "key", "item_type_index", "config_name", "enum_name", "name_ru", "name_en", "description_ru", "text_ru",
        "text_en", "broken_ru", "broken_in_battle_ru", "broken_in_use_ru", "on_use_code",
        "repair_item", "attack_domik", "attack_pirates", "keller_hole", "text_to_radar",
        "tech_level_up", "tech_level_down", "text_old_ru", "average_weight",
        "min_extra_weight", "max_extra_weight", "min_weight_scale", "max_weight_scale",
        "min_cost", "max_cost", "min_cost_scale", "max_cost_scale", "extra",
    ])
    numeric_values = artifact_raw.get("NumericValues", {})
    numeric_rows = [{"key": k, "value": v} for k, v in numeric_values.items()]
    write_csv(out / "artifact_numeric_values.csv", numeric_rows, ["key", "value"])
    (out / "artifacts_raw.json").write_text(json.dumps({
        "artifact_types": len(ARTIFACT_KEYS),
        "metadata": {k: v for k, v in artifact_raw.items() if k not in ARTIFACT_KEYS and k != "NumericValues"},
        "numeric_values": numeric_values,
        "artifacts": {k: artifact_raw.get(k) for k in ARTIFACT_KEYS},
        "english": {k: artifact_en.get(k) for k in ARTIFACT_KEYS},
        "generation": {
            "average_weight_source": "aConst.pas GetAverageItemSize",
            "ranges_source": "aItem.pas TArtefact.Init (lines ~5711-6090)",
            "average_weight": {k: avg_size_by_enum.get(art_key_to_enum[k]) for k in ARTIFACT_KEYS},
            "ranges": {k: artifact_range_by_enum.get(art_key_to_enum[k], {}) for k in ARTIFACT_KEYS},
            "formula": {
                "weight": "base=GetAverageItemSize(type); if player exists: weight += Round(RandomInt(MinExtraWeight..MaxExtraWeight, id*317847) * RemapClamped(playerHull.Weight, HullBaseSize*EquipmentSizeFactors[5]*1.5, HullBaseSize*EquipmentSizeFactors[1], MinWeightScale, MaxWeightScale)); weight = Round(weight * difficulty[4].QuestTimeAndExperienceFactor)",
                "cost": "RoundAndTruncateToTens(RandomInt(MinCost..MaxCost, id+135671) * RemapClamped(Galaxy.TechLevel, 4, 8, MinCostScale, MaxCostScale)); then * difficulty[1].QuestTimeAndExperienceFactor, rounded to tens",
            },
        },
        "notes": {
            "artifact_effect_logic": "Hardcoded in aItem.pas / aShip.pas / aKling.pas by item type; NumericValues feed constants and tokens; see GENERATION.md.",
            "item_type_8_9": "t_Artefact / t_Artefact2 are not present in the Artefacts config block in this build.",
        },
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # ---------------- goods / satellites / useless ----------------
    goods_rows = []
    goods_ru = items_ru["Goods"]
    goods_en = items_en["Goods"]
    for i in range(1, 9):
        goods_rows.append({
            "n": i, "name_ru": goods_ru["Name"].get(str(i), ""),
            "name_buy_ru": goods_ru["NameBuy"].get(str(i), ""),
            "name_en": goods_en["Name"].get(str(i), ""),
            "text_ru": goods_ru["Text"].get(str(i), ""),
            "text_en": goods_en["Text"].get(str(i), ""),
        })
    write_csv(out / "goods.csv", goods_rows, ["n", "name_ru", "name_buy_ru", "name_en", "text_ru", "text_en"])

    sat_ru = items_ru["Satellite"]
    sat_rows = []
    for k, raw in sat_ru.items():
        if not isinstance(raw, dict):
            continue
        sat_rows.append({
            "key": k, "name_ru": raw.get("Name", ""), "cost_class": raw.get("Cost", ""),
            "size": parse_int(raw.get("Size")), "speed_water_land_hill": raw.get("Speed", ""),
            "wear": raw.get("Wear", ""), "text_ru": text_of(raw.get("Text")),
        })
    write_csv(out / "satellites.csv", sat_rows, ["key", "name_ru", "cost_class", "size", "speed_water_land_hill", "wear", "text_ru"])

    useless = ru.get("UselessItems", {})
    useless_rows = []
    for k, raw in useless.items():
        if not isinstance(raw, dict):
            continue
        useless_rows.append({
            "key": k, "name_ru": raw.get("Name", ""), "name_en": en.get("UselessItems", {}).get(k, {}).get("Name", "") if isinstance(en.get("UselessItems", {}).get(k, {}), dict) else "",
            "owner": raw.get("Owner", ""), "cost_class": raw.get("Cost", ""),
            "size": parse_int(raw.get("Size"), None), "description_ru": raw.get("Description", ""),
            "text_ru": text_of(raw.get("Text")),
        })
    write_csv(out / "useless_items.csv", useless_rows, ["key", "name_ru", "name_en", "owner", "cost_class", "size", "description_ru", "text_ru"])

    other_items = {
        "Nod": items_ru.get("Nod"), "Cistern": items_ru.get("Cistern"),
        "TreasureMap": items_ru.get("TreasureMap"), "Satellite": items_ru.get("Satellite"),
        "Goods": items_ru.get("Goods"), "UselessItems": {
            "entry_count": len(useless), "item_count": len(useless_rows),
            "note": "Mostly remains/quest/companion items; extracted to useless_items.csv",
        },
    }
    (out / "other_items.json").write_text(json.dumps(other_items, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # ---------------- metadata ----------------
    meta = {
        "game": "Space Rangers HD: A War Apart",
        "build": "2.1.2500a",
        "lang": "Rus (primary) + Eng (names/descriptions)",
        "sources": {
            "Lang_rus": ru_info, "Lang_eng": en_info,
        },
        "counts": {
            "item_types": len(item_type_rows),
            "hull_series": sum(1 for r in series_rows if not r["is_hull_oldfag"]),
            "hull_series_plus_oldfag": len(series_rows),
            "hull_canonical_names": len(hull_name_rows),
            "equipment_levels": len(equipment_level_rows),
            "weapons": len(weapon_rows),
            "micromodules": len(mm_rows),
            "micromodule_config_entries": len(mm_ru),
            "artifacts": len(artifact_rows),
            "artifact_numeric_values": len(numeric_rows),
            "goods": len(goods_rows),
            "satellites": len(sat_rows),
            "useless_items": len(useless_rows),
        },
        "notes": [
            "Derived catalogue only; raw game files are not included.",
            "Equipment, hulls and weapons are parametric: see GENERATION.md / generator.py.",
            "Micromodules and artifacts are static templates; instance cost/weight may be generated.",
            "ItemTypeNames[71] == 'Nod' although enum t_MicroModule = 71; documented in item_types.csv.",
            "No ship-equipment type named 'камера' exists in the item enum/config; see item_types.csv for all 76 types.",
        ],
    }
    (out / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(json.dumps(meta["counts"], ensure_ascii=False, indent=2))
    print("written to", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
