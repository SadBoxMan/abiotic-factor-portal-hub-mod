# Temperature and lighting (CRD-049, 16 November 2026)

LuciDin saw it on 16 November in World D, at the lab's spot: the temperature (the HUD thermometer, and the player getting cold or
hot) changed with the lab's lighting keys (NUMPAD * / NUMPAD /) and with the game's own day and night. This note says why, and what it
means for the hub and the lab.

Sources: the UE4SS object dump of 6 November (v1.5.0, the names Lua can reach); the cooked Blueprints of 21 August
(`Modding Tools\Abiotic\PAK Assets`: `Abiotic_PlayerController`, `Abiotic_PlayerCharacter`, `DayNightManager`,
`TemperatureZone_ParentBP`, `DT_LevelFX`), converted to JSON with UAssetGUI's command line and the v9.1 mappings so their bytecode could
be read, in a scratch folder (read-only, nothing extracted into the repo); and today's `UE4SS.log` (the lab run at 13:44, World D).
The August files predate v1.5.0. Today's log, on v1.5.0, shows the same temperature for each of the 41 rows the lab applied, and every
function and field named below is in the v1.5.0 dump.

## 1. Short answer

**Yes, by the game's design.** Each row of the game's lighting table (`DT_LevelFX`) has an `AmbientTemperature` next to the sun, sky
and fog. Whenever the player's lighting switches to a row, the game also sets that player's ambient temperature to the row's value
(the day row's value by day, the night row's by night). So:

- **the lab's lighting keys** change the temperature, because each key applies a row (Alps -3, Anteverse_B +3 and so on);
- **the game's own day and night** change it too: at morning and nightfall the game picks the other row's value again, and most night
  rows are one step colder than their day row (`Office1` 0, `Office1_Night` -1).

Nothing is broken and no mod causes it. **The shipped 1.0 hub cannot change a player's temperature in the game's own worlds**: it never
switches lighting rows there. It only does so inside custom worlds that are vignettes (unsupported in 1.0, the Pack 4 teaser), where
the world's lighting rows bring their temperature along (section 4).

## 2. How the game works out a player's temperature

| Step | Where (Blueprint or native class) | What it does |
|---|---|---|
| 1. The row | `DT_LevelFX`, field `AmbientTemperature` (an int; native `LevelFXData` since v1.5.0) | A level from -3 (cold) to +3 (hot); 0 is neutral |
| 2. The switch | `Abiotic_PlayerController`: `TransitionToNewEnvironmentFX`, which calls `SetNewEnvironmentFXVariables` | Stores the new day and night rows, then picks the night row's `AmbientTemperature` if `DayNightManager.IsNight` is set, otherwise the day row's, and sends it to the player |
| 3. The player | `Abiotic_PlayerCharacter.Request_SetAmbientTemperature_LevelFX(AmbientTemp)`, a **reliable server RPC** | Keeps it as `AmbientTemp`, adds the `AmbientTemperature_Add` stat modifier (gear, buffs), rounds, and passes it on as the new ambient temperature |
| 4. Local sources | native `ThermalReceiverComponent` (`AmbientTemperature`, `AdditionalTemperature`, `OverlappingEmitters` → `TargetTemperature`) | Adds every heat or cold source the player stands in: `ThermalEmitterComponent`s, such as the game's temperature pockets (`TemperatureZone_ParentBP`), fires and heaters |
| 5. Body and HUD | `Abiotic_Character_ParentBP` (`Timer_ComputeBodyTemperature`, `CheckForTemperatureDebuffs`), `W_HUD_TemperatureBar`, `W_Wristwatch` | The body temperature drifts towards the target; the HUD bar and the watch show it; past a threshold the game adds the cold or heat debuff |

**When step 2 runs:**

- **On every lighting switch** (`TransitionToNewEnvironmentFX` with UseCurrentFX = false): the game's own area changes, weather events,
  the hub, the lab. It runs again when the change has finished blending in (`NewFXTimeline` finished), with the same rows.
- **At morning and nightfall**: `DayNightManager.OnRep_IsNight` fires `Morning` or `Nightfall`, which the controller is bound to
  (`Day Night Change`, set up in `GatherGlobalFXActors`). That blends to the other row of the pair, and when the blend finishes,
  step 2 runs again and picks the other row's temperature.

**Things that do not follow the lighting rows:**

- **Temperature pockets** (`TemperatureZone_ParentBP`) have their own `Day_ZoneTemperature` / `Night_ZoneTemperature`. They switch
  at morning and nightfall from the game's clock, whatever lighting row is on.
- **NPCs**: `DayNightManager.SetFacilityWideAmbientTemperature` gives every `NPC_Base_ParentBP` the manager's
  `AmbientTemperature_Day` / `_Night`. Players don't get it.
- **A fallback that seems unused**: step 2 can take the day/night manager's value instead of the row's when the controller's
  `InvalidLevelFX_Day` / `_Night` flag is set. Nothing in the controller's bytecode sets those flags, so in practice the row's value wins.
- **`DisableAutomaticFX`** (the hub sets it for a world's own sun, sky and fog values) only stops the game's area detection
  (`DetermineCorrectFX`). Temperature still follows the last row and still flips at morning and nightfall.

**Multiplayer:** each player's own controller sends its own temperature to the server (step 3), so a player's ambient temperature
follows that player's lighting rows. A client running the lab changes only its own temperature.

## 3. The values

Most day rows are 0 and their night rows -1. The cold areas are -3 (`Alps`, `Residence`, `Fracture`, `V_BOTANICAL`, `Weather_ColdSnap`),
the snow worlds -2 (`VWinter`, `VSnowglobe`), and the warm ones +1 to +3 (most `Fusion` rows +1, `FusionOvergrowth` and `Motherboard` +2,
`Anteverse_B` +3). Spore weather is +1. `Intro`, the hub's default for custom worlds, is 0.

The full list (153 rows) comes from the lab's NUMPAD 0, which already logs each row's `AmbientTemperature`. A column could be added to
[`docs/lighting-rows.md`](../docs/lighting-rows.md) later.

**Weather:** the game shows a weather event by switching the lighting to a `Weather_` row, so weather moves the temperature the same
way. A cold snap is `Weather_ColdSnap` at -3.

## 4. Our code

| Code path | Changes lighting rows? | Changes temperature? |
|---|---|---|
| **Hub, the game's own worlds (1.0)** | No. The hub only reads `DayNightManager.IsNight` there | **No** |
| Hub, custom world that is a **vignette** (`claim_level` → `switch_lighting`; unsupported in 1.0, Pack 4 teaser) | Yes: the world's `LightingDay` / `LightingNight`, else `Intro`. Back to the Facility's rows on leaving (`release_level`) | **Yes**: the world's rows set it (Intro = 0). With no `LightingNight`, the day row is used at night too, so the temperature does not drop at night. `keep_claim` puts the world's rows back within 3 s if the game switches them, so inside such a world a weather event's lighting, and its temperature (a cold snap's -3), is undone |
| Hub, custom world that is **not** a vignette (`NoWeather` off, such as World D) | No | No: the player keeps the Facility row the game last set, with its night step and weather |
| Hub's own sun / sky / fog values (`apply_lighting`, `restore_lighting`) | No (lights only, plus `UpdateToNewEnvironmentFX`, a blend that sets no temperature) | No |
| **Lab** lighting keys (NUMPAD * / NUMPAD / / NUMPAD .), dev only | Yes, the same call | **Yes**. Each step sets the row's temperature for day and night (the lab sets one row for both). NUMPAD . puts the game's rows back, and with them the game's temperature |

**What LuciDin saw, explained:** World D is not a vignette, so the hub leaves its lighting alone. The lab's keys applied rows from -3 to
+3 within seconds (13:44:52 to 13:45:13 today), and the HUD bar followed each one. Without the lab, the game's own night step (-1) is
what made the player colder after nightfall.

## 5. Checking it in game (optional; the bytecode already shows it)

Only existing keys, nothing to install. The lab's lighting keys write to the controller (as they always have), and nothing is written
to a save.

| Key | Run it in | What it logs |
|---|---|---|
| NUMPAD * once (row 1, `Alps`) | World D or Mod Testing, by day | `LIGHTING 1/153: Alps` and its `AmbientTemperature=-3`; the HUD bar should start moving towards cold |
| NUMPAD * twice more (row 3, `Anteverse_B`) | same spot | `AmbientTemperature=3`; the bar should move towards hot |
| NUMPAD . | same spot | the lighting goes back to the game's; the bar should settle back to where it was |
| (wait for nightfall, no key) | any Facility area or World D | nothing from our mods; the bar should step one level colder (the night row) |

A probe that logs the player's `ThermalReceiver.AmbientTemperature` and `TargetTemperature` would show the number itself. It needs new
code, so it isn't worth a card unless the HUD check above leaves doubt.

**Run on 16 November, 14:19 to 14:20, World D (LuciDin): confirmed.** The lab logged `Alps` -3, `Anteverse` 0 and `Anteverse_B` +3, then
NUMPAD . (14:20:20). LuciDin saw the HUD bar move towards cold on `Alps` and towards hot on `Anteverse_B`, then settle back after NUMPAD .
No probe is needed.

In World D, NUMPAD . went "back to None / None": after a save loads there, the game has set no lighting row yet. With no row, the game
uses its built-in fallback lighting (`SetNewEnvironmentFXVariables`), whose `AmbientTemperature` is 0. So the restore lands on neutral,
which is where the bar started.

## 6. What it means

- **The 1.0 hub:** nothing to fix. It doesn't touch temperature in the game's worlds.
- **Testing in the lab:** a lighting run moves the player's temperature; a long stay on a -3 or +3 row brings the cold or heat debuff
  (lab F7 infinite health covers the damage). After a lighting run, NUMPAD . gives back the game's lighting and temperature.
- **Custom worlds (2.0, Full Understanding item 9, "temperature and temperature pockets"):**
  - *World temperature* comes from the world's lighting rows. A map maker picks it by picking `LightingDay` / `LightingNight`, so the
    lighting and the temperature come as a pair.
  - *Pockets* are `TemperatureZone_ParentBP` actors (a thermal emitter and a volume, with day and night values) placed in the map.
  - *Weather:* inside a vignette custom world the hub undoes weather lighting, and with it the weather's temperature.

## 7. Options, if LuciDin wants any (none needed for 1.0)

| Option | What | Cost and risk |
|---|---|---|
| A. Leave it, document it | One line in the lab's key help (CRD-048 owns the lab now) and a temperature column in `docs/lighting-rows.md` | Docs only; the lab line waits for CRD-048 to finish |
| B. A lab "keep my temperature" switch | After each lighting step, call `Request_SetAmbientTemperature_LevelFX(0)` on the player | An untried native call (a server RPC), so it needs its own key press first. The game overwrites it at the next switch, blend end or nightfall, so the lab would have to repeat it. Small code in the lab, after CRD-048 |
| C. Custom rows with their own temperature (2.0) | `AddRow` a copy of an existing `DT_LevelFX` row and change only `AmbientTemperature` (the idea already in the handoff for custom lighting) | Medium; the row's soft-object fields must be copied, never invented (crash rule). Lets a world have one row's lighting with another temperature |
| D. Decide weather in custom worlds (2.0) | Whether a vignette custom world should keep the hub's rows during weather, as now (no cold snap there), or let the weather through | A design choice for LuciDin, with the rest of the 2.0 list |
