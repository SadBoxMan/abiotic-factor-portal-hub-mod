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
- Starts **blank**: you choose the portals. Or start on one of the author's four **presets**, built in: P1 - Grab-Bag, P2 - Plot-Centric,
  P3 - Portal Designer Demo (nine of the author's own portal designs), P4 - Custom World Demo. Vortex's installer asks which (if any), and the config tool's **Profiles** tab
  loads any of them later, saves your own setups and backs yours up first.
- **2.0 teaser** (the Custom World Demo, World A-D: its own optional file): four small custom worlds (unsupported in 1.0), a first look at
  connecting worlds that are not in the game. P4 uses them.

**Requirements**
- Abiotic Factor v1.5.0
- [UE4SS for Abiotic Factor](https://www.nexusmods.com/abioticfactor/mods/35), 1.25.0 or later
- The config tool: Windows 10 or later (as the game)

**Install:** install UE4SS first. Then either
- **Vortex:** install the main file with Vortex: its installer asks a few questions (UE4SS, the config tool, the Custom World Demo, a
  preset) and warns you where something is missing. Vortex deploys it to the right places and switches the mod on (it adds
  `PortalHub : 1` to `mods.txt` itself). Install the optional files the same way. The installer shows how to add the config tool to
  Vortex's Tools.
- **By hand:** unzip the main file into `<game>\AbioticFactor\` (every zip starts with its `Binaries` / `Content` folders; its `fomod`
  folder and `vortex_override_instructions.json` are for mod managers only), then add `PortalHub : 1` to
  `Binaries\Win64\ue4ss\Mods\mods.txt` above `Keybinds : 1` (UE4SS starts only the mods listed there). Unzip the config tool the same
  way and start `Binaries\Win64\ue4ss\PortalHubConfig\PortalHubConfig\PortalHubConfig.exe`.

The README on the project's GitHub page has every step, the by-hand config, the exit modes and the known issues.

**No keys.** If the hub portals are missing, restart the game (or Restart All Mods). The host can also type `ph_reload` (respawn
them) or `ph_unload` (remove them) in the game's console, which UE4SS's console enabler switches on.

**Multiplayer (experimental):** the host's hub runs the portals for everyone; joining players don't need the mod for the game's own
worlds. Tested in two two-player sessions so far, so please report what you see.

**The config tool is an unsigned exe**, so it is its own file, not part of the main file (a virus scanner's false alarm on it never
holds up the mod). Windows may warn about it (More info > Run anyway). Its full Python source is on the project's GitHub page, and it never
goes online by itself.

**Known issues:** see the README. In short: the **hub** exit mode and the true-exit buffs option are not tried in game yet; on very rare
occasions UE4SS stops all delayed actions (restart the game); custom worlds are a preview. Most of the game's own portal looks always
face you; for a hub portal that stays put, give it a design from the Portal Designer.

**AI use:** Portal Hub was made with heavy use of AI. Most of the code (the hub's Lua script, the Portal Hub Config Tool, the build
scripts and the tests) was written by Claude, Anthropic's AI, through Claude Code, in work sessions directed by the author, LuciDin
(SadBoxMan). What LuciDin did himself:
- Designed, conceptualized, and directed the creation of this mod and the supplemental Configuration Tool. The name "Cordona
  Corporations" comes from his own unpublished works and is not an actual entity in our universe.
- M.H.E. (Manual Hub Exits) and failsafe exit scouted/placed by hand. Designs of custom portals refined from AI rough drafts by hand.
- Made the four presets in the config tool, built the four custom worlds (World A-D), and prepared the preview pictures.
- Performed extensive in-game bug testing. Some multiplayer testing was done but not fully proven.

Please report any in-game bugs to the Mod Author through the use of the Mod Page comments/forum. The whole history of the work is public
on GitHub. (Nexus's own AI tag: the upload form asks for one; this text and the GitHub history are the evidence it asks for.)

**Credits**
- By SadBoxMan (LuciDin), made with the help of Claude Code.
- Runs on UE4SS by the UE4SS team. Abiotic Factor by Deep Field Games; this mod is not made or endorsed by them.
- The world pictures in the editor are the game developers' art (from the Abiotic Factor wiki), shown for recognition only.
- Some of the custom worlds' textures are from CicadaMarrionette's Mega Model Pack (https://lilithzone.itch.io/mega-model-pack), the
  rest are Unreal Engine's default editor textures. The Mega Model Pack's textures belong to their maker and are not covered by CC0.

**Licence:** CC0 1.0 (public domain), apart from the Mega Model Pack textures above. Take it apart, change it, reuse it; credit
welcome, not required. The project is on GitHub: https://github.com/SadBoxMan/abiotic-factor-portal-hub-mod

---

**File descriptions (Files tab):** Main file, `P.H.A.T. - Portal Hub Assignment Tool V1.0.zip` "Portal Hub Assignment Tool 1.0": the
hub mod with Vortex's installer questionnaire, its content pak (the Geo and custom portal rings), the author's four presets and
`config.example.lua` (no exe). Optional files: `P.H.C.T. - Portal Hub Config Tool V1.0.zip` "Portal Hub Config Tool 1.0" (the Windows
editor, unsigned exe, with the presets; its source is on GitHub); `P.H.A.T. Custom World Demo V1.zip` "Custom World Demo" (World A-D, 2.0
preview, unsupported; P4 uses it). The four separate preset zips of the earlier builds are gone (the presets are inside the main
file and the config tool). The GitHub Release carries the same three files.
