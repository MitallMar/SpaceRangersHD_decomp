# Как устроены характеристики и генерация предметов (Space Rangers HD 2.1.2500a)

Документ описывает, что в каталоге является **статическим шаблоном**, а что **считается/генерируется** при создании экземпляра. Все ссылки — на декомпилированный код билда `2.1.2500a` (`source/game/...`), сверенный с `Lang.dat`.

Статус: значения — **из файла** (`Lang.dat`), формулы и назначение полей — **из кода**; результаты `generator.py` — **расчёт по формулам**, не проверялись запуском игры в этой сессии.

## 1. Общие входы и соглашения

Для параметрических предметов (оборудование, оружие, корпус) экземпляр задаётся:

| Вход | Значение | Где используется |
|---|---|---|
| `Level` / `TechLevel` | 1..8; буквы A..H | имя (оборудование/корпус), статы, цена |
| `Weight` / `Capacity` | целое; размер/масса-заготовка | цена (все), вместимость бака (топливо), слоты/масса/цена (корпус) |
| `Owner` | 0..7: Maloc, Peleng, People, Fei, Gaal, Kling, None, PirateClan | цена (коэффициент топлива), слоты корпуса, хрупкость |
| Категория корпуса | `Ranger`…`Flagship` (`ht*`, 0..10) | слоты, имя, хрупкость, цена |
| `Series` | 0..88 или `-1` | корпус: размер/цена/слоты/хрупкость |
| `PirateBuilt` | bool | корпус: хрупкость |

Общие коэффициенты:

- `EquipmentSizeFactors[1..5] = (2.0, 1.5, 1.0, 0.7, 0.5)` (`aConst.pas:1198`). Типичный `Weight` при генерации = `Round(baseSize * factor)`: от `0.5×` до `2×` базового.
- `OwnerInfo[Owner].FuelPriceFactor` (`aConst.pas:707-771`): `0.7, 0.9, 1.0, 1.15, 1.3, 1.0, 1.0, 0.8` (Maloc, Peleng, People, Fei, Gaal, Kling, None, PirateClan).
- `WeaponRangeLevelFactors[1..8] = (0.9, 0.95, 0.95, 1.0, 1.0, 1.05, 1.05, 1.1)` (`aConst.pas:1199`).
- `LevelLetter[1..8] = A..H` (`aItem.pas:1548`).

Числовые функции (совпадают с `aMyFunction.pas`):

```
Round(x)                 — округление до целого (Delphi Round; .5 — к чётному)
RoundAndTruncateToTens(x) = (Round(x) div 10) * 10   // div — усечение к нулю
RemapClamped(v, inMin, inMax, outMin, outMax):
  если v <= inMin -> outMin
  если v >= inMax -> outMax
  иначе -> (v-inMin)/(inMax-inMin) * (outMax-outMin) + outMin
```

`RoundAndTruncateToTens` в формулах ниже сокращён до `trunc10(...)`.

## 2. Оборудование (7 классов × 8 уровней)

Конфиг — `Lang.dat/Items.<Class>`; загрузка — `aConst.pas:2446-2499`. Название — `TEquipment.GetDisplayName` (`aItem.pas:1573-1593`): шаблон `Items.<Class>.Name` с подстановкой `Items.<Class>.Type.<Level>`. Уровень — `TEquipment.GetLevel` (`aItem.pas:1529-1544`).

| Класс | `Items.*` | Base size | Названия (уровни 1..8) | Массивы |
|---|---|---:|---|---|
| Двигатель | `Engine` | 40 | Нырковый, Сингулярный, Жабродюзный, Потоковый, Сплэшевый, Гравитонный, Стансерный, Темпоральный | `mSpeed`: 400…1000; `mJump`: 17…41; `ForsageCoef`: 2.0 |
| Топливный бак | `FuelTanks` | 40 | Гипержидкостный, Конденсатный, Редукционный, Протопузырчатый, Позиционный, Эндокластерный, Гироскопический, Текриновый | `mCapacity`: 10…45 |
| Радар | `Radar` | 30 | Волновой, Субтрансферный, Октонный, Пучковый, Катаурный, Нейропоточный, Этановый, Нуль-контактный | `mRadius`: 1200…3000 |
| Сканер | `Scaner` | 30 | Трассионный, Вортексный, Нейрощупный, Молекулярный, Коллоидный, Текторный, Деатомарный, Кванторный | (см. ниже) |
| Ремонтный дроид | `RepairRobot` | 40 | Биотический, Суспензорный, Трекинговый, Стволовой, Болидный, Тензорный, Штифтовый, Дуплексный | `mRepair`: 10…60 |
| Захват | `CargoHook` | 40 | Активаторный, Телекинетический, Плазмонитевый, Эктогенный, Пьезотронный, Эриметроидный, Оптоволновой, Микротональный | `mMass`: 40…500; `mRadius`: 100…200; `mSpeedClose`: 3…8; `mSpeedFar`: 1…7 |
| Генератор защиты | `DefGenerator` | 40 | Коротковолновый, Поляризующий, Мезонный, Сетчатый, Полигональный, Зональный, Микроуровневый, Ультраплазменный | `mDef`: 0.10, 0.13, 0.16, 0.19, 0.22, 0.25, 0.28, 0.31 |

### 2.1. Двигатель (`TEngine.Init`, `aItem.pas:2616-2628`)

```
Speed     = mSpeed[Level]
JumpRange = mJump[Level]
Cost      = trunc10(RemapClamped(40 / Weight, 0.5, 2, 1, 2) * Level^2 * 500 * FuelPriceFactor[Owner])
```

Цена зависит от веса; скорость/прыжок — только от уровня. `OutputPercent = 100`.

### 2.2. Топливный бак (`TFuelTanks.Init`, `aItem.pas:2463-2474`)

```
Capacity = Round(Weight / 40 * 20 + mCapacity[Level])
Cost     = trunc10(Weight / 40 * Level^2 * 500 * FuelPriceFactor[Owner])
```

В `equipment_levels.csv` колонка `capacity_base` — это `mCapacity[Level]`; в `extra` также дан пример `capacity_at_base_weight_40 = mCapacity + 20`. Реальная вместимость зависит от веса.

### 2.3. Радар (`TRadar.Init`, `aItem.pas:2832-2842`)

```
Range = mRadius[Level]
Cost  = trunc10(RemapClamped(30 / Weight, 0.5, 2, 1, 2) * Level^2 * 500 * FuelPriceFactor[Owner])
```

### 2.4. Сканер (`TScaner.Init`, `aItem.pas:2970-2979`)

```
ScanPower = Round((1 - (1 - mDef[Level])) * 100) + 1
          = Round(mDef[Level] * 100) + 1
Cost      = trunc10(RemapClamped(30 / Weight, 0.5, 2, 1, 2) * Level^2 * 500 * FuelPriceFactor[Owner])
```

`mDef` берётся из `Items.DefGenerator` (`aItem.pas:3022-3025` вызывает `GetGeneratedDefenseDamageFactor` → `DefGeneratorLevelFactors`, а `DefenseDamageFactorToPercent`). Это реальная формула кода, хотя связь «сканер → mDef» выглядит неочевидной. Итог по уровням: 11, 14, 17, 20, 23, 26, 29, 32.

### 2.5. Ремонтный дроид (`TRepairRobot.Init`, `aItem.pas:3112-3122`)

```
RepairPoints = mRepair[Level]
Cost         = trunc10(RemapClamped(40 / Weight, 0.5, 2, 1, 2) * Level^2 * 500 * FuelPriceFactor[Owner])
```

### 2.6. Захват (`TCargoHook.Init`, `aItem.pas:3273-3286`)

```
PickupPower = mMass[Level]        // в UI — «размер объекта»
Range       = mRadius[Level]
MinPullSpeed = mSpeedFar[Level]
MaxPullSpeed = mSpeedClose[Level]
Cost        = trunc10(RemapClamped(40 / Weight, 0.5, 2, 1, 2) * Level^2 * 500 * FuelPriceFactor[Owner])
```

### 2.7. Генератор защиты (`TDefGenerator.Init`, `aItem.pas:3510-3520`)

```
DamageFactor = 1 - mDef[Level]
DamageReductionPercent = Round((1 - DamageFactor) * 100) = Round(mDef[Level] * 100)
Cost = trunc10(RemapClamped(40 / Weight, 0.5, 2, 1, 2) * Level^2 * 500 * FuelPriceFactor[Owner])
```

### 2.8. Пример

`generate_equipment("engine", 40, 3, "People")`:
`RemapClamped(1, 0.5, 2, 1, 2) = 4/3`; `4/3 * 9 * 500 * 1.0 = 6000`; скорость 500, прыжок 21. См. `equipment_generated.csv` (вес = base size, владелец `People`) и `equipment_levels.csv` (все уровни).

## 3. Оружие (18 типов × 8 уровней)

Статы: `Lang.dat/Items.Weapon/Stats.<n>`; имена — `Items.Weapon/Name.<n>`; тексты — `Items.Weapon/Text.<n>`; загрузка — `aConst.pas:2502-2603`; создание — `TWeapon.Init` (`aItem.pas:3685-3703`), формулы — `aItem.pas:3893-3947`.

```
MinDamage = Round(baseMin * mWeaponDamage[Level])
MaxDamage = Round(baseMax * mWeaponDamage[Level])
Range     = Round(AverageRadius * WeaponRangeLevelFactors[Level])
Cost      = trunc10(RemapClamped(AverageSize / Weight, 0.5, 2, 1, 2)
                    * RemapClamped(Level, 1, 8, 1, 4) * kCost * 250 * FuelPriceFactor[Owner])
AmmoCapacity = Level * 5 + 25   // только ShotType: Torpedo / Missile / Rocket
```

- `mWeaponDamage[1..8]` — индивидуальный массив каждого орудия (в `weapons.csv`, колонка `damage_scale_by_level`).
- `AverageSize` — базовый размер; `Weight` при генерации обычно `Round(AverageSize * EquipmentSizeFactors[1..5])`. В `weapon_levels.csv` цена и урон даны при `Weight = AverageSize` и владельце `People`; при этом `RemapClamped(AverageSize/Weight)=1.333`, а не 1.
- `TechLevel` в `Stats` — базовый тех-уровень орудия (1..8) для доступности/изобретений; уровень экземпляра — отдельный `Level` (1..8), он же `TechLevel` экземпляра.
- Доступность (`aConst.pas:2597-2602`): `W01–W12` — `waFree`; `W13–W15` — `waNotSoldAndNodeRepair` (не продаются; ремонт в узлах); `W16–W18` — `waPirateOnly`.
- `ShotType` и `DamageSet` — из `Stats`; в `weapons.csv` сохранены как есть. `shot_count` — цифры из `ShotType` (для Chain/Missile/Rocket), иначе 1; `attack_count` — `AttackCount` (по умолчанию 1).
- `Speed` — процент скорости снаряда, `MiningFactor` — коэффициент добычи; не путать с уровнем.

Пример: `W01` («Промышленный лазер»), `Level=5`, `Weight=30`, `People`:
`MinDamage=Round(10*1.4)=14`, `MaxDamage=Round(15*1.4)=21`, `Range=Round(300*1.0)=300`, `Cost=trunc10(1.3333*2.7143*1.5*250)=1350`.

## 4. Корпуса

Здесь важно разделять:

- **Серия** (`HullType` в `Lang.dat`) — модификатор: имя, текст, допустимые расы/категории, бонусы слотов, `%` размера/цены, хрупкость, год, вероятность. Всего **89 числовых серий** + `HullOldfag` + 2 служебных поля. См. `hull_series.csv`.
- **Каноническое имя корпуса** — `Items.Hull.Name` = `<Type> корпус <ShipType>`; `Type` — 8 уровней; `ShipType` — 7 категорий. См. `hull_names.csv`.
- **Категория** (`ht*`, 0..10) — определяет базовые слоты и участвует в цене/хрупкости. Таблицы — `hull_slots.json`.
- **Экземпляр** — `THull.Init(Capacity, Level, Owner, HullType, Series, PirateBuilt)` (`aItem.pas:1910-1932`).

### 4.1. Базовые слоты

`GetBaseHullSlotCount` (`aItem.pas:2374-2396`) + таблицы `aConst.pas:1013-1089`:

- `Ranger`, `Warrior`, `Pirate`, `Transport`, `Liner`, `Diplomat` — таблица `[owner]` (0..7);
- `Kling` (`Dominator`) — `DominatorHullSlots[0]` при отсутствии конкретного корабля (в игре для `TKling` берётся строка по типу доминатора);
- `Tranclucator` — одна строка; `Station` — `StationHullSlots[0]`; `Special` — `HullType9Slots`; `Flagship` — `HullType10Slots`.

Порядок слотов: `FuelTanks, Engine, Radar, Scanner, RepairRobot, CargoHook, DefGenerator, Weapon, Artefact, Afterburner, Unsupported`.
Минимумы: `(1,1,0,0,0,0,0,1,0,0,0)`; максимумы/дефолты: `(1,1,1,1,1,1,1,5,4,1,0)` (`aConst.pas:1013-1014`).

Итоговые слоты экземпляра: базовые + бонусы серии (и микромодулей/артефактов в игре), с зажимом в `[min, default]` (`THull.GetSlotCount`, `aItem.pas:2348-2370`). В `generator.py` учтены база + серия; микромодули/артефакты не учитываются.

### 4.2. Броня, масса, цена

```
Armor = mAlloy[Level]                        // mAlloy = 1..8; aItem.pas:2118-2121
Mass  = Round(RemapClamped(Level, 1, 8, Weight*0.6, Weight*0.8))   // aItem.pas:2400-2403
```

Цена (`CalculateGeneratedHullCost`, `aItem.pas:2125-2147`):

```
factor = 1
если категория 0..5 (Ranger..Diplomat):
    для слотов Radar..Afterburner:
      Radar=0        -> factor *= 0.7
      Scanner=0      -> factor *= 0.9
      RepairRobot=0  -> factor *= 0.7
      CargoHook=0    -> factor *= 0.6
      DefGenerator=0 -> factor *= 0.7
      Weapon         -> factor *= RemapClamped(baseSlots[Weapon], 2, 5, 0.5, 1)
      Artefact       -> factor *= RemapClamped(baseSlots[Artefact], 0, 4, 0.7, 1)
      Afterburner=0  -> factor *= 0.85
    если factor < 0.2: factor = 0.2
иначе если Flagship: factor = 0.05

cost = trunc10( RemapClamped(Level,1,8,1,8) * 2000 * factor
                * (max(Capacity,250)*0.01 - 0.006)
                * (max(Capacity,1000)*0.002 - 0.001)
                * (max(Capacity,2000)*0.0005) )
```

`CalculateGeneratedCost` (`aItem.pas:2152-2163`) при отрицательном результате (переполнение в исходнике) делит вместимость пополам, пока цена не станет неотрицательной.

### 4.3. Серия (`ApplySeriesSizeAndCost`, `aItem.pas:1936-1948`)

```
newWeight = Round(Weight / 100 * SizePercent)
если newWeight < Weight:
    newWeight = min(Weight, max(250, newWeight))
Weight = newWeight; HullPoints = Weight
Cost = trunc10(Cost / 100 * CostPercent)
если Cost < 0 или Cost > 100000000: Cost = 100000000
```

Серия также добавляет бонусы слотов и множитель хрупкости. `HullOldfag` в обычный выбор не попадает (используется для особого вида ветерана-рейнджера). Выбор серии — `TGalaxy.SelectHullSeries` (`aGalaxy.pas:8668-8695`): проверка владельца, категории, года (`Year <= RemapClamped(TechLevel,2,8,0,80) + Random(0..20)`), `ProbabilityWeight` в диапазоне, затем вероятность `<= 1/ProbabilityWeight`.

### 4.4. Хрупкость

`THull.GetFragilityFactor` (`aItem.pas:2407-2434`):

```
factor = HullFragilityByType[категория]
       * HullLevelStats[Level].Fragility[класс урона]   // mFragilityByLevelEnergy/Splinter/Missile
       * HullFragilityByOwner[класс, Owner]
если PirateBuilt: factor *= HullFragilityByOwner[класс, 7]
если серия: factor *= FractureByDamageClass[класс] / 100
(в игре далее — микромодули/артефакты)
```

Массивы — в `hull_config.json` (`fragility_by_owner`, `fragility_by_ship_type`, уровни). В `generator.py` учтены база/серия/`PirateBuilt`; микромодули/артефакты не учтены.

### 4.5. Имя

`THull.GetDisplayName` (`aItem.pas:2211-2236`): `Items.Hull.Name` с `<Type>` = `Items.Hull.Type.<Level>` и `<ShipType>` = `Items.Hull.ShipType.<категория>`. Например, `Гравикорный корпус рейнджера`. Серия отображается отдельно (`GetSeriesName`, `aItem.pas:2239-2246`). Для `Tranclucator`, `Station`, `Special`, `Flagship` стандартного `ShipType` в `Items.Hull` нет.

### 4.6. Пример

`generate_hull(500, 5, "People", "Ranger", None)`:
`Armor=5`, `Mass=357`, `Cost=61560`, слоты `Weapon=3, Artefact=3` (и по 1 на остальные базовые).
С серией `0` («Мутабор», размер 80%, цена 110%): `Capacity=400`, `Mass=286`, `Cost=67710`, `Artefact=4` (3 + бонус 2, зажато до 4).
С серией `2` («Эльдорадо», размер 140%, цена 300%): `Capacity=700`, `Mass=500`, `Cost=184680`, `Artefact=4`.

## 5. Микромодули — статические шаблоны

- Источник: `Lang.dat/MicroModuls` — **276 записей**, из них **274** боевых/торговых шаблона и 2 служебные строки (`AddToItem`, `Name`). См. `micromodules.csv`, `micromodule_meta.json`.
- Загрузка: `LoadMicroModuleConfiguration` (`aConst.pas:2606+`); экземпляр: `TMicroModule.Init(ModuleIndex)` (`aItem.pas:5194-5205`).
- Поля шаблона: `Equipments` (совместимые типы: `Hull`, `FuelTank`, `Engine`, `Radar`, `Scaner`, `Droid`, `Hook`, `DefGenerator`, `WEnergy`, `WSplinter`, `WMissile`, `WRadius`, …), `Owner` (ограничение по расе/фракции; пусто = по умолчанию), `Priority` (вес выбора/цена), `Cost`, `Size`, `Fragility` — **проценты** к оборудованию (100 = без изменений), `Special` (спецслот/спецкорпус), `KindGraph`, `Ruins`, `CustomTag`, `OnPlanets`, `ShotVisual`, `WeaponMods`, `bon*` (бонусы), `Text`.
- Бонусы: `bonHull, bonFuel, bonSpeed, bonJump, bonRadar, bonScan, bonDroid, bonHook, bonDef, bonWEnergy, bonWSplinter, bonWMissile, bonWRadius, bonSlot*, bonHookRadius, bonSkill1..6, bonMass, bonAmmo, bonShots, …` (`aConst.pas:13-57`). В CSV — широкие колонки `bon*`; пусто = 0.
- `Special=1` — 195 записей (специальные модули/тюнинг, в т.ч. спецкорпуса с `KindGraph` и `Size/Fragility`); `Special=0` — обычные. `Priority` по умолчанию 100; `Cost/Size/Fragility` по умолчанию 100%.
- **Стоимость экземпляра** не равна шаблонному `Cost`: `TMicroModule.Init` считает её от `Priority`, tech-level и сложности:
  `Cost = trunc10(100 * scaledSmallMoney(2) / (Priority+20) * random(0.5..1.2)) + trunc10(RandomInt(150..200) * RemapClamped(Galaxy.TechLevel,4,8,1,3) * difficulty.QuestMoneyFactor)`.
  Шаблонные `Cost/Size/Fragility` применяются как множители при установке на оборудование. В `micromodules.csv` они в процентах.
- Эффекты/совместимость/ограничения — статичны; генератор для микромодулей не нужен. Случайность: какой модуль попадёт в продажу/награду; цена экземпляра; износ.
- `ItemTypeNames[71] == 'Nod'`, хотя enum `t_MicroModule = 71`. Это несоответствие имён конфигов в самом билде; в `item_types.csv` строка 71 помечена.

## 6. Артефакты — статические эффекты + случайный вес/цена

- 32 определения: `ArtHull` … `ArtFastRacks` (`Lang.dat/Artefacts`); `NumericValues` — 70 констант; см. `artifacts.csv`, `artifact_numeric_values.csv`, `artifacts_raw.json`.
- Имя — `Artefacts.<key>.Name`; описание/текст — `Artefacts.<key>.Description/.Text`; эффект — **зашит в код по типу предмета** (не таблица статов в `Lang.dat`). Числовые константы эффектов — в `NumericValues` и в коде (`aShip.pas`, `aKling.pas`, `aItem.pas`).
- `t_Artefact`/`t_Artefact2` (8/9) в блоке `Artefacts` не определены; в каталоге — только 32 реальных типа.
- **Генерация экземпляра** — `TArtefact.Init` (`aItem.pas:5711-6090`):
  - `Weight` стартует с `GetAverageItemSize(type)` (`aConst.pas:1885-1929`; в `artifacts.csv` — `average_weight`);
  - если игрок есть: `Weight += Round(RandomInt(MinExtraWeight..MaxExtraWeight, id*317847) * RemapClamped(playerHull.Weight, 375, 1000, MinWeightScale, MaxWeightScale))`; затем `Weight = Round(Weight * difficulty[4].QuestTimeAndExperienceFactor)`;
  - `Cost = trunc10(RandomInt(MinCost..MaxCost, id+135671) * RemapClamped(Galaxy.TechLevel, 4, 8, MinCostScale, MaxCostScale))`; затем `Cost = trunc10(Cost * difficulty[1].QuestTimeAndExperienceFactor)`.
  - Диапазоны по каждому типу — в `artifacts.csv` (`min_extra_weight`, `max_extra_weight`, `min_weight_scale`, `max_weight_scale`, `min_cost`, `max_cost`, `min_cost_scale`, `max_cost_scale`) и в `artifacts_raw.json`.
- **Где появляются**: `CreateRandomLootItem` (`aItem.pas:5654-5679`) выбирает из пулов `ArtefactLootPools` / `CustomArtefactLootPools` / `UselessItemLootPools`; артефакты не продаются в обычном магазине. Часть артефактов — награды/лут; см. пулы в `aConst.pas` (инициализация `ArtefactLootPools`).
- Генератор случайного веса/цены артефактов в `generator.py` не реализован (это RNG-зависимая часть); формулы и диапазоны выгружены.

## 7. Витрины, склад и добыча (что генерируется вокруг предметов)

Это не «характеристики предмета», а выбор/цена/состояние экземпляров:

- **Планетный магазин оборудования** (`aPlanet.pas:794-882`): для каждого типа от `Hull` до `Weapon` создаётся 1–5/1–2/1–3 предметов; `Weight` — случайно между `Round(base * EquipmentSizeFactors[5])` и `Round(base * EquipmentSizeFactors[1])` (у корпусов — `[5]..[4]`); `Level` — до `InventionLevels[тип]`; корпус получает случайную серию через `SelectHullSeries`; оружие — через `SelectWeaponInfo`/`CreateGeneratedWeapon`.
- **Выбор серии корпуса** — `SelectHullSeries` (`aGalaxy.pas:8668-8695`), см. 4.3.
- **Микромодули**: шаблоны выбираются по совместимости/владельцу/приоритету; экземпляр получает случайную цену (`TMicroModule.Init`). См. `LoadMicroModuleConfiguration` и места выдачи (`aGalaxy.pas`, `aNormalShip.pas`, `aRanger.pas`).
- **Артефакты**: `CreateRandomLootItem`; пулы и условия — в `aConst.pas`/`aItem.pas`.
- **Износ/состояние**: `ConditionPercent`/`BrokenFlag`; не входят в статический каталог и не моделируются `generator.py`.
- **Цены магазина/наценки/скидки/комиссионка** — отдельный слой экономики (`aPlanet`, `aGalaxy`, `aShip`); в этот набор не входят.

## 8. Что не покрыто / ограничения

- `generator.py` не воспроизводит игровой RNG (`Id`/seed), поэтому случайные значения (вес, цена, серия, износ) могут отличаться; формулы и распределения — из кода.
- Не реализованы: микромодули и артефакты как объекты генерации (их эффекты статичны), установка микромодулей на оборудование (изменение статов/слотов/хрупкости), влияние артефактов, износ, магазинные наценки, выбор пулов лута.
- В `generator.py` для корпусов не учитываются микромодули/артефакты, меняющие слоты/хрупкость; для `Kling` используется строка `DominatorHullSlots[0]`; для `Tranclucator`/`Station`/`Special`/`Flagship` имена-заглушки, т.к. стандартного шаблона имени в `Items.Hull` нет.
- `ItemTypeNames[71] == 'Nod'` — особенность билда; не «исправлялось».
- В каталог не входят: сейвы, карты, квесты, экономические таблицы, тексты диалогов, графика/звуки.

## 9. Карта исходников

| Тема | Файл(ы) | Строки |
|---|---|---|
| Enum типов предметов | `source/game/aConst.pas` | 461-538 |
| Имена конфигов (`ItemTypeNames`) | `aConst.pas` | 562-581 |
| Бонусы `bon*` | `aConst.pas` | 13-57 |
| Владельцы/`FuelPriceFactor` | `aConst.pas` | 707-771 |
| Слоты корпусов | `aConst.pas` | 1013-1089 |
| `EquipmentSizeFactors`, `WeaponRangeLevelFactors` | `aConst.pas` | 1197-1199 |
| Загрузка конфигов оборудования | `aConst.pas` | 2446-2499 |
| Загрузка оружия | `aConst.pas` | 2502-2603 |
| Загрузка микромодулей | `aConst.pas` | 2606+ |
| Загрузка серий корпусов | `aConst.pas` | 3140-3254 |
| `GetAverageItemSize` | `aConst.pas` | 1885-1929 |
| `GetLevel`, `GetLevelLetter` | `aItem.pas` | 1529-1560 |
| `TEquipment.GetDisplayName` | `aItem.pas` | 1573-1593 |
| `THull.Init`, `ApplySeriesSizeAndCost` | `aItem.pas` | 1910-1948 |
| `THull` броня/цена/имя/слоты/масса/хрупкость | `aItem.pas` | 2118-2434 |
| `TFuelTanks` | `aItem.pas` | 2463-2543 |
| `TEngine` | `aItem.pas` | 2616-2699 |
| `TRadar` | `aItem.pas` | 2832-2900 |
| `TScaner` | `aItem.pas` | 2970-3041 |
| `TRepairRobot` | `aItem.pas` | 3112-3196 |
| `TCargoHook` | `aItem.pas` | 3273-3378 |
| `TDefGenerator` | `aItem.pas` | 3510-3593 |
| `TWeapon` | `aItem.pas` | 3685-3947 |
| `TMicroModule.Init` | `aItem.pas` | 5194-5205 |
| `TArtefact.Init` | `aItem.pas` | 5711-6090 |
| `TArtefact.GetDisplayName` | `aItem.pas` | 6102-6107 |
| `CreateRandomLootItem` | `aItem.pas` | 5654-5679 |
| Выбор серии | `aGalaxy.pas` | 8668-8695 |
| Планетный магазин | `aPlanet.pas` | 794-882 |
| `THull.GetSlotCount`/`GetBaseHullSlotCount` | `aItem.pas` | 2348-2396 |
