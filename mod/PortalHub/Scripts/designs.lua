-- Portal Hub: saved portal designs. Made in the config editor's PORTAL DESIGNER tab (PortalHubConfig.bat); you may edit them here too.
-- A portal in config.lua uses one by its name:  design = "Cordona Arch".  A design value starting with / is one of the game's own looks.
-- A design is a ring drawn on the pad (the pad's own look is hidden behind it). Fields:
--   ring      one of the 24 Geo rings "<Shape>_<Type>" (Arch, Gothic, Square, Door, Round, Oval x Con, Col, Ren, Pri; they need the
--             PortalHubLooks_P pak) or one of the game's ring materials (M_Portal_Garden, M_Portal_Friendly_White, M_Portal_Salem, ...)
--   size      the ring's width and height in metres, as you see it
--   tint      its colour, red, green, blue from 0 to 1 (left out: grey)
--   scene     the picture inside the ring (TC_Portal_Alps, TC_Portal_Warehouse, TC_H_Cabin, ...)
--   height    how high its centre sits above the pad, in cm (left out: its bottom 28 cm above the pad)
--   mheHeight the height on the portal's Manual Hub Exit, if it should differ
-- Restart the game to apply (or NUMPAD 1 in the portal room, for designs already named in config.lua).

return {
    ["Cordona Arch"] = {
        ring = "Arch_Col",
        size = { 1.0, 2.0 },
        tint = { 0.71, 0.51, 1.0 },
        height = 128,
    },
    ["Mall Door"] = {
        ring = "Door_Pri",
        size = { 1.75, 3.0 },
        scene = "TC_Portal_Warehouse",
        height = 178,
    },
    ["Garden Ring"] = {
        ring = "M_Portal_Garden",
        size = { 1.4, 1.4 },
        tint = { 0.4, 1.0, 0.5 },
        height = 110,
    },
}
