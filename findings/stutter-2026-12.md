# CRD-057: regular hitch in game since 3 December 2026

Status: done 3 Dec, false alarm. A task session from another of LuciDin's projects was using most of the GPU. Read-only checks done 16:39-16:50 Eastern; no in-game A/B run was needed.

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
