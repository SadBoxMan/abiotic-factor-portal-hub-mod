# CRD-057: a custom world in config.lua whose pak is not installed must not be looked up on every tracker round. The completion-flag watch
# (every 2 s) called world_type -> apply_world_settings -> loader_cdo on every configured world, and a world whose loader is never in memory
# was looked up again each time (two failed StaticFindObject calls): a 75-95 ms freeze every 2.1 s in game (5 December). Runs the real hub
# main.lua against hub_mock.lua. Pass the path of another main.lua as the first argument to check an older copy (the checks must fail there).
import sys, os
sys.path.insert(0, os.path.join(os.environ.get("TEMP", ""), "pylib"))   # lupa fallback (pip install --target %TEMP%\pylib lupa)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "Cordona pylib"))   # lupa: <repo parent>\Cordona pylib first
import lupa

S = os.path.dirname(os.path.abspath(__file__))
HUB = os.path.join(S, "..", "..", "..", "mod", "PortalHub", "Scripts")
MAIN = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HUB, "main.lua")
ORIGIN = (1100000, 1300000, 0)

EXTRAS = r'''
local function obj(t) t.IsValid = function() return true end; return t end
CDO_PATH = "/Game/Mods/CordonaTest/BP_CordonaTestLoader.Default__BP_CordonaTestLoader_C"
CLASS_PATH = "/Game/Mods/CordonaTest/BP_CordonaTestLoader.BP_CordonaTestLoader_C"
LOOKUPS = 0                      -- StaticFindObject calls for this world's loader (class defaults or class)
PAK = true                       -- false: the world's pak is not installed (its loader never comes into memory)
FLAG_ROWS, SPAWNED = {}, {}
local dtFlags = obj({ FindRow = function(self, n) return FLAG_ROWS[n] end, AddRow = function(self, n, r) FLAG_ROWS[n] = r end })
local classes = {
    ["/Game/Blueprints/Environment/Volumes/Vignette_Zone.Vignette_Zone_C"] = obj({ kind = "Vignette_Zone_C" }),
    ["/Game/Blueprints/Environment/Volumes/LeyakSafetyZone.LeyakSafetyZone_C"] = obj({ kind = "LeyakSafetyZone_C" }),
    ["/Game/Blueprints/Environment/Teleporters/BP_Teleporter_ParentBP.BP_Teleporter_ParentBP_C"] = obj({ kind = "BP_Teleporter_ParentBP_C" }),
}
local homePad = obj({ RequiredWorldFlag = { DataTablePath = FName("/Game/Blueprints/DataTables/DT_WorldFlags") } })
local baseFind, baseAll = StaticFindObject, FindAllOf
function StaticFindObject(p)
    if p == CDO_PATH or p == CLASS_PATH then
        LOOKUPS = LOOKUPS + 1
        if not PAK or p == CLASS_PATH then return nil end
        return obj({ WorldType = FName("Vignette"), NoWeather = true })
    end
    if p == "/Game/Blueprints/DataTables/DT_WorldFlags.DT_WorldFlags" then return dtFlags end
    if classes[p] then return classes[p] end
    return baseFind(p)
end
function FindAllOf(n)
    if n == "BP_Teleporter_HomeWorld_C" then return { homePad } end
    if n == "BP_CordonaTestLoader_C" and not PAK then return {} end
    local out = {}
    for _, a in ipairs(SPAWNED) do if a.kind == n then out[#out + 1] = a end end
    if #out > 0 then return out end
    return baseAll(n)
end
WORLD.SpawnActor = function(self, cls, loc, rot)
    local a = obj({ kind = cls.kind, loc = loc, yaw = rot.Yaw, K2_GetActorLocation = function() return loc end,
        K2_GetActorRotation = function() return { Pitch = 0, Yaw = rot.Yaw, Roll = 0 } end,
        GetActorForwardVector = function() return { X = math.cos(math.rad(rot.Yaw)), Y = math.sin(math.rad(rot.Yaw)), Z = 0 } end,
        OnRep_IsTeleporterActive = function() end, ParticleLoop = { SetAsset = function() end, Activate = function() end },
        BuffVolume = obj({ SetBoxExtent = function() end }), PortalSicknessWorldFlag = { RowName = FName("None") } })
    SPAWNED[#SPAWNED + 1] = a
    return a
end
COMPLETED = false
FS = obj({ HasWorldFlag = function() return COMPLETED end, HasWorldFlagsLoaded = function() return true end })
local baseFirst = FindFirstOf
function FindFirstOf(n) if n == "WorldFlagSubsystem" then return FS end return baseFirst(n) end
PAWN.Client_DisplayWarningMessage = function() end
'''

results = []


def check(name, cond, detail=""):
    results.append(bool(cond))
    print(("PASS  " if cond else "FAIL  ") + name + (("   -> " + str(detail)) if detail and not cond else ""))


def run(title, setup):
    print("\n-- " + title)
    L = lupa.LuaRuntime(unpack_returned_tuples=True)
    g = L.globals()
    L.execute("package.path = [[%s\\?.lua;]] .. package.path" % HUB)
    L.execute(open(os.path.join(S, "hub_mock.lua"), encoding="utf-8").read())
    L.execute("CONFIG.worlds.cordonatest_start.lighting = nil")
    L.execute(EXTRAS)
    L.execute(setup)
    L.execute(open(MAIN, encoding="utf-8").read())

    def tick(n=1):
        for _ in range(n):
            g.T = g.T + 0.5
            L.execute("pump()")

    def logs():
        return [g.LOGS[i] for i in range(1, len(g.LOGS) + 1)]

    return L.eval, L.execute, tick, logs


# 1) The world is in config.lua, but its pak is not installed; the player stays outside it (the Facility, the portal room).
lua, ex, tick, logs = run("pak missing, player elsewhere", "PAK = false")
tick(4)
before = lua("LOOKUPS")
tick(40)                                   # 20 s of tracker rounds: ten 2 s flag checks
n = lua("LOOKUPS") - before
check("no loader lookups for a world that is not loaded (20 s of tracker rounds)", n == 0, "%d lookups" % n)
check("the tracker is running", any("tracker: watching" in l for l in logs()), [l for l in logs() if "tracker" in l])
check("no tracker errors", not any("tracker error" in l for l in logs()), [l for l in logs() if "error" in l])

# 2) The pak is installed and the world is loaded: the flag watch still sees the completion flag change.
lua, ex, tick, logs = run("pak installed, world loaded", "PAK = true")
ex("LOC.X, LOC.Y, LOC.Z = %d, %d, %d" % (ORIGIN[0] + 500, ORIGIN[1], ORIGIN[2] + 80))
tick(6)
check("the world is ready", lua("(function() for _, l in ipairs(LOGS) do if l:find('settings from its loader Blueprint') then return true end end return false end)()"),
      [l for l in logs() if "world" in l][:6])
tick(6)
ex("COMPLETED = true")
tick(6)
check("a loaded vignette world's completion is still logged", any("completed: portal sickness lifted for good" in l for l in logs()),
      [l for l in logs() if "vignette" in l])
ex("LOC.X, LOC.Y = -10000, 9000")         # back to the Facility: the world stays loaded and its flag is still watched
tick(4)
ex("COMPLETED = false")
tick(6)
check("its flag is still watched after the player leaves", any("completion flag cleared" in l for l in logs()), [l for l in logs() if "vignette" in l])
check("no tracker errors", not any("tracker error" in l for l in logs()), [l for l in logs() if "error" in l])

print("\n%d checks, %d passed, %d failed" % (len(results), sum(results), len(results) - sum(results)))
sys.exit(0 if all(results) else 1)
