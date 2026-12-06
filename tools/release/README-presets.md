# Portal Hub 1.0 presets and the Custom World Demo

**The presets** are the author's ready-made portal rooms: four `config.lua` files made by the project's author, LuciDin, in the Portal Hub
Config Tool. Since CRD-053 they are no longer downloads of their own: all four come inside the main download,
`P.H.A.T. - Portal Hub Assignment Tool V1.0.zip`, in `<game>\AbioticFactor\Binaries\Win64\ue4ss\Mods\PortalHub\Presets\`, and inside the
config tool (its PROFILES tab's Quick Presets). A preset never replaces your own `config.lua` unless you load it (in the config tool, by hand, or with "Show me the options, I'd like to start with a preset" in
Vortex's installer).

| Preset | File | What it is |
|---|---|---|
| P1 - Grab-Bag | `pack1-demo.lua` | The flagship sample: nine varied optional worlds (Dunkeltaler Forest, Flathill, Royal Range, Rise, The World in the Mirror, Furniture Store, The Pool Room, Some Distant Shore, The Train), no major story spoilers. Every portal leads back through its world's Manual Hub Exit |
| P2 - Plot-Centric | `pack2-story.lua` | Nine worlds from the story, in story order: Far Garden, Flathill, The Train, Furniture Store, The Mycofields, Canaan, Voussoir, Village Den da'ko Yeer, Shadowgate. Contains story spoilers |
| P3 - Portal Designer Demo | `pack3-custom-portal-demo.lua` | Nine worlds, each through one of the author's demo portal designs (Geo rings, a white hole, a lightning sphere, a rift, Tiny, the Mall door, a Friendly ring): Far Garden, Flathill, The Train, North Pole, Dunkeltaler Forest, The World in the Mirror, The Pool Room, Some Distant Shore, Furniture Store |
| P4 - Custom World Demo | `pack4-custom-worlds.lua` | Demos the 2.0 teaser worlds (World A-D), which come in the Custom World Demo download (below) |

**The demo designs:** P3's nine designs (all named `DEMO: ...`) come with the main download in `Mods\PortalHub\Presets\demo-designs.lua`. The hub reads that file beside your own `designs.lua`, so any portal may use a demo design by name; a design of your own with the same name wins. Nothing writes your `designs.lua` for them, and an update replaces `demo-designs.lua` (keep designs of your own in `designs.lua`).

## Use a preset

- **In Vortex's installer:** answer "Show me the options, I'd like to start with a preset" on the "Install a preset?" page and pick one: it
  is written as `config.lua`, **replacing any `config.lua` you have** (back yours up first). "No Preset, thanks. I want to start fresh"
  keeps your `config.lua` and skips the presets.
- **In the config tool:** PROFILES tab > pick it > LOAD PROFILE, which asks before it overwrites your `config.lua`. To keep your own
  setup, press **BACKUP** first: it goes to `Scripts\Backups\` and is listed there, so you can load it back.
- **By hand:** back up `<game>\AbioticFactor\Binaries\Win64\ue4ss\Mods\PortalHub\Scripts\config.lua` if you have one, copy the preset
  from `Mods\PortalHub\Presets\` into that `Scripts` folder, rename it to `config.lua`, and restart the game.

You can change a preset in the config tool afterwards like any other config.

## The Custom World Demo (World A-D)

`P.H.A.T. Custom World Demo V1.zip` holds the four teaser worlds, a download of their own (so you can look at them separately too).
Installing it (Vortex, or unzipped into `<game>\AbioticFactor\`) puts twelve files (`WorldA_P.pak/.ucas/.utoc` ... `WorldD_P.*`) in
`<game>\AbioticFactor\Content\Paks\~mods\`. Install it before you use P4, or its custom-world portals lead nowhere: Vortex's
installer greys P4 out unless you say the demo is installed, and the config tool loads P4 only when it finds the twelve files.

Custom worlds are what Portal Hub 2.0 is about. **In 1.0 they are an unsupported preview:** expect rough edges, and please don't report
them as bugs. In multiplayer, every player needs the hub, these paks and the same preset. To remove them, delete those twelve files.

## Credits and licence

The presets and the worlds were made by the project's author, LuciDin. Some of the custom worlds' textures are from CicadaMarrionette's
Mega Model Pack (https://lilithzone.itch.io/mega-model-pack), the rest are Unreal Engine's default editor textures; the Mega Model Pack's
textures belong to their maker and are not covered by CC0. Everything else (Portal Hub, its presets and the worlds' own work) is
released under **CC0 1.0** (public domain; see `LICENSE` in the project's GitHub repository). Abiotic Factor is by Deep Field Games; this
is a fan mod and is not affiliated with them.
