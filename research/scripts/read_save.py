#!/usr/bin/env python3
"""Read selected fields from Space Rangers HD: A War Apart save files.

Usage: python read_save.py FILE.sav [FILE.sav ...]

The format follows decomp/source/game/aSaveLoad.pas and Globals.pas.
"""
from __future__ import annotations

import argparse
import struct
import sys
import zlib
from pathlib import Path


def read_utf16z(data: bytes, pos: int) -> tuple[str, int]:
    start = pos
    while pos + 1 < len(data):
        if data[pos] == 0 and data[pos + 1] == 0:
            return data[start:pos].decode("utf-16-le", errors="replace"), pos + 2
        pos += 2
    raise ValueError("unterminated UTF-16 string")


def xor_decrypt(buf: bytes, seed: int) -> bytes:
    state = seed if seed <= 0x7FFFFFFF else seed - 0x100000000
    out = bytearray(buf)
    for i in range(len(out)):
        state = 16807 * (state % 127773) - 2836 * (state // 127773)
        if state <= 0:
            state += 0x7FFFFFFF
        out[i] ^= (state - 1) & 0xFF
    return bytes(out)


class Reader:
    def __init__(self, data: bytes):
        self.data = data
        self.pos = 0

    def u8(self) -> int:
        v = self.data[self.pos]
        self.pos += 1
        return v

    def u16(self) -> int:
        v = struct.unpack_from("<H", self.data, self.pos)[0]
        self.pos += 2
        return v

    def i32(self) -> int:
        v = struct.unpack_from("<i", self.data, self.pos)[0]
        self.pos += 4
        return v

    def u32(self) -> int:
        v = struct.unpack_from("<I", self.data, self.pos)[0]
        self.pos += 4
        return v

    def f32(self) -> float:
        v = struct.unpack_from("<f", self.data, self.pos)[0]
        self.pos += 4
        return v

    def wstrz(self) -> str:
        s, self.pos = read_utf16z(self.data, self.pos)
        return s


def decode_container(path: Path) -> tuple[dict, bytes]:
    b = path.read_bytes()
    pos = 0
    strings = []
    for _ in range(8):
        s, pos = read_utf16z(b, pos)
        strings.append(s)
    header = {
        "magic": strings[0],
        "version": strings[1],
        "description": strings[2],
        "turn": int(strings[3]),
        "money": int(strings[4]),
        "pilot": strings[5],
        "race_emblem": strings[6],
        "end_magic": strings[7],
    }
    (p1,) = struct.unpack_from("<i", b, pos); pos += 4
    pos += p1
    (p2,) = struct.unpack_from("<i", b, pos); pos += 4
    pos += p2
    crc, seed, size = struct.unpack_from("<Iii", b, pos); pos += 12
    encrypted = b[pos:pos + size]
    dec = xor_decrypt(encrypted, seed)
    if zlib.crc32(dec) & 0xFFFFFFFF != crc:
        raise ValueError("payload CRC mismatch")
    # OKGF wrapper: 4-byte magic ZL01 + uint32 uncompressed size + zlib stream
    if dec[:4] != b"ZL01":
        raise ValueError(f"unexpected compression magic {dec[:4]!r}")
    declared = struct.unpack_from("<I", dec, 4)[0]
    state = zlib.decompress(dec[8:])
    if len(state) != declared:
        raise ValueError(f"declared {declared} != decompressed {len(state)}")
    header["crc_ok"] = True
    header["state_size"] = len(state)
    return header, state


def parse_prefix(state: bytes) -> dict:
    r = Reader(state)
    out = {}
    out["return_screen"] = r.i32()
    out["map_center"] = (r.i32(), r.i32())
    out["weapon_panel_open"] = r.u8()
    r.u8()  # ansi #0
    out["film_camera_follow"] = r.u8()
    r.u8(); r.u8(); r.u8()
    r.u8()  # bool false
    out["player_star_day_prepared"] = r.u8()
    out["shown_player_tips"] = r.u32()
    out["reserved"] = r.i32()
    msg_count = r.i32()
    out["persistent_messages"] = msg_count
    msgs = []
    for _ in range(msg_count):
        key = r.wstrz()
        kind = r.u8()
        sound = r.i32()
        turn = r.i32()
        text = r.wstrz()
        r.u8()
        ids = [r.u32() for _ in range(6)]
        was_read = r.u8()
        sound_played = r.u8()
        image = r.wstrz()
        msgs.append({"key": key, "kind": kind, "turn": turn, "text": text, "ids": ids, "was_read": was_read, "image": image})
    out["messages"] = msgs
    hold_count = r.u16()
    out["hold_count"] = hold_count
    holds = []
    for _ in range(hold_count):
        holds.append({"kind": r.u8(), "goods_index": r.u8(), "item_id": r.u32()})
    out["holds"] = holds
    out["galaxy_start"] = r.pos
    out["selected_mods"] = r.wstrz()
    out["generation_seed"] = r.i32()
    out["random_state"] = r.u32()
    out["average_ranger_capital"] = r.i32()
    out["max_ranger_wealth"] = r.i32()
    out["average_ranger_strength"] = r.f32()
    out["best_ranger_strength"] = r.f32()
    out["tamper_detected"] = r.u8()
    out["flag0a"] = r.u8()
    out["zero"] = r.i32()
    out["cheat_points"] = r.i32()
    out["save_count"] = r.i32()
    out["load_count"] = r.i32()
    out["after_initial_pos"] = r.pos
    return out


def find_difficulty_candidates(state: bytes, turn: int) -> list[dict]:
    pat = struct.pack("<I", turn)
    out = []
    start = 0
    while True:
        i = state.find(pat, start)
        if i < 0:
            break
        if i + 13 <= len(state):
            diff = list(state[i + 4:i + 12])
            player_id = struct.unpack_from("<I", state, i + 12)[0]
            # heuristic: difficulty levels are 0..9
            if all(0 <= d <= 9 for d in diff):
                out.append({"offset": i, "turn": turn, "difficulty": diff, "next_u32": player_id})
        start = i + 1
    return out


def find_player_ship(state: bytes, pilot: str, money: int, turn: int) -> dict | None:
    """Locate the player's TPlayer record and BaseSkills without parsing all items.

    TStar.SaveToBuffer writes 0xFF before a TPlayer ship. The ship record starts
    with Id, Name, ...; EncodedMoney (Money xor 0xA4A576AD) is inside it, 18 bytes
    after BaseSkills. This is validated against the header's pilot/money/turn.
    """
    encoded_money = (money ^ 0xA4A576AD) & 0xFFFFFFFF
    start = 0
    while True:
        i = state.find(b"\xff", start)
        if i < 0:
            break
        start = i + 1
        if i + 7 >= len(state):
            continue
        ship_id = struct.unpack_from("<I", state, i + 1)[0]
        try:
            name, _ = read_utf16z(state, i + 5)
        except ValueError:
            continue
        if name != pilot:
            continue
        ship_start = i + 1
        e = state.find(struct.pack("<I", encoded_money), ship_start, min(len(state), ship_start + 40000))
        while e >= 0:
            o = e - 18
            if o >= ship_start:
                sk = state[o:o + 6]
                if all(b <= 6 for b in sk):
                    node, total, free, days, enc, lib = struct.unpack_from("<HIIHIH", state, o + 6)
                    last_processed, unknown = struct.unpack_from("<ii", state, o + 408)
                    if enc == encoded_money and turn - 10 <= last_processed <= turn and total < 10_000_000 and free < 10_000_000:
                        return {
                            "ship_start": ship_start,
                            "ship_id": ship_id,
                            "base_skills": list(sk),
                            "charisma_base": sk[4],
                            "node_reserve": node,
                            "total_experience": total,
                            "free_experience": free,
                            "days_since_player_seen": days,
                            "encoded_money": enc,
                            "decoded_money": enc ^ 0xA4A576AD,
                            "liberation_group_route_index": lib,
                            "last_processed_turn": last_processed,
                            "unknown_f4": unknown,
                            "skills_offset": o,
                        }
            e = state.find(struct.pack("<I", encoded_money), e + 1, min(len(state), ship_start + 40000))
    return None


def find_difficulty(state: bytes, turn: int, player_id: int) -> list[int] | None:
    for c in find_difficulty_candidates(state, turn):
        if c["next_u32"] == player_id and all(0 <= d <= 9 for d in c["difficulty"]):
            return c["difficulty"]
    return None


def extract_fields(path: Path) -> dict:
    header, state = decode_container(path)
    pre = parse_prefix(state)
    ship = find_player_ship(state, header["pilot"], header["money"], header["turn"])
    if ship is None:
        raise ValueError(f"player ship not found in {path}")
    difficulty = find_difficulty(state, header["turn"], ship["ship_id"])
    if difficulty is None:
        raise ValueError(f"difficulty block not found in {path}")
    return {
        "file": path.name,
        "header": header,
        "persistent_messages": pre["persistent_messages"],
        "save_count": pre["save_count"],
        "load_count": pre["load_count"],
        "generation_seed": pre["generation_seed"],
        "average_ranger_capital": pre["average_ranger_capital"],
        "max_ranger_wealth": pre["max_ranger_wealth"],
        "difficulty": difficulty,
        "difficulty_by_axis": {
            "pirate": difficulty[0],
            "trade": difficulty[1],
            "science": difficulty[2],
            "repair": difficulty[3],
            "tech": difficulty[4],
            "quest": difficulty[5],
            "hole": difficulty[6],
            "balance": difficulty[7],
        },
        "player": ship,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    results = []
    for f in args.files:
        p = Path(f)
        if args.json:
            results.append(extract_fields(p))
            continue
        print("=" * 80)
        print(p.name)
        data = extract_fields(p)
        print("header:", data["header"])
        print("turn:", data["header"]["turn"], "money:", data["header"]["money"])
        print("average_ranger_capital:", data["average_ranger_capital"], "max_ranger_wealth:", data["max_ranger_wealth"])
        print("difficulty:", data["difficulty_by_axis"])
        print("player:", data["player"])
        print("save_count:", data["save_count"], "load_count:", data["load_count"], "generation_seed:", data["generation_seed"])
    if args.json:
        import json
        print(json.dumps(results, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
