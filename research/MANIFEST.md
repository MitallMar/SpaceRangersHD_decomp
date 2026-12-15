# Space Rangers HD: A War Apart — фиксация сборки

Дата фиксации: **2026-12-15 18:13 МСК**. Машиночитаемая версия: [`manifest/build_manifest.json`](manifest/build_manifest.json).

> Статус: сборка зафиксирована; `Lang.dat` расшифрован, каталог предметов выгружен в [`items/`](items/README.md); полный разбор экономики ещё в работе. Оригинал в `D:\games\...` не изменялся — только чтение, копирование и хеширование.

## Издание и источник

- **Игра:** Space Rangers HD: A War Apart (рус. «Космические рейнджеры HD: Революция»), GOG.com.
- **Версия:** `2.1.2500a` (реестр); `Rangers.exe` FileVersion `2.1.2500.0`, ProductVersion `2.1.2500`.
- **GOG:** gameId `1207667113`, buildId `59129119023430880`, установщик build `86271`.
- **Установка:** `D:\games\Space Rangers HD A War Apart\` (2365 файлов, 2 839 545 943 байта).
- **Инсталлятор:** `C:\00Down\space_rangers_hd_a_war_apart\setup_space_rangers_hd_a_war_apart_2.1.2500a_(86271).exe` + `-1.bin`; копия — в `installer/`.
- **Не смешивается с:** «Доминаторы» (Space Rangers 2: Dominators), «Перезагрузка» (Space Rangers 2: Reboot). В `Downloads` есть только `.torrent` на этот же GOG-релиз, отдельной второй копии игры нет.

## Хеши

| Объект | Размер, байт | SHA-256 |
|---|---:|---|
| `Rangers.exe` (оригинал и копия) | 4 995 584 | `83300344af802bc51e64389c58f047e5afdf195c133048098be3881fae29ed98` |
| `setup_..._2.1.2500a_(86271).exe` | 1 009 568 | `fb40e93161a9c449e9b6db7806bc8583eb2e1f0cbb4d73d484896c53ecd0347b` |
| `setup_..._2.1.2500a_(86271)-1.bin` | 2 779 151 555 | `b21a505ae5377de2c01487a7e1d55e2f933d9590771308262db3f3df453a6e76` |
| `CFG.TXT` (чистый) | 1 719 | `6b6587e65dac7c88671d3c4e1f37f231b339a921ad60651b39446254bc284636` |
| `Mods\ModCFG.txt` | 13 | `a725614b606dca552d2984011a50d9739f104c6c18dc9b1586f47e98fe1a1bc3` |
| `CFG\Eng\Lang.dat` | 867 016 | `bf870591e96e0f57451b4bac829c43d866972ba093fddd9045ad131b1a99c435` |
| `CFG\Rus\Lang.dat` | 907 540 | `57404cb0a8c58eb869faf60b305dae4bf519c1a46994fd2d59f5df955e2d4943` |

## Decomp: ветка подтверждена хешем

Репозиторий: <https://github.com/pakompom/SpaceRangersHD_decomp>.

| Ветка | Билд | Размер `Rangers.exe` | SHA-256 |
|---|---|---:|---|
| **`build-2025-10-13`** (используем) | Steam/GOG release | **4 995 584** | **`83300344af802bc51e64389c58f047e5afdf195c133048098be3881fae29ed98`** |
| `main` (не используем) | 2026-11-28 Universe update | 4 534 784 | `041e2e4eef742d75e7eb42b48757e6e537c630200976223b59151d88f3e81215` |

- Установленный `Rangers.exe` **совпал по SHA-256** с target-хешем ветки `build-2025-10-13` из `project.toml`/README. Это и есть требуемое сопоставление exe с восстановленным исходником; полная пересборка `pasmatch verify` не выполнялась.
- Клон: `decomp/`, ветка `build-2025-10-13`, commit `3700e23f079a3d51f337ba27cb3a4d1e41783ce2` (2026-12-10), submodule `pasmatch` — `1e34d7c5e96dcfa9156d2dcaf99ca9637db2873c`.
- **Важно:** default-ветка репозитория — `main`, это уже другой билд (Universe update). Для этого exe нельзя брать `main`.

## Копия игры

- Рабочая копия: `C:\Deepseek\sr_hd_ref\game\` (2365 файлов, 2 839 545 943 байта).
- Полное побайтовое сравнение оригинал ↔ копия: **идентичны** (0 отличий). См. [`manifest/game_tree.compare.json`](manifest/game_tree.compare.json), полный манифест — [`manifest/game_tree.sha256`](manifest/game_tree.sha256).
- Оригинал `D:\games\Space Rangers HD A War Apart\` не изменялся.
- Инсталлятор с Bonus скопирован в `installer/` (2,785 ГБ).

## Моды и настройки

- **Активные моды:** нет. `Mods\ModCFG.txt` → `CurrentMod=` (пусто).
- В `Mods\Tweaks` лежат необязательные твики (German, LeoDomikShipsUpdate15/30, Spanish, SR2LoadingScreen, SR2PQuestStyle), но они **не подключены**.
- **Чистый baseline:** свежая GOG-копия, без модов, без `Lang.txt`, без сейвов и без пользовательской папки; `CFG.TXT` из установки. Снимок — `manifest/baseline/`.
- **Действующие настройки (после игры):** отличаются от чистых. `CFG.TXT` — 1851 байт, SHA-256 `c0f05fc6…`; изменения: `VideoMode` 0,0 → 2560,1440, `SoundVolume` 100 → 24, `MusicVolume` 100 → 31, `FontDialog`/`FontQuest` → 2, добавлены `CurrentVersion=2.1.2500`, `FontSmooth`, `ForsageDeactivatePercent`, `QuickSaveExtraSlots`, `VideoMemSizeLimit`, `AnimMenuShip`. `newgame.txt` — 949 байт, SHA-256 `845f7de0…`: `Level0..7=1`, `Skill1=0`, `Skill2=3`, `Race=People`, `UseCustomRules=False`. Язык — Russian, активных модов нет.
- Настройки и сейвы лежат в `C:\Users\Admin\Documents\SpaceRangersHD\`; снимок — `saves/snapshot_2026-12-15_1952/`.

## Язык

- **Активный язык: Russian** → `CFG\Rus\Lang.dat`.
- 2026-12-15 18:16 МСК создан `C:\Users\Admin\Documents\SpaceRangersHD\Lang.txt` со строкой `Lang=russian` (пользователь будет играть на русском).
- Без этого файла GOG-сборка по умолчанию стартовала бы на English: `Rangers.dpr:625` задаёт `SelectedLanguage := 'english'`, а `Lang.txt` читается только если существует (`Rangers.dpr:627-641`). `GR_Main.pas:2197-2198` загружает `install_<language>.txt`; `GR_Main.pas:2432` — `CFG\<Lang>\Lang.dat`.
- Русский установлен: `install_russian.txt` (`Lang=Rus`), `CFG\Rus\Lang.dat`. Переключение — через настройки игры; они пишут `Lang=<selected>` в `Documents\SpaceRangersHD\Lang.txt` (`fCfgSettings.pas:1625-1630`). English остаётся как альтернатива.

## Каталог предметов (2026-12-15)

- Расшифрованы `CFG\Rus\Lang.dat` и `CFG\Eng\Lang.dat` (BlockPar; CRC и размеры проверены).
- В [`items/`](items/README.md) выгружены: 76 типов предметов, 89 серий корпусов + `HullOldfag`, 56 канонических имён корпусов, 7 классов оборудования × 8 уровней, 18 орудий × 8 уровней, 274 микромодуля, 32 артефакта, 70 числовых констант артефактов, товары/зонды/сюжетные предметы.
- Там же [`items/GENERATION.md`](items/GENERATION.md) (формулы и ссылки на код) и [`items/generator.py`](items/generator.py) (референсный расчёт статов оборудования/оружия/корпусов).
- В репозиторий не загружались `.dat`, `.pkg`, `.exe` и сейвы: только производные CSV/JSON и скрипты.

## Сейвы

- Путь: `C:\Users\Admin\Documents\SpaceRangersHD\Save\` (`fSaveManager.pas:9-11, 540, 763, 902, 909`).
- На 2026-12-15 19:52 МСК там **4 сейва**; оригиналы не изменялись, снимок скопирован в `saves/snapshot_2026-12-15_1952/Save/`. Хеши снимка и оригиналов совпадают.
- Все сейвы — формат **v167**, CRC состояния сходится, один и тот же мир (`generation_seed = 257492953`), пилот `Оскар`, раса `People`.

### Что можно вытащить из сейва

Формат описан в `decomp/source/game/aSaveLoad.pas`:

- **Заголовок** — восемь NUL-терминированных UTF-16-строк: `RSG`, `v<версия>`, описание, **ход**, **деньги игрока**, имя пилота, раса/эмблема, `EZ`. Ход и капитал игрока читаются из заголовка без распаковки состояния.
- **Состояние** — zlib-сжатый поток, перед которым лежат CRC32, seed и размер; поток зашифрован XOR-шифром `ApplyDatXorCipher(seed)` (`EC_Buf.pas:881-904`, PRNG 16807/127773/2836). После распаковки начинается состояние: UI-поля, сообщения, трюм, затем `Galaxy.SaveToBuffer`.
- В `Galaxy.SaveToBuffer` сохраняются, в частности: `AverageRangerCapital` и `MaxRangerWealth` (`aGalaxy.pas:1127-1128`), `DifficultyLevels[0..7]` (`aGalaxy.pas:1266`), а в состоянии корабля — `BaseSkills[0..5]` (`aShip.pas:1152`; `psCharisma = 4`, `aShip.pas:69`). Значит, **ход, сложность, харизма, капитал игрока и средний капитал рейнджеров из сейва достаются**; часть — сразу из заголовка, часть — после распаковки состояния.
- Текущая версия сейва — 167 (`aConst.pas:112`).
- Парсер: `scripts/read_save.py` (заголовок, превью, XOR+zlib, сообщения, трюм, `Galaxy`, `BaseSkills`). Проверка: `EncodedMoney xor 0xA4A576AD` совпадает с деньгами из заголовка; `LastProcessedTurn` согласуется с ходом; сложность совпадает с `newgame.txt`.

### Проверенные сейвы (2026-12-15 19:52 МСК)

| Сейв | Время | Ход | Деньги | Средний капитал рейнджеров | Сложность (8 осей) | Харизма (база) | Навыки [Т,М,Тех,Торг,Хар,Лид] |
|---|---|---:|---:|---:|---|---:|---|
| Система Эйрон.sav | 18:48:37 | 488 | 5 310 | 35 258 | `[1,1,1,1,1,1,1,1]` | 0 | `[1,0,0,1,0,0]` |
| Планета Шухэо.sav | 19:26:34 | 581 | 11 989 | 37 586 | `[1,1,1,1,1,1,1,1]` | 1 | `[1,0,1,1,1,0]` |
| AutoSave.sav | 19:46:02 | 599 | 11 963 | 37 838 | `[1,1,1,1,1,1,1,1]` | 1 | `[1,0,1,1,1,0]` |
| Планета Эзмеральда.sav | 19:51:56 | 599 | 11 963 | 37 838 | `[1,1,1,1,1,1,1,1]` | 1 | `[1,0,1,1,1,0]` |

Дополнительно: `MaxRangerWealth` 93 286 → 103 218 → 98 003; `save_count` 12/18/26/27, `load_count` 0/0/6/7; `TotalExperience` 1 270 → 3 690, свободный опыт 1 270 → 890; сложность по всем 8 осям = 1 (как в `newgame.txt`).

### Доставки, видимые в сообщениях сейвов

| Сейв | Статус | Ход | Сумма | Примечание |
|---|---|---:|---:|---|
| Система Эйрон.sav | завершено | 487 | 3 000 cr | сообщение kind 4; сейва на момент предложения нет |
| Система Эйрон.sav | в процессе | 488 | 3 200 cr | сообщение kind 3, осталось 69 дней |
| Планета Шухэо.sav | завершено | 581 | 5 330 cr | сообщение kind 4; сейва на момент предложения нет |
| AutoSave.sav / Планета Эзмеральда.sav | в процессе | 598 | 8 320 cr | сообщение kind 3, осталось 23 дня |

Суммы взяты из текста сообщений; формула `QuestTuning` ещё не сверена. Для полного контроля нужен сейв после фактической выплаты (например, завершить текущую доставку 8 320 cr и сохраниться).

## Структура рабочей папки

```
C:\Deepseek\sr_hd_ref\
  game\              копия установленной игры (идентична оригиналу)
  installer\         копия GOG-инсталлятора + Bonus
  decomp\            клон SpaceRangersHD_decomp, ветка build-2025-10-13
  prior_research\    копии прежних research-файлов (не анализировались)
  saves\             снимки сейвов и summary
  manifest\          build_manifest.json, baseline\, game_tree.sha256/compare.json, логи
  scripts\           hash_tree.py, peek_save.py, read_save.py, probe_*.py
  MANIFEST.md        этот файл
```

Прежние research-файлы (`Space-Rangers-Research.md` и др.) скопированы в `prior_research/`; они **не анализировались** и не использованы как доказательство. Если их не нужно учитывать — просто не берём в работу.

## Что дальше

1. Статическая часть по экономике: разбор оставшихся `.pkg`/`.dat`, карта ресурсов, `QuestMoney*`, цены, ремонт/выкуп, доходы/расходы, награды; `tables/`, `rules.csv`, `REPORT.md`, `scripts/`.
2. Первый контроль: сверить `QuestMoneyBase`/`QuestMoneyPerc`/`QuestTurns`/`QuestPoints` с доставками из сейвов; для фактической выплаты — сейв после завершения текущей доставки 8 320 cr.
3. Остальные проверки: товар surplus/deficit, корпус/двигатель, бой в двух режимах; для динамики нужны ещё независимые миры (сейчас один мир, seed 257492953).
4. Остальные блоки: бой/движение, кампания, остальное.
