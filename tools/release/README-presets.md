# Portal Hub 1.0 preset packs and the World A-D teaser worlds

Optional extras for **Portal Hub 1.0** for Abiotic Factor: the author's preset packs, and the four 2.0 teaser worlds (World A-D), which
come in a download of their own (`P.H.A.T. Custom World Demo V1.zip`) and inside Preset 4. Each pack is a ready-made portal room: a
`config.lua` made by the author in the Portal Hub Config Tool. You need Portal Hub itself first (the main download,
`P.H.A.T. - Portal Hub Assignment Tool V1.zip`, with UE4SS for Abiotic Factor 1.25.0 or later); a pack does nothing on its own. Every zip
starts with the `Binaries` and / or `Content` folders inside the game's `AbioticFactor` folder: install it with **Vortex**, or unzip it
into `<game>\AbioticFactor\`, merging with the folders already there. A pack puts its preset in
`<game>\AbioticFactor\Binaries\Win64\ue4ss\Mods\PortalHub\Presets\`; it never replaces your own `config.lua`.

| Pack | Preset file | What it is |
|---|---|---|
| 1, Demo (`P.H.A.T. Preset 1 - Demo V1.zip`) | `Mods\PortalHub\Presets\pack1-demo.lua` | The flagship sample: nine varied optional worlds (Dunkeltaler Forest, Flathill, Royal Range, Rise, The World in the Mirror, Furniture Store, The Pool Room, Some Distant Shore, The Train), no major story spoilers. Every portal leads back through its world's Manual Hub Exit |
| 2, Story (`P.H.A.T. Preset 2 - Story V1.zip`) | `Mods\PortalHub\Presets\pack2-story.lua` | Nine worlds from the story, in story order: Far Garden, Flathill, The Train, Furniture Store, The Mycofields, Canaan, Voussoir, Village Den da'ko Yeer, Shadowgate. Contains story spoilers |
| 3, Builder Worlds (`P.H.A.T. Preset 3 - Builder Worlds V1.zip`) | `Mods\PortalHub\Presets\pack3-builder-worlds.lua` | Five worlds for building: The World in the Mirror, Furniture Store, The Pool Room, Dunkeltaler Forest, Some Distant Shore (four slots left empty) |
| 4, Custom Worlds (`P.H.A.T. Preset 4 - Custom Worlds V1.zip`) | `Mods\PortalHub\Presets\pack4-custom-worlds.lua` | Demos the 2.0 teaser worlds (World A-D), which come with it |

A pack's zip holds one of them, in `Mods\PortalHub\Presets\`. The others are separate downloads on the mod page. The Custom World
Demo zip holds no preset, only the worlds (below).

## Use a preset

1. Back up your own `<game>\AbioticFactor\Binaries\Win64\ue4ss\Mods\PortalHub\Scripts\config.lua` (copy it somewhere safe), if you have
   one yet: a fresh install has none until the config tool first saves (or you copy `config.example.lua` to it).
2. Copy the pack's preset from `Mods\PortalHub\Presets\` into that `Scripts` folder and rename it to `config.lua`, replacing any old one.
3. Start the game (or restart it) and load a save. The pack's portals appear when the portal room loads.

You can open the preset in the config tool afterwards and change it like any other config. To go back, put your backup in place again.

## The Custom World Demo and Preset 4: install the teaser worlds first

The Custom World Demo zip, and Preset 4's zip too, holds the four teaser worlds (World A-D; the same files in both: you need only one).
Installing it (Vortex, or unzipped into `<game>\AbioticFactor\`) puts twelve files (`WorldA_P.pak/.ucas/.utoc` ... `WorldD_P.*`) in
`<game>\AbioticFactor\Content\Paks\~mods\`. Do this before you use Preset 4's preset, or its custom-world portals lead nowhere.

Custom worlds are what Portal Hub 2.0 is about. **In 1.0 they are an unsupported preview:** expect rough edges, and please don't report
them as bugs. In multiplayer, every player needs the hub, these paks and the same preset. To remove them, delete those twelve files.

## Credits and licence

The presets were made by the project's author, LuciDin. Portal Hub, its presets and the teaser worlds are released under **CC0 1.0**
(public domain; see `LICENSE` in the project's GitHub repository). Abiotic Factor is by Deep Field Games; this is a fan mod and is not affiliated with them.
