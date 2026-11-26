# Portal designs in the hub (CRD-044): designs.lua beside config.lua holds named designs; a portal's design = "Name" uses one, a path is
# still a game look. A design is a ring (LuciDin, 16 Nov: rings only, grey by default). Checks: the mesh ring with only the lab's proven
# calls (collision off before the shape, our Geo ring loaded by name with GetAsset, the plane as square C), its size (a game ring's plane
# sized by its fill), height, tint = grey x RGB (grey without one), scene, extra parameters, the pad's own look hidden once the ring is on;
# every plain portal at its look's height from LuciDin's sheet; unknown names, rings and fields fall back with a log line (the Night Realm
# arch and the old look / scale / hide fields too); MHEs and manual portals inherit their portal's design, light and height (mheHeight
# there); the pak missing = the look stays, one log line per spawn, the pak never asked for; designs.lua read again on NUMPAD 1; a BOM;
# client mode styles its own pads with its own designs; no new object scans, timers or watches; the editor's output; the shipped file.
# CRD-048: the four portal types (Black Hole, Lightning Sphere, Tiny, Rift) and the MHE facing rule.
# CRD-050: Rift's crack is our own M_PortalHubLooks_Rift from the pak (colour into Color, white without one); the game's uncoloured
# M_Portal_Rift without the pak.
#   python test_hub_designs.py [path to a main.lua, default the repo's]
import sys, os, csv, re, tempfile
sys.path.insert(0, os.path.join(os.environ.get("TEMP", ""), "pylib"))   # lupa fallback (pip install --target %TEMP%\pylib lupa)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "Cordona pylib"))   # lupa: <repo parent>\Cordona pylib first
import lupa

S = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(S, "..", "..", "..")
HUB = os.path.join(ROOT, "mod", "PortalHub", "Scripts")
MAIN = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HUB, "main.lua")
TMP = tempfile.mkdtemp(prefix="cordona-designs-")
PAK = os.path.join(TMP, "PortalHubLooks_P.utoc")

GAME = r'''
local Slots = require("slots")
local function obj(t) t.IsValid = function() return t.gone ~= true end; return t end
TELEPORTER = "/Game/Blueprints/Environment/Teleporters/BP_Teleporter_ParentBP.BP_Teleporter_ParentBP_C"
PADS, NEXT, CALLS, SCANS, FINDFIRST = {}, 0, {}, 0, 0
NOTIFY, HOOKS, KEYS = {}, {}, {}
LOADS, GETASSET = {}, {}
function NotifyOnNewObject(cls, fn) NOTIFY[cls] = NOTIFY[cls] or {}; table.insert(NOTIFY[cls], fn) end
function RegisterHook(name, fn) local id = 201 + #HOOKS; HOOKS[#HOOKS + 1] = { name = name, fn = fn, id = id }; return id, id end
function RegisterKeyBind(key, a, b) KEYS[key] = b or a end
function n_notify() local n = 0; for _, l in pairs(NOTIFY) do n = n + #l end; return n end
local function call(what) CALLS[#CALLS + 1] = what end

-- a material instance (dynamic): remembers what was set; reads back a colour per parameter like the game's
function mkmid(parent)
    local m = obj({ parent = parent, vec = {}, tex = {}, sc = {} })
    m.K2_GetVectorParameterValue = function(self, n) local g = GREY[n:ToString()] or 1.0; return { R = g, G = g, B = g, A = 1 } end
    m.SetVectorParameterValue = function(self, n, c) self.vec[n:ToString()] = c end
    m.SetTextureParameterValue = function(self, n, t) self.tex[n:ToString()] = t.path end
    m.SetScalarParameterValue = function(self, n, v) self.sc[n:ToString()] = v end
    return m
end
GREY = { PortalCenterColor = 0.5, PortalCenterColor2 = 1.0, PortalEdge = 4.0, DistortionEdge = 2.0 }
-- a component added to a pad
function mkcomp(pad)
    local c = obj({ pad = pad, steps = {} })
    local function step(s) table.insert(c.steps, s); call(s) end
    c.SetCollisionEnabled = function(self, v) if FAIL_COLLISION then error("no") end; c.collision = v; step("collision") end
    c.SetStaticMesh = function(self, m) c.mesh = m.path; step("mesh") end
    c.SetMaterial = function(self, i, m) c.mat = m; step("material") end
    c.K2_SetRelativeLocation = function(self, l) c.loc = { X = l.X, Y = l.Y, Z = l.Z } end
    c.K2_SetRelativeRotation = function(self, r) c.rot = { Pitch = r.Pitch, Yaw = r.Yaw, Roll = r.Roll }; c.turns = (c.turns or 0) + 1 end
    c.SetRelativeScale3D = function(self, s) c.scale = { X = s.X, Y = s.Y, Z = s.Z } end
    c.K2_DestroyComponent = function(self) c.gone = true; step("destroyed") end
    return c
end
function mkpad(id, dest, x, y, z, replicated)
    local h = obj({ v = 1.0 })
    h.SetVolumeMultiplier = function(self, m) h.v = m end
    local pl = { assets = {}, hidden = {}, visible = true, RelativeLocation = { X = 0, Y = 0, Z = 158 }, RelativeRotation = { Pitch = 0, Yaw = 0, Roll = 0 } }
    pl.K2_SetRelativeRotation = function(self, r) self.rot = { Pitch = r.Pitch, Yaw = r.Yaw, Roll = r.Roll }; self.turns = (self.turns or 0) + 1 end
    pl.IsValid = function() return true end
    pl.SetAsset = function(self, s) table.insert(self.assets, s.path) end
    pl.Activate = function() end
    pl.SetEmitterEnable = function(self, n, on) if not on then table.insert(self.hidden, n:ToString()) end end
    pl.K2_SetRelativeLocation = function(self, l) self.RelativeLocation = { X = l.X, Y = l.Y, Z = l.Z } end
    pl.SetRelativeScale3D = function(self, s) self.scale = { X = s.X, Y = s.Y, Z = s.Z } end
    pl.SetVisibility = function(self, v) self.visible = v end
    local p = obj({ MyTeleporterID = FName(id), DestinationTeleporterID = FName(dest), IsTeleporterActive = true, PortalHumLoop = h,
        replicated = replicated, OnRep_IsTeleporterActive = function() end, comps = {},
        K2_GetActorLocation = function() return { X = x, Y = y, Z = z } end,
        K2_GetActorRotation = function() return { Pitch = 0, Yaw = 0, Roll = 0 } end,
        ParticleLoop = pl,
        PointLight = obj({ Intensity = 1000, SetLightColor = function(self, c) self.color = c end, SetIntensity = function(self, i) self.Intensity = i end }) })
    p.AddComponentByClass = function(self, cls, manual, xf, deferred)
        assert(cls.path == "/Script/Engine.StaticMeshComponent" and manual == false and deferred == false and xf.Scale3D.X == 1, "bad AddComponentByClass")
        call("add"); local c = mkcomp(p); table.insert(p.comps, c); return c
    end
    NEXT = NEXT + 1
    local nm = "BP_Teleporter_ParentBP_C_" .. NEXT
    p.GetFName = function() return FName(nm) end
    p.K2_DestroyActor = function() if not p.replicated then p.gone = true end end
    p.SetActorHiddenInGame = function() end
    PADS[#PADS + 1] = p
    return p
end
function arrive(p) for _, fn in ipairs(NOTIFY[TELEPORTER] or {}) do fn(p) end; return p end
function host_pad(slot, dest, id)
    local loc = Slots.pose(Slots.byId[slot])
    return arrive(mkpad(id or ("hub_" .. slot:gsub("-", "")), dest, loc.X, loc.Y, loc.Z, true))
end
function find(id) for _, p in ipairs(PADS) do if p:IsValid() and p.MyTeleporterID:ToString() == id then return p end end end
function ring(id) local p = find(id); for _, c in ipairs(p.comps) do if not c.gone then return c end end end
function nring(id) local n = 0; for _, c in ipairs(find(id).comps) do if not c.gone then n = n + 1 end end; return n end
function height(id) return find(id).ParticleLoop.RelativeLocation.Z end
function look(id) local a = find(id).ParticleLoop.assets; return a[#a] end

mkpad("H_Garden_Entrance", "H_Garden_Start", -13115.2, 8391.4, 900, true)
mkpad("train_start", "None", 333725.9, 12323.6, 934.2, true)
mkpad("anteverse_a_start", "anteverse_early_exit", 119175.3, 330450.7, 2332.4, true)

local padClass = obj({ kind = "pad", path = TELEPORTER })
local homePad = obj({})
local meshClass = obj({ path = "/Script/Engine.StaticMeshComponent" })
local lib = obj({ CreateDynamicMaterialInstance = function(self, outer, parent, name, kind)
    assert(parent and parent.path and name:ToString() == "None" and kind == 0, "bad CreateDynamicMaterialInstance"); call("mid"); return mkmid(parent) end })
local geoLoaded = {}
local helpers = obj({ GetAsset = function(self, a)
    local pkg, name = a.PackageName:ToString(), a.AssetName:ToString()
    table.insert(GETASSET, pkg .. " | " .. name)
    if NO_PAK_CONTENT then return nil end
    geoLoaded[pkg .. "." .. name] = obj({ path = pkg .. "." .. name }); return geoLoaded[pkg .. "." .. name] end })
local gameAssets = {}
local baseFind, baseAll, baseFirst = StaticFindObject, FindAllOf, FindFirstOf
function StaticFindObject(p)
    if p == TELEPORTER then return padClass end
    if p == "/Script/Engine.StaticMeshComponent" then return meshClass end
    if p == "/Script/Engine.Default__KismetMaterialLibrary" then return lib end
    if p == "/Script/AssetRegistry.Default__AssetRegistryHelpers" then return helpers end
    if p:sub(1, 22) == "/Game/Mods/PortalHubLo" then return geoLoaded[p] end      -- only after GetAsset (LoadAsset finds nothing in our pak)
    if p:sub(1, 15) == "/Game/Particles" and p:find("/Materials/") then return gameAssets[p] end
    if p:sub(1, 15) == "/Game/Particles" or p == "/Engine/BasicShapes/Plane.Plane" then return obj({ path = p }) end
    return baseFind(p)
end
function LoadAsset(p) table.insert(LOADS, p); if p:find("/Materials/") and not MISSING_GAME_RING then gameAssets[p] = obj({ path = p }) end end
CONTROLLERS = { PC }
function FindAllOf(n)
    SCANS = SCANS + 1
    if n == "BP_Teleporter_ParentBP_C" then
        local out = {}
        for _, p in ipairs(PADS) do if p:IsValid() then out[#out + 1] = p end end
        return out
    end
    if n == "Abiotic_PlayerController_C" then return CONTROLLERS end
    return baseAll(n)
end
function FindFirstOf(n)
    FINDFIRST = FINDFIRST + 1
    if n == "BP_Teleporter_HomeWorld_C" then return homePad end
    if n == "Abiotic_PlayerController_C" then return CONTROLLERS[1] end
    return baseFirst(n)
end
WORLD.SpawnActor = function(self, cls, loc, rot) return mkpad("None", "None", loc.X, loc.Y, loc.Z, false) end
AUTH = true
PC.HasAuthority = function() return AUTH end
PC.IsLocalController = function() return true end
PAWN.CapsuleComponent = { GetScaledCapsuleHalfHeight = function() return 88 end }
MS_LOG = {}
local baseDelay = ExecuteInGameThreadWithDelay
function ExecuteInGameThreadWithDelay(ms, fn) MS_LOG[#MS_LOG + 1] = ms; return baseDelay(ms, fn) end
'''

res = []
def check(n, c, d=""):
    res.append(bool(c)); print(("PASS  " if c else "FAIL  ") + n + (("   -> " + str(d)) if d and not c else ""))

def lua_path(p): return p.replace("\\", "/")

HUBS = []
class Hub:
    def __init__(self, portals, designs=None, pak=True, mhe="{}", before="", bom=False):
        HUBS.append(self)
        self.dfile = os.path.join(TMP, "designs%d.lua" % len(HUBS))
        if designs is not None:
            with open(self.dfile, "wb") as f:
                f.write((b"\xef\xbb\xbf" if bom else b"") + designs.encode("utf-8"))
        pak_path = PAK if pak else os.path.join(TMP, "nothing-here.utoc")
        if pak and not os.path.exists(PAK):
            open(PAK, "wb").close()
        self.L = L = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.g = L.globals()
        L.execute("package.path = [[%s\\?.lua;]] .. package.path" % HUB)
        L.execute(open(os.path.join(S, "hub_mock.lua"), encoding="utf-8").read())
        L.execute("CONFIG.worlds = {}")
        L.execute("CONFIG.portals = %s" % portals)
        L.execute('package.preload["manual_exits"] = function() return %s end' % mhe)
        L.execute('package.preload["designs"] = function() return {} end')          # never the shipped file (tests give their own)
        L.execute('PORTALHUB_DESIGNS_PATH = [[%s]]; PORTALHUB_LOOKS_PAK = [[%s]]; PORTALHUB_MHE_PATH = [[%s/none.lua]]'
                  % (lua_path(self.dfile), lua_path(pak_path), lua_path(TMP)))
        L.execute(GAME)
        if before:
            L.execute(before)
        L.execute(open(MAIN, encoding="utf-8").read())
        self.pump()
    def ev(self, x): return self.L.eval(x)
    def ex(self, x): self.L.execute(x)
    def pump(self, n=6):
        for _ in range(n): self.L.execute("pump()")
    def logs(self, since=0): return [self.g.LOGS[i] for i in range(since + 1, len(self.g.LOGS) + 1)]
    def n(self): return len(self.g.LOGS)
    def has(self, text, since=0): return any(text in l for l in self.logs(since))
    def count(self, text, since=0): return sum(text in l for l in self.logs(since))
    def write(self, designs):
        with open(self.dfile, "w", encoding="utf-8", newline="\n") as f:
            f.write(designs)

def portals(*items): return "{ " + ", ".join(items) + " }"
def P(slot, dest, design=None, extra=""):
    d = "" if design is None else (", design = %s" % ('"%s"' % design))
    return '{ slot = "%s", name = "%s", destination = "%s"%s%s }' % (slot, dest, dest, d, extra)
FR = "/Game/Particles/Niagara_Portal_Friendly_Red.Niagara_Portal_Friendly_Red"
DEF = "/Game/Particles/Niagara_Portal.Niagara_Portal"
DESIGNS = r'''
return {
    ["Cordona Arch"] = { ring = "Arch_Col", tint = { 0.5, 0.25, 1.0 }, height = 130, mheHeight = 150, scene = "TC_Portal_Alps",
        params = { SwirlSpeed = -0.35 } },
    ["Garden Ring"] = { ring = "M_Portal_Garden", size = { 1.4, 1.4 } },
    ["Mall Square"] = { ring = "M_WorldPortal_Warehouse" },
    ["Ringless"] = { height = 120 },
    ["Night Arch"] = { ring = "M_Portal_Arch" },
    ["Broken"] = { ring = "Spiral_Big", height = "tall" },
    ["Half Bad"] = { ring = "Round_Con", height = "tall", tint = { 1, 2 }, size = "big" },
    ["Old Style"] = { look = "Niagara_Portal_Friendly_Red", ring = "Square_Pri", scale = { 2, 2, 2 }, hide = { "sparks" } },
    ["Tall Door"] = { ring = "Door_Pri" },
}
'''
NDES = 9
GEO_GREY = {"PortalCenterColor": 0.5, "PortalCenterColor2": 1.0, "PortalEdge": 4.0, "DistortionEdge": 2.0}   # the mock's grey levels

print("=== a design with our Geo ring")
h = Hub(portals(P("A-3", "anteverse_a_start", "Cordona Arch")), DESIGNS)
check("the hub logs how many saved designs it read", h.has("%d saved design(s) in designs.lua" % NDES), h.logs()[:12])
check("one ring component on the portal", h.ev("nring('hub_A3')") == 1)
check("ring steps in the lab's proven order: add, collision off, plane, material instance, material",
      list(h.ev("CALLS").values())[:5] == ["add", "collision", "mesh", "mid", "material"], list(h.ev("CALLS").values()))
check("collision switched off (0) before any shape", h.ev("ring('hub_A3').steps[1]") == "collision" and h.ev("ring('hub_A3').collision") == 0)
check("the shape is the engine plane", h.ev("ring('hub_A3').mesh") == "/Engine/BasicShapes/Plane.Plane")
check("our Geo ring loaded by name with GetAsset (package and asset)",
      list(h.ev("GETASSET").values()) == ["/Game/Mods/PortalHubLooks/Geo/MI_GeoArch_Col | MI_GeoArch_Col"], list(h.ev("GETASSET").values()))
check("its material instance comes from that Geo ring", h.ev("ring('hub_A3').mat.parent.path") == "/Game/Mods/PortalHubLooks/Geo/MI_GeoArch_Col.MI_GeoArch_Col")
check("stood up as square C (pitch 0, yaw 90, roll 90)", h.ev("ring('hub_A3').rot.Yaw == 90 and ring('hub_A3').rot.Roll == 90 and ring('hub_A3').rot.Pitch == 0"))
check("sized from the Arch shape: 1 x 2 m (scale X = width, Y = height)", h.ev("ring('hub_A3').scale.X == 1 and ring('hub_A3').scale.Y == 2 and ring('hub_A3').scale.Z == 1"))
check("ring at the design's height (130 cm)", h.ev("height('hub_A3')") == 130 and h.ev("ring('hub_A3').loc.Z") == 130)
check("tint = grey level x RGB on all four colours",
      h.ev("ring('hub_A3').mat.vec.PortalEdge.R") == 2.0 and h.ev("ring('hub_A3').mat.vec.PortalEdge.B") == 4.0
      and h.ev("ring('hub_A3').mat.vec.DistortionEdge.G") == 0.5 and h.ev("ring('hub_A3').mat.vec.PortalCenterColor.R") == 0.25)
check("scene: the cube map into PortalTexture", h.ev("ring('hub_A3').mat.tex.PortalTexture") == "/Game/Particles/RenderTargets/TC_Portal_Alps.TC_Portal_Alps")
check("an extra number parameter is set", h.ev("ring('hub_A3').mat.sc.SwirlSpeed") == -0.35)
check("the pad's own look is hidden once the ring is on", h.ev("find('hub_A3').ParticleLoop.visible") is False)
check("... after the default look was put on as the fallback", h.ev("look('hub_A3')") == DEF)
check("the log names the design and its ring", h.has("design 'Cordona Arch': ring MI_GeoArch_Col, 1.00 x 2.00 m"), [l for l in h.logs() if "ring" in l])
check("the player's height is logged once for the editor's preview (capsule x 2)", h.count("player capsule: half height 88.0 cm, so the player stands 176.0 cm tall") == 1)
h.ex("KEYS.NUM_ONE()"); h.pump()
check("NUMPAD 1: the respawned portal gets its ring again (one per pad)", h.ev("nring('hub_A3')") == 1)
check("... the Geo ring is not loaded a second time (kept for the session)", len(list(h.ev("GETASSET").values())) == 1)
check("... and the player height line stays a once-per-load line", h.count("player capsule:") == 1)

print("=== plain looks, game rings, grey by default")
h = Hub(portals(P("A-3", "anteverse_a_start", FR), P("A-4", "train_start"), P("B-1", "anteverse_a_start", "Mall Square"),
                P("B-2", "train_start", "Garden Ring"), P("B-4", "train_start", "Tall Door")), DESIGNS)
check("a plain path: no ring, its look", h.ev("nring('hub_A3')") == 0 and h.ev("look('hub_A3')") == FR)
check("a plain Friendly Red sits at LuciDin's height for it (108 cm)", h.ev("height('hub_A3')") == 108)
check("no design at all: the default look at its sheet height (128 cm)", h.ev("look('hub_A4')") == DEF and h.ev("height('hub_A4')") == 128)
check("a game ring: loaded from the game's materials (LoadAsset)", h.ev("nring('hub_B2')") == 1
      and "/Game/Particles/Materials/M_Portal_Garden.M_Portal_Garden" in list(h.ev("LOADS").values()))
check("... the plane sized so the ring is seen at the design's size (1.4 m / 0.56 fill = 2.5 m plane)",
      abs(h.ev("ring('hub_B2').scale.X") - 2.5) < 1e-9 and abs(h.ev("ring('hub_B2').scale.Y") - 2.5) < 1e-9)
check("... the pad's own look hidden behind it", h.ev("find('hub_B2').ParticleLoop.visible") is False)
check("... no height set: its bottom 28 cm above the pad (centre 98 cm)", abs(h.ev("ring('hub_B2').loc.Z") - 98) < 1e-9)
check("a game ring with no size: its starting size (the Mall door half the game's 3.07 x 3.68 m, LuciDin: 1.54 x 1.84 m; plane = size / fill 0.79)",
      abs(h.ev("ring('hub_B1').scale.X") - 1.54 / 0.79) < 1e-9 and abs(h.ev("ring('hub_B1').scale.Y") - 1.84 / 0.79) < 1e-9
      and h.has("ring M_WorldPortal_Warehouse, 1.54 x 1.84 m (plane 1.95 x 2.33 m)"), [l for l in h.logs() if "Warehouse" in l])
check("no tint: grey (each colour at its own grey level x 1)", all(abs(h.ev("ring('hub_B4').mat.vec.%s.R" % k) - g) < 1e-9
      and abs(h.ev("ring('hub_B4').mat.vec.%s.B" % k) - g) < 1e-9 for k, g in GEO_GREY.items()))
check("... logged as grey", h.has("ring MI_GeoDoor_Pri, 1.75 x 3.00 m, grey"))
check("a Geo ring with no height: its bottom 28 cm above the pad (Door 3 m: centre 178)", h.ev("height('hub_B4')") == 178 and h.ev("ring('hub_B4').scale.Y") == 3)

print("=== names and fields that can't be used")
h = Hub(portals(P("A-3", "train_start", "Nobody"), P("A-4", "train_start", "Ringless"), P("B-1", "train_start", "Broken"),
                P("B-2", "train_start", "Night Arch"), P("B-4", "train_start", "Half Bad"), P("C-1", "train_start", "Old Style")), DESIGNS)
check("an unknown design name: logged, the default look", h.has("design 'Nobody' is not in designs.lua; using the default look") and h.ev("look('hub_A3')") == DEF)
check("a design with no ring: logged, the default look stays visible", h.has("design 'Ringless' has no ring") and h.ev("find('hub_A4').ParticleLoop.visible") is True
      and h.ev("nring('hub_A4')") == 0)
check("an unknown ring: logged, the default look", h.has("design 'Broken' has a ring the hub doesn't know ('Spiral_Big')") and h.ev("nring('hub_B1')") == 0)
check("the Night Realm arch is not a ring the hub draws (LuciDin, 16 Nov)", h.has("('M_Portal_Arch')") and h.ev("nring('hub_B2')") == 0)
check("bad fields are named and ignored; the ring is still drawn", h.has("design 'Half Bad': ignored: height, size, tint") and h.ev("nring('hub_B4')") == 1
      and h.ev("ring('hub_B4').scale.X") == 1.8, [l for l in h.logs() if "Half Bad" in l])
check("old look / scale / hide fields are ignored (designs are rings only)", h.has("design 'Old Style': ignored: look (designs are rings only), scale")
      and h.ev("nring('hub_C1')") == 1 and h.ev("look('hub_C1')") == DEF and h.ev("find('hub_C1').ParticleLoop.scale") is None
      and len(list(h.ev("find('hub_C1').ParticleLoop.hidden").values())) == 0)
h = Hub(portals(P("A-3", "train_start", "Cordona Arch")), "return { oops = ")
check("a broken designs.lua: logged, no designs, the portal gets the default look", h.has("designs.lua can't be read") and h.ev("nring('hub_A3')") == 0
      and h.ev("look('hub_A3')") == DEF)
h = Hub(portals(P("A-3", "train_start", "Cordona Arch")), None)
check("no designs.lua at all: no error, 0 designs, the default look", h.has("0 saved design(s)") and h.ev("nring('hub_A3')") == 0)
h = Hub(portals(P("A-3", "train_start", "Cordona Arch")), DESIGNS, bom=True)
check("a designs.lua saved with a BOM is still read", h.ev("nring('hub_A3')") == 1)

print("=== MHEs and manual portals inherit their portal's design")
MHE = '{ anteverse_a_start = { 119300, 330300, 2300, 90 }, train_start = { 334000, 12000, 900, 0 }, H_Cabin_Start = { 1, 2, 3, 0 } }'
h = Hub(portals(P("A-3", "anteverse_a_start", "Cordona Arch", ', lightColor = { 1, 0.5, 0 }'), P("A-4", "train_start", "Garden Ring", ', exits = "manual"')), DESIGNS, mhe=MHE)
check("the standalone MHE leads to its hub portal", h.ev("find('hub_mhe_anteverse_a_start').DestinationTeleporterID:ToString()") == "hub_A3")
check("... and takes its design: the Geo ring, look hidden", h.ev("nring('hub_mhe_anteverse_a_start')") == 1
      and h.ev("find('hub_mhe_anteverse_a_start').ParticleLoop.visible") is False)
check("... at the design's mheHeight (150 cm, the Door rule)", h.ev("height('hub_mhe_anteverse_a_start')") == 150)
check("... with its portal's pad light", h.ev("find('hub_mhe_anteverse_a_start').PointLight.color.G") == 0.5)
check("a mode-4 manual portal (that portal's MHE) takes the portal's ring and height",
      h.ev("nring('hub_A4_manual')") == 1 and abs(h.ev("ring('hub_A4_manual').scale.X") - 2.5) < 1e-9 and abs(h.ev("height('hub_A4_manual')") - 98) < 1e-9)
check("an MHE with no hub portal (home or failsafe-bound): the default look at its sheet height",
      h.ev("look('hub_mhe_H_Cabin_Start')") == DEF and h.ev("height('hub_mhe_H_Cabin_Start')") == 128 and h.ev("nring('hub_mhe_H_Cabin_Start')") == 0)
h = Hub(portals(P("A-3", "anteverse_a_start", FR)), DESIGNS, mhe=MHE)
check("an MHE behind a plain-look portal inherits that look and its height", h.ev("look('hub_mhe_anteverse_a_start')") == FR
      and h.ev("height('hub_mhe_anteverse_a_start')") == 108)

print("=== the pak is missing")
h = Hub(portals(P("A-3", "train_start", "Cordona Arch"), P("A-4", "train_start", "Tall Door"), P("B-1", "train_start", "Garden Ring")), DESIGNS, pak=False)
check("no Geo ring is added and our pak is never asked for (no GetAsset)", h.ev("nring('hub_A3')") == 0 and h.ev("nring('hub_A4')") == 0
      and len(list(h.ev("GETASSET").values())) == 0)
check("the pads keep their look (not hidden): the default look shows", h.ev("find('hub_A3').ParticleLoop.visible") is True and h.ev("look('hub_A3')") == DEF)
check("one line names the missing pak, not one per pad", h.count("PortalHubLooks_P (.pak / .ucas / .utoc) is not in Content\\Paks\\~mods") == 1)
check("a game ring still works without our pak", h.ev("nring('hub_B1')") == 1)
n = h.n(); h.ex("KEYS.NUM_ONE()"); h.pump()
check("after NUMPAD 1 the line comes once more (once per spawn)", h.count("is not in Content\\Paks\\~mods", n) == 1)
h = Hub(portals(P("A-3", "train_start", "Cordona Arch")), DESIGNS, before="NO_PAK_CONTENT = true")
check("pak files there but the ring won't load: logged, no ring, look kept", h.has("could not be loaded from PortalHubLooks_P") and h.ev("nring('hub_A3')") == 0
      and h.ev("find('hub_A3').ParticleLoop.visible") is True)
h = Hub(portals(P("A-3", "train_start", "Cordona Arch")), DESIGNS, before="FAIL_COLLISION = true")
check("collision can't be switched off: the component is removed again, look kept", h.ev("nring('hub_A3')") == 0
      and h.ev("find('hub_A3').comps[1].gone") is True and h.ev("find('hub_A3').ParticleLoop.visible") is True and h.has("ring removed again"))
h = Hub(portals(P("A-3", "train_start", "Garden Ring")), DESIGNS, before="MISSING_GAME_RING = true")
check("a game ring that can't be found: logged once, look kept", h.has("the game ring M_Portal_Garden was not found") and h.ev("nring('hub_A3')") == 0
      and h.ev("find('hub_A3').ParticleLoop.visible") is True)

print("=== designs.lua is read again when the portals spawn")
h = Hub(portals(P("A-3", "train_start", "Mine")), 'return { Mine = { ring = "Arch_Con" } }')
check("before: the first ring", h.ev("ring('hub_A3').scale.X") == 1.0)
h.write('return { Mine = { ring = "Round_Pri" } }')
n = h.n(); h.ex("KEYS.NUM_ONE()"); h.pump()
check("NUMPAD 1 after an edit: 'designs.lua changed' and the new design is drawn", h.has("designs.lua changed (1 design(s))", n) and h.ev("nring('hub_A3')") == 1
      and h.ev("ring('hub_A3').scale.X") == 1.8)
n = h.n(); h.ex("KEYS.NUM_ONE()"); h.pump()
check("unchanged on the next NUMPAD 1: no re-read line", not h.has("designs.lua changed", n))

print("=== client mode: this player's own designs on the host's portals")
h = Hub(portals(P("A-3", "anteverse_a_start", "Cordona Arch")), DESIGNS, before="AUTH = false")
check("a client spawns no pads of its own", h.ev("find('hub_A3')") is None)
h.ex("host_pad('A-3', 'anteverse_a_start')"); h.pump(); h.pump()
check("the host's portal in that slot gets this player's design: ring on, look hidden", h.ev("nring('hub_A3')") == 1 and h.ev("find('hub_A3').ParticleLoop.visible") is False)
check("... at the design's height", h.ev("height('hub_A3')") == 130)
h.ex("host_pad('A-4', 'train_start')"); h.pump(); h.pump()
check("... once per pad: the ring is not added twice", h.ev("nring('hub_A3')") == 1)
h = Hub(portals(P("A-3", "anteverse_a_start", "Cordona Arch")), DESIGNS, pak=False, before="AUTH = false")
h.ex("host_pad('A-3', 'anteverse_a_start')"); h.pump(); h.pump()
check("a client without the pak: the host's portal keeps its look, logged", h.ev("nring('hub_A3')") == 0
      and h.ev("find('hub_A3').ParticleLoop.visible") is True and h.has("is not in Content\\Paks\\~mods"))

print("=== no new object scans, timers or watches")
base = Hub(portals(P("A-3", "train_start", FR), P("A-4", "anteverse_a_start", FR)), DESIGNS, mhe=MHE)
des = Hub(portals(P("A-3", "train_start", "Cordona Arch"), P("A-4", "anteverse_a_start", "Tall Door")), DESIGNS, mhe=MHE)    # MHEs that never turn (CRD-048 facing: below)
check("designs add no FindAllOf / FindFirstOf calls", base.ev("SCANS") == des.ev("SCANS") and base.ev("FINDFIRST") == des.ev("FINDFIRST"),
      (base.ev("SCANS"), des.ev("SCANS"), base.ev("FINDFIRST"), des.ev("FINDFIRST")))
check("no new delayed actions or watches", base.ev("GAME_DELAYS") == des.ev("GAME_DELAYS") and base.ev("n_notify()") == des.ev("n_notify()"))
check("no ExecuteWithDelay anywhere (game-thread delays only, CRD-032)", des.ev("ASYNC_DELAYS") == 0)
s0, s1 = base.ev("SCANS"), des.ev("SCANS")
for x in (base, des):
    for _ in range(4):
        x.ex("T = T + 1"); x.pump()
check("tracker ticks: the same scans with designs as without", base.ev("SCANS") - s0 == des.ev("SCANS") - s1, (base.ev("SCANS") - s0, des.ev("SCANS") - s1))
src = open(MAIN, encoding="utf-8").read()
block = src[src.index("-- Portal designs (CRD-044"):src.index("-- Custom worlds -------")]
check("the design code calls no FindAllOf / FindFirstOf / ExecuteWithDelay / NotifyOnNewObject",
      not any(w in block for w in ("FindAllOf", "FindFirstOf", "ExecuteWithDelay", "NotifyOnNewObject", "LoopAsync", "RegisterKeyBind")))

print("=== what the editor writes, the hub reads")
sys.path.insert(0, os.path.join(ROOT, "tools", "PortalHubConfig"))
from luaconfig import Design, DesignsFile   # noqa: E402
import hubdata   # noqa: E402
df = DesignsFile(os.path.join(TMP, "editor-made.lua"))
df.add(Design(name="Every Field", ring="Oval_Ren", size=[1.5, 2.25], tint_hex="#3366FF", scene="TC_H_Cabin", height=115, mhe_height=125))
df.add(Design(name='Odd "name" here', ring="M_Portal_Torii"))
h = Hub(portals(P("A-3", "anteverse_a_start", "Every Field"), P("A-4", "train_start", 'Odd \\"name\\" here')), df.render(),
        mhe='{ anteverse_a_start = { 119300, 330300, 2300, 90 } }')
check("an editor-written designs.lua: every field read, nothing ignored", not h.has("ignored:") and not h.has("is not in designs.lua"),
      [l for l in h.logs() if "design" in l][:8])
check("... ring, size, tint, scene and height drawn", h.ev("nring('hub_A3')") == 1 and h.ev("ring('hub_A3').scale.X") == 1.5
      and h.ev("ring('hub_A3').scale.Y") == 2.25 and abs(h.ev("ring('hub_A3').mat.vec.PortalCenterColor2.B") - 1.0) < 1e-9
      and h.ev("ring('hub_A3').mat.tex.PortalTexture").endswith("TC_H_Cabin") and h.ev("height('hub_A3')") == 115)
check("... its MHE at mheHeight", h.ev("height('hub_mhe_anteverse_a_start')") == 125)
check("a name with quotes round-trips from the editor to the hub", h.ev("nring('hub_A4')") == 1)
src_fill = dict(re.findall(r"(M_\w+) = ([\d.]+)", block[block.index("Designs.GAME_RING_FILL = {"):block.index("}", block.index("Designs.GAME_RING_FILL = {"))]))
src_size = {m.group(1): (float(m.group(2)), float(m.group(3))) for m in re.finditer(r"(M_\w+) = \{ ([\d.]+), ([\d.]+) \}",
            block[block.index("Designs.GAME_RING_SIZE = {"):block.index("\n}", block.index("Designs.GAME_RING_SIZE = {"))])}
check("the hub and the editor start each game ring at the same measured size", src_size == hubdata.GAME_RING_SIZE, (src_size, hubdata.GAME_RING_SIZE))
check("the hub and the editor know the same game rings, with the same fill",
      {k: float(v) for k, v in src_fill.items()} == {n: f for n, _, _, f in hubdata.GAME_RINGS}, (src_fill, hubdata.GAME_RINGS))

print("=== the shipped designs.lua and the height sheet")
shipped = open(os.path.join(HUB, "designs.lua"), "rb").read()
check("designs.lua: no BOM, LF line ends", not shipped.startswith(b"\xef\xbb\xbf") and b"\r\n" not in shipped)
h = Hub(portals(P("A-3", "train_start", "Cordona Arch"), P("A-4", "train_start", "Garden Ring"), P("B-1", "train_start", "Mall Door")),
        shipped.decode("utf-8"))
check("every shipped example resolves with nothing ignored", not h.has("ignored:") and not h.has("is not in designs.lua") and not h.has("no ring"), h.logs()[:20])
check("... and each draws its ring", h.ev("nring('hub_A3')") == 1 and h.ev("nring('hub_A4')") == 1 and h.ev("nring('hub_B1')") == 1)
rows = {r["look"]: float(r["LuciDin's height cm"]) for r in csv.DictReader(open(os.path.join(ROOT, "docs", "portal-heights.csv"), encoding="utf-8"))}
t = block[block.index("Designs.HEIGHTS = {"):block.index("}", block.index("Designs.HEIGHTS = {"))]   # Designs is a local of main.lua: read the source
lua_h = {k: float(v) for k, v in re.findall(r"(\w+) = (\d+)", t)}
check("the hub's height table is LuciDin's sheet (all 32 looks, same cm)", lua_h == rows, sorted(set(rows.items()) ^ set(lua_h.items())))

print("=== the four portal types (CRD-048, LuciDin's picks from the lab survey)")
TYPES = r"""
return {
    ["Hole"] = { ring = "BlackHole" },
    ["Red Hole"] = { ring = "BlackHole", tint = { 1, 0, 0 }, size = { 2, 1 }, scene = "TC_H_Cabin" },
    ["Spark"] = { ring = "LightningSphere" },
    ["Red Spark"] = { ring = "LightningSphere", tint = { 1, 0.125, 0.125 }, params = { Fresnel_ExponentIn = 2.5 } },
    ["Glow"] = { ring = "Tiny", tint = { 0, 1, 0 } },
    ["Crack"] = { ring = "Rift", tint = { 1, 0, 0 } },
    ["Garden Ring"] = { ring = "M_Portal_Garden" },
    ["Cordona Arch"] = { ring = "Arch_Col" },
    ["Mall Square"] = { ring = "M_WorldPortal_Warehouse" },
}
"""
h = Hub(portals(P("A-3", "train_start", "Hole"), P("A-4", "train_start", "Red Hole"), P("B-1", "train_start", "Spark"), P("B-2", "train_start", "Red Spark"),
                P("B-4", "train_start", "Glow"), P("C-1", "train_start", "Crack")), TYPES)
check("Black Hole: the game's black-hole sphere with its own material, from the game's files",
      h.ev("ring('hub_A3').mesh") == "/Game/Particles/Materials/SM_Sphere_BlackHole.SM_Sphere_BlackHole"
      and h.ev("ring('hub_A3').mat.parent.path") == "/Game/Particles/Materials/M_BlackHole_SnowPortal.M_BlackHole_SnowPortal")
check("... collision off before the shape, as every ring", h.ev("ring('hub_A3').steps[1]") == "collision")
check("... unturned (a sphere), at its starting 2 m: scale 2 / 4.361 (the sphere measured 436.1 cm at scale 1 in the lab)",
      h.ev("ring('hub_A3').rot.Yaw") == 0 and h.ev("ring('hub_A3').rot.Roll") == 0
      and abs(h.ev("ring('hub_A3').scale.X") - 2 / 4.361) < 1e-9 and abs(h.ev("ring('hub_A3').scale.Z") - 2 / 4.361) < 1e-9)
check("... no colour: completely black (LuciDin), InnerColor and OuterColor 0, 0, 0",
      all(h.ev("ring('hub_A3').mat.vec.%s.%s" % (p_, c_)) == 0 for p_ in ("InnerColor", "OuterColor") for c_ in "RGB"))
check("... the pad's own look hidden, at its bottom 28 cm above the pad (centre 128 cm)", h.ev("find('hub_A3').ParticleLoop.visible") is False
      and abs(h.ev("ring('hub_A3').loc.Z") - 128) < 1e-9)
check("a colour goes straight into both colours (no grey levels: as in the lab)", h.ev("ring('hub_A4').mat.vec.InnerColor.R") == 1
      and h.ev("ring('hub_A4').mat.vec.OuterColor.G") == 0)
check("a sphere is round: size { 2, 1 } = 2 m across on every axis", all(abs(h.ev("ring('hub_A4').scale.%s" % a_) - 2 / 4.361) < 1e-9 for a_ in "XYZ")
      and h.has("BlackHole (M_BlackHole_SnowPortal), 2.00 m across"))
check("a scene on a type: named and ignored", h.has("design 'Red Hole': ignored: scene (BlackHole shows none)"), [l for l in h.logs() if "Red Hole" in l])
check("the first draw of each type is named once before it loads (a new draw path)", h.count("first draw of the BlackHole type next") == 1
      and h.count("first draw of the Rift type next") == 1, [l for l in h.logs() if "first draw" in l])
check("Lightning Sphere: its mesh and material; no colour = its own colours (nothing set)",
      h.ev("ring('hub_B1').mesh").endswith("SM_Sphere_Lightning") and h.ev("ring('hub_B1').mat.parent.path").endswith("M_Lightning_Sphere")
      and h.ev("next(ring('hub_B1').mat.vec)") is None and h.has("LightningSphere (M_Lightning_Sphere), 2.00 m across, its own colours"))
check("... at Opacity 0.5, its own setting (LuciDin's in-game test: \"Make the Opacity of the Spark type 50%\")", abs(h.ev("ring('hub_B1').mat.sc.Opacity") - 0.5) < 1e-9)
check("... a colour into ShockColor and OutlineColor; params by hand still work (its settings)", h.ev("ring('hub_B2').mat.vec.ShockColor.R") == 1
      and abs(h.ev("ring('hub_B2').mat.vec.OutlineColor.G") - 0.125) < 1e-9 and h.ev("ring('hub_B2').mat.sc.Fresnel_ExponentIn") == 2.5
      and abs(h.ev("ring('hub_B2').mat.sc.Opacity") - 0.5) < 1e-9)
check("Tiny: the glow (M_Sprite) on our plane as square C, 0.6 m, colour into Color", h.ev("ring('hub_B4').mesh") == "/Engine/BasicShapes/Plane.Plane"
      and h.ev("ring('hub_B4').mat.parent.path").endswith("M_Sprite") and h.ev("ring('hub_B4').rot.Roll") == 90
      and abs(h.ev("ring('hub_B4').scale.X") - 0.6) < 1e-9 and h.ev("ring('hub_B4').mat.vec.Color.G") == 1)
check("... at the game Tiny portal's height from LuciDin's sheet (128 cm), not the ring rule (58 cm)", h.ev("ring('hub_B4').loc.Z") == 128)
check("Rift: the game's Rift look on the pad, only its rift part switched off, still visible",
      h.ev("look('hub_C1')") == "/Game/Particles/Niagara_Portal_Rift.Niagara_Portal_Rift" and list(h.ev("find('hub_C1').ParticleLoop.hidden").values()) == ["rift"]
      and h.ev("find('hub_C1').ParticleLoop.visible") is True)
OWN_RIFT = "/Game/Mods/PortalHubLooks/Materials/M_PortalHubLooks_Rift"
check("... the crack is our own M_PortalHubLooks_Rift, loaded by name with GetAsset from our pak (CRD-050)",
      h.ev("ring('hub_C1').mat.parent.path") == OWN_RIFT + ".M_PortalHubLooks_Rift"
      and OWN_RIFT + " | M_PortalHubLooks_Rift" in list(h.ev("GETASSET").values()))
check("... on our plane as square C, 2 x 2 m, where Rift's effects are (158 cm, the sheet)",
      h.ev("ring('hub_C1').mesh") == "/Engine/BasicShapes/Plane.Plane" and h.ev("ring('hub_C1').rot.Roll") == 90
      and h.ev("ring('hub_C1').scale.X") == 2 and h.ev("ring('hub_C1').loc.Z") == 158)
check("... a colour goes straight into Color (no grey levels), not ignored any more",
      h.ev("ring('hub_C1').mat.vec.Color.R") == 1 and h.ev("ring('hub_C1').mat.vec.Color.G") == 0 and h.ev("ring('hub_C1').mat.vec.Color.B") == 0
      and not h.has("Rift takes no colour") and h.has("Rift (M_PortalHubLooks_Rift), 2.00 x 2.00 m, colour 1.00, 0.00, 0.00"),
      [l for l in h.logs() if "Rift" in l])
check("... the first draw names both crack materials before it loads", h.has("first draw of the Rift type next (M_PortalHubLooks_Rift from PortalHubLooks_P, else M_Portal_Rift on the plane"))
RIFTS = TYPES.replace('["Crack"] = { ring = "Rift", tint = { 1, 0, 0 } },', '["Crack"] = { ring = "Rift", tint = { 1, 0, 0 } }, ["White Crack"] = { ring = "Rift" },')
h = Hub(portals(P("A-3", "train_start", "White Crack"), P("A-4", "train_start", "Crack")), RIFTS)
check("Rift with no colour: white (LuciDin, 16 Nov: \"Grey / white\"), Color 1, 1, 1",
      all(h.ev("ring('hub_A3').mat.vec.Color.%s" % c_) == 1 for c_ in "RGB") and h.has("Rift (M_PortalHubLooks_Rift), 2.00 x 2.00 m, colour 1.00, 1.00, 1.00"))
check("... our crack is loaded once for both pads (kept for the Lua state)",
      list(h.ev("GETASSET").values()).count(OWN_RIFT + " | M_PortalHubLooks_Rift") == 1)
h = Hub(portals(P("A-3", "train_start", "Crack"), P("A-4", "train_start", "White Crack")), RIFTS, pak=False)
check("pak missing: Rift draws the game's crack (M_Portal_Rift) instead, its rift part off, the rest of the look on",
      h.ev("ring('hub_A3').mat.parent.path").endswith("M_Portal_Rift.M_Portal_Rift") and list(h.ev("find('hub_A3').ParticleLoop.hidden").values()) == ["rift"]
      and h.ev("find('hub_A3').ParticleLoop.visible") is True)
check("... uncoloured: nothing set on it, the colour named as not reaching it, our pak never asked for",
      h.ev("next(ring('hub_A3').mat.vec)") is None and h.ev("next(ring('hub_A4').mat.vec)") is None
      and h.has("Rift (M_Portal_Rift), 2.00 x 2.00 m, the game's M_Portal_Rift, no colour (the pak's M_PortalHubLooks_Rift isn't there)")
      and len(list(h.ev("GETASSET").values())) == 0, [l for l in h.logs() if "Rift" in l])
check("... one line names the missing pak, one says Rift falls back", h.count("is not in Content\Paks\~mods") == 1
      and h.count("Rift draws the game's M_Portal_Rift instead, which takes no colour") == 1)
h = Hub(portals(P("A-3", "train_start", "Crack")), TYPES, before="NO_PAK_CONTENT = true")
check("pak files there but our crack won't load: logged, the game's crack instead, uncoloured",
      h.has("Rift's material M_PortalHubLooks_Rift could not be loaded from PortalHubLooks_P")
      and h.ev("ring('hub_A3').mat.parent.path").endswith("M_Portal_Rift.M_Portal_Rift") and h.ev("next(ring('hub_A3').mat.vec)") is None)
h = Hub(portals(P("A-3", "train_start", "Crack")), TYPES, before="MISSING_GAME_RING = true")
check("the game's crack missing but our pak there: our crack still draws (it needs no game material)", h.ev("nring('hub_A3')") == 1
      and h.ev("ring('hub_A3').mat.parent.path").endswith("M_PortalHubLooks_Rift"))
h = Hub(portals(P("A-3", "train_start", "Crack")), TYPES, pak=False, before="MISSING_GAME_RING = true")
check("no pak and the game's crack can't be found: the whole Rift look stays (no part switched off), no ring", h.ev("nring('hub_A3')") == 0
      and len(list(h.ev("find('hub_A3').ParticleLoop.hidden").values())) == 0 and h.ev("look('hub_A3')").endswith("Niagara_Portal_Rift"))

print("=== facing: MHEs turn to face the player, sideways only (LuciDin's rule, 16 Nov)")
MHE2 = '{ anteverse_a_start = { 119300, 330300, 2300, 90 }, train_start = { 334000, 12000, 900, 0 } }'
h = Hub(portals(P("A-3", "anteverse_a_start", "Glow"), P("A-4", "train_start", "Garden Ring")), TYPES, mhe=MHE2)
mhe_rot = lambda i: h.ev("ring('hub_mhe_%s').rot.Yaw" % i)
recent = lambda k=6: list(h.ev("MS_LOG").values())[-k:]
for _ in range(3):
    h.ex("T = T + 1"); h.pump(1)
check("two MHEs that turn: one shared check starts, logged", h.count("facing: 2 MHE(s) turn to face the player (checked every 500 ms; every 100 ms within 40 m)") == 1,
      [l for l in h.logs() if "facing" in l])
check("player far from every MHE: only the 500 ms check, nothing turned (square C)", mhe_rot("anteverse_a_start") == 90 and 100 not in recent()
      and h.ev("ring('hub_mhe_anteverse_a_start').turns") == 1, recent())
h.ex("LOC = { X = 119300, Y = 331300, Z = 2300 }")
n = h.n()
for _ in range(3):
    h.ex("T = T + 1"); h.pump(1)
check("within 40 m: steps every 100 ms", 100 in recent(), recent())
check("within 40 m: logged once, and the MHE's flat ring turns towards the player (90 degrees off its front -> yaw 90 + 90)",
      h.has("facing: you are near an MHE that turns", n) and mhe_rot("anteverse_a_start") == 180, (mhe_rot("anteverse_a_start"), h.logs(n)))
check("... sideways only: pitch and roll stay square C's", h.ev("ring('hub_mhe_anteverse_a_start').rot.Pitch") == 0 and h.ev("ring('hub_mhe_anteverse_a_start').rot.Roll") == 90)
h.ex("LOC = { X = 120300, Y = 330300, Z = 2300 }"); h.pump(2)
check("... it follows the player (now straight out of its front: yaw 90)", mhe_rot("anteverse_a_start") == 90, mhe_rot("anteverse_a_start"))
turns = h.ev("ring('hub_mhe_anteverse_a_start').turns"); h.pump(3)
check("... a player standing still causes no more turn calls", h.ev("ring('hub_mhe_anteverse_a_start').turns") == turns)
check("the hub portal itself never turns (it keeps facing the way it sends players out)", h.ev("ring('hub_A3').rot.Yaw") == 90 and h.ev("ring('hub_A3').turns") == 1)
check("the far MHE (the Train's) is not turned", h.ev("ring('hub_mhe_train_start').rot.Yaw") == 90 and h.ev("ring('hub_mhe_train_start').turns") == 1)
h.ex("LOC = { X = -10000, Y = 9000, Z = 300 }"); h.pump(3)
check("walked away: back to the 500 ms check", 100 not in recent(3), recent(3))
h.ex("LOC = { X = 334000, Y = 13000, Z = 900 }")
for _ in range(3):
    h.ex("T = T + 1"); h.pump(1)
check("near another MHE later: the step starts again (the Train's Garden ring turns)", h.ev("ring('hub_mhe_train_start').rot.Yaw") == 180)
check("... the 'near' line is said once per spawn", h.count("facing: you are near") == 1)
q0 = len(list(h.ev("MS_LOG").values()))
h.ex("KEYS.NUM_TWO()"); h.pump(4)
check("NUMPAD 2 (portals removed): the check sees no MHE left and ends", h.has("facing: no MHE that turns is left; the check ends"))
q1 = len(list(h.ev("MS_LOG").values())); h.pump(3)
check("... and queues nothing more", len(list(h.ev("MS_LOG").values())) == q1)
n = h.n(); h.ex("KEYS.NUM_ONE()"); h.pump()
for _ in range(3):
    h.ex("T = T + 1"); h.pump(1)
check("NUMPAD 1: the respawned MHE turns (the list is rebuilt), the old pads' entries are gone", h.ev("ring('hub_mhe_train_start').rot.Yaw") == 180
      and h.ev("ring('hub_mhe_train_start').turns") >= 2)
FIXED = r"""
return {
    ["Arch"] = { ring = "Arch_Col" }, ["Gothic"] = { ring = "Gothic_Pri" }, ["Tall Door"] = { ring = "Door_Pri" }, ["Mall Square"] = { ring = "M_WorldPortal_Warehouse" },
    ["Hole"] = { ring = "BlackHole" }, ["Spark"] = { ring = "LightningSphere" }, ["Round"] = { ring = "Round_Con" }, ["Crack"] = { ring = "Rift" },
}
"""
MHE3 = "{ anteverse_a_start = { 119300, 330300, 2300, 90 } }"
for des, turns_ in (("Arch", False), ("Gothic", False), ("Tall Door", False), ("Mall Square", False), ("Hole", False), ("Spark", False), ("Round", True), ("Crack", True)):
    h = Hub(portals(P("A-3", "anteverse_a_start", des)), FIXED, mhe=MHE3, before="LOC = { X = 119300, Y = 331300, Z = 2300 }")
    for _ in range(3):
        h.ex("T = T + 1"); h.pump(1)
    r = h.ev("ring('hub_mhe_anteverse_a_start').rot.Yaw")
    check("an MHE with %s %s" % (des, "turns" if turns_ else "never turns (LuciDin's exceptions; a sphere needs none)"), (r == 180) == turns_, r)
for lk, turns_ in (("Niagara_Portal_Garden", True), ("Niagara_Portal_Torii", True), ("Niagara_Portal_Salem", False), ("Niagara_Portal_Door", False),
                   ("Niagara_Portal_NightRDoor_2", False), ("Niagara_Portal_Friendly_Red", False)):
    path = "/Game/Particles/%s.%s" % (lk, lk)
    h = Hub(portals(P("A-3", "anteverse_a_start", path)), FIXED, mhe=MHE3, before="LOC = { X = 119300, Y = 331300, Z = 2300 }")
    for _ in range(3):
        h.ex("T = T + 1"); h.pump(1)
    r = h.ev("find('hub_mhe_anteverse_a_start').ParticleLoop.rot and find('hub_mhe_anteverse_a_start').ParticleLoop.rot.Yaw")
    check("an MHE with the plain %s look %s" % (lk[15:], "turns the look itself" if turns_ else "keeps its own facing (fixed, or faces the camera by itself)"),
          (r == 90) == turns_, r)
h = Hub(portals(P("A-3", "anteverse_a_start", "Round")), FIXED, mhe=MHE3, before="AUTH = false; LOC = { X = 119300, Y = 331300, Z = 2300 }")
h.ex("host_pad('A-3', 'anteverse_a_start')"); h.pump(2)
for _ in range(3):
    h.ex("T = T + 1"); h.pump(1)
check("client mode: no MHEs of its own, nothing turns, no check", not h.has("facing:") and h.ev("ring('hub_A3').turns") == 1)
h = Hub(portals(P("A-3", "anteverse_a_start", "Arch")), FIXED, mhe=MHE3)
b0 = Hub(portals(P("A-3", "anteverse_a_start", FR)), FIXED, mhe=MHE3)
for x in (h, b0):
    for _ in range(3):
        x.ex("T = T + 1"); x.pump(1)
check("only MHEs that never turn: no facing check at all (nothing logged, the same delays as a plain-look hub)", not h.has("facing:")
      and list(h.ev("MS_LOG").values()) == list(b0.ev("MS_LOG").values()), (list(h.ev("MS_LOG").values()), list(b0.ev("MS_LOG").values())))
tblock = src[src.index("Designs.TYPES = {"):src.index("-- MHEs turn to face the player")]


def hub_type(name):
    seg = tblock[tblock.index("    %s = {" % name):]
    nxt = [seg.find("\n    %s = {" % n) for n, *_ in hubdata.PORTAL_TYPES if n != name and seg.find("\n    %s = {" % n) > 0]
    seg = seg[:min(nxt)] if nxt else seg
    w, h_ = re.search(r"size = \{ ([\d.]+), ([\d.]+) \}", seg).groups()
    return (float(w), float(h_), "tint = {" in seg)


check("the hub and the editor know the same 4 portal types (sizes, colour or not)",
      {n: hub_type(n) for n, *_ in hubdata.PORTAL_TYPES} == {n: (w, h_, c) for n, _, _, w, h_, c in hubdata.PORTAL_TYPES},
      ({n: hub_type(n) for n, *_ in hubdata.PORTAL_TYPES}, hubdata.PORTAL_TYPES))
fblock = src[src.index("-- Facing (LuciDin's rule"):src.index("-- The player's height for the editor")]
check("the facing code: delays only through state.later, no scans, watches or key binds",
      "state.later(" in fblock and not any(w in fblock for w in ("FindAllOf", "FindFirstOf", "ExecuteWithDelay", "NotifyOnNewObject", "LoopAsync", "RegisterKeyBind")))

print("\n%d/%d passed" % (sum(res), len(res)))
sys.exit(0 if all(res) else 1)
