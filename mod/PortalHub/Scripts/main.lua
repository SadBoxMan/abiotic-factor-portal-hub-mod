-- Portal Hub: lets modders connect worlds to the Homeworld portal room.
-- Reads Scripts/config.lua, spawns a teleporter pad into each configured slot whenever the world loads, routes the
-- return trip back through the portal the player came in by, and lowers the hub's portal hum as portals are added.
-- In someone else's game (no authority here) the hub stands down: the host's hub runs the portals, exits and worlds, and this one only sets
-- the hum (see "client mode" further down).
-- Console commands (the game's console): ph_reload = respawn the configured portals now      ph_unload = remove all hub portals
-- A release build binds no key at all (LuciDin, 6 Dec, CRD-061); dev builds also have NUMPAD 1 / 2 for the same (the DEV_KEYS block).

local UEHelpers = require("UEHelpers")
local Slots = require("slots")
-- config.lua (the portals) is read from the file like manual_exits.lua and designs.lua (UE4SS keeps a required module), so a config.lua
-- the editor saved after the game started is used at the next Restart All Mods. The main download ships none (LuciDin, 26 Nov: an upgrade
-- must never overwrite the player's portals): a missing file means no hub portals yet (logged once, at the end of this file), and the
-- editor creates it on its first save. A config.lua that is there but broken still stops the mod with its error, so a typo is never hidden.
-- With no config.lua, the hub reads config.example.lua beside it (shipped in the main download for setting portals up by hand; LuciDin,
-- 26 Nov, CRD-051), the same guarded way: a broken example errors like a broken config. As shipped, its portals are all commented out.
local Config, CONFIG_MISSING, CONFIG_FROM = nil, false, "config.lua"
do
    local function read_lua(path, label)       -- nil if the file can't be opened; the table it returns, or an error naming the file
        local f = path and io.open(path, "rb")
        if not f then return nil end
        local text = f:read("*a")
        f:close()
        if text:sub(1, 3) == "\239\187\191" then text = text:sub(4) end      -- a BOM (an editor that adds one) would break load()
        local chunk, err = load(text, "=" .. label)
        if not chunk then error(label .. ": " .. tostring(err), 0) end
        local t = chunk()
        if type(t) ~= "table" then error(label .. " did not return a table", 0) end
        return t
    end
    local path = rawget(_G, "PORTALHUB_CONFIG_PATH") or "ue4ss/Mods/PortalHub/Scripts/config.lua"     -- relative to UE4SS's folder
    Config = read_lua(path, "config.lua")
    if not Config then
        package.loaded["config"] = nil
        local ok, r = pcall(require, "config")
        if ok then Config = r
        elseif not tostring(r):find("module 'config' not found", 1, true) then error(r, 0) end
    end
    if Config == nil then
        local example = rawget(_G, "PORTALHUB_CONFIG_EXAMPLE_PATH") or (path:gsub("config%.lua$", "config.example.lua"))
        Config = read_lua(example, "config.example.lua")
        if not Config and package.searchpath then                          -- the path above is relative: try beside slots.lua as well
            local slots = package.searchpath("slots", package.path)
            if slots then Config = read_lua(slots:gsub("slots%.lua$", "config.example.lua"), "config.example.lua") end
        end
        if Config then CONFIG_FROM = "config.example.lua" else Config, CONFIG_MISSING = {}, true end
    end
    if type(Config) ~= "table" then error("config.lua did not return a table", 0) end
end

local TELEPORTER_CLASS = "/Game/Blueprints/Environment/Teleporters/BP_Teleporter_ParentBP.BP_Teleporter_ParentBP_C"
local HOMEWORLD_CLASS = "/Game/Blueprints/Environment/Teleporters/BP_Teleporter_HomeWorld.BP_Teleporter_HomeWorld_C"
local ATTEMPT_FN = TELEPORTER_CLASS .. ":AttemptTeleport"
local ID_PREFIX = "hub_"
local LEGACY_PREFIXES = { "portalroom_" }          -- pads left behind by the old proof-of-concept mod
local DEFAULT_DESIGN = "/Game/Particles/Niagara_Portal.Niagara_Portal"
local HUM_MODE = Config.humMode or "dynamic"      -- "dynamic", "manual" or "default"
local HUM_FLOOR = Config.humFloor or 0.15
local HUM_MANUAL = Config.humManual or 0.5
local SPAWN_DELAY_MS = 4000

-- The two DLC areas, Stone Garden (H_Garden_*, the game's entitlement row HomeworldGarden) and Torii (H_Japan_*, row SupportersEdition),
-- are gated by the game's own home pads and level streaming. A hub portal must not get round that: the hub leads into a DLC area only when
-- this session owns its DLC, by the game's own rule (LuciDin, 13 and 14 November; CRD-033, findings/dlc-ownership-2026-11.md). Ownership is
-- AbioticGameState:HasServerGameEntitlement, the check behind the game's own home portals: the session's answer, so the hub opens exactly
-- where the game's own portals do. In a hosted game that is the host's DLC, for everyone in it (the wiki's Torii and Temple of Stone
-- pages; the game's per-player lists apply to dedicated servers). Tried in game 14 November (CordonaDlcSurvey). It is read when the portals spawn
-- and again by the backstop; unreadable counts as not owned. For an area that is not owned, four guards, so hand edits can't get round it:
--   names  a destination starting with h_garden or h_japan is refused. Always refused, owned or not: the hub's own pad IDs (hub_...: an MHE
--          stands inside its world) and custom worlds whose ID, loader or level names a DLC area. Compared in lower case, as pad IDs are.
--   spots  a manual portal's spot, an MHE or the Failsafe Exit inside the area is refused (a custom world's origin, arrival or exit there:
--          always).
--   pads   a hub portal whose destination pad stands inside the area (a player-built portal, for example) is not spawned.
--   use    a player who lands inside the area after using a hub pad is sent straight back (the backstop for anything the rest missed, and
--          for an owner who left the session).
-- The config editor refuses the always-refused names and warns about DLC destinations (it can't know ownership: hubdata.is_dlc).
local DLC = {     -- everything the four guards need, in one table (main.lua is near Lua's limit of 200 locals in one function)
    prefixes = { "h_garden", "h_japan" },
    byPrefix = { h_garden = "Stone Garden", h_japan = "Torii" },
    rows = { ["Stone Garden"] = "HomeworldGarden", Torii = "SupportersEdition" },     -- DT_GameEntitlements rows, as the game's home pads name them
    tablePath = "/Game/Blueprints/DataTables/DT_GameEntitlements.DT_GameEntitlements",
    owned = {},                                  -- area -> true at the last check (DLC.check_owned); anything else counts as not owned
    checked = false,                             -- false until the first check (at mod load nothing can be asked yet)
    pretend = false,                             -- dev key PAUSE: act as if this session owned no DLC, to try the guards as an owner
    hubPrefixes = { "hub_", "portalroom_" },     -- the hub's own pad IDs (ID_PREFIX, LEGACY_PREFIXES below), in lower case
    worlds = {},                                 -- custom worlds refused for a DLC area (resolve_worlds): their portals are refused too
    backstopMs = { 100, 600, 1500 },             -- when the backstop looks at a player after a hub pad use (DLC.backstop)
    margin = 10000,                              -- 100 m around each box: a streaming volume only triggers the load, the level may reach past it
    -- Boxes around the two areas (min and max corner): the game's own DLC-gated streaming volumes (AbioticLevelStreamingVolume_155,
    -- RequiredEntitlement HomeworldGarden; _109, SupportersEdition), read by CordonaDlcSurvey on 14 November (v1.5.0). One volume each, and
    -- each holds its area's arrival pad. Hardcoded, so the check needs no game call. Clearance with the margin: the Cabin's area lies under
    -- Torii in X/Y but some 500 m lower (its pad is 593 m from the Torii box); the nearest MHE (salem_begin) is 785 m away.
    areas = {
        { name = "Stone Garden", lo = { 115267.3, 146550.4, 51058.6 }, hi = { 139267.3, 168550.4, 67058.6 } },
        { name = "Torii", lo = { 114882.5, 110733.3, 56452.5 }, hi = { 138882.5, 132733.3, 64452.5 } },
    },
}

function DLC.starts(s, prefixes)
    if type(s) ~= "string" then return false end
    s = s:lower()
    for _, p in ipairs(prefixes) do
        if s:sub(1, #p) == p then return true end
    end
    return false
end
function DLC.name(s) return DLC.starts(s, DLC.prefixes) end
function DLC.hub_name(s) return DLC.starts(s, DLC.hubPrefixes) end
-- does a package or class path name a DLC area in one of its parts (between / and .), like /Game/Maps/H_Garden? Not inside a word: Th_Gardens is fine.
function DLC.names_map(path)
    if type(path) ~= "string" then return false end
    for part in path:gmatch("[^/%.]+") do
        if DLC.name(part) then return true end
    end
    return false
end
-- the DLC area a point (a table with X, Y, Z) stands in, or nil
function DLC.area_at(p)
    if type(p) ~= "table" then return nil end
    local x, y, z = tonumber(p.X or p[1]), tonumber(p.Y or p[2]), tonumber(p.Z or p[3])
    if not (x and y and z) then return nil end
    for _, a in ipairs(DLC.areas) do
        if x >= a.lo[1] - DLC.margin and x <= a.hi[1] + DLC.margin and y >= a.lo[2] - DLC.margin and y <= a.hi[2] + DLC.margin
                and z >= a.lo[3] - DLC.margin and z <= a.hi[3] + DLC.margin then
            return a.name
        end
    end
    return nil
end
-- the DLC area a pad name belongs to (H_Garden_* -> Stone Garden), or nil
function DLC.area_of_name(s)
    if type(s) ~= "string" then return nil end
    s = s:lower()
    for p, area in pairs(DLC.byPrefix) do
        if s:sub(1, #p) == p then return area end
    end
    return nil
end
-- Does this session own an area's DLC? The game's own server-wide check, with a handle into its entitlement table (a plain struct: the
-- table object and a row name). true / false, or nil when it can't be asked (no world or game state yet, the call failed).
function DLC.read_owned(area)
    local row = DLC.rows[area]
    if not row then return nil end
    local ok, r = pcall(function()
        local world = UEHelpers.GetWorld()
        if not (world and world:IsValid()) then return nil end
        local gs = world.GameState
        if not (gs and gs:IsValid()) then return nil end
        local dt = StaticFindObject(DLC.tablePath)
        if not (dt and dt:IsValid()) then return nil end
        return gs:HasServerGameEntitlement({ DataTable = dt, RowName = FName(row) })
    end)
    if ok and type(r) == "boolean" then return r end
    return nil
end
-- Refresh DLC.owned for both areas (host: when the portals spawn, and in the backstop). A line is logged whenever the answer changes.
function DLC.check_owned(why)
    for area in pairs(DLC.rows) do
        local v = nil
        if not DLC.pretend then v = DLC.read_owned(area) end
        local now = v == true
        if DLC.owned[area] ~= now or not DLC.checked then
            print("[PortalHub] DLC: " .. area .. " is " .. (now and "owned in this session: hub portals may lead there" or
                ((DLC.pretend and "treated as not owned (dev test)" or (v == nil and "not readable, so treated as not owned" or "not owned in this session"))
                .. ": the hub never leads there")) .. " (" .. why .. ")\n")
        end
        DLC.owned[area] = now
    end
    DLC.checked = true
end
function DLC.open(area) return area ~= nil and DLC.owned[area] == true end
-- the area a point stands in, but only if that area is closed to the hub (its DLC not owned), or nil
function DLC.closed_at(p)
    local area = DLC.area_at(p)
    if area and not DLC.open(area) then return area end
    return nil
end

local state = { entries = {}, dests = {}, byId = {}, byManual = {}, byMhe = {}, hubMode = {}, acts = {}, hooked = false, pending = false }
-- Every delayed action goes through state.later (CRD-032). ExecuteWithDelay runs its callback on UE4SS's async thread, in this mod's own Lua
-- state, with no lock against the game thread's callbacks: two threads in one Lua state can damage it ("Ref was not function", crashes).
-- ExecuteInGameThreadWithDelay (UE4SS 1.25.0) waits and runs on the game thread only; an older UE4SS gets the old pair.
function state.later(ms, fn)
    ms = math.floor(ms)
    if ExecuteInGameThreadWithDelay then ExecuteInGameThreadWithDelay(ms, fn) else ExecuteWithDelay(ms, function() ExecuteInGameThread(fn) end) end
end
-- Forced completion (CRD-040, opt-in): two base-game worlds never lift portal sickness, because their Vignette_Zone waits on a flag the
-- game never sets. forceComplete = true on a hub portal to one of them points that world's zone at a hub-owned flag
-- ("PortalHub_force_<key>_Completed") and sets it; the game's own flag is never set (it gates other story content). A world counts as
-- forced while any portal to it has the key; with none left, the hub clears its own flag on the next load (the undo). Host only.
--   destination -> key (the hub flag's name), the game's flag the zone waits on, the title, its map (the zone's full name holds
--   "/Game/Maps/<map>.", known from the moment it is created), and where its zone stands (read in game with the
--   lab, 15 November: V_TheWall / V_DistantShore PersistentLevel.Vignette_Zone_C_0, both on DemoNeverSet). A zone is matched within 1 km
--   of that spot, and only while it still waits on the game's flag. The rest of the code is with the presence tracker (state.force.tick).
state.force = { on = {}, done = {}, set = {}, zone = {}, wake = {}, misses = {}, scanAt = {}, inside = {}, arrivals = {}, worlds = {
    wall_start   = { key = "wall",         flag = "DemoNeverSet", title = "GATE Arch Defense Facility", map = "V_TheWall",      at = { -334930, 333386 } },
    DistantShore = { key = "distantshore", flag = "DemoNeverSet", title = "Some Distant Shore",         map = "V_DistantShore", at = { 332356, -333983 } },
} }
-- Saved portal designs (CRD-044): designs.lua beside config.lua, read with manual_exits.lua; a portal's design = "Name" uses one. The code
-- is with the looks (Designs.resolve, Designs.apply); one table, as main.lua is near Lua's limit of 200 locals in one function.
local Designs = { list = {}, key = nil, mats = {}, said = {} }
local is_client             -- true on a joining player's machine (client mode, CRD-027); defined with the presence tracker below
local spawn_all             -- spawns the hub portals (defined at the end; the tracker also calls it, CRD-028)

-- Hub Exits (CRD-012): what a base-game world's own exits do for a hub portal leading to it. exitMode = ... sets modes 1-3 for every portal
-- ("game" if not set); exits = ... on a portal overrides it, and is the only way to choose mode 4. Numbers 1-4 work too.
--   game     1  the world's exits are the game's: the hub only takes players in
--   hub      2  the world's exits take everyone to the hub portal, however they came in
--   dynamic  3  per player: someone who came in through a hub portal leaves to it, someone who came the game's way leaves the game's way
-- MHEs (Manual Hub Exits, manual_exits.lua): every world with a recorded MHE also gets that exit portal on its own, unless config.lua switches
-- it off (mhe = { [arrival pad id] = false }). It leads to the first hub portal to that world (for the game's homes, such as the Cabin, their
-- own hub-room portal), or, if there is none, to the Failsafe Exit: a
-- hidden landing on the portal room's first floor in front of the door (manual_exits.lua failsafe = { x, y, z, yaw }, where the player stands).
-- A world whose hub portal uses mode 4 needs no extra MHE: that portal's manual portal is its MHE.
--   manual   4  the hub portal leads to the world's MHE (manual_exits.lua; a portal cannot carry its own spot: the hub portals are final) that
--               always leads back to the hub portal; the world's own exits stay the game's. manualBuffs = true also gives the buffs of the
--               world's true exit there (off by default: it makes the game much easier).
-- game, hub and dynamic exclude each other. Custom worlds always return to the hub through their arrival pad, so they have no mode.
local EXIT_MODE_NUMBERS = { "game", "hub", "dynamic", "manual" }
local EXIT_MODES = { game = true, hub = true, dynamic = true, manual = true }
local function exit_mode(v)
    if type(v) == "number" then v = EXIT_MODE_NUMBERS[v] end
    if type(v) == "string" and EXIT_MODES[v:lower()] then return v:lower() end
    return nil
end
local DEFAULT_EXIT_MODE = exit_mode(Config.exitMode) or "game"
if DEFAULT_EXIT_MODE == "manual" then DEFAULT_EXIT_MODE = "game" end      -- the global choice is modes 1-3 only (reported in resolve_config)
-- The MHEs (Manual Hub Exits, manual_exits.lua) are read again each time the hub portals are spawned, so one recorded with the lab's INSERT
-- is used at the next spawn (ph_reload in the console, Restart All Mods, a dev build's NUMPAD 1), without restarting the game. The file itself is read (not require: UE4SS keeps a module it has loaded even after
-- package.loaded is cleared, 9 November); require is only the fallback when the file cannot be opened. mheKey says whether it changed.
local MHE_PATH = rawget(_G, "PORTALHUB_MHE_PATH") or "ue4ss/Mods/PortalHub/Scripts/manual_exits.lua"   -- relative to UE4SS's working folder
local MANUAL_EXITS, mheKey = {}, nil
local function load_manual_exits()
    local t = nil
    local f = io.open(MHE_PATH, "rb")
    if f then
        local text = f:read("*a")
        f:close()
        local chunk = load(text, "=manual_exits.lua")
        local ok, r = pcall(chunk or error)
        if ok and type(r) == "table" then t = r end
    end
    if not t then
        package.loaded["manual_exits"] = nil
        local ok, r = pcall(require, "manual_exits")
        t = (ok and type(r) == "table") and r or {}
    end
    local keys = {}
    for k, v in pairs(t) do
        if type(v) == "table" then keys[#keys + 1] = tostring(k) .. "=" .. table.concat({ tostring(v[1]), tostring(v[2]), tostring(v[3]), tostring(v[4]) }, ",") end
    end
    table.sort(keys)
    MANUAL_EXITS = t
    local key = table.concat(keys, ";")
    local changed = mheKey ~= nil and key ~= mheKey
    mheKey = key
    return changed, #keys
end
load_manual_exits()
local worldDefs = {}     -- custom worlds from config.worlds, checked (see resolve_worlds)
local worldState = {}    -- id -> { status = "loading" | "ready" | "failed", tries = n }

local function log(msg) print("[PortalHub] " .. msg .. "\n") end

local function has_prefix(id, prefix) return id:sub(1, #prefix) == prefix end

local function is_hub_id(id)
    if has_prefix(id, ID_PREFIX) then return true end
    for _, p in ipairs(LEGACY_PREFIXES) do
        if has_prefix(id, p) then return true end
    end
    return false
end

local function all_pads()
    local list = {}
    for _, t in ipairs(FindAllOf("BP_Teleporter_ParentBP_C") or {}) do
        if t:IsValid() then list[#list + 1] = t end
    end
    return list
end

local function pad_id(t)
    local ok, id = pcall(function() return t.MyTeleporterID:ToString() end)
    if ok then return id end
    return nil
end

-- Turn config.lua into a checked list of entries; bad entries are logged and skipped.
local function resolve_config()
    local entries, used, dests, forced = {}, {}, {}, {}
    for i, p in ipairs(Config.portals or {}) do
        local slot = Slots.byId[p.slot]
        if not slot then
            log("config entry " .. i .. ": unknown slot '" .. tostring(p.slot) .. "', skipped")
        elseif slot.base then
            log("config entry " .. i .. ": slot " .. p.slot .. " holds a game portal, skipped")
        elseif used[p.slot] then
            log("config entry " .. i .. ": slot " .. p.slot .. " is already used, skipped")
        elseif DLC.name(p.destination) and not DLC.open(DLC.area_of_name(p.destination)) then
            log("config entry " .. i .. ": " .. p.destination .. " is a DLC area and cannot be a destination, skipped ("
                .. (DLC.checked and (DLC.area_of_name(p.destination) .. " is not owned in this session") or "ownership is checked when the portals spawn") .. ")")
        elseif DLC.hub_name(p.destination) then
            log("config entry " .. i .. ": " .. p.destination .. " is one of the hub's own pads and cannot be a destination, skipped")
        elseif type(p.destination) == "string" and DLC.worlds[p.destination] then
            log("config entry " .. i .. ": " .. p.destination .. " is a custom world refused for a DLC area (see the worlds line above), skipped")
        elseif type(p.destination) ~= "string" or p.destination == "" then
            log("config entry " .. i .. ": missing destination, skipped")
        else
            local lc, lb = nil, nil
            if type(p.lightColor) == "table" and #p.lightColor >= 3 then
                lc = {}
                for k = 1, 3 do lc[k] = math.min(1.0, math.max(0.0, tonumber(p.lightColor[k]) or 0.0)) end
            end
            if p.lightBrightness ~= nil then
                lb = tonumber(p.lightBrightness)
                if lb and lb <= 0 then lb = nil end
            end
            used[p.slot] = true
            local world = worldDefs[p.destination]
            local mode, manual = nil, nil
            if not world then
                mode = DEFAULT_EXIT_MODE
                if p.exits ~= nil then
                    mode = exit_mode(p.exits)
                    if not mode then
                        log("config entry " .. i .. ": unknown exits '" .. tostring(p.exits) .. "', using \"" .. DEFAULT_EXIT_MODE .. "\"")
                        mode = DEFAULT_EXIT_MODE
                    end
                end
                if mode == "manual" then
                    local function spot(m)
                        if type(m) == "table" and tonumber(m[1]) and tonumber(m[2]) and tonumber(m[3]) then
                            return { tonumber(m[1]), tonumber(m[2]), tonumber(m[3]), tonumber(m[4]) or 0.0 }
                        end
                        return nil
                    end
                    if p.manual ~= nil then
                        log("config entry " .. i .. ": manual is ignored: a hub portal has no spot of its own; edit the MHE of " .. p.destination .. " in manual_exits.lua")
                    end
                    manual = spot(MANUAL_EXITS[p.destination])
                    local area = manual and DLC.closed_at(manual)
                    if area then
                        log("config entry " .. i .. ": the manual portal spot of " .. p.destination .. " (manual_exits.lua) is inside a DLC area (" .. area
                            .. "); the hub never leads there; using \"game\"")
                        manual, mode = nil, "game"
                    elseif not manual then
                        log("config entry " .. i .. ": exits = \"manual\", but " .. p.destination .. " has no manual portal yet (manual_exits.lua); using \"game\"")
                        mode = "game"
                    end
                end
            elseif p.exits ~= nil then
                log("config entry " .. i .. ": " .. p.destination .. " is a custom world, which always returns to the hub; exits ignored")
            end
            if mode ~= "manual" then dests[p.destination] = true end
            local style = Designs.resolve(p.design, "config entry " .. i)     -- a saved design's name, or a game look's path (CRD-044)
            entries[#entries + 1] = {
                slot = slot,
                name = p.name or p.destination,
                dest = p.destination,
                design = style.path or DEFAULT_DESIGN,
                style = style,
                world = worldDefs[p.destination],
                lightColor = lc,
                lightBrightness = lb,
                id = ID_PREFIX .. (p.slot:gsub("-", "")),
                exits = mode,
                manual = manual,
                manualBuffs = mode == "manual" and p.manualBuffs == true,
            }
            local e = entries[#entries]
            if manual then e.manualId = e.id .. "_manual" end
            if p.forceComplete == true then
                if not world and state.force.worlds[p.destination] then forced[p.destination] = true
                else log("config entry " .. i .. ": forceComplete is only for GATE Arch Defense (wall_start) and Some Distant Shore (DistantShore); ignored for " .. p.destination) end
            end
        end
    end
    state.force.on = forced
    for dest in pairs(forced) do log("forced completion: on for " .. state.force.worlds[dest].title .. " (forceComplete on a portal to " .. dest .. ")") end
    local byId, byManual, hubMode, acts = {}, {}, {}, {}
    for _, e in ipairs(entries) do
        byId[e.id] = e
        if e.manualId then byManual[e.manualId] = e end
        if e.exits == "hub" and not hubMode[e.dest] then hubMode[e.dest] = e.id end
        if e.exits == "hub" or e.exits == "dynamic" then acts[e.dest] = true end
    end
    state.entries, state.dests, state.byId, state.byManual, state.hubMode, state.acts = entries, dests, byId, byManual, hubMode, acts
    if Config.exitMode ~= nil and not exit_mode(Config.exitMode) then log("config: unknown exitMode '" .. tostring(Config.exitMode) .. "', using \"game\"") end
    if exit_mode(Config.exitMode) == "manual" then log("config: exitMode is for modes 1-3 (game, hub, dynamic); \"manual\" is chosen per portal; using \"game\"") end
end

-- A destroyed actor is still found (and IsValid) until the frame ends, so apply_hum, which runs in the same call, skips the pads destroyed here
-- (after Restart All Mods it counted 20 hub pads for 10: CRD-028). Keyed by address: each FindAllOf hands out new Lua objects.
local doomed = {}
local function obj_key(t)
    local ok, a = pcall(function() return t:GetAddress() end)
    if ok and a then return a end
    return t
end

local function destroy_hub_pads()
    local n = 0
    doomed = {}
    for _, t in ipairs(all_pads()) do
        local id = pad_id(t)
        if id and is_hub_id(id) then doomed[obj_key(t)] = true; t:K2_DestroyActor(); n = n + 1 end
    end
    return n
end

-- Hub hum volume (hub room pads only: the base 3 entrances plus ours), chosen by config.humMode:
--   "default"  leave the game's volume alone (hub pads are set back to normal)
--   "manual"   every hub pad uses humManual
--   "dynamic"  unchanged with just the base 3 portals, then an equal step down per added portal, reaching
--              humFloor when every open slot is filled:   volume = 1 - added * (1 - humFloor) / openSlots
local function hum_multiplier(added)
    if HUM_MODE == "default" then return 1.0 end
    if HUM_MODE == "manual" then return math.min(1.0, math.max(0.0, HUM_MANUAL)) end
    if Slots.openCount > 0 then
        return math.max(HUM_FLOOR, 1.0 - added * (1.0 - HUM_FLOOR) / Slots.openCount)
    end
    return 1.0
end

local function apply_hum(added)
    local mult = hum_multiplier(added)
    local touched = 0
    for _, t in ipairs(all_pads()) do
        local id = pad_id(t)
        if id and (is_hub_id(id) or Slots.baseEntrances[id]) and not doomed[obj_key(t)] then
            pcall(function()
                local h = t.PortalHumLoop
                if h and h:IsValid() then h:SetVolumeMultiplier(mult); touched = touched + 1 end
            end)
        end
    end
    doomed = {}              -- only good for the call that destroyed them (a freed address can be used again later)
    log(string.format("hum volume (%s) x%.3f on %d hub pad(s) (%d added)", HUM_MODE, mult, touched, added))
end
-- Look and hidden parts of a portal's particle effect. Hidden parts (hideEmitters)
-- come from config.lua.
local function apply_design(actor, design)
    local sys = StaticFindObject(design)
    if not (sys and sys:IsValid()) then
        local ok, loaded = pcall(LoadAsset, design)
        if ok then sys = StaticFindObject(design) end
    end
    if not (sys and sys:IsValid()) then log("design not found: " .. design) return end
    local ok, err = pcall(function()
        local pl = actor.ParticleLoop
        pl:SetAsset(sys, true)
        pl:Activate(true)
    end)
    if not ok then log("could not apply design " .. design .. ": " .. tostring(err)) return end

    local hide = Config.hideEmitters and Config.hideEmitters[design]
    if hide then
        for _, name in ipairs(hide) do
            local lname = tostring(name):lower()
            local ok3, err3
            if lname == "portal" or lname == "portalmap" then
                ok3, err3 = false, "the portal part of a look cannot be switched off"
            else
                ok3, err3 = pcall(function() actor.ParticleLoop:SetEmitterEnable(FName(name), false) end)
            end
            log(ok3 and ("  effect part off: " .. name) or ("  could not switch off '" .. name .. "': " .. tostring(err3)))
        end
    end
end
-- Pad light: each portal pad has a light that tints its surroundings. lightColor = { r, g, b } (0 to 1) sets its colour and
-- lightBrightness = 1.5 multiplies its intensity (both optional). Works with every portal look.
local function apply_light(actor, e)
    if not (e.lightColor or e.lightBrightness) then return end
    local ok, err = pcall(function()
        local light = actor.PointLight
        if not (light and light:IsValid()) then error("the pad has no light component") end
        if e.lightColor then
            light:SetLightColor({ R = e.lightColor[1], G = e.lightColor[2], B = e.lightColor[3], A = 1.0 }, true)
        end
        if e.lightBrightness then
            local base = light.Intensity
            light:SetIntensity(base * e.lightBrightness)
        end
    end)
    local what = {}
    if e.lightColor then what[#what + 1] = string.format("colour %.2f, %.2f, %.2f", e.lightColor[1], e.lightColor[2], e.lightColor[3]) end
    if e.lightBrightness then what[#what + 1] = string.format("brightness x%.2f", e.lightBrightness) end
    log(ok and ("  pad light: " .. table.concat(what, ", ")) or ("  could not set the pad light: " .. tostring(err)))
end

-- Portal designs (CRD-044, findings/portal-designer-2026-11.md) --------------------------------------------------------------------------
-- designs.lua beside config.lua holds named designs, written by the config editor's PORTAL DESIGNER tab (or by hand). A design is a ring
-- (LuciDin, 16 Nov: "only the customizable rings"; the pad's own look is always hidden behind it):
--   ["Name"] = { ring = "<Shape>_<Type>" (our Geo rings) or "M_Portal_..." (a game ring material), size = { w, h } (metres, the ring as
--                seen), tint = { r, g, b } (grey when left out), scene = "TC_...", params = { Name = number }, height = cm, mheHeight = cm }
-- A portal's design = "Name" uses one; a value starting with / is a game look, as before. Every hub portal and MHE sits at its look's
-- height from LuciDin's sheet (docs/portal-heights.csv, LuciDin 15 Nov: "every portal"); a ring at its design's height. An MHE takes the
-- design, light and height of the hub portal it leads to (LuciDin's rule, CRD-041); mheHeight overrides the height there (the Door rule).
-- The ring is CRD-042's mesh ring with only calls the lab proved: AddComponentByClass, SetCollisionEnabled(0) before the shape, SetStaticMesh
-- (the engine plane stood up as "square C"), a dynamic instance of the ring material, its colour / scene / number parameters, then the
-- pad's own look hidden (SetVisibility). Our Geo rings load from PortalHubLooks_P with AssetRegistryHelpers:GetAsset (LoadAsset loads
-- nothing from our pak, CRD-043); without the pak (or any ring that can't be drawn) the pad keeps its look and a line is logged.
Designs.PATH = rawget(_G, "PORTALHUB_DESIGNS_PATH") or "ue4ss/Mods/PortalHub/Scripts/designs.lua"     -- relative to UE4SS's working folder
-- The author's demo designs (CRD-053, LuciDin 28 Nov: the Custom Portal Demo preset's designs reach players "through the hub reading a demo
-- file too"): shipped in the package, read only, never written. The player's own designs.lua wins on a same name.
Designs.DEMO_PATH = rawget(_G, "PORTALHUB_DEMO_DESIGNS_PATH") or "ue4ss/Mods/PortalHub/Presets/demo-designs.lua"
Designs.PAK = rawget(_G, "PORTALHUB_LOOKS_PAK") or "../../Content/Paks/~mods/PortalHubLooks_P.utoc"     -- Win64 -> AbioticFactor/Content
-- LuciDin's height per look, in cm above the pad (docs/portal-heights.csv, set in game 14 Nov, CRD-041; the game's own is 158). A test keeps
-- this table and the sheet the same. Rift ignores any height.
Designs.HEIGHTS = {
    Niagara_Portal = 128, Niagara_Portal_Blueverse = 128, Niagara_Portal_Botanical_Green = 128, Niagara_Portal_Botanical_Red = 128,
    Niagara_Portal_Dark = 128, Niagara_Portal_Door = 188, Niagara_Portal_Fog = 128, Niagara_Portal_Friendly = 108,
    Niagara_Portal_Friendly_Black = 108, Niagara_Portal_Friendly_Blue = 108, Niagara_Portal_Friendly_Brown = 108, Niagara_Portal_Friendly_Cyan = 108,
    Niagara_Portal_Friendly_Glitched = 108, Niagara_Portal_Friendly_Green = 108, Niagara_Portal_Friendly_Lime = 108, Niagara_Portal_Friendly_Orange = 108,
    Niagara_Portal_Friendly_Pink = 108, Niagara_Portal_Friendly_Purple = 108, Niagara_Portal_Friendly_Red = 108, Niagara_Portal_Friendly_White = 108,
    Niagara_Portal_Friendly_Yellow = 108, Niagara_Portal_Garden = 138, Niagara_Portal_Greenverse = 128, Niagara_Portal_NightRDoor_2 = 188,
    Niagara_Portal_Redverse = 128, Niagara_Portal_Rift = 158, Niagara_Portal_Salem = 128, Niagara_Portal_Shadowgate2 = 128,
    Niagara_Portal_SnowFlurry = 128, Niagara_Portal_SunDisk = 128, Niagara_Portal_Tiny = 128, Niagara_Portal_Torii = 128,
}
-- Our Geo rings (CRD-043): shape -> starting size in metres (width, height), and the four types
Designs.GEO_SIZES = { Arch = { 1.0, 2.0 }, Gothic = { 1.0, 2.0 }, Square = { 1.0, 1.0 }, Door = { 1.75, 3.0 }, Round = { 1.8, 1.8 }, Oval = { 1.4, 2.0 } }
Designs.GEO_TYPES = { Con = true, Col = true, Ren = true, Pri = true }
-- The game's ring materials on the plane: how much of the plane each one fills, as seen (measured on the 15 Nov stills against the Geo
-- rings: about 45 px per metre), and so its size as seen when the plane is 1.8 m (the stills'). A design's size is the ring as seen, so
-- the plane is scaled by size / fill. The Night Realm arch (M_Portal_Arch) draws nothing on the plane: not offered (LuciDin, 16 Nov).
Designs.GAME_RING_FILL = { M_Portal_Friendly_White = 0.56, M_Portal_Friendly = 0.56, M_Portal_Garden = 0.56, M_Portal_Torii = 0.56,
    M_Portal_Botanical_Green = 0.56, M_Portal_Botanical_Red = 0.56, M_Portal_Salem = 0.89, M_Portal_Shadowgate2 = 0.89,
    M_Portal_Shadowgate_Blue = 0.89, M_WorldPortal_Warehouse = 0.79 }
-- Each game ring's starting size, as seen: its game look's own width and height (CRD-048; LuciDin, 16 Nov: our versions of the game's
-- portals should "carry the game's own dimensions"; measured in the lab's sizes mode against the ring on our plane, make_previews.py).
-- The Mall door is matched on its white frame (our plane draws its purple border weaker than the game's look does), then halved
-- (LuciDin, 16 Nov: "Our version of the Door should have its size cut in half from the base game size"; the game's 3.07 x 3.68 m).
Designs.GAME_RING_SIZE = {
    M_Portal_Friendly_White = { 1.44, 1.60 }, M_Portal_Friendly = { 1.38, 1.59 }, M_Portal_Garden = { 1.36, 1.82 },
    M_Portal_Torii = { 1.32, 1.34 }, M_Portal_Salem = { 2.42, 2.68 }, M_Portal_Shadowgate2 = { 2.48, 2.67 },
    M_Portal_Shadowgate_Blue = { 2.49, 2.77 }, M_Portal_Botanical_Green = { 1.48, 1.47 }, M_Portal_Botanical_Red = { 1.48, 1.53 },
    M_WorldPortal_Warehouse = { 1.54, 1.84 },
}
Designs.RING_LIFT = 28              -- a ring with no height of its own stands with its bottom this far (cm) above the pad
Designs.GREY = { 1.0, 1.0, 1.0 }    -- no tint: each colour at its own grey level (LuciDin, 16 Nov: grey by default, so the stills can be coloured)
Designs.TINT_PARAMS = { "PortalCenterColor", "PortalCenterColor2", "PortalEdge", "DistortionEdge" }
Designs.SQUARE_C = { Pitch = 0.0, Yaw = 90.0, Roll = 90.0 }     -- the engine plane stood up, facing out from the pad (CRD-042 / CRD-043)
-- The four portal types (CRD-048; LuciDin 16 Nov, picked in the lab's variants survey): a game mesh or our plane with a game material,
-- drawn with the same calls as the ring. ring = "BlackHole" / "LightningSphere" / "Tiny" / "Rift" in a design.
--   BlackHole        SnowFlurry's black-hole sphere on its own; colour into InnerColor / OuterColor, completely black without one (LuciDin)
--   LightningSphere  the game's lightning sphere; colour into ShockColor / OutlineColor, its own colours without one
--   Tiny             a glow (M_Sprite, the game's flare) on our plane; colour into Color, white without one
--   Rift             Rift's own look with only its rift part off (distortion, smoke, sparks stay) + a crack on our plane; size changes the
--                    crack only (the effects are sprites and keep the game's size). The crack is our own M_PortalHubLooks_Rift from the
--                    pak (CRD-050: the game's crack takes its colour from its particles, so none took in the lab): colour into Color,
--                    white without one (LuciDin, 16 Nov: "Grey / white"); without the pak, the game's M_Portal_Rift, uncoloured. The
--                    sparks and smoke keep the game's colours.
-- size = { w, h } metres as seen; a sphere is round (w). native = metres the mesh spans at scale 1 (both spheres measured in the lab with
-- StaticMesh GetBounds, 16 Nov: 436.1 cm). params = the type's own settings, set before a design's params: the lightning sphere draws
-- right from outside only below Opacity 1.0 as the game has it (LuciDin's run 4: "it's the transparency that allows the visual bug to ...
-- go away"); his in-game test: "Make the Opacity of the Spark type 50%". heightOf = the game look whose sheet height a design with no
-- height of its own takes (Tiny: "it should carry the height from the game's own Tiny portal"; Rift: its own look's). own = our pak's
-- material, drawn instead of mat when the pak is there (its colour only then; mat is the uncoloured fallback). No scene on any.
Designs.TYPES = {
    BlackHole = { mesh = "/Game/Particles/Materials/SM_Sphere_BlackHole.SM_Sphere_BlackHole", mat = "M_BlackHole_SnowPortal", size = { 2.0, 2.0 },
        native = 4.361, sphere = true, tint = { "InnerColor", "OuterColor" }, untinted = { 0.0, 0.0, 0.0 } },
    LightningSphere = { mesh = "/Game/Particles/Materials/SM_Sphere_Lightning.SM_Sphere_Lightning", mat = "M_Lightning_Sphere", size = { 2.0, 2.0 },
        native = 4.361, sphere = true, tint = { "ShockColor", "OutlineColor" }, params = { Opacity = 0.5 } },
    Tiny = { mat = "M_Sprite", size = { 0.6, 0.6 }, tint = { "Color" }, heightOf = "Niagara_Portal_Tiny" },
    Rift = { mat = "M_Portal_Rift", own = "M_PortalHubLooks_Rift", size = { 2.0, 2.0 }, look = "/Game/Particles/Niagara_Portal_Rift.Niagara_Portal_Rift",
        off = { "rift" }, heightOf = "Niagara_Portal_Rift", tint = { "Color" }, untinted = { 1.0, 1.0, 1.0 } },
}
-- MHEs turn to face the player, sideways only; hub portals keep facing the way they send the player out (LuciDin's facing rule, 16 Nov,
-- mapping confirmed by him). Never turn: the Door and Night Door looks, the Mall door ring, every Geo Door / Arch / Gothic ring. Spheres
-- need no turn. Of the game's own looks only Garden and Torii turn per pad (CRD-042); Salem and Shadowgate can't (their Designer rings
-- turn), the rest already face the camera by themselves.
Designs.FIXED_GEO = { Door = true, Arch = true, Gothic = true }
Designs.FIXED_RINGS = { M_WorldPortal_Warehouse = true }
Designs.TURN_LOOKS = { Niagara_Portal_Garden = true, Niagara_Portal_Torii = true }
Designs.FACE_MS = 100           -- the turn's step while the player is near: 10 times a second
Designs.FACE_IDLE_MS = 500      -- while no MHE that turns is near: is the player near one yet?
Designs.FACE_NEAR = 4000        -- cm: only MHEs this close to the player turn
Designs.face = { list = {}, gen = 0, near = false, pawn = nil }

-- one line per thing per spawn (a missing pak would otherwise be logged for every pad)
function Designs.note(key, msg)
    if Designs.said[key] then return end
    Designs.said[key] = true
    log(msg)
end
-- A stable text of a value, to tell whether designs.lua changed
function Designs.text(v)
    if type(v) ~= "table" then return tostring(v) end
    local keys = {}
    for k in pairs(v) do keys[#keys + 1] = k end
    table.sort(keys, function(a, b) return tostring(a) < tostring(b) end)
    local out = {}
    for _, k in ipairs(keys) do out[#out + 1] = tostring(k) .. "=" .. Designs.text(v[k]) end
    return "{" .. table.concat(out, ",") .. "}"
end
-- One designs file, read from disk like manual_exits.lua: (table, nil), (nil, why) when it is there but broken, or (nil, nil) when missing.
function Designs.read(path, label)
    local f = io.open(path, "rb")
    if not f then return nil, nil end
    local text = f:read("*a")
    f:close()
    if text:sub(1, 3) == "\239\187\191" then text = text:sub(4) end      -- a BOM (an editor that adds one) would break load()
    local chunk, err = load(text, "=" .. label)
    if not chunk then return nil, tostring(err) end
    local ok, r = pcall(chunk)
    if ok and type(r) == "table" then return r, nil end
    return nil, "it did not return a table" .. (ok and "" or (": " .. tostring(r)))
end
-- designs.lua (UE4SS keeps a required module after package.loaded is cleared, so it is read from disk; require is the fallback), then the
-- demo designs (Presets\demo-designs.lua, CRD-053) for every name designs.lua does not have. A missing or broken designs.lua means no saved
-- designs (logged); a missing or broken demo file is not used, with one line each time its state changes. Portals that name a design neither
-- has get the default look. Returns changed, count (designs.lua's own; Designs.demoCount = the demo designs used).
function Designs.load()
    local t, why = Designs.read(Designs.PATH, "designs.lua")
    if not t and not why then
        package.loaded["designs"] = nil
        local ok, r = pcall(require, "designs")
        if ok and type(r) == "table" then t = r end
    end
    if why then log("designs.lua can't be read (" .. why:match("^[^\r\n]*") .. "); no saved designs this time") end
    local list, n = {}, 0
    for name, d in pairs(t or {}) do
        if type(name) == "string" and type(d) == "table" then list[name] = d; n = n + 1 end
    end
    local demo, dwhy = Designs.read(Designs.DEMO_PATH, "demo-designs.lua")
    local dn, shadowed = 0, 0
    for name, d in pairs(demo or {}) do
        if type(name) == "string" and type(d) == "table" then
            if list[name] then shadowed = shadowed + 1 else list[name] = d; dn = dn + 1 end
        end
    end
    local state = dwhy and ("demo designs: Presets\\demo-designs.lua can't be read (" .. dwhy:match("^[^\r\n]*") .. "); not used")
        or (not demo and "demo designs: no Presets\\demo-designs.lua, none used")
        or string.format("demo designs: %d from Presets\\demo-designs.lua%s", dn,
            shadowed > 0 and string.format(" (%d more have the same name as one of yours; yours are used)", shadowed) or "")
    if state ~= Designs.demoState then log(state) end
    Designs.demoState, Designs.demoCount = state, dn
    Designs.list, Designs.count = list, n
    local key = Designs.text(list)
    local changed = Designs.key ~= nil and key ~= Designs.key
    Designs.key = key
    return changed, n
end
Designs.load()
function Designs.num(v)
    v = tonumber(v)
    if v and v == v and v > -100000 and v < 100000 then return v end
    return nil
end
function Designs.vec(v, n, lo, hi)
    if type(v) ~= "table" then return nil end
    local out = {}
    for k = 1, n do
        local x = Designs.num(v[k])
        if not x then return nil end
        out[k] = math.min(hi, math.max(lo, x))
    end
    return out
end
function Designs.look_name(path)
    if type(path) ~= "string" then return nil end
    return path:match("%.([%w_]+)$") or path:match("([%w_]+)$")
end
-- A portal's design value -> its style. A plain path (or nothing) gives { path = the look's path } with nothing else set. A design gives
-- { name, path = DEFAULT_DESIGN (the fallback, hidden once the ring is on), ring = { geo, name, size, plane }, tint, scene, params, height,
-- mheHeight }; with no usable ring it falls back to { path = DEFAULT_DESIGN } (logged).
function Designs.resolve(v, where)
    if v == nil then return { path = DEFAULT_DESIGN } end
    if type(v) ~= "string" or v == "" then
        log(where .. ": design is not text; using the default look")
        return { path = DEFAULT_DESIGN }
    end
    if v:sub(1, 1) == "/" then return { path = v } end
    local d = Designs.list[v]
    if type(d) ~= "table" then
        log(where .. ": design '" .. v .. "' is not in designs.lua; using the default look")
        return { path = DEFAULT_DESIGN }
    end
    local s, bad = { name = v, path = DEFAULT_DESIGN }, {}
    s.height, s.mheHeight = Designs.num(d.height), Designs.num(d.mheHeight)
    if d.height ~= nil and not s.height then bad[#bad + 1] = "height" end
    if d.mheHeight ~= nil and not s.mheHeight then bad[#bad + 1] = "mheHeight" end
    local ring = type(d.ring) == "string" and d.ring or ""
    local shape, kind = ring:match("^(%a+)_(%a+)$")
    local T = Designs.TYPES[ring]
    if T then
        s.ring = { type = T, key = ring, name = T.mat, size = T.size, fill = 1.0 }
    elseif shape and Designs.GEO_SIZES[shape] and Designs.GEO_TYPES[kind] then
        s.ring = { geo = true, shape = shape, name = "MI_Geo" .. shape .. "_" .. kind, size = Designs.GEO_SIZES[shape], fill = 1.0 }
    elseif Designs.GAME_RING_FILL[ring] then
        local f = Designs.GAME_RING_FILL[ring]
        s.ring = { geo = false, name = ring, size = Designs.GAME_RING_SIZE[ring] or { 1.8 * f, 1.8 * f }, fill = f }
    end
    if not s.ring then
        log(where .. ": design '" .. v .. "' has " .. (ring == "" and "no ring" or ("a ring the hub doesn't know ('" .. ring .. "')"))
            .. "; a design is a ring, so the default look stays")
        return { path = DEFAULT_DESIGN }
    end
    local size = Designs.vec(d.size, 2, 0.05, 50)
    if size then s.ring.size = size elseif d.size ~= nil then bad[#bad + 1] = "size" end
    if T and T.sphere then s.ring.size = { s.ring.size[1], s.ring.size[1] } end      -- a sphere is round: its width
    s.tint = Designs.vec(d.tint, 3, 0, 1)
    if d.tint ~= nil and not s.tint then bad[#bad + 1] = "tint" end
    if T then          -- a portal type: its own colour rule (no grey levels), and no scene
        if not T.tint and s.tint then bad[#bad + 1] = "tint (" .. ring .. " takes no colour)"; s.tint = nil end
        s.tint = s.tint or T.untinted
        if d.scene ~= nil then bad[#bad + 1] = "scene (" .. ring .. " shows none)" end
    else
        s.tint = s.tint or Designs.GREY
        if type(d.scene) == "string" and d.scene:match("^[%w_]+$") then s.scene = d.scene elseif d.scene ~= nil then bad[#bad + 1] = "scene" end
    end
    if type(d.params) == "table" then
        s.params = {}
        for k, x in pairs(d.params) do
            if type(k) == "string" and k:match("^[%w_ %(%)]+$") and Designs.num(x) then s.params[k] = Designs.num(x) else bad[#bad + 1] = "params." .. tostring(k) end
        end
    end
    for _, k in ipairs({ "look", "scale", "hide" }) do          -- from the first designer (15 Nov): designs are rings only now
        if d[k] ~= nil then bad[#bad + 1] = k .. " (designs are rings only)" end
    end
    if #bad > 0 then log(where .. ": design '" .. v .. "': ignored: " .. table.concat(bad, ", ")) end
    return s
end
-- A game asset by its object path (StaticFindObject, else LoadAsset), or nil
function Designs.game_asset(path)
    local o = StaticFindObject(path)
    if not (o and o:IsValid()) then
        pcall(LoadAsset, path)
        o = StaticFindObject(path)
    end
    if o and o:IsValid() then return o end
    return nil
end
-- A material from our own pak (PortalHubLooks_P) by package and name, with GetAsset (CRD-043), and only when the pak's files are there
-- (a missing package is never asked for); nil if not. what names it in the one-line notes.
function Designs.pak_material(pkg, name, what)
    local f = io.open(Designs.PAK, "rb")
    if not f then
        Designs.note("pak", "design: PortalHubLooks_P (.pak / .ucas / .utoc) is not in Content\\Paks\\~mods, so the Geo rings and Rift's "
            .. "colourable crack can't be drawn; Geo portals keep their look, Rift shows the game's crack uncoloured (install the Portal Hub's content pak)")
        return nil
    end
    f:close()
    local m = StaticFindObject(pkg .. "." .. name)
    if not (m and m:IsValid()) then
        local helpers = StaticFindObject("/Script/AssetRegistry.Default__AssetRegistryHelpers")
        if helpers and helpers:IsValid() then
            pcall(function() m = helpers:GetAsset({ PackageName = UEHelpers.FindOrAddFName(pkg), AssetName = UEHelpers.FindOrAddFName(name) }) end)
        end
    end
    if m and m:IsValid() then return m end
    Designs.note("own " .. name, "design: " .. what .. " " .. name .. " could not be loaded from PortalHubLooks_P")
    return nil
end
-- The ring's material and whether it is our own: a game ring from the game's files; a Geo ring from our pak; a type with an own material
-- (Rift, CRD-050) from our pak when it can, else its game material (own = false: the hub sets no colour on it). Kept for the life of
-- this Lua state.
function Designs.material(r)
    local T = r.type
    local own = T and T.own
    local key = own or r.name
    local m = Designs.mats[key]
    if m and m:IsValid() then return m, own ~= nil or r.geo end
    if own then
        local fb = Designs.mats[r.name]
        if fb and fb:IsValid() then return fb, false end         -- tried before in this Lua state: the pak's material isn't there
    end
    if T and not Designs.said["first " .. r.key] then   -- a new draw path (CRD-048): named before its first load in this Lua state
        Designs.said["first " .. r.key] = true
        log("design: first draw of the " .. r.key .. " type next (" .. (own and (own .. " from PortalHubLooks_P, else " .. r.name) or r.name)
            .. (T.mesh and (" on " .. T.mesh:match("%.([%w_]+)$")) or " on the plane") .. "; if the game crashes now, it was this)")
    end
    if own then
        m = Designs.pak_material("/Game/Mods/PortalHubLooks/Materials/" .. own, own, r.key .. "'s material")
        if m then Designs.mats[own] = m return m, true end
        Designs.note("fallback " .. r.key, "design: " .. r.key .. " draws the game's " .. r.name .. " instead, which takes no colour")
    end
    if not r.geo then
        m = Designs.game_asset("/Game/Particles/Materials/" .. r.name .. "." .. r.name)
        if not m then Designs.note("ring " .. r.name, "design: the game ring " .. r.name .. " was not found; those portals keep their look") end
    else
        m = Designs.pak_material("/Game/Mods/PortalHubLooks/Geo/" .. r.name, r.name, "the Geo ring")
        if not m then Designs.note("ring " .. r.name, "design: the Geo ring " .. r.name .. " can't be drawn; those portals keep their look") end
    end
    Designs.mats[r.name] = m
    return m, (m ~= nil and r.geo) or false
end
-- The mesh ring on a pad, at loc (the look's place, in the pad's frame). true if it is on; on any failure nothing is left behind.
function Designs.ring(actor, s, loc, tag)
    local r = s.ring
    local mat, own = Designs.material(r)
    if not mat then return false end
    local cls = StaticFindObject("/Script/Engine.StaticMeshComponent")
    local lib = StaticFindObject("/Script/Engine.Default__KismetMaterialLibrary")
    local plane = Designs.game_asset((r.type and r.type.mesh) or "/Engine/BasicShapes/Plane.Plane")
    if not (cls and cls:IsValid() and lib and lib:IsValid() and plane) then
        Designs.note("ring parts", "design: the mesh component class, the material library or the engine plane was not found; rings are not drawn")
        return false
    end
    local okC, comp = pcall(function()
        return actor:AddComponentByClass(cls, false, { Rotation = { X = 0, Y = 0, Z = 0, W = 1 }, Translation = { X = 0, Y = 0, Z = 0 }, Scale3D = { X = 1, Y = 1, Z = 1 } }, false)
    end)
    if not (okC and comp and comp:IsValid()) then log("  " .. tag .. ": the ring could not be added (" .. tostring(comp):match("^[^\r\n]*") .. ")") return false end
    local function drop(why)
        pcall(function() comp:K2_DestroyComponent(comp) end)
        log("  " .. tag .. ": ring removed again: " .. why)
        return false
    end
    if not pcall(function() comp:SetCollisionEnabled(0) end) then return drop("its collision could not be switched off") end    -- before the shape
    if not pcall(function() comp:SetStaticMesh(plane) end) then return drop("the plane could not be set") end
    local okM, mid = pcall(function() return lib:CreateDynamicMaterialInstance(actor, mat, FName("None"), 0) end)
    if not (okM and mid and mid:IsValid()) then return drop("no material instance") end
    if not pcall(function() comp:SetMaterial(0, mid) end) then return drop("the material could not be set") end
    local w, h = r.size[1], r.size[2]
    local pw, ph = w / r.fill, h / r.fill                 -- a game ring fills only part of the plane: the plane is sized so the ring is w x h
    local sphere = r.type and r.type.sphere
    pcall(function() comp:K2_SetRelativeLocation({ X = loc.X, Y = loc.Y, Z = loc.Z }, false, {}, true) end)
    pcall(function() comp:K2_SetRelativeRotation(sphere and { Pitch = 0.0, Yaw = 0.0, Roll = 0.0 } or Designs.SQUARE_C, false, {}, true) end)
    if sphere then
        local k = w / r.type.native
        pcall(function() comp:SetRelativeScale3D({ X = k, Y = k, Z = k }) end)
    else
        pcall(function() comp:SetRelativeScale3D({ X = pw, Y = ph, Z = 1.0 }) end)
    end
    local what = { sphere and string.format("%.2f m across", w) or
        (string.format("%.2f x %.2f m", w, h) .. (r.fill ~= 1.0 and string.format(" (plane %.2f x %.2f m)", pw, ph) or "")) }
    if r.type then         -- a portal type: the colour straight into its own colour settings (as in the lab), or its own colours
        if r.type.own and not own then  -- Rift without the pak: the game's crack, which no colour reaches (CRD-048)
            what[#what + 1] = "the game's " .. r.name .. ", no colour (the pak's " .. r.type.own .. " isn't there)"
        elseif s.tint and r.type.tint then
            for _, p in ipairs(r.type.tint) do
                pcall(function() mid:SetVectorParameterValue(FName(p), { R = s.tint[1], G = s.tint[2], B = s.tint[3], A = 1.0 }) end)
            end
            what[#what + 1] = string.format("colour %.2f, %.2f, %.2f", s.tint[1], s.tint[2], s.tint[3])
        else
            what[#what + 1] = r.type.tint and "its own colours" or "no colour"
        end
    elseif s.tint then
        for _, p in ipairs(Designs.TINT_PARAMS) do
            local grey = 1.0
            pcall(function()
                local c = mid:K2_GetVectorParameterValue(FName(p))
                if type(c) ~= "nil" and type(c) ~= "string" and c.R then grey = 0.2126 * c.R + 0.7152 * c.G + 0.0722 * c.B end
            end)
            pcall(function() mid:SetVectorParameterValue(FName(p), { R = grey * s.tint[1], G = grey * s.tint[2], B = grey * s.tint[3], A = 1.0 }) end)
        end
        what[#what + 1] = s.tint == Designs.GREY and "grey" or string.format("tint %.2f, %.2f, %.2f", s.tint[1], s.tint[2], s.tint[3])
    end
    if s.scene then
        local cube = Designs.game_asset("/Game/Particles/RenderTargets/" .. s.scene .. "." .. s.scene)
        local okS = cube and pcall(function() mid:SetTextureParameterValue(FName("PortalTexture"), cube) end)
        what[#what + 1] = "scene " .. s.scene .. (okS and "" or " (not found)")
    end
    for k, x in pairs(r.type and r.type.params or {}) do      -- a type's own settings (CRD-048), before the design's
        if not (s.params and s.params[k]) then pcall(function() mid:SetScalarParameterValue(FName(k), x) end) end
    end
    for k, x in pairs(s.params or {}) do
        pcall(function() mid:SetScalarParameterValue(FName(k), x) end)
        what[#what + 1] = k .. " " .. tostring(x)
    end
    log("  " .. tag .. ": " .. (r.type and (r.key .. " (" .. ((own and r.type.own) or r.name) .. ")") or ("ring " .. r.name)) .. ", " .. table.concat(what, ", "))
    return true, comp
end
-- Style a pad with a style from Designs.resolve (nil = the default look). A plain look: the look at its sheet height. A design: the default
-- look first (the fallback), then the ring at the design's height, then the look hidden once the ring is on. mhe = true on a Manual Hub
-- Exit (the design's mheHeight, if set). Every step is guarded: a pad that can't take one keeps the rest.
function Designs.apply(actor, s, mhe)
    s = s or { path = DEFAULT_DESIGN }
    local T = s.ring and s.ring.type
    apply_design(actor, (T and T.look) or s.path or DEFAULT_DESIGN)     -- Rift: its own look is the fallback and keeps its other parts
    local pl = nil
    pcall(function() pl = actor.ParticleLoop end)
    if not pl then return end
    local tag = s.name and ("design '" .. s.name .. "'") or (Designs.look_name(s.path) or "look")
    local base = nil
    pcall(function() local l = pl.RelativeLocation; base = { X = l.X, Y = l.Y, Z = l.Z } end)
    local h = (mhe and s.mheHeight) or s.height
    if not h and T and T.heightOf then h = Designs.HEIGHTS[T.heightOf] end    -- Tiny / Rift: the game look's own height (LuciDin's sheet)
    if not h and s.ring then h = s.ring.size[2] * 50 + Designs.RING_LIFT end
    if not h then h = Designs.HEIGHTS[Designs.look_name(s.path)] end
    if h and base then
        if pcall(function() pl:K2_SetRelativeLocation({ X = base.X, Y = base.Y, Z = h }, false, {}, true) end) then base.Z = h end
    end
    if not s.ring then
        if mhe and Designs.TURN_LOOKS[Designs.look_name(s.path)] then Designs.face_add(actor, pl, "look") end
        return
    end
    log(string.format("  %s: height %s", tag, base and string.format("%.0f cm", base.Z) or "not readable"))
    if not base then log("  " .. tag .. ": the look's place on the pad can't be read; no ring") return end
    local on, comp = Designs.ring(actor, s, base, tag)
    if not on then return end
    if T and T.look then        -- Rift: its rift part off now the crack is on; distortion, smoke and sparks stay
        for _, part in ipairs(T.off) do
            local ok = pcall(function() pl:SetEmitterEnable(FName(part), false) end)
            if not ok then log("  " .. tag .. ": Rift's " .. part .. " part could not be switched off") end
        end
    else
        local ok = pcall(function() pl:SetVisibility(false, false) end)
        if not ok then log("  " .. tag .. ": the pad's own look could not be hidden") end
    end
    local r = s.ring
    if mhe and not (T and T.sphere) and not (r.geo and Designs.FIXED_GEO[r.shape]) and not Designs.FIXED_RINGS[r.name] then
        Designs.face_add(actor, comp, "ring")
    end
end
-- Facing (LuciDin's rule, 16 Nov): an MHE that turns is noted at spawn (its pad's place and turn, the part to turn: our flat ring, or the
-- look itself for Garden / Torii). After the MHEs spawn, face_start runs one shared check on the game thread (state.later) while any such
-- MHE exists: every FACE_IDLE_MS it reads the player's place; with one within FACE_NEAR it steps every FACE_MS instead, turning each near
-- one sideways towards the player, and drops back when the player walks away. No MHE that turns = no check at all. A host or solo player
-- only (a client spawns no MHEs). Generation-checked: a respawn (a dev build's NUMPAD 1, a reload) starts a new check and the old one ends; removed pads
-- (a dev build's NUMPAD 2) drop out and an empty list ends it. Calls: K2_GetActorLocation / Rotation, K2_SetRelativeRotation.
function Designs.face_add(actor, part, kind)
    local okL, l = pcall(function() return actor:K2_GetActorLocation() end)
    local okR, r = pcall(function() return actor:K2_GetActorRotation() end)
    local okB, b = true, Designs.SQUARE_C
    if kind == "look" then okB, b = pcall(function() local x = part.RelativeRotation; return { Pitch = x.Pitch, Yaw = x.Yaw, Roll = x.Roll } end) end
    if not (okL and okR and okB and l and r and b) then log("  facing: this MHE's place or turn can't be read; it keeps its spawn facing") return end
    table.insert(Designs.face.list, { actor = actor, part = part, at = { X = l.X, Y = l.Y }, yaw = r.Yaw, base = b, last = nil })
end
function Designs.face_reset()
    Designs.face.list = {}
    Designs.face.gen = Designs.face.gen + 1      -- a check still queued sees the new generation and ends
    Designs.face.near = false
end
function Designs.face_start(pawn_of)
    local F = Designs.face
    if #F.list == 0 then return end
    F.pawn, F.near = pawn_of, false
    F.gen = F.gen + 1
    local gen = F.gen
    log(string.format("facing: %d MHE(s) turn to face the player (checked every %d ms; every %d ms within %d m)", #F.list,
        Designs.FACE_IDLE_MS, Designs.FACE_MS, Designs.FACE_NEAR / 100))
    state.later(Designs.FACE_IDLE_MS, function() Designs.face_step(gen) end)
end
function Designs.face_step(gen)
    local F = Designs.face
    if gen ~= F.gen then return end
    local live = {}
    for _, f in ipairs(F.list) do if f.actor:IsValid() and f.part:IsValid() then live[#live + 1] = f end end     -- removed pads drop out
    F.list = live
    if #live == 0 then log("facing: no MHE that turns is left; the check ends") return end
    local pawn = F.pawn and F.pawn()
    local okP, p = false, nil
    if pawn then okP, p = pcall(function() return pawn:K2_GetActorLocation() end) end
    local n2, near = Designs.FACE_NEAR * Designs.FACE_NEAR, 0
    if okP and p then
        for _, f in ipairs(live) do
            local dx, dy = p.X - f.at.X, p.Y - f.at.Y
            if dx * dx + dy * dy < n2 then
                near = near + 1
                local a = ((math.deg(math.atan(dy, dx)) - f.yaw + 180) % 360) - 180     -- the player's direction in the pad's frame (0 = out of its front)
                if not f.last or math.abs(a - f.last) > 0.5 then
                    f.last = a
                    pcall(function() f.part:K2_SetRelativeRotation({ Pitch = f.base.Pitch, Yaw = f.base.Yaw + a, Roll = f.base.Roll }, false, {}, true) end)
                end
            end
        end
    end
    if (near > 0) ~= F.near then
        F.near = near > 0
        if F.near and not Designs.said.facing then Designs.said.facing = true; log("facing: you are near an MHE that turns; it turns to face you") end
    end
    state.later(F.near and Designs.FACE_MS or Designs.FACE_IDLE_MS, function() Designs.face_step(gen) end)
end
-- The player's height for the editor's scale preview (read-only, once per load): the capsule's half height x 2 (lab F2 reads it the same way).
function Designs.player_height(pawn)
    if Designs.heightSaid or not pawn then return end
    local ok, half = pcall(function() return pawn.CapsuleComponent:GetScaledCapsuleHalfHeight() end)
    if ok and tonumber(half) then
        Designs.heightSaid = true
        log(string.format("player capsule: half height %.1f cm, so the player stands %.1f cm tall (the config editor's scale preview uses this)", half, half * 2))
    end
end
-- Custom worlds ---------------------------------------------------------------------------------------------------------
-- config.worlds[<arrival pad id>] = { loaderAsset, loaderClass, level, origin = { x, y, z }, arrive = { x, y, z, yaw } (optional) }
-- The world's own settings (title, type, arrival spot, ...) are best set on its loader Blueprint; see apply_world_settings.
-- A custom world is loaded by spawning a "loader" actor Blueprint that ships in the world's own pak; the actor streams the level in
-- itself, so no text argument ever has to be passed from Lua. Once the level is visible the hub spawns the arrival pad at
-- origin + arrive and switches on the hub portals that lead to it. Until then those portals stay off.
local WORLD_POLL_MS = 250
local WORLD_MAX_TRIES = 720      -- about 3 minutes

local function resolve_worlds()
    worldDefs, DLC.worlds = {}, {}
    for id, w in pairs(Config.worlds or {}) do
        local ok = type(id) == "string" and id ~= "" and type(w) == "table"
        ok = ok and type(w.loaderAsset) == "string" and type(w.loaderClass) == "string" and type(w.level) == "string"
        ok = ok and type(w.origin) == "table" and #w.origin >= 3
        ok = ok and (w.arrive == nil or (type(w.arrive) == "table" and #w.arrive >= 3))     -- optional: ArriveSpot on the loader Blueprint
        local dlc = nil                                  -- CRD-033: a world that names or stands in a DLC area is refused, and so are its portals
        if ok then
            local o = { tonumber(w.origin[1]) or 0, tonumber(w.origin[2]) or 0, tonumber(w.origin[3]) or 0 }
            local a = w.arrive and { o[1] + (tonumber(w.arrive[1]) or 0), o[2] + (tonumber(w.arrive[2]) or 0), o[3] + (tonumber(w.arrive[3]) or 0) }
            if DLC.name(id) then dlc = "is named after a DLC area"
            elseif DLC.names_map(w.loaderAsset) or DLC.names_map(w.loaderClass) or DLC.names_map(w.level) then dlc = "names a DLC area in its loader or level"
            elseif DLC.area_at(o) then dlc = "has its origin inside a DLC area (" .. DLC.area_at(o) .. ")"
            elseif a and DLC.area_at(a) then dlc = "arrives inside a DLC area (" .. DLC.area_at(a) .. ")" end
        end
        if dlc then
            DLC.worlds[id] = true
            log("worlds: '" .. tostring(id) .. "' " .. dlc .. "; refused (the hub never leads into a DLC area)")
        elseif ok then
            -- optional: lighting = { sun = n, sunColor = { r, g, b }, sunPitch = deg, sky = n, fog = n }  (only the keys you give are changed)
            local lighting = nil
            if type(w.lighting) == "table" then
                lighting = {}
                for _, k in ipairs({ "sun", "sunPitch", "sky", "fog" }) do
                    local v = tonumber(w.lighting[k])
                    if v then lighting[k] = v end
                end
                if type(w.lighting.sunColor) == "table" and #w.lighting.sunColor >= 3 then
                    lighting.sunColor = { tonumber(w.lighting.sunColor[1]) or 1, tonumber(w.lighting.sunColor[2]) or 1, tonumber(w.lighting.sunColor[3]) or 1 }
                end
                if next(lighting) == nil then lighting = nil end
            end
            -- optional: lightingFrom = "HGarden" or { day = "...", night = "..." }: rows of the game's lighting table (DT_LevelFX) the game
            -- lights the world with while the player is inside (day/night, fog, colour grading). Checked when the world is entered.
            local lightDay, lightNight, nightOwn = nil, nil, false
            if type(w.lightingFrom) == "string" and w.lightingFrom ~= "" then
                lightDay, lightNight = w.lightingFrom, w.lightingFrom
            elseif type(w.lightingFrom) == "table" then
                lightDay = type(w.lightingFrom.day) == "string" and w.lightingFrom.day or nil
                nightOwn = type(w.lightingFrom.night) == "string"
                lightNight = nightOwn and w.lightingFrom.night or lightDay
            end
            worldDefs[id] = {
                id = id, loaderAsset = w.loaderAsset, loaderClass = w.loaderClass, level = w.level,
                origin = { tonumber(w.origin[1]) or 0, tonumber(w.origin[2]) or 0, tonumber(w.origin[3]) or 0 },
                arrive = w.arrive and { tonumber(w.arrive[1]) or 0, tonumber(w.arrive[2]) or 0, tonumber(w.arrive[3]) or 0, tonumber(w.arrive[4]) or 0 }
                    or { 0, 0, 0, 0 },                       -- default: the arrival pad at origin, facing +X
                lighting = lighting,
                radius = tonumber(w.radius) or 100000,       -- how far (sideways) from origin counts as "inside this world"
                killZ = tonumber(w.killZ),                   -- optional: below origin z + killZ the player is returned to the arrival pad
                vignette = (w.vignette ~= false),            -- default on: the world counts as a vignette (no weather); vignette = false opts out
                title = type(w.title) == "string" and w.title ~= "" and w.title or nil,   -- shown by the game on arrival; default: the portal's name
                leyakSafe = w.leyakSafe,                     -- true / false / nil: Leyak safety zone; default on (see world_leyak_safe)
                type = type(w.type) == "string" and w.type or nil,  -- "home" (default) or "vignette" (see world_type)
                exit = (type(w.exit) == "table" and #w.exit >= 3) and { tonumber(w.exit[1]) or 0, tonumber(w.exit[2]) or 0,
                    tonumber(w.exit[3]) or 0, tonumber(w.exit[4]) or 0 } or nil,  -- a vignette's proper exit, relative to origin: x, y, z, yaw
                lightingDay = lightDay, lightingNight = lightNight, cfgNightOwn = nightOwn,
            }
            -- Every setting above except origin can also come from the world's loader Blueprint, which wins (apply_world_settings).
            if is_hub_id(id) then log("worlds: '" .. id .. "' starts with a reserved prefix and may be removed with the hub portals; rename it") end
        else
            log("worlds: entry '" .. tostring(id) .. "' is incomplete (needs loaderAsset, loaderClass, level, origin = {x,y,z}; arrive, if given, = {x,y,z,yaw}), ignored")
        end
    end
end

local function loader_class(def)
    -- 1) UE4SS's documented LoadAsset (loads the Blueprint package), then find its generated class (<asset>.<ClassName>_C).
    pcall(LoadAsset, def.loaderAsset)
    local cls = StaticFindObject(def.loaderAsset .. "." .. def.loaderClass)
    if cls and cls:IsValid() then return cls end
    -- 2) Fallback: Unreal's AssetRegistryHelpers:GetAsset, which takes names (FName) only.
    local helpers = StaticFindObject("/Script/AssetRegistry.Default__AssetRegistryHelpers")
    if helpers and helpers:IsValid() then
        pcall(function()
            cls = helpers:GetAsset({
                PackageName = UEHelpers.FindOrAddFName(def.loaderAsset),
                AssetName = UEHelpers.FindOrAddFName(def.loaderClass),
            })
        end)
        if cls and cls:IsValid() then return cls end
    end
    return nil, "the world's pak is not installed (no " .. def.loaderClass .. " in " .. def.loaderAsset .. ")"
end
local function loader_present(def)
    for _, a in ipairs(FindAllOf(def.loaderClass) or {}) do
        if a:IsValid() then return true end
    end
    return false
end

local function find_streaming(world, level)
    local found
    pcall(function()
        world.StreamingLevels:ForEach(function(_, elem)
            local ls = elem:get()
            if ls and ls:IsValid() then
                local ok, name = pcall(function() return ls.PackageNameToLoad:ToString() end)
                local ok2, asset = pcall(function() return ls:GetWorldAssetPackageFName():ToString() end)
                if (ok and name == level) or (ok2 and type(asset) == "string" and asset:sub(1, #level) == level) then found = ls end
            end
        end)
    end)
    return found
end

-- Diagnostic: what does the world's streaming list actually hold, and where is the loader? Read-only; every object is checked first.
local function diag_streaming(world, def)
    local n, matches = 0, {}
    local ok = pcall(function()
        world.StreamingLevels:ForEach(function(_, elem)
            n = n + 1
            local ls = elem:get()
            if ls and ls:IsValid() then
                local a, b = "?", "?"
                pcall(function() a = ls.PackageNameToLoad:ToString() end)
                pcall(function() b = ls:GetWorldAssetPackageFName():ToString() end)
                local hay = (a .. " " .. b):lower()
                if hay:find("cordona") or hay:find("levelinstance") or hay:find("/mods/") then matches[#matches + 1] = a .. " | " .. b end
            end
        end)
    end)
    log(string.format("worlds: diag: StreamingLevels readable=%s, entries=%d, entries that look like ours=%d", tostring(ok), n, #matches))
    for i = 1, math.min(#matches, 5) do log("worlds: diag:   " .. matches[i]) end
    local dyn = FindAllOf("LevelStreamingDynamic") or {}
    log("worlds: diag: LevelStreamingDynamic objects in the world: " .. #dyn)
    for _, a in ipairs(FindAllOf(def.loaderClass) or {}) do
        if a:IsValid() then
            local ok2, loc = pcall(function() local l = a:K2_GetActorLocation(); return string.format("%.0f, %.0f, %.0f", l.X, l.Y, l.Z) end)
            log("worlds: diag: loader actor " .. a:GetFName():ToString() .. " at " .. (ok2 and loc or "?"))
        end
    end
end
-- Where a world's arrival pad sends players back to until someone walks in through a hub portal (route_return then points it at the
-- portal they used): the first hub portal leading to this world. Without this, a save loaded inside the world has an exit that goes nowhere.
local function default_return(def)
    for _, e in ipairs(state.entries) do
        if e.dest == def.id then return e.id end
    end
    return nil
end

local function spawn_arrival_pad(world, def)
    -- CRD-033: the spot may come from the loader Blueprint (apply_world_settings), so it is checked here too, as is a pad that already has
    -- this ID (a player-built portal, for example). A world caught here keeps its hub portals off (set_portals_active).
    local spot = { X = def.origin[1] + def.arrive[1], Y = def.origin[2] + def.arrive[2], Z = def.origin[3] + def.arrive[3] }
    local area = DLC.area_at(spot)
    local pads = all_pads()
    if not area then
        for _, t in ipairs(pads) do
            if pad_id(t) == def.id then
                local ok, l = pcall(function() return t:K2_GetActorLocation() end)
                area = ok and DLC.area_at(l) or nil
            end
        end
    end
    if area then
        if def.dlcArea ~= area then log("worlds: " .. def.id .. " arrives inside a DLC area (" .. area .. "); no arrival pad, its hub portals stay off") end
        def.dlcArea = area
        return nil
    end
    for _, t in ipairs(pads) do
        if pad_id(t) == def.id then                     -- already there: make sure its exit leads somewhere
            local back = default_return(def)
            local cur = nil
            pcall(function() cur = t.DestinationTeleporterID:ToString() end)
            if back and (cur == nil or cur == "None" or cur == "") then
                pcall(function() t.DestinationTeleporterID = FName(back) end)
                log("worlds: arrival pad " .. def.id .. " had no exit; it now returns to " .. back)
            end
            return t
        end
    end
    local class = StaticFindObject(TELEPORTER_CLASS)
    if not (class and class:IsValid()) then log("worlds: teleporter class not found") return nil end
    local loc = { X = def.origin[1] + def.arrive[1], Y = def.origin[2] + def.arrive[2], Z = def.origin[3] + def.arrive[3] }
    local pad = world:SpawnActor(class, loc, { Pitch = 0.0, Yaw = def.arrive[4], Roll = 0.0 })
    if not (pad and pad:IsValid()) then log("worlds: could not spawn the arrival pad for " .. def.id) return nil end
    pad.MyTeleporterID = FName(def.id)
    pad.DestinationTeleporterID = FName(default_return(def) or "None")
    pad.IsTeleporterActive = true
    pcall(function() pad:OnRep_IsTeleporterActive() end)
    apply_design(pad, DEFAULT_DESIGN)
    log(string.format("worlds: arrival pad %s at %.0f, %.0f, %.0f facing %.0f, returns to %s", def.id, loc.X, loc.Y, loc.Z, def.arrive[4], default_return(def) or "nowhere yet"))
    return pad
end

-- The game's own vignette worlds hold a Vignette_Zone: a buff zone (BuffZone_ParentBP) that also checks a story flag named
-- PortalSicknessWorldFlag. It is not what makes an area a vignette (that is the level table, see "vignette status" below), but it is part
-- of what a vignette has, so one is spawned over a vignette world's area, sized to its radius, once the world is ready. It is the game's
-- own class, looked up by path; nothing is copied.
-- Do NOT spawn Trigger_WeatherBlocker: it is a story trigger that ends the CURRENT WEATHER FOR EVERYONE (it asks the DayNightManager)
-- when a player walks into it. Weather inside a custom world is handled per player through the level table instead.
local VIGNETTE_ZONE = "/Game/Blueprints/Environment/Volumes/Vignette_Zone.Vignette_Zone_C"
-- Most of the game's worlds also hold a LeyakSafetyZone (another buff zone; it gives Buff_LeyakSafetyZone, which keeps the Leyak away).
-- A world gets one too unless its map maker switches it off (LeyakSafeZone on the loader Blueprint) or config.lua does (leyakSafe = false).
local LEYAK_ZONE = "/Game/Blueprints/Environment/Volumes/LeyakSafetyZone.LeyakSafetyZone_C"

local function zone_present(shortClass, def)
    for _, a in ipairs(FindAllOf(shortClass) or {}) do
        if a:IsValid() then
            local ok, dx, dy = pcall(function() local l = a:K2_GetActorLocation(); return l.X - def.origin[1], l.Y - def.origin[2] end)
            if ok and dx * dx + dy * dy < 1000 * 1000 then return true end
        end
    end
    return false
end

local function spawn_zone(world, def, path, shortClass, label)
    if zone_present(shortClass, def) then return true end
    -- The class is only in memory once something loaded it (for example after visiting one of the game's vignettes), so load it here,
    -- trying the forms UE4SS's LoadAsset may expect: the package, the Blueprint asset, the generated class.
    local pkg = path:gsub("%.[^%.]*$", "")
    local asset = pkg .. "." .. pkg:match("[^/]+$")
    local cls = StaticFindObject(path)
    local how = "already loaded"
    for _, try in ipairs({ pkg, asset, path }) do
        if cls and cls:IsValid() then break end
        pcall(LoadAsset, try)
        cls = StaticFindObject(path)
        how = "loaded via " .. try
    end
    if not (cls and cls:IsValid()) then
        local helpers = StaticFindObject("/Script/AssetRegistry.Default__AssetRegistryHelpers")
        if helpers and helpers:IsValid() then
            pcall(function() helpers:GetAsset({ PackageName = FName(pkg), AssetName = FName(pkg:match("[^/]+$")) }) end)
            cls = StaticFindObject(path)
            how = "loaded via the asset registry"
        end
    end
    if not (cls and cls:IsValid()) then log("worlds: the game's " .. label .. " class could not be loaded; " .. def.id .. " has no " .. label .. " yet (tried again on entry)") return false end
    log("worlds: " .. label .. " class " .. how)
    local actor
    local ok, e = pcall(function()
        actor = world:SpawnActor(cls, { X = def.origin[1], Y = def.origin[2], Z = def.origin[3] }, { Pitch = 0.0, Yaw = 0.0, Roll = 0.0 })
    end)
    if not (ok and actor and actor:IsValid()) then log("worlds: could not spawn a " .. label .. " for " .. def.id .. ": " .. tostring(e)) return end
    -- size its box to cover the world's area: try the box component names the two classes might use
    local sized = false
    for _, prop in ipairs({ "BuffVolume", "TriggerVolume", "CollisionComponent", "BoxComponent", "Box", "TriggerBox" }) do
        local okC, comp = pcall(function() return actor[prop] end)
        if okC and comp and comp:IsValid() then
            local r = def.radius
            if pcall(function() comp:SetBoxExtent({ X = r, Y = r, Z = r }, false) end) then sized = true; break end
        end
    end
    log(string.format("worlds: %s spawned over %s (radius %.0f, box resized: %s)", label, def.id, def.radius, tostring(sized)))
    return true
end

-- World settings made by the map maker live on the world's own loader Blueprint, as plain variables (text, name, boolean, float,
-- vector) on its class defaults, so a world describes itself and needs no hub configuration beyond its slot and its place in hub space.
-- Read-only; never soft or asset references (see the crash rule in docs/handoff.md). Each reader returns nil when the variable is
-- missing (or, for text, empty). The full list is in docs/world-settings.md.
local function loader_cdo(def)
    local cdo = StaticFindObject(def.loaderAsset .. ".Default__" .. def.loaderClass)     -- the class defaults object
    if not (cdo and cdo:IsValid()) then
        local cls = StaticFindObject(def.loaderAsset .. "." .. def.loaderClass)
        if cls and cls:IsValid() then pcall(function() cdo = cls:GetCDO() end) end
    end
    if cdo and cdo:IsValid() then return cdo end
    return nil
end

-- a Text, Name or String variable
local function loader_setting(def, var)
    local cdo = loader_cdo(def)
    if not cdo then return nil end
    local ok, v = pcall(function() return cdo[var]:ToString() end)
    if ok and type(v) == "string" and v ~= "" and v ~= "None" then return v end
    return nil
end

-- a Boolean variable
local function loader_flag(def, var)
    local cdo = loader_cdo(def)
    if not cdo then return nil end
    local ok, v = pcall(function() return cdo[var] end)
    if ok and type(v) == "boolean" then return v end
    return nil
end

-- a Float (or Integer) variable
local function loader_number(def, var)
    local cdo = loader_cdo(def)
    if not cdo then return nil end
    local ok, v = pcall(function() return cdo[var] end)
    if ok and type(v) == "number" and v == v then return v end      -- v == v: not NaN
    return nil
end

-- a Vector variable, as { x, y, z }
local function loader_vector(def, var)
    local cdo = loader_cdo(def)
    if not cdo then return nil end
    local ok, x, y, z = pcall(function() local v = cdo[var]; return v.X, v.Y, v.Z end)
    if ok and type(x) == "number" and type(y) == "number" and type(z) == "number" then return { x, y, z } end
    return nil
end

-- Lay the loader Blueprint's values over the ones resolve_worlds took from config.lua (or the defaults): the Blueprint wins. Done once the
-- loader's class is in memory (it is loaded with the world); until then config.lua and the defaults apply. Returns true once done.
local function apply_world_settings(def)
    if def.settled then return true end
    if not loader_cdo(def) then return false end
    def.settled = true
    local got = {}
    local function take(var, key, v)
        if v == nil then return end
        def[key] = v
        got[#got + 1] = var .. "=" .. (type(v) == "table" and ("{" .. table.concat(v, ", ") .. "}") or (type(v) == "string" and ("'" .. v .. "'") or tostring(v)))
    end
    take("WorldTitle", "title", loader_setting(def, "WorldTitle"))
    take("WorldType", "type", loader_setting(def, "WorldType"))
    take("LeyakSafeZone", "leyakSafe", loader_flag(def, "LeyakSafeZone"))
    take("NoWeather", "vignette", loader_flag(def, "NoWeather"))
    local day, night = loader_setting(def, "LightingDay"), loader_setting(def, "LightingNight")
    take("LightingDay", "lightingDay", day)
    take("LightingNight", "lightingNight", night)
    if day and not night and not def.cfgNightOwn then def.lightingNight = day end     -- a day row alone lights the night too
    local killZ = loader_number(def, "KillZ")
    if killZ == 0 then def.killZ = nil; got[#got + 1] = "KillZ=0 (off)" else take("KillZ", "killZ", killZ) end
    local radius = loader_number(def, "Radius")
    if radius and radius > 0 then take("Radius", "radius", radius) end
    local spot, yaw = loader_vector(def, "ArriveSpot"), loader_number(def, "ArriveYaw")
    if spot or yaw then
        local a = def.arrive
        take("ArriveSpot/ArriveYaw", "arrive", { spot and spot[1] or a[1], spot and spot[2] or a[2], spot and spot[3] or a[3], yaw or a[4] })
    end
    spot, yaw = loader_vector(def, "ExitSpot"), loader_number(def, "ExitYaw")
    if spot then take("ExitSpot/ExitYaw", "exit", { spot[1], spot[2], spot[3], yaw or (def.exit and def.exit[4]) or 0 }) end
    log("worlds: " .. def.id .. " settings from its loader Blueprint: " .. (#got > 0 and table.concat(got, ", ") or "none (config.lua and defaults)"))
    return true
end

local function world_leyak_safe(def)
    apply_world_settings(def)
    if def.leyakSafe == false then return false end
    return true
end

-- ---------------------------------------------------------------- world type: home (default) or vignette
-- The game's home worlds (H_Garden, H_Japan, H_Cabin) and vignettes both hold a Vignette_Zone that gives Buff_InVignette. In a vignette the
-- zone also names a story flag (PortalSicknessWorldFlag; the Train's is TrainCompletedOnce): until that flag is set the player has
-- Debuff_PortalSickness (equipment locked). The vignette's proper exit is a teleporter whose WorldFlagToTriggerOnUse sets the flag, after
-- which the sickness never comes back for that world. Story flags are saved with the world save as plain names.
-- For a vignette world the hub adds a flag "PortalHub_<world id>_Completed" to the game's flag table, points the world's zone at it, and
-- spawns the proper exit pad (exit = { x, y, z, yaw } relative to origin), which sets the flag and leads back to the world's hub portal.
local WORLD_FLAGS_TABLE = "/Game/Blueprints/DataTables/DT_WorldFlags.DT_WorldFlags"

local function world_type(def)
    apply_world_settings(def)
    local v = (def.type or "home"):lower()
    if v ~= "vignette" then v = "home" end
    return v
end

local function completion_flag(def) return "PortalHub_" .. def.id .. "_Completed" end
local function exit_pad_id(def) return def.id .. "_exit" end

-- a story-flag handle (the native WorldFlagRowHandle since v1.5.0: only the row name is ours to set)
local function flag_handle(name) return { RowName = FName(name) } end

-- Load a data table the game has not loaded yet; the table, or nil. UE4SS's LoadAsset loads it from the object path (".../DT_X.DT_X"); the
-- package path alone loaded nothing in game (CRD-022), so it is only tried second. Game thread only (all callers run there).
local function load_table(path)
    local dt = StaticFindObject(path)
    for _, try in ipairs({ path, (path:gsub("%.[^%.]*$", "")) }) do
        if dt and dt:IsValid() then return dt end
        pcall(LoadAsset, try)
        dt = StaticFindObject(path)
    end
    if dt and dt:IsValid() then return dt end
    return nil
end

local function ensure_flag_row(def)
    local dt = StaticFindObject(WORLD_FLAGS_TABLE)
    if not (dt and dt:IsValid()) then
        dt = load_table(WORLD_FLAGS_TABLE)
        if dt then log("vignette: the game's story-flag table was not loaded yet; loaded it") end
    end
    if not (dt and dt:IsValid()) then log("vignette: the game's story-flag table is not loaded; " .. def.id .. " gets no completion flag yet") return false end
    local name = completion_flag(def)
    local okF, row = pcall(function() return dt:FindRow(name) end)
    if okF and row ~= nil then return true end
    local ok, err = pcall(function() dt:AddRow(name, { ReleaseGroup = 0, DebugText = "Portal Hub: " .. def.id .. " completed" }) end)
    local okB, back = pcall(function() return dt:FindRow(name) end)
    if not (ok and okB and back ~= nil) then log("vignette: could not add the story flag " .. name .. ": " .. tostring(err):match("^[^\r\n]*")) return false end
    log("vignette: story flag " .. name .. " added")
    return true
end

local function spawn_exit_pad(world, def)
    for _, t in ipairs(all_pads()) do
        if pad_id(t) == exit_pad_id(def) then return t end
    end
    if not def.exit then log("vignette: " .. def.id .. " is a vignette but has no exit; set exit = { x, y, z, yaw } (relative to its origin)") return nil end
    local class = StaticFindObject(TELEPORTER_CLASS)
    if not (class and class:IsValid()) then return nil end
    local loc = { X = def.origin[1] + def.exit[1], Y = def.origin[2] + def.exit[2], Z = def.origin[3] + def.exit[3] }
    local area = DLC.area_at(loc)          -- CRD-033: its ID could be named as a destination, so no exit pad inside a DLC area either
    if area then log("vignette: the exit of " .. def.id .. " is inside a DLC area (" .. area .. "); the hub places no pad there, not spawned") return nil end
    local pad = world:SpawnActor(class, loc, { Pitch = 0.0, Yaw = def.exit[4], Roll = 0.0 })
    if not (pad and pad:IsValid()) then log("vignette: could not spawn the exit pad for " .. def.id) return nil end
    pad.MyTeleporterID = FName(exit_pad_id(def))
    pad.DestinationTeleporterID = FName(default_return(def) or "None")
    pcall(function() pad.WorldFlagToTriggerOnUse = flag_handle(completion_flag(def)) end)
    pad.IsTeleporterActive = true
    pcall(function() pad:OnRep_IsTeleporterActive() end)
    apply_design(pad, DEFAULT_DESIGN)
    local okR, set = pcall(function() return pad.WorldFlagToTriggerOnUse.RowName:ToString() end)
    log(string.format("vignette: exit pad %s at %.0f, %.0f, %.0f, returns to %s, sets flag %s", exit_pad_id(def), loc.X, loc.Y, loc.Z,
        default_return(def) or "nowhere yet", okR and set or "?"))
    return pad
end

-- point the world's vignette zone at the completion flag, so the game applies portal sickness until the proper exit is used
local function apply_vignette_type(world, def)
    if world_type(def) ~= "vignette" then return end
    if not ensure_flag_row(def) then return end
    local name = completion_flag(def)
    for _, z in ipairs(FindAllOf("Vignette_Zone_C") or {}) do
        if z:IsValid() then
            local ok, dx, dy = pcall(function() local l = z:K2_GetActorLocation(); return l.X - def.origin[1], l.Y - def.origin[2] end)
            if ok and dx * dx + dy * dy < 1000 * 1000 then
                local okC, cur = pcall(function() return z.PortalSicknessWorldFlag.RowName:ToString() end)
                if not (okC and cur == name) then
                    pcall(function() z.PortalSicknessWorldFlag = flag_handle(name) end)
                    local okB, back = pcall(function() return z.PortalSicknessWorldFlag.RowName:ToString() end)
                    log("vignette: " .. def.id .. "'s zone now waits for " .. tostring(okB and back or "?") .. " (portal sickness until the proper exit)")
                end
            end
        end
    end
    spawn_exit_pad(world, def)
end

local function spawn_zones(world, def)
    if def.vignette then spawn_zone(world, def, VIGNETTE_ZONE, "Vignette_Zone_C", "vignette zone") end
    if world_leyak_safe(def) then spawn_zone(world, def, LEYAK_ZONE, "LeyakSafetyZone_C", "Leyak safety zone") end
    if def.vignette then apply_vignette_type(world, def) end
end

local function set_portals_active(id, on)
    if on and worldDefs[id] and worldDefs[id].dlcArea then on = false end      -- CRD-033: it arrives inside a DLC area (spawn_arrival_pad)
    for _, e in ipairs(state.entries) do
        if e.world and e.world.id == id and e.actor and e.actor:IsValid() then
            pcall(function() e.actor.IsTeleporterActive = on; e.actor:OnRep_IsTeleporterActive() end)
        end
    end
end

local STALE_S = 10      -- a world check loop or the tracker that has not run for this long (os.clock seconds) was dropped; spawn_all (a dev build's NUMPAD 1) restarts it

-- What the presence tracker (further down) knows about where the player is. inside, claim, lit, saved, lightAt and held all describe the
-- map that was loaded when they were set; forget_old_map clears them.
local presence = { running = false, lit = nil, saved = nil, lastNote = 0, cleaned = false, held = nil,
                   inside = nil, claim = nil, lightAt = nil, reclaimAt = 0, claimRetryAt = nil, claimTries = 0 }

-- This Lua state outlives map loads: after quitting to the menu and loading a save, worldState still says "ready" and presence still says
-- "inside", though the levels and the controller they meant are gone. A world's loader is a Level Instance actor, which lives exactly as long
-- as its level, so a world with a state but no loader belongs to the old map. Everything is cleared at once (the first one found means the
-- map changed), so the tracker claims the world again exactly once and the normal load and hold run. Returns true if it found old state.
local function forget_old_map()
    local stale = 0
    for id, st in pairs(worldState) do
        if st.status ~= "failed" and not loader_present(worldDefs[id]) then
            worldState[id] = nil
            stale = stale + 1
        end
    end
    if stale == 0 then return false end
    presence.inside, presence.claim, presence.lit, presence.saved, presence.lightAt, presence.held = nil, nil, nil, nil, nil, nil
    presence.claimRetryAt, presence.claimTries = nil, 0
    log("worlds: a new map was loaded; " .. stale .. " world(s) start over")
    return true
end

-- One look at one world that is loading. The caller (world_checks_tick) keeps it going until it is ready or failed.
local function poll_world(def, st)
    st.tries = st.tries + 1
    local world = st.world
    if not world:IsValid() then
        log("worlds: " .. def.id .. ": the game world changed while loading; starting over")
        worldState[def.id] = nil       -- not "failed": the tracker would send a player standing in it to the portal room
        forget_old_map()
        return
    end
    local ls = find_streaming(world, def.level)
    if st.tries == 1 or st.tries % 20 == 0 then
        local loaded, visible = "?", "?"
        if ls then pcall(function() loaded = tostring(ls:IsLevelLoaded()) end); pcall(function() visible = tostring(ls:IsLevelVisible()) end) end
        log(string.format("worlds: %s waiting (%.0f s): streaming level %s, loaded=%s, visible=%s", def.id, st.tries * WORLD_POLL_MS / 1000, ls and "found" or "NOT found", loaded, visible))
        if not ls and (st.tries == 1 or st.tries == 40) then diag_streaming(world, def) end
    end
    if ls then
        if st.tries % 5 == 0 then pcall(function() UEHelpers.GetGameplayStatics():FlushLevelStreaming(world) end) end
        local visible = false
        pcall(function() visible = ls:IsLevelVisible() end)
        if visible then
            st.status = "ready"
            if is_client() then         -- CRD-027: loaded here only so the level is there to stand on; its pads, zones and portals are the host's
                log(string.format("worlds: %s is ready after %.1f s (client mode: loaded on this machine only; its pads and zones are the host's)", def.id, st.tries * WORLD_POLL_MS / 1000))
                return
            end
            spawn_arrival_pad(world, def)
            spawn_zones(world, def)
            set_portals_active(def.id, true)
            log(string.format("worlds: %s is ready after %.1f s, hub portals to it are on", def.id, st.tries * WORLD_POLL_MS / 1000))
            return
        end
    end
    if st.tries >= WORLD_MAX_TRIES then
        st.status = "failed"
        log("worlds: " .. def.id .. " did not finish loading in time")
    end
end

-- Every world that is loading is checked in one callback. Five worlds used to mean five timer chains on top of the tracker's, and UE4SS
-- dropped its whole game-tick hook during such a burst (findings/game-update-2026-10.md, fault 2). Returns true while any world is loading.
local function world_checks_tick()
    local more = false
    for id, st in pairs(worldState) do
        if st.status == "loading" then
            local ok, err = pcall(poll_world, worldDefs[id], st)
            if not ok and st.tries % 20 == 1 then log("worlds: " .. id .. " check error: " .. tostring(err):match("^[^\r\n]*")) end
            if worldState[id] == st and st.status == "loading" then more = true end
        end
    end
    return more
end

-- Starts the shared loop if it is not running, or again if its timer was dropped (UE4SS can lose queued timers). Like the tracker's loop it
-- has a generation number, so only the newest copy keeps running.
local worldLoop = { running = false, gen = 0, lastTick = 0 }
local function run_world_checks()
    if worldLoop.running then
        if os.clock() - worldLoop.lastTick <= STALE_S then return end
        log("worlds: the loading check stopped running; starting it again")
    end
    worldLoop.running = true
    local gen = worldLoop.gen + 1
    worldLoop.gen, worldLoop.lastTick = gen, os.clock()
    local function loop()
        if worldLoop.gen ~= gen then return end
        worldLoop.lastTick = os.clock()
        if world_checks_tick() then
            state.later(WORLD_POLL_MS, loop)
        else
            worldLoop.running = false
        end
    end
    state.later(WORLD_POLL_MS, loop)
end

local function start_world(world, def)
    local st = { status = "loading", tries = 0, world = world }
    worldState[def.id] = st
    if loader_present(def) then log("worlds: a loader for " .. def.id .. " already exists, not spawning another") end
    if not loader_present(def) then
        local cls, err = loader_class(def)
        if not cls then st.status = "failed"; log("worlds: " .. def.id .. " cannot load: " .. tostring(err)) return end
        local ok, e = pcall(function()
            world:SpawnActor(cls, { X = def.origin[1], Y = def.origin[2], Z = def.origin[3] }, { Pitch = 0.0, Yaw = 0.0, Roll = 0.0 })
        end)
        if not ok then st.status = "failed"; log("worlds: " .. def.id .. " loader spawn failed: " .. tostring(e)) return end
        log("worlds: loader spawned for " .. def.id .. ", waiting for the level to stream in")
    end
    apply_world_settings(def)
    run_world_checks()
end

-- Called whenever the hub portals are (re)spawned: load every custom world a hub portal leads to, once.
local function ensure_worlds(world)
    local seen = {}
    for _, e in ipairs(state.entries) do
        local def = e.world
        if def and not seen[def.id] then
            seen[def.id] = true
            local st = worldState[def.id]
            log("worlds: checking " .. def.id .. " (status " .. (st and st.status or "none") .. ", loader present " .. tostring(loader_present(def)) .. ")")
            if not st or st.status == "failed" then
                start_world(world, def)
            elseif st.status == "loading" then
                run_world_checks()                -- restarts the loop if its timer was dropped
            elseif st.status == "ready" then
                spawn_arrival_pad(world, def)
                spawn_zones(world, def)
                set_portals_active(def.id, true)
            end
        end
    end
end
-- Exit mode "manual": the portal placed in the world. It leads back to its hub portal, always (nothing ever rewrites it).
local function spawn_manual(world, class, e)
    local m = e.manual
    local pad = world:SpawnActor(class, { X = m[1], Y = m[2], Z = m[3] }, { Pitch = 0.0, Yaw = m[4], Roll = 0.0 })
    if not pad or not pad:IsValid() then log(e.slot.id .. ": could not spawn the manual portal") return end
    pad.MyTeleporterID = FName(e.manualId)
    pad.DestinationTeleporterID = FName(e.id)
    pad.IsTeleporterActive = true
    pcall(function() pad:OnRep_IsTeleporterActive() end)
    Designs.apply(pad, e.style, true)          -- this portal's MHE: its design, with mheHeight if set (CRD-044)
    apply_light(pad, e)
    log(string.format("%s: manual portal %s at %.0f, %.0f, %.0f facing %.0f in %s, leads back to %s%s", e.slot.id, e.manualId, m[1], m[2], m[3], m[4],
        e.dest, e.id, e.manualBuffs and " (gives the true exit's buffs)" or ""))
end

-- Where each loaded pad stands, by its ID in lower case (pad IDs ignore case): read once per spawn_all, for the DLC check in spawn_entry.
-- The hub's own pads are left out (their names are refused as destinations anyway).
function DLC.pad_spots()
    local spots = {}
    for _, t in ipairs(all_pads()) do
        local id = pad_id(t)
        if id and not is_hub_id(id) then
            local ok, l = pcall(function() return t:K2_GetActorLocation() end)
            if ok and l then spots[id:lower()] = { X = l.X, Y = l.Y, Z = l.Z } end
        end
    end
    return spots
end

local function spawn_entry(world, class, e, spots)
    -- CRD-033: a destination pad standing inside a DLC area (a player-built portal there, for example) gets no hub portal. A pad that is not
    -- loaded now can't be checked; the backstop in on_attempt covers it.
    local area = spots and DLC.closed_at(spots[e.dest:lower()])
    if area then
        log(string.format("%s: '%s' -> %s: that pad stands inside a DLC area (%s); the hub never leads there, not spawned", e.slot.id, e.name, e.dest, area))
        return false
    end
    local loc, yaw = Slots.pose(e.slot)
    local actor = world:SpawnActor(class, loc, { Pitch = 0.0, Yaw = yaw, Roll = 0.0 })
    if not actor or not actor:IsValid() then log(e.slot.id .. ": SpawnActor failed") return false end
    actor.MyTeleporterID = FName(e.id)
    actor.DestinationTeleporterID = FName(e.manualId or e.dest)
    local waiting = e.world and (e.world.dlcArea or not (worldState[e.world.id] and worldState[e.world.id].status == "ready"))
    actor.IsTeleporterActive = not waiting          -- a portal to a custom world stays off until that world has loaded (or for good: CRD-033)
    pcall(function() actor:OnRep_IsTeleporterActive() end)
    e.actor = actor
    Designs.apply(actor, e.style)
    apply_light(actor, e)
    log(string.format("%s: '%s' -> %s (pad %s)", e.slot.id, e.name, e.dest, e.id))
    if e.exits then log(string.format("%s: exits: %s", e.slot.id, e.exits)) end
    if e.manualId then spawn_manual(world, class, e) end
    return true
end

-- The arrival pad of a custom world only has one destination, so before any pad that leads to it is used we point that arrival pad back at
-- the pad being used. Base-game worlds are left alone: what their pads do is the portal's exit mode (Hub Exits, below).
local function route_return(pad)
    local ok, err = pcall(function()
        local dest = pad.DestinationTeleporterID:ToString()
        if not state.dests[dest] or not worldDefs[dest] then return end
        local mine = pad.MyTeleporterID:ToString()
        for _, t in ipairs(all_pads()) do
            if pad_id(t) == dest and t.DestinationTeleporterID:ToString() ~= mine then
                t.DestinationTeleporterID = FName(mine)
                log("arrival pad " .. dest .. " now returns to " .. mine)
            end
        end
    end)
    if not ok then log("route_return failed: " .. tostring(err)) end
end

-- ---------------------------------------------------------------- presence tracker: vignette status, lighting, fall rescue, saved-inside rescue
-- A world's levels are streamed in far from the Facility, but the game's own level tracking never notices them, so it keeps treating the
-- player as being in the Facility level they came from (weather, lighting, respawn options). About twice a second the hub checks whether
-- the local player is inside one of the custom worlds (sideways distance from the world's origin under its radius) and:
--   * on arrival in a vignette world (the default): marks the player as being in that world's own entry of the game's level table, so the
--     game itself treats it as a vignette (no weather, the Portal Entrance respawn option leads to the world's arrival pad) and lights it
--     with the world's lighting rows, showing its title (see "vignette status" below); this is put back when the player leaves;
--   * if the world has a `lighting` block: then switches the game's automatic lighting off and applies those values on top, and hands
--     control back when the player leaves;
--   * if the world is ready and has `killZ`: sends a player who falls below origin z + killZ back to the world's arrival pad;
--   * if the world is NOT ready (for example a save was loaded while standing in it, or its pak was removed): sends the player to the
--     portal room instead of letting them fall through the missing level forever.
local TRACK_MS = 500
-- A vignette claim that failed (level table not loaded yet) is tried again this often for as long as the player stays inside: on a fresh game
-- start the table took over 10 s (CRD-022). The first CLAIM_TRIES tries log why they failed; after that one line every CLAIM_TRIES tries.
local CLAIM_RETRY_S, CLAIM_TRIES = 1.0, 10
local claimQuiet = false                           -- true while a quiet retry runs: ensure_level_row does not log why it failed
local EXIT_FORWARD, EXIT_UP = 215.1, 127.5          -- where the game puts a player who comes out of a pad (findings/portal-hub-findings.md)

-- The player controller of this machine's player. On a host every player has a controller, so the first one found may be a client's
-- (CRD-023): the one that says IsLocalController wins. It is remembered (and only searched for again when it is gone, in a new world) once
-- it has said so; a controller that cannot be asked is used, but not remembered.
local cachedPc = nil
local function find_local_pc()
    local first = nil
    for _, pc in ipairs(FindAllOf("Abiotic_PlayerController_C") or {}) do
        if pc:IsValid() then
            first = first or pc
            local ok, isLocal = pcall(function() return pc:IsLocalController() end)
            if ok and isLocal == true then return pc, true end
        end
    end
    if first then return first, false end
    local pc = FindFirstOf("Abiotic_PlayerController_C")
    if pc and pc:IsValid() then return pc, false end
    return nil, false
end

local function local_pawn()
    local pc = cachedPc
    if not (pc and pc:IsValid()) then
        local sure
        pc, sure = find_local_pc()
        cachedPc = sure and pc or nil
    end
    if not (pc and pc:IsValid()) then return nil, nil end
    local pawn = pc.Pawn
    if pawn and pawn:IsValid() then return pawn, pc end
    return nil, pc
end

-- ---------------------------------------------------------------- client mode (CRD-027)
-- Every machine with the hub installed runs this file. Where this machine's own controller has no authority (a player who joined someone
-- else's game), the host's hub already runs what matters to the game: its portals replicate to every player (without their IDs and
-- destinations, run 1), and its AttemptTeleport hook sees every player's pad use. So a joining player's hub stands down: it spawns and
-- destroys no pads, moves no one (no exit moves, route_return, buffs, fall rescue or hold), spawns no zones or arrival pads, and only does
-- what is local by nature: the hum volume of the hub portals it sees (from its own config, counting the host's portals that are really
-- there), its own look on a host portal that leads where its own portal in that slot does, the vignette lighting on its own screen, and the
-- custom worlds' levels: the host's loaders never reach a client (run 1, 10 November), so a client loads a world itself when the host's
-- teleport puts it in that world's area, and ahead of time where the host has a portal in a slot its own config fills with that world (a
-- guess). clientMode = false in config.lua switches this off, for comparison runs: the hub then acts as it did before (a whole second hub).
local CLIENT_MODE = Config.clientMode ~= false
local ROLE_AUTHORITY = 3                  -- ENetRole: 1 simulated proxy, 2 autonomous proxy (a client's own controller), 3 authority

-- "host" (also a game on its own), "client", or nil while this machine has no player controller yet. A controller whose authority cannot be
-- read counts as the host, which is what the hub always assumed before client mode.
local function net_role()
    local _, pc = local_pawn()
    if not pc then return nil end
    local ok, a = pcall(function() return pc:HasAuthority() end)
    if ok and type(a) == "boolean" then return a and "host" or "client" end
    local okR, r = pcall(function() return pc:GetLocalRole() end)
    if okR and type(r) == "number" then return (r == ROLE_AUTHORITY) and "host" or "client" end
    return "host"
end

is_client = function() return CLIENT_MODE and net_role() == "client" end

local function lighting_parts()
    local sunA, skyA, fogA = FindFirstOf("DirectionalLight"), FindFirstOf("SkyLight"), FindFirstOf("ExponentialHeightFog")
    local function comp(a, prop)
        if a and a:IsValid() then
            local c = a[prop]
            if c and c:IsValid() then return c end
        end
        return nil
    end
    return (sunA and sunA:IsValid()) and sunA or nil, comp(sunA, "LightComponent"), comp(skyA, "LightComponent"), comp(fogA, "Component")
end

local function is_night()
    local mgr = FindFirstOf("DayNightManager_C")
    if mgr and mgr:IsValid() then
        local ok, v = pcall(function() return mgr.IsNight end)
        if ok then return v == true end
    end
    return false
end

local function apply_lighting(def, pc)
    local L = def.lighting
    local sunA, sunC, skyC, fogC = lighting_parts()
    if not presence.saved then
        presence.saved = { disable = false }
        pcall(function() presence.saved.disable = pc.DisableAutomaticFX end)
        if sunA then pcall(function() local r = sunA:K2_GetActorRotation(); presence.saved.rot = { Pitch = r.Pitch, Yaw = r.Yaw, Roll = r.Roll } end) end
    end
    pcall(function() pc.DisableAutomaticFX = true end)
    if L.sun and sunC then pcall(function() sunC:SetIntensity(L.sun) end) end
    if L.sunColor and sunC then pcall(function() sunC:SetLightColor({ R = L.sunColor[1], G = L.sunColor[2], B = L.sunColor[3], A = 1.0 }, true) end) end
    if L.sunPitch and sunA then
        local yaw = presence.saved.rot and presence.saved.rot.Yaw or 0.0
        pcall(function() sunA:K2_SetActorRotation({ Pitch = L.sunPitch, Yaw = yaw, Roll = 0.0 }, false) end)
    end
    if L.sky and skyC then pcall(function() skyC:SetIntensity(L.sky); skyC:RecaptureSky() end) end
    if L.fog and fogC then pcall(function() fogC:SetFogDensity(L.fog) end) end
    log("lighting: inside " .. def.id .. ", its lighting is applied (the game's automatic lighting is off)")
end

-- Hands lighting back to the game. When the world's level entry is also being put back, that switches the lighting rows itself, so the
-- extra update is skipped (refresh = false).
local function restore_lighting(pc, why, refresh)
    local saved = presence.saved
    if not saved then return end
    presence.saved = nil
    pcall(function() pc.DisableAutomaticFX = saved.disable or false end)
    -- let the game apply the values it holds for the current time of day, then put the sun back where it was
    local okU = true
    if refresh ~= false then okU = pcall(function() pc:UpdateToNewEnvironmentFX(not is_night(), 1.0) end) end
    local sunA = lighting_parts()
    if sunA and saved.rot then pcall(function() sunA:K2_SetActorRotation(saved.rot, false) end) end
    log("lighting: " .. why .. ", the game's own lighting is back" .. (okU and "" or " (its update call failed; it will refresh on the next change)"))
end

-- ---------------------------------------------------------------- vignette status through the game's own level table
-- Where the game thinks a player is comes from its level table, DT_Levels (rows of LevelMetadata: IsVignette, EntranceTeleporter,
-- LevelFXRow_Day / LevelFXRow_Night, SectorName, ...). Game update v1.5.0 (27 October 2026) made that row struct native
-- (/Script/AbioticFactor.LevelMetadata, plain field names) and swapped the old LevelFileName (a name) for Level, a soft-object field the
-- hub never writes (crash rule below; UE4SS's AddRow leaves fields missing from the Lua table at their defaults). The hub reads the
-- struct from the table itself (DT_Levels.RowStruct) so it survives another move. The player controller keeps the name of the current row in
-- ActiveLevelFXName; the game's vignette check (AbioticFunctionLibrary PlayerIsInVignette) and the respawn menu's Portal Entrance read that
-- row. A custom world has no row and the game's level tracking never reports it, so for each vignette world the hub:
--   * adds a row "PortalHub_<world id>" (in memory only, through UE4SS's data-table API) with IsVignette on, EntranceTeleporter = the world
--     id (its arrival pad), the world's lighting rows and its title;
--   * on arrival writes that row name into ActiveLevelFXName (a name property; never write ActiveLevelName, a string the game does not
--     use for this) and asks the controller to switch to the row's lighting with TransitionToNewEnvironmentFX. That call takes two
--     DataTableRowHandles (table + row name) and the title, which the game shows as the location banner; the weather's fog and
--     particles go with the old lighting rows;
--   * on leaving puts the previous row and the Facility's lighting rows back, unless the game has already moved on to a level by itself.
-- Never pass nil or made-up values to a soft-object parameter from Lua with this UE4SS build: it crashed the game inside UE4SS
-- (push_softobjectproperty) during the tests that found all this.
local LEVELS_TABLE = "/Game/Blueprints/DataTables/Environment/DT_Levels.DT_Levels"
-- the level row struct's known homes, used only when DT_Levels.RowStruct cannot be read: native since v1.5.0, a Blueprint struct before
local LEVEL_STRUCTS = { "/Script/AbioticFactor.LevelMetadata", "/Game/Blueprints/Data/LevelMetadata_Struct.LevelMetadata_Struct" }
local FX_TABLE = "/Game/Blueprints/DataTables/Environment/DT_LevelFX.DT_LevelFX"
local DEFAULT_LIGHTING_ROW = "Intro"       -- the game's intro lighting (bright sun and sky, no fog); used when a world names none (or one that does not exist)
local FALLBACK_LEVEL_ROW = "office1"       -- the portal room's level; used only when the previous row is unknown (mods restarted)
local FALLBACK_LEVEL_NAME = "Facility_Office1"   -- its level name (ActiveLevelName), for rows that no longer carry LevelFileName
local ROW_PREFIX = "PortalHub_"

local function level_row_name(def) return ROW_PREFIX .. def.id end

local function name_prop(obj, prop)
    local ok, v = pcall(function() return obj[prop]:ToString() end)
    if ok and type(v) == "string" then return v end
    return nil
end

-- A row handle property such as the controller's Day_FX_Row (a LevelFXRowHandle struct since v1.5.0): the row name inside it.
local function row_handle_name(obj, prop)
    local ok, v = pcall(function() return obj[prop].RowName:ToString() end)
    if ok and type(v) == "string" then return v end
    return name_prop(obj, prop)
end

local function find_row(tablePath, row)
    local dt = StaticFindObject(tablePath)
    if not (dt and dt:IsValid()) then return nil end
    local ok, data = pcall(function() return dt:FindRow(row) end)
    if ok then return data end
    return nil
end

-- The title shown on entry: the map maker's WorldTitle on the loader Blueprint first, then a title from config.lua, then the portal name.
local function world_title(def)
    apply_world_settings(def)
    if def.title then return def.title end
    for _, e in ipairs(state.entries) do
        if e.dest == def.id and e.name and e.name ~= e.dest then return e.name end
    end
    return def.id
end

-- The world's lighting rows, checked against the game's lighting table. A world that names none (or a row that does not exist) is lit with
-- DEFAULT_LIGHTING_ROW, a bright fallback, and the log says so.
local function world_light_rows(def)
    local day, night = def.lightingDay, def.lightingNight or def.lightingDay
    if day and find_row(FX_TABLE, day) == nil then
        log("vignette: lighting row '" .. day .. "' of " .. def.id .. " is not in the game's lighting table; using " .. DEFAULT_LIGHTING_ROW)
        day, night = nil, nil
    end
    if not day then
        log("vignette: " .. def.id .. " has no lighting set (LightingDay on its loader Blueprint); using " .. DEFAULT_LIGHTING_ROW)
        day, night = DEFAULT_LIGHTING_ROW, DEFAULT_LIGHTING_ROW
    end
    if find_row(FX_TABLE, night) == nil then night = day end
    return day, night
end

local function valid(o)
    local ok, v = pcall(function() return o ~= nil and o:IsValid() end)
    return ok and v == true
end

-- The level table's row struct: DT_Levels.RowStruct first, then the known paths. Logged once (and again if the answer changes).
local level_struct_seen = nil
local function level_struct()
    local st, from = nil, nil
    local dt = StaticFindObject(LEVELS_TABLE)
    if valid(dt) then
        local ok, s = pcall(function() return dt.RowStruct end)
        if ok and valid(s) then st, from = s, "DT_Levels.RowStruct" end
    end
    if not st then
        for _, p in ipairs(LEVEL_STRUCTS) do
            local s = StaticFindObject(p)
            if valid(s) then st, from = s, p break end
        end
    end
    local name = "none"
    if st then
        local okN, n = pcall(function() return st:GetFullName() end)
        name = (okN and type(n) == "string") and n or from
    end
    if name ~= level_struct_seen then
        level_struct_seen = name
        log("vignette: the level table's row struct is " .. name .. (st and (" (from " .. from .. ")") or ""))
    end
    return st
end

-- short field name -> the struct's own name (a Blueprint struct adds _<n>_<GUID>; native fields are plain)
local function level_fields()
    local names = {}
    local st = level_struct()
    if st then
        pcall(function() st:ForEachProperty(function(p) local n = p:GetFName():ToString(); names[(n:gsub("_%d+_%x+$", ""))] = n end) end)
    end
    return names
end

local function ensure_level_row(def, day, night)
    local dt = StaticFindObject(LEVELS_TABLE)
    if not (dt and dt:IsValid()) then
        -- on a fresh game start the game had still not loaded it a minute after a save made inside a world (CRD-022): load it here
        dt = load_table(LEVELS_TABLE)
        if dt then log("vignette: the game's level table was not loaded yet; loaded it") end
    end
    if not (dt and dt:IsValid()) then
        if not claimQuiet then log("vignette: the game's level table is not loaded yet") end
        return false
    end
    local rowName = level_row_name(def)
    if find_row(LEVELS_TABLE, rowName) ~= nil then return true end
    local f = level_fields()
    for _, k in ipairs({ "ReleaseGroup", "LevelFXRow_Day", "LevelFXRow_Night", "SectorName", "ResettablePortalWorld",
                         "HasFacilityShakes", "IsVignette", "EntranceTeleporter" }) do
        if not f[k] then if not claimQuiet then log("vignette: the game's level table has no field " .. k .. " (game update?); " .. def.id .. " stays a Facility area") end return false end
    end
    local fx = StaticFindObject(FX_TABLE)
    local row = {}
    row[f.ReleaseGroup] = 0
    -- before v1.5.0 only (a name); its successor Level is a soft object and stays unset
    if f.LevelFileName then row[f.LevelFileName] = FName(rowName) end
    if f.bIsSublevel then row[f.bIsSublevel] = false end
    row[f.LevelFXRow_Day] = { DataTable = fx, RowName = FName(day) }
    row[f.LevelFXRow_Night] = { DataTable = fx, RowName = FName(night) }
    pcall(function() row[f.SectorName] = FText(world_title(def)) end)
    row[f.ResettablePortalWorld] = false
    row[f.HasFacilityShakes] = false
    row[f.IsVignette] = true
    row[f.EntranceTeleporter] = FName(def.id)
    local ok, err = pcall(function() dt:AddRow(rowName, row) end)
    if not ok or find_row(LEVELS_TABLE, rowName) == nil then
        log("vignette: could not add a level entry for " .. def.id .. ": " .. tostring(err):match("^[^\r\n]*"))
        return false
    end
    log(string.format("vignette: level entry %s added (vignette, entrance %s, lighting %s / %s, title '%s')", rowName, def.id, day, night, world_title(def)))
    return true
end

local function switch_lighting(pc, day, night, title)
    local fx = StaticFindObject(FX_TABLE)
    if not (fx and fx:IsValid()) then return false, "lighting table not loaded" end
    pcall(function() pc.DisableAutomaticFX = false end)
    return pcall(function()
        pc:TransitionToNewEnvironmentFX(false, { DataTable = fx, RowName = FName(day) }, { DataTable = fx, RowName = FName(night) }, 1.0, FText(title or ""))
    end)
end

-- The level entry to put back on leaving, or nil when it is unknown: empty, "None" (a fresh controller after a save is loaded holds that until
-- the game's level tracking runs, CRD-022) or ours from before a mod restart. Unknown falls back to the Facility's row on leaving
-- (FALLBACK_LEVEL_ROW); the game sets its own row again within seconds wherever the player lands. Also used for the level name.
local function known_level(v)
    if not v or v == "" or v == "None" or v:sub(1, #ROW_PREFIX) == ROW_PREFIX then return nil end
    return v
end

local function claim_level(def, pc)
    -- the vignette zone (Buff_InVignette) may have been missing when the world loaded; it is only spawned if not there yet
    -- (not on a client: zones are the host's, CRD-027)
    local world = UEHelpers.GetWorld()
    if world and world:IsValid() and not is_client() then spawn_zones(world, def) end
    local day, night = world_light_rows(def)
    if not ensure_level_row(def, day, night) then return false end
    local rowName = level_row_name(def)
    local prevRaw = name_prop(pc, "ActiveLevelFXName")
    local prev = known_level(prevRaw)
    local okW = pcall(function() pc.ActiveLevelFXName = FName(rowName) end)
    if not okW then log("vignette: could not mark the player as being in " .. def.id) return false end
    local okT, err = switch_lighting(pc, day, night, world_title(def))
    -- the level's name as the game reports it (ActiveLevelName, a STRING property: write a Lua string, never an FName). In the game's own
    -- vignettes it holds the level's file name (V_ISLAND, H_Garden, ...), so ours holds the row name.
    -- a level name kept only with a known row: after a reload the name can be left from the previous map while the row is "None"
    local prevName = prev and known_level(name_prop(pc, "ActiveLevelName")) or nil
    pcall(function() pc.ActiveLevelName = rowName end)
    presence.claim = { id = def.id, row = rowName, prev = prev, prevName = prevName, day = day, night = night }
    log(string.format("vignette: inside %s; the game now treats it as a vignette (level entry %s, was %s); lighting %s / %s: %s",
        def.id, rowName, prev or ("unknown (" .. tostring(prevRaw) .. "), will fall back to " .. FALLBACK_LEVEL_ROW), day, night, okT and "switched" or ("not switched (" .. tostring(err):match("^[^\r\n]*") .. ")")))
    return true
end

-- The Facility's lighting rows for a level row: the weather's rows while weather is on (the controller still holds the weather's name),
-- otherwise the level's own day / night rows.
local function facility_light_rows(pc, levelRow)
    local w = name_prop(pc, "ActiveWeatherFXName")
    if w and w ~= "None" and find_row(FX_TABLE, w) ~= nil then
        local wn = w .. "_Night"
        return w, (find_row(FX_TABLE, wn) ~= nil) and wn or w
    end
    local row = find_row(LEVELS_TABLE, levelRow)
    local f = level_fields()
    if row and f.LevelFXRow_Day and f.LevelFXRow_Night then
        local okD, d = pcall(function() return row[f.LevelFXRow_Day].RowName:ToString() end)
        local okN, n = pcall(function() return row[f.LevelFXRow_Night].RowName:ToString() end)
        if okD and okN then return d, n end
    end
    return nil
end

local function level_title(levelRow)
    local row = find_row(LEVELS_TABLE, levelRow)
    local f = level_fields()
    if row and f.SectorName then
        local ok, t = pcall(function() return row[f.SectorName]:ToString() end)
        if ok and type(t) == "string" then return t end
    end
    return ""
end

-- Put the level entry and the Facility's lighting back. `claim` may be nil when an entry of ours was left behind by a mod restart.
local function release_level(pc, why)
    local c = presence.claim
    presence.claim = nil
    local now = name_prop(pc, "ActiveLevelFXName")
    if not now or now:sub(1, #ROW_PREFIX) ~= ROW_PREFIX then
        if c then log("vignette: " .. why .. "; the game has already moved on to " .. tostring(now) .. ", nothing to put back") end
        return
    end
    local prev = c and known_level(c.prev)
    local back = prev or FALLBACK_LEVEL_ROW
    pcall(function() pc.ActiveLevelFXName = FName(back) end)
    -- the level name back too: the one from before, or the file name of the level row being restored
    local nowName = name_prop(pc, "ActiveLevelName")
    if nowName and nowName:sub(1, #ROW_PREFIX) == ROW_PREFIX then
        local backName = prev and c.prevName or nil
        if not backName then
            local row, f = find_row(LEVELS_TABLE, back), level_fields()
            if row and f.LevelFileName then pcall(function() backName = row[f.LevelFileName]:ToString() end) end
            if not backName and back == FALLBACK_LEVEL_ROW then backName = FALLBACK_LEVEL_NAME end
        end
        if backName then pcall(function() pc.ActiveLevelName = backName end) end
    end
    local day, night = facility_light_rows(pc, back)
    local okT = false
    if day then okT = switch_lighting(pc, day, night, level_title(back)) end
    log(string.format("vignette: %s; level entry back to %s%s, lighting %s", why, back, prev and "" or " (previous one unknown)",
        day and ((day .. " / " .. night) .. (okT and "" or " (switch failed)")) or "left to the game"))
end

-- While inside: the game may set its own level entry again (for example after a respawn at the arrival pad), or switch to the weather's
-- lighting rows. Put ours back, at most every few seconds.
-- ---------------------------------------------------------------- on-screen messages
-- One short line at the top of the screen through the game's own player function (Client_DisplayWarningMessage: text, colour, beep).
-- Colours (the game's ECriticalityLevels): 0 green, 1 gray, 2 yellow, 3 red, 4 purple.
local MSG_GREEN, MSG_GRAY, MSG_YELLOW = 0, 1, 2
local function show(msg, colour)
    local pawn = local_pawn()
    if pawn then pcall(function() pawn:Client_DisplayWarningMessage(FText(msg), colour or MSG_GREEN, false) end) end
    log("message: " .. msg)
end

-- Is a vignette world's completion flag set in this world save? nil when it cannot be asked, including before the save's flags are loaded
-- (asking then answers false, which looked like the flag being set later, and the game logs an error for each early ask).
local function flags_loaded(fs)
    local ok, loaded = pcall(function() return fs:HasWorldFlagsLoaded() end)
    return not (ok and loaded == false)                       -- if the game cannot be asked, carry on as before
end

-- The flag subsystem is found once per player controller and kept (CRD-032). FindFirstOf walks the game's whole object list, and the
-- tracker asked for it every 2 s; on 13 November the game crashed inside such a walk, from a game-thread callback, while Rise streamed in.
-- A new controller (a load, a new map) means a new search, so a subsystem left from the old map is never asked.
-- (One main-chunk local for the cache and the function: the main chunk is near Lua's 200-local limit.)
local flag_subsystem = (function()
    local kept = { obj = nil, pc = nil }
    return function(pc)
        local key = pc and obj_key(pc)
        if kept.obj and kept.pc == key and kept.obj:IsValid() then return kept.obj end
        kept.obj, kept.pc = nil, nil
        local fs = FindFirstOf("WorldFlagSubsystem")
        if not (fs and fs:IsValid()) then return nil end
        if key then kept.obj, kept.pc = fs, key end
        return fs
    end
end)()

local function flag_is_set(def, pc)
    local fs = flag_subsystem(pc)
    if not (fs and fs:IsValid()) or not flags_loaded(fs) then return nil end
    local ok, v = pcall(function() return fs:HasWorldFlag(pc, flag_handle(completion_flag(def))) end)
    if ok and type(v) == "boolean" then return v end
    return nil
end

-- Watch the completion flags of vignette worlds (every 2 s) and say when one gets set or cleared: in the log only, no popup (CRD-052,
-- the author's call: no portal-sickness or completion-flag popups in the public release).
-- Only worlds that are loaded and ready are looked at (CRD-057): a world that is not loaded cannot be completed, and world_type on a world
-- whose loader is not in memory looks the loader up again (two failed StaticFindObject calls each). With custom worlds in config.lua but
-- their paks not installed, that was a 75-95 ms freeze every 2.1 s in every world (5 December).
local flagSeen, flagCheckAt = {}, 0
local function watch_flags(pc)
    if os.clock() - flagCheckAt < 2 then return end
    flagCheckAt = os.clock()
    local fs = flag_subsystem(pc)
    if fs and fs:IsValid() and not flags_loaded(fs) then flagSeen = {} return end   -- a save is loading: its flags are new, not changes
    for _, def in pairs(worldDefs) do
        local st = worldState[def.id]
        if st and st.status == "ready" and world_type(def) == "vignette" and def.vignette then
            local now = flag_is_set(def, pc)
            local before = flagSeen[def.id]
            if now ~= nil and before ~= nil and now ~= before then
                if now then log("vignette: " .. world_title(def) .. " completed: portal sickness lifted for good")
                else log("vignette: " .. world_title(def) .. "'s completion flag cleared") end
            end
            if now ~= nil then flagSeen[def.id] = now end
        end
    end
end

-- Forced completion (CRD-040; the worlds are listed at state.force). Every 2 s from the tracker, host only. A forced world's zone is pointed
-- at the hub's flag whenever it is loaded and still waits on the game's flag (a streamed zone comes back with the game's flag), and the
-- hub's flag is set once per load once the save's flags are loaded. A world no longer forced has the hub's flag cleared once per load, if
-- set. Only the hub's own flag is ever passed to SetWorldFlag.
-- No object scans on the tracker tick (CRD-032): the zone is looked for (FindAllOf) only while a player is in that world (this machine's
-- player within 1 km of it, or any player whose pad use led there in the last minute: state.force.arrive, from the AttemptTeleport hook),
-- every 2 s for the first 5 tries, then every 10 s. A found zone is kept; each tick only checks it is still valid and reads its flag.
state.force.NEAR = 100000 * 100000      -- 1 km, squared (units are cm)
function state.force.near(w, loc)
    if not loc then return false end
    local dx, dy = loc.X - w.at[1], loc.Y - w.at[2]
    return dx * dx + dy * dy < state.force.NEAR
end

-- a zone's flag: point it at ours if it still waits on the game's flag; true if it is this world's zone (on either flag)
function state.force.point(z, w, row)
    local okC, cur = pcall(function() return z.PortalSicknessWorldFlag.RowName:ToString() end)
    if not okC then return false end
    if cur == row then return true end
    if cur ~= w.flag then return false end
    pcall(function() z.PortalSicknessWorldFlag = flag_handle(row) end)
    local okB, back = pcall(function() return z.PortalSicknessWorldFlag.RowName:ToString() end)
    log("forced completion: " .. w.title .. "'s zone now waits for " .. tostring(okB and back or "?") .. " (was " .. w.flag .. ")")
    return true
end

function state.force.find(w, row)
    for _, z in ipairs(FindAllOf("Vignette_Zone_C") or {}) do
        if z:IsValid() then
            local ok, l = pcall(function() return z:K2_GetActorLocation() end)
            if ok and state.force.near(w, l) and state.force.point(z, w, row) then return z end
        end
    end
    return nil
end

-- any player's pad use (host, AttemptTeleport hook): if it leads into a forced world, look for that world's zone for the next minute
function state.force.arrive(pad, char)
    local F = state.force
    local okD, dest = pcall(function() return pad.DestinationTeleporterID:ToString() end)
    dest = okD and dest or nil
    local m = dest and state.byManual[dest]       -- a mode-4 hub portal leads to the world's manual portal
    if m then dest = m.dest end
    local loc = nil
    if char then pcall(function() loc = char:K2_GetActorLocation() end) end
    for d, w in pairs(F.worlds) do
        if F.on[d] and (d == dest or F.near(w, loc)) then
            F.wake[d], F.misses[d] = os.clock(), 0
            if char then
                F.arrivals[d] = F.arrivals[d] or {}
                F.arrivals[d][obj_key(char)] = { char = char, t = os.clock() }
            end
        end
    end
end

-- The zone gives Debuff_PortalSickness on entry, often in the same few ms in which the hub re-points it (15 November: the stream-in catch
-- came 55-65 ms after the pad use, and one of two entries still got the sickness). Once the zone waits for the hub's flag and the flag is
-- set, the game would not give it again, so the hub takes it off any player in that world: this machine's player within 1 km, and players
-- whose pad use led there in the last minute (state.force.arrive). The game's own call, as the pad's buffs are given (CRD-012):
-- CharacterBuffComponent:Server_RemoveBuff(BuffDebuffRowHandle { RowName }, entire stack, EBodyLimbs 0 = AllBones, not expired); lab F9
-- tried it in game (15 November: returned true, 1 -> 0, still 0 two seconds later).
state.force.SICK = "Debuff_PortalSickness"
function state.force.sick(char)
    local bc, n = nil, 0
    pcall(function() bc = char.BuffComponent end)
    if not (bc and bc:IsValid()) then return nil, 0 end
    pcall(function()
        bc.CurrentBuffs:ForEach(function(_, e)
            local okR, r = pcall(function() return e:get().BuffRow.RowName:ToString() end)
            if okR and r == state.force.SICK then n = n + 1 end
        end)
    end)
    return bc, n
end

function state.force.sweep(dest, w)
    local F = state.force
    if not F.set[dest] then return end            -- only once the hub's flag is set (else the zone would give it again)
    local chars = {}
    local pawn = local_pawn()
    if pawn then chars[obj_key(pawn)] = pawn end
    for k, a in pairs(F.arrivals[dest] or {}) do
        if os.clock() - a.t < 60 and a.char:IsValid() then chars[k] = a.char else F.arrivals[dest][k] = nil end
    end
    for _, c in pairs(chars) do
        local okL, l = pcall(function() return c:K2_GetActorLocation() end)
        if okL and F.near(w, l) then
            local bc, n = F.sick(c)
            if bc and n > 0 then
                local ok, ret = pcall(function() return bc:Server_RemoveBuff({ RowName = FName(F.SICK) }, true, 0, false) end)
                local _, left = F.sick(c)
                local okN, name = pcall(function() return c:GetFName():ToString() end)
                log(string.format("forced completion: portal sickness taken off %s in %s (%s; %d left)", okN and name or "a player", w.title,
                    ok and ("returned " .. tostring(ret)) or ("failed: " .. tostring(ret):match("^[^\r\n]*")), left))
            end
        end
    end
end

function state.force.zone_tick(dest, w, row, loc)
    local F = state.force
    local z = F.zone[dest]
    if z and z:IsValid() then
        if F.point(z, w, row) then F.sweep(dest, w) return end
    end
    F.zone[dest] = nil
    local here = F.near(w, loc)
    if here and not F.inside[dest] then F.misses[dest] = 0 end          -- this machine's player just came in: look at once
    F.inside[dest] = here
    if not (here or (F.wake[dest] and os.clock() - F.wake[dest] < 60)) then return end
    local wait = (F.misses[dest] or 0) < 5 and 2 or 10
    if F.scanAt[dest] and os.clock() - F.scanAt[dest] < wait and (F.misses[dest] or 0) > 0 then return end
    F.scanAt[dest] = os.clock()
    F.zone[dest] = F.find(w, row)
    if F.zone[dest] then F.misses[dest] = 0; F.sweep(dest, w) else F.misses[dest] = (F.misses[dest] or 0) + 1 end
end

function state.force.tick(pc, pawn)
    local F = state.force
    if F.at and os.clock() - F.at < 2 then return end
    F.at = os.clock()
    if is_client() then return end            -- the host's hub does this for everyone
    if not next(F.on) and F.cleared then return end
    local fs = flag_subsystem(pc)
    if not (fs and fs:IsValid()) or not flags_loaded(fs) then return end
    local key = obj_key(pc)
    if F.load ~= key then F.load, F.done, F.set, F.zone, F.cleared = key, {}, {}, {}, false end    -- a new controller is a new load
    if next(F.on) then F.watch() end
    local loc = nil
    if pawn then pcall(function() loc = pawn:K2_GetActorLocation() end) end
    local all = true
    for dest, w in pairs(F.worlds) do
        local row = "PortalHub_force_" .. w.key .. "_Completed"
        if F.on[dest] then F.zone_tick(dest, w, row, loc) end
        if not F.done[dest] then
            if ensure_flag_row({ id = "force_" .. w.key }) then       -- the row must be in DT_WorldFlags to ask for, set or clear it
                F.done[dest] = true
                local okH, has = pcall(function() return fs:HasWorldFlag(pc, flag_handle(row)) end)
                if F.on[dest] and okH and has == true then
                    F.set[dest] = true
                elseif F.on[dest] then
                    local okS, err = pcall(function() fs:SetWorldFlag(flag_handle(row), true, pc) end)
                    if okS then F.set[dest] = true end
                    log("forced completion: " .. row .. (okS and " set: portal sickness lifted in " .. w.title or (" could not be set: " .. tostring(err))))
                elseif not F.on[dest] and okH and has == true then
                    pcall(function() fs:SetWorldFlag(flag_handle(row), false, pc) end)
                    log("forced completion: " .. w.title .. ": switched off; portal sickness is back")   -- log only, no popup (CRD-052)
                end
            else
                all = false
            end
        end
    end
    F.cleared = all                           -- nothing forced and every check done: the tick returns at once until the next load
end

-- A zone streams in with the player and gives the sickness on that first overlap, before the 2 s tick can re-point it (15 November, in
-- game: flag set, zone re-pointed 2 s later, sickness kept). So while a world is forced the host watches for new Vignette zones
-- (NotifyOnNewObject, set up once, after the zone class is in memory) and re-points a forced world's zone on the game thread as soon as its
-- flag has been read in (looked at up to 10 times, 50 ms apart). The tick above stays as the backstop.
function state.force.watch()
    local F = state.force
    if F.watching then return end
    local cls = StaticFindObject(VIGNETTE_ZONE)
    if not (cls and cls:IsValid()) then
        local pkg = VIGNETTE_ZONE:gsub("%.[^%.]*$", "")
        for _, try in ipairs({ VIGNETTE_ZONE, pkg }) do
            if cls and cls:IsValid() then break end
            pcall(LoadAsset, try)
            cls = StaticFindObject(VIGNETTE_ZONE)
        end
    end
    if not (cls and cls:IsValid()) then
        if not F.watchSaid then F.watchSaid = true; log("forced completion: the vignette zone class is not loaded yet; zones are re-pointed by the 2 s check only for now") end
        return
    end
    F.watching = true
    -- returns nothing on purpose (a callback that returns true is removed; CRD-032)
    local ok, err = pcall(NotifyOnNewObject, VIGNETTE_ZONE, function(z) state.force.born(z) end)
    if ok then log("forced completion: watching for vignette zones as they stream in")
    else log("forced completion: could not watch for new zones (" .. tostring(err):match("^[^\r\n]*") .. "); the 2 s check stays") end
end

function state.force.born(z)
    local F = state.force
    if not next(F.on) then return end
    local tries = 0
    local function look()
        tries = tries + 1
        if not (z and z:IsValid()) or is_client() then return end
        local okN, name = pcall(function() return z:GetFullName() end)
        name = okN and type(name) == "string" and name or ""
        local okC, cur = pcall(function() return z.PortalSicknessWorldFlag.RowName:ToString() end)
        local flagIn = okC and cur and cur ~= "None" and cur ~= ""
        -- which forced world: by its map in the zone's name (a new zone's position can still read 0, 0, 0), else by position
        local dest, w = nil, nil
        for d, ww in pairs(F.worlds) do
            if F.on[d] and name:find("/Game/Maps/" .. ww.map .. ".", 1, true) then dest, w = d, ww end
        end
        if not dest then
            local okL, l = pcall(function() return z:K2_GetActorLocation() end)
            for d, ww in pairs(F.worlds) do
                if F.on[d] and okL and l and (l.X ~= 0 or l.Y ~= 0) and F.near(ww, l) then dest, w = d, ww end
            end
        end
        if flagIn and dest then
            if F.point(z, w, "PortalHub_force_" .. w.key .. "_Completed") then
                F.zone[dest], F.misses[dest] = z, 0
                log("forced completion: " .. w.title .. "'s zone caught as it streamed in (" .. tries .. " look(s))")
                state.later(300, function() F.sweep(dest, w) end)     -- whoever it gave the sickness to in that same moment
            else
                log("forced completion: " .. w.title .. "'s zone streamed in waiting for " .. tostring(cur) .. ", not the game's flag; left alone")
            end
            return
        end
        if tries < 10 then state.later(50, look) return end
        if dest or name:find("/Game/Maps/V_", 1, true) then        -- say why, for a world's zone (not the hub's own zones of custom worlds)
            log(string.format("forced completion: a vignette zone streamed in (%s), flag %s; not caught", name ~= "" and name or "no name", tostring(cur)))
        end
    end
    state.later(0, look)
end

local function keep_claim(def, pc)
    local c = presence.claim
    if not c or os.clock() - presence.reclaimAt < 3 then return end
    local now = name_prop(pc, "ActiveLevelFXName")
    local day = row_handle_name(pc, "Day_FX_Row")
    local lightOk = def.lighting or day == c.day
    if now == c.row and lightOk then return end
    presence.reclaimAt = os.clock()
    if now ~= c.row then
        pcall(function() pc.ActiveLevelFXName = FName(c.row) end)
        pcall(function() pc.ActiveLevelName = c.row end)
    end
    if not lightOk then switch_lighting(pc, c.day, c.night, "") end
    log(string.format("vignette: the game changed %s inside %s; put back", now ~= c.row and ("the level entry to " .. tostring(now)) or ("the lighting to " .. tostring(day)), def.id))
end

-- where a pad puts the player who comes out of it
local function pad_exit(pad)
    local ok, x, y, z, yaw = pcall(function()
        local loc, fwd, rot = pad:K2_GetActorLocation(), pad:GetActorForwardVector(), pad:K2_GetActorRotation()
        return loc.X + fwd.X * EXIT_FORWARD, loc.Y + fwd.Y * EXIT_FORWARD, loc.Z + EXIT_UP, rot.Yaw
    end)
    if ok then return { X = x, Y = y, Z = z }, yaw end
    return nil
end

local function arrival_exit(def)
    for _, t in ipairs(all_pads()) do
        if pad_id(t) == def.id then return pad_exit(t) end
    end
    return nil
end

-- The portal room may not be streamed in yet (for example right after loading a save made inside a custom world), so its pads cannot be
-- relied on. Slot positions are fixed in slots.lua, so the exit point of a slot is computed from those numbers instead.
local function portal_room_exit()
    local slot = (state.entries[1] and state.entries[1].slot) or Slots.byId["A-3"]
    if not slot then return nil end
    local ok, x, y, z, yaw = pcall(function()
        local loc, yw = Slots.pose(slot)
        local rad = math.rad(yw)
        return loc.X + math.cos(rad) * EXIT_FORWARD, loc.Y + math.sin(rad) * EXIT_FORWARD, loc.Z + EXIT_UP, yw
    end)
    if ok then return { X = x, Y = y, Z = z }, yaw end
    return nil
end

local function send_player(pawn, loc, yaw)
    pcall(function() pawn.CharacterMovement:StopMovementImmediately() end)          -- no leftover fall speed
    local ok = pcall(function() return pawn:K2_TeleportTo(loc, { Pitch = 0.0, Yaw = yaw or 0.0, Roll = 0.0 }) end)
    return ok
end

local function note(msg)       -- rate-limited log line for things that can repeat every tick
    local now = os.clock()
    if now - presence.lastNote > 5 then presence.lastNote = now; log(msg) end
end

-- The game world, from the tracker's own controller (CRD-032): UEHelpers.GetWorld() searches every PlayerController in the object list
-- first, and the tracker asked for it every tick while the player stood in a world that was still loading.
local function world_of(pc)
    if pc then
        local ok, w = pcall(function() return pc:GetWorld() end)
        if ok and w and w:IsValid() then return w end
    end
    return UEHelpers.GetWorld()
end

-- A world counts as ready when the hub says so and its loader is still there (without one that "ready" is from before a map load: see
-- forget_old_map), or when its level is already visible (for example the mods were restarted while the player was standing in it, so the
-- hub's own state is empty). In that case the hub adopts it. On a client (CRD-027) it is only adopted: its arrival pad, zones and portals
-- are the host's.
-- While the player stays in a ready world, the tracker checked its loader with FindAllOf every tick, a walk of the game's whole object
-- list (CRD-032). The loader found is kept with the player controller it was found under; a load or a new map brings a new controller,
-- so the loader is searched for again then (and a loader gone with its map still counts as gone).
local function world_is_ready(def, client, pc)
    local st = worldState[def.id]
    if st and st.status == "ready" then
        -- the loader kept with the controller it was found under (see above); searched for again under a new controller
        local key = pc and obj_key(pc)
        if key and st.loader and st.loaderPc == key and st.loader:IsValid() then return true end
        st.loader, st.loaderPc = nil, nil
        for _, a in ipairs(FindAllOf(def.loaderClass) or {}) do
            if a:IsValid() then st.loader, st.loaderPc = a, key; return true end
        end
        forget_old_map()
    end
    local world = world_of(pc)
    if world and world:IsValid() and loader_present(def) then
        local ls = find_streaming(world, def.level)
        local visible = false
        if ls then pcall(function() visible = ls:IsLevelVisible() end) end
        if visible then
            worldState[def.id] = { status = "ready", tries = 0 }
            apply_world_settings(def)
            if client then
                log("worlds: " .. def.id .. " was already loaded on this machine; adopted (client mode: its pads and zones are the host's)")
                return true
            end
            spawn_arrival_pad(world, def)
            spawn_zones(world, def)
            set_portals_active(def.id, true)
            log("worlds: " .. def.id .. " was already loaded; adopted")
            return true
        end
    end
    return false
end

-- While a world is still loading and the player is standing in its area (a save made inside it was loaded), the player is held in
-- place (no gravity) instead of falling through the missing level, and set back down once the level is there.
local function hold_player(pawn, loc)
    local key = pawn:GetFName():ToString()
    if presence.held and presence.held.key == key then return end
    presence.held = { key = key, X = loc.X, Y = loc.Y, Z = loc.Z + 20 }
    pcall(function() pawn.CharacterMovement:StopMovementImmediately() end)
    pcall(function() pawn.CharacterMovement:SetMovementMode(0, 0) end)       -- MOVE_None: no gravity, no movement
    log("hold: the player is inside a world that is still loading; held in place until it is ready")
end

-- After a save made inside a custom world is loaded, the world is often ready before the hub portals exist: they spawn SPAWN_DELAY_MS after
-- the portal room's own pads appear, and the world's pads (its arrival and exit pads) lead to a hub portal, so for a few seconds they gave the
-- game's "No Exit Found" (10 November: the hold let go at 01:46:12.09, hub_C2 spawned at 01:46:14.71). So when the player is in a ready world
-- whose hub portal is not there, the host spawns the hub portals at once (CRD-028). They are pads at fixed spots and need no portal room.
local function ensure_return_portal(def)
    local want = {}
    for _, e in ipairs(state.entries) do
        if e.world and e.world.id == def.id then want[e.id] = true end
    end
    if next(want) == nil then return end
    for _, t in ipairs(all_pads()) do
        if want[pad_id(t) or ""] then return end
    end
    log("worlds: the player is in " .. def.id .. " but its hub portal is not there yet; spawning the hub portals now")
    spawn_all()
end

local function release_player(pawn)
    local h = presence.held
    presence.held = nil
    if not h then return end
    pcall(function() pawn:K2_TeleportTo({ X = h.X, Y = h.Y, Z = h.Z }, pawn:K2_GetActorRotation()) end)
    pcall(function() pawn.CharacterMovement:SetMovementMode(3, 0) end)       -- MOVE_Falling: lands on the floor and walks again
    log("hold: the world is ready; the player is back on the ground")
end

local function track_tick()
    local pawn, pc = local_pawn()
    if not pc then return end
    if not presence.cleaned then       -- a leftover from before a mod restart: the game's automatic lighting must not stay off
        presence.cleaned = true
        local stuck = false
        pcall(function() stuck = pc.DisableAutomaticFX == true end)
        if stuck then
            pcall(function() pc.DisableAutomaticFX = false; pc:UpdateToNewEnvironmentFX(not is_night(), 1.0) end)
            log("lighting: automatic lighting was left off; switched back on")
        end
    end
    watch_flags(pc)
    local okF, errF = pcall(state.force.tick, pc, pawn)
    if not okF then log("forced completion error: " .. tostring(errF):match("^[^\r\n]*")) end
    if not pawn then return end         -- dead, or between pawns: change nothing until there is a pawn again
    -- a client (CRD-027) keeps the claim and the lighting (its own screen) but never moves its pawn (the server would undo it) or loads a world
    local client = is_client()
    local okL, loc = pcall(function() return pawn:K2_GetActorLocation() end)
    if not okL or not loc then return end
    local here
    for _, def in pairs(worldDefs) do
        local dx, dy = loc.X - def.origin[1], loc.Y - def.origin[2]
        if dx * dx + dy * dy < def.radius * def.radius then here = def; break end
    end
    if not here then
        presence.held = nil
        if presence.inside or presence.claim or presence.lit then
            local id = presence.inside or presence.lit or (presence.claim and presence.claim.id) or "a custom world"
            presence.inside, presence.lightAt = nil, nil
            if presence.lit then
                restore_lighting(pc, "left " .. presence.lit, presence.claim == nil)
                presence.lit = nil
            end
            release_level(pc, "left " .. id)
        else
            -- a level entry of ours left behind by a mod restart: the player is outside every custom world, so give the game its own back
            local now = name_prop(pc, "ActiveLevelFXName")
            if now and now:sub(1, #ROW_PREFIX) == ROW_PREFIX then release_level(pc, "a leftover level entry " .. now .. " was found outside the custom worlds") end
        end
        return
    end
    if world_is_ready(here, client, pc) then
        local justIn = presence.inside ~= here.id
        if presence.held then
            if client then presence.held = nil else release_player(pawn) end
        end
        -- in the same call as the release, so the player cannot reach a pad first; never on a client (the host's portals)
        if justIn and not client then ensure_return_portal(here) end
        if presence.inside ~= here.id then
            -- just arrived (or the mods were restarted while inside)
            presence.inside = here.id
            presence.claimRetryAt, presence.claimTries = nil, 0
            claimQuiet = false
            -- right after a save is loaded the game's level table may not be loaded yet: try again shortly (see below)
            if here.vignette and not claim_level(here, pc) then presence.claimRetryAt, presence.claimTries = os.clock() + CLAIM_RETRY_S, 1 end
            if here.vignette and world_type(here) == "vignette" and flag_is_set(here, pc) == false then
                -- log only, no popup (CRD-052)
                log("vignette: portal sickness in " .. world_title(here) .. " until its proper exit is used")
            end
            -- a `lighting` block goes on top once the game has switched to the world's lighting rows (that takes about a second)
            presence.lightAt = here.lighting and (os.clock() + (presence.claim and 2.0 or 0.0)) or nil
        elseif here.vignette and presence.claimRetryAt then
            if os.clock() >= presence.claimRetryAt then
                local n = presence.claimTries + 1         -- this try's number (the one on arrival was 1)
                claimQuiet = n > CLAIM_TRIES
                local ok = claim_level(here, pc)
                claimQuiet = false
                if ok then
                    presence.claimRetryAt = nil
                    if n > CLAIM_TRIES then log("vignette: " .. here.id .. " was marked as a vignette on try " .. n) end
                else
                    presence.claimRetryAt, presence.claimTries = os.clock() + CLAIM_RETRY_S, n
                    if n % CLAIM_TRIES == 0 then
                        log("vignette: " .. here.id .. " could not be marked as a vignette after " .. n .. " tries; trying again every "
                            .. CLAIM_RETRY_S .. " s while the player is inside")
                    end
                end
            end
        elseif here.vignette then
            keep_claim(here, pc)
        end
        if presence.lightAt and os.clock() >= presence.lightAt and presence.lit ~= here.id then
            presence.lightAt = nil
            apply_lighting(here, pc)
            presence.lit = here.id
        end
        if here.killZ and loc.Z < here.origin[3] + here.killZ and not client then
            local dest, yaw = arrival_exit(here)
            if dest then
                send_player(pawn, dest, yaw)
                note(string.format("rescue: the player fell below z %.0f in %s and was returned to its arrival pad", here.origin[3] + here.killZ, here.id))
            end
        end
        return
    end
    if client then
        -- Only the host's teleport can put this player here, so the host has this world: load it on this machine (the host's loader and level
        -- never reach a client, run 1, 10 November). No hold: the pawn is the server's to move; the level streams in within about a second.
        local st = worldState[here.id]
        local world = world_of(pc)
        if not st and world and world:IsValid() then
            log("client mode: the host's teleport brought this player into " .. here.id .. "'s area; loading it on this machine")
            start_world(world, here)
        elseif st and st.status == "failed" then
            note("client mode: " .. here.id .. " cannot be loaded on this machine (is its pak installed?); this player stands in empty space")
        end
        return
    end
    local st = worldState[here.id]
    if st and st.status == "failed" then
        -- the world cannot load (its pak is missing or broken): do not leave the player in the void
        local wasHeld = presence.held ~= nil
        presence.held = nil
        pcall(function() pawn.CharacterMovement:SetMovementMode(3, 0) end)
        local dest, yaw = portal_room_exit()
        if dest then
            send_player(pawn, dest, yaw)
            note("rescue: " .. here.id .. " could not be loaded; the player was sent back to the portal room" .. (wasHeld and "" or " (they were inside its area)"))
        end
    else
        -- not loaded yet: start loading it now (it does not need the portal room) and hold the player until it is ready
        local world = world_of(pc)
        if not st and world and world:IsValid() then
            log("worlds: the player is inside the area of " .. here.id .. " before it was loaded; loading it now")
            start_world(world, here)
        end
        hold_player(pawn, loc)
    end
end

-- Dying inside a vignette world needs nothing extra: the respawn menu reads the level entry the player is marked as being in, and the
-- world's entry names its arrival pad as the Portal Entrance (see "vignette status" above).

local function start_tracker()
    if Config.tracker == false then log("tracker: switched off in config.lua (tracker = false)") return end
    if presence.running or next(worldDefs) == nil then return end
    presence.running = true
    local gen = (presence.gen or 0) + 1        -- only the newest loop keeps going (see spawn_all)
    presence.gen, presence.lastTick = gen, os.clock()
    local function loop()
        if presence.gen ~= gen then return end
        presence.lastTick = os.clock()
        local ok, err = pcall(track_tick)
        if not ok then note("tracker error: " .. tostring(err):match("^[^\r\n]*")) end
        state.later(TRACK_MS, loop)
    end
    state.later(TRACK_MS, loop)
    log("tracker: watching " .. (function() local n = 0; for _ in pairs(worldDefs) do n = n + 1 end; return n end)() .. " custom world area(s)")
end

-- ---------------------------------------------------------------- Hub Exits (CRD-012): a base-game world's own exits
-- A base-game world's exits lead to the game's return points in the Facility. For exit modes "hub" and "dynamic" (see the top of this file)
-- the hub leaves those pads exactly as the game made them: everyone goes through the game's own teleport (so the pad's story flag and buffs
-- are given as usual), and a moment later a player who should leave to the hub is moved on to the front of the hub portal. AttemptTeleport is
-- told which player used the pad (InPlayer), so this is per player.
-- Why not change the pad's destination instead: the game has already teleported the player when the hook runs, so a destination set then
-- only counts for the NEXT use of that pad, and pads in streamed levels go back to the game's value when they reload (probe 1, 8 November).
-- A world's exits: the known ones below, the world's arrival pad (in some worlds it is also a way out), and any pad within FIND_NEAR_M of the
-- arrival pad whose teleport takes the player more than FIND_FAR_M away (found by distance; the log names it, for the list).
local HUB_EXITS = {                                  -- arrival pad id -> its exits (found in game)
    train_start = { "train_earlyexit", "train_end" },   -- 8 November
    anteverse_a_start = { "anteverse_a_exit" },         -- Far Garden, 9 November
}
local TRUE_EXIT_BUFFS = {   -- arrival pad id -> the buff rows its true exit gives, for manualBuffs (also read from its listed exits when loaded)
    anteverse_a_start = { "Buff_Hygroscopic" },        -- Far Garden: anteverse_a_exit, 9 November (lab pad-use survey)
}
local DEV_KEYS = true       -- the dev keys (NUMPAD 1/2, END, PAUSE); the release builder sets this false and cuts their block: no key ships
local FIND_NEAR_M = 1000    -- a pad this close to a world's arrival pad counts as part of that world (the widest seen: Village Den, ~730 m;
                            -- the Cabin's arrival pad is ~1.7 km from the hub room and ~630 m from Torii's)
local FIND_FAR_M = 1500     -- and a teleport that takes the player this far from the pad counts as leaving the world
local LAND_CHECK_MS = 3000
local MOVED_M = 20          -- the game has teleported the player once they are this far from the exit pad they used
local WAIT_STEPS_MS = { 250, 500, 750 }   -- if not moved yet when the hook runs, look again after these waits (1.5 s in all)
local HOLD_MS = 1000        -- after the move the player is held still this long, so the portal room's floor can stream in
local exitWorld = {}        -- exit pad id -> the arrival pad id of the world it leaves
for dest, pads in pairs(HUB_EXITS) do for _, id in ipairs(pads) do exitWorld[id] = dest end end
local hubExit = { trips = {}, spoof = nil, said = {} }   -- trips[player][arrival id] = the hub portal that player came in by

local function player_key(char)
    if hubExit.spoof then return hubExit.spoof end
    local key = nil
    pcall(function()
        local ps = char.PlayerState
        if ps and ps:IsValid() then key = ps:GetFName():ToString() end
    end)
    if not key then pcall(function() key = char:GetFName():ToString() end) end
    return key or "unknown player"
end

-- the overlap can fire more than once per crossing: say each thing once a second at most
local function say_once(key, msg)
    local now = os.clock()
    if hubExit.said[key] and now - hubExit.said[key] < 1 then return end
    hubExit.said[key] = now
    log(msg)
end

local function metres(a, b)
    local dx, dy, dz = a.X - b.X, a.Y - b.Y, a.Z - b.Z
    return math.sqrt(dx * dx + dy * dy + dz * dz) / 100
end

-- Where the game puts a player who comes out of the hub pad in a slot, from the fixed slot positions (the portal room may not be streamed in).
local function hub_pad_exit(hubId)
    for _, e in ipairs(state.entries) do
        if e.id == hubId then
            local loc, yaw = Slots.pose(e.slot)
            local rad = math.rad(yaw)
            return { X = loc.X + math.cos(rad) * EXIT_FORWARD, Y = loc.Y + math.sin(rad) * EXIT_FORWARD, Z = loc.Z + EXIT_UP }, yaw
        end
    end
    return nil
end

local function check_after_move(char, used, hub, target)
    state.later(LAND_CHECK_MS, function()
        local ok, err = pcall(function()
            if not (char and char:IsValid()) then log("hub exits: check after " .. used .. ": the player is gone") return end
            local m = metres(char:K2_GetActorLocation(), target)
            log(string.format("hub exits: check after %s: the player is %.0f m from the front of %s%s", used, m, hub,
                m < 10 and " (at the hub portal)" or " (NOT at the hub portal: moved away, fell, or the move was undone)"))
        end)
        if not ok then log("hub exits: check failed: " .. tostring(err)) end
    end)
end

-- Move a player who just used a world exit on to a hub portal, once the game's own teleport has put them down.
local function send_to_hub(char, exitPad, used, hub, farM)
    local target, yaw = hub_pad_exit(hub)
    if not target then log("hub exits: " .. hub .. " is not a configured hub portal any more; " .. used .. " works as the game made it") return end
    local start = exitPad:K2_GetActorLocation()
    local t0 = os.clock()
    local function moved() return char:IsValid() and metres(char:K2_GetActorLocation(), start) > (farM or MOVED_M) end
    local function go(when)
        local ok, err = pcall(function()
            local from = char:K2_GetActorLocation()
            send_player(char, target, yaw)
            pcall(function() char.CharacterMovement:SetMovementMode(0, 0) end)      -- MOVE_None: held until the floor is there
            log(string.format("hub exits: %s: the game had moved the player %s; moved on from %.0f, %.0f, %.0f to the front of %s",
                used, when, from.X, from.Y, from.Z, hub))
        end)
        if not ok then log("hub exits: move failed: " .. tostring(err)) return end
        state.later(HOLD_MS, function()
            pcall(function() char.CharacterMovement:SetMovementMode(3, 0) end)      -- MOVE_Falling: lands and walks again
        end)
        check_after_move(char, used, hub, target)
    end
    if moved() then
        state.later(100, function() go("before the hook ran") end)
        return
    end
    local step = 1
    local function again()
        state.later(WAIT_STEPS_MS[step], function()
            local ok, isMoved = pcall(moved)
            if ok and isMoved then go(string.format("%.2f s after the hook", os.clock() - t0)) return end
            step = step + 1
            if step > #WAIT_STEPS_MS then
                log("hub exits: " .. used .. ": the game had not moved the player" .. (farM and " out of the world" or "") .. " after 1.5 s; not moving them")
                return
            end
            again()
        end)
    end
    again()
end

-- Which hub portal a player who just left a world by one of its exits goes to (nil: leave them where the game put them), and the mode.
local function hub_target(world, who)
    local trip = hubExit.trips[who] and hubExit.trips[who][world]
    local e = trip and state.byId[trip]
    if e and (e.exits == "dynamic" or e.exits == "hub") then return trip, e.exits end
    if state.hubMode[world] then return state.hubMode[world], "hub" end
    return nil, (e and e.exits) or (state.acts[world] and "dynamic") or "game"
end

local function find_pad(id)
    for _, t in ipairs(all_pads()) do if pad_id(t) == id then return t end end
    return nil
end

-- Is this pad an exit of a base-game world a hub portal leads to? Returns the world and how that is known ("list", "arrival", "distance").
local function exit_of(pad, mine)
    local w = exitWorld[mine]
    if w and state.dests[w] then return w, "list" end
    if state.dests[mine] and not worldDefs[mine] then return mine, "arrival" end
    local here = nil
    if mine:sub(1, 2) == "H_" then return nil end      -- the game's homes: their way out is their arrival pad, never found by distance
    for world in pairs(state.acts) do                 -- found by distance only for worlds whose exits the hub acts on
        local arrival = find_pad(world)
        if arrival then
            here = here or pad:K2_GetActorLocation()
            if metres(here, arrival:K2_GetActorLocation()) < FIND_NEAR_M then return world, "distance" end
        end
    end
    return nil
end

-- manualBuffs: the buffs the world's true exit gives, given by the manual portal (the game's own call, as its pads make it).
local function true_exit_buffs(world)
    local rows, seen = {}, {}
    local function add(r) if r and r ~= "None" and not seen[r] then seen[r] = true; rows[#rows + 1] = r end end
    for _, r in ipairs(TRUE_EXIT_BUFFS[world] or {}) do add(r) end
    for _, id in ipairs(HUB_EXITS[world] or {}) do
        local t = find_pad(id)
        if t then
            pcall(function() t.BuffsToApplyOnUse:ForEach(function(_, el) add(el:get().RowName:ToString()) end) end)
        end
    end
    return rows
end

local function give_exit_buffs(char, e)
    local rows = true_exit_buffs(e.dest)
    if #rows == 0 then log("hub exits: " .. e.manualId .. ": no true-exit buffs known for " .. e.dest .. "; none given") return end
    for _, r in ipairs(rows) do
        local ok, err = pcall(function() return char.BuffComponent:Server_ApplyBuff({ RowName = FName(r) }, false, 0.0, 0, nil, false) end)
        log("hub exits: " .. e.manualId .. ": true-exit buff " .. r .. (ok and " given" or (" failed: " .. tostring(err))))
    end
end

local function hub_exit_use(pad, char)
    local mine = pad_id(pad)
    if not mine then return end
    local dest = pad.DestinationTeleporterID:ToString()
    local who = player_key(char)
    local first = not hubExit.said[who .. mine] or os.clock() - hubExit.said[who .. mine] >= 1
    local e = state.byId[mine]
    if e then                                                -- a hub portal: remember who came in by which
        if state.dests[e.dest] and not worldDefs[e.dest] then
            local trips = hubExit.trips[who] or {}
            hubExit.trips[who] = trips
            trips[e.dest] = mine
            say_once(who .. mine, string.format("hub exits: %s entered %s through hub portal %s (exits: %s)", who, e.dest, mine, e.exits))
        end
        return
    end
    local m = state.byManual[mine]
    if m then                                                -- a manual portal: the game takes the player back to the hub portal
        say_once(who .. mine, string.format("hub exits: %s used the manual portal of %s, back to %s%s", who, m.dest, m.id,
            m.manualBuffs and " (with the true exit's buffs)" or ""))
        if m.manualBuffs and first and char then give_exit_buffs(char, m) end
        return
    end
    local mh = state.byMhe[mine]
    if mh then                                               -- an MHE on its own: the game takes the player to its hub portal or the failsafe
        say_once(who .. mine, string.format("hub exits: %s used the MHE of %s, to %s", who, mh.world, mh.dest))
        return
    end
    if is_hub_id(mine) or is_hub_id(dest) then return end
    if state.dests[dest] then                                -- the game's way into a world a hub portal leads to
        local trips = hubExit.trips[who]
        if trips and trips[dest] then
            trips[dest] = nil
            say_once(who .. mine, "hub exits: " .. who .. " entered " .. dest .. " the game's way (" .. mine .. ")")
        end
        return
    end
    local world, how = exit_of(pad, mine)
    if not world then return end
    local hub, mode = hub_target(world, who)
    if not hub then
        say_once(who .. mine, string.format("hub exits: %s used %s, an exit of %s (%s): exits %s, the game sends them to %s", who, mine, world, how, mode, dest))
        return
    end
    say_once(who .. mine, string.format("hub exits: %s used %s, an exit of %s (%s): exits %s, the game sends them to %s, then the hub moves them to %s",
        who, mine, world, how, mode, dest, hub))
    if first and char then send_to_hub(char, pad, mine, hub, how == "distance" and FIND_FAR_M or nil) end
end

-- The DLC backstop (CRD-033): whatever a hub pad leads to, a player it puts inside a DLC area is sent straight back, to the front of the hub
-- portal they used (for a manual portal, its hub portal; otherwise the portal room). The game's teleport may land a moment after the hook
-- runs, so the player is looked at a few times (DLC.backstopMs after the use), and left alone once seen outside the areas at the last look.
-- Only the host's hook gets here (on_attempt), and only for the hub's own pads: the game's own pads, its home portals included, are the game's.
function DLC.backstop_target(used)
    local e = state.byId[used] or state.byManual[used]
    if e then
        local loc, yaw = hub_pad_exit(e.id)
        if loc then return loc, yaw end
    end
    return portal_room_exit()
end

function DLC.backstop(char, used)
    local step = 0
    local function look()
        step = step + 1
        state.later(DLC.backstopMs[step] - (DLC.backstopMs[step - 1] or 0), function()
            local ok, err = pcall(function()
                if not (char and char:IsValid()) then return end
                local at = char:K2_GetActorLocation()
                local area = DLC.area_at(at)
                if area then DLC.check_owned("a player landed in " .. area); area = DLC.closed_at(at) end     -- an owner may have left meanwhile
                if not area then
                    if step < #DLC.backstopMs then look() end
                    return
                end
                local target, yaw = DLC.backstop_target(used)
                if not target then log("DLC: " .. player_key(char) .. " landed inside " .. area .. " after " .. used .. ", and there is no hub portal to send them to") return end
                send_player(char, target, yaw)
                pcall(function() char.CharacterMovement:SetMovementMode(0, 0) end)      -- MOVE_None: held until the floor is there
                state.later(HOLD_MS, function()
                    pcall(function() char.CharacterMovement:SetMovementMode(3, 0) end)  -- MOVE_Falling: lands and walks again
                end)
                log(string.format("DLC: %s landed inside %s (%.0f, %.0f, %.0f) after using %s; sent back to the portal room. The hub never leads into a DLC area.",
                    player_key(char), area, at.X, at.Y, at.Z, used))
                local me = local_pawn()
                if me and obj_key(me) == obj_key(char) then show(area .. " is DLC: the Portal Hub doesn't lead there. Use the game's own portal.", MSG_YELLOW) end
            end)
            if not ok then log("DLC backstop failed: " .. tostring(err)) end
        end)
    end
    look()
end

local function on_attempt(self, inPlayer)
    local pad = self:get()
    if is_client() then          -- CRD-027: the host's hub sees every player's pad use; a client's would only fight it. Logged, to learn when it fires.
        local id = pad_id(pad) or "?"
        say_once("client " .. id, "client mode: AttemptTeleport ran on this client (pad " .. id .. "); the host's hub handles it, nothing done here")
        return
    end
    route_return(pad)
    local ok, err = pcall(function()
        local char = nil
        if inPlayer then pcall(function() char = inPlayer:get() end) end
        hub_exit_use(pad, char)
        state.force.arrive(pad, char)       -- CRD-040: a player went into a forced world: look for its zone
        local id = pad_id(pad)
        if char and id and is_hub_id(id) then DLC.backstop(char, id) end
    end)
    if not ok then log("hub exits failed: " .. tostring(err)) end
end

-- The ids RegisterHook returns are kept so the hook can be taken off when this Lua state is unloaded (CRD-032, see unregister_hook below).
local function install_hook()
    if state.hooked then return end
    local ok, pre, post = pcall(RegisterHook, ATTEMPT_FN, on_attempt)
    if ok then
        state.hooked = true
        if type(pre) == "number" and type(post) == "number" then state.hookIds = { pre, post } end
    else
        log("hook failed: " .. tostring(pre))
    end
end

-- Restart All Mods, or restarting this mod alone, closes this Lua state (CRD-032). UE4SS v3.0.1-1212 drops a Blueprint function's hooks
-- only together with the mod that hooked that function first, so if another mod hooked AttemptTeleport before the hub, the hub's callback
-- would stay behind on a closed state and the next pad use would call into it. ModRef.OnUnload runs just before the state is closed, while
-- UE4SS holds back the game thread's Lua callbacks; UnregisterHook on a Blueprint function only marks the callback as gone. (The unload
-- function is a field, not a main-chunk local: the main chunk is near Lua's 200-local limit.)
state.unregister_hook = function()
    if not state.hookIds then return end
    local ids = state.hookIds
    state.hookIds, state.hooked = nil, false
    local ok, err = pcall(UnregisterHook, ATTEMPT_FN, ids[1], ids[2])
    log(ok and ("unloading: AttemptTeleport hook " .. ids[1] .. " unregistered")
        or ("unloading: the AttemptTeleport hook could not be unregistered: " .. tostring(err):match("^[^\r\n]*")))
end

-- MHEs on their own (see the top of this file) and the Failsafe Exit they may lead to. The failsafe is a landing pad only: off (like the
-- game's own return pads, which pads still teleport to) and hidden, placed so that a player arriving there stands at the recorded spot.
local FAILSAFE_ID = ID_PREFIX .. "failsafe"
local FAILSAFE_LIFT = 10    -- the hidden landing pad floats 0.1 m above the recorded floor, so an arrival never ends up in the floor (author, 9 November)
local function mhe_id(world) return ID_PREFIX .. "mhe_" .. world end
local function spawn_failsafe(world, class)
    local spot, yaw, from = nil, nil, "recorded"
    local f = MANUAL_EXITS.failsafe
    local area = type(f) == "table" and DLC.closed_at(f) or nil
    if area then log("MHE: the recorded Failsafe Exit is inside a DLC area (" .. area .. "); using the fallback spot instead") end
    if not area and type(f) == "table" and tonumber(f[1]) and tonumber(f[2]) and tonumber(f[3]) then
        spot, yaw = { X = tonumber(f[1]), Y = tonumber(f[2]), Z = tonumber(f[3]) }, tonumber(f[4]) or 0.0
    else
        local s0, y0 = portal_room_exit()
        if not s0 then log("MHE: no Failsafe Exit recorded and no slot to fall back on; not spawned") return false end
        spot, yaw, from = { X = s0.X, Y = s0.Y, Z = s0.Z - EXIT_UP }, y0,
            (area and "recorded spot refused: " or "not recorded yet: ") .. "in front of the first hub portal"
    end
    local rad = math.rad(yaw)
    local loc = { X = spot.X - math.cos(rad) * EXIT_FORWARD, Y = spot.Y - math.sin(rad) * EXIT_FORWARD, Z = spot.Z + FAILSAFE_LIFT }
    local pad = world:SpawnActor(class, loc, { Pitch = 0.0, Yaw = yaw, Roll = 0.0 })
    if not pad or not pad:IsValid() then log("MHE: could not spawn the Failsafe Exit") return false end
    pad.MyTeleporterID = FName(FAILSAFE_ID)
    pad.DestinationTeleporterID = FName("None")
    pad.IsTeleporterActive = false
    pcall(function() pad:OnRep_IsTeleporterActive() end)
    local hidden = pcall(function() pad:SetActorHiddenInGame(true) end)
    log(string.format("MHE: Failsafe Exit (%s) at %.0f, %.0f, %.0f facing %.0f, hidden: %s", from, spot.X, spot.Y, spot.Z, yaw, tostring(hidden)))
    return true
end

local function spawn_mhes(world, class)
    local off = type(Config.mhe) == "table" and Config.mhe or {}
    local first, mode4 = {}, {}             -- first[world] = the first hub portal's entry: the MHE leads to it and takes its design (CRD-044)
    for _, e in ipairs(state.entries) do
        if e.exits == "manual" then mode4[e.dest] = true elseif not first[e.dest] then first[e.dest] = e end
    end
    local byMhe, needFailsafe, n = {}, false, 0
    for w, m in pairs(MANUAL_EXITS) do
        local area = type(m) == "table" and DLC.closed_at(m) or nil
        if w ~= "failsafe" and ((DLC.name(w) and not DLC.open(DLC.area_of_name(w))) or area) then     -- CRD-033: no hub pad inside a closed DLC area
            log("MHE: " .. tostring(w) .. (area and (" stands inside a DLC area (" .. area .. ")") or " is a DLC area") .. "; the hub places no pad there, not spawned")
        elseif w ~= "failsafe" and type(m) == "table" and tonumber(m[1]) and tonumber(m[2]) and tonumber(m[3]) and off[w] ~= false
                and not mode4[w] and not worldDefs[w] then
            local home = type(w) == "string" and w:match("^H_(.+)_Start$")     -- the game's homes have their own hub-room portal
            local parent = first[w]
            local dest = (parent and parent.id) or (home and ("H_" .. home .. "_Entrance")) or FAILSAFE_ID
            local pad = world:SpawnActor(class, { X = tonumber(m[1]), Y = tonumber(m[2]), Z = tonumber(m[3]) }, { Pitch = 0.0, Yaw = tonumber(m[4]) or 0.0, Roll = 0.0 })
            if pad and pad:IsValid() then
                pad.MyTeleporterID = FName(mhe_id(w))
                pad.DestinationTeleporterID = FName(dest)
                pad.IsTeleporterActive = true
                pcall(function() pad:OnRep_IsTeleporterActive() end)
                Designs.apply(pad, parent and parent.style, true)     -- the parent portal's design, height and scale (LuciDin's MHE rule)
                if parent then apply_light(pad, parent) end
                byMhe[mhe_id(w)] = { world = w, dest = dest }
                needFailsafe = needFailsafe or dest == FAILSAFE_ID
                n = n + 1
                log(string.format("MHE: %s at %.0f, %.0f, %.0f leads to %s%s", w, tonumber(m[1]), tonumber(m[2]), tonumber(m[3]), dest,
                    dest == FAILSAFE_ID and " (no hub portal to this world: the Failsafe Exit)" or ""))
            else
                log("MHE: could not spawn the MHE of " .. w)
            end
        elseif w ~= "failsafe" and off[w] == false then
            log("MHE: " .. w .. " is switched off in config.lua (mhe)")
        end
    end
    state.byMhe = byMhe
    if needFailsafe then spawn_failsafe(world, class) end
    return n
end

-- ---------------------------------------------------------------- client mode: what a joining player's hub still does (see "client mode" above)
-- The host's portals in the room: by ID (hub_A3 ...) or, if their ID has not come through, by standing where a slot's pad stands.
local SLOT_BY_PAD = {}
for _, s in ipairs(Slots.list) do
    if not s.base then SLOT_BY_PAD[ID_PREFIX .. (s.id:gsub("-", ""))] = s end
end
local SLOT_NEAR = 50                -- units: a pad this close to a slot's pad position stands in that slot
local CLIENT_REFRESH_MS = 1000      -- after a teleporter arrives from the host, look again this much later (its ID comes with it)
local client = { watching = false, pending = false, pendingAt = 0, styled = {}, line = nil, gen = 0 }

local function slot_of_pad(t, id)
    if id and SLOT_BY_PAD[id] then return SLOT_BY_PAD[id] end
    if id and id ~= "" and id ~= "None" then return nil end
    local ok, l = pcall(function() return t:K2_GetActorLocation() end)
    if not (ok and l) then return nil end
    for _, s in ipairs(Slots.list) do
        if not s.base then
            local p = Slots.pose(s)
            local dx, dy, dz = l.X - p.X, l.Y - p.Y, l.Z - p.Z
            if dx * dx + dy * dy + dz * dz < SLOT_NEAR * SLOT_NEAR then return s end
        end
    end
    return nil
end

-- This player's own look and light, on a host portal whose slot this player's config also fills with a portal to the same place. Once per
-- pad (the light's brightness is a multiplier). Look and light are settings of the pad's own components on this machine: never sent anywhere.
local function style_host_pad(t, slot)
    local okN, name = pcall(function() return t:GetFName():ToString() end)
    local key = (okN and type(name) == "string") and name or (slot.id .. " " .. tostring(t))
    if client.styled[key] then return end
    client.styled[key] = true
    local e = nil
    for _, x in ipairs(state.entries) do if x.slot == slot then e = x end end
    if not e then return end
    local dest = nil
    pcall(function() dest = t.DestinationTeleporterID:ToString() end)
    local mine = e.manualId or e.dest
    if not dest or dest == "" or dest == "None" then
        log("client mode: the host's portal in " .. slot.id .. " shows no destination here; your look for it is not applied")
        return
    end
    if dest ~= mine then
        log("client mode: the host's portal in " .. slot.id .. " leads to " .. dest .. " (yours: " .. mine .. "); your look for it is not applied")
        return
    end
    Designs.apply(t, e.style)
    apply_light(t, e)
    log("client mode: your look for " .. slot.id .. " ('" .. e.name .. "') is on the host's portal there")
end

-- The hum volume (this player's own humMode) on every hub-room pad here: the game's 3 entrances and the host's portals, counted as they are.
local function client_refresh()
    local seen, count, pads = {}, 0, {}
    for _, t in ipairs(all_pads()) do
        local id = pad_id(t)
        local slot = slot_of_pad(t, id)
        if slot then
            if not seen[slot.id] then seen[slot.id] = true; count = count + 1 end
            pads[#pads + 1] = { t = t, slot = slot }
        elseif id and Slots.baseEntrances[id] then
            pads[#pads + 1] = { t = t }
        end
    end
    local mult, touched = hum_multiplier(count), 0
    for _, p in ipairs(pads) do
        pcall(function()
            local h = p.t.PortalHumLoop
            if h and h:IsValid() then h:SetVolumeMultiplier(mult); touched = touched + 1 end
        end)
    end
    for _, p in ipairs(pads) do
        if p.slot then pcall(style_host_pad, p.t, p.slot) end
    end
    -- Custom worlds, loaded ahead of time by a guess: the host's portals reach a client without their IDs or destinations (run 1), so where
    -- the host has a portal in a slot that this player's config fills with a custom world, that world is loaded here. Right when both configs
    -- give the slot the same world; when wrong, a world loads that nothing leads to. (The tracker also loads a world on arrival.)
    local world = UEHelpers.GetWorld()
    for _, e in ipairs(state.entries) do
        if e.world and seen[e.slot.id] and not worldState[e.world.id] and world and world:IsValid() then
            log("client mode: the host has a portal in " .. e.slot.id .. ", where your config puts " .. e.world.id .. "; loading it on this machine ahead of time")
            start_world(world, e.world)
        end
    end
    local line = string.format("client mode: hum volume (%s) x%.3f on %d hub pad(s) (%d portal(s) from the host)", HUM_MODE, mult, touched, count)
    if line ~= client.line then client.line = line; log(line) end
    return count
end

-- Hub portals reach a client whenever the host spawns them or the player comes near them (and they are new objects each time), so every new
-- teleporter means one more look a moment later. Registered once, the first time this machine is a client; does nothing while it hosts.
local function watch_client_pads()
    if client.watching then return end
    client.watching = true
    NotifyOnNewObject(TELEPORTER_CLASS, function()
        if client.pending and os.clock() - client.pendingAt < STALE_S then return end     -- one look per burst (a dropped timer is replaced)
        client.pending, client.pendingAt = true, os.clock()
        client.gen = client.gen + 1
        local gen = client.gen
        state.later(CLIENT_REFRESH_MS, function()
            if gen ~= client.gen then return end
            client.pending = false
            local ok, err = pcall(function() if is_client() then client_refresh() end end)
            if not ok then log("client mode: refresh failed: " .. tostring(err):match("^[^\r\n]*")) end
        end)
    end)
    log("client mode: watching for hub portals that arrive from the host")
end

local ROLE_TRIES = 10       -- no player controller yet when the portals are due: look again every second this many times, then act as host
local roleTries = 0
local schedule_spawn        -- (below)

spawn_all = function()
    log("spawn_all: starting")
    local world = UEHelpers.GetWorld()
    if not world or not world:IsValid() then log("no world yet") return end
    local class = StaticFindObject(TELEPORTER_CLASS)
    if not class or not class:IsValid() then log("teleporter class not found") return end
    if CLIENT_MODE then
        local role = net_role()
        if role == nil and roleTries < ROLE_TRIES then
            roleTries = roleTries + 1
            log("client mode: no player controller yet, so host or client is not known; looking again in 1 s (" .. roleTries .. "/" .. ROLE_TRIES .. ")")
            schedule_spawn(1000)
            return
        end
        if role == nil then log("client mode: still no player controller; acting as host") end
        roleTries = 0
        if role == "client" then
            log("client mode: this player joined someone else's game; the host's hub runs the portals, exits and worlds (clientMode = false turns this off)")
            install_hook()               -- inert on a client: it only logs that AttemptTeleport ran here
            Designs.said = {}
            if Designs.load() then log("designs.lua changed; reading the portals again"); resolve_config() end     -- this player's own designs
            pcall(Designs.player_height, local_pawn())
            forget_old_map()
            if presence.running and os.clock() - (presence.lastTick or 0) > STALE_S then
                log("tracker: it stopped running (a dropped timer); starting it again")
                presence.running = false
                start_tracker()
            end
            watch_client_pads()
            client.line = nil            -- the hum line is logged once per load (after that only when it changes)
            client_refresh()
            return
        end
    end
    destroy_hub_pads()
    state.spawns = (state.spawns or 0) + 1        -- a spawn that was scheduled before this one is not needed (see schedule_spawn)
    install_hook()
    local mheChanged, mheCount = load_manual_exits()
    Designs.said = {}
    Designs.face_reset()                                     -- CRD-048: the MHEs are spawned again below
    local designsChanged, designCount = Designs.load()       -- CRD-044: editor designs apply at the next spawn (ph_reload)
    local before = DLC.checked and (tostring(DLC.owned["Stone Garden"]) .. tostring(DLC.owned.Torii)) or nil
    DLC.check_owned("the portals spawn")          -- CRD-033: DLC destinations are allowed only where this session owns the DLC
    local dlcChanged = before ~= (tostring(DLC.owned["Stone Garden"]) .. tostring(DLC.owned.Torii))
    if mheChanged or dlcChanged or designsChanged then
        log((mheChanged and ("manual_exits.lua changed (" .. mheCount .. " MHE(s))") or designsChanged and ("designs.lua changed (" .. designCount .. " design(s))")
            or "DLC ownership known or changed") .. "; reading the portals again")
        resolve_config()
    end
    pcall(Designs.player_height, local_pawn())
    forget_old_map()        -- before the portals spawn: a portal to a world of the old map must start off
    if presence.running and os.clock() - (presence.lastTick or 0) > STALE_S then
        log("tracker: it stopped running (a dropped timer); starting it again")
        presence.running = false
        start_tracker()
    end
    local added = 0
    local spots = DLC.pad_spots()
    for _, e in ipairs(state.entries) do
        if spawn_entry(world, class, e, spots) then added = added + 1 end
    end
    apply_hum(added)
    spawn_mhes(world, class)
    Designs.face_start(local_pawn)                           -- CRD-048: MHEs that turn face the player (none: nothing runs)
    ensure_worlds(world)
    log(added .. " of " .. #state.entries .. " configured portal(s) spawned")
end

schedule_spawn = function(delay_ms)
    if state.pending then return end
    state.pending = true
    local before = state.spawns or 0
    state.later(delay_ms, function()
        state.pending = false
        -- the hub portals were spawned while this one waited (the tracker, CRD-028, or a dev build's NUMPAD 1): spawning again would only replace them
        if (state.spawns or 0) ~= before then log("the hub portals were spawned in the meantime; not spawning them again") return end
        spawn_all()
    end)
end

resolve_worlds()
resolve_config()
if CONFIG_MISSING then log("no config.lua yet, so no hub portals: the config editor creates it on its first save (then restart the game)") end
if CONFIG_FROM == "config.example.lua" then
    log("no config.lua yet: using config.example.lua (as shipped it adds no portals; copy it to config.lua and edit it, or save once in the config editor)")
end
log(#state.entries .. " portal(s) configured, " .. Designs.count .. " saved design(s) in designs.lua")
log(CLIENT_MODE and "client mode: on (in someone else's game this hub stands down; clientMode = false in config.lua turns it off)"
    or "client mode: OFF (clientMode = false in config.lua): in someone else's game this hub also spawns its own portals")
start_tracker()

-- Spawn whenever the hub room's own portals appear (world load), and now if the world is already up.
-- The callback returns nothing on purpose: a NotifyOnNewObject callback that returns true is removed, and with it, in UE4SS v3.0.1-1212, the
-- reference that may be keeping this mod's shared hook thread alive (CRD-032).
NotifyOnNewObject(HOMEWORLD_CLASS, function() log("a Homeworld pad appeared; spawning the hub portals shortly"); schedule_spawn(SPAWN_DELAY_MS) end)
-- On Restart All Mods this file runs on UE4SS's own thread while the game runs, so the object search waits for the game thread (CRD-032).
ExecuteInGameThread(function()
    local existing = FindFirstOf("BP_Teleporter_HomeWorld_C")
    if existing and existing:IsValid() then
        log("the portal room is already loaded; spawning the hub portals")
        schedule_spawn(500)
    else
        log("the portal room is not loaded yet; the hub portals will spawn when you get near it (or type ph_reload in the game's console)")
    end
end)

-- ModRef.OnUnload (UE4SS 3.x) is called just before Restart All Mods closes this Lua state; older builds without it ignore the field.
if not pcall(function() ModRef.OnUnload = state.unregister_hook end) then log("unload callback not available in this UE4SS; the hook stays until the game restarts") end

-- Respawn / remove the hub portals: the console commands ph_reload / ph_unload (shipped) and the dev keys NUMPAD 1 / 2 (dev builds only).
-- Fields of state, not locals: the main chunk is at Lua's limit of 200 locals.
function state.hub_reload(by) log(by .. ": respawning the hub portals"); spawn_all() end
function state.hub_unload(by)
    if is_client() then log("client mode: " .. by .. " does nothing here; the portals are the host's") return end
    log("removed " .. destroy_hub_pads() .. " pad(s)")
    apply_hum(0)
end

-- Console commands (LuciDin, 6 Dec, CRD-061), typed in the game's console (UE4SS's stock console enabler opens it): ph_reload respawns the
-- configured portals, reading manual_exits.lua and designs.lua again; ph_unload removes the hub portals until ph_reload or the next load
-- (host only). The work runs on the game thread; the console gets one line back. Registered in a pcall: a UE4SS without console commands,
-- or a failing registration, is only logged and the hub runs on.
-- Host only, always (LuciDin, 6 Dec: "making sure these are host only is paramount"): the commands act only where this machine's own
-- controller has authority (a solo game counts), read from the controller itself, so clientMode = false does not open them to a client;
-- no player yet counts as not the host. Checked when typed (for the console's answer) and again on the game thread before acting.
-- Fails closed (DISP-10): net_role() counts an unreadable controller as the host for the rest of the hub; the commands do not. Host only
-- when HasAuthority() reads true, or (without it) GetLocalRole() reads ROLE_AUTHORITY; "client" when either reads otherwise; "unknown"
-- when neither can be read; nil with no player controller.
function state.strict_role()
    local okP, _, pc = pcall(local_pawn)
    if not (okP and pc) then return nil end
    local ok, a = pcall(function() return pc:HasAuthority() end)
    if ok and type(a) == "boolean" then return a and "host" or "client" end
    local okR, r = pcall(function() return pc:GetLocalRole() end)
    if okR and type(r) == "number" then return (r == ROLE_AUTHORITY) and "host" or "client" end
    return "unknown"
end
function state.add_command(name, fn, said)        -- a function, so its locals stay out of the main chunk's
    local ok, err = pcall(RegisterConsoleCommandHandler, name, function(_, _, ar)
        local role = state.strict_role()
        local reply = role == "host" and said           -- the two refusals in LuciDin's words (6 Dec)
            or role == "client" and "UNAUTHORIZED! You are not the licensed Portal Hub Operator for this session!"
            or role == "unknown" and "ERR - Credentials could not be verified! Your request for Portal Hub Operator access has been denied!"
            or ("no player yet, so " .. name .. " does nothing: load a game first")
        if ar then pcall(function() ar:Log("[PortalHub] " .. reply) end) end
        if role ~= "host" then log(name .. ": " .. reply) return true end
        ExecuteInGameThread(function()
            local now = state.strict_role()
            if now ~= "host" then log(name .. ": not the host now (" .. tostring(now or "no player") .. "); nothing done") return end
            fn(name)
        end)
        return true
    end)
    if not ok then log("console command " .. name .. " is not available in this UE4SS: " .. tostring(err)) end
end
state.add_command("ph_reload", state.hub_reload, "respawning the hub portals (manual_exits.lua and designs.lua read again)")
state.add_command("ph_unload", state.hub_unload, "removing the hub portals (in someone else's game this does nothing: they are the host's)")

-- Every key bind lives in this block: the release builder cuts it whole and refuses a packaged hub with any key bind left (CRD-061:
-- dev keys never ship). Players use the console commands above, or restart the game.
if DEV_KEYS then
    RegisterKeyBind(Key.NUM_ONE, function() ExecuteInGameThread(function() state.hub_reload("NUMPAD 1") end) end)
    RegisterKeyBind(Key.NUM_TWO, function() ExecuteInGameThread(function() state.hub_unload("NUMPAD 2") end) end)
    RegisterKeyBind(Key.END, function()
        ExecuteInGameThread(function()
            hubExit.spoof = (not hubExit.spoof) and "Player 2 (pretend)" or nil
            show(hubExit.spoof and "Hub Exits test: you now count as Player 2" or "Hub Exits test: you are yourself again")
        end)
    end)
    -- PAUSE: DLC guard test (CRD-033; dev only, this whole block is cut from the packaged hub). Four presses, in a cycle:
    --   1  "pretend not owned" on (the hub treats both DLCs as not owned, the portals respawn), a self-check in the log (where the game's own
    --      pads stand against the DLC boxes, the name rules, and the game's real ownership answer), and a test pad 3 m ahead into Stone Garden
    --   2  the same, with the test pad into Torii
    --   3  "pretend" off (the real answer again, the portals respawn), the test pad into Stone Garden
    --   4  the test pad is removed
    -- The pad stands in for a route the guards missed (its name skips the name rule). Walking in, the game takes the player into the area;
    -- on 1 and 2 the backstop must send them straight back to the portal room with an on-screen line, on 3 an owner stays (a player without
    -- the DLC is sent back). Pause is free in the game (no default binding).
    local dlcTest = { step = 0, targets = { { "H_Garden_Start", "Stone Garden" }, { "H_Japan_Start", "Torii" }, { "H_Garden_Start", "Stone Garden" } } }
    RegisterKeyBind(Key.PAUSE, function()
        ExecuteInGameThread(function()
            local ok, err = pcall(function()
                if is_client() then log("DLC test: host only") return end
                dlcTest.step = dlcTest.step % 4 + 1
                local pretend = dlcTest.step <= 2
                if pretend ~= DLC.pretend or dlcTest.step == 1 then
                    DLC.pretend = pretend
                    log("DLC test: pretend not owned " .. (pretend and "ON" or "OFF") .. "; respawning the portals")
                    spawn_all()
                end
                local pass, fail = 0, 0
                local function expect(what, got, want)
                    if got == want then pass = pass + 1 else fail = fail + 1 end
                    log(string.format("DLC test: %s %s: %s (expected %s)", got == want and "PASS" or "FAIL", what, tostring(got), tostring(want)))
                end
                local want = { H_Garden_Start = "Stone Garden", H_Japan_Start = "Torii", H_Garden_Entrance = false, H_Japan_Entrance = false,
                    H_Cabin_Start = false, H_Cabin_Entrance = false, train_start = false }     -- (no player-built pads: their IDs differ per save)
                local seen = {}
                for _, t in ipairs(all_pads()) do
                    local id = pad_id(t)
                    if id and want[id] ~= nil and not seen[id] then
                        seen[id] = true
                        local okL, l = pcall(function() return t:K2_GetActorLocation() end)
                        if okL and l then expect("pad " .. id .. string.format(" at %.0f, %.0f, %.0f", l.X, l.Y, l.Z), DLC.area_at(l) or false, want[id]) end
                    end
                end
                for id in pairs(want) do if not seen[id] then log("DLC test: (pad " .. id .. " is not loaded here, skipped)") end end
                for _, c in ipairs({ { "H_Garden_Pond", true }, { "h_JAPAN_start", true }, { "hub_mhe_train_start", false }, { "train_start", false } }) do
                    expect("name rule DLC.name('" .. c[1] .. "')", DLC.name(c[1]), c[2])
                end
                expect("name rule DLC.hub_name('HUB_mhe_x')", DLC.hub_name("HUB_mhe_x"), true)
                expect("name rule DLC.names_map('/Game/Mods/Th_Gardens/L')", DLC.names_map("/Game/Mods/Th_Gardens/L"), false)
                log(string.format("DLC test: self-check: %d PASS, %d FAIL", pass, fail))
                for area, row in pairs(DLC.rows) do      -- the game's real answer (HasServerGameEntitlement), whatever "pretend" says
                    local real = DLC.read_owned(area)
                    log(string.format("DLC test: the game says %s (%s) is %s; the hub treats it as %s", area, row,
                        real == nil and "not readable" or (real and "owned" or "not owned"), DLC.open(area) and "owned" or "not owned"))
                end
                for _, t in ipairs(all_pads()) do
                    if pad_id(t) == "hub_dlctest" then pcall(function() t:K2_DestroyActor() end) end
                end
                local target = dlcTest.targets[dlcTest.step]
                if not target then show("DLC test: test pad removed; pretend is off") return end
                local pawn = local_pawn()
                local world = UEHelpers.GetWorld()
                local class = StaticFindObject(TELEPORTER_CLASS)
                if not (pawn and world and world:IsValid() and class and class:IsValid()) then log("DLC test: no player, world or pad class yet") return end
                local l, f, r = pawn:K2_GetActorLocation(), pawn:GetActorForwardVector(), pawn:K2_GetActorRotation()
                local at = { X = l.X + f.X * 300, Y = l.Y + f.Y * 300, Z = l.Z - 90 }      -- 3 m ahead, about at the feet
                local pad = world:SpawnActor(class, at, { Pitch = 0.0, Yaw = r.Yaw + 180, Roll = 0.0 })
                if not (pad and pad:IsValid()) then log("DLC test: could not spawn the test pad") return end
                pad.MyTeleporterID = FName("hub_dlctest")
                pad.DestinationTeleporterID = FName(target[1])
                pad.IsTeleporterActive = true
                pcall(function() pad:OnRep_IsTeleporterActive() end)
                apply_design(pad, DEFAULT_DESIGN)
                local open = DLC.open(target[2])
                log(string.format("DLC test: test pad hub_dlctest at %.0f, %.0f, %.0f leads into %s (%s); %s", at.X, at.Y, at.Z, target[2], target[1],
                    open and "owned: walk in and you should stay" or "not owned: walk in and the backstop should send you back"))
                show("DLC test: the pad ahead leads into " .. target[2] .. (open and " (owned). Walk in; you should stay." or
                    " (treated as not owned). Walk in; you should come straight back."))
            end)
            if not ok then log("DLC test failed: " .. tostring(err)) end
        end)
    end)
end
log("loaded - console commands: ph_reload respawns the portals, ph_unload removes them" .. (DEV_KEYS and "; dev keys: NUMPAD 1 / 2 the "
    .. "same, END pretend to be Player 2 (Hub Exits test), PAUSE DLC guard test" or ""))
