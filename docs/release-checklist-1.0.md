# Portal Hub 1.0 release checklist (Saturday 14 November 2026)

For CRD-015. The builder is `tools/release/build_release.py`; the player README is `tools/release/README-player.md` (read on GitHub
and the Nexus page; no zip carries it); the Nexus page text is `tools/release/nexus-description.md`. **Publishing is LuciDin's:** he creates the Nexus page,
uploads the file and pushes to GitHub. Sessions only build, check and install on his word.

**Scope (LuciDin, 10 November):** 1.0 is the hub for the game's own worlds. The custom-world code stays in, unsupported, and the World
A-D paks ship as a "2.0 teaser" inside Pack 4. Client mode ships as **experimental** multiplayer. The old `PortalHubConfig.ps1` is retired (deleted).
**Packaging (LuciDin, 13 November, CRD-031):** the main download is **blank** (no `config.lua` at all since 26 Nov: the hub starts with no portals and the editor makes it); LuciDin's presets
are **optional downloads, one zip per pack** (`PortalHub-1.0.0-Pack1-Demo.zip` ... `Pack4-Custom-Worlds.zip`), built for every pack
committed in `tools/release/presets/`; Pack 1 is required, and Pack 4 also carries the teaser worlds.
**Split downloads (LuciDin, 14-15 November; built by CRD-035):** the main mod is **one** download (the Lua mod plus the three-file
`PortalHubLooks_P` content pak set); the config editor is **its own zip** (no exe in the main mod: Nexus's rules on .exe files); World
A-D is a download of its own and stays inside Pack 4 too; the preset packs stay. The **GitHub Release** at 1.0 carries the same files
as Nexus. UE4SS is never bundled (its Nexus page, mods/35, is linked).

**Layout (LuciDin, 26 November):** every zip's root is `AbioticFactor\`, so one unzip into the game's top folder installs it
(manual install; Vortex support comes later). No README, LICENSE or FILES.txt inside (they live on GitHub; the files lists stay beside
each zip in `Release\`). Never a `mods.txt`, `mods.json` or `enabled.txt` (they would overwrite the player's own): players still add
`PortalHub : 1` by hand until a fresh-install test shows whether UE4SS switches a new mod on by itself (LuciDin).

**Folders (LuciDin, 26 November):** the finished zips, and nothing else, go to `Releases\1.0.0\` (one folder per version); a
`--worktree` test build's zips go to `Releases\testing\` (never uploaded). The builder's work files (staging folders, the
`*-files.txt` lists) stay in `Release\`. Both folders are git-ignored.

| Zip in `Releases\1.0.0\` | Allowlist, all under `AbioticFactor\` (the builder refuses anything else) |
|---|---|
| `PortalHub-1.0.0.zip` (main) | the hub's three scripts `main.lua`, `slots.lua`, `manual_exits.lua` (no `config.lua`, no `designs.lua`: LuciDin, 26 Nov) in `Binaries\Win64\ue4ss\Mods\PortalHub\Scripts\`, `PortalHubLooks_P.pak/.ucas/.utoc` in `Content\Paks\~mods\` |
| `PortalHub-1.0.0-Config-Editor.zip` | one folder `Binaries\Win64\ue4ss\PortalHubConfig\`: `PortalHubConfig.bat`, `PortalHubConfig\` (the exe folder, with the stills and the scientist picture), `tools\PortalHubConfig\` (source, no tests, no second copy of the stills: LuciDin, 26 Nov) |
| `PortalHub-1.0.0-World-A-D.zip` | `World[A-D]_P.pak/.ucas/.utoc` (four sets) in `Content\Paks\~mods\` |
| `PortalHub-1.0.0-Pack<N>-<name>.zip` | `Binaries\Win64\ue4ss\Mods\PortalHub\Presets\<pack>.lua` (never over `config.lua`); Pack 4 also the World A-D sets |

## 1. Before Saturday

- [ ] The last two-player test(s) are done and anything that blocks a release is fixed and committed.
- [x] Card C decided (10 November: LuciDin keeps NUMPAD 1 / 2): the hub's NUMPAD 1 / 2 sit on the game's debug-only camera-shake actions (`DebugCameraShake`,
      `DebugDecreaseCameraShake`; not in the Controls list). Accept as is, or move them (then update `KNOWN_BINDS` in the builder and the README).
- [ ] LuciDin's preset packs are committed in `tools/release/presets/` (Pack 1 Demo done 13 November, CRD-031; Packs 2-4 ship
      only once committed).
- [ ] Every portal world has a default MHE in `manual_exits.lua` (CRD-031: 22 worlds + the failsafe, 13 November);
      `python tools\dev\tests\test_default_mhes.py` passes.
- [ ] The installed `manual_exits.lua` is copied back into the repo if any MHE was recorded since (`git diff` shows it), and committed.
- [ ] Every change to ship is committed (the builder reads **HEAD only**; a working-tree file never reaches the zip).

## 2. Nexus page and URL (LuciDin)

1. On Nexus Mods, create the mod page for Abiotic Factor (it can stay unpublished / hidden while you set it up). Title, summary and
   description: from `tools/release/nexus-description.md`. Category: probably "Gameplay" or "Utilities"; requirements: UE4SS for
   Abiotic Factor (mod 35). Tags and images as you like.
2. Copy the page's URL (`https://www.nexusmods.com/abioticfactor/mods/<number>`).
3. A session pastes it into `PORTAL_HUB_NEXUS_URL` in `tools/PortalHubConfig/install_check.py` (the line under the
   `TODO(CRD-015, LuciDin)` comment), runs the GUI tests, and commits it through the approval path.

## 3. Build

    python tools\release\build_release.py --final

- `--final` refuses to build while the Nexus URL is empty. Without it you get a test build with a warning.
- It builds the config editor exe from HEAD's sources (PyInstaller, about a minute) and checks that every committed still
  (`previews\`) and `assets\scientist.png` are inside it, strips the dev keys from the packaged `main.lua` (the repo file keeps them),
  names any preset that turns forced completion on (a note), runs the syntax check and `test_hub_client_mode.py` +
  `test_hub_reload.py` on the packaged copy, checks each download's own allowlist, scans every file for third-party and private names,
  and prints the key binds that ship.
- Output (git-ignored), per download: `Releases\1.0.0\<zip name>.zip` (a test build: `Releases\testing\`; the builder first removes
  its own older 1.0.0 zips there), `Release\<zip name>-files.txt` (path, size, SHA-1; not inside the
  zip) and the unpacked copy in `Release\stage*\`. The last lines list every zip with its file count, size and SHA-1,
  and the commit. Record them in the CRD-035 bullet of `docs/handoff.md`.
- Expected key binds: NUMPAD 1 and NUMPAD 2 only.
- Before any build or commit: `python tools\dev\lua_syntax_check.py mod\PortalHub\Scripts\main.lua`, the hub tests in `tools\dev\tests`,
  `tools\PortalHubConfig\tests\*` and `python tools\release\tests\test_build_release.py`.

## 4. Install the zip into the game (LuciDin's beta install)

The game install is LuciDin's **beta install** (CRD-024): stock UE4SS 1.25.0 with `GuiConsoleEnabled = 1`, the probe, worlds A-D and the
hub. A session installs only on his yes, and says what it changed.

1. **Back up first:** copy `<game>\AbioticFactor\Binaries\Win64\ue4ss\Mods\PortalHub\` whole to
   `<game>\AbioticFactor\Binaries\Win64\hub_backup_<date>_pre-1.0\` and `mods.txt` beside it.
2. **Copy the installed `manual_exits.lua` back into the repo** if it differs from the repo's (it holds recordings); commit it
   and build again before installing. Never copy over it unseen.
3. Unzip the main zip into `<game>` exactly as the README says (its `AbioticFactor\` merges with the game's): the hub's scripts and
   the three `PortalHubLooks_P` files. Unzipping replaces only `main.lua`, `slots.lua` and `manual_exits.lua` (no `config.lua` or `designs.lua` ships, LuciDin 26 Nov):
   back up his `manual_exits.lua` first. Keep his own `config.lua`, or move it aside for a clean no-config start (the hub logs
   `no config.lua yet`), or use a pack's preset (say which).
4. Teaser worlds: unzip the World A-D zip into `<game>` too. The installed `World?_P.*` should already be byte-identical; compare the
   SHA-1s with `Release\PortalHub-1.0.0-World-A-D-files.txt` (and Pack 4's list: the same twelve files).
5. Check the installed hub files against `Release\PortalHub-1.0.0-files.txt` (SHA-1) and that `mods.txt` has `PortalHub : 1`. Switch
   the probe off (`CordonaProbe : 0`) for a release-like run.
6. Unzip the Config Editor zip into `<game>` (it lands in `Binaries\Win64\ue4ss\PortalHubConfig\`), double-click
   `PortalHubConfig.bat` there, check that the install line says INSTALLED, that the Portal Designer shows its stills and the scale preview's scientist, and look at the SmartScreen prompt
   (More info > Run anyway), so the README's words match what players see.

## 5. Smoke test (LuciDin runs the game; a session reads `UE4SS.log`)

Use the **CordonaCorp** or **Mod Testing** save, never `stahp`.

| Key | Run it in | What it logs |
|---|---|---|
| (none, load the save) | Main menu > CordonaCorp | `loaded - NUMPAD 1 respawn portals, NUMPAD 2 remove them` with **no** `END` in it; `client mode: on`; `tracker: watching N custom world area(s)` |
| (walk in) | Portal room | `N of N configured portal(s) spawned`; `hum volume (dynamic) x... on N hub pad(s)`; every configured slot shows its portal |
| END | Anywhere | Nothing. No `Hub Exits test` message on screen, no log line (the dev key is gone) |
| (use a hub portal, then the world's exit) | Portal room > a base-game world (the Train on A-4, `exits: game`) | `hub exits: ... entered train_start through hub portal hub_A4`; the exit lands where the game sends you |
| (use the MHE) | Inside the Train | `hub exits: ... used the MHE of train_start, to hub_A4`; you land in front of hub portal A-4 |
| (manual portal) | A slot set to `manual` (Far Garden on B-1 in the beta config) | `used the manual portal of anteverse_a_start, back to hub_B1` on the way back |
| (teaser world) | Portal room > World B (C-2) | `worlds: world_b_start is ready after ... s, hub portals to it are on`; the trip in and back works |
| NUMPAD 2 | Portal room | `removed N pad(s)`; the hub portals vanish |
| NUMPAD 1 | Portal room | `NUMPAD 1 pressed`, then `N of N configured portal(s) spawned` again |
| Ctrl + O > Restart All Mods | Portal room | The `loaded - ...` line again, then the spawn line; no `Ref was not function` |
| (save inside World B, load it) | World B | `hold: ... held in place until it is ready`, then `hold: the world is ready`; the hub portals spawn at once (CRD-028); World B's pad works right away |
| (quit) | — | Search the whole log for `Ref was not function` and `error`: none expected |

Afterwards: put the probe back on if the next two-player test needs it (`CordonaProbe : 1`), and say what is installed now.

## 6. Upload (LuciDin)

1. Nexus page > Manage > Files: upload `Releases\1.0.0\PortalHub-1.0.0.zip`. Name "Portal Hub 1.0.0", version `1.0.0`, category Main
   Files. Description: one line, e.g. "Portal Hub 1.0: the hub mod and its content pak (blank: no portals of its own)."
   Then, as **Optional** files: `Releases\1.0.0\PortalHub-1.0.0-Config-Editor.zip` ("Config Editor 1.0.0", the unsigned exe with its source),
   `Releases\1.0.0\PortalHub-1.0.0-World-A-D.zip` ("World A-D teaser worlds") and each built pack, `Releases\1.0.0\PortalHub-1.0.0-Pack<N>-<name>.zip`,
   named e.g. "Pack 1 - Demo". The descriptions are at the end of `tools/release/nexus-description.md`.
2. Requirements tab: UE4SS for Abiotic Factor (mod 35), "Lua mod loader, 1.25.0 or later".
3. Publish the page.
4. Optional: download the uploaded file again and compare its SHA-1 with the builder's last line.
5. GitHub: push the release commits (LuciDin pushes). A tag `v1.0.0` on the built commit is optional.
6. **GitHub Release (LuciDin's own yes at the time; no session publishes it).** On the repo's Releases page: Draft a new release, tag
   `v1.0.0` on the built commit (the commit named in each `Release\*-files.txt`), title "Portal Hub 1.0.0", body: a short summary and a link to the Nexus
   page. Attach the **same zips** that went to Nexus (main, Config Editor, World A-D, every built pack); do not rebuild for it. Check
   each attached file's SHA-1 against the builder's list, then publish.
7. Tell the dispatcher it is out; the CRD-015 and CRD-035 rows in `docs/handoff.md` go to `done`.

## 7. Not in 1.0 (for the record)

Custom worlds as a supported feature (2.0, against the Full Understanding list), per-save config, the in-game portal console, a
trimmed debug key set, a signed exe.
