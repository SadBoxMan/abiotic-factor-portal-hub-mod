# Portal Designer: saved designs in the editor and the hub (CRD-044, 15-16 November 2026)

Serves LuciDin's requests of 15 November: a PORTAL DESIGNER tab in the config editor where players build a portal, save it under a
name they can rename, and pick it in each slot's PORTAL LOOK list; still previews; and a scale preview with a scientist silhouette beside
the portal. The hub applies saved designs to hub portals, manual portals and MHEs. Builds on
[`portal-designs-2026-11.md`](portal-designs-2026-11.md) (CRD-037), [`portal-looks-deep-dive-2026-11.md`](portal-looks-deep-dive-2026-11.md)
(CRD-039), [`../docs/portal-heights.md`](../docs/portal-heights.md) (CRD-041), [`portal-scale-facing-tint-2026-11.md`](portal-scale-facing-tint-2026-11.md)
(CRD-042) and [`own-ring-material-2026-11.md`](own-ring-material-2026-11.md) (CRD-043). The stills are CRD-046's
([`portal-stills-2026-11.md`](portal-stills-2026-11.md)).

**LuciDin's rulings for this card:**
- 15 Nov: commit the built pak (`World Projects/Builds/PortalHubLooks_P.*`, whitelisted like World A-D) so the release builder ships it
  from HEAD; every hub portal and MHE sits at its look's height from his sheet (plain looks too).
- 16 Nov, after trying the first designer: **a design is a ring only** ("the Portal Designer should only be the Customizable rings, not
  the base game non-customizable variants"): a base look and a Geo ring don't combine, the Geo portals are new portals. **Geo rings and
  the game's ring materials are both kept**, the preview's shape matching each ring's still; **the Night Realm arch is dropped** (it needs
  rebuilding from the night door's parts); **the rings are grey by default** so the stills can be coloured with the chosen colour; the
  **player's height comes from the game's data**.
- 15 Nov (via CRD-046): all stills are committed; they are game screenshots, not CC0, shipped with his OK. Anything new that ships game
  assets needs his OK first.

## 1. The design format

**Two options were weighed** (15 Nov): a per-portal block in config.lua (CRD-043's `geo = { ... }` proposal) or named designs in their
own file. **Chosen: `designs.lua` beside `config.lua`** (`Mods/PortalHub/Scripts/designs.lua`), never inside the hub's code: named,
renamable designs for the dropdown, reused by any number of portals, and an MHE simply follows its portal's design name. It ships with
three examples; LuciDin replaces them with his default looks. The editor changes only the values it edits (comments and unknown fields
stay), as with config.lua.

**A portal names a design by its name; a value starting with `/` is still a plain game look**, so old configs don't change:

```lua
{ slot = "A-3", name = "Far Garden", destination = "anteverse_a_start", design = "Cordona Arch" },                -- a saved design
{ slot = "A-4", name = "The Train", destination = "train_start", design = "/Game/Particles/Niagara_Portal_Friendly_Orange.Niagara_Portal_Friendly_Orange" },   -- a game look
```

**The file** (a design is a ring; the pad's own look is hidden behind it):

```lua
return {
    ["Cordona Arch"] = {
        ring = "Arch_Col",            -- one of our 24 Geo rings "<Shape>_<Type>", or a game ring material "M_Portal_Garden"
        size = { 1.0, 2.0 },          -- width x height in metres, the ring as seen
        tint = { 0.7, 0.4, 1.0 },     -- colour 0-1 (grey x RGB); left out = grey
        scene = "TC_Portal_Alps",     -- the picture inside (Geo Col / Ren / Pri and the game rings that show one)
        params = { SwirlSpeed = -0.35 },  -- optional: any other number parameter of the ring material (by hand)
        height = 128,                 -- cm above the pad, the ring's centre
        mheHeight = 150,              -- optional: the height on this portal's MHE (LuciDin's Door rule)
    },
}
```

| Field | Default when left out | Notes |
|---|---|---|
| `ring` | none: **not a design** (the portal keeps the default look, logged) | Geo: shape (Arch, Gothic, Square, Door, Round, Oval) x type (Con, Col, Ren, Pri); game: the 10 below. `M_Portal_Arch` refused. |
| `size` | Geo: the shape's size (Arch / Gothic 1 x 2, Square 1 x 1, Door 1.75 x 3, Round 1.8 x 1.8, Oval 1.4 x 2); game: its size in the stills | the ring **as seen**; for a game ring the hub sizes the plane by size / fill (section 2) |
| `tint` | grey (each colour at its own grey level) | `PortalCenterColor`, `PortalCenterColor2`, `PortalEdge`, `DistortionEdge` = grey level x RGB |
| `scene` | the ring's own | `PortalTexture` |
| `height` | the ring's bottom 28 cm above the pad (centre = height / 2 + 28 cm) | |
| `look`, `scale`, `hide` | - | the first designer's fields (15 Nov): ignored by the hub (logged), kept as written by the editor |

**Names:** up to 40 characters, not starting with `/`, no line breaks, unique ignoring case; saved as `["Name"]` keys.

**The game's rings on the plane** (measured on the 15 Nov stills against the Geo rings, about 45 px per metre, plane 1.8 m):

| Ring | Shape as seen | Fills | Seen at (plane 1.8 m) |
|---|---|---|---|
| Friendly White, Friendly, Garden, Torii, Botanical Green / Red | round | 0.56 | 1.0 m |
| Salem, Shadowgate, Shadowgate Blue (no scene) | round | 0.89 | 1.6 m |
| Door (the Mall, `M_WorldPortal_Warehouse`) | square | 0.79 | 1.42 m |
| Night Realm arch (`M_Portal_Arch`) | draws nothing on the plane | - | dropped (LuciDin, 16 Nov) |

**Kept out (scope ruling, 15 Nov):** the window picture of the window looks, overlays, turn, the back face, Friendly's facing switch,
per-design pad light (the pad light stays per portal). On the polish list (section 7).

## 2. The hub (`mod/PortalHub/Scripts/main.lua`)

One new main-chunk local, the table `Designs` (the chunk had 13 free; 12 now). Everything else is table fields.

| Step | What the hub does |
|---|---|
| Reading | `designs.lua` from disk at load and at every spawn (NUMPAD 1 included), as `manual_exits.lua` (UE4SS keeps a `require`d module); a BOM is skipped; a broken or missing file = no designs (one line). A change re-reads the portals. |
| A portal's `design` | `/...` = a game look; a name = that design; an unknown name, a design with no ring, an unknown ring or `M_Portal_Arch` = the default look, logged. Bad fields are named in one line and ignored; the ring still draws. |
| Drawing (`Designs.apply`) | the default look first (the fallback), the ring at the design's height, then the pad's own look hidden (`SetVisibility(false, false)`) **only once the ring is on**. A plain game look: its look at its sheet height. |
| The ring (`Designs.ring`) | `AddComponentByClass(StaticMeshComponent)`, `SetCollisionEnabled(0)` **before** any shape, `SetStaticMesh(/Engine/BasicShapes/Plane)`, `CreateDynamicMaterialInstance`, `SetMaterial(0, ...)`, square C (pitch 0, yaw 90, roll 90) at the look's spot, scale = size (a game ring: size / fill); colours = grey level x the tint (grey without one); scene into `PortalTexture`; `params` with `SetScalarParameterValue`. Any failure removes the component and the look stays. All calls proven in the lab (CRD-042 / CRD-043). |
| Our pak | a Geo ring is loaded only if `Content\Paks\~mods\PortalHubLooks_P.utoc` exists (a missing package is never asked for), by name with `AssetRegistryHelpers:GetAsset`, once per Lua state. Missing: one line per spawn, no ring, the look stays. Game rings: `StaticFindObject`, else `LoadAsset`. |
| Heights | `Designs.HEIGHTS` = LuciDin's sheet (a test keeps it equal to `docs/portal-heights.csv`) for plain looks; designs: an MHE's `mheHeight`, else `height`, else the ring's bottom 28 cm above the pad. |
| Who gets what | hub portals: their design. Mode-4 manual portals and standalone MHEs: **the design, light and height of the hub portal they lead to**, with `mheHeight`. An MHE with no hub portal and the Failsafe: the default look at its sheet height. Custom-world pads: unchanged. |
| Client mode | a client styles the host's portal in a slot its own config fills with the same destination, with its own design, `designs.lua` and pak. Untried with two players. |
| Player height | once per load, read-only: `CapsuleComponent:GetScaledCapsuleHalfHeight()`, logged as `player capsule: half height X cm, so the player stands Y cm tall`. |
| Rules kept | game thread only (spawn path), no new object scans, timers or watches (a test compares the counts), no new key. |

## 3. The editor (`tools/PortalHubConfig`)

- **PORTAL DESIGNER tab:** designs on the left (NEW starts from Arch Colloform; DUPLICATE; RENAME with every slot using it following;
  DELETE with a confirm, its slots back on the Default Portal look); the form: RING (24 Geo + 10 game rings), SIZE (another type of the
  same Geo shape keeps the size; another ring starts at its own), COLOUR (grey first), SCENE (only for rings that show one), HEIGHT with
  USUAL PLACE, an MHE height switch.
- **PORTAL LOOK** in the slot panel: "Game looks", then "Your designs"; a name not in designs.lua is kept and shown red; EFFECTS on a
  design opens it in the designer; slot cards take the design's colour (grey without one).
- **Saving:** designs.lua first (only when changed), then config.lua; `.bak`, no BOM, line ends kept; changed on disk asks Reload /
  Overwrite; an unreadable designs.lua is shown and never written.
- **Still:** `previews/Geo_<Shape>_<Type>.png` or `previews/M_<ring>.png` (CRD-046's folder and names; 4:3, 320 x 240), beside the tool
  first, then inside the exe; resized with a box filter to fill the box's height; **multiplied by the design's colour** (the stills are
  shot grey, so grey x RGB matches the game's rule; the scene inside is tinted too in the preview, not in game); a placeholder names the
  file it looked for. The ring stills become **RGBA** (CRD-047: grey ring, the green keyed to alpha): the editor reads PNGs itself
  (standard library; Tk 8.6 can't hand out a pixel's alpha), resizes alpha-weighted, multiplies only RGB by the colour and draws the
  result over the box by its alpha, so the background never takes the colour.
- **Scale preview** (`preview.py`, no Tk): our own scientist drawing (lab coat, goggles, clipboard; CC0) beside the ring's outline in its
  own shape (arch, gothic, rectangle, round, oval; a game ring round or square as in its still), one scale, a line per metre, the pad's base
  on the floor. **Player 192 cm**: the game's own capsule (below).

**The player's height, from the game's data (16 Nov):** `Abiotic_PlayerCharacter`'s capsule (`CollisionCylinder`) has
`CapsuleHalfHeight = 96`, so the player stands 192 cm (crouched: `CrouchedHalfHeight = 60` on its movement component). Read from the
cooked Blueprint (`Modding Tools\Abiotic\PAK Assets`, the 21 August copy, before v1.5.0) with UAssetGUI's command line and the game's v9.1
mappings, read-only, nothing extracted into the repo. The hub's log line confirms it on the current build the first time the portal
room loads (the engine default would have been 176 cm).

## 4. Packaging (the release build itself is CRD-035)

| Where | Change |
|---|---|
| `tools/release/build_release.py` | the main download ships `designs.lua` with the hub's scripts and `PortalHubLooks_P.pak/.ucas/.utoc` in `AbioticFactor\Content\Paks\~mods\` (from `World Projects/Builds` at HEAD; missing = build refused); allowlist and syntax check; the exe build adds `previews\` when the exported folder has one. Preset packs never carry the pak. |
| `install_check.py` | `designs.lua` optional (noted, never a block); a missing pak file is a **warning** naming the file(s) and where the three go. |
| `build_exe.bat` | adds `previews\` when the folder is there. |
| `.gitignore` | lets `World Projects/Builds/PortalHubLooks_P.*` in. |

The stills are all committed by CRD-046, so the HEAD-only builder takes them with the editor's folder.

## 5. Tests

| Suite | Checks | What |
|---|---|---|
| `tools/dev/tests/test_hub_designs.py` | 77 | the ring with the proven calls (order, collision first, GetAsset, square C), sizes (game rings by fill), heights, grey default, tint, scene, params, look hidden; plain looks at sheet heights; unknown names / rings / fields, the Night Realm arch, the old look fields; MHE and manual portal inherit; pak missing (no GetAsset, one line per spawn), ring load or collision failure, a missing game ring; re-read on NUMPAD 1; BOM; client mode with and without the pak; no new scans / timers / watches; editor-written designs; hub and editor know the same game rings; shipped designs.lua; heights = the sheet |
| `tools/PortalHubConfig/tests/test_designer.py` | 96 | designs.lua in place (comments, extras incl. the old fields, read-only entries, CRLF, BOM, new file); rings, sizes, shapes, scenes, the 192 cm player; preview maths; the tab end to end (new, rings, size keeping, colours, grey, scene, heights, duplicate, rename, delete, coloured 4:3 still, placeholder, outline shapes, save of both files, unreadable file) |
| `test_install_check.py` | 65 | pak missing / partly missing, designs.lua optional |
| `tools/release/tests/test_build_release.py` | 108 | allowlist for designs.lua, the pak, previews; packs never carry the pak; .gitignore |
| every other suite | unchanged | all pass |

## 6. In game

**Not run.** The card was retired (section 8) before the run. What the game did confirm:
- 16 Nov 01:58, beta install, hub 6ceacba: `3 saved design(s) in designs.lua` read at load, and `player capsule: half height 96.0 cm,
  so the player stands 192.0 cm tall`. That matches the cooked file, so the scale preview's 192 cm player is right on the current build.
- No slot named a saved design in that run, so no ring was drawn by the hub yet. The ring calls themselves are the lab's, proven in
  CRD-042 / CRD-043.

## 7. Left for later

**For the 2.0 "Custom Portal Designs" add-on pack:** our own Night Realm arch (from the night door's mesh and material parts, LuciDin 16
Nov); our own Niagara looks and cube maps in the same pak; a downloadable pack of LuciDin's designs (designs.lua is the format; today a
pack would replace the file, a merge is not built).

**Polish ideas (a list for LuciDin, not built; scope ruling 15 Nov):**
- the advanced Geo settings in the editor (swirl speed and direction, gothic point, glow, scene depth; `params` works by hand)
- the ring's back face, turn per design, per-design pad light
- a scene picture in the still preview (today the still keeps its own scene, tinted)
- import / export of single designs to share them

## 8. State at retirement (16 November, ~12:30)

LuciDin retired the card (via dispatcher 6): "retire card 44 until we resolve the actual tab of the GUI and get the last 3 custom
portal types up and running". The 3 types: **Black Hole** (from SnowFlurry's black-hole part), **Tiny** and **Rift**, as variants. The
next card is CRD-048.

**Committed (none pushed):** `ba0b850` (first build: designs.lua, hub, editor tab, previews, packaging, pak committed), `6ceacba` (a design
is a ring, grey by default, game rings sized by fill, Night Realm arch dropped, 192 cm player), `d4c5499` (RGBA ring stills: only RGB
takes the colour, alpha drawn over the box). No half-done code: everything written is in those three commits, so nothing was parked.

**What works (mock-tested; editor driven in tests and by hand):** the designs.lua format and its in-place editing; the Designer tab
(new, duplicate, rename with portals following, delete with a confirm; ring, size, colour, scene, height, MHE height); designs in each
slot's PORTAL LOOK list; the hub reading designs.lua, drawing the ring, hiding the pad's look, falling back without the pak, MHEs and
manual portals inheriting; the scale preview with the game's own 192 cm player (confirmed in game); the packaging hooks.

**Open, for the next card:**
- **The GUI tab itself** (LuciDin: "resolve the actual tab of the GUI"); its layout and flow are his to set again.
- **Preview tint and size problems** LuciDin saw (the details weren't passed to this card). Likely causes to check first:
  - The stills are now trimmed cut-outs (CRD-047), so each picture has its own size and the box shows every ring at the box's height.
    The still no longer shows a ring's size relative to another ring; only the scale preview does.
  - The tint multiplies the whole ring still, the scene inside included, while the game tints only the ring's colours.
  - A game ring's size uses the fill measured on the 15 Nov stills (0.56 / 0.89 / 0.79). Re-measure it if the reshoot changed the camera.
- **The in-game run never happened:** no ring drawn by the hub yet, MHE inheritance, NUMPAD 1 re-reading designs.lua, and two players
  untried.
- **The pak-fallback test never ran** (pak taken out of `~mods` for one launch): mock-tested only.
- **The 3 new types** (Black Hole, Tiny, Rift) have no ring material yet. They would be new instances or materials in the PortalHubLooks
  project (CRD-043's), then new entries in `hubdata.GEO_*` / the hub's tables, plus stills.

**Install left as it is (dispatcher 6, 16 Nov):**
- hub `main.lua` 0d2379cc = 6ceacba + DEV_KEYS false + the `teleporterpad87` line
- `designs.lua` 14cc3faf and `config.lua` 8352b1b0 are LuciDin's own editor saves (16 Nov 01:28): never overwrite them
- `manual_exits.lua` 3544b049
- the pre-card originals: `<game>\Binaries\Win64\hub_backup_2026-11-15_pre-CRD-044\`
- nothing needs undoing: the hub with designs works on configs that use none, and the lab, `~mods` and `mods.txt` were never touched by
  this card.
