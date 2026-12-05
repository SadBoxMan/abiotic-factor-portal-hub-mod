# Extra effects on Designer portals: what can be switched on and off (CRD-055 part B)

LuciDin (30 Nov, to the dispatcher): "For card 55, I'd like to also explore turning on and off any extra portal effects for Designer
Portals, like garden ivy, fog, etc." Explore first, report, then he decides what gets built and whether it is in 1.0.

Status: **parked for 1.5** (LuciDin's version plan, 5 Dec: "For 1.5, I'll expand the customization to include effect mixing and matching and custom portal windows"; after run 2: "a good chunk of them still face the player and don't lock. We'll shelve the effects for now and introduce it in a future version when we get it looking right"). Desk part 1 Dec (sections 1-6), run 1 on 3 Dec (section 7: every effect attaches and shows on a Designer pad), run 2 on 5 Dec (section 9: the game's own facing settings can't lock most of them).

## 1. What a Designer portal is made of today

From `mod/PortalHub/Scripts/main.lua` (`Designs.apply`, `Designs.ring`, `Designs.TYPES`):

| Design ring | What the hub puts on the pad | The pad's own look (`ParticleLoop`) |
|---|---|---|
| Geo ring, game ring, Black Hole, Lightning Sphere, Tiny | a `StaticMeshComponent` (our plane, or the sphere mesh) with a dynamic instance of the ring material | the default look (`Niagara_Portal`), **hidden** with `SetVisibility(false, false)` once the ring is on |
| Rift | our crack on the plane | **Rift's own look stays**, with only its `rift` part off: `distortion`, `smoke`, `sparks` keep running |

So every Designer portal except Rift has no game effect left on it; Rift has three, all on, none switchable today.

## 2. The effects there are (every part of every game look that is not its ring)

Parts as read from the game's effect files (`tools/PortalHubConfig/hubdata.py`, `DESIGN_PARTS`). Ring parts (never an "effect"):
`portal`, `portalmap`, `rift`, `Blackhole`.

| Game look | Ring part | Extra parts (effects) |
|---|---|---|
| Garden | portal | `Vine1`-`Vine8` (the ivy / vines, mesh parts), `sparks` |
| Botanical Green / Red | portal | `Ivy` (faces the player) |
| Torii | portal | `HangingParticulates` (petals; they stay where they spawn in the world, CRD-039) |
| Night Realm door (`NightRDoor_2`) | portal | `leaves001`, `sparks` |
| Door (the Mall) | portal | `smoke`, `sparks` |
| Friendly (14 colours), Salem, Shadowgate2 | portal | `sparks` |
| Default, Blueverse, Greenverse, Redverse, Fog | portalmap | `lightning1`, `lightning2`, `smoke`, `smoke2` (the mist: what "fog" would be) |
| Dark | portalmap | `lightning1`, `lightning2`, `smoke` |
| Tiny | (none; its window parameter feeds the lightning) | `lightning2`, `smoke`, `smoke2` |
| Rift | rift | `distortion`, `smoke`, `sparks` |
| SnowFlurry, SunDisk | Blackhole | `Swirl` (accretion disk), `snowflakes`, `SnowParticle01`, `SnowParticle02`, `smoke` |

The lab's effects mode groups these into 31 effects a player could pick (`LK.EFFECTS`): Garden vines, Garden sparks, Botanical ivy
(green / red), Torii petals, Night Realm leaves / sparks, Door smoke / sparks, Friendly / Salem / Shadowgate sparks, Lightning, Mist (and
the Fog and Dark looks' own lightning and mist), Tiny lightning / smoke, Rift distortion / smoke / sparks, Snow swirl / flakes / particles /
smoke, Sun Disk swirl / flakes / particles / smoke. The window looks' colour variants (Blueverse, Greenverse, Redverse) and the 14 Friendly
colours are left out of the run; they would be added if a colour of lightning or sparks matters.

## 3. What the record already proves

| Call / fact | Where proven |
|---|---|
| `NiagaraComponent:SetEmitterEnable(part, false)` switches one part of a running look off | the hub's `hideEmitters` and Rift's `rift`; the lab's sizes mode switched every ring look's extras off one look at a time (CRD-048); CRD-042: Salem / Shadowgate with only `portal` off, sparks kept |
| A second look attached to a pad: `NiagaraFunctionLibrary:SpawnSystemAttached(sys, pad.ParticleLoop, ...)`, then parts off | CRD-039, 14 Nov, A-3 (Friendly Red): Garden vines, SnowFlurry swirl, Torii petals, Night Realm leaves, Friendly sparks each shown alone; removed with `K2_DestroyComponent` |
| Fitting it: `K2_SetRelativeLocation`, `SetRelativeScale3D` | CRD-039: moves work; scale works on mesh parts (Garden's vines, per axis), not on sprites; LuciDin's vines-on-Friendly-Red fit: up 40 cm, sideways 10 cm, width x1.0-1.1 |
| Adding or swapping one part inside a look, or recolouring a part per pad | **impossible** (CRD-039: no engine call; Niagara components report 0 material slots). Effects keep the game's colours. |

Not yet seen: an effect attached to a **Designer** pad, whose `ParticleLoop` the hub hid (`SetVisibility(false, false)` does not pass to
children, so it should show), and how game effects sit with our rings (sizes, draw order, the spheres).

## 4. How the hub could put effects on a Designer portal (proposal, not built)

- **Route A, overlays (recommended):** for each look the design's effects come from, one `SpawnSystemAttached` on the pad's `ParticleLoop`
  (it already sits at the ring's centre height), then `SetEmitterEnable(part, false)` for that look's other parts, ring part included.
  Several looks at once (vines + mist + sparks). Cost: one Niagara component per source look per pad.
- **Route B, the pad's own look:** `SetAsset` the hidden look to the one effects look, its ring part off, shown again. No new component,
  but only one source look per design.
- **Rift:** its three effects are already its own look's parts: each switched off with the call the hub uses for `rift` today.
- Game thread only (Designs.apply already runs there), `IsValid` before each call, every call in `pcall` with one log line when it fails
  (the pad keeps its ring). The effects are components of the pad, so NUMPAD 2 / 1 and reloads remove them with it (to confirm in the run).
- **MHEs that turn** (LuciDin's facing rule): the hub turns the ring component, not `ParticleLoop`; effects would need turning with it.
- **Client mode:** a client applies its own design to the host's portal (`Designs.apply` on the client), so effects would follow as local
  visuals, like the ring.

## 5. How a design would store it (proposal)

`effects = { "vines", "mist" }` in designs.lua: short names from one table that the hub and the editor share (a test keeps them the same).
- A design with no `effects` field keeps today's behaviour: none on rings, and Rift keeps all three of its own (so no older file changes).
- An `effects` list on a Rift design names which of its own three stay (an empty list = none).
- Unknown names are logged and skipped, like any bad field. Older hubs ignore the field (`Designs.resolve` only rejects `look`, `scale`,
  `hide`); older editors keep it as an unknown field (`Design.extras`).
- A fit per effect (height, sideways, scale), if the run shows game effects need one to sit right on our rings: fixed per effect in the hub's
  table from LuciDin's run values, or per design (`effectsFit`), his call.

## 6. What the editor would show (proposal)

An EFFECTS section in the Portal Designer: one checkbox per effect, grouped (plants: vines, ivy, petals, leaves; sparks; smoke and mist;
lightning; snow and swirl), the same for every ring. The preview stills can't show effects (no animated previews), so a note says so, as for
custom colours. Asked for but already per portal, not per design: **glow** = the pad light (PORTAL FX colour and brightness; Tiny is our glow
type), **hum** = PORTAL ACOUSTICS.

## 7. Lab runs

Lab effects mode (`[` nine times from overlay): L / Shift + L put one effect at a time on the nearest pad; O / P, LEFT / RIGHT, M / N, I fit
it. Added after run 1: U / Shift + U write the effect's facing / alignment (section 8).

**Run 1, Thu 3 Dec 2026, 16:18-16:23** (LuciDin; the portal room, then Dunkeltaler; log `crd055-run1-UE4SS-final.log` in the card's notes
folder). The lab was installed for the run only and taken out again at 16:24 (`mods.txt` back to its SHA-1 de07287f).
- **All 31 effects attach to a Designer pad and switch part by part:** on hub_B4 (DEMO: Geo Square) and its MHE hub_B4_manual in Dunkeltaler,
  62 steps, each `SpawnSystemAttached` and every `SetEmitterEnable` worked, each effect was removed cleanly (`K2_DestroyComponent`), no
  errors, no crash. The pad's effect component read `bVisible = false` every time (the hub had hidden it), and **the effects showed anyway**
  (LuciDin: "most showed"). So an effect attached to a Designer pad's hidden look is visible: route A works.
- **Not settled:** which effects suit which rings. LuciDin: many effects were made for one portal shape (the Botanical ivy for a round
  ring), and the ones that turn to face the camera can't be judged on a ring that doesn't turn; he wants them tried "in place" first
  (run 2). NUMPAD 2 / 1 with an effect on was not tried.
- **Stutter:** LuciDin saw a regular hitch in this run that stayed with every effect off, and also with the lab out. It was not the lab:
  CRD-057 found it was the hub's own flag watch looking for missing custom-world paks every 2 s (fixed in 43c6907).
- **His call (3 Dec):** 1.0 or later is open, leaning later, after more testing.

## 8. Effect facing (for run 2)

LuciDin (3 Dec): effects that turn to face the camera should be tried fixed, facing out of the portal like the ring. CRD-042 found that a
look's facing can only change per look, by writing its renderer's `FacingMode` (a run-time edit of the loaded asset: every pad and effect
with that look, until the game restarts) and restarting the effect (`ReinitializeSystem`). That worked on Friendly's mesh ring, but not on a
sprite: Default's window faced the camera in all five modes. So the lab now has, in effects mode: **U** = the current effect's own
renderers to their next `FacingMode`, then the next U restarts the effect and switches its other parts off again; **Shift + U** = the sprite
parts' next `Alignment` (untried write, on its own key). If neither stops a sprite effect turning, it can only be used as the game made it.

## 9. Run 2 and the decision

**Run 2, Sat 5 Dec 2026, 01:15-01:25** (LuciDin; portal room, round portals; log `crd055-run2-UE4SS-0126.log` in the card's notes folder;
lab installed for the run with DISP-09's OK and removed again afterwards). 27 FacingMode writes (U), 28 restarts (`ReinitializeSystem`)
and 11 Alignment writes (Shift + U, its first time in game) on Botanical ivy (green and red), Garden vines, Mist, Rift distortion, Tiny
smoke and Sun Disk swirl, among others: every write read back as written, every restart worked and switched the other parts off again, no
error, no crash. But **a good chunk of the effects still face the player and don't lock** (LuciDin): for most sprite effects the facing
does not come from these renderer settings (as with Default's window in CRD-042), and the mesh vines only cycle between the camera-based
modes.

**Decision (LuciDin, 5 Dec): effects are shelved for now and come in a future version "when we get it looking right": 1.5, as effect
mixing and matching (his version plan).** Not in 1.0. What the 1.5 card starts from: the overlay route works (run 1); a look's own facing can't be locked from Lua for most effects (run 2), so
effects that sit right on a ring would most likely need our own effect systems cooked in the PortalHubLooks pak (copies of the game's
emitters with a fixed facing), the same way CRD-043 / CRD-050 gave us our own ring materials. The lab's effects mode (d23ee11) stays for
that work.
