# Space Rangers HD: A War Apart 2.1.2500a — build notes and save tools

Research notes for the GOG release **Space Rangers HD: A War Apart 2.1.2500a**
(«Космические рейнджеры HD: Революция»).

This folder contains only our own notes, scripts and derived catalogues.
**No game files and no raw save files are included.** The item catalogue is in
[`items/`](items/README.md) (derived CSV/JSON only, no raw game data). The full
economy reference is still work in progress.

## Build identification

| Item | Value |
|---|---|
| Edition | Space Rangers HD: A War Apart, GOG, 2.1.2500a |
| `Rangers.exe` size | 4 995 584 bytes |
| `Rangers.exe` SHA-256 | `83300344af802bc51e64389c58f047e5afdf195c133048098be3881fae29ed98` |
| Matching decomp branch | `build-2025-10-13`, commit `3700e23f079a3d51f337ba27cb3a4d1e41783ce2` |
| Decomp target | `project.toml`: same size and SHA-256 |

The default branch `main` of the decompilation repository is a different build
(2026-11-28 "Universe update", 4 534 784 bytes). It must not be used for this
executable.

## Save format (v167)

The format follows `decomp/source/game/aSaveLoad.pas`:

- Header: eight NUL-terminated UTF-16LE strings — `RSG`, `v<version>`,
  description, turn, player money, pilot, race/emblem, `EZ`.
- Payload: previews, then CRC32, XOR seed, payload size, encrypted state.
- State: XOR (PRNG 16807/127773/2836) → `ZL01` + uncompressed size + zlib.
- Inside the state: UI block, persistent messages, player hold, `Galaxy`.
  The player's `TPlayer` record is marked by `0xFF` in the star's ship list.

Extracted fields (see `scripts/read_save.py`):

- header: turn, money, pilot, description;
- state: `AverageRangerCapital`, `MaxRangerWealth`, `DifficultyLevels[0..7]`;
- player: `BaseSkills[0..5]` (`psCharisma = 4`), experience, encoded money,
  last processed turn.

The base-skills locator is a targeted scan of the `TPlayer` record validated by
`EncodedMoney xor 0xA4A576AD == header money` and by the last processed turn. It
is not yet a full structural parser of `TShip` (all item subtypes); treat it as
a research tool, not a finished editor.

## Example output (one campaign, four saves)

| Save | Turn | Money | Avg. ranger capital | Difficulty | Charisma (base) |
|---|---:|---:|---:|---|---:|
| Система Эйрон.sav | 488 | 5 310 | 35 258 | 1×8 | 0 |
| Планета Шухэо.sav | 581 | 11 989 | 37 586 | 1×8 | 1 |
| AutoSave.sav | 599 | 11 963 | 37 838 | 1×8 | 1 |
| Планета Эзмеральда.sav | 599 | 11 963 | 37 838 | 1×8 | 1 |

Full metadata: `saves/summary.json`, `saves/snapshot_manifest.json`.
Raw saves are deliberately not included.

## Usage

```sh
python scripts/read_save.py path/to/AutoSave.sav
python scripts/read_save.py --json path/to/AutoSave.sav
python scripts/hash_tree.py SRC_DIR COPY_DIR OUT_PREFIX
```

`read_save.py` uses only the Python standard library.

## Item catalogue

`items/` contains the extracted equipment, weapon, hull, micromodule and
artifact catalogue for this build, plus a reference stat generator and
generation notes. `Lang.dat` is decoded for this catalogue. Start with
[`items/README.md`](items/README.md) and [`items/GENERATION.md`](items/GENERATION.md).

## Caveats

- All four saves belong to one campaign (`generation_seed = 257492953`);
  independent worlds are still needed for dynamics.
- Quest amounts (`3000`, `3200`, `5330`, `8320` cr) were read from persistent
  message text. They have **not** yet been checked against the `QuestTuning`
  formula. `Lang.dat` is decoded for the item catalogue, so this check is now
  unblocked.
- Charisma is reported as the **base** skill. Effective charisma includes
  equipment/status bonuses and has not been computed here.
- The build notes / save parser are preliminary and may change as the economy
  reference is produced.

## Relation to the decompilation

The decompilation is by the `SpaceRangersHD_decomp` authors and is not
affiliated with the game's developers or publisher. This `research/` folder is
an independent addition; it does not modify the recovered source.
