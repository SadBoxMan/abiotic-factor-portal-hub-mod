# Nexus page text for Portal Hub 1.0

For LuciDin to paste into the Nexus page (CRD-015). Nexus's description editor uses BBCode: the headings and lists below map to its
toolbar (or paste as plain text and format there). Change any wording you like; this file is a draft, not the page.

**Mod name:** Portal Hub (Cordona Corporations)

**Summary (one line):** Turns the Office Sector portal room into a real hub: fill its nine empty slots with portals to any of the game's
worlds, choose how each world's exits behave, and set it all up in a config tool (or by hand in a file).

---

## Description

**Cordona Corporations Portal Hub** turns the portal room in the Office Sector into a real hub. Extra portals fill the room's nine empty
slots, and each one can lead to any of the game's portal worlds, with its own look, light colour and brightness.

**What it does**
- Up to nine extra portals in the portal room, each to a world of your choice (the DLC areas excepted).
- **Exit modes** per portal: leave a world the game's way, always back to the hub, per player (dynamic), or through a **Manual Hub Exit**.
- **Manual Hub Exits**: an extra exit portal inside a world that always leads back to the hub (one in every portal world, placed by hand),
  with a **Failsafe Exit** in the portal room for worlds that have no hub portal.
- The portal hum gets quieter as you add portals (or set it yourself).
- **Portal Hub Config Tool** (P.H.C.T., Windows, a separate optional file; completely optional, but highly recommended): click a slot,
  pick a world, look, light and exit mode, then save. Its Portal Designer builds your own portal looks. It checks your install too.
- **Or by hand:** the main file includes `config.example.lua`, a fully commented guide for setting the portals up in a file.
- The Geo and custom portal rings come in the main file (its content pak).
- Starts **blank**: you choose the portals. Or grab one of the author's **presets** (optional files): Preset 1 Demo, Preset 2 Story,
  Preset 3 Builder Worlds, Preset 4 Custom Worlds.
- **2.0 teaser** (the Custom World Demo, World A-D: its own optional file and also in Preset 4): four small custom worlds (unsupported in 1.0), a first look at
  connecting worlds that are not in the game.

**Requirements**
- Abiotic Factor v1.5.0
- [UE4SS for Abiotic Factor](https://www.nexusmods.com/abioticfactor/mods/35), 1.25.0 or later

**Install:** install UE4SS first. Then either
- **Vortex:** install the main file (and any optional ones) with Vortex. It deploys them to the right places and switches the mod on
  (it adds `PortalHub : 1` to `mods.txt` itself). The README shows how to add the config tool to Vortex's Tools.
- **By hand:** unzip the main file into `<game>\AbioticFactor\` (every zip starts with its `Binaries` / `Content` folders), then add
  `PortalHub : 1` to `Binaries\Win64\ue4ss\Mods\mods.txt` above `Keybinds : 1` (UE4SS starts only the mods listed there). Unzip the
  config tool the same way and start `Binaries\Win64\ue4ss\PortalHubConfig\PortalHubConfig.bat`.

The README on the project's GitHub page has every step, the by-hand config, the exit modes and the known issues.

**Keys:** NUMPAD 1 respawns the hub portals, NUMPAD 2 removes them. That's all.

**Multiplayer (experimental):** the host's hub runs the portals for everyone; joining players don't need the mod for the game's own
worlds. Tested in two two-player sessions so far, so please report what you see.

**The config tool is an unsigned exe**, so it is its own file, not part of the main file. Windows may warn about it (More info > Run
anyway). Its full Python source is included in the same zip.

**Known issues:** see the README. In short: the **hub** exit mode and the true-exit buffs option are not tried in game yet; on very rare
occasions UE4SS stops all delayed actions (restart the game); custom worlds are a preview.

**Credits**
- By SadBoxMan (LuciDin), made with the help of Claude Code.
- Runs on UE4SS by the UE4SS team. Abiotic Factor by Deep Field Games; this mod is not made or endorsed by them.
- The world pictures in the editor are the game developers' art (from the Abiotic Factor wiki), shown for recognition only.

**Licence:** CC0 1.0 (public domain). Take it apart, change it, reuse it; credit welcome, not required. The project is on GitHub.

---

**File descriptions (Files tab):** Main file, `P.H.A.T. - Portal Hub Assignment Tool V1.zip` "Portal Hub Assignment Tool 1.0.0": the
hub mod, its content pak (the Geo and custom portal rings) and `config.example.lua` (blank, no portals of its own; no exe). Optional files:
`P.H.C.T. - Portal Hub Config Tool V1.zip` "Portal Hub Config Tool 1.0.0" (the Windows editor, unsigned exe, with its Python source);
`P.H.A.T. Custom World Demo V1.zip` "Custom World Demo" (World A-D, 2.0 preview, unsupported); one per preset:
`P.H.A.T. Preset 1 - Demo V1.zip` (the flagship sample), `P.H.A.T. Preset 2 - Story V1.zip`, `P.H.A.T. Preset 3 - Builder Worlds V1.zip`,
`P.H.A.T. Preset 4 - Custom Worlds V1.zip` (with the World A-D files). Upload only the presets that were built. The GitHub Release
carries the same files.
