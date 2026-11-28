-- Portal Hub configuration, for setting up portals by hand. Released under CC0 like the rest of Portal Hub.
--
-- The Portal Hub Config Tool (P.H.C.T.) is completely optional (but highly recommended): it writes config.lua for you, with previews.
-- This guide is for players who would rather type it in. The main download ships it as config.example.lua, in
-- Binaries\Win64\ue4ss\Mods\PortalHub\Scripts\. How to use it:
--   1. Copy config.example.lua in the same folder and name the copy config.lua (the hub uses config.lua when there is one).
--      Or edit config.example.lua itself: the hub reads it while there is no config.lua, and the config tool's first save copies it
--      into config.lua with your changes. An update of Portal Hub replaces config.example.lua but never config.lua, so your own
--      setup is safest in config.lua.
--   2. Remove the two dashes (--) in front of the lines you want, and change them to suit you.
--   3. Restart the game. ("Restart All Mods" in the UE4SS window works for a quick try, but restart the game before you play on.)
-- A mistake in the file (a missing comma or brace) stops the hub with an error in UE4SS.log that names the line, so nothing is half
-- applied. Save the file as plain UTF-8 (Notepad's default is fine).
--
-- Everything below is switched off (commented out), so as shipped this file adds no portals: the portal room shows only the game's own.
--
-- Presets: the author's four ready-made setups (Preset 1 - Demo, 2 - Story, 3 - Builder Worlds, 4 - Custom Worlds Demo) come with
-- this download, in Mods\PortalHub\Presets\, and in the config tool's PROFILES tab. To use one by hand, back up your config.lua, copy
-- the preset over it (keep the name config.lua) and restart the game. They are also good examples of finished files.
--
-- ------------------------------------------------------------------------------------------------------------------------------
-- PORTALS: each entry in `portals` (at the bottom) puts one portal into one open slot of the Homeworld portal room.
--   slot         Which container: "A-3", "A-4", "B-1", "B-2", "B-4", "C-1", "C-2", "C-3" or "C-4".
--                (A-1, A-2 and B-3 are the game's own Stone Garden, Torii and Cabin portals and cannot be used.)
--   destination  The ID of the ARRIVAL pad in the world the portal leads to (the list below). The portal sends players to that pad.
--   name         Optional label, used in log messages.
--   design       Optional look. Either one of the game's portal looks, written as a path:
--                  "/Game/Particles/Niagara_Portal_Torii.Niagara_Portal_Torii"
--                (other looks: replace both Torii with Fog, SnowFlurry, Salem, Shadowgate2, Blueverse, Greenverse, Redverse, Dark,
--                 Garden, Rift, SunDisk, Tiny, Door, NightRDoor_2, Friendly, Friendly_Red / _Blue / _Green / ... ; Niagara_Portal
--                 on its own is the plain game portal, the default), or the name of a saved design from designs.lua beside this file:
--                  design = "My design"
--                Saved designs are drawn rings, including the Geo rings (Arch, Gothic, Square, Door, Round, Oval) that come with the
--                PortalHubLooks pak in this download. The config tool's PORTAL DESIGNER tab makes designs.lua; its header explains it.
--   lightColor   Optional colour of the pad's own light, { r, g, b } each 0 to 1, e.g. { 0.2, 0.9, 0.4 } for green. It tints the
--                surroundings and works with every look.
--   lightBrightness  Optional multiplier for that light (1 = the game's normal brightness, 2 = twice as bright).
--   exits        Optional, base-game worlds only: what the world's own exits do for players of this portal ("game" if left out):
--                  "manual" (4)   the portal leads to the world's Manual Hub Exit (MHE, manual_exits.lua), a portal placed in the
--                                 world that always leads back here; the world's own exits stay the game's. (The tool's pick.)
--                  "game" (1)     the world's exits are the game's: the portal only takes players in
--                  "hub" (2)      the world's exits take everyone back to this portal, however they came in
--                  "dynamic" (3)  someone who came in through this portal leaves to it; someone who came the game's way leaves
--                                 the game's way
--   manualBuffs  Optional, with exits = "manual": true also gives the buffs of the world's true exit at the MHE. Off by default
--                (it makes the game much easier).
--   forceComplete  Optional, only on a portal to GATE Arch Defense Facility (wall_start) or Some Distant Shore (DistantShore), the two
--                worlds whose portal sickness the game never lifts: true lifts it for good in this save, so equipment works there.
--                Remove it and the sickness comes back on the next load.
--
-- Destinations (arrival pad IDs), by world:
--   Story:    anteverse_a_start (Far Garden), fog_start (Flathill), train_start (The Train), warehouse_start (Furniture Store),
--             anteverse_b_start (The Mycofields), nightrealm_start_A (The Night Realm), salem_begin (Canaan), alps_start (Voussoir),
--             anteverse_c_start (Village Den da'ko Yeer), shadowgate_start (Shadowgate), INQ_Entrance (Praetorium),
--             botanical_present_01 (Botanical Wing, Present), wall_start (GATE Arch Defense Facility),
--             botanical_future_01 (Botanical Wing, Future), island_start (Albatross)
--   Optional: rise_start (Rise), V_Snowglobe_Start (North Pole), signal_start (Dunkeltaler Forest), VWinter_Start (Royal Range),
--             mirrorworld_start (The World in the Mirror), tile_entrance (The Pool Room), DistantShore (Some Distant Shore)
--   Custom worlds: the ID you give the world in `worlds` below.
-- The two DLC areas (Temple of Stone and Torii) cannot be destinations; entries that name them are skipped.
-- The hub logs every entry it skips, and why, in UE4SS.log.

return {
    -- Hub portal volume (the looping hum of the portals in the portal room):
    --   "dynamic"  unchanged with the game's 3 portals, then an equal step down per added portal, reaching humFloor when every open
    --              slot is filled.
    --   "manual"   every hub portal uses humManual.
    --   "default"  leave the game's volume alone.
    humMode = "dynamic",
    humFloor = 0.15,    -- dynamic: lowest volume, 0 to 1
    humManual = 0.5,    -- manual: volume, 0 to 1

    -- Manual Hub Exits (MHEs, manual_exits.lua): every base-game world has an exit portal that leads to the first portal to that world
    -- here (for the game's homes, their own portal-room portal), or, with none, back to the portal room (the Failsafe Exit).
    -- To switch a world's MHE off, name its arrival pad:
    -- mhe = { train_start = false },

    -- Multiplayer (experimental): when you join someone else's game, your hub stands down and the host's portals apply to you. Only
    -- your hum volume (and your look, on a host portal that leads where yours in that slot does) is used on your machine. List the same
    -- custom worlds as the host, with their paks installed. clientMode = false is for testing only: your hub then spawns its own portals.
    -- clientMode = true,

    -- The hub's world tracker (holds you safely while a custom world loads, and puts you back if a load fails). Leave it on;
    -- tracker = false is for testing only.
    -- tracker = true,

    -- Parts of a game portal look to switch off, by look. Example: hide the "Swirl" part (the accretion disk) of SnowFlurry:
    --   ["/Game/Particles/Niagara_Portal_SnowFlurry.Niagara_Portal_SnowFlurry"] = { "Swirl" },
    -- SnowFlurry parts: Blackhole, smoke, snowflakes, SnowParticle01, SnowParticle02, Swirl. The portal part itself can never be switched off.
    hideEmitters = {
    },

    -- Custom worlds (unsupported in 1.0, a preview of 2.0): worlds that ship their own pak in Content\Paks\~mods. A world is loaded by
    -- spawning its loader actor, and an arrival pad with the world's ID is spawned at origin + arrive, so a portal can use that ID as its
    -- destination. Custom worlds always lead back to the portal they were entered by; exits does not apply to them.
    --   loaderAsset / loaderClass  the loader actor Blueprint in the pak and its class name
    --   level                      the map it streams (used to see when the world is ready)
    --   origin                     where the loader is spawned, far from the Facility: x, y, z
    --   arrive                     the arrival pad, relative to origin: x, y, z (floor) and yaw (a map maker may set it on the loader instead)
    --   killZ                      optional: a player who falls below origin z + killZ is put back on the arrival pad
    -- The world's own settings (title, home or vignette, lighting, ...) are best set by its map maker on the loader Blueprint.
    -- Example: World D from the P.H.A.T. Custom World Demo download (Preset 4 sets up all four demo worlds), with a portal to it:
    --   world_d_start = { loaderAsset = "/Game/Mods/World_D/BP_World_D_Loader", loaderClass = "BP_World_D_Loader_C",
    --     level = "/Game/Mods/World_D/Maps/World_D_L0", origin = { 1100000, 1000000, 0 }, arrive = { 0, 0, 0, 0 }, killZ = -3000 },
    -- and in portals:  { slot = "C-4", name = "World D", destination = "world_d_start" },
    worlds = {
    },

    -- Your portals. Examples (remove the leading -- to use; one slot per portal):
    --   { slot = "A-3", name = "Dunkeltaler Forest", destination = "signal_start", exits = "manual" },
    --   { slot = "A-4", name = "Flathill", destination = "fog_start", exits = "manual",
    --     design = "/Game/Particles/Niagara_Portal_Fog.Niagara_Portal_Fog", lightColor = { 0.6, 0.7, 1.0 }, lightBrightness = 1.5 },
    --   { slot = "B-1", name = "The Train", destination = "train_start", exits = "dynamic" },
    --   { slot = "C-1", name = "Some Distant Shore", destination = "DistantShore", exits = "manual", forceComplete = true },
    portals = {
    },
}
