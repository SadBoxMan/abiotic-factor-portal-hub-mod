# Portal Hub 1.0 for Abiotic Factor

*Cordona Corporations Portal Hub*: turns the portal room in the Office Sector into a real hub. Extra portals fill the room's nine empty
slots, and each one can lead to any of the game's portal worlds. The Portal Hub Config Tool (its own download) sets it all up, so you
never have to touch a file by hand. It is **completely optional (but highly recommended)**: you can also set the portals up in a file
(section 3b).

- Made for **Abiotic Factor v1.5.0**, with **UE4SS for Abiotic Factor 1.25.0** or later. The config tool needs Windows 10 or later,
  as the game does.
- Works with the game's own worlds. No game files are replaced: the hub is a UE4SS Lua mod.
- Starts **blank**: only the game's own portals, until you add yours. Every portal world already has a Manual Hub Exit (section 5).
- **The author's four presets are built in:** Vortex's installer can start you on one, so you see the hub at work on your first start,
  and the config tool's **PROFILES** tab loads any of them later (its **BACKUP** button saves your own setup first). P4 demos a 2.0
  teaser: four small custom worlds (World A-D), a download of their own. Custom worlds are unsupported in 1.0 (see section 7).

**The downloads** (on the mod's Nexus page and its GitHub Release; the files are the same in both places). Every zip starts with the
`Binaries` and / or `Content` folders that sit inside the game's `AbioticFactor` folder: install it with **Vortex**, or **unzip it into
`<game>\AbioticFactor\`** (section 2; section 1 says where `<game>` is) and its files land in the right places.

| Download | What is in it, inside `<game>\AbioticFactor\` |
|---|---|
| `P.H.A.T. - Portal Hub Assignment Tool V1.0.zip` (**main file, required**) | The hub in `Binaries\Win64\ue4ss\Mods\PortalHub\Scripts\` (with `config.example.lua`, for setting portals up by hand), the author's four presets in `Binaries\Win64\ue4ss\Mods\PortalHub\Presets\`, and the content pak, the three `PortalHubLooks_P` files (the Geo and custom portal rings) in `Content\Paks\~mods\`. Plus Vortex's installer questionnaire (the `fomod` folder and `vortex_override_instructions.json`: for mod managers only) |
| `P.H.C.T. - Portal Hub Config Tool V1.0.zip` (optional, highly recommended) | The config tool (editor), all in one folder: `Binaries\Win64\ue4ss\PortalHubConfig\PortalHubConfig\` (the program `PortalHubConfig.exe` and what it needs, the presets included; its Python source is on the project's GitHub page) |
| `P.H.A.T. Custom World Demo V1.zip` (optional) | The four 2.0 teaser worlds, twelve `World?_P` files in `Content\Paks\~mods\` (section 7) |

## 1. Install UE4SS first (not included)

UE4SS is someone else's tool, so it is in none of these zips. Get **"UE4SS for Abiotic Factor", version 1.25.0 or later**, from its Nexus
Mods page, https://www.nexusmods.com/abioticfactor/mods/35, and follow that page's install steps. When it is right, the game folder
has `AbioticFactor\Binaries\Win64\ue4ss\` with a `Mods` folder in it. Start the game once and quit, so UE4SS sets itself up.

The game folder is usually `...\Steam\steamapps\common\AbioticFactor` (in Steam: right-click the game > Manage > Browse local files).
Below, `<game>` means that folder.

**Optional: UE4SS's own window.** It is off in a fresh UE4SS install. To switch it on, open `<game>\AbioticFactor\Binaries\Win64\ue4ss\UE4SS-settings.ini`
in Notepad and change `GuiConsoleEnabled = 0` to `GuiConsoleEnabled = 1`. Ctrl + O then opens the window. It shows the log live and has
a **Restart All Mods** button, which applies config changes without restarting the game: handy for a quick try, but restart the game
before you play on (see Known issues). The hub works without it; you then restart the game after changing the config.

## 2. Install the Portal Hub

**Before you start:** right-click each downloaded zip > Properties > tick **Unblock** > OK (Windows otherwise marks the config tool's
program as downloaded, see section 3). Two ways to install; pick one.

### (a) With Vortex (Nexus Mods' mod manager)

1. Install `P.H.A.T. - Portal Hub Assignment Tool V1.0.zip` in Vortex like any mod (drag it onto the Mods page, or Mod Manager Download on
   Nexus). Vortex shows the **installer questionnaire**, page by page:
   - **Main Hub Mod**: what is always installed, then **Scrolling Text** ("We scrollin'?") and the **AI Use Disclaimer** (section 12).
   - **UE4SS:** is it installed? On "No, or not sure", a page says where to get it (section 1). The installer cannot look for other
     mods' files in this game, so it asks; the config tool checks for real when it starts.
   - **Portal Hub Config Tool:** have it, will download it, or no. On "No", a NOTICE page says that you will then change the portals
     by editing `config.lua` by hand (section 3b); go on with "I know what I'm doing". On either yes, a page shows the Vortex
     Tools steps (step 3 below), and they are installed as `Mods\PortalHub\How to add the config tool to Vortex.txt`.
   - **Install a preset?** "No Preset, thanks. I want to start fresh" keeps your `config.lua` as it is (or starts blank) and skips the
     next two pages. "Show me the options, I'd like to start with a preset" goes on to them, and the preset you pick **replaces your
     `config.lua`**: back yours up first if you want to keep it.
   - **[REDACTED]** (the Custom World Demo page, after "Show me the options"): is the Custom World Demo installed? "Nope" or
     "Yeah". Only P4 needs it.
   - **Presets** (after "Show me the options"): P1 - Grab-Bag, P2 - Plot-Centric, P3 - Portal Designer Demo or P4 - Custom World Demo (greyed out unless you said the Custom
     World Demo is installed; a page warns that custom worlds are a preview). It is written as `config.lua`, so it shows on your next
     start. With Vortex that `config.lua` then belongs to the mod: uninstalling or disabling the mod removes it, and after you change it
     in the config tool, Vortex asks on its next deploy whether to keep the change (keep it). To change presets later without that,
     use the config tool's PROFILES tab.
   - **Thank you**, with the link to the project's GitHub page, then three **Final Word** pages (Part 1/3 to 3/3).

   Enable it and deploy. Vortex puts the hub in `<game>\AbioticFactor\Binaries\Win64\ue4ss\Mods\PortalHub\` and the content pak in
   `<game>\AbioticFactor\Content\Paks\~mods\`, and it **adds `PortalHub : 1` to `mods.txt` itself**: no step 2 of the manual route. To
   answer the questions again later, use Reinstall on the mod in Vortex.
2. Install the others you want the same way: `P.H.C.T. - Portal Hub Config Tool V1.0.zip` and the Custom World Demo.
3. **The config tool in Vortex's Tools menu (optional):** a mod cannot add itself to Vortex's Tools, so this is a one-time step by
   hand. On Vortex's Dashboard, in the Tools panel, click **Add Tool** (or the `...` menu > Add) and fill in:
   - **Name:** `Portal Hub Config Tool`
   - **Target:** `<game>\AbioticFactor\Binaries\Win64\ue4ss\PortalHubConfig\PortalHubConfig\PortalHubConfig.exe` (the program itself)
   - **Command Line:** leave empty. **Start In:** `<game>\AbioticFactor\Binaries\Win64\ue4ss\PortalHubConfig\PortalHubConfig\`
   - **Environment Variables:** none. **Icon:** leave it, or pick the program (`PortalHubConfig.exe`) to use its icon.
   - **On Start:** Nothing (or Hide Vortex, restore when closed). **Run in shell:** off (that is for console programs; the tool has a
     window). **Run detached:** on (the default), so closing Vortex does not close the tool.

   Then start it from the Tools panel. It finds the game through Steam as always and saves `config.lua` in the hub's `Scripts` folder.
   Vortex does not manage that file (it is not in any zip), so a later deploy never touches your portals.
4. Start the game and load a save (section 2c).

### (b) By hand

1. With the game closed, unzip `P.H.A.T. - Portal Hub Assignment Tool V1.0.zip` into `<game>\AbioticFactor\` (the folder that already has
   `Binaries` and `Content` in it), merging its `Binaries` and `Content` folders with the ones there. This puts the hub in
   `<game>\AbioticFactor\Binaries\Win64\ue4ss\Mods\PortalHub\` and its content pak (the three `PortalHubLooks_P` files: the Geo portal
   rings and the Rift's colour) in `<game>\AbioticFactor\Content\Paks\~mods\`. Keep those three files together. The presets land in
   `Mods\PortalHub\Presets\` (section 7). The zip's `fomod` folder and `vortex_override_instructions.json` are for mod managers only:
   leave them out, or delete them from `<game>\AbioticFactor\` afterwards (they do nothing there).
2. **Switch the mod on:** UE4SS starts only the mods listed in its `mods.txt`. Open
   `<game>\AbioticFactor\Binaries\Win64\ue4ss\Mods\mods.txt` in Notepad and add this line **above** the `Keybinds : 1` line:

       PortalHub : 1

   (No zip carries a `mods.txt` or `enabled.txt`, so your own list of mods is never overwritten.)
3. **The config tool:** unzip `P.H.C.T. - Portal Hub Config Tool V1.0.zip` into `<game>\AbioticFactor\` the same way. It puts one folder,
   `<game>\AbioticFactor\Binaries\Win64\ue4ss\PortalHubConfig\PortalHubConfig\`, with the program in it: double-click
   `PortalHubConfig.exe` there (a desktop shortcut to it is handy).

### (c) First start

Start the game and load a save. A fresh install has no portals of its own (and no `config.lua` yet), unless you picked a preset in
Vortex's installer: add yours in the config tool (section 3), by hand in a file (section 3b), or load a preset (section 7). The hub
portals appear when the portal room loads.

**Upgrading from an earlier copy:** your portals (`config.lua`) and your saved designs (`designs.lua`) are not in the zip, so unzipping
never touches them, nor your profiles and backups (`Scripts\Profiles\`, `Scripts\Backups\`). It does replace `manual_exits.lua`,
which holds the Manual Hub Exit spots (section 5), `config.example.lua` and the presets: back up `manual_exits.lua` first if you
recorded or edited any, then put it back. With Vortex, answer "No Preset, thanks. I want to start fresh" on the installer's "Install a preset?" page to
keep your `config.lua`; "Show me the options, I'd like to start with a preset" replaces it with the preset you pick.

## 3. The config tool

Double-click `PortalHubConfig.exe` in `Binaries\Win64\ue4ss\PortalHubConfig\PortalHubConfig\` (with Vortex, start it from the Tools
panel, section 2a). The editor finds the game through Steam (or asks you for the folder) and checks the install first: UE4SS, the
hub's files and the `mods.txt` line. If something is missing it says what to do, and it won't edit anything until the hub
is installed. It only ever writes the hub's `config.lua` and `designs.lua` (your saved designs), and your profiles and backups beside
them (`Scripts\Profiles\`, `Scripts\Backups\`).

- **Portal Hub tab (the slots):** click an open slot to give it a world, a look, a light colour and brightness, and an exit mode (M.H.E., GAME, HUB or
  DYNAMIC; picking a world sets M.H.E.). A-1, A-2 and B-3 are the game's own Stone Garden, Torii and Cabin portals and are locked.
- **Portal Designer tab:** build your own portal designs, save them under a name, and pick them for any slot (below).
- **M.H.E. tab:** an on/off switch for each world's Manual Hub Exit.
- **Custom Worlds tab:** connect a world that comes in its own pak (advanced, see section 7).
- **Profiles tab:** load one of the author's presets, save your own setups, or go back to a backup (below).
- **SAVE CHANGES**, then restart the game to apply it. **Restart All Mods** in the UE4SS window works for a quick try (see Known issues).

### Profiles

A profile is a whole portal room setup: a `config.lua` kept as a file. The **PROFILES** tab lists them on the left, and the right side
shows the selected one's portal assignments (each slot's world, look and exit mode) before you load it:

- **Quick Presets:** the author's four presets (section 7), built into the tool. **P4 - Custom World Demo** can only be loaded
  when the Custom World Demo's twelve files are in `Content\Paks\~mods\` (the tool checks).
- **Your profiles:** **SAVE PROFILE** keeps the setup as it is in the editor (unsaved changes too) as
  `Scripts\Profiles\<name>.lua`. Besides the profile's name it asks, both optional, for a **Personnel Name** and a **Role** (one of
  the game's jobs; a Defense Analyst also picks a rank). They are kept as comment lines at the top of the file, and the preview shows
  who saved the profile beside its name. The author's presets show their own authors: P1 J.C. Cordona, Chairman & CEO of Cordona
  Corporations; P2 Cpt. Jules Barnes, Cordona Corp. Security Force; P3 Dr. Lucille Dinsley, Human Testing Program Supervisor; P4 Lyle
  Traverson, Portal Exploration Team Specialist.
- **Backups:** **BACKUP** (right of SAVE PROFILE) copies your `config.lua` as it is on disk to
  `Scripts\Backups\config-backup-<date>-<time>.lua`. Backups are listed here too, so one click loads yours back.
- **LOAD PROFILE** writes the profile into `config.lua`. It asks once, "Overwrite your current profile with <name>?" (and warns
  when you have unsaved changes); it no longer offers a backup, so press **BACKUP** first if you want one.
- **Deleting:** hover over one of your profiles or backups and click its **X**. It asks first and moves the file to the Windows
  Recycle Bin, so you can still get it back from there. The Quick Presets can't be deleted, and `config.lua` is never touched.

A profile is `config.lua` only: your saved designs (`designs.lua`) stay as they are, and a portal whose design you have since deleted
is marked in the preview. Loading writes `config.lua`, never `config.example.lua`. Restart the game to apply it.

### The Portal Designer

A design is a portal of your own, under a name you choose. It replaces the pad's own look. The hub ships with none: the list starts
empty, and the editor creates `designs.lua` when you first save. Click **NEW**, then pick:

- **Ring**, in three groups:
  - **The game's portals:** the game's own ring materials (Friendly, Garden, Torii, Salem, Shadowgate, Botanical, the Mall door), each
    starting at its game portal's size (the Mall door at half), plus **Tiny** (a glow) and **Rift** (the game's rift with a crack you can
    size and colour, white by default; the colour needs the content pak).
  - **Geo:** our own rings (Arched door, Gothic arch, Square, Door, Round, Oval); **Interior** picks how the inside looks, from an opaque
    swirl (Conchoidal, Colloform) to a window (Reniform, Prismatic). Geo rings come from the content pak; without it, those portals keep
    the plain look.
  - **Special:** **Black Hole** (black until you pick a colour) and **Lightning Sphere**. Both are round: their width is their size.
- **Size:** width and height in metres, as you see it.
- **Colour:** the ring's default until you pick one. **Scene:** the picture seen through the ring (for the rings that show one; a new
  design starts on the Facility offices).
- **Height above the pad:** where its centre sits, in cm. Left on its usual place, a ring stands just above the pad, and Tiny and Rift
  sit where the game's own Tiny and Rift do. An MHE (section 5) takes the same height unless you give it its own.

The right side shows a **preview**, the portal as the game draws it, shot in game in grey and in the seven colour boxes (a custom colour
can't be shown there: the preview stays grey), and a **scale preview**: the portal beside the game's scientist, at the player's real
height, to the same scale. A portal's Manual Hub Exit turns to face you as you walk around it (door and arch shapes stay put; hub portals
never turn).

**DUPLICATE**, **RENAME** and **DELETE** (it asks first) work on the selected design. Renaming updates every slot that uses it; deleting
puts those slots back on the Default Portal look. Your designs appear at the bottom of every slot's **PORTAL DESIGN** list. **SAVE CHANGES** writes
them to `designs.lua` beside `config.lua`; a slot that uses one says `design = "Your name"` in `config.lua`. A portal's Manual Hub Exit
always takes that portal's design.

The author's nine demo designs (`DEMO: ...`, the ones P3 uses) come with Portal Hub (`Mods\PortalHub\Presets\demo-designs.lua`).
The editor lists them (under **DEMO DESIGNS** and in every look list) while your `config.lua` was made from P3, by the installer or
from Quick Presets; otherwise it lists only the ones a portal uses. They can't be changed in the editor: **DUPLICATE** makes your own
copy to change. A design of your own with the same name takes its place, and the hub still draws any demo design a portal names.

**The exe is not signed.** Windows SmartScreen may say "Windows protected your PC". Click **More info**, then **Run anyway**. To stop it
asking, right-click the downloaded zip **before extracting it** > Properties > tick **Unblock** > OK, then extract again. Some antivirus
tools flag unsigned programs made with PyInstaller. The editor's full Python source is on the project's GitHub page
(`tools/PortalHubConfig/`): if you have Python with Tkinter, you can run it from a copy of the repository instead
(`pyw PortalHubConfig.py` in that folder).

### 3b. Setting portals up by hand (no config tool)

The config tool is completely optional (but highly recommended). Without it, set the portals up in a file:

1. In `<game>\AbioticFactor\Binaries\Win64\ue4ss\Mods\PortalHub\Scripts\`, copy `config.example.lua` and name the copy `config.lua`.
2. Open `config.lua` in Notepad. Every setting is explained in it, with the IDs of all the worlds and commented examples. To make a
   portal, remove the two dashes (`--`) in front of an example line in `portals` (or write your own), for example:

       { slot = "A-3", name = "Dunkeltaler Forest", destination = "signal_start", exits = "manual" },

3. Save it as plain text (Notepad's UTF-8 is fine) and restart the game.

Good to know: the hub reads `config.example.lua` itself while there is no `config.lua` (as shipped it adds no portals), and `config.lua`
always wins once it exists. A typo in the file stops the hub with an error in `UE4SS.log` naming the line. An update replaces
`config.example.lua` but never `config.lua`, so keep your setup in `config.lua` (with Vortex, editing `config.example.lua` would also
change Vortex's own copy of it). The config tool opens a `config.lua` you wrote by hand like any other, and on its first save with no
`config.lua` yet it starts from `config.example.lua` and writes `config.lua` (never the example). A preset (section 7) is a finished
`config.lua` too: picking one in Vortex's installer writes it as `config.lua`.

## 4. Exit modes: where a world's own exits take you

The hub always takes you **into** a world. Each portal's exit mode says what happens when you use that world's **own** exits:

| Mode | What the world's exits do |
|---|---|
| **game** (default) | What they always do. The hub portal only takes you in. |
| **hub** | Take everyone back to this hub portal, however they came in. |
| **dynamic** | Per player: if you came in through the hub portal, you leave to it. If you came the game's way, you leave the game's way. |
| **manual** | This hub portal leads to the world's **Manual Hub Exit** (below). The world's own exits stay the game's. |

Set it per portal in the editor, where **manual** is called **M.H.E.** and is what picking a world starts with (or `exits = "hub"` on a
portal in `config.lua`; a portal with no `exits` uses **game**). With **manual**, the **Buffs** switch also gives you the buffs of the
world's true exit at the Manual Hub Exit. It is off by default because it makes the game much easier.

**Force complete (GATE Arch Defense Facility and Some Distant Shore only).** The game never lifts the portal sickness in these two
worlds, so your equipment stays locked there. With a portal to one of them selected, the editor shows a **Force Complete** switch next to
Buffs (`forceComplete = true` on the portal in `config.lua`). Switched on, the hub lifts the sickness in that world for good in this save.
It changes no story or rewards: the game's own flag is never set. It is off by default. To undo it, switch it off (or remove the portal):
the sickness comes back the next time you load the save.

## 5. Manual Hub Exits and the Failsafe Exit

A **Manual Hub Exit (MHE)** is an extra exit portal placed inside a world that always leads back to the hub. 1.0 ships an MHE in
**every portal world** the editor offers (22 worlds), each placed by hand by the author. A world with an MHE gets that portal whether or
not a hub portal leads there:

- If a hub portal leads to that world, the MHE takes you back to it. For the game's homes, it takes you to their own portal in the hub room.
- If no hub portal leads there, the MHE takes you to the **Failsafe Exit**: an invisible landing spot on the top tier of the portal room.

Switch a world's MHE off on the editor's M.H.E. tab (`mhe = { train_start = false }` in `config.lua`). The spots are kept in
`Mods\PortalHub\Scripts\manual_exits.lua`, one line per world (`[arrival pad id] = { x, y, z, yaw }`). You may edit it; restart the game (or type
`ph_reload` in the game's console, section 6) to use the changes. A world set to **manual** with no MHE recorded falls back to **game**.

## 6. Console commands

The hub has no keys. If the hub portals are missing, restart the game (or Restart All Mods). The host can also
type these in the game's console (UE4SS's console enabler switches it on):

| Command | What it does |
|---|---|
| `ph_reload` | Respawns the hub portals and reads `manual_exits.lua` and `designs.lua` again. |
| `ph_unload` | Removes the hub portals until `ph_reload` or the next load. |

They work for the host only: in someone else's game they do nothing, because the portals are the host's.

## 7. Presets and the 2.0 teaser worlds (optional)

A preset is a ready-made `config.lua` by the author that fills the portal room: simply a way to see how the mod works as fast as
possible. All four come with the main download, in `Binaries\Win64\ue4ss\Mods\PortalHub\Presets\` (beside `Scripts`), and inside the
config tool:

| Preset | File | What it is |
|---|---|---|
| P1 - Grab-Bag | `pack1-demo.lua` | The flagship sample: nine varied optional worlds, no major story spoilers, every portal leading back through its world's Manual Hub Exit |
| P2 - Plot-Centric | `pack2-story.lua` | Nine worlds from the story, in story order (Far Garden to Shadowgate); contains story spoilers |
| P3 - Portal Designer Demo | `pack3-custom-portal-demo.lua` | Nine worlds, each through one of the author's demo portal designs (Geo rings, a white hole, a lightning sphere, a rift, Tiny, the Mall door, a Friendly ring): Far Garden, Flathill, The Train, North Pole, Dunkeltaler Forest, The World in the Mirror, The Pool Room, Some Distant Shore, Furniture Store |
| P4 - Custom World Demo | `pack4-custom-worlds.lua` | The four 2.0 teaser worlds (World A-D) on slots C-1 to C-4 (needs the Custom World Demo download; unsupported preview) |

**The demo designs:** P3's nine designs (all named `DEMO: ...`) come with the main download in `Mods\PortalHub\Presets\demo-designs.lua`. The hub reads that file beside your own `designs.lua`, so any portal may use a demo design by name; a design of your own with the same name wins. Nothing writes your `designs.lua` for them, and an update replaces `demo-designs.lua` (keep designs of your own in `designs.lua`).

**Three ways to use one:** pick it in Vortex's installer (section 2a); load it in the config tool's **PROFILES** tab (section 3,
Profiles; press **BACKUP** first to keep your own setup); or by hand: back up `Mods\PortalHub\Scripts\config.lua` (if you have one yet),
copy the preset from `Mods\PortalHub\Presets\` over it, keeping the name `config.lua`, and restart the game. You can change it in the
editor afterwards like any other config.

**The 2.0 teaser worlds:** custom worlds (worlds that ship their own pak, not part of the game) are what Portal Hub 2.0 is about. The code
is already in 1.0, and four small demo worlds (World A-D) come in `P.H.A.T. Custom World Demo V1.zip`, a download of its own (so you can look at them
on their own too). **They are unsupported in 1.0:** expect rough edges, and please don't report them as bugs. Install it with Vortex or
unzip it into `<game>\AbioticFactor\`: this puts four sets of three files (`WorldA_P.pak/.ucas/.utoc` ... `WorldD_P.*`) in
`<game>\AbioticFactor\Content\Paks\~mods\`. Install them before you use P4, or its portals lead nowhere.

## 8. Multiplayer (experimental)

The hub runs on the **host**. The host's portals, exit modes and MHEs apply to everyone in the game. Joining players don't need the hub
to use the host's portals to the game's own worlds. This has been tested in two two-player sessions only, so treat it as experimental and
please report what you see.

If a joining player **also** has the hub installed, their hub notices that it is not the host and stands down ("client mode"). It
spawns no portals of its own and only sets the hum volume and portal looks on their own screen. **Custom worlds** (the teaser) need
every player to have the hub, the same world paks and the same worlds in their config, because a custom world is loaded on each
player's own machine.

## 9. Good to know

- **The hub's tracker** follows where you are, for custom worlds (lighting, title, fall rescue) and for showing the hub portals as soon
  as a save made inside a custom world has loaded. `tracker = false` in `config.lua` switches it off. Don't, unless asked: without it, a
  custom world's exit says "No Exit Found" for about 2.6 seconds after such a load, until the hub portals spawn.
- **Saves:** the hub adds its own flags to a save (a custom world's completion). Removing the hub leaves a few harmless unused names.
  Your save's own progress is not changed.
- **DLC areas:** Stone Garden and Torii need their DLC (Torii is part of the Supporter Edition). A hub portal leads there only if you own
  that DLC, or in multiplayer the host does (the game's own rule); otherwise the hub refuses it. The game's own portals on A-1 and A-2
  work as always.

## 10. Known issues

- **After Restart All Mods, restart the game before you play on.** Restart All Mods is fine for trying out config changes, but on
  UE4SS 1.25.0 it can leave a mod's old hooks or timers behind, and the game may crash later, even an hour on. The hub takes its own hook
  off when mods restart and runs all its timed work on the game thread; other mods may not.
- **"Ref was not function" in UE4SS's log** means UE4SS lost a queued action. In our tests it came right after a Restart All Mods. If the
  hub portals are missing, restart the game (or Restart All Mods); if the hub stops reacting, restart the game.
- **Rare crashes inside UE4SS** were seen in long test sessions with several mods installed. One cause was found and fixed in the hub (its
  timers ran Lua on a second thread at the same time as the game); a long test after the fix, with 11 Restart All Mods, had none. If the
  game crashes, a crash report in `%LOCALAPPDATA%\AbioticFactor\Saved\Crashes\` and UE4SS's `UE4SS.log` help us find out.
- **Loading a save made inside a custom world** may put you on its arrival pad rather than where you saved.
- **Not yet tried in the game:** the **hub** exit mode, the **Buffs** switch, and the true-exit buffs of worlds other than Far Garden.
  The Botanical Wing's return trip is untested (its two pads are the game's own link between the two halves).
- **Multiplayer:** see section 8. Portal looks and light colours you set may show differently on a joining player's screen. Saved
  designs are drawn on each player's own screen from their own `designs.lua`; a player without the content pak sees the plain look. Not
  yet tried with two players.
- **Most of the game's own portal looks always face you; for a hub portal that stays put, give it a design from the Portal Designer.**
- **Vortex's installer can't look for other mods** (UE4SS, the config tool, the Custom World Demo) in this game, so it asks you; the
  config tool checks them for real.
- **The old PowerShell editor** (`PortalHubConfig.ps1`) is retired. It knew nothing of exit modes or MHEs; use the new editor.
- **The editor is its own download** in 1.0 (no exe in the main mod, so a virus scanner's false alarm on the unsigned program never holds
  up the mod itself).

## 11. Removing it

With Vortex: disable and remove the mods in Vortex, then delete what Vortex does not manage: your `config.lua` and `designs.lua` in
`Mods\PortalHub\Scripts\` (if you want them gone), with its `Profiles\` and `Backups\` folders, and the `PortalHub : 1` line in
`mods.txt` if Vortex left it. By hand:
Delete `Mods\PortalHub\` (presets included), its line in `mods.txt`, the three `PortalHubLooks_P.*` files in `Content\Paks\~mods\`
and, if you installed them, the twelve `World?_P.*` files there.
Delete the editor's folder, `Binaries\Win64\ue4ss\PortalHubConfig\`. It keeps one small file in `%APPDATA%\PortalHubConfig\` (the game folder it found); delete that too if you like.

## 12. AI use

Portal Hub was made with heavy use of AI. Most of the code (the hub's Lua script, the Portal Hub Config Tool, the build scripts and the
tests) was written by Claude, Anthropic's AI, through Claude Code, in work sessions directed by the author, LuciDin (SadBoxMan). The
installer's first page gives the count of the project's commits made with Claude.

What LuciDin did himself:
- Designed, conceptualized, and directed the creation of this mod and the supplemental Configuration Tool. The name "Cordona
  Corporations" comes from his own unpublished works and is not an actual entity in our universe.
- M.H.E. (Manual Hub Exits) and failsafe exit scouted/placed by hand. Designs of custom portals refined from AI rough drafts by hand.
- Made the four presets in the config tool, built the four custom worlds (World A-D), and prepared the preview pictures.
- Performed extensive in-game bug testing. Some multiplayer testing was done but not fully proven.

Please report any in-game bugs to the Mod Author through the use of the Mod Page comments/forum.

The whole history of the work is public on GitHub.

## Credits and licence

- By **SadBoxMan (LuciDin)**, made with the help of Claude Code (section 12). *Cordona Corporations* is from the author's own unpublished
  works; it is flavour, not a real company.
- **UE4SS** by the UE4SS team, which this mod runs on. **Abiotic Factor** by Deep Field Games; this mod is not made or endorsed by them.
- The world pictures in the config editor come from the Abiotic Factor wiki and are the game developers' art, shown for recognition only.
  The editor's still pictures of the portal designs are screenshots from the game too (the Geo rings in them are ours), included with
  the author's OK.
- Some of the custom worlds' textures are from **CicadaMarrionette's Mega Model Pack** (https://lilithzone.itch.io/mega-model-pack),
  the rest are Unreal Engine's default editor textures. The Mega Model Pack's textures belong to their maker and are not covered by CC0.
- Everything else, meaning the mod, its content pak (the Geo rings: our own material), the config editor, the presets and the teaser
  worlds' own work, is released under **CC0 1.0** (public domain; see `LICENSE` in the project's GitHub repository). Take it apart,
  change it, reuse it. Credit is welcome but not required.

Bugs and questions: the mod's Nexus page (Posts and Bugs tabs).
