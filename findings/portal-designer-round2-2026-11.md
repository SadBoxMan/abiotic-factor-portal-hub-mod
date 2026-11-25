# Portal Designer round 2: previews, four portal types, MHE facing (CRD-048, 16 November 2026)

Follows [`portal-designer-2026-11.md`](portal-designer-2026-11.md) (CRD-044, retired) and [`portal-stills-2026-11.md`](portal-stills-2026-11.md)
(CRD-046 / CRD-047). Serves LuciDin's requests of 16 November, in his words:

- "retire card 44 until we resolve the actual tab of the GUI and get the last 3 custom portal types up and running"
- Previews: "only do previews of the in-game colors (ROYGBIV) and give a disclaimer that custom colors can't be shown in the preview";
  "full sized transparency images. They're far too small in-editor"; "trim the previews to include the solid black background"
- "Add in a "Black Hole" portal type (no colors, just the black hole component from the SnowFlurry portal type)"; "Add the "tiny"
  portal design as a custom variant"; "Add the "rift" portal design as a custom variant"

Added on the way, by his rulings: the Lightning Sphere as a fourth type ("Yes, in CRD-048"); MHEs turn to face the player (via the
dispatcher, "Add to CRD-048"); the game rings at the game portals' own proportions ("Proportions first"); the Designer GUI pass (preview
filling its box, his scientist picture, the window locked, the RING list regrouped with an INTERIOR choice).

## 1. Short answers

| Question | Answer |
|---|---|
| Preview colours | The lab's **colours** run shoots every ring grey and in the editor's 7 preset colours (and the four types); a preset shows its own picture, a custom colour shows grey with "Custom colours can't be shown in the preview". The editor never tints a picture any more. |
| Preview size and background | Every picture cropped with **one box LuciDin chose** (794 x 900, centred on the portal, his grid backdrop kept) and halved to 397 x 450, 256-colour PNGs (26 MB for 297). The editor's preview box takes all the room the window leaves and the picture **fills it**, as his proof of concept. |
| Black Hole | SnowFlurry's black-hole **sphere as a mesh of ours** (`SM_Sphere_BlackHole` + `M_BlackHole_SnowPortal`), any size; LuciDin's run 2: it takes colour (`InnerColor` / `OuterColor`), **completely black by default** (his rule). |
| Tiny | **A glow on our plane** (`M_Sprite`, the game's flare; colour into `Color`). Tiny's own look doesn't scale (sprites), Tiny D (its window material with scenes) and Tiny E (its look under our glow) were dropped by LuciDin. Default height = the game Tiny's sheet height (128 cm). |
| Rift | **Rift's own look with only its `rift` part off** (distortion, smoke, sparks stay) **+ its crack (`M_Portal_Rift`) on our plane**: the crack scales, the effects keep the game's size. **No colour**: `ColorMultiplier` reads 0 both ways and setting it changes nothing; `User.Color` does nothing. Our own colourable crack material is CRD-050 (LuciDin: "Follow-up card"). |
| Lightning Sphere | The game's lightning sphere (`SM_Sphere_Lightning` + `M_Lightning_Sphere`; colour into `ShockColor` / `OutlineColor`). Built to be seen from inside: from outside it renders wrong at the game's Opacity 1.0; **Opacity 0.5** (LuciDin's pick after 0.667 fixed it) draws it right. Mirroring the mesh doesn't help (the engine undoes a negative scale). |
| Sphere sizes | Both spheres are **436.1 cm across at scale 1** (`StaticMesh:GetBounds`, read only, in the lab); both start at 2 m. |
| MHE facing | MHEs (and mode-4 manual portals) **turn sideways to face the player**; hub portals keep facing the way they send players out. Never turn: the Door and Night Door looks, the Mall door ring, every Geo Door / Arch / Gothic ring; the spheres need none; of the game looks Garden and Torii turn, Salem / Shadowgate can't (their Designer rings can), the rest face the camera by themselves. In game: "portals turned when they were supposed to, no hiccups". |
| Game rings' proportions | Measured in the lab's **sizes** run (each game look with only its ring on, against its ring on our plane): the ring materials start at their game portal's width x height (table, section 4); the Mall door at **half** the game Door's (LuciDin). |
| Content pak missing | **Falls back cleanly, in game** (25 Nov 13:49, pak moved out of `~mods` for one launch, on CRD-050's install): one line names the missing pak, "the Geo ring MI_GeoDoor_Col can't be drawn; those portals keep their look" (LuciDin's Mall Door on A-3 and its MHE kept the default look), the pak never asked for; Rift drew the game's `M_Portal_Rift`, uncoloured (CRD-050's fallback). No errors. |
| Salem / Shadowgate orientation | The game turns these two rings by itself (their fringe sits at different angles in the 15 Nov and 16 Nov shots), so no fixed orientation can match; only motion would show it. |

**Commits (CRD-048):** e672cee editor, c6b89b6 lab + make_previews, 66d1d69 hub, 05d70d7 previews (all 16 Nov), then this docs commit.
Not pushed.

## 2. The hub (`mod/PortalHub/Scripts/main.lua`)

No new main-chunk local (all `Designs` fields). Only calls made in the lab's runs before; each type's first draw is named in the log
before it loads ("design: first draw of the BlackHole type next ...").

| Piece | What it does |
|---|---|
| `Designs.TYPES` | `ring = "BlackHole" / "LightningSphere" / "Tiny" / "Rift"` in a design: mesh (sphere, else the plane), material, starting size, `native` (metres at scale 1), colour parameters, `untinted` (Black Hole black), `params` (Lightning Sphere `Opacity = 0.5`, before a design's own), `heightOf` (Tiny / Rift: that game look's sheet height), Rift's `look` and `off`. A sphere is round (its width); a colour goes straight into the type's parameters (no grey levels, as in the lab); a scene or a Rift colour is named and ignored. |
| Rift's draw | The pad's look set to Rift (also the fallback), the crack drawn, then only then the `rift` part switched off; the look stays visible. A crack that can't load leaves the whole Rift look. |
| `Designs.GAME_RING_SIZE` | Each game ring's starting size, as seen (section 4); a design's own size wins. |
| Facing | `Designs.face_add` notes each MHE that turns at spawn (place, turn, the part: our flat ring, or the look for Garden / Torii). `face_start` (after `spawn_mhes`) runs **one shared check through `state.later`, only while such an MHE exists**: every 500 ms; every 100 ms while one is within 40 m, each near one turned sideways to the player (a turn call only when the angle moved over 0.5 degrees). Generation-checked (a respawn starts a new check, the old one ends); removed pads (NUMPAD 2) drop out and an empty list ends it. A client spawns no MHEs, so nothing runs there. It is a repeating check like the custom-world tracker, with the same Restart All Mods exposure. |

Tests: `tools/dev/tests/test_hub_designs.py` 129 checks (+52: the four types, their fallbacks, sizes, heights, Opacity, the hub and the
editor knowing the same types and ring sizes, facing near / far / walking away / NUMPAD 1 / NUMPAD 2, every exception, Garden / Torii
looks, client mode, the facing code's calls).

## 3. The lab (`mod/PortalMaterialLab`, dev only)

Three new look-keys modes, existing keys only (`[` cycles overlay / own / tint / mesh / stills / rings / **colours / variants / sizes**):

| Mode | Keys | What |
|---|---|---|
| colours | the stills' SCROLL LOCK steps | 297 shots: the 34 rings grey + the 7 presets (game rings at their starting size), then Black Hole / Lightning Sphere / Tiny in their default + the presets, Rift once. Names `<ring>`, `<ring>--<Colour>`. |
| variants | SCROLL LOCK candidate, `.` colour, `,` Tiny A's window material / Tiny C's setting, LEFT / RIGHT that setting, `/` measure our mesh (GetBounds), M / N size, O / P height, U mirror, I face me, PAUSE end | The survey that picked the types (8 candidates left; Tiny D / E, the Salem / Shadowgate MHE routes and Garden / Torii taken out after LuciDin's runs). |
| sizes | the stills' steps | 19 shots: each game look with only its ring on, then its ring on our plane at 1.8 m. |

Runs on the beta install, nothing written to a save: variants runs 1-4 (16 Nov 13:28 - 15:08, World D at LuciDin's stills spot), the
in-game test of the types and facing (18:11 - 18:16, CordonaCorp), the sizes run (18:5x, World D), the colours run (19:43 - 20:00, World
D, LuciDin's grid backdrop; the 298 grid shots and `stills.txt` backed up in `Cordona Game Backups6-11-16_grid-stills_CRD-048`),
the missing-pak runs (24 Nov 15:04, no Geo design on a slot, so not exercised; 25 Nov 13:49, passed). No crash, no `Ref was not function`. Tests: `test_lab_variants.py` 104 checks (new), `test_lab_stills.py` 88, `test_lab_scale_facing_tint.py` 120.

## 4. The game rings' starting sizes (sizes run, 16 Nov)

Starting size = look box / its ring on our plane x the plane ring's seen size (fill x 1.8 m), so the hub draws the ring as big as the game's.

| Game ring | Game look | Starting size |
|---|---|---|
| Friendly White / Friendly | Friendly White / Friendly | 1.44 x 1.60 / 1.38 x 1.59 m |
| Garden | Garden | 1.36 x 1.82 m |
| Torii | Torii | 1.32 x 1.34 m |
| Salem / Shadowgate / Shadowgate Blue | Salem / Shadowgate2 / Shadowgate2 | 2.42 x 2.68 / 2.48 x 2.67 / 2.49 x 2.77 m |
| Botanical Green / Red | Botanical Green / Red | 1.48 x 1.47 / 1.48 x 1.53 m |
| Door (the Mall) | Door | 1.54 x 1.84 m: half the game Door's 3.07 x 3.68 m (LuciDin); measured on its white frame, because our plane draws the purple border, part of the Door's ring, much weaker than the game's look |

A round ring taller than wide shows as an oval in the scale preview. Friendly drawn on its own oval mesh (`SM_Portal`, proven in CRD-042)
would give the exact silhouette; not done (the stretched plane gives the proportions).

## 5. The editor (`tools/PortalHubConfig`)

- **Preview:** a box taking all the width and height left; the picture fills it (bilinear growing, box-filter shrinking). Preset
  colour = `<ring>--<Colour>.png`, grey = `<ring>.png`, custom = grey + the note; a preset with no picture yet falls back to grey, said.
- **Scale preview:** a tall column; the player is **LuciDin's picture of the game's scientist** (`assets/scientist.png`, 203 x 660,
  head to toe = 192 cm, feet on the floor line, see-through background; our drawn scientist if the file is missing). Shipped with his
  OK; game screenshots need no separate licence note (his ruling). `build_exe.bat` and the release builder add `assets\`.
- **RING list:** "The game's portals" (10 rings, then Tiny and Rift), "Geo" (one entry per shape), "Special" (Black Hole, Lightning
  Sphere); **INTERIOR** picks a Geo ring's type (off for the rest). The four types with their colour rules (the first colour box shows
  the type's default; Rift's boxes do nothing), a sphere's height following its width, Tiny / Rift at their game look's height.
- **Window locked** at 1320 x 780 (LuciDin), no resize, no maximize; on a work area that can't hold it at the display scaling the layout
  and its fonts shrink by one factor (checked for 1080p at 150% and 1366 x 768 / 1280 x 720 at 100%).
- Tests: `test_designer.py` 137 checks (+41), `test_gui.py`, `test_build_release.py` 113 (+5).

## 6. `make_previews.py`

`colour_keys()` (297 names); a colours run cropped with **LuciDin's fixed box** (561, 90, 794 x 900 of a 1920 x 1080 shot, centred on
the portal, his grid kept: "I made the grid as the backdrop on purpose so that the edges are cleanly noticed") and halved to 397 x 450
(he: "we won't need the full size images if they're cropped"), 256-colour PNGs: the 297 pictures are 26 MB (05d70d7). `--crop black`
(tight on a black background) and `frame` remain. `index.json` names each colour picture's ring and colour; a sizes run prints the
measured sizes and writes no picture. `test_make_previews.py` 71 checks.

## 7. Open / later

- **CRD-050**: our own colourable Rift crack in PortalHubLooks_P (Rift takes a colour from our pak, white by default; its code commit
  approved 24 Nov); Rift's stills in the presets are CRD-050's.
- Not run: two players (a client styles its own portals; MHE facing never runs there).
- Ideas LuciDin raised, not built: animated previews (clips in the editor, or a preview pad in the portal room showing the design being
  edited); a Base Game / Compact starting-size toggle in the editor; Friendly on `SM_Portal`.
