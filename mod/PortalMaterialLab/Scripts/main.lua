-- PortalMaterialLab: the project's read-only survey lab. It never changes the game; it only logs what it finds, so features can be
-- designed from facts. (It started as a material-swap experiment, hence the name; those experiments are finished and were removed, they
-- are in the git history.) Keys, all read-only:
--   NUMPAD 4        sky domes: dome meshes, their materials and parameters, and the sky Blueprint actors
--   NUMPAD 5        hazards: water / pain-causing volumes, hazard-style classes, underwater and damage data tables
--   NUMPAD 6        NPCs: NPC, creature and spawner classes, plus the settings of one spawner and one NPC
--   HOME            the player's lighting state: the controller's FX rows, the real light values, and the DT_LevelFX row names
--   NUMPAD 0        lighting rows: every row of DT_LevelFX with its main values;  NUMPAD * / NUMPAD / step through them in game,
--                   NUMPAD . gives the lighting back (the only keys besides NUMPAD 3 that change anything, and only the lighting)
--   NUMPAD -        Leyak director: required story flag, CanSpawn, cooldown, active Leyak, each Leyak's distance (read-only); F4 forces a spawn
--   F5              no-clip on / off (changes the player: capsule passes through walls but keeps overlaps for level streaming, flying)
--   F7              infinite health on / off (changes the player: sets its own Invincible flag, checked again every 2 s while on, so a
--                   new character after a load gets it too; no hook). For recording MHEs in dangerous worlds (CRD-031).
--   F9              take portal sickness off this player (CRD-040 survey; one game call per press, logged; changes the player)
--   F2              save the player's position (world and world-relative, for ArriveSpot / ExitSpot) to the log and saved_positions.txt
--   INSERT          Hub Exit preview and MHE: put a portal at the last F2 spot that leads to the last hub-room portal used, and save that spot
--                   as the Manual Hub Exit (MHE) of the world it is in, in the HUB's manual_exits.lua; a hub portal in exit mode "manual" to that
--                   world is linked to the preview at once, and the hub uses the MHE after NUMPAD 1 (or a mods restart). Press again
--                   with no new F2 spot to remove the preview (the MHE stays). In the portal room it records the Failsafe Exit instead. Changes the game: spawns one pad, id hub_exit_preview, which the
--                   hub's NUMPAD 1 / 2 also remove; writes the hub's manual_exits.lua.
--   PAGE UP         flags and row registry: flags in this save, hub rows in DT_WorldFlags and DT_Levels, BaseTables, zones, pads (read-only)
--   PAGE DOWN       the same questions asked through native calls not used elsewhere (flag library, HasWorldFlag handle forms; on their own key)
--   /  SCROLL LOCK  U  .  ,  L   portal looks (CRD-039), on the pad nearest the player: / look survey (read-only); SCROLL LOCK makes a
--                   dynamic material instance of the ring (U puts it on non-window looks), . cycles its colour, , cycles its picture (cube map), L cycles an overlay look with
--                   only some parts on (O / P move it up / down, M / N scale it). Visual only, on this machine, nothing saved (hub NUMPAD 1 respawns hub pads; a reload resets the game's)
--                   [ effects mode (CRD-055): L / Shift + L put one effect of a game look (vines, ivy, petals, sparks, smoke ...) on the
--                   nearest pad, a Designer portal: the overlay calls above, nothing new
--   ;               look heights (CRD-041): the next of the 32 looks on the nearest pad, at that look's height; O / P then set the current
--                   look's height by 10 cm, Shift + O / P by 1 cm (kept per look; starting heights from portal-heights.csv next to
--                   the lab if present). Logs one LOOK HEIGHT line per change for tools/dev/portal_heights_from_log.py
--   (no key)        every pad use is logged by a passive hook on AttemptTeleport: which pad, where it leads, which flag and buffs it gives
-- Keys stay clear of the game's own bindings: F1 is its player list, F10 its HUD toggle, + its pager (NUMPAD 1 and 2 belong to PortalHub, F6 to PortalLogger; F7, F8 and F9 are unbound in the game's input config). Note: Shift + a numpad digit does not work,
-- because with Num Lock on Shift turns the digit into Home / arrow keys.
-- Rule: every object is checked with IsValid() before anything is called on it (a call on an invalid object crashes the game).


local function log(msg) print("[MaterialLab] " .. msg .. "\n") end
-- Delays run on the game thread (CRD-032): ExecuteWithDelay's callback runs on UE4SS's async thread in this mod's Lua state, unlocked
-- against the game thread's callbacks. ExecuteInGameThreadWithDelay (UE4SS 1.25.0) avoids that; an older UE4SS gets the old pair.
local function later(ms, fn)
    ms = math.floor(ms)
    if ExecuteInGameThreadWithDelay then ExecuteInGameThreadWithDelay(ms, fn) else ExecuteWithDelay(ms, function() ExecuteInGameThread(fn) end) end
end

local function short(path) return (path:gsub("^.*/", ""):gsub("%..*$", "")) end

local function pad_id(t)
    local ok, id = pcall(function() return t.MyTeleporterID:ToString() end)
    if ok then return id end
    return nil
end

local function class_of(obj)
    if not (obj and obj:IsValid()) then return "?" end
    local cls = obj:GetClass()
    if not (cls and cls:IsValid()) then return "?" end
    return cls:GetFName():ToString()
end

local function lower_has(s, words)
    s = s:lower()
    for _, w in ipairs(words) do if s:find(w, 1, true) then return true end end
    return false
end

local function loc_text(actor)
    local ok, t = pcall(function() local l = actor:K2_GetActorLocation(); return string.format("%.0f, %.0f, %.0f", l.X, l.Y, l.Z) end)
    return ok and t or "?"
end

local function rot_text(actor)
    local ok, t = pcall(function() local r = actor:K2_GetActorRotation(); return string.format("pitch %.1f yaw %.1f roll %.1f", r.Pitch, r.Yaw, r.Roll) end)
    return ok and t or "?"
end

-- Logs the readable simple settings (numbers, booleans, names) of an object, up to a limit.

local function dump_settings(obj, label, limit)
    if not (obj and obj:IsValid()) then return end
    local cls = obj:GetClass()
    if not (cls and cls:IsValid()) then return end
    log("    settings of " .. label .. ":")
    local n = 0
    pcall(function()
        cls:ForEachProperty(function(prop)
            if n >= limit then return end
            local name = prop:GetFName():ToString()
            local ok, v = pcall(function() return obj[name] end)
            if not ok then return end
            local t, shown = type(v), nil
            if t == "number" or t == "boolean" or t == "string" then shown = tostring(v)
            elseif t == "userdata" then
                local ok2, s = pcall(function() if v.GetFullName then return nil end; return v:ToString() end)
                if ok2 and type(s) == "string" then shown = s end
            end
            if shown then n = n + 1; log(string.format("      %-36s %s", name, shown)) end
        end)
    end)
    if n == 0 then log("      (no readable simple settings)") end
end

local FX_TABLE = "/Game/Blueprints/DataTables/Environment/DT_LevelFX.DT_LevelFX"
-- the lighting row struct's known homes, used only when DT_LevelFX.RowStruct cannot be read: native since game update v1.5.0
-- (27 October 2026), a Blueprint struct before it
local FX_STRUCTS = { "/Script/AbioticFactor.LevelFXData", "/Game/Blueprints/Data/LevelFXData_Struct.LevelFXData_Struct" }

local function valid(o)
    local ok, v = pcall(function() return o ~= nil and o:IsValid() end)
    return ok and v == true
end

-- A data table's row struct: the table's own RowStruct first (survives the struct moving again), then the known paths.
-- Returns the struct and where it came from.
local function row_struct(tablePath, knownPaths)
    local dt = StaticFindObject(tablePath)
    if valid(dt) then
        local ok, s = pcall(function() return dt.RowStruct end)
        if ok and valid(s) then return s, "RowStruct" end
    end
    for _, p in ipairs(knownPaths) do
        local s = StaticFindObject(p)
        if valid(s) then return s, p end
    end
    return nil, "not found"
end

local function struct_text(st, from)
    if not st then return "none (" .. from .. ")" end
    local ok, n = pcall(function() return st:GetFullName() end)
    return ((ok and type(n) == "string") and n or "?") .. " (from " .. from .. ")"
end

local function fx_struct() return row_struct(FX_TABLE, FX_STRUCTS) end

-- A row handle property such as the controller's Day_FX_Row (a LevelFXRowHandle struct since v1.5.0): the row name inside it.
local function handle_name(obj, prop)
    local ok, v = pcall(function() return obj[prop].RowName:ToString() end)
    if ok and type(v) == "string" then return v end
    ok, v = pcall(function() return obj[prop]:ToString() end)
    if ok and type(v) == "string" then return v end
    return nil
end

local function value_text(v)
    local t = type(v)
    if t == "number" or t == "boolean" or t == "string" then return tostring(v) end
    if t == "nil" then return "nil" end
    local out
    pcall(function()
        if v.R ~= nil and v.G ~= nil and v.B ~= nil then out = string.format("(%.3f, %.3f, %.3f, %.3f)", v.R, v.G, v.B, v.A or 1)
        elseif v.Pitch ~= nil then out = string.format("(pitch %.1f, yaw %.1f, roll %.1f)", v.Pitch, v.Yaw, v.Roll) end
    end)
    if out then return out end
    pcall(function() if not v.GetFullName then out = v:ToString() end end)
    return out or "<object>"
end

local function short_field(n) return (n:gsub("_%d+_%x+$", "")) end

local function dump_fx_struct(pc, prop, label)
    local ok, val = pcall(function() return pc[prop] end)
    if not ok or val == nil then log("    " .. label .. ": unreadable"); return end
    local def, from = fx_struct()
    if not def then log("    " .. label .. ": struct definition not found"); return end
    log("    " .. label .. ": (" .. struct_text(def, from) .. ")")
    pcall(function()
        def:ForEachProperty(function(p)
            local n = p:GetFName():ToString()
            local okv, v = pcall(function() return val[n] end)
            if okv then log(string.format("      %-28s %s", short_field(n), value_text(v))) end
        end)
    end)
end

-- Row names of DT_LevelFX, read through the engine's own data-table function (names pass as FName, no text needed).

local fx_rows = nil
local function level_fx_rows()
    if fx_rows then return fx_rows end
    local dt = StaticFindObject(FX_TABLE)
    if not (dt and dt:IsValid()) then log("  DT_LevelFX is not loaded"); return nil end
    local rows = {}
    local lib = StaticFindObject("/Script/Engine.Default__DataTableFunctionLibrary")
    if lib and lib:IsValid() then
        local out = {}
        local ok, a, b = pcall(function() return lib:GetDataTableRowNames(dt, out) end)
        log(string.format("  GetDataTableRowNames: call %s, out table has %d entries (return types: %s, %s)", tostring(ok), #out, type(a), type(b)))
        -- turn one array element into text, trying the ways UE4SS can hand an FName back
        local function text_of(x)
            local s
            if pcall(function() s = x:ToString() end) and type(s) == "string" and s ~= "" then return s end
            if pcall(function() s = x:get():ToString() end) and type(s) == "string" and s ~= "" then return s end
            if pcall(function() s = tostring(x) end) and type(s) == "string" and s ~= "" then return s end
            return nil
        end
        if #out > 0 then
            local first = out[1]
            local okT, tn = pcall(function() return type(first) end)
            local okS, sv = pcall(function() return tostring(first) end)
            log(string.format("  first entry: type %s, tostring %s", okT and tn or "?", okS and sv or "?"))
        end
        for i = 1, #out do
            local s = text_of(out[i])
            if s then rows[#rows + 1] = s end
        end
        if #rows == 0 and ok and type(b) == "table" then
            for i = 1, #b do local s = text_of(b[i]); if s then rows[#rows + 1] = s end end
        end
        if #rows > 0 and rows[1]:find("^userdata") then rows = {} end    -- tostring gave only a pointer: not usable
    end
    if #rows == 0 then
        local okR = pcall(function() dt.RowMap:ForEach(function(k) rows[#rows + 1] = k:get():ToString() end) end)
        log("  RowMap:ForEach fallback: " .. tostring(okR) .. ", rows " .. #rows)
    end
    table.sort(rows)
    fx_rows = rows
    return rows
end
local function level_fx_rows()
    if fx_rows then return fx_rows end
    local dt = StaticFindObject(FX_TABLE)
    if not (dt and dt:IsValid()) then log("  DT_LevelFX is not loaded"); return nil end
    local rows = {}
    local lib = StaticFindObject("/Script/Engine.Default__DataTableFunctionLibrary")
    if lib and lib:IsValid() then
        local out = {}
        local ok, a, b = pcall(function() return lib:GetDataTableRowNames(dt, out) end)
        log(string.format("  GetDataTableRowNames: call %s, out table has %d entries (return types: %s, %s)", tostring(ok), #out, type(a), type(b)))
        -- turn one array element into text, trying the ways UE4SS can hand an FName back
        local function text_of(x)
            local s
            if pcall(function() s = x:ToString() end) and type(s) == "string" and s ~= "" then return s end
            if pcall(function() s = x:get():ToString() end) and type(s) == "string" and s ~= "" then return s end
            if pcall(function() s = tostring(x) end) and type(s) == "string" and s ~= "" then return s end
            return nil
        end
        if #out > 0 then
            local first = out[1]
            local okT, tn = pcall(function() return type(first) end)
            local okS, sv = pcall(function() return tostring(first) end)
            log(string.format("  first entry: type %s, tostring %s", okT and tn or "?", okS and sv or "?"))
        end
        for i = 1, #out do
            local s = text_of(out[i])
            if s then rows[#rows + 1] = s end
        end
        if #rows == 0 and ok and type(b) == "table" then
            for i = 1, #b do local s = text_of(b[i]); if s then rows[#rows + 1] = s end end
        end
        if #rows > 0 and rows[1]:find("^userdata") then rows = {} end    -- tostring gave only a pointer: not usable
    end
    if #rows == 0 then
        local okR = pcall(function() dt.RowMap:ForEach(function(k) rows[#rows + 1] = k:get():ToString() end) end)
        log("  RowMap:ForEach fallback: " .. tostring(okR) .. ", rows " .. #rows)
    end
    table.sort(rows)
    fx_rows = rows
    return rows
end

local PC_FX_PROPS = { "ActiveLevelName", "ActiveLevelFXName", "ActiveSubFXName", "ActiveWeatherFXName", "OverrideLevelFXName", "CheatLevelFXName",
                      "Day_FX_Row", "Night_FX_Row", "PreviousDayFXRow", "PreviousNightFXRow", "DisableAutomaticFX", "HasDynamicSkyboxActive",
                      "IsDebugLevel", "CurrentFXLevel", "LastLevelFXTransitionTime" }

local function player_controller()
    local pc = FindFirstOf("Abiotic_PlayerController_C")
    if pc and pc:IsValid() then return pc end
    return nil
end

local function fx_player_survey()
    log("---- PLAYER FX SURVEY")
    local pc = player_controller()
    if not pc then log("  no Abiotic_PlayerController_C found"); return end
    local pawn = pc.Pawn
    if pawn and pawn:IsValid() then log("  player at " .. loc_text(pawn)) end
    log("  -- controller FX state")
    for _, name in ipairs(PC_FX_PROPS) do
        local ok, v = pcall(function() return pc[name] end)
        log(string.format("    %-28s %s", name, ok and value_text(v) or "unreadable"))
    end
    local okV, inV = pcall(function()
        local lib = StaticFindObject("/Game/Blueprints/Libraries/AbioticFunctionLibrary.Default__AbioticFunctionLibrary_C")
        return lib:PlayerIsInVignette(pc, pc)
    end)
    log(string.format("    %-28s %s", "PlayerIsInVignette", okV and tostring(inV) or ("call failed: " .. tostring(inV))))
    local mgr = FindFirstOf("DayNightManager_C")
    if mgr and mgr:IsValid() then
        local okW, w = pcall(function() return mgr.CurrentWeatherEvent:ToString() end)
        log(string.format("    %-28s %s", "CurrentWeatherEvent", okW and w or "unreadable"))
    end
    dump_fx_struct(pc, "CurrentDaytimeFX", "CurrentDaytimeFX (the day values in force)")
    dump_fx_struct(pc, "CurrentNighttimeFX", "CurrentNighttimeFX (the night values in force)")
    log("  -- what the lights are actually set to right now")
    for _, e in ipairs({ { "DirectionalLight", "LightComponent", { "Intensity", "LightColor", "Temperature" } },
                         { "SkyLight", "LightComponent", { "Intensity", "LightColor" } },
                         { "ExponentialHeightFog", "Component", { "FogDensity", "FogHeightFalloff", "FogInscatteringColor", "FogMaxOpacity" } } }) do
        local a = FindFirstOf(e[1])
        if a and a:IsValid() then
            local okc, comp = pcall(function() return a[e[2]] end)
            if okc and comp and comp:IsValid() then
                for _, f in ipairs(e[3]) do
                    local okf, v = pcall(function() return comp[f] end)
                    log(string.format("    %-22s %-22s %s", e[1], f, okf and value_text(v) or "unreadable"))
                end
            end
        end
    end
    local rows = level_fx_rows()
    if rows then
        log(string.format("  -- DT_LevelFX rows (%d)", #rows))
        local line = "    "
        for _, r in ipairs(rows) do
            if #line + #r > 150 then log(line); line = "    " end
            line = line .. " " .. r
        end
        if #line > 4 then log(line) end
    end
    log("---- PLAYER FX SURVEY done")
end

------------------------------------------------------------------------------------------------------------------------
-- Prototype 8: three read-only surveys for the next features. Nothing is changed.
--   NUMPAD 4 = sky domes: every dome-like mesh actor with its mesh and material paths and material parameter values, and the
--                      game's sky Blueprint actors with their object properties. Run in Stone Garden (day and night) and an outdoor world.
--   NUMPAD 5 = hazards: engine volumes (water, pain-causing), underwater / drowning / oxygen classes, and the underwater FX table.
--                      Run in Albatross (standing near the water) and once in the Facility.
--   NUMPAD 6 = NPCs: NPC / creature / spawner classes with counts, positions and the settings of one of each, and NPC data tables.
--                      Run in the Facility near NPCs.
------------------------------------------------------------------------------------------------------------------------
local function full_name(o)
    if o and o:IsValid() then
        local ok, s = pcall(function() return o:GetFullName() end)
        if ok then return s end
    end
    return "none"
end

-- parameter values of a material instance (scalar and vector), as far as UE4SS lets us read them
local function dump_material_params(mat, indent)
    if not (mat and mat:IsValid()) then return end
    local parent = "?"
    pcall(function() parent = full_name(mat.Parent) end)
    log(indent .. "material " .. full_name(mat) .. "  (parent " .. parent .. ")")
    local n = 0
    pcall(function()
        mat.ScalarParameterValues:ForEach(function(_, v)
            local e = v:get()
            n = n + 1
            log(string.format("%s    scalar %-30s %s", indent, e.ParameterInfo.Name:ToString(), tostring(e.ParameterValue)))
        end)
    end)
    pcall(function()
        mat.VectorParameterValues:ForEach(function(_, v)
            local e = v:get()
            n = n + 1
            log(string.format("%s    vector %-30s %s", indent, e.ParameterInfo.Name:ToString(), value_text(e.ParameterValue)))
        end)
    end)
    if n == 0 then log(indent .. "    (no readable parameters)") end
end

local function sky_dome_survey()
    log("---- SKY DOME SURVEY")
    local pc = FindFirstOf("PlayerController")
    local ploc = "?"
    if pc and pc:IsValid() and pc.Pawn and pc.Pawn:IsValid() then ploc = loc_text(pc.Pawn) end
    log("  player at " .. ploc)
    local WORDS = { "sky", "dome", "bubble", "backdrop", "horizon", "panorama" }
    log("  -- dome-like static mesh actors")
    local listed = 0
    for _, a in ipairs(FindAllOf("StaticMeshActor") or {}) do
        if a:IsValid() and listed < 12 then
            local comp = a.StaticMeshComponent
            local meshName = "?"
            local okM, mesh = pcall(function() return comp.StaticMesh end)
            if okM and mesh and mesh:IsValid() then meshName = mesh:GetFName():ToString() end
            if lower_has(a:GetFName():ToString(), WORDS) or lower_has(meshName, WORDS) then
                listed = listed + 1
                local scale = "?"
                pcall(function() local s = a:GetActorScale3D(); scale = string.format("%.2f, %.2f, %.2f", s.X, s.Y, s.Z) end)
                log(string.format("  %s  at %s  facing %s  scale %s", a:GetFName():ToString(), loc_text(a), rot_text(a), scale))
                log("    mesh " .. full_name(mesh))
                local nm = 0
                pcall(function() nm = comp:GetNumMaterials() end)
                for i = 0, math.min(nm, 3) - 1 do
                    local okMat, m = pcall(function() return comp:GetMaterial(i) end)
                    if okMat then dump_material_params(m, "    ") end
                end
            end
        end
    end
    if listed == 0 then log("  (none)") end
    log("  -- sky Blueprint actors")
    for _, a in ipairs(FindAllOf("Actor") or {}) do
        if a:IsValid() then
            local cname = class_of(a)
            if lower_has(cname, { "skydome", "skybox", "sky_" }) then
                log(string.format("  %s (%s) at %s", a:GetFName():ToString(), cname, loc_text(a)))
                local cls = a:GetClass()
                pcall(function()
                    cls:ForEachProperty(function(prop)
                        local name = prop:GetFName():ToString()
                        local ok, v = pcall(function() return a[name] end)
                        if ok and v ~= nil then
                            local t = type(v)
                            if t == "number" or t == "boolean" or t == "string" then
                                log(string.format("      %-34s %s", name, tostring(v)))
                            elseif t == "userdata" then
                                local isObj = false
                                pcall(function() isObj = (v.IsValid ~= nil) end)
                                if isObj then
                                    if v:IsValid() then
                                        log(string.format("      %-34s -> %s", name, full_name(v)))
                                        local isMat = false
                                        pcall(function() isMat = (v.ScalarParameterValues ~= nil) end)
                                        if isMat then dump_material_params(v, "        ") end
                                    end
                                else
                                    log(string.format("      %-34s %s", name, value_text(v)))
                                end
                            end
                        end
                    end)
                end)
            end
        end
    end
    log("---- SKY DOME SURVEY done")
end

local function hazard_survey()
    log("---- HAZARD SURVEY")
    local pc = FindFirstOf("PlayerController")
    if pc and pc:IsValid() and pc.Pawn and pc.Pawn:IsValid() then log("  player at " .. loc_text(pc.Pawn)) end
    log("  -- physics volumes (water / pain-causing ones)")
    local n, shown = 0, 0
    for _, v in ipairs(FindAllOf("PhysicsVolume") or {}) do
        if v:IsValid() then
            n = n + 1
            local water, pain, dps = false, false, 0
            pcall(function() water = v.bWaterVolume end)
            pcall(function() pain = v.bPainCausing end)
            pcall(function() dps = v.DamagePerSec end)
            if (water or pain) and shown < 25 then
                shown = shown + 1
                log(string.format("  %s (%s) at %s  water=%s pain=%s damagePerSec=%s", v:GetFName():ToString(), class_of(v), loc_text(v), tostring(water), tostring(pain), tostring(dps)))
            end
        end
    end
    log(string.format("  %d physics volume(s) in total, %d water or pain-causing", n, shown))
    log("  -- game classes about water, drowning, oxygen, damage areas")
    local WORDS = { "underwater", "drown", "oxygen", "swim", "water", "radiation", "toxic", "acid", "lava", "kill", "void", "pain", "hurt", "damagevolume", "damagezone" }
    local counts, order, example = {}, {}, {}
    for _, a in ipairs(FindAllOf("Actor") or {}) do
        if a:IsValid() then
            local cname = class_of(a)
            if lower_has(cname, WORDS) and not lower_has(cname, { "deployed_", "figurine", "painting", "cooler", "filter" }) then
                if not counts[cname] then counts[cname] = 0; order[#order + 1] = cname; example[cname] = a end
                counts[cname] = counts[cname] + 1
            end
        end
    end
    for i, cname in ipairs(order) do
        if i > 25 then break end
        log(string.format("  %-44s x%d  e.g. %s at %s", cname, counts[cname], example[cname]:GetFName():ToString(), loc_text(example[cname])))
        if i <= 6 then dump_settings(example[cname], cname, 40) end
    end
    if #order == 0 then log("  (none by name)") end
    log("  -- underwater / damage data tables")
    for _, dt in ipairs(FindAllOf("DataTable") or {}) do
        if dt:IsValid() then
            local name = dt:GetFName():ToString()
            if lower_has(name, { "underwater", "damage", "hazard", "drown", "oxygen" }) then
                log("  " .. dt:GetFullName())
                local lib = StaticFindObject("/Script/Engine.Default__DataTableFunctionLibrary")
                local out = {}
                if lib and lib:IsValid() then pcall(function() lib:GetDataTableRowNames(dt, out) end) end
                local rows = {}
                for i = 1, #out do
                    local ok, s = pcall(function() return tostring(out[i]) end)
                    if ok then rows[#rows + 1] = s end
                end
                log("    rows (" .. #rows .. "): " .. table.concat(rows, " "):sub(1, 400))
            end
        end
    end
    log("---- HAZARD SURVEY done")
end

local function npc_survey()
    log("---- NPC SURVEY")
    local pc = FindFirstOf("PlayerController")
    if pc and pc:IsValid() and pc.Pawn and pc.Pawn:IsValid() then log("  player at " .. loc_text(pc.Pawn)) end
    local WORDS = { "npc", "creature", "enemy", "spawn", "pest", "mob", "critter", "ai_" }
    local counts, order, example = {}, {}, {}
    for _, a in ipairs(FindAllOf("Actor") or {}) do
        if a:IsValid() then
            local cname = class_of(a)
            if lower_has(cname, WORDS) then
                if not counts[cname] then counts[cname] = 0; order[#order + 1] = cname; example[cname] = a end
                counts[cname] = counts[cname] + 1
            end
        end
    end
    table.sort(order)
    log(string.format("  %d NPC-like class(es)", #order))
    for i, cname in ipairs(order) do
        if i > 60 then log("  ..."); break end
        log(string.format("  %-46s x%-3d e.g. %s at %s", cname, counts[cname], example[cname]:GetFName():ToString(), loc_text(example[cname])))
    end
    -- the settings of one spawner and one NPC, to see what an NPC needs
    local shownSpawner, shownNpc = false, false
    for _, cname in ipairs(order) do
        local a = example[cname]
        local low = cname:lower()
        if not shownSpawner and low:find("spawn", 1, true) then shownSpawner = true; dump_settings(a, cname, 60) end
        if not shownNpc and low:find("npc", 1, true) and not low:find("spawn", 1, true) then shownNpc = true; dump_settings(a, cname, 80) end
    end
    log("  -- NPC / enemy data tables that are loaded")
    for _, dt in ipairs(FindAllOf("DataTable") or {}) do
        if dt:IsValid() then
            local name = dt:GetFName():ToString()
            if lower_has(name, { "npc", "enemy", "creature", "spawn", "faction", "ai" }) then log("  " .. dt:GetFullName()) end
        end
    end
    log("---- NPC SURVEY done")
end

RegisterKeyBind(Key.NUM_FOUR, function() ExecuteInGameThread(sky_dome_survey) end)
RegisterKeyBind(Key.NUM_FIVE, function() ExecuteInGameThread(hazard_survey) end)
RegisterKeyBind(Key.NUM_SIX, function() ExecuteInGameThread(npc_survey) end)
pcall(function() RegisterKeyBind(Key.HOME, function() ExecuteInGameThread(fx_player_survey) end) end)
log("keys: NUMPAD 4 = sky domes, NUMPAD 5 = hazards, NUMPAD 6 = NPCs, HOME = player lighting (all read-only)")

------------------------------------------------------------------------------------------------------------------------
-- Status (read-only): NUMPAD 9 logs the controller's ActiveLevelName, PlayerIsInVignette, the weather FX name and the weather event.
-- NOTE: never write ActiveLevelName from Lua. It is a STRING property (StrProperty), not a name; writing an FName into it corrupted the
-- value and the game crashed when it was written again. Check a property's type in UE4SS_ObjectDump.txt before writing to it.
------------------------------------------------------------------------------------------------------------------------
local function vignette_status(tag)
    local pc = player_controller()
    if not pc then log(tag .. ": no controller") return end
    local okL, lvl = pcall(function() return pc.ActiveLevelName:ToString() end)
    local okV, inV = pcall(function()
        local lib = StaticFindObject("/Game/Blueprints/Libraries/AbioticFunctionLibrary.Default__AbioticFunctionLibrary_C")
        return lib:PlayerIsInVignette(pc, pc)
    end)
    local okW, wfx = pcall(function() return pc.ActiveWeatherFXName:ToString() end)
    local weather = "?"
    local mgr = FindFirstOf("DayNightManager_C")
    if mgr and mgr:IsValid() then pcall(function() weather = mgr.CurrentWeatherEvent:ToString() end) end
    log(string.format("%s: ActiveLevelName=%s  PlayerIsInVignette=%s  ActiveWeatherFXName=%s  CurrentWeatherEvent=%s",
        tag, okL and lvl or "?", okV and tostring(inV) or "call failed", okW and wfx or "?", weather))
end
RegisterKeyBind(Key.NUM_NINE, function() ExecuteInGameThread(function() vignette_status("status") end) end)
log("status key: NUMPAD 9 = level name, vignette and weather status (read-only)")

------------------------------------------------------------------------------------------------------------------------
-- Level table survey (read-only), NUMPAD 8. The game finds the level the player is in through its level manager, then looks that level
-- up in DT_Levels (rows of LevelMetadata: Level, IsVignette, EntranceTeleporter, ...; a Blueprint struct with LevelFileName instead of
-- Level before game update v1.5.0). The row it lands on becomes the
-- controller's ActiveLevelName, which PlayerIsInVignette, the respawn menu and the weather read. A custom world has no row, so the game
-- keeps the last one (Facility). This logs every row and what the level manager reports where the player stands.
------------------------------------------------------------------------------------------------------------------------
local LEVELS_TABLE = "/Game/Blueprints/DataTables/Environment/DT_Levels.DT_Levels"
local LEVEL_STRUCTS = { "/Script/AbioticFactor.LevelMetadata", "/Game/Blueprints/Data/LevelMetadata_Struct.LevelMetadata_Struct" }
local function level_struct() return row_struct(LEVELS_TABLE, LEVEL_STRUCTS) end

local function text_of(v)
    if v == nil then return "nil" end
    local t = type(v)
    if t == "string" or t == "number" or t == "boolean" then return tostring(v) end
    local s
    if pcall(function() s = v:ToString() end) and type(s) == "string" then return s end
    if pcall(function() s = v.RowName:ToString() end) and type(s) == "string" then return "row " .. s end
    if pcall(function() s = v:get():ToString() end) and type(s) == "string" then return s end
    return value_text(v)
end

local function row_fields(data)
    local def = level_struct()
    local parts = {}
    if not def then return "(struct definition not found)" end
    pcall(function()
        def:ForEachProperty(function(p)
            local n = p:GetFName():ToString()
            local okv, v = pcall(function() return data[n] end)
            parts[#parts + 1] = short_field(n) .. "=" .. (okv and text_of(v) or "?")
        end)
    end)
    return table.concat(parts, "  ")
end

local function level_table_survey()
    log("---- LEVEL TABLE SURVEY")
    local dt = StaticFindObject(LEVELS_TABLE)
    if not (dt and dt:IsValid()) then log("  DT_Levels is not loaded"); return end
    log("  table: " .. dt:GetFullName())
    log("  row struct: " .. struct_text(level_struct()))
    -- rows, through UE4SS's own data-table API
    local names = {}
    local okN, err = pcall(function()
        local r = dt:GetRowNames()
        for i = 1, #r do names[#names + 1] = text_of(r[i]) end
    end)
    log(string.format("  GetRowNames: %s, %d row(s)%s", tostring(okN), #names, okN and "" or (" (" .. tostring(err) .. ")")))
    for _, name in ipairs(names) do
        local okR, data = pcall(function() return dt:FindRow(name) end)
        if okR and data ~= nil then log("  [" .. name .. "] " .. row_fields(data))
        else log("  [" .. name .. "] FindRow failed: " .. tostring(data)) end
    end
    -- where the game thinks the player is
    local pc = player_controller()
    local pawn = pc and pc.Pawn
    if not (pawn and pawn:IsValid()) then log("  no player pawn"); log("---- LEVEL TABLE SURVEY done"); return end
    local loc = pawn:K2_GetActorLocation()
    log(string.format("  player at %.0f, %.0f, %.0f", loc.X, loc.Y, loc.Z))
    pcall(function() log("  controller CurrentFXLevel: " .. text_of(pc.CurrentFXLevel)) end)
    local mgr = FindFirstOf("LevelManagerSubsystem")
    if mgr and mgr:IsValid() then
        local okA, at = pcall(function() return mgr:GetLevelAtLocation(loc) end)
        log("  level manager, level at the player's location: " .. (okA and text_of(at) or ("call failed: " .. tostring(at))))
        -- FindLatestLevelPlayerIsIn (soft-object out parameter) was removed after the run 5 crash in UE4SS's soft-object parameter code.
        -- It reported true in the Facility and false inside the Test World (2026-10-14).
    else
        log("  level manager subsystem not found")
    end
    local lib = StaticFindObject("/Script/AbioticFactor.Default__LevelStreamingCustom")
    if lib and lib:IsValid() then
        local okL, name = pcall(function() return lib:GetActorLevelName(pawn, pawn) end)
        log("  level the player actor belongs to: " .. (okL and text_of(name) or ("call failed: " .. tostring(name))))
    end
    -- the respawn menu: is one already built (then a hook on new menus never fires)?
    local menus = FindAllOf("W_RespawnOptions_C") or {}
    log(string.format("  respawn menus already built: %d", #menus))
    vignette_status("  status")
    log("---- LEVEL TABLE SURVEY done")
end
RegisterKeyBind(Key.NUM_EIGHT, function() ExecuteInGameThread(level_table_survey) end)
log("survey key: NUMPAD 8 = level table and where the game thinks the player is (read-only)")

------------------------------------------------------------------------------------------------------------------------
-- Vignette experiment (WRITES; in memory only, nothing here is saved to disk).
--   NUMPAD 0: add a DT_Levels row for the Test World (IsVignette, entrance = its arrival pad), then read it back.
--   NUMPAD . : while standing in the Test World, set the controller's ActiveLevelName to that row (a real Lua string, never an FName),
--              then ask the controller to re-check the weather, and log the status before and after.
-- The level manager reports no level inside a custom world, so the game should leave the value alone until the player walks back
-- into a Facility level.
------------------------------------------------------------------------------------------------------------------------
local TEST_ROW = "PortalHub_cordonatest_start"
local TEST_ENTRANCE = "cordonatest_start"
local FX_TABLE_PATH = "/Game/Blueprints/DataTables/Environment/DT_LevelFX.DT_LevelFX"

local function struct_field_names()
    local names = {}
    local def = level_struct()
    if def then
        def:ForEachProperty(function(p) local n = p:GetFName():ToString(); names[short_field(n)] = n end)
    end
    return names
end

local function add_test_row()
    log("---- VIGNETTE EXPERIMENT: add row")
    local dt = StaticFindObject(LEVELS_TABLE)
    if not (dt and dt:IsValid()) then log("  DT_Levels is not loaded"); return end
    local okE, existing = pcall(function() return dt:FindRow(TEST_ROW) end)
    if okE and existing ~= nil then log("  row already there: " .. row_fields(existing)); return end
    local f = struct_field_names()
    for _, k in ipairs({ "ReleaseGroup", "LevelFXRow_Day", "LevelFXRow_Night", "SectorName",
                         "ResettablePortalWorld", "HasFacilityShakes", "IsVignette", "EntranceTeleporter" }) do
        if not f[k] then log("  field not found in the struct: " .. k .. " (stopping)"); return end
    end
    local fx = StaticFindObject(FX_TABLE_PATH)
    local row = {}
    row[f.ReleaseGroup] = 0
    if f.LevelFileName then row[f.LevelFileName] = FName(TEST_ROW) end   -- before v1.5.0; never write its successor Level (a soft object)
    row[f.LevelFXRow_Day] = { DataTable = fx, RowName = FName("HGarden") }
    row[f.LevelFXRow_Night] = { DataTable = fx, RowName = FName("HGarden") }
    pcall(function() row[f.SectorName] = FText("Test World") end)
    row[f.ResettablePortalWorld] = false
    row[f.HasFacilityShakes] = false
    row[f.IsVignette] = true
    row[f.EntranceTeleporter] = FName(TEST_ENTRANCE)
    local okA, err = pcall(function() dt:AddRow(TEST_ROW, row) end)
    log("  AddRow: " .. tostring(okA) .. (okA and "" or (" (" .. tostring(err) .. ")")))
    local okR, back = pcall(function() return dt:FindRow(TEST_ROW) end)
    log("  read back: " .. ((okR and back ~= nil) and row_fields(back) or ("not found (" .. tostring(back) .. ")")))
    local okG, garden = pcall(function() return dt:FindRow("HGarden") end)
    log("  HGarden row untouched: " .. ((okG and garden ~= nil) and row_fields(garden) or "?"))
    log("---- VIGNETTE EXPERIMENT: add row done")
end

-- PlayerIsInVignette looks a DT_Levels row up by a name it reads straight off the controller (no string conversion in it), so
-- ActiveLevelName is not it. Try each name property in turn: set it to the test row, ask, put the old value back at once.
local NAME_CANDIDATES = { "ActiveLevelFXName", "ActiveSubFXName", "OverrideLevelFXName", "CheatLevelFXName", "Day_FX_Row", "Night_FX_Row",
                          "PreviousDayFXRow", "PreviousNightFXRow", "TerminalRespawnID", "ActiveWeatherFXName", "HeldTimer_LastTutorialPanelRow" }

local function in_vignette(pc)
    local lib = StaticFindObject("/Game/Blueprints/Libraries/AbioticFunctionLibrary.Default__AbioticFunctionLibrary_C")
    local ok, r = pcall(function() return lib:PlayerIsInVignette(pc, pc) end)
    if not ok then return "call failed" end
    return r
end

local function probe_vignette_name(pc)
    for _, prop in ipairs(NAME_CANDIDATES) do
        local okO, old = pcall(function() return pc[prop]:ToString() end)
        if not okO then
            log("  probe " .. prop .. ": unreadable")
        else
            local okW = pcall(function() pc[prop] = FName(TEST_ROW) end)
            local r = okW and in_vignette(pc) or nil
            pcall(function() pc[prop] = FName(old) end)
            local okB, back = pcall(function() return pc[prop]:ToString() end)
            log(string.format("  probe %-30s was %-24s -> PlayerIsInVignette=%s  (restored: %s)", prop, old, tostring(r), tostring(okB and back == old)))
        end
    end
end

-- Run 2 found it: PlayerIsInVignette looks DT_Levels up by ActiveLevelFXName (a NameProperty holding the DT_Levels ROW name, e.g.
-- "office1", "V_ISLAND"). ActiveLevelName (a string holding the map file name) is not read by the vignette check.

local function light_values()
    local function read(class, comp, prop)
        local a = FindFirstOf(class)
        if not (a and a:IsValid()) then return "?" end
        local ok, v = pcall(function() return a[comp][prop] end)
        return ok and string.format("%.2f", tonumber(v) or -1) or "?"
    end
    return string.format("sun %s  sky %s  fog %s", read("DirectionalLight", "LightComponent", "Intensity"),
        read("SkyLight", "LightComponent", "Intensity"), read("ExponentialHeightFog", "Component", "FogDensity"))
end

local function fx_status(tag)
    local pc = player_controller()
    if not pc then return end
    local function name_of(prop) local ok, v = pcall(function() return pc[prop]:ToString() end); return ok and v or "?" end
    local okA, auto = pcall(function() return pc.DisableAutomaticFX end)
    log(string.format("%s: ActiveLevelFXName=%s  Day_FX_Row=%s  Night_FX_Row=%s  ActiveWeatherFXName=%s  PlayerIsInVignette=%s  DisableAutomaticFX=%s  %s",
        tag, name_of("ActiveLevelFXName"), handle_name(pc, "Day_FX_Row") or "?", handle_name(pc, "Night_FX_Row") or "?", name_of("ActiveWeatherFXName"), tostring(in_vignette(pc)),
        okA and tostring(auto) or "?", light_values()))
end

-- Run 4: the weather check changed nothing even with the game's automatic lighting on, and TransitionToNewEnvironmentFX refused row DATA:
-- its DayFX / NightFX inputs are DataTableRowHandles (table + row name), not LevelFXData.
-- Run 5 CRASHED THE GAME (twice): calling the controller's "Attempt Level FXChange" with nil for its soft-object parameter (Level).
-- Crash dump: UE4SS!RC::LuaType::push_softobjectproperty+0x124, null read at 0x70; pcall cannot catch it.
-- NEVER pass nil, a table or anything made up to a SoftObjectProperty / soft class parameter from Lua with this UE4SS build.
-- Run 6 uses only calls already proven safe: write ActiveLevelFXName (NUMPAD .), and TransitionToNewEnvironmentFX with row handles (NUMPAD /).
local saved = nil     -- what NUMPAD * puts back

local function one_line(err) return (tostring(err):gsub("[\r\n]+%s*", " | ")):sub(1, 300) end

local function remember(pc)
    if saved then return end
    local function s(prop) local ok, v = pcall(function() return pc[prop]:ToString() end); return ok and v or nil end
    saved = { levelName = s("ActiveLevelName"), fxName = s("ActiveLevelFXName"), day = handle_name(pc, "Day_FX_Row"), night = handle_name(pc, "Night_FX_Row") }
    log(string.format("  kept for NUMPAD *: level %s, level row %s, lighting rows %s / %s",
        tostring(saved.levelName), tostring(saved.fxName), tostring(saved.day), tostring(saved.night)))
end

local function fx_handle(name)
    return { DataTable = StaticFindObject(FX_TABLE_PATH), RowName = FName(name) }
end

local function transition_to(pc, dayName, nightName, sector)
    pcall(function() pc.DisableAutomaticFX = false end)
    local okT, errT = pcall(function() pc:TransitionToNewEnvironmentFX(false, fx_handle(dayName), fx_handle(nightName), 1.0, FText(sector)) end)
    log(string.format("  TransitionToNewEnvironmentFX(%s / %s): %s%s", dayName, nightName, tostring(okT), okT and "" or (" (" .. one_line(errT) .. ")")))
    return okT
end

local function claim_test_level()
    log("---- VIGNETTE EXPERIMENT: claim level (run 6: ActiveLevelFXName only)")
    local dt = StaticFindObject(LEVELS_TABLE)
    local okE, existing = pcall(function() return dt:FindRow(TEST_ROW) end)
    if not (okE and existing ~= nil) then add_test_row() end
    local pc = player_controller()
    local pawn = pc and pc.Pawn
    if not (pawn and pawn:IsValid()) then log("  no player pawn"); return end
    local loc = pawn:K2_GetActorLocation()
    if math.abs(loc.X - 1100000) > 100000 or math.abs(loc.Y - 1300000) > 100000 then
        log(string.format("  you are not in the Test World (at %.0f, %.0f); nothing changed", loc.X, loc.Y)); return
    end
    remember(pc)
    vignette_status("  before")
    fx_status("  before")
    local okW, err = pcall(function() pc.ActiveLevelFXName = FName(TEST_ROW) end)
    log("  write ActiveLevelFXName: " .. tostring(okW) .. (okW and "" or (" (" .. one_line(err) .. ")")))
    fx_status("  after write")
end

-- NUMPAD /: light the Test World with Stone Garden's lighting rows through the game's own lighting system (no manual light values).
local function borrow_lighting()
    log("---- VIGNETTE EXPERIMENT: borrow Stone Garden lighting")
    local pc = player_controller()
    if not pc then log("  no controller"); return end
    remember(pc)
    fx_status("  before")
    transition_to(pc, "HGarden", "HGarden", "Test World")
    fx_status("  right after")
    later(2000, function() fx_status("  2 s later") end)
    later(6000, function() fx_status("  6 s later") end)
end

local function release_test_level()
    log("---- VIGNETTE EXPERIMENT: put everything back")
    local pc = player_controller()
    if not pc then log("  no controller"); return end
    if not saved then log("  nothing to put back (NUMPAD . and NUMPAD / were not used since the lab loaded)"); fx_status("  status"); return end
    if saved.fxName then
        local okW = pcall(function() pc.ActiveLevelFXName = FName(saved.fxName) end)
        log("  ActiveLevelFXName written back to " .. saved.fxName .. ": " .. tostring(okW))
    end
    if saved.day and saved.night then transition_to(pc, saved.day, saved.night, "") end
    saved = nil
    fx_status("  after")
    later(2000, function() fx_status("  2 s later"); vignette_status("  2 s later") end)
end

------------------------------------------------------------------------------------------------------------------------
-- Vignette buff survey (read-only), NUMPAD 7 (also the Leyak safety zones and their sizes). Vignette worlds hold a Vignette_Zone (a BuffZone_ParentBP): it applies BuffToApply to
-- characters inside it unless they carry one of BuffBlockingTags, and checks a world flag (PortalSicknessWorldFlag). The player's buffs
-- live in BuffComponent.CurrentBuffs (BuffDebuffEntry: BuffRow, BuffExpireTime) and its tags in BuffComponent.BuffTagContainer.
-- Run it in a real vignette (equipment locked), a home world (H_, not locked) and the Test World to compare.
------------------------------------------------------------------------------------------------------------------------
local function handle_row(h)
    for _, k in ipairs({ "RowName", "Row", "Name" }) do
        local ok, s = pcall(function() return h[k]:ToString() end)
        if ok and type(s) == "string" then return s end
    end
    return "?"
end

local function tag_list(container)
    local out = {}
    pcall(function()
        container.GameplayTags:ForEach(function(_, e)
            local ok, s = pcall(function() return e:get().TagName:ToString() end)
            out[#out + 1] = ok and s or "?"
        end)
    end)
    return #out > 0 and table.concat(out, ", ") or "(none)"
end

-- one entry of an out-parameter name array: a plain FName, or wrapped (then it needs :get() first)
local function array_name(x)
    local s
    if pcall(function() s = x:ToString() end) and type(s) == "string" then return s end
    if pcall(function() s = x:get():ToString() end) and type(s) == "string" then return s end
    return nil
end

-- the story flags set in this world save: the readable names, and how many entries the game handed back
local function saved_flags()
    local fs = FindFirstOf("WorldFlagSubsystem")
    if not valid(fs) then return nil, 0 end
    local out, names = {}, {}
    pcall(function() fs:GetWorldFlags(out) end)
    for i = 1, #out do
        local n = array_name(out[i])
        if n then names[#names + 1] = n end
    end
    return names, #out
end

local function vignette_buff_survey()
    log("---- VIGNETTE BUFF SURVEY")
    local pc = player_controller()
    local pawn = pc and pc.Pawn
    if not (pawn and pawn:IsValid()) then log("  no player pawn"); return end
    local loc = pawn:K2_GetActorLocation()
    log(string.format("  player at %.0f, %.0f, %.0f", loc.X, loc.Y, loc.Z))
    vignette_status("  status")
    local bc = nil
    pcall(function() bc = pawn.BuffComponent end)
    if bc and bc:IsValid() then
        local n = 0
        pcall(function()
            bc.CurrentBuffs:ForEach(function(_, e)
                local entry = e:get()
                n = n + 1
                local okT, t = pcall(function() return entry.BuffExpireTime end)
                log(string.format("  buff %d: %s (expires %s)", n, handle_row(entry.BuffRow), okT and tostring(t) or "?"))
            end)
        end)
        if n == 0 then log("  buffs: (none)") end
        log("  buff tags: " .. tag_list(bc.BuffTagContainer))
    else
        log("  no buff component")
    end
    pcall(function() log("  character tags: " .. tag_list(pawn.GameplayTags)) end)
    -- where this spot is relative to the Test World's origin (for a world's exit = { x, y, z, yaw })
    pcall(function()
        local r = pawn:K2_GetActorRotation()
        log(string.format("  relative to the Test World origin: exit = { %.0f, %.0f, %.0f, %.0f }", loc.X - 1100000, loc.Y - 1300000, loc.Z - 90, r.Yaw))
    end)
    -- the story flags set in this world save that belong to Portal Hub worlds (GetWorldFlags fills a list of names)
    local names, total = saved_flags()
    if names then
        local ours = {}
        for _, n in ipairs(names) do
            if n:find("PortalHub_") then ours[#ours + 1] = n end
        end
        log(string.format("  story flags set: %d (%d readable), Portal Hub ones: %s", total, #names, #ours > 0 and table.concat(ours, ", ") or "(none)"))
    end
    local zones = FindAllOf("Vignette_Zone_C") or {}
    log("  vignette zones in the world: " .. #zones)
    for _, z in ipairs(zones) do
        if z:IsValid() then
            local zl = z:K2_GetActorLocation()
            local ext, inside = "?", "?"
            pcall(function() local e = z.BuffVolume:GetScaledBoxExtent(); ext = string.format("%.0f x %.0f x %.0f", e.X, e.Y, e.Z) end)
            pcall(function() inside = tostring(z.BuffVolume:IsOverlappingActor(pawn)) end)
            log(string.format("  zone %s at %.0f, %.0f, %.0f  extent %s  player inside: %s", z:GetFullName():match("[^ ]+$") or "?", zl.X, zl.Y, zl.Z, ext, inside))
            log("    buff to apply: " .. handle_row(z.BuffToApply) .. "   world flag: " .. handle_row(z.PortalSicknessWorldFlag))
            pcall(function() log("    blocked by tags: " .. tag_list(z.BuffBlockingTags)) end)
        end
    end
    -- the Leyak safety zones too (same kind of buff zone; the box component's name is not known, so the likely ones are tried)
    local lzones = FindAllOf("LeyakSafetyZone_C") or {}
    log("  Leyak safety zones in the world: " .. #lzones)
    for _, z in ipairs(lzones) do
        if z:IsValid() and not z:GetFullName():find("Default__") then
            local zl = z:K2_GetActorLocation()
            local ext, inside, via = "?", "?", "?"
            for _, prop in ipairs({ "BuffVolume", "TriggerVolume", "CollisionComponent", "BoxComponent", "Box", "TriggerBox" }) do
                local okC, comp = pcall(function() return z[prop] end)
                if okC and comp and comp:IsValid() and pcall(function() local e = comp:GetScaledBoxExtent(); ext = string.format("%.0f x %.0f x %.0f", e.X, e.Y, e.Z) end) then
                    via = prop
                    pcall(function() inside = tostring(comp:IsOverlappingActor(pawn)) end)
                    break
                end
            end
            log(string.format("  Leyak zone %s at %.0f, %.0f, %.0f  half-size %s (%s)  player inside: %s", z:GetFullName():match("[^ ]+$") or "?",
                zl.X, zl.Y, zl.Z, ext, via, inside))
        end
    end
    log("---- VIGNETTE BUFF SURVEY done")
end
RegisterKeyBind(Key.NUM_SEVEN, function() ExecuteInGameThread(vignette_buff_survey) end)

-- F9 (CRD-040 survey, testing; writes to this player): take Debuff_PortalSickness off this player with the game's own
-- CharacterBuffComponent calls, to learn whether the hub can lift it from players already inside a forced world (the zone gives it on
-- entry, before the hub can re-point the zone). One untried call per press, named in the log just before it runs: a press tries
-- Server_RemoveBuff(BuffRow, bRemoveEntireStack, Limb, bExpiredByTime) (BuffDebuffRowHandle { RowName }, true, 0 = EBodyLimbs::AllBones,
-- false); if that leaves the sickness, the next press tries Server_RemoveSpecificBuffs(BuffRows, bSpecificLimbs, Limbs) ({ { RowName } },
-- false, {}), then it starts over. Lists the sickness before, right after and 2 s later. Host only (Server_ calls). F9 is in none of the
-- game's input mappings (pakchunk0) nor LuciDin's rebinds (checked 15 November).
do
    local SICK = "Debuff_PortalSickness"
    local nextCall = "Server_RemoveBuff"
    local function sick_count(bc)
        local n = 0
        pcall(function() bc.CurrentBuffs:ForEach(function(_, e) if handle_row(e:get().BuffRow) == SICK then n = n + 1 end end) end)
        return n
    end
    local function remove_sickness()
        log("---- PORTAL SICKNESS REMOVE TEST (F9)")
        local pc = player_controller()
        local pawn = pc and pc.Pawn
        if not (pawn and pawn:IsValid()) then log("  no player pawn"); return end
        local bc = nil
        pcall(function() bc = pawn.BuffComponent end)
        if not (bc and bc:IsValid()) then log("  no buff component"); return end
        vignette_status("  status")
        local before = sick_count(bc)
        log("  " .. SICK .. " before: " .. before)
        if before == 0 then log("  nothing to remove; enter a world that gives portal sickness first"); log("---- PORTAL SICKNESS REMOVE TEST done"); return end
        local call = nextCall
        log("  calling " .. call .. " now")
        local ok, ret
        if call == "Server_RemoveBuff" then
            ok, ret = pcall(function() return bc:Server_RemoveBuff({ RowName = FName(SICK) }, true, 0, false) end)
        else
            ok, ret = pcall(function() return bc:Server_RemoveSpecificBuffs({ { RowName = FName(SICK) } }, false, {}) end)
        end
        local after = sick_count(bc)
        log(string.format("  %s: %s %s; after: %d", call, ok and "returned" or "failed:", tostring(ret):match("^[^\r\n]*"), after))
        if call == "Server_RemoveBuff" and after > 0 then
            nextCall = "Server_RemoveSpecificBuffs"
            log("  the sickness is still there: the next F9 press tries Server_RemoveSpecificBuffs")
        else
            nextCall = "Server_RemoveBuff"
        end
        later(2000, function()
            if not (bc and bc:IsValid()) then log("  2 s later: the buff component is gone"); return end
            log("  2 s later: " .. SICK .. " " .. sick_count(bc) .. " (0 = removed and not given back)")
            log("---- PORTAL SICKNESS REMOVE TEST done")
        end)
    end
    if not pcall(function() RegisterKeyBind(Key.F9, function() ExecuteInGameThread(remove_sickness) end) end) then log("F9 could not be bound") end
end

-- NUMPAD 3 (testing): clear every Portal Hub completion flag ("PortalHub_<world>_Completed") in this world save, so a vignette world
-- applies portal sickness again. Uses the game's own WorldFlagSubsystem:SetWorldFlag(flag, false, context); says so on screen.
-- Handles carry the row name only, as the hub's do since CRD-011 (the game's WorldFlagRowHandle has no DataTablePath since v1.5.0).
local function clear_hub_flags()
    local pc = player_controller()
    local pawn = pc and pc.Pawn
    local fs = FindFirstOf("WorldFlagSubsystem")
    if not (pc and fs and fs:IsValid()) then log("clear flags: no controller or flag subsystem") return end
    local out, cleared = {}, {}
    local okG, ret = pcall(function() return fs:GetWorldFlags(out) end)
    local names = {}
    for i = 1, #out do
        local x = out[i]
        local n
        if not (pcall(function() n = x:ToString() end) and type(n) == "string") then pcall(function() n = x:get():ToString() end) end
        if type(n) == "string" then names[#names + 1] = n end
    end
    log(string.format("clear flags: GetWorldFlags call %s (returned %s), %d entries, %d readable; first: %s", tostring(okG), tostring(ret), #out, #names,
        table.concat(names, ", ", 1, math.min(#names, 8))))
    -- also take every Portal Hub completion flag from the game's flag table itself (the hub adds them there), so clearing does not
    -- depend on what GetWorldFlags hands back
    local dt = StaticFindObject("/Game/Blueprints/DataTables/DT_WorldFlags.DT_WorldFlags")
    if dt and dt:IsValid() then
        pcall(function()
            local rows = dt:GetRowNames()
            for i = 1, #rows do
                local r = rows[i]
                local n
                if not (pcall(function() n = r:ToString() end) and type(n) == "string") then n = tostring(r) end
                if n:find("^PortalHub_") and n:find("_Completed$") then
                    local h = { RowName = FName(n) }   -- a WorldFlagRowHandle is row name only since v1.5.0 (CRD-011)
                    local okH, set = pcall(function() return fs:HasWorldFlag(pc, h) end)
                    log("clear flags: table row " .. n .. " set: " .. tostring(okH and set))
                    if okH and set then names[#names + 1] = n end
                end
            end
        end)
    end
    local done = {}
    for _, n in ipairs(names) do
        if n:find("^PortalHub_") and n:find("_Completed$") and not done[n] then
            done[n] = true
            local h = { RowName = FName(n) }   -- a WorldFlagRowHandle is row name only since v1.5.0 (CRD-011)
            local ok = pcall(function() fs:SetWorldFlag(h, false, pc) end)
            local okH, still = pcall(function() return fs:HasWorldFlag(pc, h) end)
            log("clear flags: " .. n .. " -> call " .. tostring(ok) .. ", still set afterwards: " .. tostring(okH and still))
            if ok and okH and still == false then cleared[#cleared + 1] = n
            elseif ok then cleared[#cleared + 1] = n .. " (could not confirm)" end
        end
    end
    local msg = #cleared > 0 and ("Cleared " .. table.concat(cleared, ", ")) or "No Portal Hub completion flags to clear"
    if pawn and pawn:IsValid() then pcall(function() pawn:Client_DisplayWarningMessage(FText(msg), 1, false) end) end
    log("clear flags: " .. msg)
end
RegisterKeyBind(Key.NUM_THREE, function() ExecuteInGameThread(clear_hub_flags) end)
log("test key: NUMPAD 3 = clear Portal Hub completion flags in this save (portal sickness comes back on the next entry)")
log("survey key: NUMPAD 7 = vignette zones, the player's buffs and tags (read-only)")
log("test key: F9 = take portal sickness off this player (CRD-040 survey; one game call per press; writes to the player)")

------------------------------------------------------------------------------------------------------------------------
-- Lighting browser, NUMPAD 0 / * / slash / . (17 October 2026). Every row of the game's lighting table (DT_LevelFX) is a possible
-- LightingDay / LightingNight value for a world. NUMPAD 0 lists them all with their main values; NUMPAD * and NUMPAD / step forward and
-- back through them, each applied for day and night through the game's own TransitionToNewEnvironmentFX (row handles only, the call
-- already proven safe; the banner shows the row's name); NUMPAD . hands the lighting back to the rows that were there before.
-- Use it in the Facility or in a world with NoWeather off (World D): inside a no-weather world the Portal Hub puts the world's own
-- lighting back every few seconds.
------------------------------------------------------------------------------------------------------------------------
local browse = { rows = nil, i = 0, before = nil }

local function lighting_rows()
    if browse.rows then return browse.rows end
    local dt = StaticFindObject(FX_TABLE_PATH)
    if not (dt and dt:IsValid()) then log("  DT_LevelFX is not loaded"); return nil end
    local rows = {}
    local ok, names = pcall(function() return dt:GetRowNames() end)
    if ok and type(names) == "table" then
        for _, n in ipairs(names) do
            local s = type(n) == "string" and n or nil
            if not s then pcall(function() s = n:ToString() end) end
            if not s then pcall(function() s = n:get():ToString() end) end
            if type(s) == "string" and s ~= "" then rows[#rows + 1] = s end
        end
    end
    log(string.format("  GetRowNames: %s, %d row(s)", tostring(ok), #rows))
    if #rows == 0 then rows = level_fx_rows() or {} end
    table.sort(rows, function(a, b) return a:lower() < b:lower() end)
    if #rows > 0 then browse.rows = rows end
    return rows
end

-- the plain values of one lighting row (numbers, booleans, names), short field names; `only` limits it to fields matching a pattern
local function fx_row_values(name, only)
    local dt = StaticFindObject(FX_TABLE_PATH)
    if not (dt and dt:IsValid()) then return "?" end
    local okR, row = pcall(function() return dt:FindRow(name) end)
    if not okR or row == nil then return "(row not found)" end
    -- FindRow hands back the row as a struct (userdata), not a Lua table: read it field by field through the row struct's properties.
    -- Read-only: soft-object fields (music, cubemap, particles) are read but never written, and only plain values are shown.
    local fields = {}
    if type(row) == "table" then
        for k, v in pairs(row) do fields[#fields + 1] = { tostring(k), v } end
    else
        local def = fx_struct()
        if not def then return "(lighting row struct not found)" end
        pcall(function()
            def:ForEachProperty(function(p)
                local n = p:GetFName():ToString()
                local okv, v = pcall(function() return row[n] end)
                if okv then fields[#fields + 1] = { n, v } end
            end)
        end)
        if #fields == 0 then return "(row not readable: no fields)" end
    end
    local parts = {}
    for _, kv in ipairs(fields) do
        local k, v = kv[1], kv[2]
        local key = short_field(k)
        local wanted = not only
        if type(only) == "table" then for _, pat in ipairs(only) do if key:find(pat) then wanted = true end end
        elseif only then wanted = key:find(only) ~= nil end
        if wanted then
            local t, txt = type(v), nil
            if t == "number" then txt = string.format("%.3g", v)
            elseif t == "boolean" then txt = tostring(v)
            elseif t == "string" then txt = v
            else pcall(function() local s = v:ToString(); if type(s) == "string" then txt = s end end) end
            if txt then parts[#parts + 1] = key .. "=" .. txt end
        end
    end
    table.sort(parts)
    return table.concat(parts, "  ")
end

-- the fields the row list shows: sun, sky, fog, temperature, dynamic sky (field names of the native LevelFXData since v1.5.0)
local LIST_FIELDS = { "^DirLight_Intensity$", "^SkyLight_Intensity$", "^Fog_Density$", "^Fog_MaxOpacity$", "Temperature", "Dynamic" }

local function list_lighting()
    log("---- LIGHTING ROWS (DT_LevelFX)")
    local rows = lighting_rows()
    if not rows or #rows == 0 then log("  no row names could be read") return end
    for i, r in ipairs(rows) do
        log(string.format("  %3d  %-28s %s", i, r, fx_row_values(r, LIST_FIELDS)))
    end
    log(string.format("  %d rows. NUMPAD * / NUMPAD / = next / previous, NUMPAD . = back to the game's lighting", #rows))
end

local function step_lighting(delta)
    local pc = player_controller()
    if not pc then log("lighting browser: no controller") return end
    local rows = lighting_rows()
    if not rows or #rows == 0 then log("lighting browser: no row names could be read") return end
    if not browse.before then
        local function s(prop) local ok, v = pcall(function() return pc[prop]:ToString() end); return ok and v or nil end
        browse.before = { day = handle_name(pc, "Day_FX_Row"), night = handle_name(pc, "Night_FX_Row") }
    end
    browse.i = ((browse.i - 1 + delta) % #rows) + 1
    local r = rows[browse.i]
    log(string.format("---- LIGHTING %d/%d: %s", browse.i, #rows, r))
    -- the row name on screen: the sector name passed below stopped showing as a banner here in v1.5.0 (seen 6 November 2026)
    pcall(function() pc.Pawn:Client_DisplayWarningMessage(FText(string.format("Lighting %d/%d: %s", browse.i, #rows, r)), 1, false) end)
    if transition_to(pc, r, r, string.format("%s (%d/%d)", r, browse.i, #rows)) then
        log("  " .. fx_row_values(r))
        later(2000, function() fx_status("  2 s later") end)
    end
end

local function restore_browse()
    local pc = player_controller()
    local b = browse.before
    if not (pc and b and b.day and b.night) then log("lighting browser: nothing to put back") return end
    browse.before = nil
    transition_to(pc, b.day, b.night, "")
    log("lighting browser: back to " .. b.day .. " / " .. b.night)
end

-- The experiment keys (NUMPAD 0 / . / slash / *) are switched off: the Portal Hub now does the same thing itself on arrival and departure, and
-- pressing them as well would fight it. The functions above stay as a record of how each step was found (runs 1-6, 2026-10-14).
local EXPERIMENT_KEYS = false
if EXPERIMENT_KEYS then
    RegisterKeyBind(Key.NUM_ZERO, function() ExecuteInGameThread(add_test_row) end)
    RegisterKeyBind(Key.DECIMAL, function() ExecuteInGameThread(claim_test_level) end)
    RegisterKeyBind(Key.MULTIPLY, function() ExecuteInGameThread(release_test_level) end)
    if not pcall(function() RegisterKeyBind(Key.DIVIDE, function() ExecuteInGameThread(borrow_lighting) end) end) then log("NUMPAD / could not be bound") end
    log("experiment keys: NUMPAD 0 = add Test World level row, NUMPAD . = claim it in the Test World, NUMPAD / = borrow Stone Garden lighting, NUMPAD * = put everything back (memory only)")
end
if not EXPERIMENT_KEYS then
    RegisterKeyBind(Key.NUM_ZERO, function() ExecuteInGameThread(list_lighting) end)
    RegisterKeyBind(Key.MULTIPLY, function() ExecuteInGameThread(function() step_lighting(1) end) end)
    if not pcall(function() RegisterKeyBind(Key.DIVIDE, function() ExecuteInGameThread(function() step_lighting(-1) end) end) end) then log("NUMPAD / could not be bound") end
    RegisterKeyBind(Key.DECIMAL, function() ExecuteInGameThread(restore_browse) end)
    log("lighting keys: NUMPAD 0 = list every lighting row, NUMPAD * / NUMPAD / = next / previous row, NUMPAD . = back to the game's lighting")
end

------------------------------------------------------------------------------------------------------------------------
-- Leyak, NUMPAD - (read-only survey) and F4 (force a spawn) (17 October 2026). The Leyak is spawned by the AI director's
-- LeyakDirectorComponent (Abiotic_AIDirector_C_1 in the Facility map; its parent StalkingNpcDirector_ParentBP). From the object dump: it
-- has a RequiredWorldFlag (a story flag that must be set before she can appear), a StalkingTag, LeyakCooldown / TimeLastLeyakSpawn,
-- CanSpawn(), ActiveStalkingNPC, CurrentStalkingNpcTarget, DirectorDebugOn (the game's own on-screen debug messages) and
-- Server_ForceSpawn() (no parameters). F4 is the only key here that changes anything: it switches the director's debug messages
-- on and calls Server_ForceSpawn (untried: kept on its own key). Compare World B (Leyak safety zone) with World D (none).
------------------------------------------------------------------------------------------------------------------------
local function leyak_director()
    for _, d in ipairs(FindAllOf("LeyakDirectorComponent_C") or {}) do
        if d:IsValid() and not d:GetFullName():find("Default__") and not d:GetFullName():find("_GEN_VARIABLE") then return d end
    end
    return nil
end

local function leyak_survey(tag)
    log("---- LEYAK " .. (tag or "SURVEY"))
    local d = leyak_director()
    if not d then log("  no LeyakDirectorComponent in this world") return nil end
    log("  director: " .. d:GetFullName())
    local function get(prop) local ok, v = pcall(function() return d[prop] end); return ok and v or nil end
    local function name_of(v, field) local ok, s = pcall(function() return v[field]:ToString() end); return ok and s or "?" end
    local flag = get("RequiredWorldFlag")
    local flagRow = flag and name_of(flag, "RowName") or "?"
    local flagSet = "?"
    local pc = player_controller()
    local names = saved_flags()          -- the save's own list: flag handles have no DataTablePath since v1.5.0
    if names and #names > 0 then
        flagSet = "false"
        for _, n in ipairs(names) do
            if n == flagRow then flagSet = "true" end
        end
    end
    log(string.format("  required story flag: %s (set in this save: %s)", flagRow, flagSet))
    local st = get("StalkingTag")
    log("  stalking tag: " .. (st and name_of(st, "TagName") or "?"))
    local okC, can = pcall(function() return d:CanSpawn() end)
    log("  CanSpawn(): " .. (okC and tostring(can) or "call failed"))
    for _, p in ipairs({ "LeyakCooldown", "TimeLastLeyakSpawn", "LeyakViewCounter", "SuperTauntActive", "DirectorDebugOn", "ActiveLeyakContainmentID" }) do
        local v = get(p)
        local txt = type(v) == "number" and string.format("%.1f", v) or tostring(v)
        if type(v) ~= "number" and type(v) ~= "boolean" and v ~= nil then pcall(function() txt = v:ToString() end) end
        log(string.format("  %-24s %s", p, txt))
    end
    for _, p in ipairs({ "ActiveStalkingNPC", "CurrentStalkingNpcTarget" }) do
        local v = get(p)
        local okV, valid = pcall(function() return v and v:IsValid() end)
        log(string.format("  %-24s %s", p, (okV and valid) and v:GetFullName() or "none"))
    end
    local pawn = pc and pc.Pawn
    local me = nil
    if pawn and pawn:IsValid() then
        local okL, l = pcall(function() return pawn:K2_GetActorLocation() end)
        if okL then me = l; log(string.format("  player at %.0f, %.0f, %.0f", l.X, l.Y, l.Z)) end
    end
    -- every Leyak in the world and how far she is from the player (100 units = 1 m)
    local n = 0
    for _, a in ipairs(FindAllOf("NPC_Leyak_C") or {}) do
        if a:IsValid() and not a:GetFullName():find("Default__") then
            n = n + 1
            local okA, l = pcall(function() return a:K2_GetActorLocation() end)
            if okA and me then
                local dx, dy, dz = l.X - me.X, l.Y - me.Y, l.Z - me.Z
                local dist, flat = math.sqrt(dx * dx + dy * dy + dz * dz), math.sqrt(dx * dx + dy * dy)
                log(string.format("  Leyak %d at %.0f, %.0f, %.0f: %.1f m away (%.1f m sideways, %.1f m %s)", n, l.X, l.Y, l.Z,
                    dist / 100, flat / 100, math.abs(dz) / 100, dz >= 0 and "above" or "below"))
            else
                log(string.format("  Leyak %d: %s (location unknown)", n, a:GetFullName()))
            end
        end
    end
    if n == 0 then log("  no Leyak in the world right now") end
    -- her spawn is an EQS query over the nav mesh: list what nav data is loaded, so the zone and the nav mesh can be told apart
    for _, class in ipairs({ "RecastNavMesh", "NavMeshBoundsVolume" }) do
        local list = FindAllOf(class) or {}
        log(string.format("  %s objects: %d", class, #list))
        for i, a in ipairs(list) do
            if i > 12 then log("    ...") break end
            if valid(a) then log("    " .. a:GetFullName() .. " at " .. loc_text(a)) end
        end
    end
    return d
end

local function leyak_force()
    local d = leyak_survey("FORCE SPAWN (before)")
    if not d then return end
    pcall(function() d.DirectorDebugOn = true end)
    local ok, err = pcall(function() d:Server_ForceSpawn() end)
    log("  DirectorDebugOn set; Server_ForceSpawn(): " .. tostring(ok) .. (ok and "" or (" (" .. one_line(err) .. ")")))
    later(3000, function() leyak_survey("3 s after the force spawn") end)
end

RegisterKeyBind(Key.SUBTRACT, function() ExecuteInGameThread(function() leyak_survey() end) end)
if not pcall(function() RegisterKeyBind(Key.F4, function() ExecuteInGameThread(leyak_force) end) end) then log("F4 could not be bound") end
log("Leyak keys: NUMPAD - = Leyak director survey (read-only), F4 = force a Leyak spawn (and the game's director debug messages)")

------------------------------------------------------------------------------------------------------------------------
-- No-clip, F5 (18 October 2026), so the cheat-command mod is not needed for testing. Written from the engine's own character
-- functions: the player's collision off (SetActorEnableCollision), movement mode Flying (CharacterMovement:SetMovementMode 5) with the
-- engine's cheat-flying switch (bCheatFlying) and a faster fly speed. Pressing it again puts everything back and drops the player
-- (Falling, mode 3), and logs where they are. A new pawn (after dying) starts with collision on, so the next press switches no-clip on
-- for it. Changes only the local player.
-- CRD-016 (7 November 2026): turning the whole actor's collision off made much of the Facility vanish. The game loads and unloads its
-- sublevels from overlaps (LevelManagerInstance:OnPlayerEnterLevel / OnPlayerLeaveLevel(OverlappedActor, OtherActor) on its streaming
-- volumes), so with no collision every volume saw the player leave and hid its level. Now the capsule keeps its collision and its
-- overlaps: only the channels it blocks are switched to overlap (each one saved), so it passes through walls while the streaming
-- volumes still see it. Off puts each saved response back. Side effect: flying through a pad or a zone triggers it, as walking does.
-- If the capsule cannot be read, the old whole-actor switch is used and the log says so.
------------------------------------------------------------------------------------------------------------------------
local noclip = nil      -- { key = pawn name, fly = previous MaxFlySpeed, blocked = { channel numbers it blocked }, whole = true if the fallback ran }
local ECR_OVERLAP, ECR_BLOCK = 1, 2

-- switches every channel the capsule blocks to overlap; returns the list of switched channels, or nil if the capsule could not be read
local function capsule_pass_through(pawn)
    local cap = nil
    pcall(function() cap = pawn.CapsuleComponent end)
    if not (cap and cap:IsValid()) then return nil, "no capsule" end
    local blocked, readable = {}, 0
    for ch = 0, 31 do
        local ok, r = pcall(function() return cap:GetCollisionResponseToChannel(ch) end)
        if ok and type(r) == "number" then
            readable = readable + 1
            if r == ECR_BLOCK and pcall(function() cap:SetCollisionResponseToChannel(ch, ECR_OVERLAP) end) then blocked[#blocked + 1] = ch end
        end
    end
    if readable == 0 then return nil, "channels not readable" end
    return blocked, cap
end

local function capsule_restore(pawn, blocked)
    local cap = nil
    pcall(function() cap = pawn.CapsuleComponent end)
    if not (cap and cap:IsValid()) then return 0 end
    local n = 0
    for _, ch in ipairs(blocked) do
        if pcall(function() cap:SetCollisionResponseToChannel(ch, ECR_BLOCK) end) then n = n + 1 end
    end
    return n
end

-- one line at the top of the screen (the game's own player message: text, colour 0 green / 1 gray / 2 yellow / 3 red / 4 purple, beep)
local function say(msg, colour)
    local pc = player_controller()
    local pawn = pc and pc.Pawn
    if pawn and pawn:IsValid() then pcall(function() pawn:Client_DisplayWarningMessage(FText(msg), colour or 0, false) end) end
end

local function toggle_noclip()
    local pc = player_controller()
    local pawn = pc and pc.Pawn
    if not (pawn and pawn:IsValid()) then log("no-clip: no player pawn") return end
    local mv = pawn.CharacterMovement
    if not (mv and mv:IsValid()) then log("no-clip: the player has no movement component") return end
    local key = pawn:GetFName():ToString()
    local okL, l = pcall(function() return pawn:K2_GetActorLocation() end)
    local where = okL and string.format("%.0f, %.0f, %.0f", l.X, l.Y, l.Z) or "?"
    if not noclip or noclip.key ~= key then
        local okF, fly = pcall(function() return mv.MaxFlySpeed end)
        noclip = { key = key, fly = okF and fly or nil }
        local blocked, why = capsule_pass_through(pawn)
        local how
        if blocked then
            noclip.blocked = blocked
            how = string.format("capsule passes through, %d blocking channel(s) set to overlap: %s; overlaps kept for level streaming",
                #blocked, table.concat(blocked, " "))
        else
            noclip.whole = true
            local okC = pcall(function() pawn:SetActorEnableCollision(false) end)
            how = string.format("FALLBACK (%s): whole collision off: %s; sublevels may unload", tostring(why), tostring(okC))
        end
        pcall(function() mv.bCheatFlying = true end)
        local okM = pcall(function() mv:SetMovementMode(5, 0) end)                -- MOVE_Flying
        pcall(function() mv.MaxFlySpeed = 2000.0 end)
        log(string.format("no-clip ON at %s (%s; flying: %s, fly speed was %s)", where, how, tostring(okM), tostring(noclip.fly)))
        say("No-clip ON", 2)
    else
        if noclip.whole then
            pcall(function() pawn:SetActorEnableCollision(true) end)
        else
            local n = capsule_restore(pawn, noclip.blocked or {})
            log(string.format("no-clip: %d of %d channel(s) back to block", n, #(noclip.blocked or {})))
        end
        pcall(function() mv.bCheatFlying = false end)
        if noclip.fly then pcall(function() mv.MaxFlySpeed = noclip.fly end) end
        pcall(function() mv:SetMovementMode(3, 0) end)                            -- MOVE_Falling: lands and walks again
        noclip = nil
        log("no-clip OFF at " .. where)
        say("No-clip OFF", 1)
    end
end


------------------------------------------------------------------------------------------------------------------------
-- Save position, F2 (18 October 2026): where the player's feet are and which way they face, for typing into a world's loader Blueprint
-- (ArriveSpot / ArriveYaw, ExitSpot / ExitYaw) or config.lua. The spot is given in world coordinates and, when it lies inside one of the
-- hub's custom worlds (read from the hub's config.lua), also relative to that world's origin, which is what the Blueprint wants. Each
-- spot is logged, shown on screen and appended to Mods\PortalMaterialLab\saved_positions.txt.
------------------------------------------------------------------------------------------------------------------------
local HUB_CONFIG = "ue4ss/Mods/PortalHub/Scripts/config.lua"            -- relative to the game's Win64 folder (UE4SS's working folder)
local POSITIONS_FILE = "ue4ss/Mods/PortalMaterialLab/saved_positions.txt"
local savedCount = 0
local lastSpot = nil        -- the last F2 spot: { x, y, z (feet), yaw, n }

local function hub_worlds()
    local ok, cfg = pcall(dofile, HUB_CONFIG)
    if ok and type(cfg) == "table" and type(cfg.worlds) == "table" then return cfg.worlds end
    return {}
end

local function save_position()
    local pc = player_controller()
    local pawn = pc and pc.Pawn
    if not (pawn and pawn:IsValid()) then log("save position: no player pawn") return end
    local okL, l = pcall(function() return pawn:K2_GetActorLocation() end)
    if not okL then log("save position: location not readable") return end
    local half = 0
    pcall(function() half = pawn.CapsuleComponent:GetScaledCapsuleHalfHeight() end)
    local yaw = 0
    pcall(function() yaw = pc:GetControlRotation().Yaw end)
    yaw = math.floor(((yaw % 360) + 360) % 360 + 0.5)
    local x, y, z = math.floor(l.X + 0.5), math.floor(l.Y + 0.5), math.floor(l.Z - half + 0.5)      -- z = the feet (the floor)
    savedCount = savedCount + 1
    local line = string.format("%d  world %d, %d, %d  yaw %d", savedCount, x, y, z, yaw)
    local short = string.format("%d, %d, %d facing %d", x, y, z, yaw)
    for id, w in pairs(hub_worlds()) do
        local o = type(w) == "table" and w.origin
        local r = type(w) == "table" and tonumber(w.radius) or 100000
        if type(o) == "table" and tonumber(o[1]) and tonumber(o[2]) then
            local dx, dy, dz = x - o[1], y - o[2], z - (tonumber(o[3]) or 0)
            if dx * dx + dy * dy < r * r then
                line = line .. string.format("  |  in %s: %d, %d, %d  yaw %d  (ArriveSpot / ExitSpot = %d, %d, %d; Yaw = %d)", id, dx, dy, dz, yaw, dx, dy, dz, yaw)
                short = string.format("%s: %d, %d, %d facing %d", id, dx, dy, dz, yaw)
                break
            end
        end
    end
    log("position " .. line)
    local f = io.open(POSITIONS_FILE, "a")
    if f then f:write(os.date("%Y-%m-%d %H:%M:%S") .. "  " .. line .. "\n"); f:close() else log("save position: could not write " .. POSITIONS_FILE) end
    say(string.format("Position %d saved: %s", savedCount, short), 0)
    lastSpot = { x = x, y = y, z = z, yaw = yaw, n = savedCount }
end

-- F3: kill the player, for testing the respawn menu. The character only reacts to point and radial damage (it has no any-damage event) and
-- takes nothing from the engine's plain DamageType (6 November 2026: the hit went through, no damage), so this is a point hit of the game's
-- own DeathPit damage type, with no instigator to keep friendly-fire rules out of it. If the player is still alive a second later, the
-- character's IsDead is set and its OnRep_IsDead runs (Server_PerformDeathSequence alone did nothing on 6 November). The log shows the health.
local KILL_DAMAGE = 1000000.0
local KILL_TYPE = "/Game/Blueprints/DamageTypes/DamageType_DeathPit.DamageType_DeathPit_C"
local function is_dead(pawn)
    local ok, v = pcall(function() return pawn.IsDead end)
    return ok and v == true
end

local function total_health(pawn)
    local ok, v = pcall(function() return pawn:GetTotalHealth() end)
    return ok and tostring(v) or "?"
end

local function kill_type()
    local cls = StaticFindObject(KILL_TYPE)
    if valid(cls) then return cls end
    pcall(function() LoadAsset("/Game/Blueprints/DamageTypes/DamageType_DeathPit.DamageType_DeathPit") end)
    cls = StaticFindObject(KILL_TYPE)
    return valid(cls) and cls or nil
end

local function kill_player()
    local pc = player_controller()
    local pawn = pc and pc.Pawn
    if not valid(pawn) then log("kill: no player pawn (already dead?)") return end
    if is_dead(pawn) then log("kill: already dead") return end
    local lib, cls = StaticFindObject("/Script/Engine.Default__GameplayStatics"), kill_type()
    log("kill: health " .. total_health(pawn) .. ", damage type " .. (cls and "DeathPit" or "not found"))
    local steps = {
        { "point damage, no instigator", function() lib:ApplyPointDamage(pawn, KILL_DAMAGE, { X = 0, Y = 0, Z = 1 }, {}, nil, pawn, cls) end },
        { "IsDead and OnRep_IsDead", function() pawn.IsDead = true; pawn:OnRep_IsDead() end },
    }
    if not (valid(lib) and cls) then table.remove(steps, 1) end
    local function step(i)
        if i > 1 and (not valid(pawn) or is_dead(pawn)) then log("kill: dead") return end
        if i > #steps then log("kill: still alive after every step, health " .. total_health(pawn)) return end
        local ok, err = pcall(steps[i][2])
        log(string.format("kill: %s: %s, health %s%s", steps[i][1], tostring(ok), total_health(pawn), ok and "" or (" (" .. one_line(err) .. ")")))
        later(1000, function() step(i + 1) end)
    end
    step(1)
end

------------------------------------------------------------------------------------------------------------------------
-- CRD-006, the assessment after game update v1.5.0 (6 November 2026). Nothing here changes the game or the save.
-- Since v1.5.0 a flag handle is the native RowHandle: something at offset 0 that is not a property, then RowName. There is no
-- DataTablePath any more (see findings/game-update-2026-10.md); the hub (CRD-011) and the lab's NUMPAD 3 (CRD-016) pass RowName only.
--   PAGE UP    only reads of the kinds already used in this file: flags in this save, hub rows in the two tables the hub adds to,
--              ABFRowRegistrySubsystem.BaseTables (which tables the row registry manages), zones and pads with their flags.
--   PAGE DOWN  native calls not used before, on their own key: the flag library, the forms of a handle, and the registry's load order.
--              Each is logged before it runs, so a crash shows which one it was.
--   Pad use    a passive hook on AttemptTeleport logs which pad was used and whether its flag was set just after.
------------------------------------------------------------------------------------------------------------------------
local WORLD_FLAGS_PATH = "/Game/Blueprints/DataTables/DT_WorldFlags.DT_WorldFlags"
local BUFFS_PATH = "/Game/Blueprints/DataTables/BuffsDebuffs/DT_BuffsDebuffs.DT_BuffsDebuffs"
local FLAG_LIBRARY = "/Script/AbioticFactor.Default__WorldFlagHandleFunctionLibrary"
local TELEPORT_FN = "/Game/Blueprints/Environment/Teleporters/BP_Teleporter_ParentBP.BP_Teleporter_ParentBP_C:AttemptTeleport"
local HOMEWORLD_PAD = "/Game/Blueprints/Environment/Teleporters/BP_Teleporter_HomeWorld.BP_Teleporter_HomeWorld_C"
local GAME_FLAG = "TrainCompletedOnce"          -- a flag of the game's own, to compare with

local function row_names(dt)
    local names = {}
    pcall(function()
        local r = dt:GetRowNames()
        for i = 1, #r do names[#names + 1] = text_of(r[i]) end
    end)
    return names
end

local function has_row(dt, name)
    local ok, row = pcall(function() return dt:FindRow(name) end)
    return ok and row ~= nil
end

local function contains(list, value)
    for _, v in ipairs(list or {}) do
        if v == value then return true end
    end
    return false
end

-- rows of a table whose name matches, and the row count
local function table_report(label, path, pattern)
    local dt = StaticFindObject(path)
    if not valid(dt) then log("  " .. label .. ": not loaded") return nil end
    local names, ours = row_names(dt), {}
    for _, n in ipairs(names) do
        if n:find(pattern) then ours[#ours + 1] = n end
    end
    log(string.format("  %s: %d rows, matching %s: %s", label, #names, pattern, #ours > 0 and table.concat(ours, ", ") or "(none)"))
    return dt
end

-- the flag rows the hub uses, from the table, the zones and the save, so a row missing from the table still shows up
local function hub_flag_names()
    local names, seen = {}, {}
    local function add(n) if n and n:find("^PortalHub_") and not seen[n] then seen[n] = true; names[#names + 1] = n end end
    local dt = StaticFindObject(WORLD_FLAGS_PATH)
    if valid(dt) then
        for _, n in ipairs(row_names(dt)) do add(n) end
    end
    for _, z in ipairs(FindAllOf("Vignette_Zone_C") or {}) do
        if valid(z) then add(handle_row(z.PortalSicknessWorldFlag)) end
    end
    for _, n in ipairs(saved_flags() or {}) do add(n) end
    return names
end

local function flag_registry_survey()
    log("---- FLAG AND REGISTRY SURVEY")
    local fs = FindFirstOf("WorldFlagSubsystem")
    local loaded = "?"
    if valid(fs) then pcall(function() loaded = tostring(fs:HasWorldFlagsLoaded()) end) end
    local flags, total = saved_flags()
    log(string.format("  flags loaded: %s; set in this save: %d (%d readable)", loaded, total or 0, flags and #flags or 0))
    log(string.format("  %s set in this save: %s", GAME_FLAG, tostring(contains(flags, GAME_FLAG))))
    local flagTable = table_report("DT_WorldFlags", WORLD_FLAGS_PATH, "^PortalHub_")
    table_report("DT_Levels", LEVELS_TABLE, "^PortalHub_")
    for _, n in ipairs(hub_flag_names()) do
        log(string.format("  %s: row in DT_WorldFlags %s, set in this save %s", n, tostring(valid(flagTable) and has_row(flagTable, n)), tostring(contains(flags, n))))
    end
    local buffs = StaticFindObject(BUFFS_PATH)
    if valid(buffs) then
        log("  Debuff_PortalSickness row in DT_BuffsDebuffs: " .. tostring(has_row(buffs, "Debuff_PortalSickness")))
        table_report("DT_BuffsDebuffs", BUFFS_PATH, "[Ss]ick")
    else
        log("  DT_BuffsDebuffs: not loaded")
    end
    local reg = FindFirstOf("ABFRowRegistrySubsystem")
    if valid(reg) then
        local n, tables = 0, {}
        local ok = pcall(function()
            reg.BaseTables:ForEach(function(_, e)
                local dt = e:get()
                n = n + 1
                if valid(dt) then tables[#tables + 1] = dt:GetFName():ToString() end
            end)
        end)
        table.sort(tables)
        log(string.format("  row registry BaseTables: readable %s, %d table(s): %s", tostring(ok), n, table.concat(tables, ", ")))
        log(string.format("  DT_WorldFlags in BaseTables: %s, DT_LevelFX: %s, DT_Levels: %s", tostring(contains(tables, "DT_WorldFlags")),
            tostring(contains(tables, "DT_LevelFX")), tostring(contains(tables, "DT_Levels"))))
        local mods = 0
        pcall(function() reg.RootedModObjects:ForEach(function() mods = mods + 1 end) end)
        log("  row registry RootedModObjects: " .. mods)
    else
        log("  ABFRowRegistrySubsystem not found")
    end
    local pc = player_controller()
    local pawn = pc and pc.Pawn
    for _, z in ipairs(FindAllOf("Vignette_Zone_C") or {}) do
        if valid(z) and not z:GetFullName():find("Default__") then
            local row, inside = handle_row(z.PortalSicknessWorldFlag), "?"
            if valid(pawn) then pcall(function() inside = tostring(z.BuffVolume:IsOverlappingActor(pawn)) end) end
            log(string.format("  zone at %s: flag %s, set in this save %s, player inside %s", loc_text(z), row, tostring(contains(flags, row)), inside))
        end
    end
    for _, t in ipairs(FindAllOf("BP_Teleporter_HomeWorld_C") or {}) do
        if valid(t) then
            log("  a game pad's RequiredWorldFlag: row " .. handle_row(t.RequiredWorldFlag))
            local okP, path = pcall(function() return t.RequiredWorldFlag.DataTablePath:ToString() end)
            log("    its DataTablePath: " .. (okP and tostring(path) or ("not readable (" .. one_line(path) .. ")")))
            break
        end
    end
    local shown = 0
    for _, t in ipairs(FindAllOf("BP_Teleporter_ParentBP_C") or {}) do
        if valid(t) then
            local row, dest = "?", "?"
            pcall(function() row = handle_row(t.WorldFlagToTriggerOnUse) end)
            pcall(function() dest = t.DestinationTeleporterID:ToString() end)
            if row ~= "None" and row ~= "?" then
                shown = shown + 1
                log(string.format("  pad %s -> %s at %s sets %s (in this save %s)", tostring(pad_id(t)), dest, loc_text(t), row, tostring(contains(flags, row))))
            end
        end
    end
    log(string.format("  pads that set a flag: %d", shown))
    log("---- FLAG AND REGISTRY SURVEY done")
end

-- Runs one native call, logging it first (the log line survives a crash) and its result after.
local function probe(label, fn)
    log("  calling: " .. label)
    local ok, v = pcall(fn)
    if ok then log("    -> " .. value_text(v)) else log("    -> failed: " .. one_line(v)) end
    return ok, v
end

local function flag_native_probe()
    log("---- FLAG NATIVE PROBE (calls not used before)")
    local pc = player_controller()
    local fs = FindFirstOf("WorldFlagSubsystem")
    local lib = StaticFindObject(FLAG_LIBRARY)
    if not (pc and valid(fs) and valid(lib)) then log("  no controller, flag subsystem or flag library") return end
    probe("DoesWorldFlagRowExist " .. GAME_FLAG, function() return lib:DoesWorldFlagRowExist(FName(GAME_FLAG)) end)
    local names = hub_flag_names()
    for _, n in ipairs(names) do
        probe("DoesWorldFlagRowExist " .. n, function() return lib:DoesWorldFlagRowExist(FName(n)) end)
    end
    local all = {}
    local okA = probe("GetAllWorldFlagRowNames", function() return lib:GetAllWorldFlagRowNames(all) end)
    if okA then
        local ours = {}
        for i = 1, #all do
            local n = array_name(all[i])
            if n and n:find("^PortalHub_") then ours[#ours + 1] = n end
        end
        log(string.format("    %d names, Portal Hub ones: %s", #all, #ours > 0 and table.concat(ours, ", ") or "(none)"))
    end
    local n = names[1]
    if n then
        local okH, h = probe("Conv_NameToWorldFlag " .. n, function() return lib:Conv_NameToWorldFlag(FName(n)) end)
        if okH and h ~= nil then
            log("    handle row: " .. handle_row(h))
            probe("HasWorldFlag with the game's own handle", function() return fs:HasWorldFlag(pc, h) end)
        end
        -- the form the hub passes every 2 s, then (only if that one is refused) the same without the field that no longer exists
        local okT = probe("HasWorldFlag with the hub's table", function()
            return fs:HasWorldFlag(pc, { RowName = FName(n), DataTablePath = WORLD_FLAGS_PATH })
        end)
        if not okT then probe("HasWorldFlag with RowName only", function() return fs:HasWorldFlag(pc, { RowName = FName(n) }) end) end
    else
        log("  no Portal Hub flag known yet: walk near the portal room first")
    end
    local reg = FindFirstOf("ABFRowRegistrySubsystem")
    if valid(reg) then
        probe("IsSessionLoadOrderActive", function() return reg:IsSessionLoadOrderActive() end)
        probe("K2_GetResolvedLoadOrder (count)", function() return #reg:K2_GetResolvedLoadOrder() end)
    end
    log("---- FLAG NATIVE PROBE done")
end

-- Which pad was used, and what the save says just after. Only reads; the game's own teleport runs as usual.
local padUse = { hooked = false, at = {} }
local lastHubPad = nil      -- the last hub-room portal used: a Portal Hub pad (hub_*) or one of the game's own (H_*_Entrance)
local function pad_used(pad)
    if not valid(pad) then return end
    local id = tostring(pad_id(pad))
    local now = os.clock()
    if padUse.at[id] and now - padUse.at[id] < 1 then return end    -- the overlap can fire more than once per crossing
    padUse.at[id] = now
    if id:match("^hub_[A-C][1-4]$") or id:match("^H_.+_Entrance$") then lastHubPad = id end      -- same test as is_hub_room_pad
    local dest, row, active = "?", "?", "?"
    pcall(function() dest = pad.DestinationTeleporterID:ToString() end)
    pcall(function() row = handle_row(pad.WorldFlagToTriggerOnUse) end)
    pcall(function() active = tostring(pad.IsTeleporterActive) end)
    local buffs = {}                       -- BuffsToApplyOnUse: BuffDebuffRowHandle rows the pad gives (the true exit's reward, CRD-012)
    local okB = pcall(function() pad.BuffsToApplyOnUse:ForEach(function(_, el) buffs[#buffs + 1] = el:get().RowName:ToString() end) end)
    log(string.format("pad use: %s -> %s, active %s, sets flag %s, gives buffs %s", id, dest, active, row,
        not okB and "?" or (#buffs == 0 and "none" or table.concat(buffs, ", "))))
    if row == "None" or row == "?" then return end
    later(1500, function()
        log(string.format("pad use: 1.5 s after %s, flag %s set in this save: %s", id, row, tostring(contains(saved_flags(), row))))
    end)
end

-- INSERT: a Hub Exit preview. A teleporter pad at the last F2 spot (feet, facing the saved yaw) that leads to the last hub-room portal used, so
-- a spot for a world's Hub Exit can be tried in the game at once. One preview at a time: a new F2 spot moves it, the same spot removes it.
local TELEPORTER_CLASS = "/Game/Blueprints/Environment/Teleporters/BP_Teleporter_ParentBP.BP_Teleporter_ParentBP_C"
local PREVIEW_ID = "hub_exit_preview"
local PREVIEW_LOOK = "/Game/Particles/Niagara_Portal.Niagara_Portal"
local preview = { at = nil }
-- A portal standing in the hub room: a Portal Hub slot pad (hub_A3 ...) or one of the game's own (H_*_Entrance). Not the hub's other pads
-- (hub_B1_manual stands in a world, hub_mhe_* too, hub_failsafe is a hidden landing): counting those sent a preview into Far Garden (9 November).
local function is_hub_room_pad(id)
    return id ~= nil and (id:match("^hub_[A-C][1-4]$") or id:match("^H_.+_Entrance$")) and true or false
end
-- When no hub-room portal was used since the mods started (a Restart All Mods forgets it): the hub-room portal whose destination pad is
-- nearest to the player, which is the portal into the world the player stands in.
local function nearest_hub_room_pad()
    local pc = player_controller()
    local pawn = pc and pc.Pawn
    if not valid(pawn) then return nil end
    local here = pawn:K2_GetActorLocation()
    local pads, byId = {}, {}
    for _, t in ipairs(FindAllOf("BP_Teleporter_ParentBP_C") or {}) do
        if valid(t) then local id = pad_id(t); if id then pads[#pads + 1] = t; byId[id] = t end end
    end
    local best, bestD = nil, nil
    for _, t in ipairs(pads) do
        local id = pad_id(t)
        if is_hub_room_pad(id) then
            local okD, dest = pcall(function() return t.DestinationTeleporterID:ToString() end)
            local d = okD and byId[dest]
            if d then
                local l = d:K2_GetActorLocation()
                local dx, dy, dz = here.X - l.X, here.Y - l.Y, here.Z - l.Z
                local dd = dx * dx + dy * dy + dz * dz
                if not bestD or dd < bestD then best, bestD = id, dd end
            end
        end
    end
    return best, bestD and math.sqrt(bestD) / 100
end
local function remove_preview()
    local n = 0
    for _, t in ipairs(FindAllOf("BP_Teleporter_ParentBP_C") or {}) do
        if valid(t) and pad_id(t) == PREVIEW_ID then pcall(function() t:K2_DestroyActor() end); n = n + 1 end
    end
    preview.at = nil
    return n
end
-- MHE (Manual Hub Exit, CRD-012): the lab is a testing tool and does not ship, so a world's MHE is written into the hub's own
-- manual_exits.lua (installed copy; copy it back to the repo before installing the hub again, or the recorded spots are lost). The world is the
-- one whose arrival pad is nearest the spot (within MHE_NEAR_M): the game's portal worlds the config GUI offers, the Cabin, and any base-game
-- destination in the hub's config.lua. One line per world; a new spot replaces the old one. The file must keep its "return {" ... "}" shape.
local MHE_FILE = "ue4ss/Mods/PortalHub/Scripts/manual_exits.lua"
local MHE_NEAR_M = 1000     -- the Cabin's arrival pad is ~1.7 km from the hub room: 2 km would claim Facility spots for it
local MHE_WORLDS = { "anteverse_a_start", "fog_start", "train_start", "warehouse_start", "anteverse_b_start", "nightrealm_start_A", "salem_begin",
    "alps_start", "anteverse_c_start", "shadowgate_start", "INQ_Entrance", "botanical_present_01", "botanical_future_01", "wall_start",
    "island_start", "rise_start", "V_Snowglobe_Start", "signal_start", "VWinter_Start", "mirrorworld_start", "tile_entrance", "DistantShore",
    "H_Cabin_Start" }

-- INSERT in the portal room (within PORTAL_ROOM_M of one of the game's own hub-room portals) records the Failsafe Exit instead: where a player
-- stands after using an MHE whose world has no hub portal (the hub's first floor, in front of the door). Saved as failsafe in manual_exits.lua.
local PORTAL_ROOM_M = 30
local function in_portal_room(x, y, z)
    for _, t in ipairs(FindAllOf("BP_Teleporter_ParentBP_C") or {}) do
        local id = valid(t) and pad_id(t)
        if id and id:match("^H_.+_Entrance$") then
            local l = t:K2_GetActorLocation()
            local dx, dy, dz = x - l.X, y - l.Y, z - l.Z
            if math.sqrt(dx * dx + dy * dy + dz * dz) / 100 <= PORTAL_ROOM_M then return true end
        end
    end
    return false
end

local function mhe_world(x, y, z)
    local ids = {}
    for _, id in ipairs(MHE_WORLDS) do ids[id] = true end
    local ok, cfg = pcall(dofile, HUB_CONFIG)
    if ok and type(cfg) == "table" and type(cfg.portals) == "table" then
        local custom = type(cfg.worlds) == "table" and cfg.worlds or {}
        for _, pt in ipairs(cfg.portals) do
            if type(pt) == "table" and type(pt.destination) == "string" and not custom[pt.destination] then ids[pt.destination] = true end
        end
    end
    local best, bestD = nil, nil
    for _, t in ipairs(FindAllOf("BP_Teleporter_ParentBP_C") or {}) do
        local id = valid(t) and pad_id(t)
        if id and ids[id] then
            local l = t:K2_GetActorLocation()
            local dx, dy, dz = x - l.X, y - l.Y, z - l.Z
            local d = math.sqrt(dx * dx + dy * dy + dz * dz) / 100
            if not bestD or d < bestD then best, bestD = id, d end
        end
    end
    if best and bestD <= MHE_NEAR_M then return best, bestD end
    return nil, bestD, best
end

local function mhe_save(world, spot)
    local f = io.open(MHE_FILE, "rb")
    if not f then return false, "cannot read " .. MHE_FILE end
    local text = f:read("*a")
    f:close()
    local nl = text:find("\r\n", 1, true) and "\r\n" or "\n"
    local lines = {}
    for line in (text:gsub("\r\n", "\n") .. (text:sub(-1) == "\n" and "" or "\n")):gmatch("([^\n]*)\n") do lines[#lines + 1] = line end
    local open, close = nil, nil
    for i, line in ipairs(lines) do
        if not open and line:match("^%s*return%s*{%s*$") then open = i end
        if line:match("^%s*}%s*$") then close = i end
    end
    if not (open and close and close > open) then return false, MHE_FILE .. " does not have its return { ... } shape; not changed" end
    local keep, entries = {}, {}
    for i = open + 1, close - 1 do
        local key = lines[i]:match('^%s*%[?"?([%w_]+)"?%]?%s*=')
        if key then
            if key ~= world then entries[#entries + 1] = { key = key, line = lines[i] } end
        else
            keep[#keep + 1] = lines[i]
        end
    end
    entries[#entries + 1] = { key = world, line = string.format('    ["%s"] = { %d, %d, %d, %d },    -- MHE recorded %s', world, spot.x, spot.y, spot.z,
        spot.yaw, os.date("%Y-%m-%d %H:%M")) }
    table.sort(entries, function(a, b) return a.key:lower() < b.key:lower() end)
    local out = {}
    for i = 1, open do out[#out + 1] = lines[i] end
    for _, line in ipairs(keep) do out[#out + 1] = line end
    for _, en in ipairs(entries) do out[#out + 1] = en.line end
    for i = close, #lines do out[#out + 1] = lines[i] end
    local newText = table.concat(out, nl) .. nl
    local chunk = load(newText)
    local okL, t = pcall(chunk or error)
    if not (okL and type(t) == "table" and type(t[world]) == "table") then return false, "the new " .. MHE_FILE .. " would not load; not changed" end
    local w = io.open(MHE_FILE, "wb")
    if not w then return false, "cannot write " .. MHE_FILE end
    w:write(newText)
    w:close()
    return true, #entries
end

-- After an MHE is saved: the hub portals in exit mode "manual" that lead to that world, from the hub's config.lua (slot, and whether the
-- hub ignores a portal's own spot: mode 4 always uses the world's MHE). Their pads are hub_<slot without the dash>.
local function manual_portals(world)
    local out = {}
    local ok, cfg = pcall(dofile, HUB_CONFIG)
    if not (ok and type(cfg) == "table" and type(cfg.portals) == "table") then return out end
    for _, pt in ipairs(cfg.portals) do
        if type(pt) == "table" and pt.destination == world and type(pt.slot) == "string" then
            local m = pt.exits
            if m == 4 or (type(m) == "string" and m:lower() == "manual") then
                out[#out + 1] = { id = "hub_" .. pt.slot:gsub("-", ""), slot = pt.slot }
            end
        end
    end
    return out
end

-- Link a manual-mode hub portal and the preview directly, both ways, until the hub spawns its portals again (NUMPAD 1 or a mods restart),
-- when the hub's own manual portal at the saved MHE takes over.
local function link_preview(world)
    local pads = {}
    for _, t in ipairs(FindAllOf("BP_Teleporter_ParentBP_C") or {}) do
        local id = valid(t) and pad_id(t)
        if id then pads[id] = t end
    end
    local preview = pads[PREVIEW_ID]
    if not preview then return nil end
    for _, mp in ipairs(manual_portals(world)) do
        if pads[mp.id] then
            local ok = pcall(function()
                pads[mp.id].DestinationTeleporterID = FName(PREVIEW_ID)
                preview.DestinationTeleporterID = FName(mp.id)
            end)
            if ok then
                log("MHE: linked " .. mp.id .. " <-> " .. PREVIEW_ID .. " now; after NUMPAD 1 (or a mods restart) the hub's own manual portal at the MHE takes over")
                return mp.id                                -- one preview links with one hub portal
            end
        end
    end
    return nil
end

-- One MHE per world: a new one replaces the old portal at once (the hub's manual portal of a mode-4 hub portal to that world, unless it has its
-- own spot, and the hub's MHE portal of that world), so only the preview stands, linked; NUMPAD 1 then puts the hub's own portal in its place.
local function remove_old_mhe(world)
    local ids = { ["hub_mhe_" .. world] = true }
    for _, mp in ipairs(manual_portals(world)) do ids[mp.id .. "_manual"] = true end
    local gone = {}
    for _, t in ipairs(FindAllOf("BP_Teleporter_ParentBP_C") or {}) do
        local id = valid(t) and pad_id(t)
        if id and ids[id] then pcall(function() t:K2_DestroyActor() end); gone[#gone + 1] = id end
    end
    if #gone > 0 then log("MHE: removed the old portal(s) of " .. world .. ": " .. table.concat(gone, ", ") .. " (one MHE per world)") end
    return #gone
end

-- The first hub portal to a world in the hub's config.lua (hub_<slot>), which is where the hub's MHE of that world leads; nil if there is none.
local function hub_portal_for(world)
    local ok, cfg = pcall(dofile, HUB_CONFIG)
    if not (ok and type(cfg) == "table" and type(cfg.portals) == "table") then cfg = { portals = {} } end
    for _, pt in ipairs(cfg.portals) do
        if type(pt) == "table" and pt.destination == world and type(pt.slot) == "string" then return "hub_" .. pt.slot:gsub("-", "") end
    end
    local home = world:match("^H_(.+)_Start$")       -- the game's homes have their own hub-room portal
    if home then return "H_" .. home .. "_Entrance" end
    return nil
end

local function pad_exists(id)
    for _, t in ipairs(FindAllOf("BP_Teleporter_ParentBP_C") or {}) do if valid(t) and pad_id(t) == id then return true end end
    return false
end

local function hub_exit_preview()
    if not lastSpot then say("Hub Exit preview: save a spot with F2 first", 2) return end
    if preview.at == lastSpot.n then
        remove_preview()
        say("Hub Exit preview removed", 0)
        log("hub exit preview: removed (INSERT again with no new F2 spot)")
        return
    end
    remove_preview()
    -- what this spot is: the Failsafe Exit (portal room), a world's MHE, or neither; and so where the preview leads
    local failsafe = in_portal_room(lastSpot.x, lastSpot.y, lastSpot.z)
    if failsafe then                                   -- the Failsafe Exit is an invisible landing: no preview portal (one would lead somewhere)
        local okF, resF = mhe_save("failsafe", lastSpot)
        if okF then
            log(string.format("MHE: Failsafe Exit = { %d, %d, %d, %d } saved in %s; the hub uses it after NUMPAD 1 (no preview: it is invisible)",
                lastSpot.x, lastSpot.y, lastSpot.z, lastSpot.yaw, MHE_FILE))
            say("Failsafe Exit saved (NUMPAD 1 to use it)", 0)
        else
            log("MHE: Failsafe Exit not saved: " .. tostring(resF))
            say("Failsafe Exit not saved: " .. tostring(resF), 2)
        end
        return
    end
    local world, m, nearest = nil, nil, nil
    if not failsafe then world, m, nearest = mhe_world(lastSpot.x, lastSpot.y, lastSpot.z) end
    local dest, how = nil, ""
    if world then
        dest = hub_portal_for(world)
        if dest then
            how = " (the first hub portal to " .. world .. ", as the hub's MHE will)"
        elseif pad_exists("hub_failsafe") then
            dest, how = "hub_failsafe", " (no hub portal to " .. world .. ": the Failsafe Exit, as the hub's MHE will)"
        else
            dest, how = "None", " (no hub portal to " .. world .. "; after NUMPAD 1 the hub's MHE leads to the Failsafe Exit)"
        end
    else
        dest = lastHubPad
        if not dest then
            local near, mm = nearest_hub_room_pad()
            if near then dest, how = near, string.format(" (no hub-room portal used since the mods started; %s leads into the world %.0f m away)", near, mm) end
        end
        dest = dest or "None"
        if dest == "None" then how = " (no hub-room portal found, so it leads nowhere)" end
    end
    local ok, err = pcall(function()
        local w = nil
        pcall(function() w = require("UEHelpers").GetWorld() end)
        if not valid(w) then local pc = player_controller(); w = pc and pc:GetWorld() end
        if not valid(w) then error("no world") end
        local class = StaticFindObject(TELEPORTER_CLASS)
        if not valid(class) then error("teleporter class not found") end
        local pad = w:SpawnActor(class, { X = lastSpot.x, Y = lastSpot.y, Z = lastSpot.z }, { Pitch = 0.0, Yaw = lastSpot.yaw, Roll = 0.0 })
        if not valid(pad) then error("SpawnActor failed") end
        pad.MyTeleporterID = FName(PREVIEW_ID)
        pad.DestinationTeleporterID = FName(dest)
        pad.IsTeleporterActive = true
        pcall(function() pad:OnRep_IsTeleporterActive() end)
        pcall(function()
            local sys = StaticFindObject(PREVIEW_LOOK)
            if not valid(sys) then pcall(LoadAsset, PREVIEW_LOOK); sys = StaticFindObject(PREVIEW_LOOK) end
            if valid(sys) then pad.ParticleLoop:SetAsset(sys, true); pad.ParticleLoop:Activate(true) end
        end)
    end)
    if not ok then say("Hub Exit preview failed: " .. one_line(err), 2) log("hub exit preview failed: " .. one_line(err)) return end
    preview.at = lastSpot.n
    log(string.format("hub exit preview: portal at spot %d (%d, %d, %d facing %d), leads to %s%s", lastSpot.n, lastSpot.x, lastSpot.y, lastSpot.z,
        lastSpot.yaw, dest, how))
    say(string.format("Hub Exit preview at spot %d, leads to %s", lastSpot.n, dest), 0)
    if not world then
        log(string.format("MHE: spot %d is not within %d m of a world's arrival pad (nearest: %s, %s m); no MHE saved", lastSpot.n, MHE_NEAR_M,
            tostring(nearest), m and string.format("%.0f", m) or "?"))
        say("No MHE saved: this spot is not in a portal world", 2)
        return
    end
    local okS, res = mhe_save(world, lastSpot)
    if okS then
        log(string.format("MHE: %s = { %d, %d, %d, %d } saved in %s (%d MHE(s) in the file; arrival pad %.0f m away); the hub uses it after NUMPAD 1",
            world, lastSpot.x, lastSpot.y, lastSpot.z, lastSpot.yaw, MHE_FILE, res, m))
        remove_old_mhe(world)
        local linked = link_preview(world)
        local note = linked and (": " .. linked .. " now leads here (NUMPAD 1 makes it the hub's own)")
            or (dest == "None" and " (no hub portal: NUMPAD 1, then it leads to the Failsafe Exit)" or " (NUMPAD 1 to use it)")
        say(string.format("MHE for %s saved%s", world, note), 0)
    else
        log("MHE: not saved: " .. tostring(res))
        say("MHE not saved: " .. tostring(res), 2)
    end
end

-- The ids RegisterHook returns are kept so ModRef.OnUnload can take the hook off before Restart All Mods closes this Lua state (CRD-032):
-- the hub usually hooks AttemptTeleport first, and UE4SS drops a Blueprint function's hooks only with the mod that hooked it first.
local function hook_pads()
    if padUse.hooked then return end
    local ok, pre, post = pcall(RegisterHook, TELEPORT_FN, function(self) pad_used(self:get()) end)
    padUse.hooked = ok
    if ok and type(pre) == "number" and type(post) == "number" then padUse.hookIds = { pre, post } end
    log(ok and "pad use: logging every pad use" or ("pad use: hook failed: " .. one_line(pre)))
end
local function unhook_pads()
    if not padUse.hookIds then return end
    local ids = padUse.hookIds
    padUse.hookIds, padUse.hooked = nil, false
    local ok, err = pcall(UnregisterHook, TELEPORT_FN, ids[1], ids[2])
    log(ok and ("unloading: pad-use hook " .. ids[1] .. " unregistered") or ("unloading: pad-use hook could not be unregistered: " .. one_line(err)))
end
if not pcall(function() ModRef.OnUnload = unhook_pads end) then log("unload callback not available in this UE4SS") end

local function hook_pads_soon() later(5000, hook_pads) end
NotifyOnNewObject(HOMEWORLD_PAD, hook_pads_soon)
-- on Restart All Mods this file runs on UE4SS's own thread while the game runs: the object search waits for the game thread (CRD-032)
ExecuteInGameThread(function() if valid(FindFirstOf("BP_Teleporter_HomeWorld_C")) then hook_pads_soon() end end)

-- F7: infinite health for testing (CRD-031; the lab never ships). Sets the player character's own Invincible flag. While on, it is checked
-- every 2 s on the game thread and set again if a new character lacks it (after a load or a respawn). No hook and no async loop: a
-- generation number stops an old check chain when F7 is pressed again. The controller is found once and kept while it is valid: a
-- FindFirstOf every 2 s walks the whole object array, which stutters and can crash while a world streams in (CRD-032).
local invincible = { on = false, gen = 0, pc = nil }
local function current_pawn()
    local pc = invincible.pc
    if not (pc and pc:IsValid()) then
        pc = player_controller()
        invincible.pc = pc
    end
    local pawn = pc and pc.Pawn
    return valid(pawn) and pawn or nil
end
local function is_invincible(pawn)
    local ok, v = pcall(function() return pawn.Invincible end)
    return ok and v == true
end
local function set_invincible(pawn, on)
    return pcall(function() pawn.Invincible = on end)
end
local function invincible_check(gen)
    if not invincible.on or gen ~= invincible.gen then return end
    local pawn = current_pawn()
    if pawn and not is_invincible(pawn) then
        local ok = set_invincible(pawn, true)
        log("infinite health: set again on the current character (" .. tostring(ok) .. ")")
    end
    later(2000, function() invincible_check(gen) end)
end
local function toggle_invincible()
    local pawn = current_pawn()
    if not pawn then log("infinite health: no player character") say("Infinite health: no player character", 2) return end
    invincible.on = not invincible.on
    invincible.gen = invincible.gen + 1
    local ok, err = set_invincible(pawn, invincible.on)
    if not ok then
        invincible.on = false
        log("infinite health: could not set Invincible (" .. one_line(err) .. ")")
        say("Infinite health: could not be set", 2)
        return
    end
    log("infinite health " .. (invincible.on and "ON" or "OFF") .. " (Invincible = " .. tostring(is_invincible(pawn)) .. ", health " .. total_health(pawn) .. ")")
    say("Infinite health " .. (invincible.on and "ON" or "OFF"), invincible.on and 0 or 2)
    if invincible.on then invincible_check(invincible.gen) end
end

-- CRD-039 portal looks deep dive: one survey key and four visual-only test keys, all on the pad nearest the player (within 15 m).
-- Visual only: they change the pad's effect component on this machine, nothing is saved (hub pads come back fresh with the hub's
-- NUMPAD 1; the game's own pads go back on a reload). Each untried native call is named in the log just before it runs (CRD rule:
-- one untried call per key press), so a crash points at it.
--   /            look survey (read-only): pad, look, its PortalTexture variable, light, and every material slot of the effect
--   SCROLL LOCK  make a dynamic material instance of the ring: window looks (Default, Blue/Green/Redverse, Dark, Fog) put it in
--                User.PortalTexture at once; every other look gets an instance of its ring material, which U puts on the effect
--   U            SetMaterial(index, instance) on the effect: first the index the part order predicts, then the next one each press
--   .            next colour on that instance (PortalCenterColor / 2, ColorMultiplier, InnerColor / OuterColor, Color; Rift also User.Color)
--   ,            next picture (cube map) in that instance's window (PortalTexture, or PortalImage on window looks)
--   L            next overlay: a second look attached to the pad with only some of its parts on (mixing); the last step removes it
--   O / P        current overlay up / down 10 cm (with no overlay out: the nearest pad's own look up / down 10 cm);  M / N  overlay scale x1.1 / /1.1 (both reset when L moves on; values logged)
--   LEFT / RIGHT overlay sideways 10 cm (relative Y; X when I picked X);  I  picks the axis M / N scale: all, X, Y, Z
local LK = { pad = nil, mid = nil, slot = nil, route = nil, look = nil, colour = 0, picture = 0, overlay = 0, fx = nil }
LK.NEAR = 1500
LK.WINDOW_LOOKS = { Niagara_Portal = true, Niagara_Portal_Blueverse = true, Niagara_Portal_Greenverse = true, Niagara_Portal_Redverse = true,
    Niagara_Portal_Dark = true, Niagara_Portal_Fog = true }
LK.SURFACE = { "M_Portal_", "M_WorldPortal_Warehouse", "M_BlackHole_" }
LK.COLOUR_PARAMS = { "PortalCenterColor", "PortalCenterColor2", "ColorMultiplier", "InnerColor", "OuterColor", "Color" }
LK.COLOURS = {
    { n = "red", v = { R = 1.0, G = 0.05, B = 0.05, A = 1.0 } }, { n = "green", v = { R = 0.05, G = 1.0, B = 0.05, A = 1.0 } },
    { n = "blue", v = { R = 0.05, G = 0.1, B = 1.0, A = 1.0 } }, { n = "gold", v = { R = 1.0, G = 0.7, B = 0.1, A = 1.0 } },
    { n = "white", v = { R = 1.0, G = 1.0, B = 1.0, A = 1.0 } },
}
LK.CUBES = { "TC_Portal_Warehouse", "TC_Portal_Fog", "TC_Portal_Offices", "TC_Portal_Anteverse_A", "TC_H_Cabin", "TC_Portal_Alps",
    "TC_Portal_Torii", "TC_OrangeGlow", "TC_ZagTest" }
LK.VINES = { "Vine1", "Vine2", "Vine3", "Vine4", "Vine5", "Vine6", "Vine7", "Vine8" }
LK.OVERLAYS = {
    { look = "Niagara_Portal_Garden", keep = LK.VINES, off = { "portal", "sparks" } },
    { look = "Niagara_Portal_SnowFlurry", keep = { "Swirl", "snowflakes" }, off = { "Blackhole", "smoke", "SnowParticle01", "SnowParticle02" } },
    { look = "Niagara_Portal_Torii", keep = { "HangingParticulates" }, off = { "portal" } },
    { look = "Niagara_Portal_NightRDoor_2", keep = { "leaves001" }, off = { "portal", "sparks" } },
    { look = "Niagara_Portal_Friendly_Red", keep = { "sparks" }, off = { "portal" } },
}
LK.untried = function(call) log("  untried native call next: " .. call .. " (if the game crashes now, it was this call)") end
LK.obj = function(path)
    local o = StaticFindObject(path)
    if not valid(o) then pcall(LoadAsset, path); o = StaticFindObject(path) end
    return valid(o) and o or nil
end
LK.name = function(o)
    if not valid(o) then return "none" end
    local ok, s = pcall(function() return o:GetFName():ToString() end)
    return ok and s or "?"
end
LK.nearest_pad = function()
    local pc = player_controller()
    local pawn = pc and pc.Pawn
    if not valid(pawn) then return nil end
    local here = pawn:K2_GetActorLocation()
    local best, bestD = nil, nil
    for _, t in ipairs(FindAllOf("BP_Teleporter_ParentBP_C") or {}) do
        if valid(t) then
            local l = t:K2_GetActorLocation()
            local dx, dy, dz = here.X - l.X, here.Y - l.Y, here.Z - l.Z
            local d = math.sqrt(dx * dx + dy * dy + dz * dz)
            if d <= LK.NEAR and (not bestD or d < bestD) then best, bestD = t, d end
        end
    end
    return best, bestD
end
LK.target = function(tag)
    local pad, d = LK.nearest_pad()
    if not pad then log(tag .. ": no pad within 15 m") say("No pad within 15 m", 2) return nil end
    local pl = pad.ParticleLoop
    if not valid(pl) then log(tag .. ": pad " .. tostring(pad_id(pad)) .. " has no effect component") return nil end
    return pad, pl, LK.name(pl:GetAsset()), d
end
LK.survey = function()
    local pad, pl, look, d = LK.target("look survey")
    if not pad then return end
    log(string.format("---- LOOK SURVEY (/): pad %s, %.1f m away, look %s", tostring(pad_id(pad)), d / 100, look))
    local okT, tex = pcall(function() return pad.PortalTexture end)
    log("  pad's PortalTexture variable: " .. (okT and full_name(tex) or "unreadable"))
    local okL, c = pcall(function() return pad.PointLight.LightColor end)
    if okL and c then log(string.format("  light colour: %d, %d, %d", c.R or -1, c.G or -1, c.B or -1)) end
    local okR, rel = pcall(function()
        local l, r, s = pl.RelativeLocation, pl.RelativeRotation, pl.RelativeScale3D
        return string.format("at %.1f, %.1f, %.1f; turned pitch %.1f yaw %.1f roll %.1f; scale %.2f, %.2f, %.2f",
            l.X, l.Y, l.Z, r.Pitch, r.Yaw, r.Roll, s.X, s.Y, s.Z)
    end)
    log("  effect relative to its pad: " .. (okR and rel or "unreadable") .. " | pad turned " .. rot_text(pad) .. ", class " .. class_of(pad))
    local okN, n = pcall(function() return pl:GetNumMaterials() end)
    log("  effect material slots: " .. (okN and tostring(n) or "unreadable"))
    if okN and type(n) == "number" and n > 0 then
        LK.untried("NiagaraComponent:GetMaterial")
        for i = 0, n - 1 do
            local okM, m = pcall(function() return pl:GetMaterial(i) end)
            log(string.format("    slot %d: %s", i, okM and full_name(m) or ("error " .. one_line(m))))
        end
    end
    say("Look survey: " .. look .. " (see the log)")
end
LK.make_mid = function()
    local pad, pl, look = LK.target("material instance")
    if not pad then return end
    log("---- MATERIAL INSTANCE (SCROLL LOCK): pad " .. tostring(pad_id(pad)) .. ", look " .. look)
    LK.pad, LK.mid, LK.look, LK.colour, LK.picture = nil, nil, look, 0, 0
    if LK.WINDOW_LOOKS[look] then
        local okT, parent = pcall(function() return pad.PortalTexture end)
        if not (okT and valid(parent)) then parent = LK.obj("/Game/Particles/Materials/M_WorldPortal.M_WorldPortal") end
        local lib = StaticFindObject("/Script/Engine.Default__KismetMaterialLibrary")
        if not (valid(parent) and valid(lib)) then log("  window route: no parent material or no KismetMaterialLibrary") return end
        LK.untried("KismetMaterialLibrary:CreateDynamicMaterialInstance")
        local ok, mid = pcall(function() return lib:CreateDynamicMaterialInstance(pad, parent, FName("None"), 0) end)
        if not (ok and valid(mid)) then log("  window route: no instance (" .. one_line(mid) .. ")") return end
        local okS, err = pcall(function() pl:SetVariableMaterial(FName("User.PortalTexture"), mid) end)
        log("  window route: instance of " .. LK.name(parent) .. " put in User.PortalTexture: " .. (okS and "ok" or one_line(err)))
        LK.route, LK.slot = "window", nil
        LK.mid = mid
    else
        -- In game (14 Nov) the effect component reports 0 material slots, so its own CreateDynamicMaterialInstance returns nothing.
        -- Instead: an instance of the look's ring material, made on its own; U then puts it on the effect with SetMaterial.
        local ring = LK.ring(look)
        local parent = ring and LK.obj("/Game/Particles/Materials/" .. ring.mat .. "." .. ring.mat)
        local lib = StaticFindObject("/Script/Engine.Default__KismetMaterialLibrary")
        if not (valid(parent) and valid(lib)) then log("  ring route: no ring material known for this look, or no KismetMaterialLibrary") return end
        LK.untried("KismetMaterialLibrary:CreateDynamicMaterialInstance")
        local ok, mid = pcall(function() return lib:CreateDynamicMaterialInstance(pad, parent, FName("None"), 0) end)
        if not (ok and valid(mid)) then log("  ring route: no instance (" .. one_line(mid) .. ")") return end
        log("  ring route: instance of " .. ring.mat .. " made; press U to put it on the effect (expected ring index " .. ring.idx .. ")")
        LK.route, LK.slot, LK.tries = "ring", nil, 0
        LK.mid = mid
    end
    LK.pad = pad
    say("Material instance made (" .. LK.route .. ")" .. (LK.route == "ring" and ": press U to put it on" or ": now . for colours, , for pictures"))
end
-- The ring's own material per look and the material index the part order predicts (one material per part, parts in the system's order;
-- parts with no renderer may or may not count, so U steps on to the next index each press).
LK.RINGS = { Niagara_Portal_Friendly = { "M_Portal_Friendly", 0 }, Niagara_Portal_Friendly_Yellow = { "M_Portal_Friendly_Yellow", 0 },
    Niagara_Portal_Botanical_Green = { "M_Portal_Botanical_Green", 0 }, Niagara_Portal_Botanical_Red = { "M_Portal_Botanical_Red", 0 },
    Niagara_Portal_Door = { "M_WorldPortal_Warehouse", 0 }, Niagara_Portal_Garden = { "M_Portal_Garden", 0 }, Niagara_Portal_NightRDoor_2 = { "M_Portal_Arch", 0 },
    Niagara_Portal_Rift = { "M_Portal_Rift", 0 }, Niagara_Portal_Salem = { "M_Portal_Salem", 0 }, Niagara_Portal_Shadowgate2 = { "M_Portal_Shadowgate2", 0 },
    Niagara_Portal_Torii = { "M_Portal_Torii", 1 }, Niagara_Portal_SnowFlurry = { "M_BlackHole_SnowPortal", 5 }, Niagara_Portal_SunDisk = { "M_BlackHole_SunDisk", 5 } }
LK.ring = function(look)
    local r = LK.RINGS[look]
    if r then return { mat = r[1], idx = r[2] } end
    local colour = tostring(look):match("^Niagara_Portal_Friendly_(%a+)$")
    if colour then return { mat = "M_Portal_Friendly_" .. colour, idx = 1 } end
    return nil
end
LK.apply = function()
    if not LK.have_mid("apply") then return end
    if LK.route ~= "ring" then log("apply: this instance is in the window already (no U needed)") return end
    local pl = LK.pad.ParticleLoop
    if not valid(pl) then log("apply: the pad's effect is gone (respawned?): press SCROLL LOCK again") return end
    local ring = LK.ring(LK.look)
    local idx = (ring and ring.idx or 0) + LK.tries
    LK.tries = LK.tries + 1
    log("---- APPLY (U): instance on material index " .. idx .. " of " .. tostring(pad_id(LK.pad)) .. " (" .. tostring(LK.look) .. ")")
    LK.untried("NiagaraComponent:SetMaterial")
    local ok, err = pcall(function() pl:SetMaterial(idx, LK.mid) end)
    log("  " .. (ok and "set: watch which part changes (then . and , work on it); U again tries the next index" or one_line(err)))
    LK.slot = idx
    say("Applied on index " .. idx)
end
LK.have_mid = function(tag)
    if valid(LK.mid) and valid(LK.pad) then return true end
    log(tag .. ": press SCROLL LOCK at a pad first") say("Press SCROLL LOCK at a pad first", 2)
    return false
end
LK.next_colour = function()
    if not LK.have_mid("colour") then return end
    LK.colour = LK.colour % #LK.COLOURS + 1
    local c = LK.COLOURS[LK.colour]
    log("---- COLOUR (.): " .. c.n .. " on " .. tostring(pad_id(LK.pad)) .. " (" .. tostring(LK.look) .. ", " .. LK.route .. ")")
    LK.untried("MaterialInstanceDynamic:SetVectorParameterValue")
    for _, p in ipairs(LK.COLOUR_PARAMS) do
        local ok, err = pcall(function() LK.mid:SetVectorParameterValue(FName(p), c.v) end)
        if not ok then log("  " .. p .. ": " .. one_line(err)) end
    end
    if tostring(LK.look):find("Rift", 1, true) then
        local pl = LK.pad.ParticleLoop
        local v = { R = c.v.R * 6, G = c.v.G * 6, B = c.v.B * 6, A = 1.0 }
        local ok = valid(pl) and pcall(function() pl:SetVariableLinearColor(FName("User.Color"), v) end)
        log("  Rift: User.Color x6 too: " .. tostring(ok))
    end
    log("  set (a parameter the material lacks is ignored silently): watch the ring")
    say("Colour: " .. c.n)
end
LK.next_picture = function()
    if not LK.have_mid("picture") then return end
    LK.picture = LK.picture % #LK.CUBES + 1
    local name = LK.CUBES[LK.picture]
    local cube = LK.obj("/Game/Particles/RenderTargets/" .. name .. "." .. name)
    local param = LK.route == "window" and "PortalImage" or "PortalTexture"
    log("---- PICTURE (,): " .. name .. " into " .. param .. " on " .. tostring(pad_id(LK.pad)) .. " (" .. tostring(LK.look) .. ")")
    if not cube then log("  cube map not found") return end
    LK.untried("MaterialInstanceDynamic:SetTextureParameterValue")
    local ok, err = pcall(function() LK.mid:SetTextureParameterValue(FName(param), cube) end)
    log("  " .. (ok and "set: watch the window" or one_line(err)))
    say("Picture: " .. name)
end
LK.next_overlay = function()
    if valid(LK.fx) then
        local ok = pcall(function() LK.fx:K2_DestroyComponent(LK.fx) end)
        log("---- OVERLAY (L): previous overlay removed: " .. tostring(ok))
    end
    LK.fx = nil
    LK.fit_reset()
    LK.overlay = LK.overlay % (#LK.OVERLAYS + 1) + 1
    if LK.overlay > #LK.OVERLAYS then log("---- OVERLAY (L): off") say("Overlay off") return end
    local o = LK.OVERLAYS[LK.overlay]
    LK.fx_label = o.look
    local pad, pl, look = LK.target("overlay")
    if not pad then return end
    local sys = LK.obj("/Game/Particles/" .. o.look .. "." .. o.look)
    local lib = StaticFindObject("/Script/Niagara.Default__NiagaraFunctionLibrary")
    log("---- OVERLAY (L): " .. o.look .. " (keep " .. table.concat(o.keep, ", ") .. ") on " .. tostring(pad_id(pad)) .. " (" .. look .. ")")
    if not (sys and valid(lib)) then log("  overlay look or NiagaraFunctionLibrary not found") return end
    LK.untried("NiagaraFunctionLibrary:SpawnSystemAttached")
    local ok, comp = pcall(function()
        -- System, AttachTo, socket, Location, Rotation, LocationType 0 = keep relative offset, bAutoDestroy, bAutoActivate, pooling 0 = none, bPreCullCheck
        return lib:SpawnSystemAttached(sys, pl, FName("None"), { X = 0, Y = 0, Z = 0 }, { Pitch = 0, Yaw = 0, Roll = 0 }, 0, false, true, 0, false)
    end)
    if not (ok and valid(comp)) then log("  no overlay (" .. one_line(comp) .. ")") return end
    LK.fx = comp
    for _, part in ipairs(o.off) do
        local okE, err = pcall(function() comp:SetEmitterEnable(FName(part), false) end)
        if not okE then log("  part off " .. part .. ": " .. one_line(err)) end
    end
    log("  attached; parts off: " .. table.concat(o.off, ", ") .. ". Watch the pad: its own look plus only those parts")
    say("Overlay: " .. o.look:gsub("Niagara_Portal_", ""))
end
-- Overlay fit (LuciDin, 14 Nov): O / P move the current overlay up / down 10 cm, M / N scale it x1.1 / /1.1 (sprite parts ignore scale,
-- mesh parts such as Garden's vines may follow it). Reset to 0 cm, x1.0 when L moves on; each press logs the values to note a good fit.
-- Per axis (LuciDin, 14 Nov): LEFT / RIGHT move it 10 cm sideways (relative Y, or X when I has picked X), I picks the axis M / N scale
-- (all, X, Y, Z). All values reset when L moves on.
LK.AXES = { "all", "X", "Y", "Z" }
LK.fit_reset = function() LK.ox, LK.oy, LK.oz, LK.sx, LK.sy, LK.sz, LK.axis = 0, 0, 0, 1.0, 1.0, 1.0, 1 end
LK.fit_reset()
LK.fit_text = function()
    return string.format("offset X %+d Y %+d Z %+d cm, scale X %.2f Y %.2f Z %.2f (M/N axis: %s)", LK.ox, LK.oy, LK.oz, LK.sx, LK.sy, LK.sz, LK.AXES[LK.axis])
end
LK.need_fx = function(tag)
    if valid(LK.fx) then return true end
    log("overlay " .. tag .. ": no overlay (press L first)") say("Press L first", 2)
    return false
end
LK.place = function(tag)
    LK.untried("SceneComponent:K2_SetRelativeLocation")
    local ok, err = pcall(function() LK.fx:K2_SetRelativeLocation({ X = LK.ox, Y = LK.oy, Z = LK.oz }, false, {}, true) end)
    log("---- OVERLAY FIT (" .. tag .. "): " .. tostring(LK.fx_label) .. ": " .. LK.fit_text() .. (ok and "" or (" FAILED: " .. one_line(err))))
    say("Overlay " .. LK.fit_text())
end
-- With no overlay out, O / P move the nearest pad's own effect (its look) instead (LuciDin, 14 Nov: hub portals sit too high; the
-- game's Stone Garden pad has its effect at 138.3 cm, the Blueprint default is 158). Only the look moves: base, trigger, light stay.
LK.padfx = { pl = nil, id = nil, base = nil, dz = 0 }
LK.pad_height = function(dz)
    local pad, pl, look = LK.target("portal height")
    if not pad then return end
    local id = pad_id(pad)
    local function addr(o) local ok, a = pcall(function() return o:GetAddress() end); return ok and a or o end
    if not (valid(LK.padfx.pl) and LK.padfx.id == id and addr(LK.padfx.pl) == addr(pl)) then
        local okB, b = pcall(function() local l = pl.RelativeLocation; return { X = l.X, Y = l.Y, Z = l.Z } end)
        if not okB then log("portal height: the effect's position can't be read (" .. one_line(b) .. ")") return end
        LK.padfx = { pl = pl, id = id, base = b, dz = 0 }
    end
    local f = LK.padfx
    f.dz = f.dz + dz
    local ok, err = pcall(function() pl:K2_SetRelativeLocation({ X = f.base.X, Y = f.base.Y, Z = f.base.Z + f.dz }, false, {}, true) end)
    local text = string.format("effect at %.1f cm above the pad (was %.1f, offset %+d cm)", f.base.Z + f.dz, f.base.Z, f.dz)
    log("---- PORTAL HEIGHT (O/P): " .. tostring(id) .. " (" .. look .. "): " .. text .. (ok and "" or (" FAILED: " .. one_line(err))))
    say(string.format("Portal look %+d cm (%.1f)", f.dz, f.base.Z + f.dz))
end
-- Look heights (CRD-041, LuciDin 14 Nov: "get the heights of each portal"): ; puts the next of the 32 looks on the nearest pad
-- (ParticleLoop:SetAsset, as the hub does) and moves it to that look's height; with ; in use on that pad, O / P change the CURRENT
-- look's height. Heights are kept per look (absolute cm above the pad) for the whole session, across pads, and start at LuciDin's
-- picks where he has one, else at the pad's own height. Each change logs one LOOK HEIGHT line, which
-- tools/dev/portal_heights_from_log.py reads into docs/portal-heights.csv. Visual only; hub NUMPAD 1 respawns hub pads.
LK.LOOKS = { "Niagara_Portal", "Niagara_Portal_Blueverse", "Niagara_Portal_Botanical_Green", "Niagara_Portal_Botanical_Red",
    "Niagara_Portal_Dark", "Niagara_Portal_Door", "Niagara_Portal_Fog", "Niagara_Portal_Friendly",
    "Niagara_Portal_Friendly_Black", "Niagara_Portal_Friendly_Blue", "Niagara_Portal_Friendly_Brown",
    "Niagara_Portal_Friendly_Cyan", "Niagara_Portal_Friendly_Glitched", "Niagara_Portal_Friendly_Green",
    "Niagara_Portal_Friendly_Lime", "Niagara_Portal_Friendly_Orange", "Niagara_Portal_Friendly_Pink",
    "Niagara_Portal_Friendly_Purple", "Niagara_Portal_Friendly_Red", "Niagara_Portal_Friendly_White",
    "Niagara_Portal_Friendly_Yellow", "Niagara_Portal_Garden", "Niagara_Portal_Greenverse",
    "Niagara_Portal_NightRDoor_2", "Niagara_Portal_Redverse", "Niagara_Portal_Rift",
    "Niagara_Portal_Salem", "Niagara_Portal_Shadowgate2", "Niagara_Portal_SnowFlurry", "Niagara_Portal_SunDisk",
    "Niagara_Portal_Tiny", "Niagara_Portal_Torii" }
LK.PICKS = { Niagara_Portal_Friendly_Red = 108, Niagara_Portal = 118, Niagara_Portal_Botanical_Red = 138, Niagara_Portal_Door = 158 }
-- Starting heights from the sheet (LuciDin, 14 Nov: a relaunch must not lose the heights set so far): a copy of docs/portal-heights.csv
-- put next to the lab as portal-heights.csv; its "LuciDin's height cm" column wins over the picks above. Read once at load; optional.
LK.SHEET_FILE = "ue4ss/Mods/PortalMaterialLab/portal-heights.csv"
LK.sheet = {}
LK.read_sheet = function()
    local f = io.open(LK.SHEET_FILE, "rb")
    if not f then log("look heights: no portal-heights.csv next to the lab (starting heights: picks, else the pad's own)") return end
    local n = 0
    for raw in f:lines() do
        local line = raw:gsub("^\239\187\191", ""):gsub("\r$", "")
        local look, height = line:match('^"?(Niagara_Portal[%w_]*)"?,[^,]*,"?%s*(-?[%d.]+)%s*"?,')
        if look and tonumber(height) then LK.sheet[look] = tonumber(height); n = n + 1 end
    end
    f:close()
    log("look heights: " .. n .. " starting heights read from portal-heights.csv")
end
LK.read_sheet()
LK.heights = {}
LK.cyc = { pl = nil, id = nil, base = nil, idx = 0 }
LK.addr = function(o) local ok, a = pcall(function() return o:GetAddress() end); return ok and a or o end
LK.cyc_on = function(pad, pl)
    return valid(LK.cyc.pl) and LK.cyc.id == pad_id(pad) and LK.addr(LK.cyc.pl) == LK.addr(pl)
end
LK.height_line = function(look)
    local c = LK.cyc
    local h = LK.heights[look]
    return string.format("---- LOOK HEIGHT: %s | game default %.1f cm | set %.1f cm | offset %+.1f cm | pad %s (%d/%d)",
        look, c.base.Z, h, h - c.base.Z, tostring(c.id), c.idx, #LK.LOOKS)
end
LK.set_height = function(look, tag)
    local c = LK.cyc
    local h = LK.heights[look]
    local ok, err = pcall(function() c.pl:K2_SetRelativeLocation({ X = c.base.X, Y = c.base.Y, Z = h }, false, {}, true) end)
    log(LK.height_line(look) .. (ok and "" or (" FAILED: " .. one_line(err))))
    say(string.format("%s: %.0f cm (%s)", look:gsub("^Niagara_Portal_?", ""):gsub("^$", "Default"), h, tag))
end
LK.height_table = function()
    log("---- LOOK HEIGHTS so far (" .. tostring(LK.cyc.id) .. "):")
    for _, look in ipairs(LK.LOOKS) do
        if LK.heights[look] then log(string.format("  %s = %.1f cm", look, LK.heights[look])) end
    end
end
LK.next_look = function()
    local pad, pl, look = LK.target("look heights")
    if not pad then return end
    local c = LK.cyc
    if not LK.cyc_on(pad, pl) then
        local okB, b = pcall(function() local l = pl.RelativeLocation; return { X = l.X, Y = l.Y, Z = l.Z } end)
        if not okB then log("look heights: the effect's position can't be read (" .. one_line(b) .. ")") return end
        local start = 0
        for i, n in ipairs(LK.LOOKS) do if n == look then start = i end end
        LK.cyc = { pl = pl, id = pad_id(pad), base = b, idx = start }
        c = LK.cyc
        log(string.format("---- LOOK HEIGHTS (;): pad %s, its own look %s, game default height %.1f cm; ; steps through all %d looks, O / P set each one's height",
            tostring(c.id), look, b.Z, #LK.LOOKS))
    end
    if c.idx >= #LK.LOOKS then LK.height_table() end
    c.idx = c.idx % #LK.LOOKS + 1
    local name = LK.LOOKS[c.idx]
    local sys = LK.obj("/Game/Particles/" .. name .. "." .. name)
    if not sys then log("look heights: look not found: " .. name) return end
    local ok, err = pcall(function() pl:SetAsset(sys, true); pl:Activate(true) end)
    if not ok then log("look heights: SetAsset " .. name .. " failed: " .. one_line(err)) return end
    if not LK.heights[name] then LK.heights[name] = LK.sheet[name] or LK.PICKS[name] or c.base.Z end
    LK.set_height(name, ";")
end
LK.nudge = function(dz)
    if not valid(LK.fx) then
        local pad = LK.nearest_pad()
        local plv = pad and pad.ParticleLoop
        if pad and valid(plv) and LK.cyc_on(pad, plv) and LK.cyc.idx > 0 then
            local name = LK.LOOKS[LK.cyc.idx]
            LK.heights[name] = LK.heights[name] + dz
            LK.set_height(name, dz > 0 and "O" or "P")
            return
        end
        LK.pad_height(dz)
        return
    end
    LK.oz = LK.oz + dz
    LK.place("O/P")
end
-- Shift + O / P = 1 cm steps (LuciDin, 14 Nov: a modifier is wanted here; his veto of the no-modifier rule). UE4SS may also fire the
-- plain O bind on Shift + O, so presses are gathered for 40 ms on the game thread and the finest step wins: one move per press.
LK.STEP_WINDOW_MS = 40
LK.step_press = function(dz)
    if LK.step_pending then
        if math.abs(dz) < math.abs(LK.step_pending) then LK.step_pending = dz end
        return
    end
    LK.step_pending = dz
    later(LK.STEP_WINDOW_MS, function()
        local step = LK.step_pending
        LK.step_pending = nil
        if step then LK.nudge(step) end
    end)
end
LK.side = function(d)
    if not LK.need_fx("side") then return end
    if LK.AXES[LK.axis] == "X" then LK.ox = LK.ox + d else LK.oy = LK.oy + d end
    LK.place("LEFT/RIGHT")
end
LK.next_axis = function()
    LK.axis = LK.axis % #LK.AXES + 1
    log("---- OVERLAY FIT (I): M / N now scale " .. LK.AXES[LK.axis] .. (LK.AXES[LK.axis] == "X" and "; LEFT / RIGHT move along X" or ""))
    say("Scale axis: " .. LK.AXES[LK.axis])
end
LK.rescale = function(f)
    if not LK.need_fx("scale") then return end
    local a = LK.AXES[LK.axis]
    if a == "all" or a == "X" then LK.sx = LK.sx * f end
    if a == "all" or a == "Y" then LK.sy = LK.sy * f end
    if a == "all" or a == "Z" then LK.sz = LK.sz * f end
    LK.untried("SceneComponent:SetRelativeScale3D")
    local ok, err = pcall(function() LK.fx:SetRelativeScale3D({ X = LK.sx, Y = LK.sy, Z = LK.sz }) end)
    log("---- OVERLAY FIT (M/N): " .. tostring(LK.fx_label) .. ": " .. LK.fit_text() .. (ok and "" or (" FAILED: " .. one_line(err))))
    say("Overlay " .. LK.fit_text())
end
-- Look scale, facing and grey tint (CRD-042, LuciDin 14 Nov: "research altering the scale (X/Y and both) as well as the billboarding",
-- "a Grayscale version of the portals that RGB values can be passed on to (test Friendly and Default first)"). Dev only, visual only.
-- [ switches what the look keys do: overlay (CRD-039, as before) -> own (the nearest pad's OWN look) -> tint (grey ring in a window).
--   own:  M / N scale the pad's own effect x1.1 / /1.1 on the axis I picks (all, X, Y, Z); LEFT / RIGHT turn it 15 degrees (all or Z =
--         yaw, X = roll, Y = pitch); O / P height as before; SCROLL LOCK puts scale and turn back; / lists the look's renderers (ring
--         mesh or sprite, facing, alignment); U writes the look's RING renderer's next facing mode, the next U restarts the effect
--         (one untried call per press). A run-time edit of the look's asset: every pad with that look changes until the game restarts;
--         U on round to the start puts it back.
--   tint: SCROLL LOCK puts the next ring material (Friendly White, Friendly, Garden, Torii, ...) as an instance into a WINDOW look's
--         User.PortalTexture (Default, Blue/Green/Redverse, Dark, Fog); . steps the tint (white, red, green, blue, gold, purple, cyan):
--         the ring's own colours turned grey, times the RGB; , puts a picture into that ring's PortalTexture (its faint layer).
-- Enum values (UE 5.4): mesh FacingMode 0 Default, 1 Velocity, 2 CameraPosition, 3 CameraPlane; sprite FacingMode 0 FaceCamera,
-- 1 FaceCameraPlane, 2 CustomFacingVector, 3 FaceCameraPosition, 4 FaceCameraDistanceBlend; sprite Alignment 0 Unaligned,
-- 1 VelocityAligned, 2 CustomAlignment, 3 Automatic.
LK.MODES = { "overlay", "own", "tint", "mesh", "stills", "rings", "colours", "variants", "sizes", "effects" }   -- stills: CRD-046; rings: its grey rings-only pass, CRD-047; colours and variants: CRD-048 (below the mode switch); effects: CRD-055
LK.mode = 1
LK.mode_name = function() return LK.MODES[LK.mode] end
LK.next_mode = function()
    LK.mode = LK.mode % #LK.MODES + 1
    local m = LK.mode_name()
    local help = {
        overlay = "M/N scale and LEFT/RIGHT move the overlay (L), O/P its height (CRD-039)",
        own = "M/N scale and LEFT/RIGHT turn the nearest pad's own look (I picks the axis), SCROLL LOCK resets, / renderers, U ring facing (global)",
        tint = "SCROLL LOCK next ring in a window look, . next tint, , picture in that ring, M / N ring size",
        mesh = "SCROLL LOCK builds a ring on a plain 3D shape (SM_Portal) step by step, then next ring; . tint, , picture, M/N scale and LEFT/RIGHT turn (I = axis), O/P height, L next shape (oval / square), U back face on / off, Shift + U removes it",
        stills = "SCROLL LOCK: camera at the nearest pad, its view, one test shot, then every design shot in turn; M/N distance, O/P height, LEFT/RIGHT other side, PAUSE ends (CRD-046)",
        rings = "as stills, but only the 34 rings (24 Geo + 10 game rings), each grey (its colours at their own grey levels, as the hub draws a design with no colour), camera starting at 439 cm / -20 cm (CRD-047)",
        colours = "as rings, but each ring shot 8 times: grey, then the editor's 7 preset colours (Red Orange Yellow Green Blue Indigo Violet) by the hub's formula (grey level x colour); then the 4 portal types (Black Hole, Lightning Sphere, Tiny, Rift in their default and the 7 colours): 304 shots, about 16 min (CRD-048); Shift + SCROLL LOCK after the test shot: only Rift's 8 (CRD-050)",
        sizes = "as stills, but only the 9 game looks whose ring the Designer offers, each with every part but its ring off, then that ring on our plane at 1.8 m: 19 shots on black for make_previews.py to measure the game portals' own width and height (CRD-048)",
        effects = "L next effect, Shift + L the one before; U its facing (U again restarts it), Shift + U its alignment (sprites): one effect of a game look (vines, ivy, petals, sparks, smoke, lightning, snow ...) on the nearest pad (a Designer portal), every other part of that look off; O/P height, LEFT/RIGHT sideways, M/N scale (I = axis); after the last, off (CRD-055)",
        variants = "Black Hole / Rift / Tiny survey on the nearest pad: SCROLL LOCK next candidate (9; Rift D = our own colourable crack, CRD-050), . next colour, , Tiny A's window material / Tiny C's or Rift D's setting, LEFT/RIGHT that setting, / measure our mesh, M/N size, O/P height, U our mesh inside out, I turn to face me, PAUSE ends and puts the pad back (CRD-048)",
    }
    log("---- LOOK KEYS MODE ([): " .. m .. ": " .. help[m])
    say("Look keys: " .. m)
end
LK.MESH_FACING = { [0] = "Default", "Velocity", "CameraPosition", "CameraPlane" }
LK.SPRITE_FACING = { [0] = "FaceCamera", "FaceCameraPlane", "CustomFacingVector", "FaceCameraPosition", "FaceCameraDistanceBlend" }
LK.SPRITE_ALIGN = { [0] = "Unaligned", "VelocityAligned", "CustomAlignment", "Automatic" }
-- part names compared in lower case: in game they read "Portal", "Sparks" (the cooked file says "portal_0"), seen 14 Nov
LK.RING_PARTS = { portal = true, portalmap = true, blackhole = true, rift = true }

-- own look: scale and turn ------------------------------------------------------------------------------------------------------
LK.own = { pl = nil, id = nil, base = nil, rot = nil, sx = 1, sy = 1, sz = 1, pitch = 0, yaw = 0, roll = 0 }
LK.own_target = function(tag)
    local pad, pl, look = LK.target(tag)
    if not pad then return nil end
    local o = LK.own
    if not (valid(o.pl) and o.id == pad_id(pad) and LK.addr(o.pl) == LK.addr(pl)) then
        local okS, s = pcall(function() local v = pl.RelativeScale3D; return { X = v.X, Y = v.Y, Z = v.Z } end)
        local okR, r = pcall(function() local v = pl.RelativeRotation; return { Pitch = v.Pitch, Yaw = v.Yaw, Roll = v.Roll } end)
        if not (okS and okR) then log(tag .. ": the effect's scale or turn can't be read") return nil end
        LK.own = { pl = pl, id = pad_id(pad), base = s, rot = r, sx = 1, sy = 1, sz = 1, pitch = 0, yaw = 0, roll = 0 }
        o = LK.own
        log(string.format("  %s: pad %s starts at scale %.2f, %.2f, %.2f, turned pitch %.1f yaw %.1f roll %.1f", tag, tostring(o.id),
            s.X, s.Y, s.Z, r.Pitch, r.Yaw, r.Roll))
    end
    return pad, pl, look
end
LK.own_text = function()
    local o = LK.own
    return string.format("scale X %.2f Y %.2f Z %.2f, turn pitch %+d yaw %+d roll %+d (axis %s)", o.sx, o.sy, o.sz, o.pitch, o.yaw, o.roll, LK.AXES[LK.axis])
end
LK.own_scale = function(f)
    local pad, pl, look = LK.own_target("own look scale")
    if not pad then return end
    local o, a = LK.own, LK.AXES[LK.axis]
    if a == "all" or a == "X" then o.sx = o.sx * f end
    if a == "all" or a == "Y" then o.sy = o.sy * f end
    if a == "all" or a == "Z" then o.sz = o.sz * f end
    LK.untried("SceneComponent:SetRelativeScale3D on the pad's own effect")
    local ok, err = pcall(function() pl:SetRelativeScale3D({ X = o.base.X * o.sx, Y = o.base.Y * o.sy, Z = o.base.Z * o.sz }) end)
    log("---- OWN LOOK SCALE (M/N): " .. tostring(o.id) .. " (" .. look .. "): " .. LK.own_text() .. (ok and "" or (" FAILED: " .. one_line(err))))
    say("Own look " .. LK.own_text())
end
LK.own_turn = function(d)
    local pad, pl, look = LK.own_target("own look turn")
    if not pad then return end
    local o, a = LK.own, LK.AXES[LK.axis]
    if a == "X" then o.roll = o.roll + d elseif a == "Y" then o.pitch = o.pitch + d else o.yaw = o.yaw + d end
    LK.untried("SceneComponent:K2_SetRelativeRotation on the pad's own effect")
    local ok, err = pcall(function()
        pl:K2_SetRelativeRotation({ Pitch = o.rot.Pitch + o.pitch, Yaw = o.rot.Yaw + o.yaw, Roll = o.rot.Roll + o.roll }, false, {}, true)
    end)
    log("---- OWN LOOK TURN (LEFT/RIGHT): " .. tostring(o.id) .. " (" .. look .. "): " .. LK.own_text() .. (ok and "" or (" FAILED: " .. one_line(err))))
    say("Own look " .. LK.own_text())
end
LK.own_reset = function()
    local pad, pl, look = LK.own_target("own look reset")
    if not pad then return end
    local o = LK.own
    -- only the calls already used on this effect (one untried call per press): scale back if scaled, turn back if turned
    local okS, okR = "not scaled", "not turned"
    if o.sx ~= 1 or o.sy ~= 1 or o.sz ~= 1 then okS = pcall(function() pl:SetRelativeScale3D(o.base) end) end
    if o.pitch ~= 0 or o.yaw ~= 0 or o.roll ~= 0 then okR = pcall(function() pl:K2_SetRelativeRotation(o.rot, false, {}, true) end) end
    o.sx, o.sy, o.sz, o.pitch, o.yaw, o.roll = 1, 1, 1, 0, 0, 0
    log("---- OWN LOOK RESET (SCROLL LOCK): " .. tostring(o.id) .. " (" .. look .. "): scale back " .. tostring(okS) .. ", turn back " .. tostring(okR))
    say("Own look reset")
end

-- own look: renderers and facing (the loaded look's own renderer objects) ---------------------------------------------------------
LK.renderers = function(look)
    local found = {}
    for _, cls in ipairs({ "NiagaraSpriteRendererProperties", "NiagaraMeshRendererProperties" }) do
        for _, r in ipairs(FindAllOf(cls) or {}) do
            local okN, fn = pcall(function() return r:GetFullName() end)
            if okN and type(fn) == "string" and fn:find("/Game/Particles/" .. look .. "." .. look .. ":", 1, true) then
                local part = fn:match(":([%w_]+)%.[%w_]+$") or "?"
                found[#found + 1] = { r = r, mesh = cls:find("Mesh", 1, true) ~= nil, part = part:gsub("_%d+$", "") }
            end
        end
    end
    return found
end
LK.renderer_text = function(e)
    local okF, f = pcall(function() return e.r.FacingMode end)
    local text = string.format("%s: %s, facing %s", e.part, e.mesh and "MESH" or "SPRITE",
        okF and ((e.mesh and LK.MESH_FACING or LK.SPRITE_FACING)[f] or tostring(f)) or "unreadable")
    if not e.mesh then
        local okA, a = pcall(function() return e.r.Alignment end)
        text = text .. ", alignment " .. (okA and (LK.SPRITE_ALIGN[a] or tostring(a)) or "unreadable")
    end
    return text, okF and f or nil
end
LK.renderer_survey = function()
    local pad, pl, look = LK.target("renderer survey")
    if not pad then return end
    LK.untried("FindAllOf on Niagara renderer properties, reading FacingMode / Alignment")
    local list = LK.renderers(look)
    LK.renderers_read = true
    log("---- RENDERER SURVEY (/ in own mode): " .. look .. " on " .. tostring(pad_id(pad)) .. ": " .. #list .. " renderer(s)")
    for _, e in ipairs(list) do log("  " .. (LK.RING_PARTS[e.part:lower()] and "RING " or "     ") .. LK.renderer_text(e)) end
    say("Renderers of " .. look .. ": " .. #list .. " (see the log)")
end
-- One untried call per press (dispatcher, CRD-042): U writes the ring's FacingMode (an EnumProperty, one byte, in the 6 Nov object
-- dump) and reads it back; the NEXT U on the same pad's effect restarts the effect (ReinitializeSystem) so the renderer is rebuilt.
LK.facing = {}   -- [look] = { start = mode }
LK.facing_pending = nil   -- { pl = effect, look = look } after a write, until the restart press
LK.ring_facing = function()
    local pad, pl, look = LK.target("ring facing")
    if not pad then return end
    local p = LK.facing_pending
    if p and valid(p.pl) and LK.addr(p.pl) == LK.addr(pl) then
        LK.facing_pending = nil
        log("---- RING FACING RESTART (U in own mode, second press): " .. look .. " on " .. tostring(pad_id(pad)) ..
            ": restarting the effect so the written facing is used (this look's facing stays changed on EVERY pad until the game restarts)")
        LK.untried("NiagaraComponent:ReinitializeSystem")
        local okR, errR = pcall(function() pl:ReinitializeSystem() end)
        log("  ReinitializeSystem: " .. (okR and "ok" or one_line(errR)) .. ". Walk around the pad: does the ring turn to you now? U again = next facing")
        say("Effect restarted: walk around it")
        return
    end
    LK.facing_pending = nil
    if not LK.renderers_read then log("ring facing: press / (own mode) first, so the renderer read is tried on its own") say("Press / first", 2) return end
    local ring
    for _, e in ipairs(LK.renderers(look)) do if LK.RING_PARTS[e.part:lower()] then ring = e end end
    if not ring then log("ring facing: no ring renderer found for " .. look) say("No ring renderer found", 2) return end
    local _, cur = LK.renderer_text(ring)
    if cur == nil then log("ring facing: the ring's FacingMode can't be read") return end
    local names = ring.mesh and LK.MESH_FACING or LK.SPRITE_FACING
    local count = ring.mesh and 4 or 5
    local st = LK.facing[look] or { start = cur }
    LK.facing[look] = st
    local nxt = (cur + 1) % count
    log("---- RING FACING (U in own mode): " .. look .. " ring " .. ring.part .. " (" .. (ring.mesh and "mesh" or "sprite") .. "): " ..
        (names[cur] or cur) .. " -> " .. (names[nxt] or nxt) .. " (look's own start: " .. (names[st.start] or st.start) ..
        "). This is a run-time edit of the look's asset: EVERY pad with this look changes until the game restarts")
    LK.untried("writing FacingMode (enum byte) on a renderer properties object")
    local okW, err = pcall(function() ring.r.FacingMode = nxt end)
    if not okW then log("  write failed: " .. one_line(err)) return end
    local _, back = LK.renderer_text(ring)
    log("  written; reads back " .. tostring(back and (names[back] or back) or "unreadable") ..
        ". Watch the ring first (it may not change yet), then press U again to restart the effect")
    LK.facing_pending = { pl = pl, look = look }
    say("Ring facing written: " .. tostring(names[nxt] or nxt) .. " (U again = restart)")
end

-- tint: a grey ring in a window look ------------------------------------------------------------------------------------------------
LK.TINT_RINGS = { "M_Portal_Friendly_White", "M_Portal_Friendly", "M_Portal_Garden", "M_Portal_Torii", "M_Portal_Salem",
    "M_Portal_Shadowgate2", "M_Portal_Shadowgate_Blue", "M_Portal_Botanical_Green", "M_Portal_Botanical_Red", "M_WorldPortal_Warehouse",
    "M_Portal_Arch", "M_WorldPortal" }
LK.TINTS = {
    { n = "white (grey as is)", v = { 1.0, 1.0, 1.0 } }, { n = "red", v = { 1.0, 0.05, 0.05 } }, { n = "green", v = { 0.05, 1.0, 0.05 } },
    { n = "blue", v = { 0.05, 0.1, 1.0 } }, { n = "gold", v = { 1.0, 0.7, 0.1 } }, { n = "purple", v = { 0.6, 0.1, 1.0 } },
    { n = "cyan", v = { 0.05, 0.9, 1.0 } },
}
LK.TINT_PARAMS = { "PortalCenterColor", "PortalCenterColor2", "PortalEdge", "DistortionEdge" }   -- DistortionEdge: the arch's fringe (CRD-043)
-- Friendly White's own values (cooked file, 21 Aug): the fallback grey when the instance can't be read.
LK.WHITE_GREY = { PortalCenterColor = 0.109, PortalCenterColor2 = 1.0, PortalEdge = 4.84 }
LK.tint = { pad = nil, mid = nil, ring = 0, step = 0, grey = nil, look = nil }
LK.grey_of = function(mid)
    local grey = {}
    for _, p in ipairs(LK.TINT_PARAMS) do
        local ok, c = pcall(function() return mid:K2_GetVectorParameterValue(FName(p)) end)
        if ok and type(c) ~= "nil" and type(c) ~= "string" and c.R then
            grey[p] = 0.2126 * c.R + 0.7152 * c.G + 0.0722 * c.B
        else
            grey[p] = LK.WHITE_GREY[p]
        end
    end
    return grey
end
LK.tint_ring = function()
    local pad, pl, look = LK.target("grey ring")
    if not pad then return end
    if not LK.WINDOW_LOOKS[look] then
        log("grey ring: " .. look .. " is not a window look (only Default, Blue/Green/Redverse, Dark, Fog take a ring material)")
        say("Window looks only (use ; for Default)", 2)
        return
    end
    local t = LK.tint
    if not (valid(t.pad) and pad_id(t.pad) == pad_id(pad)) then t.ring = 0 end
    t.ring = t.ring % #LK.TINT_RINGS + 1
    local name = LK.TINT_RINGS[t.ring]
    log("---- GREY RING (SCROLL LOCK in tint mode): " .. name .. " into User.PortalTexture of " .. tostring(pad_id(pad)) .. " (" .. look .. ")")
    local parent = LK.ring_obj(name)
    local lib = StaticFindObject("/Script/Engine.Default__KismetMaterialLibrary")
    if not (parent and valid(lib)) then log("  material or KismetMaterialLibrary not found") return end
    local ok, mid = pcall(function() return lib:CreateDynamicMaterialInstance(pad, parent, FName("None"), 0) end)
    if not (ok and valid(mid)) then log("  no instance (" .. one_line(mid) .. ")") return end
    local okS, err = pcall(function() pl:SetVariableMaterial(FName("User.PortalTexture"), mid) end)
    LK.untried("MaterialInstanceDynamic:K2_GetVectorParameterValue")
    local grey = LK.grey_of(mid)
    t.pad, t.mid, t.step, t.grey, t.look = pad, mid, 0, grey, look
    log(string.format("  put in: %s. Grey levels: centre %.3f, centre 2 %.3f, edge %.3f. Does it draw in the window (swirl, square, checker, nothing)?",
        okS and "ok" or one_line(err), grey.PortalCenterColor, grey.PortalCenterColor2, grey.PortalEdge))
    say("Window ring: " .. name:gsub("^M_", ""))
end
LK.tint_step = function()
    local t = LK.tint
    if not (valid(t.mid) and valid(t.pad)) then log("tint: press SCROLL LOCK (tint mode) at a window-look pad first") say("SCROLL LOCK first", 2) return end
    t.step = t.step % #LK.TINTS + 1
    local c = LK.TINTS[t.step]
    log(string.format("---- TINT (. in tint mode): %s = RGB %.2f, %.2f, %.2f on %s (%s)", c.n, c.v[1], c.v[2], c.v[3], tostring(pad_id(t.pad)), LK.TINT_RINGS[t.ring]))
    for _, p in ipairs(LK.TINT_PARAMS) do
        local g = t.grey[p]
        if g then   -- a colour that could not be read and has no fallback (DistortionEdge) is left alone
            local v = { R = g * c.v[1], G = g * c.v[2], B = g * c.v[3], A = 1.0 }
            local ok, err = pcall(function() t.mid:SetVectorParameterValue(FName(p), v) end)
            log(string.format("  %s = %.3f, %.3f, %.3f%s", p, v.R, v.G, v.B, ok and "" or (" FAILED: " .. one_line(err))))
        end
    end
    say("Tint: " .. c.n)
end
LK.tint_picture = function()
    local t = LK.tint
    if not (valid(t.mid) and valid(t.pad)) then log("tint picture: press SCROLL LOCK (tint mode) first") say("SCROLL LOCK first", 2) return end
    LK.picture = LK.picture % #LK.CUBES + 1
    local name = LK.CUBES[LK.picture]
    local cube = LK.obj("/Game/Particles/RenderTargets/" .. name .. "." .. name)
    local param = LK.TINT_RINGS[t.ring] == "M_WorldPortal" and "PortalImage" or "PortalTexture"
    log("---- TINT PICTURE (, in tint mode): " .. name .. " into " .. param .. " of the window ring on " .. tostring(pad_id(t.pad)))
    if not cube then log("  cube map not found") return end
    local ok, err = pcall(function() t.mid:SetTextureParameterValue(FName(param), cube) end)
    log("  " .. (ok and "set" or one_line(err)))
    say("Picture: " .. name)
end

-- Ring size in a window (LuciDin, 14 Nov: the Door and Night Realm rings came out a different size): every ring material has a
-- scalar "Radius (S)" (its round mask, in the sprite's own 0..0.5 space). In tint mode M / N scale it x1.1 / /1.1 from the ring's
-- cooked value (21 Aug files; the scalar is not read back, so no second untried call). Uniform only: one radius, no X / Y.
LK.RADIUS = { M_Portal_Friendly_White = 0.346, M_Portal_Friendly = 0.346, M_Portal_Garden = 0.37, M_Portal_Torii = 0.37,
    M_Portal_Salem = 0.583, M_Portal_Shadowgate2 = 0.583, M_Portal_Shadowgate_Blue = 0.583, M_Portal_Botanical_Green = 0.37,
    M_Portal_Botanical_Red = 0.37, M_WorldPortal_Warehouse = 0.4, M_Portal_Arch = 0.236 }
LK.tint_radius = function(f)
    local t = LK.tint
    if not (valid(t.mid) and valid(t.pad)) then log("ring size: press SCROLL LOCK (tint mode) at a window-look pad first") say("SCROLL LOCK first", 2) return end
    local ring = LK.TINT_RINGS[t.ring]
    local base = LK.RADIUS[ring]
    if not base then log("ring size: " .. ring .. " has no Radius (S)") say("No ring size on this one", 2) return end
    if t.radius_ring ~= ring or t.radius_mid ~= t.mid then t.radius, t.radius_ring, t.radius_mid = base, ring, t.mid end
    t.radius = t.radius * f
    log(string.format("---- RING SIZE (M/N in tint mode): %s Radius (S) %.3f (cooked %.3f, x%.2f) on %s", ring, t.radius, base, t.radius / base, tostring(pad_id(t.pad))))
    LK.untried("MaterialInstanceDynamic:SetScalarParameterValue")
    local ok, err = pcall(function() t.mid:SetScalarParameterValue(FName("Radius (S)"), t.radius) end)
    if not ok then log("  FAILED: " .. one_line(err)) end
    say(string.format("Ring size %.3f (x%.2f)", t.radius, t.radius / base))
end

-- Ring on a plain 3D shape (LuciDin, 14 Nov, option 1 of "can the window square be altered in size?"): the window's square is fixed,
-- so draw the tinted ring material on a StaticMeshComponent (Friendly's own ring shape, /Game/Particles/SM_Portal) added to the
-- pad, which can be scaled per axis. Plain static meshes need no material usage flag. Built one untried call per press:
-- SCROLL LOCK 1 = AddComponentByClass (empty component, then placed at the pad's effect), 2 = SetCollisionEnabled(0) (before the
-- mesh exists, so it can never block the pad), 3 = SetStaticMesh(SM_Portal), 4 = SetMaterial(0, grey ring instance); then each
-- SCROLL LOCK puts the next ring material on it. . tint, , picture, M / N scale and LEFT / RIGHT turn on the I axis, O / P height,
-- U removes it, / logs its state.
-- Shapes for the mesh ring (LuciDin, 14 Nov: Door's ring was cut at the corners by SM_Portal's oval; "can the rendering area be
-- rectangular?"): L in mesh mode puts the next one on (SetStaticMesh and SetMaterial, both tried by then). The plane lies flat
-- (normal up), so it is stood up by ROLL, not pitch: at pitch 90 yaw and roll turn about the same axis (gimbal lock), which put
-- the back face at an X and the arch on its side (in game, 14 Nov). Four standings (roll +-90, with and without a quarter yaw):
-- LuciDin picks the one where the arch stands upright and faces the pad's way.
LK.MESH_SHAPES = {
    { name = "SM_Portal (Friendly's oval)", path = "/Game/Particles/SM_Portal.SM_Portal", pitch = 0, yaw = 0, roll = 0 },
    { name = "square A (roll +90)", path = "/Engine/BasicShapes/Plane.Plane", pitch = 0, yaw = 0, roll = 90 },
    { name = "square B (roll -90)", path = "/Engine/BasicShapes/Plane.Plane", pitch = 0, yaw = 0, roll = -90 },
    { name = "square C (roll +90, yaw +90)", path = "/Engine/BasicShapes/Plane.Plane", pitch = 0, yaw = 90, roll = 90 },
    { name = "square D (roll -90, yaw +90)", path = "/Engine/BasicShapes/Plane.Plane", pitch = 0, yaw = 90, roll = -90 },
}
LK.MESH_EMPTY = function()
    return { comp = nil, pad = nil, step = 0, mid = nil, ring = 0, grey = nil, tstep = 0, sx = 1, sy = 1, sz = 1, pitch = 0, yaw = 0, roll = 0, loc = nil, rot = nil, shape = 1 }
end
LK.mesh = LK.MESH_EMPTY()
LK.mesh_text = function()
    local m = LK.mesh
    return string.format("scale X %.2f Y %.2f Z %.2f, turn pitch %+d yaw %+d roll %+d, height %.0f cm (axis %s)",
        m.sx, m.sy, m.sz, m.pitch, m.yaw, m.roll, m.loc and m.loc.Z or 0, LK.AXES[LK.axis])
end
LK.mesh_ready = function(tag, need)
    local m = LK.mesh
    if valid(m.comp) and m.step >= need then return true end
    log(tag .. ": build the shape first (SCROLL LOCK in mesh mode, " .. need .. " step(s))") say("SCROLL LOCK first", 2)
    return false
end
LK.mesh_place = function(tag)
    local m = LK.mesh
    local okL, eL = pcall(function() m.comp:K2_SetRelativeLocation(m.loc, false, {}, true) end)
    local okR, eR = pcall(function() m.comp:K2_SetRelativeRotation({ Pitch = m.rot.Pitch + m.pitch + LK.MESH_SHAPES[m.shape].pitch, Yaw = m.rot.Yaw + m.yaw + LK.MESH_SHAPES[m.shape].yaw, Roll = m.rot.Roll + m.roll + LK.MESH_SHAPES[m.shape].roll }, false, {}, true) end)
    local okS, eS = pcall(function() m.comp:SetRelativeScale3D({ X = m.sx, Y = m.sy, Z = m.sz }) end)
    if valid(m.back) then
        pcall(function() m.back:K2_SetRelativeLocation(m.loc, false, {}, true) end)
        pcall(function() m.back:K2_SetRelativeRotation({ Pitch = m.rot.Pitch + m.pitch + LK.MESH_SHAPES[m.shape].pitch, Yaw = m.rot.Yaw + m.yaw + LK.MESH_SHAPES[m.shape].yaw + 180, Roll = m.rot.Roll + m.roll + LK.MESH_SHAPES[m.shape].roll }, false, {}, true) end)
        pcall(function() m.back:SetRelativeScale3D({ X = m.sx, Y = m.sy, Z = m.sz }) end)
    end
    local fail = (not okL and eL) or (not okR and eR) or (not okS and eS)
    log("---- MESH RING (" .. tag .. "): " .. LK.mesh_text() .. (valid(m.back) and ", back face on" or "") .. (fail and (" FAILED: " .. one_line(fail)) or ""))
    say("Mesh ring " .. LK.mesh_text())
end
LK.mesh_ring_mid = function(idx)
    local m = LK.mesh
    m.ring = idx or (m.ring % (#LK.TINT_RINGS - 1) + 1)   -- every ring but the plain window (idx: Shift + SCROLL LOCK, CRD-043)
    local name = LK.TINT_RINGS[m.ring]
    local parent = LK.ring_obj(name)
    local lib = StaticFindObject("/Script/Engine.Default__KismetMaterialLibrary")
    if not (parent and valid(lib)) then log("  material or KismetMaterialLibrary not found: " .. name) return nil end
    local ok, mid = pcall(function() return lib:CreateDynamicMaterialInstance(m.pad, parent, FName("None"), 0) end)
    if not (ok and valid(mid)) then log("  no instance (" .. one_line(mid) .. ")") return nil end
    return mid, name
end
LK.mesh_build = function()
    local m = LK.mesh
    if not valid(m.comp) then
        local pad, pl, look = LK.target("mesh ring")
        if not pad then return end
        local okB, b = pcall(function() local l = pl.RelativeLocation; return { X = l.X, Y = l.Y, Z = l.Z } end)
        local okR, r = pcall(function() local v = pl.RelativeRotation; return { Pitch = v.Pitch, Yaw = v.Yaw, Roll = v.Roll } end)
        if not okB then log("mesh ring: the effect's place can't be read") return end
        -- Facing (LuciDin, 15 Nov): the ring faces the angle the pad was made at (the pad's own frame, as a look with billboarding
        -- off does), not the effect's current turn, which own-mode LEFT / RIGHT may have changed. Only the height comes from the effect.
        if okR then log(string.format("  the pad's effect is turned pitch %.1f yaw %.1f roll %.1f; the ring ignores that and faces the pad's own angle", r.Pitch, r.Yaw, r.Roll)) end
        r = { Pitch = 0, Yaw = 0, Roll = 0 }
        local cls = StaticFindObject("/Script/Engine.StaticMeshComponent")
        if not valid(cls) then log("mesh ring: StaticMeshComponent class not found") return end
        log("---- MESH RING step 1/4 (SCROLL LOCK): add an empty StaticMeshComponent to " .. tostring(pad_id(pad)) .. " (" .. look .. ")")
        LK.untried("Actor:AddComponentByClass")
        local ok, comp = pcall(function()
            return pad:AddComponentByClass(cls, false, { Rotation = { X = 0, Y = 0, Z = 0, W = 1 }, Translation = { X = 0, Y = 0, Z = 0 }, Scale3D = { X = 1, Y = 1, Z = 1 } }, false)
        end)
        if not (ok and valid(comp)) then log("  no component (" .. one_line(comp) .. ")") return end
        LK.mesh = LK.MESH_EMPTY()
        m = LK.mesh
        m.comp, m.pad, m.step, m.loc, m.rot = comp, pad, 1, b, r
        LK.mesh_place("placed at the pad's effect")
        log("  added (nothing to see yet). Next SCROLL LOCK: collision off")
        say("Mesh ring 1/4: component added")
        return
    end
    if m.step == 1 then
        log("---- MESH RING step 2/4 (SCROLL LOCK): collision off (before any mesh is on it)")
        LK.untried("PrimitiveComponent:SetCollisionEnabled(0)")
        local ok, err = pcall(function() m.comp:SetCollisionEnabled(0) end)
        log("  " .. (ok and "done. Next SCROLL LOCK: the ring shape" or one_line(err)))
        if ok then m.step = 2 end
        say(ok and "Mesh ring 2/4: collision off" or "Collision off FAILED", ok and 0 or 3)
        return
    end
    if m.step == 2 then
        local mesh = LK.obj("/Game/Particles/SM_Portal.SM_Portal")
        log("---- MESH RING step 3/4 (SCROLL LOCK): SetStaticMesh SM_Portal (" .. (mesh and "found" or "NOT found") .. ")")
        if not mesh then return end
        LK.untried("StaticMeshComponent:SetStaticMesh")
        local ok, res = pcall(function() return m.comp:SetStaticMesh(mesh) end)
        log("  " .. (ok and ("set (" .. tostring(res) .. "): Friendly's shape should show in its own material. Next SCROLL LOCK: the grey ring material") or one_line(res)))
        if ok then m.step = 3 end
        say(ok and "Mesh ring 3/4: shape on" or "SetStaticMesh FAILED", ok and 0 or 3)
        return
    end
    LK.mesh_set_ring(nil, "SCROLL LOCK")
end
-- Puts ring idx (nil = the next one) on the built shape (step 3 or later); SCROLL LOCK and Shift + SCROLL LOCK (CRD-043).
LK.mesh_set_ring = function(idx, tag)
    local m = LK.mesh
    local before = m.ring
    local mid, name = LK.mesh_ring_mid(idx)
    if not mid then m.ring = idx and before or m.ring return end
    log("---- MESH RING " .. (m.step == 3 and "step 4/4" or "next ring") .. " (" .. tag .. "): " .. name .. " on the shape (material 0)")
    if m.step == 3 then LK.untried("PrimitiveComponent:SetMaterial on a StaticMeshComponent") end
    local ok, err = pcall(function() m.comp:SetMaterial(0, mid) end)
    if not ok then log("  " .. one_line(err)) return end
    if valid(m.back) then pcall(function() m.back:SetMaterial(0, mid) end) end
    m.mid, m.step, m.tstep, m.ringname = mid, 4, 0, name
    m.grey = LK.grey_of(mid)
    log(string.format("  on. Grey levels: centre %.3f, centre 2 %.3f, edge %.3f. What does it look like (swirl, smear, checker, invisible)?",
        m.grey.PortalCenterColor, m.grey.PortalCenterColor2, m.grey.PortalEdge))
    say("Mesh ring: " .. name:gsub("^M_", ""))
end
LK.mesh_tint = function()
    local m = LK.mesh
    if not LK.mesh_ready("mesh tint", 4) then return end
    m.tstep = m.tstep % #LK.TINTS + 1
    local c = LK.TINTS[m.tstep]
    log(string.format("---- MESH RING TINT (.): %s = RGB %.2f, %.2f, %.2f (%s)", c.n, c.v[1], c.v[2], c.v[3], tostring(m.ringname or LK.TINT_RINGS[m.ring])))
    for _, p in ipairs(LK.TINT_PARAMS) do
        local g = m.grey[p]
        local ok, err = true, nil
        if g then ok, err = pcall(function() m.mid:SetVectorParameterValue(FName(p), { R = g * c.v[1], G = g * c.v[2], B = g * c.v[3], A = 1.0 }) end) end
        if not ok then log("  " .. p .. " FAILED: " .. one_line(err)) end
    end
    say("Mesh tint: " .. c.n)
end
LK.mesh_picture = function()
    local m = LK.mesh
    if not LK.mesh_ready("mesh picture", 4) then return end
    LK.picture = LK.picture % #LK.CUBES + 1
    local name = LK.CUBES[LK.picture]
    local cube = LK.obj("/Game/Particles/RenderTargets/" .. name .. "." .. name)
    log("---- MESH RING PICTURE (,): " .. name .. " into PortalTexture")
    if not cube then log("  cube map not found") return end
    local ok, err = pcall(function() m.mid:SetTextureParameterValue(FName("PortalTexture"), cube) end)
    log("  " .. (ok and "set" or one_line(err)))
    say("Picture: " .. name)
end
LK.mesh_scale = function(f)
    local m = LK.mesh
    if not LK.mesh_ready("mesh scale", 1) then return end
    local a = LK.AXES[LK.axis]
    if a == "all" or a == "X" then m.sx = m.sx * f end
    if a == "all" or a == "Y" then m.sy = m.sy * f end
    if a == "all" or a == "Z" then m.sz = m.sz * f end
    LK.mesh_place("M/N")
end
LK.mesh_turn = function(d)
    local m = LK.mesh
    if not LK.mesh_ready("mesh turn", 1) then return end
    local a = LK.AXES[LK.axis]
    if a == "X" then m.roll = m.roll + d elseif a == "Y" then m.pitch = m.pitch + d else m.yaw = m.yaw + d end
    LK.mesh_place("LEFT/RIGHT")
end
LK.mesh_height = function(dz)
    local m = LK.mesh
    if not LK.mesh_ready("mesh height", 1) then return end
    m.loc.Z = m.loc.Z + dz
    LK.mesh_place("O/P")
end
LK.mesh_remove = function()
    local m = LK.mesh
    if not valid(m.comp) then log("mesh ring: nothing to remove") say("No mesh ring", 2) return end
    local ok = pcall(function() m.comp:K2_DestroyComponent(m.comp) end)
    if valid(m.back) then pcall(function() m.back:K2_DestroyComponent(m.back) end) end
    log("---- MESH RING (Shift + U): removed (front and any back face): " .. tostring(ok))
    LK.mesh = LK.MESH_EMPTY()
    say("Mesh ring removed")
    if LK.show_own then LK.show_own("Shift + U") end   -- CRD-043: a look hidden by PAUSE comes back with the ring's removal
end
-- Back face (LuciDin, 14 Nov: Night Realm's ring material draws its front only; Door's draws both): a second component, back to
-- back with the first (yaw + 180), same shape and ring instance, so it follows tints and pictures. Only calls already tried:
-- AddComponentByClass, SetCollisionEnabled(0) before the mesh, SetStaticMesh, SetMaterial. U toggles it; Shift + U removes the ring.
LK.mesh_back = function()
    local m = LK.mesh
    if not LK.mesh_ready("mesh back face", 4) then return end
    if valid(m.back) then
        local ok = pcall(function() m.back:K2_DestroyComponent(m.back) end)
        m.back = nil
        log("---- MESH RING BACK FACE (U): off: " .. tostring(ok))
        say("Back face off")
        return
    end
    local cls = StaticFindObject("/Script/Engine.StaticMeshComponent")
    local mesh = LK.obj(LK.MESH_SHAPES[m.shape].path)
    if not (valid(cls) and mesh) then log("mesh back face: class or shape not found") return end
    local ok, back = pcall(function()
        return m.pad:AddComponentByClass(cls, false, { Rotation = { X = 0, Y = 0, Z = 0, W = 1 }, Translation = { X = 0, Y = 0, Z = 0 }, Scale3D = { X = 1, Y = 1, Z = 1 } }, false)
    end)
    if not (ok and valid(back)) then log("mesh back face: no component (" .. one_line(back) .. ")") return end
    local okC = pcall(function() back:SetCollisionEnabled(0) end)
    if not okC then pcall(function() back:K2_DestroyComponent(back) end) log("mesh back face: collision could not be switched off; removed") return end
    pcall(function() back:SetStaticMesh(mesh) end)
    pcall(function() back:SetMaterial(0, m.mid) end)
    m.back = back
    LK.mesh_place("U, back face added")
    say("Back face on")
end
-- U / Shift + U in mesh mode: gathered 40 ms on the game thread (UE4SS may fire plain U on Shift + U too); Shift wins.
LK.u_gate = function(kind)
    if LK.u_pending then
        if kind == "shift" then LK.u_pending = "shift" end
        return
    end
    LK.u_pending = kind
    later(LK.STEP_WINDOW_MS, function()
        local k = LK.u_pending
        LK.u_pending = nil
        if k == "shift" then LK.mesh_remove() else LK.mesh_back() end
    end)
end
LK.shift_u = function()
    if LK.mode_name() == "mesh" then LK.u_gate("shift") end
end
LK.mesh_next_shape = function()
    local m = LK.mesh
    if not LK.mesh_ready("mesh shape", 3) then return end
    m.shape = m.shape % #LK.MESH_SHAPES + 1
    local sh = LK.MESH_SHAPES[m.shape]
    local mesh = LK.obj(sh.path)
    log("---- MESH RING SHAPE (L): " .. sh.name .. " (" .. (mesh and "found" or "NOT found") .. ")")
    if not mesh then say("Shape not found: " .. sh.name, 3) return end
    local ok, err = pcall(function() m.comp:SetStaticMesh(mesh) end)
    if not ok then log("  SetStaticMesh: " .. one_line(err)) return end
    if valid(m.mid) then
        local okM, errM = pcall(function() m.comp:SetMaterial(0, m.mid) end)
        if not okM then log("  SetMaterial: " .. one_line(errM)) end
    end
    if valid(m.back) then
        pcall(function() m.back:SetStaticMesh(mesh) end)
        if valid(m.mid) then pcall(function() m.back:SetMaterial(0, m.mid) end) end
    end
    LK.mesh_place("L, shape " .. sh.name)
    say("Mesh shape: " .. sh.name)
end
LK.mesh_survey = function()
    local m = LK.mesh
    if not valid(m.comp) then log("mesh ring survey: none built") say("No mesh ring", 2) return end
    log("---- MESH RING SURVEY (/): on " .. tostring(pad_id(m.pad)) .. ", step " .. m.step .. ", shape " .. LK.MESH_SHAPES[m.shape].name .. ", ring " .. tostring(m.ringname or LK.TINT_RINGS[m.ring] or "none") .. ", " .. LK.mesh_text())
    say("Mesh ring: see the log")
end

-- Our own "Geo" portals (CRD-043; LuciDin, 15 Nov): one master material, M_PortalHubLooks_Geo, cooked into PortalHubLooks_P (chunk 120,
-- World Projects/PortalHubLooks), and 24 instances MI_Geo<Shape>_<Type> (e.g. MI_GeoArch_Col): 6 shapes (arched door, gothic arch, square, door, round,
-- oval) x 4 types (Con Conchoidal: swirl, opaque; Col Colloform: swirl over a faint scene; Ren Reniform: window, the swirl still
-- ripples it; Pri Prismatic: window, no swirl, clearest). Two-sided with a true backside, the front facing out from the pad, swirl
-- clockwise from the front, shape worked out in real centimetres
-- from the surface, so the mesh-ring scale sets the size and the proportions stay right; tint through PortalCenterColor /
-- PortalCenterColor2 / PortalEdge / DistortionEdge, scene through PortalTexture. In mesh mode (shape built, step 3 or later) Shift +
-- SCROLL LOCK puts the next Geo ring on: the engine plane stood up as square C, at that shape's starting size (sizes in metres = the
-- plane's scale; Round and Oval are first guesses at a default and a Friendly portal, tuned in game with M / N and Shift + M / N).
-- SCROLL LOCK and Shift + SCROLL LOCK are gathered 40 ms (Shift wins), as U is. Loading from our pak is named in the log first.
-- Shapes with their starting size in metres (width, height); Door 3 m x 1.75 m (LuciDin, 15 Nov). Order: shape by shape, each in the
-- four types from opaque to clear, so Shift + SCROLL LOCK compares a shape's types side by side.
LK.GEO_SHAPES = { { "Arch", 1.0, 2.0 }, { "Gothic", 1.0, 2.0 }, { "Square", 1.0, 1.0 }, { "Door", 1.75, 3.0 }, { "Round", 1.8, 1.8 }, { "Oval", 1.4, 2.0 } }
LK.GEO_TYPES = { "Con", "Col", "Ren", "Pri" }
LK.GEO = {}
LK.RING_PATHS = {}
for _, s in ipairs(LK.GEO_SHAPES) do
    for _, t in ipairs(LK.GEO_TYPES) do
        local name = "MI_Geo" .. s[1] .. "_" .. t
        LK.GEO[#LK.GEO + 1] = { name = name, w = s[2], h = s[3] }
        LK.RING_PATHS[name] = "/Game/Mods/PortalHubLooks/Geo/" .. name .. "." .. name
    end
end
LK.ring_obj = function(name)
    local own = LK.RING_PATHS[name]
    local path = own or ("/Game/Particles/Materials/" .. name .. "." .. name)
    if own and not LK.own_tried then
        LK.own_tried = true
        log("  first load of our own cooked ring material next: " .. path .. " from PortalHubLooks_P (if the game crashes now, it was this load or its shaders)")
    end
    local o = own and LK.load_own(path) or LK.obj(path)
    if own and not o then log("  " .. name .. " not found: is PortalHubLooks_P (.pak / .ucas / .utoc) in Content\\Paks\\~mods?") say("Own ring not found (pak installed?)", 3) end
    return o
end
-- Loading from our own pak (in game, 15 Nov: LoadAsset found nothing although the pak was mounted; UE4SS's LoadAsset looks the asset
-- up in the game's asset registry, which knows only the game's own files). So: LoadAsset first (its error logged, not swallowed),
-- then the hub's loader fallback, AssetRegistryHelpers:GetAsset with the package and asset names (loads by name, no registry
-- lookup). GetAsset is untried in the lab: named before its first run here.
LK.load_own = function(path)
    local o = StaticFindObject(path)
    if valid(o) then return o end
    local okL, errL = pcall(LoadAsset, path)
    o = StaticFindObject(path)
    if valid(o) then log("  loaded with LoadAsset") return o end
    log("  LoadAsset did not load it (" .. (okL and "no error" or one_line(errL)) .. "); next: AssetRegistryHelpers:GetAsset by name (the hub's loader fallback)")
    local helpers = StaticFindObject("/Script/AssetRegistry.Default__AssetRegistryHelpers")
    if not valid(helpers) then log("  AssetRegistryHelpers not found") return nil end
    local pkg, name = path:match("^(.-)%.([^%.]+)$")
    local okU, U = pcall(require, "UEHelpers")
    local fname = (okU and type(U) == "table" and U.FindOrAddFName) or FName
    if not LK.getasset_tried then
        LK.getasset_tried = true
        LK.untried("AssetRegistryHelpers:GetAsset({ PackageName, AssetName }) for our own pak's material (in the lab)")
    end
    local okG, res = pcall(function() return helpers:GetAsset({ PackageName = fname(pkg), AssetName = fname(name) }) end)
    o = StaticFindObject(path)
    if valid(o) then log("  loaded with GetAsset") return o end
    if okG and valid(res) then log("  loaded with GetAsset (returned, not yet findable by path)") return res end
    log("  GetAsset did not load it either (" .. (okG and "returned nothing" or one_line(res)) .. ")")
    return nil
end
LK.square_c = function()
    for i, sh in ipairs(LK.MESH_SHAPES) do if sh.name:find("^square C") then return i end end
end
LK.mesh_geo_next = function()
    local m = LK.mesh
    if not LK.mesh_ready("Geo ring", 3) then return end
    local i = (m.geo or 0) % #LK.GEO + 1
    local g = LK.GEO[i]
    log(string.format("---- GEO RING (Shift + SCROLL LOCK): %d/%d %s, starting size %.2f m wide x %.2f m tall", i, #LK.GEO, g.name, g.w, g.h))
    local parent = LK.ring_obj(g.name)
    local lib = StaticFindObject("/Script/Engine.Default__KismetMaterialLibrary")
    if not (parent and valid(lib)) then return end   -- m.geo kept: the next press tries the same one again
    local ok, mid = pcall(function() return lib:CreateDynamicMaterialInstance(m.pad, parent, FName("None"), 0) end)
    if not (ok and valid(mid)) then log("  no instance (" .. one_line(mid) .. ")") return end
    local sc = LK.square_c()
    if sc and m.shape ~= sc then   -- the Geo shapes are drawn for a flat face: the engine plane, stood up as square C
        local mesh = LK.obj(LK.MESH_SHAPES[sc].path)
        if mesh then
            local okM = pcall(function() m.comp:SetStaticMesh(mesh) end)
            if valid(m.back) then pcall(function() m.back:SetStaticMesh(mesh) end) end
            if okM then m.shape = sc; log("  shape: " .. LK.MESH_SHAPES[sc].name) end
        end
    end
    if m.step == 3 then LK.untried("PrimitiveComponent:SetMaterial on a StaticMeshComponent") end
    local okS, err = pcall(function() m.comp:SetMaterial(0, mid) end)
    if not okS then log("  " .. one_line(err)) return end
    if valid(m.back) then pcall(function() m.back:SetMaterial(0, mid) end) end
    m.mid, m.step, m.tstep, m.geo, m.ringname = mid, 4, 0, i, g.name
    m.grey = LK.grey_of(mid)
    m.sx, m.sy, m.sz = g.w, g.h, 1.0
    LK.mesh_place("Geo " .. g.name)
    say(string.format("Geo %s (%.2f x %.2f m)", (g.name:gsub("^MI_Geo", "")), g.w, g.h))
end
LK.sl_gate = function(kind)
    if LK.sl_pending then
        if kind == "shift" then LK.sl_pending = "shift" end
        return
    end
    LK.sl_pending = kind
    later(LK.STEP_WINDOW_MS, function()
        local k = LK.sl_pending
        LK.sl_pending = nil
        if k == "shift" then LK.mesh_geo_next() else LK.mesh_build() end
    end)
end
LK.shift_scroll = function()
    if LK.mode_name() == "mesh" then LK.sl_gate("shift") return end
    if LK.ST_MODES[LK.mode_name()] then     -- CRD-050: in colours mode after the test shot, only Rift's shots; in a stills mode it never
        if not LK.st.running then LK.st_gate("shift") end          -- starts anything else (the plain press that fires with it is held back)
        return
    end
    log("Shift + SCROLL LOCK: mesh mode only (next Geo ring on the mesh ring), or colours mode after the test shot (Rift only; [ switches mode)")
end
-- PAUSE in mesh mode (LuciDin, 15 Nov: "Can the portal I am looking at be entirely replaced with the new mesh ring?"): hides the pad's
-- own look (its ParticleLoop effect only; base, trigger and light stay) so the mesh ring stands alone; the next PAUSE shows it again,
-- and so does Shift + U (ring removed). The mesh ring's pad if one is built, else the nearest pad. SceneComponent:SetVisibility is an
-- untried call: named in the log before its first run. Nothing is saved; a respawned pad (NUMPAD 1, reload) is visible again.
LK.own_hidden = nil   -- { pl = the hidden effect, id = its pad }
LK.show_own = function(tag)
    local h = LK.own_hidden
    LK.own_hidden = nil
    if not (h and valid(h.pl)) then return false end
    local ok, err = pcall(function() h.pl:SetVisibility(true, false) end)
    log("---- OWN LOOK SHOWN (" .. tag .. "): " .. tostring(h.id) .. "'s own look visible again" .. (ok and "" or (" FAILED: " .. one_line(err))))
    say("Pad's own look shown")
    return true
end
LK.hide_own = function()
    if LK.mode_name() ~= "mesh" then
        log("PAUSE: mesh mode only (hides the pad's own look behind the mesh ring; [ switches mode)") say("PAUSE: mesh mode only", 2)
        return
    end
    if LK.show_own("PAUSE in mesh mode") then return end
    local m = LK.mesh
    local pad, pl
    if valid(m.comp) and valid(m.pad) then
        pad = m.pad
        pl = pad.ParticleLoop
        if not valid(pl) then log("hide own look: the mesh ring's pad has no effect component") return end
    else
        pad, pl = LK.target("hide own look")
        if not pad then return end
    end
    log("---- OWN LOOK HIDDEN (PAUSE in mesh mode): " .. tostring(pad_id(pad)) .. "'s own look (" .. LK.name(pl:GetAsset()) .. "); PAUSE again or Shift + U shows it")
    if not LK.vis_tried then
        LK.vis_tried = true
        LK.untried("SceneComponent:SetVisibility(false) on the pad's own effect")
    end
    local ok, err = pcall(function() pl:SetVisibility(false, false) end)
    if not ok then log("  FAILED: " .. one_line(err)) say("Hide FAILED", 3) return end
    LK.own_hidden = { pl = pl, id = pad_id(pad) }
    say("Pad's own look hidden (PAUSE shows it)")
end

-- Mode switch: the existing look keys call these instead in own / tint mode (overlay mode = CRD-039 as before).
LK.by_mode = function(name, own, tint, mesh)
    local base = LK[name]
    LK[name] = function(...)
        local m = LK.mode_name()
        if m == "own" and own then return own(...) end
        if m == "tint" and tint then return tint(...) end
        if m == "mesh" and mesh then return mesh(...) end
        return base(...)
    end
end
LK.by_mode("survey", LK.renderer_survey, nil, LK.mesh_survey)
LK.by_mode("next_overlay", nil, nil, LK.mesh_next_shape)
LK.by_mode("make_mid", LK.own_reset, LK.tint_ring, function() LK.sl_gate("plain") end)
LK.by_mode("next_colour", nil, LK.tint_step, LK.mesh_tint)
LK.by_mode("next_picture", nil, LK.tint_picture, LK.mesh_picture)
LK.by_mode("apply", LK.ring_facing, function() log("U does nothing in tint mode ([ switches mode)") say("U: nothing in tint mode", 2) end, function() LK.u_gate("plain") end)
LK.by_mode("rescale", LK.own_scale, LK.tint_radius, LK.mesh_scale)
LK.by_mode("side", function(d) LK.own_turn(d > 0 and 15 or -15) end, nil, function(d) LK.mesh_turn(d > 0 and 15 or -15) end)
LK.nudge_base = LK.nudge
LK.by_mode("nudge", function(dz)
    local fx = LK.fx
    LK.fx = nil   -- own mode: O / P move the pad's own look even with an overlay out
    local ok, err = pcall(LK.nudge_base, dz)
    LK.fx = fx
    if not ok then log("own look height: " .. one_line(err)) end
end, nil, LK.mesh_height)
LK.by_mode("next_axis", function()
    LK.axis = LK.axis % #LK.AXES + 1
    local a = LK.AXES[LK.axis]
    log("---- OWN LOOK AXIS (I): M / N now scale " .. a .. "; LEFT / RIGHT turn " .. (a == "X" and "roll" or (a == "Y" and "pitch" or "yaw")))
    say("Own look axis: " .. a)
end, nil, function()
    LK.axis = LK.axis % #LK.AXES + 1
    local a = LK.AXES[LK.axis]
    log("---- MESH RING AXIS (I): M / N now scale " .. a .. "; LEFT / RIGHT turn " .. (a == "X" and "roll" or (a == "Y" and "pitch" or "yaw")))
    say("Mesh ring axis: " .. a)
end)

-- Stills for the config editor's previews (CRD-046; LuciDin, 15 Nov: "a lab-key to get still first, and once we have stills of EVERY
-- portal type (base game and the new custom portals) we can try to get some animated clips"). [ -> stills mode; on the nearest pad:
--   SCROLL LOCK 1  a camera in front of the pad, looking back at the look's centre (untried: World:SpawnActor of the engine's CameraActor)
--                  (no pad within 15 m: first a stand-in pad 4.5 m ahead of the player, removed again at the end; see LK.st_standin)
--   SCROLL LOCK 2  view from that camera (untried: PlayerController:SetViewTargetWithBlend)
--   SCROLL LOCK 3  one test shot (untried: KismetSystemLibrary:ExecuteConsoleCommand with LK.SHOT_CMD, the game's screenshot without UI)
--   SCROLL LOCK 4  the run: each design in turn on that pad, settled LK.ST_SETTLE_MS, then one shot: the 32 game looks (SetAsset, at the
--                  look's height: this session's ; heights, else portal-heights.csv, else the picks) and the 24 Geo rings (engine plane
--                  as square C at the effect's place and the shape's starting size, the pad's own look hidden, as PAUSE does) and
--                  the game's 10 ring materials (no Night Realm arch, CRD-047) on that same surface at 1.8 x 1.8 m (CRD-044's optional M_Portal_<name> stills);
--                  SCROLL LOCK during the run stops it
--   M / N          camera distance x1.1 / /1.1 (Shift: x1.01); O / P camera height +-10 cm (Shift: 1 cm); LEFT / RIGHT the other side of
--                  the pad (untried on the first move: Actor:K2_SetActorLocationAndRotation)
--   PAUSE          end: the player's own view back, camera removed, the pad's own look back (also at the end of a run, on a stop, on [)
-- Each shot is noted in stills.txt next to the lab (design and time, written before the call); tools/dev/make_previews.py pairs the
-- game's screenshots (%LOCALAPPDATA%\AbioticFactor\Saved\Screenshots) with it by time, crops and sizes them alike and writes
-- tools/PortalHubConfig/previews/. Visual only, nothing saved; a respawned pad (NUMPAD 1, reload) comes back fresh anyway.
LK.SHOT_CMD = "shot"            -- the game's screenshot without the HUD ("shot showui" adds it); "HighResShot 1" renders a frame of its own
LK.ST_SETTLE_MS = 2500          -- a design on -> its shot (the effect fills in, the exposure settles)
LK.ST_AFTER_MS = 800            -- a shot -> the next design (shots >= 3 s apart, so make_previews.py can pair them by time)
LK.STILLS_FILE = "ue4ss/Mods/PortalMaterialLab/stills.txt"
-- rings mode (CRD-047; LuciDin, 16 Nov: the Portal Designer is rings only, rings grey by default so the editor tints their stills):
-- the same steps and keys as stills, but only the 24 Geo rings and the game's ring materials (no Night Realm arch: it draws nothing on
-- the flat ring and is out of the designer's pool), each with PortalCenterColor / 2, PortalEdge and DistortionEdge set to its own grey
-- level x (1, 1, 1), the hub's formula (Designs.GREY: luminance of the read colour, 1.0 if it can't be read). The camera starts where
-- CRD-046's run framed it (439 cm, -20 cm), as CRD-044's scale preview counts on about 45 px per metre. Background: a green spot
-- LuciDin made in World D; tools/dev/make_previews.py keys the green out.
LK.ST_RING_DIST = 439
LK.ST_RING_UP = -20
LK.ST_SKIP = { M_Portal_Arch = true }   -- both modes: draws nothing on the flat ring, out of the designer (CRD-047)
LK.st_rings_mode = function() local m = LK.mode_name(); return m == "rings" or m == "colours" end   -- colours: rings with the presets (CRD-048)
LK.ST_MODES = { stills = true, rings = true, colours = true, sizes = true }
-- sizes mode (CRD-048; LuciDin, 16 Nov: our versions of the game's portals should "carry the game's own dimensions ... Right now the shapes
-- default to a perfect circle"): each game look whose ring material the Designer offers, with every part but its ring switched off, at
-- the effect's place; then that ring material on our plane at 1.8 x 1.8 m at the same place. Same camera, same depth: make_previews.py
-- --measure compares the two on the black background and gives each game ring its game look's width and height as the hub draws it.
-- Shadowgate Blue has no look of its own: it takes Shadowgate's. Shot names: size_look:<look>, size_ring:<ring material>.
LK.ST_SIZES = {
    { look = "Niagara_Portal_Friendly_White", ring = "M_Portal_Friendly_White", off = { "sparks" } },
    { look = "Niagara_Portal_Friendly", ring = "M_Portal_Friendly", off = { "sparks" } },
    { look = "Niagara_Portal_Garden", ring = "M_Portal_Garden", off = { "sparks", "Vine1", "Vine2", "Vine3", "Vine4", "Vine5", "Vine6", "Vine7", "Vine8" } },
    { look = "Niagara_Portal_Torii", ring = "M_Portal_Torii", off = { "HangingParticulates" } },
    { look = "Niagara_Portal_Salem", ring = "M_Portal_Salem", off = { "sparks" } },
    { look = "Niagara_Portal_Shadowgate2", ring = "M_Portal_Shadowgate2", off = { "sparks" }, also = "M_Portal_Shadowgate_Blue" },
    { look = "Niagara_Portal_Botanical_Green", ring = "M_Portal_Botanical_Green", off = { "Ivy" } },
    { look = "Niagara_Portal_Botanical_Red", ring = "M_Portal_Botanical_Red", off = { "Ivy" } },
    { look = "Niagara_Portal_Door", ring = "M_WorldPortal_Warehouse", off = { "smoke", "sparks" } },
}
-- colours mode (CRD-048; LuciDin, 16 Nov: "only do previews of the in-game colors (ROYGBIV)"): every ring of the rings mode shot grey,
-- then in each of the config editor's 7 preset colours (hubdata.LIGHT_PRESETS, 0-255 as the editor writes them / 255), each colour at
-- the hub's formula (each tint parameter's own grey level x the colour). Shot names: <ring key> (grey), <ring key>--<Colour>.
LK.ST_PRESETS = { { "Red", 0xFF, 0x20, 0x20 }, { "Orange", 0xFF, 0x8A, 0x1A }, { "Yellow", 0xFF, 0xE8, 0x1A }, { "Green", 0x2E, 0xE6, 0x5C },
    { "Blue", 0x2A, 0x6B, 0xFF }, { "Indigo", 0x4B, 0x2A, 0xB5 }, { "Violet", 0xA0, 0x30, 0xFF } }
-- In the colours run the 10 game rings are shot as the hub draws them at their starting size (CRD-048: each game look's own width and
-- height, measured in the sizes mode): plane = seen size / fill. { seen width, seen height, fill }, the hub's GAME_RING_SIZE / _FILL.
LK.ST_RING_SEEN = {
    M_Portal_Friendly_White = { 1.44, 1.60, 0.56 }, M_Portal_Friendly = { 1.38, 1.59, 0.56 }, M_Portal_Garden = { 1.36, 1.82, 0.56 },
    M_Portal_Torii = { 1.32, 1.34, 0.56 }, M_Portal_Salem = { 2.42, 2.68, 0.89 }, M_Portal_Shadowgate2 = { 2.48, 2.67, 0.89 },
    M_Portal_Shadowgate_Blue = { 2.49, 2.77, 0.89 }, M_Portal_Botanical_Green = { 1.48, 1.47, 0.56 }, M_Portal_Botanical_Red = { 1.48, 1.53, 0.56 },
    M_WorldPortal_Warehouse = { 1.54, 1.84, 0.79 },
}
LK.st_mode_label = function(s) return s.sizes and "sizes" or (s.colours and "colours" or (s.grey and "rings" or "stills")) end
-- The four portal types (CRD-048) in the colours run, after the rings, drawn as the hub draws them (its Designs.TYPES): each at the hub's
-- starting size, with its colour rule (Black Hole black, Tiny and Rift white, the lightning sphere its own), the lightning sphere at
-- Opacity 0.5 (LuciDin's in-game test, 16 Nov). Names as the editor looks for them: <type>.png, <type>--<Colour>.png. Rift (CRD-050):
-- our own crack M_PortalHubLooks_Rift from the pak (colour into Color, white without one: LuciDin, 16 Nov), as the hub draws it; without
-- the pak the game's M_Portal_Rift, uncoloured (one shot, noted). In colours mode Shift + SCROLL LOCK after the test shot shoots only
-- Rift's 8 (default + 7 presets, under a minute) instead of the whole run.
LK.ST_SPHERE_CM = 436.1     -- both spheres at scale 1 (StaticMesh GetBounds in the variants mode, 16 Nov)
LK.ST_TYPES = {
    { key = "BlackHole", mesh = "/Game/Particles/Materials/SM_Sphere_BlackHole.SM_Sphere_BlackHole", mat = "M_BlackHole_SnowPortal", d = 2.0,
        tint = { "InnerColor", "OuterColor" }, untinted = { 0.0, 0.0, 0.0 } },
    { key = "LightningSphere", mesh = "/Game/Particles/Materials/SM_Sphere_Lightning.SM_Sphere_Lightning", mat = "M_Lightning_Sphere", d = 2.0,
        tint = { "ShockColor", "OutlineColor" }, params = { Opacity = 0.5 } },
    { key = "Tiny", mat = "M_Sprite", w = 0.6, h = 0.6, tint = { "Color" } },
    { key = "Rift", mat = "M_Portal_Rift", own = "/Game/Mods/PortalHubLooks/Materials/M_PortalHubLooks_Rift.M_PortalHubLooks_Rift", w = 2.0, h = 2.0,
        look = "Niagara_Portal_Rift", off = { "rift" }, tint = { "Color" }, untinted = { 1.0, 1.0, 1.0 } },
}
LK.ST_RIFT_PATH = LK.ST_TYPES[4].own
LK.ST_EMPTY = function()
    return { step = 0, pad = nil, pl = nil, look0 = nil, base = nil, cam = nil, viewing = false, dist = 300, up = 0, side = 1,
        running = false, i = 0, list = nil, ring = nil, hidden = false, standin = nil, grey = false, colours = false, sizes = false }
end
LK.st = LK.ST_EMPTY()
LK.st_gen = 0   -- bumped on every start, stop and end: a delayed step of an old run sees the change and does nothing
LK.stills_list = function(grey, colours, sizes, only)
    local list = {}
    if sizes then
        for _, z in ipairs(LK.ST_SIZES) do
            list[#list + 1] = { kind = "look_ring", key = "size_look:" .. z.look, look = z.look, off = z.off }
            list[#list + 1] = { kind = "ring", key = "size_ring:" .. z.ring, mi = z.ring, w = 1.8, h = 1.8 }
            if z.also then list[#list + 1] = { kind = "ring", key = "size_ring:" .. z.also, mi = z.also, w = 1.8, h = 1.8 } end
        end
        return list
    end
    if not grey then
        for _, look in ipairs(LK.LOOKS) do list[#list + 1] = { kind = "game", key = look } end
    end
    for _, g in ipairs(LK.GEO) do list[#list + 1] = { kind = "geo", key = (g.name:gsub("^MI_Geo", "Geo_")), mi = g.name, w = g.w, h = g.h } end
    -- the game's ring materials on the same surface (CRD-044, optional: "if cheap in the same run"), untinted, every ring but the plain
    -- window (as the mesh ring), at 1.8 x 1.8 m (the Round Geo's size)
    for i = 1, #LK.TINT_RINGS - 1 do
        if not LK.ST_SKIP[LK.TINT_RINGS[i]] then
            list[#list + 1] = { kind = "ring", key = LK.TINT_RINGS[i], mi = LK.TINT_RINGS[i], w = 1.8, h = 1.8 }
        end
    end
    if not colours then return list end
    for _, d in ipairs(list) do        -- colours mode: a game ring at its starting size, as the hub draws it
        local z = d.kind == "ring" and LK.ST_RING_SEEN[d.mi]
        if z then d.w, d.h = z[1] / z[3], z[2] / z[3] end
    end
    local out = {}      -- colours mode: each ring grey, then in each preset (same ring, same size)
    for _, d in ipairs(list) do
        out[#out + 1] = d
        for _, c in ipairs(LK.ST_PRESETS) do
            out[#out + 1] = { kind = d.kind, key = d.key .. "--" .. c[1], mi = d.mi, w = d.w, h = d.h, tint = { c[2] / 255, c[3] / 255, c[4] / 255 }, colour = c[1] }
        end
    end
    for _, t in ipairs(LK.ST_TYPES) do     -- then the four portal types, each in its own default and the presets (Rift too, CRD-050)
        out[#out + 1] = { kind = "type", key = t.key, t = t }
        if t.tint then
            for _, c in ipairs(LK.ST_PRESETS) do
                out[#out + 1] = { kind = "type", key = t.key .. "--" .. c[1], t = t, tint = { c[2] / 255, c[3] / 255, c[4] / 255 }, colour = c[1] }
            end
        end
    end
    if only then        -- Shift + SCROLL LOCK in colours mode: one type's shots only (CRD-050: Rift)
        local some = {}
        for _, d in ipairs(out) do if d.t and d.t.key == only then some[#some + 1] = d end end
        return some
    end
    return out
end
LK.st_note = function(line)
    local f = io.open(LK.STILLS_FILE, "ab")
    if not f then
        if not LK.st_note_warned then LK.st_note_warned = true; log("  stills: can't write " .. LK.STILLS_FILE .. " (shots still taken, but make_previews.py can't name them)") end
        return
    end
    f:write(line .. "\n")
    f:close()
end
LK.st_world = function()
    local pc = player_controller()
    local ok, w = pcall(function() return pc:GetWorld() end)
    if ok and valid(w) then return w end
    local okU, U = pcall(require, "UEHelpers")
    if okU and type(U) == "table" and U.GetWorld then
        local ok2, w2 = pcall(U.GetWorld)
        if ok2 and valid(w2) then return w2 end
    end
    return nil
end
LK.st_cam_spot = function()
    local s = LK.st
    local okL, l = pcall(function() return s.pad:K2_GetActorLocation() end)
    local okR, r = pcall(function() return s.pad:K2_GetActorRotation() end)
    if not (okL and okR and l and r) then return nil end
    local rad = math.rad(r.Yaw)
    local d = s.dist * s.side   -- in front = along the pad's own facing (where the game puts a player who comes out of it)
    return { X = l.X + math.cos(rad) * d, Y = l.Y + math.sin(rad) * d, Z = l.Z + s.base.Z + s.up },
        { Pitch = 0, Yaw = (r.Yaw + (s.side > 0 and 180 or 0)) % 360, Roll = 0 }
end
LK.st_spot_text = function(loc, rot)
    local s = LK.st
    return string.format("%.0f, %.0f, %.0f facing yaw %.0f (%.0f cm %s the pad, height %+.0f cm)", loc.X, loc.Y, loc.Z, rot.Yaw, s.dist,
        s.side > 0 and "in front of" or "behind", s.up)
end
LK.st_ring_off = function()
    local s = LK.st
    if valid(s.ring) then pcall(function() s.ring:K2_DestroyComponent(s.ring) end) end
    s.ring = nil
    if s.hidden and valid(s.pl) then pcall(function() s.pl:SetVisibility(true, false) end) end
    s.hidden = false
end
-- The Geo rings' surface: the calls the mesh ring has used since CRD-042 / CRD-043, in its order (collision off before the mesh).
LK.st_ring_on = function()
    local s = LK.st
    if valid(s.ring) then return true end
    local cls = StaticFindObject("/Script/Engine.StaticMeshComponent")
    local sc = LK.square_c()
    local sh = sc and LK.MESH_SHAPES[sc]
    local mesh = sh and LK.obj(sh.path)
    if not (valid(cls) and mesh) then log("  stills: StaticMeshComponent class or the engine plane not found") return false end
    local ok, comp = pcall(function()
        return s.pad:AddComponentByClass(cls, false, { Rotation = { X = 0, Y = 0, Z = 0, W = 1 }, Translation = { X = 0, Y = 0, Z = 0 }, Scale3D = { X = 1, Y = 1, Z = 1 } }, false)
    end)
    if not (ok and valid(comp)) then log("  stills: no ring component (" .. one_line(comp) .. ")") return false end
    if not pcall(function() comp:SetCollisionEnabled(0) end) then
        pcall(function() comp:K2_DestroyComponent(comp) end)
        log("  stills: the ring's collision could not be switched off; removed")
        return false
    end
    pcall(function() comp:SetStaticMesh(mesh) end)
    pcall(function() comp:K2_SetRelativeLocation({ X = s.base.X, Y = s.base.Y, Z = s.base.Z }, false, {}, true) end)
    pcall(function() comp:K2_SetRelativeRotation({ Pitch = sh.pitch, Yaw = sh.yaw, Roll = sh.roll }, false, {}, true) end)
    s.ring = comp
    if not s.hidden then s.hidden = pcall(function() s.pl:SetVisibility(false, false) end) end
    log("  stills: Geo surface built on " .. tostring(pad_id(s.pad)) .. " (" .. sh.name .. ", at the effect's place); the pad's own look hidden: " .. tostring(s.hidden))
    return true
end
LK.st_show = function(d)
    local s = LK.st
    if d.kind == "look_ring" then        -- sizes mode: the look with only its ring part on, at the effect's place (where the plane goes)
        LK.st_ring_off()
        local sys = LK.obj("/Game/Particles/" .. d.look .. "." .. d.look)
        if not sys then log("  look not found: " .. d.look) return false end
        local ok, err = pcall(function() s.pl:SetAsset(sys, true); s.pl:Activate(true) end)
        if not ok then log("  SetAsset " .. d.look .. ": " .. one_line(err)) return false end
        for _, part in ipairs(d.off) do pcall(function() s.pl:SetEmitterEnable(FName(part), false) end) end
        pcall(function() s.pl:K2_SetRelativeLocation({ X = s.base.X, Y = s.base.Y, Z = s.base.Z }, false, {}, true) end)
        d.note = "only its ring on (" .. table.concat(d.off, ", ") .. " off), at the effect's place"
        return true
    end
    if d.kind == "game" then
        LK.st_ring_off()
        local sys = LK.obj("/Game/Particles/" .. d.key .. "." .. d.key)
        if not sys then log("  look not found: " .. d.key) return false end
        local ok, err = pcall(function() s.pl:SetAsset(sys, true); s.pl:Activate(true) end)
        if not ok then log("  SetAsset " .. d.key .. ": " .. one_line(err)) return false end
        local h = LK.heights[d.key] or LK.sheet[d.key] or LK.PICKS[d.key] or s.base.Z
        pcall(function() s.pl:K2_SetRelativeLocation({ X = s.base.X, Y = s.base.Y, Z = h }, false, {}, true) end)
        d.note = string.format("look at %.1f cm", h)
        return true
    end
    if not LK.st_ring_on() then return false end
    if d.kind == "type" then return LK.st_show_type(d) end
    local parent = LK.ring_obj(d.mi)
    local lib = StaticFindObject("/Script/Engine.Default__KismetMaterialLibrary")
    if not (parent and valid(lib)) then return false end
    local ok, mid = pcall(function() return lib:CreateDynamicMaterialInstance(s.pad, parent, FName("None"), 0) end)
    if not (ok and valid(mid)) then log("  no instance (" .. one_line(mid) .. ")") return false end
    local okM, err = pcall(function() s.ring:SetMaterial(0, mid) end)
    if not okM then log("  SetMaterial: " .. one_line(err)) return false end
    pcall(function() s.ring:SetRelativeScale3D({ X = d.w, Y = d.h, Z = 1.0 }) end)
    d.note = string.format("%.2f x %.2f m", d.w, d.h)
    if s.grey then d.note = d.note .. (d.tint and (", " .. d.colour .. ": ") or ", grey: ") .. LK.st_grey(mid, d.tint) end
    return true
end
-- a portal type on the stills surface (CRD-048): its mesh (a sphere unturned, else the plane as square C), its material at the hub's
-- starting size and settings, its colour; Rift also puts Rift's look back on the pad with only its rift part off, and shows it
LK.st_show_type = function(d)
    local s, t = LK.st, d.t
    local mesh = LK.obj(t.mesh or LK.MESH_SHAPES[LK.square_c()].path)
    local parent, own = nil, false
    if t.own then       -- Rift (CRD-050): our own crack from the pak, else the game's (uncoloured)
        if not LK.st_own_tried then
            LK.st_own_tried = true
            log("  first load of our own Rift crack next: " .. t.own .. " from PortalHubLooks_P (if the game crashes now, it was this load or its shaders)")
        end
        parent = LK.load_own(t.own)
        own = parent ~= nil
        if not own then log("  " .. t.key .. ": our crack not found (is PortalHubLooks_P in Content\\Paks\\~mods?); the game's " .. t.mat .. " instead, uncoloured") end
    end
    parent = parent or LK.obj("/Game/Particles/Materials/" .. t.mat .. "." .. t.mat)
    local lib = StaticFindObject("/Script/Engine.Default__KismetMaterialLibrary")
    if not (mesh and parent and valid(lib)) then log("  " .. t.key .. ": mesh or material not found") return false end
    pcall(function() s.ring:SetStaticMesh(mesh) end)
    local sc = LK.MESH_SHAPES[LK.square_c()]
    local rot = t.mesh and { Pitch = 0, Yaw = 0, Roll = 0 } or { Pitch = sc.pitch, Yaw = sc.yaw, Roll = sc.roll }
    pcall(function() s.ring:K2_SetRelativeRotation(rot, false, {}, true) end)
    local ok, mid = pcall(function() return lib:CreateDynamicMaterialInstance(s.pad, parent, FName("None"), 0) end)
    if not (ok and valid(mid)) then log("  no instance (" .. one_line(mid) .. ")") return false end
    pcall(function() s.ring:SetMaterial(0, mid) end)
    if t.mesh then
        local k = t.d * 100 / LK.ST_SPHERE_CM
        pcall(function() s.ring:SetRelativeScale3D({ X = k, Y = k, Z = k }) end)
        d.note = string.format("%.2f m across", t.d)
    else
        pcall(function() s.ring:SetRelativeScale3D({ X = t.w, Y = t.h, Z = 1.0 }) end)
        d.note = string.format("%.2f x %.2f m", t.w, t.h)
    end
    for k, x in pairs(t.params or {}) do pcall(function() mid:SetScalarParameterValue(FName(k), x) end) end
    local col = d.tint or t.untinted
    if t.own and not own then
        d.note = d.note .. ", the game's " .. t.mat .. " (no pak), no colour"
    elseif col and t.tint then
        for _, p in ipairs(t.tint) do pcall(function() mid:SetVectorParameterValue(FName(p), { R = col[1], G = col[2], B = col[3], A = 1.0 }) end) end
        d.note = d.note .. string.format(", %s %.3f, %.3f, %.3f", d.colour or "default", col[1], col[2], col[3])
    else
        d.note = d.note .. (t.tint and ", its own colours" or ", no colour")
    end
    if t.look then
        local sys = LK.obj("/Game/Particles/" .. t.look .. "." .. t.look)
        if sys then pcall(function() s.pl:SetAsset(sys, true); s.pl:Activate(true) end) end
        for _, part in ipairs(t.off or {}) do pcall(function() s.pl:SetEmitterEnable(FName(part), false) end) end
        if s.hidden then pcall(function() s.pl:SetVisibility(true, false) end); s.hidden = false end
        d.note = d.note .. ", " .. t.look .. " with its " .. table.concat(t.off, ", ") .. " part off"
    end
    return true
end
-- grey: each tint colour at its own grey level x (1, 1, 1), exactly as the hub's Designs code does it for a design with no colour
-- (both calls tried since CRD-042); with tint (colours mode, CRD-048) grey level x the colour, as the hub draws a design's tint
LK.st_grey = function(mid, tint)
    tint = tint or { 1.0, 1.0, 1.0 }
    local out = {}
    for _, p in ipairs(LK.TINT_PARAMS) do
        local g = 1.0
        pcall(function()
            local c = mid:K2_GetVectorParameterValue(FName(p))
            if type(c) ~= "nil" and type(c) ~= "string" and c.R then g = 0.2126 * c.R + 0.7152 * c.G + 0.0722 * c.B end
        end)
        local ok = pcall(function() mid:SetVectorParameterValue(FName(p), { R = g * tint[1], G = g * tint[2], B = g * tint[3], A = 1.0 }) end)
        out[#out + 1] = string.format("%s %.3f%s", p, g, ok and "" or " FAILED")
    end
    return table.concat(out, ", ")
end
LK.st_shoot = function(key, kind, i)
    local pc = player_controller()
    local ksl = StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")
    if not (valid(pc) and valid(ksl)) then log("  no controller or KismetSystemLibrary: no shot") return false end
    if not LK.shot_tried then
        LK.shot_tried = true
        LK.untried("KismetSystemLibrary:ExecuteConsoleCommand('" .. LK.SHOT_CMD .. "')")
    end
    LK.st_note(string.format("shot\t%d\t%s\t%s\t%d", i or 0, key, kind, os.time()))   -- noted first: a crash still leaves the line
    local ok, err = pcall(function() ksl:ExecuteConsoleCommand(pc, LK.SHOT_CMD, pc) end)
    if not ok then log("  shot FAILED: " .. one_line(err)) end
    return ok
end
-- Stand-in pad (LuciDin, 15 Nov: "a map that is well lit but it holds 0 portals"): with no pad within 15 m, the first SCROLL LOCK in
-- stills mode spawns one LK.ST_STANDIN_CM ahead of the player on the floor, facing the player, so the camera (LK.st.dist in front of it)
-- stands between the pad and the player. The same spawn and settings as the lab's INSERT preview (tried): the teleporter Blueprint,
-- MyTeleporterID cordona_stills, destination None (it leads nowhere), active. Nothing goes into manual_exits.lua or a save; it is
-- destroyed when the stills end (PAUSE, end of run, a stop, [).
LK.ST_STANDIN_CM = 450
LK.ST_STANDIN_ID = "cordona_stills"
LK.st_standin = function()
    local pc = player_controller()
    local pawn = pc and pc.Pawn
    if not valid(pawn) then log("stills: no player pawn for a stand-in pad") return nil end
    local okL, l = pcall(function() return pawn:K2_GetActorLocation() end)
    if not okL then log("stills: the player's place can't be read") return nil end
    local half, yaw = 0, 0
    pcall(function() half = pawn.CapsuleComponent:GetScaledCapsuleHalfHeight() end)
    pcall(function() yaw = pc:GetControlRotation().Yaw end)
    local rad = math.rad(yaw)
    local at = { X = l.X + math.cos(rad) * LK.ST_STANDIN_CM, Y = l.Y + math.sin(rad) * LK.ST_STANDIN_CM, Z = l.Z - half }
    local facing = (yaw + 180) % 360
    local world = LK.st_world()
    local class = StaticFindObject(TELEPORTER_CLASS)
    if not (valid(world) and valid(class)) then log("stills: the world or the teleporter class was not found") return nil end
    log(string.format("---- STILLS STAND-IN PAD (SCROLL LOCK, no pad within 15 m): at %.0f, %.0f, %.0f facing yaw %.0f, %d cm ahead of you; leads nowhere",
        at.X, at.Y, at.Z, facing, LK.ST_STANDIN_CM))
    local ok, pad = pcall(function() return world:SpawnActor(class, at, { Pitch = 0.0, Yaw = facing, Roll = 0.0 }) end)
    if not (ok and valid(pad)) then log("  no pad (" .. one_line(pad) .. ")") say("Stand-in pad failed", 3) return nil end
    local okW, err = pcall(function()
        pad.MyTeleporterID = FName(LK.ST_STANDIN_ID)
        pad.DestinationTeleporterID = FName("None")
        pad.IsTeleporterActive = true
    end)
    if not okW then log("  settings: " .. one_line(err)) end
    pcall(function() pad:OnRep_IsTeleporterActive() end)
    if not valid(pad.ParticleLoop) then log("  the stand-in has no effect component; removed") LK.st_drop_standin(pad) return nil end
    say("Stand-in pad placed: stay where you are")
    return pad
end
LK.st_drop_standin = function(pad)
    if not valid(pad) then return nil end
    local ok = pcall(function() pad:K2_DestroyActor() end)
    log("  stand-in pad removed: " .. tostring(ok))
    return ok
end
LK.stills_press = function()
    local s = LK.st
    if s.running then LK.stills_end("SCROLL LOCK during the run: stopped at " .. s.i .. "/" .. #s.list) return end
    if s.step == 0 then
        local standin = nil
        if not LK.nearest_pad() then   -- no pad within 15 m: a stand-in pad in front of the player (LuciDin, 15 Nov: a well-lit map with no portals)
            standin = LK.st_standin()
            if not standin then return end
        end
        local pad, pl, look = LK.target("stills")
        local function fail(msg) log(msg) LK.st_drop_standin(standin) LK.st = LK.ST_EMPTY() end
        if not pad then return fail("stills: no pad to shoot") end
        local okB, b = pcall(function() local v = pl.RelativeLocation; return { X = v.X, Y = v.Y, Z = v.Z } end)
        if not okB then return fail("stills: the effect's place can't be read") end
        local cls = StaticFindObject("/Script/Engine.CameraActor")
        local world = LK.st_world()
        if not (valid(cls) and valid(world)) then return fail("stills: the CameraActor class or the world was not found") end
        LK.st = LK.ST_EMPTY()
        s = LK.st
        s.pad, s.pl, s.look0, s.base, s.standin = pad, pl, look, b, standin
        if LK.st_rings_mode() then s.grey, s.dist, s.up = true, LK.ST_RING_DIST, LK.ST_RING_UP end
        s.colours = LK.mode_name() == "colours"
        s.sizes = LK.mode_name() == "sizes"
        if s.sizes then s.dist, s.up = LK.ST_RING_DIST, LK.ST_RING_UP end      -- the rings' framing (439 cm); the ring planes stay untinted
        local loc, rot = LK.st_cam_spot()
        if not loc then return fail("stills: the pad's place can't be read") end
        log("---- STILLS step 1/3 (SCROLL LOCK in " .. LK.st_mode_label(s) .. " mode): a camera for pad " .. tostring(pad_id(pad)) .. " (" .. look .. ") at " .. LK.st_spot_text(loc, rot))
        LK.untried("World:SpawnActor(CameraActor)")
        local ok, cam = pcall(function() return world:SpawnActor(cls, loc, rot) end)
        if not (ok and valid(cam)) then return fail("  no camera (" .. one_line(cam) .. ")") end
        s.cam, s.step = cam, 1
        log("  spawned (nothing to see yet). Stand out of the line between it and the pad. Next SCROLL LOCK: view from the camera")
        say("Stills 1/3: camera placed")
        return
    end
    if not (valid(s.pad) and valid(s.pl) and valid(s.cam)) then LK.stills_end("the pad or the camera is gone") return end
    if s.step == 1 then
        local pc = player_controller()
        if not pc then log("stills: no player controller") return end
        log("---- STILLS step 2/3 (SCROLL LOCK): view from the camera")
        LK.untried("PlayerController:SetViewTargetWithBlend(camera)")
        local ok, err = pcall(function() pc:SetViewTargetWithBlend(s.cam, 0.0, 0, 0.0, false) end)
        if not ok then log("  FAILED: " .. one_line(err)) return end
        s.viewing, s.step = true, 2
        log("  viewing from the camera. Frame it with M / N (distance), O / P (height), LEFT / RIGHT (other side); next SCROLL LOCK: one test shot")
        say("Stills 2/3: camera view (M/N, O/P, LEFT/RIGHT frame it)")
        return
    end
    if s.step == 2 then
        log("---- STILLS step 3/3 (SCROLL LOCK): one test shot, console command '" .. LK.SHOT_CMD .. "'")
        if not LK.st_shoot("test", "test", 0) then return end
        s.step = 3
        log("  sent. Look in %LOCALAPPDATA%\\AbioticFactor\\Saved\\Screenshots for the picture (no HUD in it?); next SCROLL LOCK: shoot all " .. #LK.stills_list(s.grey, s.colours, s.sizes) .. (s.sizes and " shots: each game look's ring alone, then that ring on our plane" or s.colours and " shots: the rings grey and in the 7 preset colours, then the 4 portal types" or (s.grey and " rings, grey" or " designs")))
        if s.colours then log("  or Shift + SCROLL LOCK: only Rift's " .. #LK.stills_list(true, true, false, "Rift") .. " shots (its default and the 7 presets, CRD-050)") end
        say("Test shot taken: next SCROLL LOCK shoots every design")
        return
    end
    LK.stills_run()
end
LK.stills_run = function(only)
    local s = LK.st
    LK.st_gen = LK.st_gen + 1
    s.running, s.i, s.list = true, 0, LK.stills_list(s.grey, s.colours, s.sizes, only)
    local secs = #s.list * (LK.ST_SETTLE_MS + LK.ST_AFTER_MS) / 1000
    LK.st_note(string.format("run\t%d\t%s\t%s\t%d\t%s", os.time(), os.date("%Y-%m-%d %H:%M:%S"), tostring(pad_id(s.pad)), #s.list, LK.st_mode_label(s)))
    log(string.format("---- STILLS RUN: %d designs on %s, about %.0f s; SCROLL LOCK stops it, PAUSE ends it", #s.list, tostring(pad_id(s.pad)), secs))
    say(string.format("Shooting %d designs (about %.0f s): hands off", #s.list, secs))
    LK.stills_next(LK.st_gen)
end
LK.stills_next = function(gen)
    local s = LK.st
    if gen ~= LK.st_gen or not s.running then return end
    if not (valid(s.pad) and valid(s.pl) and valid(s.cam)) then LK.stills_end("the pad or the camera is gone (run stopped at " .. s.i .. ")") return end
    s.i = s.i + 1
    local d = s.list[s.i]
    if not d then LK.stills_end(string.format("run finished: %d designs; next: python tools\\dev\\make_previews.py", #s.list)) return end
    if not LK.st_show(d) then
        log(string.format("---- STILL %d/%d: %s (%s): could not be put on, skipped", s.i, #s.list, d.key, d.kind))
        LK.st_note(string.format("skip\t%d\t%s\t%s\t%d", s.i, d.key, d.kind, os.time()))
        later(LK.ST_AFTER_MS, function() LK.stills_next(gen) end)
        return
    end
    later(LK.ST_SETTLE_MS, function()
        if gen ~= LK.st_gen or not LK.st.running then return end
        log(string.format("---- STILL %d/%d: %s (%s, %s)", s.i, #s.list, d.key, d.kind, d.note or ""))
        LK.st_shoot(d.key, d.kind, s.i)
        later(LK.ST_AFTER_MS, function() LK.stills_next(gen) end)
    end)
end
LK.stills_end = function(tag)
    local s = LK.st
    LK.st_gen = LK.st_gen + 1
    if s.step == 0 then log("stills (" .. tag .. "): nothing to end") return end
    local did = {}
    if s.i > 0 and valid(s.pl) then   -- the run changed the pad's look: its own look back, at its own height
        LK.st_ring_off()
        local sys = LK.obj("/Game/Particles/" .. s.look0 .. "." .. s.look0)
        local okA = sys and pcall(function() s.pl:SetAsset(sys, true); s.pl:Activate(true) end)
        pcall(function() s.pl:K2_SetRelativeLocation({ X = s.base.X, Y = s.base.Y, Z = s.base.Z }, false, {}, true) end)
        did[#did + 1] = "the pad's own look back (" .. tostring(s.look0) .. "): " .. tostring(okA)
    end
    if s.viewing then
        local pc = player_controller()
        local pawn = pc and pc.Pawn
        local okV = valid(pawn) and pcall(function() pc:SetViewTargetWithBlend(pawn, 0.0, 0, 0.0, false) end)
        did[#did + 1] = "own view back: " .. tostring(okV)
    end
    if valid(s.cam) then did[#did + 1] = "camera removed: " .. tostring(pcall(function() s.cam:K2_DestroyActor() end)) end
    if valid(s.standin) then did[#did + 1] = "stand-in pad removed: " .. tostring(pcall(function() s.standin:K2_DestroyActor() end)) end
    LK.st = LK.ST_EMPTY()
    log("---- STILLS END (" .. tag .. "): " .. (#did > 0 and table.concat(did, ", ") or "nothing changed yet"))
    say("Stills ended")
end
LK.st_cam_ok = function(tag)
    local s = LK.st
    if s.running then log("stills " .. tag .. ": the camera stays put during a run") say("Camera stays put during a run", 2) return false end
    if valid(s.cam) and valid(s.pad) then return true end
    log("stills " .. tag .. ": press SCROLL LOCK at a pad first (the camera)") say("SCROLL LOCK first", 2)
    return false
end
LK.st_move = function(tag)
    local s = LK.st
    local loc, rot = LK.st_cam_spot()
    if not loc then log("stills " .. tag .. ": the pad's place can't be read") return end
    if not LK.st_move_tried then
        LK.st_move_tried = true
        LK.untried("Actor:K2_SetActorLocationAndRotation on the camera")
    end
    local ok, err = pcall(function() s.cam:K2_SetActorLocationAndRotation(loc, rot, false, {}, true) end)
    log("---- STILLS CAMERA (" .. tag .. "): " .. LK.st_spot_text(loc, rot) .. (ok and "" or (" FAILED: " .. one_line(err))))
    say(string.format("Camera %.0f cm away, height %+.0f cm", s.dist, s.up))
end
LK.stills_distance = function(f)
    if not LK.st_cam_ok("distance") then return end
    LK.st.dist = LK.st.dist * f
    LK.st_move("M/N")
end
LK.stills_height = function(dz)
    if not LK.st_cam_ok("height") then return end
    LK.st.up = LK.st.up + dz
    LK.st_move("O/P")
end
LK.stills_side = function()
    if not LK.st_cam_ok("side") then return end
    LK.st.side = -LK.st.side
    LK.st_move("LEFT/RIGHT")
end
-- In stills and rings mode these keys do the above; every other mode is unchanged. Leaving either with [ ends the stills.
LK.in_stills = function(name, fn)
    local base = LK[name]
    LK[name] = function(...)
        local m = LK.mode_name()
        if LK.ST_MODES[m] then return fn(...) end
        return base(...)
    end
end
-- Stills modes, while no run is going (CRD-050): SCROLL LOCK steps the stills as before; Shift + SCROLL LOCK shoots only Rift's 8 in
-- colours mode after the test shot, and does nothing else anywhere (LuciDin, 26 Nov: pressed in rings mode, the plain press that fires
-- with it started the whole rings run). The plain bind fires with Shift held, so both are gathered LK.STEP_WINDOW_MS (Shift wins), as
-- SCROLL LOCK in mesh mode. While a run goes, SCROLL LOCK stops it at once, as before.
LK.st_rift_ready = function()
    local s = LK.st
    return LK.mode_name() == "colours" and s.step == 3 and not s.running and valid(s.pad) and valid(s.pl) and valid(s.cam)
end
LK.st_gate = function(kind)
    if LK.st_pending then
        if kind == "shift" then LK.st_pending = "shift" end
        return
    end
    LK.st_pending = kind
    later(LK.STEP_WINDOW_MS, function()
        local k = LK.st_pending
        LK.st_pending = nil
        if not LK.ST_MODES[LK.mode_name()] then return end
        if k ~= "shift" then LK.stills_press() return end
        if LK.st_rift_ready() then
            log("---- STILLS (Shift + SCROLL LOCK in colours mode): only Rift's shots")
            LK.stills_run("Rift")
            return
        end
        local m = LK.mode_name()
        if m ~= "colours" then
            log("Shift + SCROLL LOCK: the Rift-only run is in colours mode; this is " .. m .. " mode, so nothing was started ([ until the screen says colours)")
            say("Shift + SCROLL LOCK: colours mode only (now " .. m .. ")", 3)
        else
            log("Shift + SCROLL LOCK in colours mode: after the test shot (SCROLL LOCK x3 first) it shoots only Rift's 8; nothing was started")
            say("Shift + SCROLL LOCK: after the test shot", 3)
        end
    end)
end
LK.in_stills("make_mid", function() if LK.st.running then LK.stills_press() else LK.st_gate("plain") end end)
LK.in_stills("hide_own", function() LK.stills_end("PAUSE") end)
LK.in_stills("rescale", LK.stills_distance)
LK.in_stills("nudge", LK.stills_height)
LK.in_stills("side", LK.stills_side)
LK.next_mode_base = LK.next_mode
LK.next_mode = function()
    local was = LK.mode_name()
    LK.next_mode_base()
    if LK.ST_MODES[was] and LK.st.step > 0 then LK.stills_end("[") end
    if was == "variants" and LK.va.pad then LK.va_end("[") end
end

-- Variants survey (CRD-048; LuciDin, 16 Nov: "Add in a "Black Hole" portal type (no colors, just the black hole component from the
-- SnowFlurry portal type)", "Add the "tiny" portal design as a custom variant", "Add the "rift" portal design as a custom variant";
-- his answers: try colour and size in the lab, and "Is there a way we can create our own Tiny and Rift variants like how we did for the
-- other Game Portal copies?"). [ -> variants; on the nearest pad (none within 15 m: the stills' stand-in pad), each SCROLL LOCK puts the
-- next candidate on (the one before taken off first):
--   1 Black Hole A  SnowFlurry with every part but Blackhole switched off (SetEmitterEnable, as the hub's hideEmitters)
--   2 Black Hole B  the black hole's own mesh and material (SM_Sphere_BlackHole + M_BlackHole_SnowPortal, from SnowFlurry's cooked file)
--                   as a mesh of ours on the pad (the mesh ring's calls), the pad's own look hidden
--   3 Rift A        the game's Rift look; . sets its User.Color (October: accepted, nothing seen; retried with the presets)
--   4 Rift B        Rift's ring material (M_Portal_Rift, the crack texture) on our plane as square C, as the 10 game rings; . = its
--                   ColorMultiplier (vector or scalar: both read and logged on the first press)
--   5 Tiny A        the game's Tiny look; , puts the next material into its User.PortalTexture (M_WorldPortal = its own, M_Sprite,
--                   M_Portal_Friendly_White grey, M_Lightning); . colours that instance
--   6 Tiny B        a glow on our plane: M_Sprite (T_Flare; Color parameter)
--   7 Tiny C        the game's lightning sphere (SM_Sphere_Lightning + M_Lightning_Sphere; ShockColor / OutlineColor)
--   8 Rift C        (LuciDin, run 1: "I want that look for our own mesh version (all the rift effects as a bundle really tie it
--                   together)") Rift's look with only its rift part off (distortion, smoke, sparks stay) + Rift B's plane in its place:
--                   M / N size the plane only (the effects are sprites and keep their size); . colours the plane and User.Color
--   9 Rift D        (CRD-050) Rift C with our own crack instead (M_PortalHubLooks_Rift from PortalHubLooks_P; the game's crack takes
--                   its colour from its particles, so nothing coloured Rift C): starts white (LuciDin, 16 Nov: "Grey / white"),
--                   . steps white and the 7 presets into its Color; , picks one of its settings (Glow, HaloGlow, CoreWhite, Flicker,
--                   DistortionAmount, HaloSpread) and LEFT / RIGHT change it, to tune the look. Without the pak: the game's crack.
-- (Run 2 and 3 dropped Tiny D, the window alone, and Tiny E, Tiny's look under our glow: "doesn't look good"; LuciDin's picks: Black Hole
-- B, Tiny B, Rift C, and the lightning sphere as a 4th type. The Salem / Shadowgate MHE routes were dropped too: their Designer rings
-- already turn, a plain look stays fixed. Garden and Torii turned per pad with I, as CRD-042 found.)
-- , on Tiny C (run 3: "the outside of the sphere ... has some rendering issues"; the material is made to be seen from inside): steps
-- which of its own settings LEFT / RIGHT change (Fresnel_ExponentIn, Fresnel_BaseReflectFractionIn, Opacity, Zaps_Speed; each read and
-- logged first); LEFT / RIGHT = that value / 1.5 and x 1.5 (0 -> 0.1; 0-1 settings kept in 0-1). / measures our mesh (StaticMesh
-- GetBounds, read only, untried: its own press) so the hub and the editor's scale preview know the spheres' real size.
-- I (variants mode) turns the candidate to face you every LK.VA_FACE_MS, sideways only (LuciDin: "Sideways only"): our flat mesh (its
-- square C stance + the angle to you in the pad's frame), else the look itself; I again stops and puts its turn back. Spheres need none.
-- . steps grey (as it is), then the 7 preset colours; M / N size x1.1 / /1.1 (Shift x1.01): a look's ParticleLoop scale, our mesh's
-- scale; O / P height +-10 cm (Shift 1 cm); U turns our mesh inside out and back (a mirrored scale: Tiny C drew inside-out in run 1);
-- PAUSE (or [) takes it off and puts the pad's own look, scale and place back. Black Hole A takes no colour; Black Hole B starts
-- completely black (LuciDin, run 1: "Can Black Hole have colors enabled, just to see if color CAN be passed to it? The default color
-- for Black Hole should be Completely Black"): . steps black, the 7 presets, then the material's own colours. Visual only: nothing
-- saved, a respawned pad (NUMPAD 1, reload) comes back as it was.
-- New assets on tried calls: each candidate's first press names what it loads before the call (LK.untried).
LK.VA_PLANE = "/Engine/BasicShapes/Plane.Plane"
LK.VARIANTS = {
    { key = "blackhole_look", label = "Black Hole A: SnowFlurry, only its Blackhole part on", look = "Niagara_Portal_SnowFlurry",
        off = { "smoke", "snowflakes", "SnowParticle01", "SnowParticle02", "Swirl" } },
    { key = "blackhole_mesh", label = "Black Hole B: the black-hole sphere as our mesh", mesh = "/Game/Particles/Materials/SM_Sphere_BlackHole.SM_Sphere_BlackHole",
        mat = "M_BlackHole_SnowPortal", size = { 1.0, 1.0, 1.0 }, params = { "InnerColor", "OuterColor" }, black = true },
    { key = "rift_look", label = "Rift A: the game's Rift look (User.Color)", look = "Niagara_Portal_Rift", colour = "user" },
    { key = "rift_plane", label = "Rift B: M_Portal_Rift on our plane", mesh = LK.VA_PLANE, flat = true, mat = "M_Portal_Rift", size = { 2.0, 2.0, 1.0 },
        params = { "ColorMultiplier" } },
    { key = "tiny_look", label = "Tiny A: the game's Tiny look (its window material)", look = "Niagara_Portal_Tiny", colour = "window" },
    { key = "tiny_flare", label = "Tiny B: a glow (M_Sprite) on our plane", mesh = LK.VA_PLANE, flat = true, mat = "M_Sprite", size = { 0.6, 0.6, 1.0 },
        params = { "Color" } },
    { key = "tiny_sphere", label = "Tiny C: the lightning sphere as our mesh", mesh = "/Game/Particles/Materials/SM_Sphere_Lightning.SM_Sphere_Lightning",
        mat = "M_Lightning_Sphere", size = { 0.5, 0.5, 0.5 }, params = { "ShockColor", "OutlineColor" },
        tune = { "Fresnel_ExponentIn", "Fresnel_BaseReflectFractionIn", "Opacity", "Zaps_Speed" }, unit = { Fresnel_BaseReflectFractionIn = true, Opacity = true } },
    { key = "rift_bundle", label = "Rift C: Rift's effects + M_Portal_Rift on our plane", look = "Niagara_Portal_Rift", off = { "rift" },
        mesh = LK.VA_PLANE, flat = true, mat = "M_Portal_Rift", size = { 2.0, 2.0, 1.0 }, params = { "ColorMultiplier" }, colour = "both" },
    { key = "rift_own", label = "Rift D: Rift's effects + our own crack (M_PortalHubLooks_Rift) on our plane", look = "Niagara_Portal_Rift", off = { "rift" },
        mesh = LK.VA_PLANE, flat = true, mat = "M_Portal_Rift", own = "/Game/Mods/PortalHubLooks/Materials/M_PortalHubLooks_Rift.M_PortalHubLooks_Rift",
        size = { 2.0, 2.0, 1.0 }, params = { "Color" }, white = true,
        tune = { "Glow", "HaloGlow", "CoreWhite", "Flicker", "DistortionAmount", "HaloSpread" }, unit = { CoreWhite = true, Flicker = true } },
}
LK.VA_FACE_MS = 100     -- the face-me turn's step: 10 times a second
LK.VA_WINDOW_MATS = { "M_WorldPortal", "M_Sprite", "M_Portal_Friendly_White", "M_Lightning" }
LK.VA_EMPTY = function()
    return { pad = nil, pl = nil, look0 = nil, base = nil, scale0 = nil, standin = nil, idx = 0, comp = nil, mid = nil, colour = 0, f = 1.0, up = 0,
        hidden = false, wmat = 0, flip = false, tune_i = 0, own = {}, face = false, rot0 = nil, tried = LK.va and LK.va.tried or {} }
end
LK.va = LK.VA_EMPTY()
LK.va_colour_text = function(i)
    if i == 0 then return "grey (as it is)" end
    local c = LK.ST_PRESETS[i]
    return string.format("%s (%.3f, %.3f, %.3f)", c[1], c[2] / 255, c[3] / 255, c[4] / 255)
end
-- the candidate off: our mesh removed, the pad's own look back as it was (asset, scale, place, shown); the pad itself stays
LK.va_clear = function()
    local v = LK.va
    local did = {}
    if v.comp then
        did[#did + 1] = "mesh removed: " .. tostring(valid(v.comp) and pcall(function() v.comp:K2_DestroyComponent(v.comp) end))
    end
    if v.face then did[#did + 1] = "face-me stopped" end
    v.face = false
    LK.va_face_gen = (LK.va_face_gen or 0) + 1
    v.comp, v.mid = nil, nil
    if valid(v.pl) and v.idx > 0 then
        if v.rot0 and v.turned then pcall(function() v.pl:K2_SetRelativeRotation(v.rot0, false, {}, true) end) end
        local sys = LK.obj("/Game/Particles/" .. v.look0 .. "." .. v.look0)
        local okA = sys and pcall(function() v.pl:SetAsset(sys, true); v.pl:Activate(true) end)
        pcall(function() v.pl:SetRelativeScale3D(v.scale0) end)
        pcall(function() v.pl:K2_SetRelativeLocation({ X = v.base.X, Y = v.base.Y, Z = v.base.Z }, false, {}, true) end)
        if v.hidden then pcall(function() v.pl:SetVisibility(true, false) end) end
        did[#did + 1] = "own look back (" .. tostring(v.look0) .. "): " .. tostring(okA)
    end
    v.hidden, v.colour, v.f, v.up, v.wmat, v.flip, v.own, v.turned, v.tune_i = false, 0, 1.0, 0, 0, false, {}, false, 0
    return table.concat(did, ", ")
end
LK.va_start = function()
    local standin = nil
    if not LK.nearest_pad() then
        standin = LK.st_standin()
        if not standin then return false end
    end
    local pad, pl, look = LK.target("variants")
    if not pad then LK.st_drop_standin(standin) return false end
    local okB, b = pcall(function() local l = pl.RelativeLocation; return { X = l.X, Y = l.Y, Z = l.Z } end)
    local okS, sc = pcall(function() local x = pl.RelativeScale3D; return { X = x.X, Y = x.Y, Z = x.Z } end)
    local okR, r0 = pcall(function() local r = pl.RelativeRotation; return { Pitch = r.Pitch, Yaw = r.Yaw, Roll = r.Roll } end)
    if not (okB and okS) then log("variants: the effect's place or scale can't be read") LK.st_drop_standin(standin) return false end
    local tried = LK.va.tried
    LK.va = LK.VA_EMPTY()
    LK.va.tried = tried
    LK.va.pad, LK.va.pl, LK.va.look0, LK.va.base, LK.va.scale0, LK.va.standin = pad, pl, look, b, sc, standin
    LK.va.rot0 = okR and r0 or nil
    log(string.format("---- VARIANTS on pad %s (%s): effect at %.1f, %.1f, %.1f, scale %.2f", tostring(pad_id(pad)), look, b.X, b.Y, b.Z, sc.X))
    return true
end
LK.va_first = function(what)
    if LK.va.tried[what] then return end
    LK.va.tried[what] = true
    LK.untried(what)
end
LK.va_put = function(c)
    local v = LK.va
    if c.look then
        local sys = LK.obj("/Game/Particles/" .. c.look .. "." .. c.look)
        if not sys then log("  look not found: " .. c.look) return false end
        local ok, err = pcall(function() v.pl:SetAsset(sys, true); v.pl:Activate(true) end)
        if not ok then log("  SetAsset " .. c.look .. ": " .. one_line(err)) return false end
        for _, part in ipairs(c.off or {}) do
            LK.va_first("NiagaraComponent:SetEmitterEnable('" .. part .. "', false) on this pad's " .. c.look)
            local okE, errE = pcall(function() v.pl:SetEmitterEnable(FName(part), false) end)
            log("  part off: " .. part .. (okE and "" or (" FAILED: " .. one_line(errE))))
        end
        local h = LK.heights[c.look] or LK.sheet[c.look] or v.base.Z     -- this session's ; height, else the sheet next to the lab
        pcall(function() v.pl:K2_SetRelativeLocation({ X = v.base.X, Y = v.base.Y, Z = h }, false, {}, true) end)
        v.up = h - v.base.Z
        log(string.format("  %s on at %.0f cm (its ; or sheet height, else the pad's own)", c.look, h))
        if not c.mesh then return true end
    end
    local cls = StaticFindObject("/Script/Engine.StaticMeshComponent")
    local lib = StaticFindObject("/Script/Engine.Default__KismetMaterialLibrary")
    LK.va_first("first load of " .. c.mesh .. " (a game mesh not loaded by us before)")
    local mesh = LK.obj(c.mesh)
    local parent = nil
    if c.own then       -- Rift D (CRD-050): our own crack from the pak; the game's crack if it isn't there
        LK.va_first("first load of our own Rift crack " .. c.own .. " from PortalHubLooks_P (if the game crashes now, it was this load or its shaders)")
        parent = LK.load_own(c.own)
        if not parent then log("  our crack not found (PortalHubLooks_P installed?): the game's " .. c.mat .. " instead, uncoloured") end
    end
    if not parent then
        LK.va_first("first load of the game material " .. c.mat .. " (not drawn on our mesh before)")
        parent = LK.obj("/Game/Particles/Materials/" .. c.mat .. "." .. c.mat)
    end
    if not (valid(cls) and valid(lib) and mesh and parent) then
        log("  missing: " .. (mesh and "" or (c.mesh .. " ")) .. (parent and "" or (c.mat .. " ")) .. ((valid(cls) and valid(lib)) and "" or "the mesh class / material library"))
        return false
    end
    local ok, comp = pcall(function()
        return v.pad:AddComponentByClass(cls, false, { Rotation = { X = 0, Y = 0, Z = 0, W = 1 }, Translation = { X = 0, Y = 0, Z = 0 }, Scale3D = { X = 1, Y = 1, Z = 1 } }, false)
    end)
    if not (ok and valid(comp)) then log("  no mesh component (" .. one_line(comp) .. ")") return false end
    v.comp = comp
    if not pcall(function() comp:SetCollisionEnabled(0) end) then log("  its collision could not be switched off; removed") LK.va_clear() return false end
    log("  " .. c.mesh .. " on our component next")
    if not pcall(function() comp:SetStaticMesh(mesh) end) then log("  SetStaticMesh failed; removed") LK.va_clear() return false end
    log("  an instance of " .. LK.name(parent) .. " next")
    local okM, mid = pcall(function() return lib:CreateDynamicMaterialInstance(v.pad, parent, FName("None"), 0) end)
    if not (okM and valid(mid)) then log("  no instance (" .. one_line(mid) .. "); removed") LK.va_clear() return false end
    pcall(function() comp:SetMaterial(0, mid) end)
    v.mid = mid
    local rot = c.flat and LK.MESH_SHAPES[LK.square_c()] or { pitch = 0, yaw = 0, roll = 0 }
    pcall(function() comp:K2_SetRelativeLocation({ X = v.base.X, Y = v.base.Y, Z = v.base.Z + v.up }, false, {}, true) end)
    pcall(function() comp:K2_SetRelativeRotation({ Pitch = rot.pitch, Yaw = rot.yaw, Roll = rot.roll }, false, {}, true) end)
    pcall(function() comp:SetRelativeScale3D({ X = c.size[1], Y = c.size[2], Z = c.size[3] }) end)
    if not c.look then v.hidden = pcall(function() v.pl:SetVisibility(false, false) end) end   -- a bundle keeps the look's other parts
    for _, p in ipairs(c.params or {}) do   -- what the material holds before we touch it
        local okV, vt = pcall(function()
            local cv = mid:K2_GetVectorParameterValue(FName(p))
            v.own[p] = { R = cv.R, G = cv.G, B = cv.B, A = 1.0 }
            return string.format("%.3f, %.3f, %.3f", cv.R, cv.G, cv.B)
        end)
        LK.va_first("MaterialInstanceDynamic:K2_GetScalarParameterValue (read only)")
        local okF, fv = pcall(function() return mid:K2_GetScalarParameterValue(FName(p)) end)
        log(string.format("  %s reads: vector %s, scalar %s", p, okV and vt or "none", okF and tostring(fv) or "none"))
    end
    log(string.format("  %s on our mesh at the effect's place, %.2f x %.2f x %.2f, the pad's own look hidden: %s", LK.name(parent), c.size[1], c.size[2], c.size[3], tostring(v.hidden)))
    if c.black then      -- LuciDin: the Black Hole's default colour is completely black
        for _, p in ipairs(c.params) do pcall(function() mid:SetVectorParameterValue(FName(p), { R = 0.0, G = 0.0, B = 0.0, A = 1.0 }) end) end
        log("  " .. table.concat(c.params, " and ") .. " set to black (0, 0, 0): the Black Hole's default")
    end
    if c.white then      -- Rift D: white without a colour, as the hub draws it (LuciDin, 16 Nov)
        for _, p in ipairs(c.params) do pcall(function() mid:SetVectorParameterValue(FName(p), { R = 1.0, G = 1.0, B = 1.0, A = 1.0 }) end) end
        log("  " .. table.concat(c.params, " and ") .. " set to white (1, 1, 1): Rift's default")
    end
    return true
end
LK.va_next = function()
    local v = LK.va
    if not v.pad then
        if not LK.va_start() then return end
        v = LK.va
    elseif not (valid(v.pad) and valid(v.pl)) then
        log("variants: the pad is gone (respawned?); starting again on the nearest pad")
        LK.va = LK.VA_EMPTY()
        if not LK.va_start() then return end
        v = LK.va
    end
    local off = LK.va_clear()
    v.idx = v.idx % #LK.VARIANTS + 1
    local c = LK.VARIANTS[v.idx]
    log(string.format("---- VARIANT %d/%d (SCROLL LOCK): %s%s", v.idx, #LK.VARIANTS, c.label, off ~= "" and (" (before: " .. off .. ")") or ""))
    if not LK.va_put(c) then say("Variant " .. v.idx .. " failed (see the log)", 3) return end
    say(string.format("Variant %d/%d: %s", v.idx, #LK.VARIANTS, c.label))
end
LK.va_ready = function(tag)
    local v = LK.va
    if v.pad and v.idx > 0 and valid(v.pl) then return LK.VARIANTS[v.idx] end
    log("variants " .. tag .. ": SCROLL LOCK first (a candidate on the nearest pad)") say("SCROLL LOCK first", 2)
    return nil
end
LK.va_colour = function()
    local c = LK.va_ready("colour")
    if not c then return end
    local v = LK.va
    if c.key == "blackhole_look" then log("variants colour: Black Hole A takes no colour (Black Hole B does)") say("Black Hole A: no colour", 2) return end
    if c.nocolour then log("variants colour: " .. c.label .. ": shown in its own colours (no colour steps)") say("No colour steps here", 2) return end
    if c.black then      -- Black Hole B: black (its default), the 7 presets, then the material's own colours
        v.colour = (v.colour + 1) % (#LK.ST_PRESETS + 2)
        local p = LK.ST_PRESETS[v.colour]
        local name = v.colour == 0 and "black (0, 0, 0): the default" or (p and LK.va_colour_text(v.colour) or "the material's own colours")
        log("---- VARIANT COLOUR (.): " .. c.label .. ": " .. name)
        for _, n in ipairs(c.params) do
            local col = { R = 0.0, G = 0.0, B = 0.0, A = 1.0 }
            if p then col = { R = p[2] / 255, G = p[3] / 255, B = p[4] / 255, A = 1.0 } elseif v.colour > 0 then col = v.own[n] or { R = 1.0, G = 1.0, B = 1.0, A = 1.0 } end
            local ok, err = pcall(function() v.mid:SetVectorParameterValue(FName(n), col) end)
            log(string.format("  %s %.3f, %.3f, %.3f: %s", n, col.R, col.G, col.B, ok and "set" or one_line(err)))
        end
        say("Colour: " .. (v.colour == 0 and "black" or (p and p[1] or "its own")))
        return
    end
    v.colour = (v.colour + 1) % (#LK.ST_PRESETS + 1)
    local rgb = { 1.0, 1.0, 1.0 }
    if v.colour > 0 then local p = LK.ST_PRESETS[v.colour]; rgb = { p[2] / 255, p[3] / 255, p[4] / 255 } end
    log("---- VARIANT COLOUR (.): " .. c.label .. ": " .. LK.va_colour_text(v.colour))
    if c.colour == "both" then   -- Rift C: the plane's ColorMultiplier and the look's User.Color (sparks and smoke, if they read it)
        local okM, errM = pcall(function() v.mid:SetVectorParameterValue(FName("ColorMultiplier"), { R = rgb[1], G = rgb[2], B = rgb[3], A = 1.0 }) end)
        local col = v.colour == 0 and { R = 1.0, G = 1.0, B = 1.0, A = 1.0 } or { R = rgb[1] * 6, G = rgb[2] * 6, B = rgb[3] * 6, A = 1.0 }
        local okU, errU = pcall(function() v.pl:SetVariableLinearColor(FName("User.Color"), col) end)
        log("  plane ColorMultiplier: " .. (okM and "set" or one_line(errM)) .. "; look User.Color " .. string.format("%.2f, %.2f, %.2f", col.R, col.G, col.B)
            .. ": " .. (okU and "set" or one_line(errU)))
    elseif c.colour == "user" then
        local col = { R = rgb[1] * 6, G = rgb[2] * 6, B = rgb[3] * 6, A = 1.0 }
        if v.colour == 0 then col = { R = 1.0, G = 1.0, B = 1.0, A = 1.0 } end
        local ok, err = pcall(function() v.pl:SetVariableLinearColor(FName("User.Color"), col) end)
        log("  User.Color " .. string.format("%.2f, %.2f, %.2f", col.R, col.G, col.B) .. ": " .. (ok and "set (watch the rift)" or one_line(err)))
    elseif c.colour == "window" then
        if not valid(v.mid) then log("  , first: a material of ours in Tiny's window (its own M_WorldPortal has no colour)") say(", first (a material in the window)", 2) return end
        for _, p in ipairs({ "Color", "PortalCenterColor", "PortalCenterColor2", "PortalEdge" }) do
            local g = 1.0
            pcall(function()
                local cv = v.mid:K2_GetVectorParameterValue(FName(p))
                if type(cv) ~= "nil" and type(cv) ~= "string" and cv.R and p ~= "Color" then g = 0.2126 * cv.R + 0.7152 * cv.G + 0.0722 * cv.B end
            end)
            pcall(function() v.mid:SetVectorParameterValue(FName(p), { R = g * rgb[1], G = g * rgb[2], B = g * rgb[3], A = 1.0 }) end)
        end
        log("  set on the window's " .. LK.VA_WINDOW_MATS[v.wmat] .. " instance (a parameter it lacks is ignored)")
    else
        if not valid(v.mid) then log("  no instance") return end
        for _, p in ipairs(c.params or {}) do
            local ok, err = pcall(function() v.mid:SetVectorParameterValue(FName(p), { R = rgb[1], G = rgb[2], B = rgb[3], A = 1.0 }) end)
            log("  " .. p .. ": " .. (ok and "set" or one_line(err)))
        end
    end
    say("Colour: " .. (v.colour == 0 and "grey" or LK.ST_PRESETS[v.colour][1]))
end
LK.va_window = function()
    local c = LK.va_ready("window material")
    if not c then return end
    local v = LK.va
    if c.tune then       -- Tiny C: the next of its own settings for LEFT / RIGHT
        v.tune_i = v.tune_i % #c.tune + 1
        local p = c.tune[v.tune_i]
        local ok, x = pcall(function() return v.mid:K2_GetScalarParameterValue(FName(p)) end)
        v.tune_v = (ok and tonumber(x)) or 0
        log(string.format("---- VARIANT SETTING (,): %s: LEFT / RIGHT now change %s (reads %s)", c.label, p, ok and tostring(x) or "nothing"))
        say(p .. " = " .. string.format("%.3f", v.tune_v) .. " (LEFT / RIGHT)")
        return
    end
    if c.colour ~= "window" then log("variants ,: only Tiny A (window material) and Tiny C (its settings) use ,") say(", : Tiny A / Tiny C only", 2) return end
    v.wmat = v.wmat % #LK.VA_WINDOW_MATS + 1
    local name = LK.VA_WINDOW_MATS[v.wmat]
    log("---- VARIANT WINDOW (,): " .. name .. " into Tiny's User.PortalTexture on " .. tostring(pad_id(v.pad)))
    local parent = LK.obj("/Game/Particles/Materials/" .. name .. "." .. name)
    local lib = StaticFindObject("/Script/Engine.Default__KismetMaterialLibrary")
    if not (parent and valid(lib)) then log("  " .. name .. " or the material library not found") return end
    local ok, mid = pcall(function() return lib:CreateDynamicMaterialInstance(v.pad, parent, FName("None"), 0) end)
    if not (ok and valid(mid)) then log("  no instance (" .. one_line(mid) .. ")") return end
    LK.va_first("NiagaraComponent:SetVariableMaterial('User.PortalTexture') on Tiny (tried on window looks only)")
    local okS, err = pcall(function() v.pl:SetVariableMaterial(FName("User.PortalTexture"), mid) end)
    v.mid, v.colour = mid, 0
    log("  " .. (okS and "set: watch which part of Tiny changes (. colours it)" or one_line(err)))
    say("Tiny window: " .. name)
end
LK.va_scale = function(f)
    local c = LK.va_ready("size")
    if not c then return end
    local v = LK.va
    v.f = v.f * f
    local ok, err
    if not c.mesh then
        LK.va_first("SceneComponent:SetRelativeScale3D on this pad's " .. c.look .. " (scaled Friendly only so far)")
        local s = v.scale0
        ok, err = pcall(function() v.pl:SetRelativeScale3D({ X = s.X * v.f, Y = s.Y * v.f, Z = s.Z * v.f }) end)
    else
        ok, err = LK.va_mesh_scale(c)
    end
    log(string.format("---- VARIANT SIZE (M/N): %s x%.2f%s", c.label, v.f, ok and "" or (" FAILED: " .. one_line(err))))
    say(string.format("Size x%.2f", v.f))
end
LK.va_height = function(dz)
    local c = LK.va_ready("height")
    if not c then return end
    local v = LK.va
    v.up = v.up + dz
    local at = { X = v.base.X, Y = v.base.Y, Z = v.base.Z + v.up }
    local ok = true
    for _, target in ipairs({ c.look and v.pl or false, c.mesh and v.comp or false }) do      -- a bundle moves both
        if target then ok = valid(target) and pcall(function() target:K2_SetRelativeLocation(at, false, {}, true) end) and ok end
    end
    log(string.format("---- VARIANT HEIGHT (O/P): %s at %.0f cm above the pad%s", c.label, at.Z, ok and "" or " FAILED"))
    say(string.format("Height %.0f cm", at.Z))
end
-- face me (I): every LK.VA_FACE_MS on the game thread (later), the candidate turned sideways towards the player. The angle is the player's
-- direction in the pad's frame (0 = straight out of the pad, where the stills camera stands); a flat mesh keeps its square C stance with
-- that angle added to its yaw, a look its own turn plus the angle. Calls tried before: K2_GetActorLocation / Rotation, K2_SetRelativeRotation.
LK.va_face_angle = function()
    local v = LK.va
    local pc = player_controller()
    local pawn = pc and pc.Pawn
    if not (valid(pawn) and valid(v.pad)) then return nil end
    local okP, p = pcall(function() return pawn:K2_GetActorLocation() end)
    local okL, l = pcall(function() return v.pad:K2_GetActorLocation() end)
    local okR, r = pcall(function() return v.pad:K2_GetActorRotation() end)
    if not (okP and okL and okR and p and l and r) then return nil end
    local world = math.deg(math.atan(p.Y - l.Y, p.X - l.X))
    return ((world - r.Yaw + 180) % 360) - 180
end
LK.va_face_step = function(c, a)
    local v = LK.va
    if c.mesh and c.flat and valid(v.comp) then
        local sc = LK.MESH_SHAPES[LK.square_c()]
        return pcall(function() v.comp:K2_SetRelativeRotation({ Pitch = sc.pitch, Yaw = sc.yaw + a, Roll = sc.roll }, false, {}, true) end)
    elseif not c.mesh and v.rot0 then
        v.turned = true
        return pcall(function() v.pl:K2_SetRelativeRotation({ Pitch = v.rot0.Pitch, Yaw = v.rot0.Yaw + a, Roll = v.rot0.Roll }, false, {}, true) end)
    end
    return false
end
LK.va_face_tick = function(gen)
    local v = LK.va
    if gen ~= LK.va_face_gen or not v.face then return end
    local c = v.idx > 0 and LK.VARIANTS[v.idx]
    if not (c and valid(v.pl)) then v.face = false return end
    local a = LK.va_face_angle()
    if a then LK.va_face_step(c, a) end
    later(LK.VA_FACE_MS, function() LK.va_face_tick(gen) end)
end
LK.va_face_toggle = function()
    local c = LK.va_ready("face me")
    if not c then return end
    local v = LK.va
    if c.mesh and not c.flat then log("variants I: " .. c.label .. " is a sphere: it looks the same from every side, no turning") say("A sphere: no turning needed", 2) return end
    LK.va_face_gen = (LK.va_face_gen or 0) + 1
    v.face = not v.face
    if v.face then
        local a = LK.va_face_angle()
        log(string.format("---- VARIANT FACE ME (I): %s turns to face you every %d ms, sideways only (you are at %s degrees from its front)",
            c.label, LK.VA_FACE_MS, a and string.format("%.0f", a) or "?"))
        LK.va_face_tick(LK.va_face_gen)
        say("Turning to face you (I stops)")
    else
        if c.mesh then pcall(function() local sc = LK.MESH_SHAPES[LK.square_c()]; v.comp:K2_SetRelativeRotation({ Pitch = sc.pitch, Yaw = sc.yaw, Roll = sc.roll }, false, {}, true) end)
        elseif v.rot0 then pcall(function() v.pl:K2_SetRelativeRotation(v.rot0, false, {}, true) end) end
        log("---- VARIANT FACE ME (I): stopped; " .. c.label .. " back to its spawn facing")
        say("Back to its spawn facing")
    end
end
-- LEFT / RIGHT on Tiny C: the chosen setting / 1.5 or x 1.5 (SetScalarParameterValue, tried since CRD-042's ring size)
LK.va_tune = function(d)
    local c = LK.va_ready("setting")
    if not c then return end
    local v = LK.va
    if not (c.tune and v.tune_i > 0 and valid(v.mid)) then log("variants LEFT / RIGHT: , on Tiny C or Rift D first (picks one of its settings)") say(", on Tiny C or Rift D first", 2) return end
    local p = c.tune[v.tune_i]
    local x = v.tune_v or 0
    if d > 0 then x = (x <= 0) and 0.1 or x * 1.5 else x = (x < 0.01) and 0 or x / 1.5 end
    if c.unit[p] then x = math.min(1.0, math.max(0.0, x)) end
    v.tune_v = x
    local ok, err = pcall(function() v.mid:SetScalarParameterValue(FName(p), x) end)
    log(string.format("---- VARIANT SETTING (%s): %s = %.4f%s", d > 0 and "RIGHT" or "LEFT", p, x, ok and "" or (" FAILED: " .. one_line(err))))
    say(string.format("%s = %.3f", p, x))
end
-- / : our mesh's own size (StaticMesh:GetBounds, read only; untried, so on its own press with the warning first)
LK.va_measure = function()
    local c = LK.va_ready("measure")
    if not c then return end
    local v = LK.va
    if not c.mesh then log("variants /: only our own mesh can be measured (" .. c.label .. " is a game look)") say("/: our mesh only", 2) return end
    local mesh = LK.obj(c.mesh)
    if not mesh then log("variants /: " .. c.mesh .. " not found") return end
    LK.va_first("StaticMesh:GetBounds on " .. c.mesh .. " (read only)")
    local ok, b = pcall(function() local r = mesh:GetBounds(); return { X = r.BoxExtent.X, Y = r.BoxExtent.Y, Z = r.BoxExtent.Z, R = r.SphereRadius } end)
    if not ok then log("---- VARIANT MEASURE (/): " .. c.label .. ": GetBounds failed: " .. one_line(b)) return end
    log(string.format("---- VARIANT MEASURE (/): %s: %s at scale 1 is %.1f x %.1f x %.1f cm (half extents %.1f, %.1f, %.1f; sphere radius %.1f); at the size now (x%.2f of %.2f): %.1f cm across",
        c.label, c.mesh:match("%.([%w_]+)$"), b.X * 2, b.Y * 2, b.Z * 2, b.X, b.Y, b.Z, b.R, v.f, c.size[1], b.X * 2 * c.size[1] * v.f))
    say(string.format("%.0f x %.0f x %.0f cm at scale 1", b.X * 2, b.Y * 2, b.Z * 2))
end
-- our mesh's scale: its size x the M / N factor, X mirrored when turned inside out (U)
LK.va_mesh_scale = function(c)
    local v = LK.va
    local mx = v.flip and -1 or 1
    return pcall(function() v.comp:SetRelativeScale3D({ X = c.size[1] * v.f * mx, Y = c.size[2] * v.f, Z = c.size[3] * v.f }) end)
end
LK.va_flip = function()
    local c = LK.va_ready("inside out")
    if not c then return end
    local v = LK.va
    if not valid(v.comp) then log("variants U: only our own mesh can be turned inside out (candidates 2, 4, 6, 7, 8)") say("U: our mesh only", 2) return end
    v.flip = not v.flip
    local ok, err = LK.va_mesh_scale(c)
    log("---- VARIANT INSIDE OUT (U): " .. c.label .. ": " .. (v.flip and "mirrored (X scale negative: the faces turned the other way)" or "back as it was")
        .. (ok and "" or (" FAILED: " .. one_line(err))))
    say(v.flip and "Mesh mirrored (inside out)" or "Mesh as it was")
end
LK.va_end = function(tag)
    local v = LK.va
    if not v.pad then log("variants (" .. tag .. "): nothing to end") return end
    local did = LK.va_clear()
    if valid(v.standin) then did = did .. (did ~= "" and ", " or "") .. "stand-in pad removed: " .. tostring(pcall(function() v.standin:K2_DestroyActor() end)) end
    local tried = v.tried
    LK.va = LK.VA_EMPTY()
    LK.va.tried = tried
    log("---- VARIANTS END (" .. tag .. "): " .. (did ~= "" and did or "nothing changed yet"))
    say("Variants ended")
end
LK.in_variants = function(name, fn)
    local base = LK[name]
    LK[name] = function(...)
        if LK.mode_name() == "variants" then return fn(...) end
        return base(...)
    end
end
LK.in_variants("make_mid", LK.va_next)
LK.in_variants("next_colour", LK.va_colour)
LK.in_variants("next_picture", LK.va_window)
LK.in_variants("rescale", LK.va_scale)
LK.in_variants("nudge", LK.va_height)
LK.in_variants("hide_own", function() LK.va_end("PAUSE") end)
LK.in_variants("apply", LK.va_flip)
LK.in_variants("next_axis", LK.va_face_toggle)
LK.in_variants("side", function(d) LK.va_tune(d) end)
LK.in_variants("survey", LK.va_measure)

-- Effects on Designer portals (CRD-055; LuciDin, 1 Dec: "explore turning on and off any extra portal effects for Designer Portals, like
-- garden ivy, fog, etc."). [ -> effects mode. A hub portal with a design has its own look hidden behind the ring (the hub's
-- SetVisibility(false, false) on ParticleLoop; Rift keeps its look with only its rift part off). Here one effect at a time goes on the
-- nearest pad: a game look attached to that pad's effect component, every part of the look but the effect's own switched off. The calls
-- are CRD-039's overlay calls, proven in game on 14 Nov (NiagaraFunctionLibrary:SpawnSystemAttached, NiagaraComponent:SetEmitterEnable,
-- K2_DestroyComponent; the fit keys' K2_SetRelativeLocation / SetRelativeScale3D); new here is only where they run: on a Designer pad,
-- whose effect component is hidden (the question: does an effect attached to it still show?). Visual only, on this machine, nothing saved.
--   L        next effect (after the last: off, then from the first again);  Shift + L  the one before
--   U / Shift + U   the effect's facing / alignment (below; LuciDin after run 1: try them "in place")
--   O / P, LEFT / RIGHT, M / N, I   fit the effect, as in overlay mode (back to 0 cm, x1.0 on every L)
-- Each step logs one EFFECT line: the pad, the look its effect component holds, whether that component is hidden (bVisible, read only),
-- the effect, and the parts switched off.
LK.LOOK_PARTS = {       -- every part of each look used here, as hubdata.DESIGN_PARTS has them (a test keeps both the same)
    Niagara_Portal = { "lightning1", "lightning2", "portalmap", "smoke", "smoke2" },
    Niagara_Portal_Fog = { "lightning1", "lightning2", "portalmap", "smoke", "smoke2" },
    Niagara_Portal_Dark = { "lightning1", "lightning2", "portalmap", "smoke" },
    Niagara_Portal_Garden = { "portal", "sparks", "Vine1", "Vine2", "Vine3", "Vine4", "Vine5", "Vine6", "Vine7", "Vine8" },
    Niagara_Portal_Botanical_Green = { "Ivy", "portal" },
    Niagara_Portal_Botanical_Red = { "Ivy", "portal" },
    Niagara_Portal_Torii = { "HangingParticulates", "portal" },
    Niagara_Portal_NightRDoor_2 = { "leaves001", "portal", "sparks" },
    Niagara_Portal_Door = { "portal", "smoke", "sparks" },
    Niagara_Portal_Friendly = { "portal", "sparks" },
    Niagara_Portal_Salem = { "portal", "sparks" },
    Niagara_Portal_Shadowgate2 = { "portal", "sparks" },
    Niagara_Portal_Tiny = { "lightning2", "smoke", "smoke2" },
    Niagara_Portal_Rift = { "distortion", "rift", "smoke", "sparks" },
    Niagara_Portal_SnowFlurry = { "Blackhole", "smoke", "snowflakes", "SnowParticle01", "SnowParticle02", "Swirl" },
    Niagara_Portal_SunDisk = { "Blackhole", "smoke", "snowflakes", "SnowParticle01", "SnowParticle02", "Swirl" },
}
LK.EFFECTS = {          -- every part of a game look that is not its ring (portal, portalmap, rift, Blackhole), grouped as a player would pick them
    { name = "Garden vines", look = "Niagara_Portal_Garden", keep = LK.VINES },
    { name = "Garden sparks", look = "Niagara_Portal_Garden", keep = { "sparks" } },
    { name = "Botanical ivy (green)", look = "Niagara_Portal_Botanical_Green", keep = { "Ivy" } },
    { name = "Botanical ivy (red)", look = "Niagara_Portal_Botanical_Red", keep = { "Ivy" } },
    { name = "Torii petals", look = "Niagara_Portal_Torii", keep = { "HangingParticulates" } },
    { name = "Night Realm leaves", look = "Niagara_Portal_NightRDoor_2", keep = { "leaves001" } },
    { name = "Night Realm sparks", look = "Niagara_Portal_NightRDoor_2", keep = { "sparks" } },
    { name = "Door smoke", look = "Niagara_Portal_Door", keep = { "smoke" } },
    { name = "Door sparks", look = "Niagara_Portal_Door", keep = { "sparks" } },
    { name = "Friendly sparks", look = "Niagara_Portal_Friendly", keep = { "sparks" } },
    { name = "Salem sparks", look = "Niagara_Portal_Salem", keep = { "sparks" } },
    { name = "Shadowgate sparks", look = "Niagara_Portal_Shadowgate2", keep = { "sparks" } },
    { name = "Lightning", look = "Niagara_Portal", keep = { "lightning1", "lightning2" } },
    { name = "Mist", look = "Niagara_Portal", keep = { "smoke", "smoke2" } },
    { name = "Fog look's lightning", look = "Niagara_Portal_Fog", keep = { "lightning1", "lightning2" } },
    { name = "Fog look's mist", look = "Niagara_Portal_Fog", keep = { "smoke", "smoke2" } },
    { name = "Dark lightning", look = "Niagara_Portal_Dark", keep = { "lightning1", "lightning2" } },
    { name = "Dark smoke", look = "Niagara_Portal_Dark", keep = { "smoke" } },
    { name = "Tiny lightning", look = "Niagara_Portal_Tiny", keep = { "lightning2" } },
    { name = "Tiny smoke", look = "Niagara_Portal_Tiny", keep = { "smoke", "smoke2" } },
    { name = "Rift distortion", look = "Niagara_Portal_Rift", keep = { "distortion" } },
    { name = "Rift smoke", look = "Niagara_Portal_Rift", keep = { "smoke" } },
    { name = "Rift sparks", look = "Niagara_Portal_Rift", keep = { "sparks" } },
    { name = "Snow swirl", look = "Niagara_Portal_SnowFlurry", keep = { "Swirl" } },
    { name = "Snowflakes", look = "Niagara_Portal_SnowFlurry", keep = { "snowflakes" } },
    { name = "Snow particles", look = "Niagara_Portal_SnowFlurry", keep = { "SnowParticle01", "SnowParticle02" } },
    { name = "Snow smoke", look = "Niagara_Portal_SnowFlurry", keep = { "smoke" } },
    { name = "Sun Disk swirl", look = "Niagara_Portal_SunDisk", keep = { "Swirl" } },
    { name = "Sun Disk flakes", look = "Niagara_Portal_SunDisk", keep = { "snowflakes" } },
    { name = "Sun Disk particles", look = "Niagara_Portal_SunDisk", keep = { "SnowParticle01", "SnowParticle02" } },
    { name = "Sun Disk smoke", look = "Niagara_Portal_SunDisk", keep = { "smoke" } },
}
LK.effect = 0           -- 0 = off; 1 .. #LK.EFFECTS = the one on
LK.effect_off = function(e)
    local keep, off = {}, {}
    for _, k in ipairs(e.keep) do keep[k] = true end
    for _, part in ipairs(LK.LOOK_PARTS[e.look] or {}) do if not keep[part] then off[#off + 1] = part end end
    return off
end
LK.show_effect = function(dir)
    if valid(LK.fx) then
        local ok = pcall(function() LK.fx:K2_DestroyComponent(LK.fx) end)
        log("---- EFFECT (L): previous one removed: " .. tostring(ok))
    end
    LK.fx = nil
    LK.fit_reset()
    local n = #LK.EFFECTS
    LK.effect = (LK.effect + dir) % (n + 1)
    if LK.effect == 0 then log("---- EFFECT (L): off") say("Effect off") return end
    local e = LK.EFFECTS[LK.effect]
    LK.fx_label = e.name
    local pad, pl, look = LK.target("effect")
    if not pad then return end
    local okV, vis = pcall(function() return pl.bVisible end)
    local off = LK.effect_off(e)
    log(string.format("---- EFFECT (L) %d/%d: %s (%s: %s) on %s; its effect component holds %s, %s", LK.effect, n, e.name, e.look,
        table.concat(e.keep, ", "), tostring(pad_id(pad)), look, (okV and vis == false) and "hidden (a Designer portal)"
        or ((okV and vis == true) and "visible (not a Designer ring, or Rift)" or "visibility unreadable")))
    local sys = LK.obj("/Game/Particles/" .. e.look .. "." .. e.look)
    local lib = StaticFindObject("/Script/Niagara.Default__NiagaraFunctionLibrary")
    if not (sys and valid(lib)) then log("  effect look or NiagaraFunctionLibrary not found") return end
    LK.untried("NiagaraFunctionLibrary:SpawnSystemAttached (proven in CRD-039; first time on a Designer pad's hidden effect)")
    local ok, comp = pcall(function()
        return lib:SpawnSystemAttached(sys, pl, FName("None"), { X = 0, Y = 0, Z = 0 }, { Pitch = 0, Yaw = 0, Roll = 0 }, 0, false, true, 0, false)
    end)
    if not (ok and valid(comp)) then log("  no effect (" .. one_line(comp) .. ")") return end
    LK.fx = comp
    local failed = {}
    for _, part in ipairs(off) do
        if not pcall(function() comp:SetEmitterEnable(FName(part), false) end) then failed[#failed + 1] = part end
    end
    log("  attached; parts off: " .. table.concat(off, ", ") .. (#failed > 0 and (" (could not switch off: " .. table.concat(failed, ", ") .. ")") or "")
        .. ". Watch the pad: does the effect show, where, and how does it sit with the ring?")
    say(string.format("Effect %d/%d: %s", LK.effect, n, e.name))
end
-- L and Shift + L both fire on Shift + L (UE4SS), so a press waits one short window and Shift wins (as O / P do, CRD-041)
LK.effect_press = function(dir)
    if LK.effect_pending then
        if dir < 0 then LK.effect_pending = dir end
        return
    end
    LK.effect_pending = dir
    later(LK.STEP_WINDOW_MS, function()
        local d = LK.effect_pending
        LK.effect_pending = nil
        if d then LK.show_effect(d) end
    end)
end
do
    local base = LK.next_overlay
    LK.next_overlay = function(...)
        if LK.mode_name() == "effects" then return LK.effect_press(1) end
        return base(...)
    end
end
LK.shift_l = function()
    if LK.mode_name() ~= "effects" then log("Shift + L: effects mode only (the effect before; [ switches mode)") return end
    LK.effect_press(-1)
end

-- Effect facing (CRD-055; LuciDin, 3 Dec, after run 1: effects that turn to face the camera, such as the Botanical ivy, should be tried
-- "in place", facing out of the portal like the ring). In effects mode, with an effect on (L):
--   U          the effect's own parts (its kept renderers in the look asset) to their next FacingMode; the next U restarts the effect
--              (NiagaraComponent:ReinitializeSystem) so the renderers are rebuilt, then switches its other parts off again (a restart
--              may bring them back). CRD-042's calls, proven on Friendly's mesh ring (FindAllOf on Niagara renderer properties,
--              writing FacingMode, ReinitializeSystem); on a sprite they did not stop Default's window turning, hence Shift + U.
--   Shift + U  the sprite parts' next Alignment (Unaligned, VelocityAligned, CustomAlignment, Automatic); untried write, on its own key,
--              named in the log just before it runs; then U restarts as above. Mesh parts have no alignment (skipped, said).
-- Both are run-time edits of the look's asset: every pad and effect with that look changes until the game restarts (the game's own
-- portals with that look too). Nothing is saved.
LK.eff_face = { written = nil, start = {} }      -- written = the effect component waiting for its restart; start[look:part:kind] = first value
LK.effect_renderers = function(e)
    local keep, out = {}, {}
    for _, k in ipairs(e.keep) do keep[k:lower()] = true end
    for _, r in ipairs(LK.renderers(e.look)) do if keep[r.part:lower()] then out[#out + 1] = r end end
    return out
end
LK.effect_restart = function(e)
    LK.eff_face.written = nil
    LK.untried("NiagaraComponent:ReinitializeSystem on the effect (proven in CRD-042)")
    local okR, errR = pcall(function() LK.fx:ReinitializeSystem() end)
    local off, failed = LK.effect_off(e), {}
    for _, part in ipairs(off) do
        if not pcall(function() LK.fx:SetEmitterEnable(FName(part), false) end) then failed[#failed + 1] = part end
    end
    log("---- EFFECT FACING (U): " .. e.name .. " restarted: " .. (okR and "ok" or one_line(errR)) .. "; parts off again: " .. table.concat(off, ", ")
        .. (#failed > 0 and (" (could not: " .. table.concat(failed, ", ") .. ")") or "") .. ". Walk around the portal: does it still turn to you? U = next facing, Shift + U = next alignment")
    say("Effect restarted: walk around it")
end
LK.effect_facing = function(kind)
    local e = LK.EFFECTS[LK.effect]
    if LK.effect == 0 or not e or not valid(LK.fx) then log("effect facing: no effect on (press L first)") say("Press L first", 2) return end
    if kind == "facing" and LK.eff_face.written and LK.addr(LK.eff_face.written) == LK.addr(LK.fx) then LK.effect_restart(e) return end
    LK.untried("FindAllOf on Niagara renderer properties (proven in CRD-042)")
    local list = LK.effect_renderers(e)
    if #list == 0 then log("effect facing: no renderer found for " .. e.name .. " (" .. e.look .. ")") say("No renderer found", 2) return end
    local field = kind == "facing" and "FacingMode" or "Alignment"
    log("---- EFFECT " .. (kind == "facing" and "FACING (U)" or "ALIGNMENT (Shift + U)") .. ": " .. e.name .. " (" .. e.look .. "), " .. #list
        .. " renderer(s). A run-time edit of the look's asset: EVERY pad and effect with this look changes until the game restarts")
    if kind == "facing" then LK.untried("writing FacingMode (enum byte) on a renderer properties object (proven in CRD-042)")
    else LK.untried("writing Alignment (enum byte) on a sprite renderer properties object: FIRST TIME") end
    local wrote = 0
    for _, r in ipairs(list) do
        local names = kind == "facing" and (r.mesh and LK.MESH_FACING or LK.SPRITE_FACING) or LK.SPRITE_ALIGN
        local count = kind == "facing" and (r.mesh and 4 or 5) or 4
        if kind == "align" and r.mesh then
            log("  " .. r.part .. ": mesh, no alignment (skipped)")
        else
            local okC, cur = pcall(function() return r.r[field] end)
            if not okC or type(cur) ~= "number" then
                log("  " .. r.part .. ": " .. field .. " can't be read (skipped)")
            else
                local key = e.look .. ":" .. r.part .. ":" .. kind
                if LK.eff_face.start[key] == nil then LK.eff_face.start[key] = cur end
                local nxt = (cur + 1) % count
                local okW, err = pcall(function() r.r[field] = nxt end)
                local okB, back = pcall(function() return r.r[field] end)
                log(string.format("  %s (%s): %s -> %s (the look's own: %s); %s", r.part, r.mesh and "mesh" or "sprite", tostring(names[cur] or cur),
                    tostring(names[nxt] or nxt), tostring(names[LK.eff_face.start[key]] or LK.eff_face.start[key]),
                    okW and ("reads back " .. tostring(okB and (names[back] or back) or "unreadable")) or ("write failed: " .. one_line(err))))
                if okW then wrote = wrote + 1 end
            end
        end
    end
    if wrote == 0 then say("Nothing written (see the log)", 2) return end
    LK.eff_face.written = LK.fx
    log("  press U to restart the effect so the change shows")
    say(field .. " written on " .. e.name .. " (U = restart)")
end
-- U and Shift + U both fire on Shift + U (UE4SS): one short window, Shift wins (as L / Shift + L)
LK.face_press = function(kind)
    if LK.face_pending then
        if kind == "align" then LK.face_pending = kind end
        return
    end
    LK.face_pending = kind
    later(LK.STEP_WINDOW_MS, function()
        local k = LK.face_pending
        LK.face_pending = nil
        if k then LK.effect_facing(k) end
    end)
end
do
    local base_u, base_su = LK.apply, LK.shift_u
    LK.apply = function(...)
        if LK.mode_name() == "effects" then return LK.face_press("facing") end
        return base_u(...)
    end
    LK.shift_u = function(...)
        if LK.mode_name() == "effects" then return LK.face_press("align") end
        return base_su(...)
    end
end
-- a new effect (L) forgets a pending restart: the written look stays changed, said in the log line of the next U
do
    local base_show = LK.show_effect
    LK.show_effect = function(...)
        LK.eff_face.written = nil
        return base_show(...)
    end
end

if not pcall(function() RegisterKeyBind(Key.O, function() ExecuteInGameThread(function() LK.step_press(10) end) end) end) then log("O could not be bound") end
if not pcall(function() RegisterKeyBind(Key.P, function() ExecuteInGameThread(function() LK.step_press(-10) end) end) end) then log("P could not be bound") end
if not pcall(function() RegisterKeyBind(Key.O, { ModifierKey.SHIFT }, function() ExecuteInGameThread(function() LK.step_press(1) end) end) end) then log("Shift + O could not be bound") end
if not pcall(function() RegisterKeyBind(Key.P, { ModifierKey.SHIFT }, function() ExecuteInGameThread(function() LK.step_press(-1) end) end) end) then log("Shift + P could not be bound") end
-- M / N scale x1.1 / /1.1; Shift + M / N fine steps x1.01 / /1.01 (LuciDin, 15 Nov, CRD-043). A Shift press fires the plain bind too,
-- so presses are gathered 40 ms on the game thread and the finest step wins (as O / P).
LK.scale_press = function(f)
    if LK.scale_pending then
        if math.abs(math.log(f)) < math.abs(math.log(LK.scale_pending)) then LK.scale_pending = f end
        return
    end
    LK.scale_pending = f
    later(LK.STEP_WINDOW_MS, function()
        local g = LK.scale_pending
        LK.scale_pending = nil
        LK.rescale(g)
    end)
end
if not pcall(function() RegisterKeyBind(Key.M, function() ExecuteInGameThread(function() LK.scale_press(1.1) end) end) end) then log("M could not be bound") end
if not pcall(function() RegisterKeyBind(Key.N, function() ExecuteInGameThread(function() LK.scale_press(1 / 1.1) end) end) end) then log("N could not be bound") end
if not pcall(function() RegisterKeyBind(Key.M, { ModifierKey.SHIFT }, function() ExecuteInGameThread(function() LK.scale_press(1.01) end) end) end) then log("Shift + M could not be bound") end
if not pcall(function() RegisterKeyBind(Key.N, { ModifierKey.SHIFT }, function() ExecuteInGameThread(function() LK.scale_press(1 / 1.01) end) end) end) then log("Shift + N could not be bound") end
if not pcall(function() RegisterKeyBind(Key.LEFT_ARROW, function() ExecuteInGameThread(function() LK.side(-10) end) end) end) then log("LEFT could not be bound") end
if not pcall(function() RegisterKeyBind(Key.RIGHT_ARROW, function() ExecuteInGameThread(function() LK.side(10) end) end) end) then log("RIGHT could not be bound") end
if not pcall(function() RegisterKeyBind(Key.I, function() ExecuteInGameThread(LK.next_axis) end) end) then log("I could not be bound") end
if not pcall(function() RegisterKeyBind(Key.OEM_TWO, function() ExecuteInGameThread(LK.survey) end) end) then log("/ could not be bound") end
if not pcall(function() RegisterKeyBind(Key.SCROLL_LOCK, function() ExecuteInGameThread(LK.make_mid) end) end) then log("SCROLL LOCK could not be bound") end
if not pcall(function() RegisterKeyBind(Key.SCROLL_LOCK, { ModifierKey.SHIFT }, function() ExecuteInGameThread(LK.shift_scroll) end) end) then log("Shift + SCROLL LOCK could not be bound") end
if not pcall(function() RegisterKeyBind(Key.PAUSE, function() ExecuteInGameThread(LK.hide_own) end) end) then log("PAUSE could not be bound") end
if not pcall(function() RegisterKeyBind(Key.OEM_PERIOD, function() ExecuteInGameThread(LK.next_colour) end) end) then log(". could not be bound") end
if not pcall(function() RegisterKeyBind(Key.OEM_COMMA, function() ExecuteInGameThread(LK.next_picture) end) end) then log(", could not be bound") end
if not pcall(function() RegisterKeyBind(Key.L, function() ExecuteInGameThread(LK.next_overlay) end) end) then log("L could not be bound") end
if not pcall(function() RegisterKeyBind(Key.L, { ModifierKey.SHIFT }, function() ExecuteInGameThread(LK.shift_l) end) end) then log("Shift + L could not be bound") end
if not pcall(function() RegisterKeyBind(Key.U, function() ExecuteInGameThread(LK.apply) end) end) then log("U could not be bound") end
if not pcall(function() RegisterKeyBind(Key.U, { ModifierKey.SHIFT }, function() ExecuteInGameThread(LK.shift_u) end) end) then log("Shift + U could not be bound") end
if not pcall(function() RegisterKeyBind(Key.OEM_ONE, function() ExecuteInGameThread(LK.next_look) end) end) then log("; could not be bound") end
log("look keys (CRD-039, visual only): / = look survey, SCROLL LOCK = material instance, U = put it on the effect, . = colour, , = picture, L = overlay, O / P = overlay up / down, LEFT / RIGHT = sideways, M / N = overlay scale, I = scale axis")
log("look heights (CRD-041, visual only): ; = next look on the nearest pad (all 32), then O / P = that look's height up / down 10 cm, Shift + O / P 1 cm (kept per look)")
if not pcall(function() RegisterKeyBind(Key.OEM_FOUR, function() ExecuteInGameThread(LK.next_mode) end) end) then log("[ could not be bound") end
log("look modes (CRD-042, visual only): [ = overlay / own / tint. own: M / N scale and LEFT / RIGHT turn the pad's own look (I = axis), O / P height, SCROLL LOCK reset, / renderers, U ring facing (whole look). tint: SCROLL LOCK grey ring in a window look, . tint, , picture, M / N ring size. mesh: SCROLL LOCK builds a ring on SM_Portal (4 steps), then as tint plus M/N/LEFT/RIGHT/O/P, L shape, U back face, Shift + U removes, Shift + SCROLL LOCK next Geo ring (24: 6 shapes x Con / Col / Ren / Pri), PAUSE hides / shows the pad's own look; in every mode Shift + M / N scale in fine steps (x1.01) (CRD-043)")
log("stills (CRD-046, [ to stills mode): SCROLL LOCK = camera at the nearest pad (none within 15 m: a stand-in pad 4.5 m ahead first), then its view, then one test shot, then every design (32 game looks + 24 Geo rings + 10 game ring materials) shot in turn (SCROLL LOCK stops); M / N camera distance, O / P height, LEFT / RIGHT other side, PAUSE ends; shots listed in stills.txt next to the lab; [ once more = rings mode (CRD-047): the same keys, only the 34 rings, grey, camera from 439 cm / -20 cm")

if not pcall(function() RegisterKeyBind(Key.PAGE_UP, function() ExecuteInGameThread(flag_registry_survey) end) end) then log("PAGE UP could not be bound") end
if not pcall(function() RegisterKeyBind(Key.PAGE_DOWN, function() ExecuteInGameThread(flag_native_probe) end) end) then log("PAGE DOWN could not be bound") end
log("assessment keys: PAGE UP = flags and row registry (read-only), PAGE DOWN = flag calls not used before (read-only, its own key)")

if not pcall(function() RegisterKeyBind(Key.F5, function() ExecuteInGameThread(toggle_noclip) end) end) then log("F5 could not be bound") end
if not pcall(function() RegisterKeyBind(Key.F2, function() ExecuteInGameThread(save_position) end) end) then log("F2 could not be bound") end
if not pcall(function() RegisterKeyBind(Key.F3, function() ExecuteInGameThread(kill_player) end) end) then log("F3 could not be bound") end
if not pcall(function() RegisterKeyBind(Key.INS, function() ExecuteInGameThread(hub_exit_preview) end) end) then log("INSERT could not be bound") end
if not pcall(function() RegisterKeyBind(Key.F7, function() ExecuteInGameThread(toggle_invincible) end) end) then log("F7 could not be bound") end
log("player keys: F5 = no-clip on / off, F2 = save this position (log, screen, saved_positions.txt), F3 = kill the player, INSERT = Hub Exit preview at the last F2 spot, F7 = infinite health on / off")
