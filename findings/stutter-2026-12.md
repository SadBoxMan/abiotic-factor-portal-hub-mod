# CRD-057: regular hitch in game since 3 December 2026

Status: done 5 Dec. Cause found and fixed in the hub (see "Fix" at the end). On 3 Dec it was first closed as a false alarm (another job on the GPU hid it). A task session from another of LuciDin's projects was using most of the GPU. Read-only checks done 16:39-16:50 Eastern; no in-game A/B run was needed.

## What LuciDin sees (his answers, 3 Dec)

- A short freeze (under about half a second), regular like a clock.
- In the portal room and in other worlds.
- First seen in CRD-055's lab run at 16:18 on 3 Dec; still there in the hub-only load at 16:31. Runs with the same mods were smooth before that day.
- Not yet tried with no mods at all. No other change on the machine that he knows of.

## Read-only checks

| Check | Result |
|---|---|
| Game build (Steam `appmanifest_427410.acf`) | build 26373201, last updated 26 Nov 20:05 (the CRD-029 reinstall); no update since, no pending update |
| Game files changed since 1 Dec | only `ue4ss/Mods/mods.txt` (16:24 on 3 Dec, CRD-055's lab on/off) and the logs |
| Installed hub (`Mods/PortalHub/Scripts/main.lua`, looks pak) | 28 Nov 16:08, unchanged since; LuciDin's `config.lua` / `designs.lua` last saved 29 Nov 15:30 |
| UE4SS | v3.0.1 d4aebbf0 (Nexus 1.25.0), DLL 5 Nov; `UE4SS-settings.ini` unchanged since 26 Nov 20:39 (GUI console on and visible, OpenGL, EngineTick; hot reload off) |
| mods.txt now | the hub, CordonaCorpAdminTools, CheatManagerEnabler, ConsoleCommands, ConsoleEnabler, BPML_GenericFunctions, BPModLoader, Keybinds; LineTrace off |
| Vortex | last deployment 29 Nov 15:17 |
| Game settings (`%LOCALAPPDATA%\AbioticFactor\Saved\Config\Windows`) | rewritten by the game at 16:31-16:32 on exit, as on every run; scalability mostly 2 (High), view distance 3 |
| Game log (`AbioticFactor.log`, hub-only run) | no hitch, stall or repeating warning lines; nothing per-second |
| UE4SS log (hub-only run, 1901 lines) | no errors, no repeating lines (CRD-055) |
| Windows updates | nothing but Defender signatures since 1 Dec; WindowsAppRuntime (Store) 1 Dec 22:49 |
| GPU driver | NVIDIA RTX 3050, 32.0.16.1047 (May 2026), unchanged |
| Other drivers | a virtual camera ("VCam Camera", 2024 driver) re-added 2 Dec 20:34 and 27 Nov 17:28; virtual displays (Meta Virtual Monitor, Parsec) present |
| Last boot | 2 Dec 11:30 |
| Machine | i7-14700K (28 threads), 64 GB (42 GB free), High performance power plan |
| Load at 16:45 (game closed) | about 5 cores busy: Chrome ~1.2, Python ~2 (other sessions' builds and tests), 25 Claude processes ~0.8, Steam web helper ~0.6, Stream Deck ~0.25 |

Copies of the logs (notes folder `local_8b675448-...`): `crd057-hubonly-1631-UE4SS.log`, `crd057-hubonly-1631-AbioticFactor.log`, `crd057-run1-AbioticFactor.log` (the 16:18 lab run's game log).

## What this says so far

Nothing in the game, UE4SS, its settings or our installed mods has changed since 28-29 Nov, and the hub's only timer (the 500 ms MHE-facing check) was already there in the smooth runs. So the change on 3 Dec is most likely outside the install: what else was running on the machine (several Claude sessions with builds and tests, Chrome, Stream Deck, virtual camera/display drivers), or something in the save. This is a lead, not a finding: only an A/B run can tell.

## Cause (3 Dec, before any in-game run)

Before run R0, LuciDin found a process eating most of his GPU: a task session from another of his projects. That explains the hitch and fits the checks above (nothing changed in the game install or our mods). No hub change is needed. Lesson for in-game tests: check that no other heavy GPU job is running first.

## If it comes back: the run table

Stop at the first run that shows where the hitch starts. R1-R4 change the install (dispatcher's OK first, game closed, backup and exact undo).

| Key | Run it in | What it logs |
|---|---|---|
| R0: same mods, Chrome, Stream Deck and Discord closed, no other session building | Usual save: portal room ~2 min, one world ~2 min | Hitch gone = load on the machine |
| R1: no mods (`dwmapi.dll` moved aside, UE4SS off) | Same | The game alone |
| R2: UE4SS with only its built-in mods | Same | UE4SS alone |
| R3: R2 + the hub | Same | Our mod |
| R4: R3 + CordonaCorpAdminTools | Same | The private test aid |

## Reopened (5 Dec)

LuciDin, Sat 5 Dec about 00:21: the same short, clock-regular hitch is back, seen in CRD-055's lab run 2 on the CRD-029 save. Nothing else heavy running that he knows of.

| Check (00:24) | Result |
|---|---|
| Game build | still 26373201 (26 Nov) |
| Mods loaded (UE4SS.log) | CheatManagerEnabler, ConsoleCommands, ConsoleEnabler, BPML_GenericFunctions, BPModLoader, the hub, CordonaCorpAdminTools, PortalMaterialLab (CRD-055's install, 00:12), Keybinds |
| UE4SS.log (00:18:58-00:21:23) | no errors, nothing repeating per second; in-world part about 00:19:20-00:21:20 |
| GPU, game closed | quiet: desktop compositor ~4 %, 3D Viewer ~1.4 %, Chrome ~1 %, no other compute job |

Log copies (notes folder `local_8b675448-...`): `crd057-reopen-1205-0024-UE4SS.log`, `crd057-reopen-1205-0024-AbioticFactor.log`.

### Run S1 (5 Dec 00:26-00:29, no install change, read-only sampler)

Same install (hub, lab, admin tools, built-ins), CRD-029 save; Dunkeltaler first, then the portal room.

- LuciDin: the main menu is smooth; in a world the hitch comes **about every 2 s, wherever he is** (Dunkeltaler and the portal room alike).
- Sampler (per-process GPU 3D use and total CPU, one reading about every 2 s, so too coarse to see the hitch itself): the game is the only real GPU user (average 62 %, max 75 %); the desktop compositor peaks at 19 % while the game starts, 3D Viewer and Chrome stay under 6 %; total CPU averages 14 % (max 42 %). **No outside load**, unlike 3 Dec.
- UE4SS.log: nothing repeating, no errors; neither F7 infinite-health check (lab or admin tools, both every 2 s once switched on) was switched on in any of the four runs' logs, so that 2 s chain was not running.
- The hub's own repeating chains run at 500 ms (tracker, MHE facing when no MHE is near), 250 ms (only while a custom world loads) and 100 ms (facing while near a turning MHE); none runs every 2 s.

Copies: `crd057-s1-UE4SS.log`, `crd057-s1-AbioticFactor.log`, `crd057-s1-gpu-samples.csv`.

So far: a 2 s hitch in any world but not at the menu, with no outside load. Next: split the install, UE4SS off first (R1), which tells the game and machine apart from all the mods in one run.

### A/B runs and frame-time logs (5 Dec 00:31-00:58)

Each install change was the dispatcher's OK (DISP-09), with a backup in `Cordona Game Backups6-12-05_CRD-057_*` and restored and checked after the run. Frame times were logged with PresentMon 2.6.0 (Intel, from its official GitHub release, downloaded on LuciDin's yes into a scratch folder; never in the repo or the game).

| Run | Change | Result |
|---|---|---|
| R1 | UE4SS off (`dwmapi.dll` renamed) | clean |
| R2 | lab off (`PortalMaterialLab : 0`) | hitch |
| R2.5 | UE4SS GUI console hidden (`GuiConsoleVisible = 0`) | hitch |
| F1, F2 | none (normal install), frame log | **a 75-95 ms frame every 2.105 s, only in a world**; the main menu is clean before and after; the game window and the UE4SS GUI window freeze together |
| R3 | hub off (`PortalHub : 0`) | clean (LuciDin, and the frame log: no 2.1 s pattern in the world) |

**The cause is in the hub.**

### Lead from the code (read-only, installed 28 Nov build; the same code is in HEAD)

- The tracker runs every 500 ms; `watch_flags` (vignette completion flags, log only) runs on every 4th tick, so every 2 s, plus the hitch itself (about 2.1 s, as measured).
- For every custom world in `config.lua`, `watch_flags` calls `world_type(def)`, which calls `apply_world_settings(def)`. Until a world's loader Blueprint is in memory (`def.settled`), that calls `loader_cdo(def)`: two `StaticFindObject` lookups for the loader's class defaults and class, which fail.
- LuciDin's config lists World A-D (`worlds = { world_a_start ... world_d_start }`), but **no world paks are installed** (`~mods` holds only `PortalHubLooks_P`). The log has no "settings from its loader Blueprint" line, so no world ever settles: 4 worlds x 2 failed lookups every 2 s for as long as he is in a world (the tracker only runs there; the menu has no tracker). A failed lookup is the likely cost (UE4SS's lookups walk the object list when the fast path misses, the same kind of walk CRD-032 found stuttering at 2 s).
- This code dates from 27 Oct (515aaff); what changed is the install: the config with World A-D but no world paks. Proved by the test build below.
- **For 1.0:** any player whose config lists custom worlds without their paks (for example a preset with custom worlds) would get the same hitch.

### Fix (5 Dec)

- `mod/PortalHub/Scripts/main.lua`, `watch_flags`: only worlds whose `worldState` is `ready` are looked at. A world that is not loaded cannot be completed (completion = its exit pad, inside it, where the tracker makes it ready first), and a ready world stays watched after the player leaves. Only custom worlds were ever watched (`worldDefs` comes from `config.lua`'s `worlds`); forced completion (`state.force`) is separate and unchanged.
- Mock test `tools/dev/tests/test_hub_missing_world_pak.py` (7 checks): with HEAD's old `main.lua`, 20 loader lookups in 20 s for one world with no pak; with the fix, 0; a loaded vignette world's completion is still logged, also after the player leaves.
- **In game (01:03-01:09):** the installed build with only this change (backup and in-place restore, dispatcher's OK). LuciDin: "fix worked visually". Frame log: no 2.1 s pattern over about 4 minutes in a world (median 13-14 ms; a few single 43-66 ms frames far apart). The installed hub was put back afterwards (aa6b9ebf).
- LuciDin's call (5 Dec): **no on-screen message for a missing world pak.** The existing failsafe (a portal to a world that can't load sends the player back to the portal room, with a log line) is all that's needed.
- The fix goes into the final 1.0 build (CRD-053 waits for it).
