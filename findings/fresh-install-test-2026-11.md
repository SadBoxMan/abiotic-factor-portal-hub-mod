# Fresh-install test of the Portal Hub 1.0 package (CRD-029)

Status: **done, 28 November 2026.** The author uninstalled the game completely, reinstalled it from Steam, installed UE4SS and then
the Portal Hub packages the way a new player would, and ran every block below. Every in-game check passed. The findings are packaging
and README changes, plus one item that must be done before the public release (the portal-sickness popups). All of them went to the
dispatcher as follow-ups.

## Results

| # | Check | Build | Result | Note |
|---|---|---|---|---|
| 0 | Backup of the dev setup and saves, outside the game folder and the repo | — | pass | 3,767 files, 1.46 GB; SHA-1 manifest checked file by file; `RESTORE.txt` |
| 1 | Clean reinstall: only the game's own files (no `dwmapi.dll`, `ue4ss`, `~mods`) | — | pass | 37 files after Steam's reinstall; Steam's leftovers checked against the backup, then deleted (author's yes) |
| 2 | UE4SS 1.25.0 from a fresh Nexus download | — | pass | installed by the author with **Vortex**; `v3.0.1 ... d4aebbf0`, clean first start |
| T1 | Does UE4SS start an unzipped mod with no `mods.txt` line and no `enabled.txt`? | 1.0 | **no** | so a manual install needs the README's `mods.txt` step (log below) |
| V | Main mod through Vortex | hand-made V1, then round 2 | pass | after re-rooting the zip (author's find); **Vortex adds `PortalHub : 1` to `mods.txt` itself** |
| T2 | First start with no `config.lua` | hand-made V1 | pass | `no config.lua yet, so no hub portals ...`; 22 MHEs and the Failsafe Exit; no errors |
| T2b | First start with only `config.example.lua` | round 2 | pass | `no config.lua yet: using config.example.lua ...`; 0 portals; no errors |
| T3a | Config tool: SmartScreen / antivirus on the unsigned exe | round 2 | **not tested** | local files carry no download mark; re-check from a real GitHub or Nexus download |
| T3b | Config tool opens with no `config.lua`, finds the game, first save creates `config.lua` and `designs.lua` | round 2 | pass | installed through Vortex; the example is untouched; no BOM |
| T3c | Six portals and four designs in game, two MHE round trips | round 2 | pass | Geo Arch with a scene, Tiny, Black Hole and Lightning Sphere on pads and MHEs; Flathill and Dunkeltaler round trips |
| T4 | Custom worlds with Preset 4 (new World D): load, in and back, proper exit, save and load inside World B | round 2 | pass | every world ready in 0.2 s; hold, then ready; hub portals at once |
| S1 | END does nothing (the dev key is gone) | round 2 | pass | no log line |
| S2 | NUMPAD 2 / NUMPAD 1 | round 2 | pass | `removed 27 pad(s)` (4 portals, 22 MHEs, failsafe), then `4 of 4` |
| S3 | Restart All Mods | round 2 | pass | `unloading: AttemptTeleport hook 5 unregistered`, loaded again, `4 of 4` |
| S4 | Whole log: `Ref was not function`, errors, crashes | round 2 | pass | 0 `Ref was not function`, no errors in UE4SS's or the game's log, no new crash report |
| — | Preset 1-3, the Custom World Demo zip on its own, the config tool installed by hand | round 2 | not run | Preset 1-3 are single preset files like Preset 4's; the Custom World Demo's twelve files are byte-identical to Preset 4's |

**Save and test aids:** the install rows ran on the fresh install and its new save (`CRD-029`). That save starts far from the portal
room, so the in-game rows from T2b on ran on the author's **Mod Testing** save (his call), with a private test-aid mod he asked for
(no-clip and infinite health; kept outside the repo, never published). Those rows are therefore not a pure new-player run.

## Builds tested

- **1.0 build, 26 November** (fc0b1eb, `Releases\1.0.0\`): seven zips rooted at `AbioticFactor\`, named `PortalHub-1.0.0*.zip`.
  Used for T1.
- **Hand-made V1 zips, 26 November:** the same files, re-rooted at `Binaries\` / `Content\` and renamed by the author:
  `P.H.A.T. - Portal Hub Assignment Tool V1`, `P.H.C.T. - Portal Hub Config Tool V1`, `P.H.A.T. Custom World Demo V1`,
  `P.H.A.T. Preset 1 - Demo V1` ... `Preset 4 - Custom Worlds V1`. Used for the first Vortex install and T2.
- **Round 2, 27 November** (cac3671, CRD-051; replaced the hand-made zips in `Releases\1.0.0\` on the author's word): the V1 names
  and layout, built by the builder; the main zip adds `config.example.lua` and the hub falls back to it; the editor opens the example
  and always saves `config.lua`; the Custom World Demo and Preset 4 carry the new World D. SHA-1: main 51c0e12a, Config Tool 8d3b21fd,
  Custom World Demo 9710c95d, Presets 6ad549d8 / 13c44cf1 / fd4dbf28 / 83e5900f. Used for every later row.

## T1: does UE4SS start a newly unzipped mod by itself?

The zips ship no `mods.txt`, `mods.json` or `enabled.txt` (author's ruling: an `enabled.txt` could overwrite a player's own). With
only the main zip unzipped (26 November, 20:28), UE4SS 1.25.0 started only what `mods.txt` lists, then scanned for `enabled.txt`
files and found none:

    Starting mods (from mods.txt (...\ue4ss\Mods\mods.txt) load order)...
    Starting Lua mod 'CheatManagerEnablerMod' ... 'Keybinds'   (UE4SS's own mods only)
    Starting mods (from enabled.txt (...\ue4ss\Mods), no defined load order)...

No PortalHub line. A manual install needs the `mods.txt` step; a Vortex install does not (row V).

## Vortex

- The author installs with Vortex: UE4SS, the main mod, the config tool, Preset 4 and the test aids all went in through it (hard
  links from Vortex's staging folder, `__folder_managed_by_vortex` markers).
- **Packaging fault (found by the author):** zips rooted at `AbioticFactor\` are the wrong level for Vortex. Rooted at `Binaries\` /
  `Content\` (the level inside `<game>\AbioticFactor\`), Vortex deploys them to the right places as its UE4SS-combo mod type and adds
  the mod's line to `mods.txt` above `Keybinds : 1` (it also drops the stock file's blank lines, and leaves an empty `Mods\` folder and
  a `*_loadOrder.json` of its own). Round 2 builds this layout.
- Vortex's copy of UE4SS's settings already had its window switched on (`GuiConsoleEnabled = 1`).
- A preset pack lands in `Mods\PortalHub\Presets\` only (by design: a pack never overwrites a player's `config.lua`), so a Vortex user
  still copies the preset over `config.lua` by hand. Here the session did that step for the author, with his test config backed up.

## T2 / T2b: the first start without a config

- **T2** (hand-made V1, 26 November, 20:39): `no config.lua yet, so no hub portals: the config editor creates it on its first save
  (then restart the game)`, `0 portal(s) configured, 0 saved design(s) in designs.lua`, `client mode: on`, `loaded - NUMPAD 1 respawn
  portals, NUMPAD 2 remove them` (no END). In the portal room: DLC Stone Garden and Torii owned, hum on the 3 game pads, all 22 MHEs
  (each to the Failsafe Exit), the Failsafe Exit, `0 of 0 configured portal(s) spawned`.
- **T2b** (round 2, 27 November, 16:34): `no config.lua yet: using config.example.lua (as shipped it adds no portals; copy it to
  config.lua and edit it, or save once in the config editor)`, then the same as T2. No errors in either.

## T3: the config tool

- Installed through Vortex. It opened with no complaint on the example, found the game by itself and remembered it in
  `%APPDATA%\PortalHubConfig\config-path.txt`.
- **SmartScreen not tested:** no warning appeared, but the zip was built on this PC and never downloaded, so it carries no Mark of
  the Web. A player who downloads it and extracts it with Explorer will probably see "Windows protected your PC" (the README covers
  it). Vortex unpacks archives itself and probably passes no mark on (not confirmed).
- First save (27 November, 17:21): `config.lua` created from the example with only the six portals added (A-3, A-4, C-1 to C-4, all
  `manual`); `designs.lua` created with four designs; no BOM, LF; `config.example.lua` untouched.
- In game after a restart (28 November, 04:25): `6 of 6 configured portal(s) spawned`; each design drawn on its hub portal and its
  MHE (`ring MI_GeoArch_Col ... scene TC_ZagTest`, `Tiny (M_Sprite)`, `BlackHole (M_BlackHole_SnowPortal)`, `LightningSphere
  (M_Lightning_Sphere)`); light colours set; `hum volume (dynamic) x0.433 on 15 hub pad(s)`; `used the manual portal of fog_start, back
  to hub_A4` and `... signal_start, back to hub_A3`. `facing: 1 MHE(s) turn to face the player`: the author checked the MHEs, as
  expected.
- **Seen by the author:** the A-3 hub portal (the game's own Botanical Red look, no saved design) turns to face the player. That is
  the game's effect, not the hub: most of the game's own looks face the camera by themselves (main.lua's facing notes). A hub portal
  that must keep facing its exit needs a Designer ring. Author: fine for 1.0; a Known issues line is suggested below.
- Where the designs come from (asked by the author): the Geo rings and Rift's colour are ours, in the main zip's `PortalHubLooks_P`
  pak (24 `MI_Geo*` materials, `M_PortalHubLooks_Geo`, `M_PortalHubLooks_Rift`); Black Hole, Lightning Sphere, Rift's effect, Tiny,
  the game's rings and the scenes are the game's own assets. Nothing is missing from the download.

## T4: custom worlds (Preset 4, new World D)

28 November, 04:43-04:46: `4 portal(s) configured`, `tracker: watching 4 custom world area(s)`, `4 of 4 configured portal(s)
spawned`, every world `ready after 0.2 s`. World B ("Spell ICUP", a vignette world): in, `Portal sickness: find Spell ICUP's proper
exit to lift it`, back by its arrival pad; on a second trip its proper exit gave `Spell ICUP completed: portal sickness lifted for
good`. World D in and back; it looks like the author's 16 November build. A save made inside World B, loaded again: `hold: the player
is inside a world that is still loading; held in place until it is ready`, `hold: the world is ready; the player is back on the
ground`, and the hub portals spawned at once (CRD-028).

## Smoke rows

28 November, 04:48: END gave no log line; NUMPAD 2 `removed 27 pad(s)`, NUMPAD 1 `NUMPAD 1 pressed` then `4 of 4 configured portal(s)
spawned`; Restart All Mods: `unloading: AttemptTeleport hook 5 unregistered`, `loaded - ...`, `4 of 4`; the game quit cleanly
(`Event loop end`). The whole UE4SS log: 0 `Ref was not function`, no error lines; the game's log: no errors; no new crash report.

## README and packaging findings (sent to the dispatcher)

1. **Zip layout and names:** every zip rooted at `Binaries\` / `Content\`, under the author's names (done in round 2). The README,
   the Nexus page text and the release checklist need the new names and both routes: unzip into `<game>\AbioticFactor\`, or install
   with Vortex (which adds the `mods.txt` line).
2. **`mods.txt`:** the manual step is required (T1); with Vortex it is done for you. Say both.
3. **A config file to edit by hand** (author's ruling): ship a commented `config.example.lua`, used when there is no `config.lua`, so
   the config tool is optional but recommended (done in round 2). The README needs a by-hand section.
4. **Presets with Vortex:** a pack only lands in `Presets\`. Author's follow-up idea: one combined "Portal Hub Assignment Tool"
   package with Vortex's installer questionnaire (FOMOD) to pick features, and presets built into the config tool (asking to back up
   the current config if it differs from the blank default).
5. **Suggested Known issues line:** "Most of the game's own portal looks always face you; for a hub portal that stays put, give it a
   design from the Portal Designer."
6. **Where a player reads the README:** no zip carries one, so it lives on the Nexus page and the GitHub Release; GitHub's copy is only
   current once `main` is pushed.
7. From the desk review of the 1.0 README (to check in the README rewrite): the "unblock the zip before extracting" advice came after
   the extract step; copying the editor's `tools` folder is only needed without the exe.

## Must be done before the public release

- **Remove both portal-sickness popups** (author, 28 November): `Portal sickness: find <world>'s proper exit to lift it` (entering a
  custom vignette world) and `<world> completed: portal sickness lifted for good` (at its proper exit). Keep the log lines.
- Re-check SmartScreen (T3a) with a real download once the GitHub Release or Nexus page is up.

## Bugs

None found in the hub, the config tool or the worlds. The faults were packaging (the zip root) and README text, above.
