# Rift colour through our own crack material (CRD-050, 16-25 November 2026)

Serves LuciDin's ruling of 16 November (via CRD-048), in his words: "Follow-up card". In CRD-048 the Rift portal type (Rift C: Rift's
own look with only its `rift` part off, plus the game's crack material `M_Portal_Rift` on our plane) took no colour: `ColorMultiplier`
read 0 as a vector and a scalar and setting it changed nothing, and Rift's `User.Color` did nothing either. Follows
[`portal-designer-round2-2026-11.md`](portal-designer-round2-2026-11.md) (CRD-048) and
[`own-ring-material-2026-11.md`](own-ring-material-2026-11.md) (CRD-043: the PortalHubLooks project and pak).

Sources: the game's cooked files of 21 August 2026 (`M_Portal_Rift`, `T_Portal_Rift`, `T_Noise_Aura_01` / `_02`,
`Niagara_Portal_Rift`), converted to JSON with UAssetGUI's command line and the v9.1 mappings, the textures decoded to look at; all
read-only, in a scratch folder, nothing extracted into the repo. The material and pak are our own work (CC0).

## 1. Short answers

| Question | Answer |
|---|---|
| Why didn't Rift take a colour? | The crack texture `T_Portal_Rift` is **pure white**: the crack is only in its **alpha** (512 x 512, DXT5, nearest filter). Its colour comes from the **particle** that draws it: `ColorMultiplier`, `DissolveAmount`, `DistortionAmount` (and an unnamed `Param4`) are not material parameters but the outputs of a **Niagara dynamic parameter** (the rift sprite renderer passes all four, `MaterialParamValidMask` 15), plus the particle colour. A static mesh has neither, so nothing we set reached it. |
| What else is in `M_Portal_Rift`? | Translucent, two-sided, Niagara sprites. Texture parameters `MainTex` = `T_Portal_Rift`, `Distortion` = `T_Noise_Aura_01`, `Dissolve` = `T_Noise_Aura_02` (both grey noise, 1024 x 1024 DXT1); scalars `Dissolve U Speed` 0 and `Dissolve V Speed` 0.3. The graph itself isn't in a cooked file. |
| The fix | **Our own crack material**, `M_PortalHubLooks_Rift`, in the PortalHubLooks pak: the same crack with a `Color` parameter (section 2). The hub draws it under Rift's own distortion, smoke and sparks. |
| Default colour | **White** (LuciDin, 16 Nov: "Grey / white", like the rings). |
| Without the pak | The game's `M_Portal_Rift` as before, uncoloured, with one log line (section 3). |
| Game textures in our pak? | **None.** LuciDin OK'd shipping them (16 Nov, "Yes, ship them"), but it wasn't needed: the material points at the game's three textures by path through stand-ins of our own at the same paths, which cook into chunk 0 (never installed), as CRD-043's dummy cube map does. `read_utoc` lists 27 files, all `Mods/PortalHubLooks/...`. |
| Sparks and smoke | Stay the game's colours (only the crack takes the colour). |

## 2. The material

`/Game/Mods/PortalHubLooks/Materials/M_PortalHubLooks_Rift`, built by `World Projects/PortalHubLooks/Scripts/build_rift_material.py`
(headless editor; leaves the Geo materials alone). Translucent, Unlit, Two Sided, static mesh + Niagara sprite usage, one Custom (HLSL)
node:

| Group | Parameters (defaults) |
|---|---|
| Colour | `Color` (0.75, 0.22, 1.0: a pink-violet like the game's crack; the hub sets white when a design has no colour), `Glow` (6, HDR so it blooms), `CoreWhite` (0.3: the crack's core towards white), `Brightness` (1) |
| Glow round the crack | `HaloGlow` (2), `HaloOpacity` (0.55), `HaloSpread` (0.012 UV), `HaloMip` (3): the crack's alpha read at a coarse mip, 8 taps |
| Movement | `DistortionAmount` (0.012 UV), `DistortTiling` (0.6), `Distortion U / V Speed` (0.03 / 0.07): the distortion noise bends the crack; `DissolveAmount` (0 = whole), `DissolveSoftness` (0.1), `DissolveTiling` (0.8), `Dissolve U / V Speed` (0 / 0.3, the game's), `Flicker` (0.35): the dissolve noise pulses the brightness |
| Other | `Opacity` (1), `CrackSharp` (1); texture parameters `CrackTexture`, `DistortionTexture`, `DissolveTexture` |

Cook: the pak rebuilt as before (chunk 120, `pakchunk120-Windows.*` renamed `PortalHubLooks_P.*`): 27 files, the shaders compiled with
no errors, the `.pak` stub unchanged (e5fe71a6), `.ucas` a2e5cf83, `.utoc` a4aab813 (1de99e7).

## 3. Hub, editor, lab (2597bb4; the stills gate 6fc0537)

- **Hub** (`Designs.TYPES.Rift`: `own = "M_PortalHubLooks_Rift"`, `tint = { "Color" }`, `untinted = { 1, 1, 1 }`): the crack is our
  material, loaded by name with `GetAsset` from the pak (Geo rings and Rift share one loader, `Designs.pak_material`); a design's colour
  goes straight into `Color`. Without the pak (or if it won't load) the game's `M_Portal_Rift` is drawn, with no colour set. Log lines:
  `Rift (M_PortalHubLooks_Rift), 2.00 x 2.00 m, colour ...`; without the pak, once per spawn `... so the Geo rings and Rift's colourable
  crack can't be drawn ...`, once `Rift draws the game's M_Portal_Rift instead, which takes no colour`, and per pad `the game's
  M_Portal_Rift, no colour (the pak's M_PortalHubLooks_Rift isn't there)`.
- **Editor**: Rift's colour boxes are on, the first box white; the Designer note says the colour needs the content pak.
- **Lab** (no new key binds): the colours run shoots Rift in white and the 7 presets (304 shots); in colours mode **Shift + SCROLL LOCK**
  after the test shot shoots only Rift's 8 (gathered with the plain press, as mesh mode does); variants mode has a 9th candidate,
  **Rift D** (Rift's effects + our crack): `.` white and the presets, `,` picks `Glow`, `HaloGlow`, `CoreWhite`, `Flicker`,
  `DistortionAmount` or `HaloSpread`, LEFT / RIGHT change it.
- Tests: `test_hub_designs.py` (138), `test_lab_variants.py` (123 since 6fc0537), `test_designer.py` (138), `test_make_previews.py` (71).

## 4. In game

Installed 24 Nov 15:21 (hub f0cfc9ed, lab fefd6ef3, pak a2e5cf83 / a4aab813); the lab again 26 Nov 13:41 (9bb9b67f, 6fc0537). Records in
the dispatcher's notes, `crd050-install.md`. No crash, no `Ref was not function` in any run.

| Check | Result |
|---|---|
| Rift fallback with the pak out (CRD-048's rerun, Test Rift on B-4; 25 Nov, launch 13:49) | **passed**: the pak line once, `Rift draws the game's M_Portal_Rift instead, which takes no colour` once, then `Rift (M_Portal_Rift), 2.00 x 2.00 m, the game's M_Portal_Rift, no colour ...` for the B-4 portal and its MHE; the first-draw line named both materials first; no error, no `Ref was not function` |
| Lab: Rift D, our crack, white and the 7 presets; the settings | our crack loaded and drawn white under Rift's effects (25 Nov 14:11); LuciDin: "Our rift looks ok for now" (26 Nov), so the defaults stay |
| Hub: a Rift design with a colour, and with none | **works**: with none, Test Rift (B-4 and its manual portal) drew our crack white (25 Nov 14:10, `colour 1.00, 1.00, 1.00`); LuciDin: "In-game colors are passed to the Rift". With a colour picked in the rebuilt Designer (blue, 26 Nov 13:31), `colour 0.17, 0.42, 1.00` on both (13:33). The Designer first couldn't colour Rift: LuciDin ran the editor exe built 16 Nov, before this card; rebuilt 25 Nov 14:28 |
| Lab: Shift + SCROLL LOCK in rings mode | started the whole rings run (26 Nov 13:36: the plain bind fires with it); fixed in 6fc0537, every stills mode now gathers both presses |
| Rift stills in the 7 presets (colours mode, Shift + SCROLL LOCK) | **shot** 26 Nov 14:03 on LuciDin's World D grid, 8 of 8 paired; `Rift.png` reshot white and `Rift--Red` ... `--Violet` added (his fixed box, 397 x 450, 256 colours); LuciDin OK'd committing them |
| Facing (LuciDin's added requirement, 25 Nov: "we need to affix the FX to all obey the billboarding rules"; his pick: follow the facing rule) | the hub already did: hub portals keep facing their exit, MHEs and manual portals turn to the player. The World D Rift he saw fixed was the lab's Rift D (it turns only while `I` is on). Test Rift's manual portal at the North Pole turns: LuciDin, 26 Nov, "Yes, it turns". The smoke, sparks and shimmer are the game's sprites and face the camera by themselves |

## 5. Open

- **Blocky bits** on our crack that the game's crack doesn't have (LuciDin, 26 Nov: "in future versions of the mod I'd like to clean it
  up"; a post-1.0 follow-up with the dispatcher). Likely causes: the glow reads the crack at mip 3 (64 x 64) with 8 taps, and our sampler
  is smooth (world group, bilinear) on the DXT5 alpha where the game's crack uses nearest. Candidates: a softer or no halo, the asset's
  own filter for the crack, more taps at a finer mip. Rift D's `,` settings let the look be tuned in game first.
- The sparks and smoke can't be coloured (they are Rift's own effects; `User.Color` reached nothing in October or in CRD-048).
