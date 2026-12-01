-- Portal Hub: the author's demo portal designs (P3 - Portal Designer Demo uses them). Made by LuciDin in the config editor's
-- PORTAL DESIGNER tab (29 November 2026). Shipped with Portal Hub in Mods\PortalHub\Presets\ and read by the hub beside your own
-- designs.lua: any portal may use them by name (design = "DEMO: Geo Arch"); a design of your own with the same name wins. Updates of
-- Portal Hub replace this file, so keep designs of your own in designs.lua (the config tool writes that one, never this). Fields as in
-- designs.lua: ring, size { w, h } in metres, tint { r, g, b } 0-1, scene, height in cm. Released under CC0 like the rest of Portal Hub.

return {
    ["DEMO: Friendly Lavender"] = {
        ring = "M_Portal_Friendly",
        size = { 1.38, 1.79 },
        tint = { 0.502, 0.502, 1 },
        scene = "TC_Portal_Anteverse_A",
    },
    ["DEMO: Geo Arch"] = {
        ring = "Gothic_Ren",
        size = { 1, 2 },
        scene = "TC_Portal_Fog",
    },
    ["DEMO: White Hole"] = {
        ring = "BlackHole",
        size = { 2, 2 },
        tint = { 1, 1, 1 },
    },
    ["DEMO: Thundersphere"] = {
        ring = "LightningSphere",
        size = { 1.5, 1.5 },
        tint = { 0.502, 1, 1 },
        height = 144,
    },
    ["DEMO: Geo Square"] = {
        ring = "Arch_Col",
        size = { 1, 2 },
        scene = "TC_ZagTest",
    },
    ["DEMO: Tiny"] = {
        ring = "Tiny",
        size = { 0.6, 0.6 },
        tint = { 1, 0.91, 0.102 },
    },
    ["DEMO: Geo Door"] = {
        ring = "Door_Con",
        size = { 1.75, 3 },
        tint = { 0, 0.502, 0 },
    },
    ["DEMO: Mall Door"] = {
        ring = "M_WorldPortal_Warehouse",
        size = { 1.54, 2.3 },
        tint = { 1, 0.125, 0.125 },
        scene = "TC_Portal_Warehouse",
    },
    ["DEMO: Rift"] = {
        ring = "Rift",
        size = { 1, 1 },
        tint = { 1, 0.125, 0.125 },
        height = 110,
    },
}
