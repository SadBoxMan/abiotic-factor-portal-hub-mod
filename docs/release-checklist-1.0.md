# Portal Hub 1.0 release checklist (Saturday 14 November 2026)

For CRD-015. The builder is `tools/release/build_release.py`; the player README is `tools/release/README-player.md` (read on GitHub
and the Nexus page; no zip carries it); the Nexus page text is `tools/release/nexus-description.md`. **Publishing is LuciDin's:** he creates the Nexus page,
uploads the file and pushes to GitHub. Sessions only build, check and install on his word.

**Scope (LuciDin, 10 November):** 1.0 is the hub for the game's own worlds. The custom-world code stays in, unsupported, and the World
A-D paks ship as a "2.0 teaser" (the Custom World Demo download). Client mode ships as **experimental** multiplayer. The old `PortalHubConfig.ps1` is retired (deleted).
**Packaging (LuciDin, 13 November, CRD-031):** the main download is **blank** (no `config.lua` at all since 26 Nov: the hub starts with no portals and the editor makes it).
**One package with an installer (LuciDin, 28 November, CRD-053):** the main zip carries Vortex's installer questionnaire (FOMOD) and
the four presets (committed in `tools/PortalHubConfig/presets/`, also the config tool's Quick Presets in its PROFILES tab); the preset
zips are gone. The config tool stays its own zip (a virus-scan flag on the unsigned exe would quarantine the whole file) and so does
the Custom World Demo (players can look at the worlds on their own). Vortex cannot check other mods' files in this game, so the
installer asks (UE4SS, the config tool, the Custom World Demo) and the config tool checks for real.
**Split downloads (LuciDin, 14-15 November; built by CRD-035; three since CRD-053):** the package (the Lua mod, the presets, the
three-file `PortalHubLooks_P` content pak set and the installer), the config editor and World A-D. The **GitHub Release** at 1.0 carries
the same files as Nexus. UE4SS is never bundled (its Nexus page, mods/35, is linked).

**Layout (LuciDin, 26 November, CRD-051):** every zip's root holds `Binaries\` and / or `Content\`, the level inside
`<game>\AbioticFactor\` (his fix from CRD-029's fresh-install test: Vortex then deploys the main zip as its `ue4sscombo` type and adds
`PortalHub : 1` to `mods.txt` itself). Two install routes: (a) Vortex, no `mods.txt` step; (b) by hand, unzip into
`<game>\AbioticFactor\`, then add `PortalHub : 1` above `Keybinds : 1` in `ue4ss\Mods\mods.txt` (CRD-029: UE4SS does not switch an
unzipped mod on by itself). No README, LICENSE or FILES.txt inside (they live on GitHub; the files lists stay in `Release\`). Never a
`mods.txt`, `mods.json` or `enabled.txt`, and never `config.lua` or `designs.lua` (they would overwrite the player's own).
**Names (LuciDin, 26 Nov):** the three below (the package keeps the main zip's name, LuciDin 28 Nov); "V1" follows the version (LuciDin, 27 Nov: majors drop the trailing digits, subversions
one decimal place: 1.0.0 V1, 1.1.0 V1.1, 2.0.0 V2; the builder refuses a third digit; the config tool has its own internal version, now 1.13
(the exe's version info: CRD-059/CRD-060), and the P.H.A.T. its own, now 1.03 (CRD-061). Both zips carry the public number instead,
"V1.0" (PUBLIC_VERSION; LuciDin, 6 Dec: "Internally, 1.03. Publicly, this will be 1.0", "Everything says 1.0"), and so do the installer's
title and Vortex's version ("Both say 1.0"). **Format:** his hand-made main zip's: a folder
entry (0x10, stored) for every folder, folder by folder (each folder's files, then its subfolders), made-by version 6.3, files 0x80.
**By-hand config (LuciDin, 26 Nov):** the main zip ships `config.example.lua`, every portal commented out; the hub reads it while there is
no `config.lua`, and the config tool (completely optional, but highly recommended) starts from it and writes `config.lua`.

**Folders (LuciDin, 26 November):** the finished zips, and nothing else, go to `Releases\<public version>\` (one folder per version: `1.0.0`, now `1.0`, LuciDin 6 Dec; the builder never writes into
`1.0.0` or a `FINAL REVIEW` folder); a
`--worktree` test build's zips go to `Releases\testing\` (never uploaded). The builder's work files (staging folders, the
`*-files.txt` lists) stay in `Release\`. Both folders are git-ignored.

| Zip in `Releases\1.0\` | Allowlist, from the zip's root (the builder refuses anything else) |
|---|---|
| `P.H.A.T. - Portal Hub Assignment Tool V1.0.zip` (the package) | `main.lua`, `slots.lua`, `manual_exits.lua` and `config.example.lua` (no `config.lua`, no `designs.lua`: LuciDin, 26 Nov) in `Binaries\Win64\ue4ss\Mods\PortalHub\Scripts\`, the four presets and `demo-designs.lua` (P3's designs, read by the hub beside the player's `designs.lua`) in `Binaries\Win64\ue4ss\Mods\PortalHub\Presets\`, `PortalHubLooks_P.pak/.ucas/.utoc` in `Content\Paks\~mods\`; the installer: `fomod\info.xml`, `fomod\ModuleConfig.xml`, `fomod\How to add the config tool to Vortex.txt`, and `vortex_override_instructions.json` at the root (Vortex's UE4SS-combo mod type for the install) |
| `P.H.C.T. - Portal Hub Config Tool V1.0.zip` | the exe folder only, `Binaries\Win64\ue4ss\PortalHubConfig\PortalHubConfig\`: the exe, the stills the tool can show, the scientist picture and the presets (LuciDin, 5 Dec: no `.bat`, no source copy, no unused stills, no C runtime) |
| `P.H.A.T. Custom World Demo V1.zip` | `World[A-D]_P.pak/.ucas/.utoc` (four sets) in `Content\Paks\~mods\` |

**The installer's pages (LuciDin's order, 28 Nov; final form 5-6 Dec, CRD-058):** Main Hub Mod (required); Scrolling Text (one choice, "We scrollin'?", LuciDin 6 Dec); AI Use Disclaimer; UE4SS (asked; a warning page on "No,
or not sure"); Portal Hub Config Tool (have / will download / no; on no, a NOTICE page with one choice, "I know what I'm doing"; the Vortex Tools steps on yes, also installed
as a text file); Install a preset? (LuciDin, 28 Nov: "No Preset, thanks. I want to start fresh" skips the next two pages;
"Show me the options, I'd like to start with a preset" goes on, and the picked preset is written as `config.lua` over any existing one: "If they got this
far they should know the risks"); [REDACTED] (the Custom World Demo page, asked: "Nope" / "Yeah"; named so because Vortex's
Next button shows the next page's name); Presets (1-4; P4 greyed out unless the demo was said to be
installed; a warning page when it is picked); Thank you (the GitHub link); Final Word Part 1/3, 2/3 and 3/3 (one "Acknowledged" each). `config.example.lua` is always the blank guide. The builder checks the pages, their order, the flags, the sources and the
destinations (`fomod_problems`); the AI use page's commit count is filled in at build time.

## 1. Before Saturday

- [ ] The last two-player test(s) are done and anything that blocks a release is fixed and committed.
- [x] Card C decided (10 November: NUMPAD 1 / 2; replaced 6 December, CRD-061): the released hub has **no key binds**. The host's console
      commands `ph_reload` / `ph_unload` replace NUMPAD 1 / 2; the dev keys stay in dev builds only, and the builder refuses a packaged
      hub with any key bind left.
- [x] LuciDin's four presets and `demo-designs.lua` are committed in `tools/PortalHubConfig/presets/` (CRD-031; moved there by CRD-053; P3 = Custom Portal Demo, LuciDin 28-29 Nov, Builder Worlds dropped); the build needs all five files.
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
- It builds the config editor exe from HEAD's sources (PyInstaller, about a minute) and checks that every still the tool can show
  (from `previews\`), `assets\scientist.png` and the four presets are inside it, checks the package's installer (`fomod_problems`), strips the dev keys from the packaged `main.lua` (the repo file keeps them),
  names any preset that turns forced completion on (a note), runs the syntax check and `test_hub_client_mode.py` +
  `test_hub_reload.py` on the packaged copy, checks each download's own allowlist, scans every file for third-party and private names,
  and prints the key binds that ship.
- Output (git-ignored), per download: `Releases\<public version>\<zip name>.zip`, now `Releases\1.0\` (a test build: `Releases\testing\`, where it replaces zips of
  its own names). A build from HEAD **stops before building** if that folder already holds a zip of one of its names (zips made
  or checked by hand live there): pass `--replace` only once LuciDin says those may be replaced. It never removes any other file.
  `Release\<zip name>-files.txt` (path, size, SHA-1; not inside the
  zip) and the unpacked copy in `Release\stage*\`. The last lines list every zip with its file count, size and SHA-1,
  and the commit. Record them in the CRD-035 bullet of `docs/handoff.md`.
- Expected key binds: none (CRD-061). The console commands `ph_reload` and `ph_unload` ship instead.
- Before any build or commit: `python tools\dev\lua_syntax_check.py mod\PortalHub\Scripts\main.lua`, the hub tests in `tools\dev\tests`,
  `tools\PortalHubConfig\tests\*` and `python tools\release\tests\test_build_release.py`.

## 4. Install the zip into the game (LuciDin's beta install)

The game install is LuciDin's **beta install** (CRD-024): stock UE4SS 1.25.0 with `GuiConsoleEnabled = 1`, the probe, worlds A-D and the
hub. A session installs only on his yes, and says what it changed.

1. **Back up first:** copy `<game>\AbioticFactor\Binaries\Win64\ue4ss\Mods\PortalHub\` whole to
   `<game>\AbioticFactor\Binaries\Win64\hub_backup_<date>_pre-1.0\` and `mods.txt` beside it.
2. **Copy the installed `manual_exits.lua` back into the repo** if it differs from the repo's (it holds recordings); commit it
   and build again before installing. Never copy over it unseen.
3. Install the main zip exactly as the README says (Vortex, which runs the installer questionnaire, or unzipped into
   `<game>\AbioticFactor\`, its `Binaries` and `Content` merging with the game's): the hub's scripts, the presets and the three
   `PortalHubLooks_P` files. The questionnaire run is its own table (CRD-053's Vortex run). It replaces only `main.lua`, `slots.lua`,
   `manual_exits.lua` and `config.example.lua` (no `config.lua` or `designs.lua` ships, LuciDin 26 Nov):
   back up his `manual_exits.lua` first. Keep his own `config.lua`, or move it aside for a clean no-config start (the hub logs
   `no config.lua yet`), or pick a preset in the installer (say which).
4. Teaser worlds: install the Custom World Demo zip the same way. Compare the installed `World?_P.*` SHA-1s with
   `Release\P.H.A.T. Custom World Demo V1-files.txt`.
5. Check the installed hub files against `Release\P.H.A.T. - Portal Hub Assignment Tool V1.0-files.txt` (SHA-1) and that `mods.txt` has `PortalHub : 1`. Switch
   the probe off (`CordonaProbe : 0`) for a release-like run.
6. Install the config tool zip the same way (it lands in `Binaries\Win64\ue4ss\PortalHubConfig\PortalHubConfig\`), double-click
   `PortalHubConfig.exe` there (no `.bat` since 1.11: LuciDin, 5 Dec; with Vortex: add it to Vortex's Tools as the README's section 2a says and start it there), check that the install line says INSTALLED, that the Portal Designer shows its stills and the scale preview's scientist, and look at the SmartScreen prompt
   (More info > Run anyway), so the README's words match what players see.

## 5. Smoke test (LuciDin runs the game; a session reads `UE4SS.log`)

Use the **CordonaCorp** or **Mod Testing** save, never `stahp`.

| Key | Run it in | What it logs |
|---|---|---|
| (none, load the save) | Main menu > CordonaCorp | `loaded - console commands: ph_reload respawns the portals, ph_unload removes them` with **no** `dev keys` in it; `client mode: on`; `tracker: watching N custom world area(s)` |
| (walk in) | Portal room | `N of N configured portal(s) spawned`; `hum volume (dynamic) x... on N hub pad(s)`; every configured slot shows its portal |
| END | Anywhere | Nothing. No `Hub Exits test` message on screen, no log line (the dev key is gone) |
| (use a hub portal, then the world's exit) | Portal room > a base-game world (the Train on A-4, `exits: game`) | `hub exits: ... entered train_start through hub portal hub_A4`; the exit lands where the game sends you |
| (use the MHE) | Inside the Train | `hub exits: ... used the MHE of train_start, to hub_A4`; you land in front of hub portal A-4 |
| (manual portal) | A slot set to `manual` (Far Garden on B-1 in the beta config) | `used the manual portal of anteverse_a_start, back to hub_B1` on the way back |
| (teaser world) | Portal room > World B (C-2) | `worlds: world_b_start is ready after ... s, hub portals to it are on`; the trip in and back works |
| `ph_unload` (the game's console, as host) | Portal room | `removed N pad(s)`; the hub portals vanish |
| `ph_reload` (the game's console, as host) | Portal room | `N of N configured portal(s) spawned` again |
| Ctrl + O > Restart All Mods | Portal room | The `loaded - ...` line again, then the spawn line; no `Ref was not function` |
| (save inside World B, load it) | World B | `hold: ... held in place until it is ready`, then `hold: the world is ready`; the hub portals spawn at once (CRD-028); World B's pad works right away |
| (quit) | — | Search the whole log for `Ref was not function` and `error`: none expected |

Afterwards: put the probe back on if the next two-player test needs it (`CordonaProbe : 1`), and say what is installed now.

## 6. Upload (LuciDin)

1. Nexus page > Manage > Files: upload `Releases\1.0\P.H.A.T. - Portal Hub Assignment Tool V1.0.zip`. Name "Portal Hub Assignment
   Tool 1.0", version `1.0` (the public number, LuciDin 6 Dec), category Main Files. Description: one line, e.g. "The hub mod, its content pak and config.example.lua
   (blank: no portals of its own)." Then, as **Optional** files: `P.H.C.T. - Portal Hub Config Tool V1.0.zip` (name "Portal Hub Config Tool 1.0", version `1.0`; the unsigned exe; its
   source is on GitHub) and `P.H.A.T. Custom World Demo V1.zip` (World A-D). No preset zips any more (CRD-053). The descriptions are at the end of
   `tools/release/nexus-description.md`. The upload form's generative-AI tag (Nexus rules from 2 January 2027): the AI use text in
   the description and the GitHub history are the evidence it asks for.
2. Requirements tab: UE4SS for Abiotic Factor (mod 35), "Lua mod loader, 1.25.0 or later".
3. Publish the page.
4. Optional: download the uploaded file again and compare its SHA-1 with the builder's last line.
5. GitHub: push the release commits (LuciDin pushes). A tag `v1.0.0` on the built commit is optional.
6. **GitHub Release (LuciDin's own yes at the time; no session publishes it).** On the repo's Releases page: Draft a new release, tag
   `v1.0.0` on the built commit (the commit named in each `Release\*-files.txt`), title "Portal Hub 1.0.0", body: a short summary and a link to the Nexus
   page. Attach the **same zips** that went to Nexus (the package, the config tool, the Custom World Demo); do not rebuild for it.
   A drafted body and the exact `gh release create` command: CRD-051's notes (handoff, CRD-051 bullet). Check
   each attached file's SHA-1 against the builder's list, then publish.
7. Tell the dispatcher it is out; the CRD-015 and CRD-035 rows in `docs/handoff.md` go to `done`.

## 7. Not in 1.0 (for the record)

Custom worlds as a supported feature (2.0, against the Full Understanding list), per-save config, the in-game portal console, a
trimmed debug key set, a signed exe.
