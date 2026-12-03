# Runs the real mod/PortalMaterialLab/Scripts/main.lua against the lab's mock game and checks CRD-048's two new look-keys modes:
#   colours  ([ x6): the rings mode's 34 rings, each shot grey and then in the config editor's 7 preset colours (272 shots), each colour
#            at the hub's formula (the tint parameter's own grey level x the colour), named <ring>--<Colour> in stills.txt;
#   variants ([ x7): the Black Hole / Rift / Tiny survey on the nearest pad: SCROLL LOCK steps 7 candidates (SnowFlurry with only its
#            black hole, the black-hole sphere as our mesh, Rift's look, Rift's material on our plane, Tiny's look with a material of
#            ours in its window, a glow on our plane, the lightning sphere), . colours, , Tiny's window material, M / N size, O / P
#            height, PAUSE / [ put the pad back. Run 1 (LuciDin) added: Black Hole B black by default with colours, U = our mesh inside
#            out, Rift C (Rift's effects + our plane), Tiny D (Tiny's window with scenes on our plane). Existing keys only.
# CRD-050: Rift's crack is our own M_PortalHubLooks_Rift (white by default, the presets into Color) in the colours run, which is 304
#            shots; Shift + SCROLL LOCK after the test shot shoots only Rift's 8; without the pak the game's crack, uncoloured; Rift D
#            in the variants (our crack under Rift's effects, . colours, , and LEFT / RIGHT tune its settings).
import sys, os, re
sys.path.insert(0, os.path.join(os.environ.get("TEMP", ""), "pylib"))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "Cordona pylib"))
import lupa

S = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(S, "..", "..", "..")
LAB = os.path.join(ROOT, "mod", "PortalMaterialLab", "Scripts", "main.lua")
MOCK = re.search(r'MOCK = r"""(.*?)"""', open(os.path.join(S, "test_lab_assessment.py"), encoding="utf-8").read(), re.S).group(1)
LOOKS_MOCK = re.search(r'LOOKS = r"""(.*?)"""', open(os.path.join(S, "test_lab_looks.py"), encoding="utf-8").read(), re.S).group(1)
PADS = re.search(r'PADS = r"""(.*?)"""', open(os.path.join(S, "test_lab_scale_facing_tint.py"), encoding="utf-8").read(), re.S).group(1)
STILLS = re.search(r'STILLS = r"""(.*?)"""', open(os.path.join(S, "test_lab_stills.py"), encoding="utf-8").read(), re.S).group(1)
sys.path.insert(0, os.path.join(ROOT, "tools", "PortalHubConfig"))
sys.path.insert(0, os.path.join(ROOT, "tools", "dev"))
import hubdata
import make_previews

# A pad for the variants survey: the stills pad's effect plus SetEmitterEnable, SetVariableLinearColor / Material, SetRelativeScale3D,
# and MIDs that answer K2_GetScalarParameterValue too.
VA = r"""
local function ro(t) t.IsValid = t.IsValid or function() return true end
    return setmetatable({}, { __index = t, __newindex = function(_, k) error("the lab wrote " .. tostring(k)) end }) end
function va_pad(id, look, x)
    local cur = { look = look, s = { X = 1, Y = 1, Z = 1 } }
    local fx = setmetatable({}, { __index = function(_, k)
        if k == "RelativeLocation" then return { X = 0, Y = 0, Z = 158 } end
        if k == "RelativeScale3D" then return cur.s end
        if k == "RelativeRotation" then return { Pitch = 0, Yaw = 0, Roll = 0 } end
        local t = {
            K2_SetRelativeRotation = function(self, r) CALLS2[#CALLS2 + 1] = string.format("ownrot %d %d %d", r.Pitch, r.Yaw, r.Roll) end, IsValid = function() return true end, GetFName = function() return FName("NiagaraComponent") end,
            GetAddress = function() return id .. "_fx" end,
            GetAsset = function() return StaticFindObject("/Game/Particles/" .. cur.look .. "." .. cur.look) end,
            SetAsset = function(self, sys) cur.look = sys:GetFName():ToString(); CALLS2[#CALLS2 + 1] = "setasset " .. cur.look end,
            Activate = function() end,
            K2_SetRelativeLocation = function(self, l) CALLS2[#CALLS2 + 1] = string.format("ownloc %.1f", l.Z) end,
            SetRelativeScale3D = function(self, s) cur.s = { X = s.X, Y = s.Y, Z = s.Z }; CALLS2[#CALLS2 + 1] = string.format("ownscale %.3f %.3f %.3f", s.X, s.Y, s.Z) end,
            SetVisibility = function(self, v, kids) CALLS2[#CALLS2 + 1] = "ownvis " .. tostring(v) .. " " .. tostring(kids) end,
            SetEmitterEnable = function(self, n, on) CALLS2[#CALLS2 + 1] = "emitter " .. n:ToString() .. " " .. tostring(on) end,
            SetVariableLinearColor = function(self, n, c) CALLS2[#CALLS2 + 1] = string.format("uservar %s %.3f %.3f %.3f", n:ToString(), c.R, c.G, c.B) end,
            SetVariableMaterial = function(self, n, m) CALLS2[#CALLS2 + 1] = "varmat " .. n:ToString() .. " " .. m:GetFName():ToString() end }
        return t[k]
    end, __newindex = function(_, k) error("the lab wrote " .. tostring(k)) end })
    local base = getmetatable(sft_pad(id, look, x)).__index
    return ro({ GetFName = function() return FName("BP_Teleporter_ParentBP_C") end, MyTeleporterID = FName(id), ParticleLoop = fx,
        AddComponentByClass = base.AddComponentByClass,
        K2_GetActorLocation = function() return { X = x, Y = 0, Z = 0 } end,
        K2_GetActorRotation = function() return { Pitch = 0, Yaw = 90, Roll = 0 } end }), cur
end
local oldSFO_va = StaticFindObject
function StaticFindObject(path)
    local o = oldSFO_va(path)
    if o and path:find("SM_Sphere_", 1, true) then   -- the spheres answer GetBounds (a 1 m sphere at scale 1)
        local t = getmetatable(o) and getmetatable(o).__index or o
        if type(t) == "table" then t.GetBounds = function() return { BoxExtent = { X = 50, Y = 50, Z = 50 }, SphereRadius = 86.6 } end end
    end
    return o
end
local oldMid2 = new_mid
function new_mid(of)
    local m = getmetatable(oldMid2(of)).__index
    m.K2_GetScalarParameterValue = function(self, n) if n:ToString() == "ColorMultiplier" then return 1.0 end error("no such parameter") end
    return setmetatable({}, { __index = m, __newindex = function(_, k) error("the lab wrote " .. tostring(k)) end })
end
"""

results = []


def check(name, cond, detail=""):
    results.append((name, bool(cond)))
    print(("PASS  " if cond else "FAIL  ") + name + (("   -> " + str(detail)) if detail and not cond else ""))


def lab():
    L = lupa.LuaRuntime(unpack_returned_tuples=True)
    L.execute(MOCK)
    L.execute(open(LAB, encoding="utf-8").read())
    L.execute(LOOKS_MOCK)
    L.execute(PADS)
    L.execute(STILLS)
    L.execute(VA)
    return L


def logs(L):
    g = L.globals()
    return [g.LOGS[i] for i in range(1, len(g.LOGS) + 1)]


def calls(L):
    g = L.globals()
    return [g.CALLS2[i] for i in range(1, len(g.CALLS2) + 1)]


def notes(L):
    g = L.globals()
    return [g.NOTES[i] for i in range(1, len(g.NOTES) + 1)]


def has(L, text):
    return any(text in line for line in logs(L))


def press(L, key):
    L.execute("KEYS['%s'](); pump()" % key)


def drain(L, ticks=2000):
    for _ in range(ticks):
        if L.eval("#DELAYED") == 0:
            return
        L.execute("pump()")


def mode(L, n):
    for _ in range(n):
        press(L, "OEM_FOUR")


src = open(LAB, encoding="utf-8").read()
vblock = src[src.index("-- Variants survey (CRD-048"):src.index('RegisterKeyBind(Key.O, ')]

print("=== code rules")
check("no new key bind (existing lab keys through the modes)", "RegisterKeyBind" not in vblock)
check("no main-chunk local in the variants block", not re.search(r"^local ", vblock, re.M))
check("no bare ExecuteWithDelay added", src.count("ExecuteWithDelay(") == 1)
check("modes: ... stills, rings, colours, variants, sizes", re.search(r'^LK\.MODES = \{ "overlay", "own", "tint", "mesh", "stills", "rings", "colours", "variants", "sizes", "effects" \}', src, re.M))
presets = re.findall(r'\{ "(\w+)", 0x(\w\w), 0x(\w\w), 0x(\w\w) \}', re.search(r"^LK\.ST_PRESETS = \{(.*?)\n\S", src, re.S | re.M).group(1))
check("the 7 presets are the editor's LIGHT_PRESETS (names and colours, in order)",
      [(n, "#" + r + g + b) for n, r, g, b in presets] == [(n, h.upper()) for n, h in hubdata.LIGHT_PRESETS], presets)
check("SM_Sphere_BlackHole + M_BlackHole_SnowPortal, SnowFlurry's cooked black hole", '"/Game/Particles/Materials/SM_Sphere_BlackHole.SM_Sphere_BlackHole"' in vblock
      and 'mat = "M_BlackHole_SnowPortal"' in vblock)
check("Black Hole A switches off every SnowFlurry part but Blackhole (the editor's part list)",
      set(re.search(r'off = \{ ([^}]*) \}', vblock).group(1).replace('"', "").replace(" ", "").split(",")) == set(hubdata.DESIGN_PARTS["Niagara_Portal_SnowFlurry"]) - {"Blackhole"})

colour_keys = make_previews.colour_keys()
check("the colours run's names are make_previews.py's: 34 rings x 8, then Black Hole, Lightning Sphere, Tiny and Rift x 8 (304)",
      len(colour_keys) == 304 and colour_keys[272:274] == ["BlackHole", "BlackHole--Red"] and colour_keys[-8] == "Rift" and colour_keys[-1] == "Rift--Violet"
      and colour_keys[-9] == "Tiny--Violet")

print("=== colours mode: 34 rings x (grey + 7 presets), then the 4 portal types")
L = lab()
L.execute("PADS = { (st_pad('hub_B1', 'Niagara_Portal', 100)) }")
mode(L, 6)
check("[ x6 = colours mode, logged", has(L, "LOOK KEYS MODE ([): colours"))
press(L, "SCROLL_LOCK")
check("step 1 says colours mode, camera from 439 cm / -20 cm", has(L, "STILLS step 1/3 (SCROLL LOCK in colours mode)") and calls(L)[-1] == "spawn CameraActor 100 439 138 yaw 270", calls(L))
press(L, "SCROLL_LOCK"); press(L, "SCROLL_LOCK")
check("test shot says 304 shots", has(L, "shoot all 304 shots: the rings grey and in the 7 preset colours, then the 4 portal types"))
n = len(calls(L))
press(L, "SCROLL_LOCK")
drain(L)
c = calls(L)[n:]
check("304 shots", c.count("console shot") == 304, c.count("console shot"))
names = [x.split("\t")[2] for x in notes(L) if x.startswith("shot\t") and x.split("\t")[2] != "test"]
check("stills.txt: each ring grey, then <ring>--Red ... --Violet, rings in make_previews.py's order, then the types", names == colour_keys, names[:9] + names[-3:])
check("the run line says colours", any(x.startswith("run\t") and x.endswith("\thub_B1\t304\tcolours") for x in notes(L)), [x for x in notes(L) if x.startswith("run")])
i = next(k for k, x in enumerate(c) if x == "mmat 0 MID_MI_GeoArch_Con")
first = [x for x in c[i:i + 6] if x.startswith("vec ")]
check("grey first: Friendly White's grey levels x 1", first[:3] == ["vec PortalCenterColor 0.109 0.109 0.109", "vec PortalCenterColor2 1.000 1.000 1.000",
                                                                    "vec PortalEdge 4.836 4.836 4.836"], first)
j = c.index("mmat 0 MID_MI_GeoArch_Con", i + 1)
red = [x for x in c[j:j + 6] if x.startswith("vec ")]
check("then Red: grey level x (255, 32, 32) / 255, as the hub draws tint { 1, 0.125, 0.125 }",
      red[:2] == ["vec PortalCenterColor 0.109 0.014 0.014", "vec PortalCenterColor2 1.000 0.125 0.125"], red)
check("each colour shot logged with its colour", has(L, "STILL 2/304: Geo_Arch_Con--Red (geo, 1.00 x 2.00 m, Red: PortalCenterColor 0.109"))
t0 = next(k for k, x in enumerate(c) if x == "mesh SM_Sphere_BlackHole")
bh = c[t0:t0 + 8]
check("Black Hole: the sphere unturned, its material, 2 m (scale 200 / 436.1), black by default", "mrot 0 0 0" in bh and "mmat 0 MID_M_BlackHole_SnowPortal" in bh
      and "mscale 0.459 0.459 0.459" in bh and "vec InnerColor 0.000 0.000 0.000" in bh, bh)
check("... then in Red", has(L, "BlackHole--Red (type, 2.00 m across, Red 1.000, 0.125, 0.125)"))
f0 = c.index("mmat 0 MID_M_Portal_Friendly_White")
check("a game ring in the colours run at its measured starting size, as the hub draws it (plane = 1.44 x 1.60 m / fill 0.56)",
      "mscale 2.571 2.857 1.000" in c[f0:f0 + 6], c[f0:f0 + 6])
d0 = c.index("mmat 0 MID_M_WorldPortal_Warehouse")
check("... the Mall door at half the game's size, 1.54 x 1.84 m (plane / 0.79)", "mscale 1.949 2.329 1.000" in c[d0:d0 + 6], c[d0:d0 + 6])
src_seen = dict((m.group(1), (float(m.group(2)), float(m.group(3)), float(m.group(4)))) for m in
                re.finditer(r"(M_\w+) = \{ ([\d.]+), ([\d.]+), ([\d.]+) \}", src[src.index("LK.ST_RING_SEEN = {"):src.index("LK.st_mode_label")]))
check("the lab's sizes and fills are the editor's (and so the hub's)", src_seen == {k: (w, h, hubdata.GAME_RING_FILL[k]) for k, (w, h) in hubdata.GAME_RING_SIZE.items()},
      src_seen)
check("Lightning Sphere at Opacity 0.5 (LuciDin's in-game test)", "scalar Opacity 0.500" in c[c.index("mesh SM_Sphere_Lightning"):])
check("Tiny: the glow on the plane again as square C, 0.6 m", c[c.index("mmat 0 MID_M_Sprite") - 3:c.index("mmat 0 MID_M_Sprite")] == ["mesh Plane", "mrot 0 90 90", "kml M_Sprite"]
      and "mscale 0.600 0.600 1.000" in c)
r0 = c.index("mmat 0 MID_M_PortalHubLooks_Rift")
check("Rift last (CRD-050): our own crack on the plane, white by default, Rift's look on the pad and shown",
      "setasset Niagara_Portal_Rift" in c[r0:] and "ownvis true false" in c[r0:] and "vec Color 1.000 1.000 1.000" in c[r0:r0 + 6]
      and "mmat 0 MID_M_Portal_Rift" not in c
      and has(L, "STILL 297/304: Rift (type, 2.00 x 2.00 m, default 1.000, 1.000, 1.000, Niagara_Portal_Rift with its rift part off)"), c[r0:r0 + 6])
check("... then in the 7 presets, each into its Color", has(L, "STILL 298/304: Rift--Red (type, 2.00 x 2.00 m, Red 1.000, 0.125, 0.125")
      and has(L, "STILL 304/304: Rift--Violet (type") and "vec Color 1.000 0.125 0.125" in c[r0:])
check("our crack's first load named before it runs", has(L, "first load of our own Rift crack next: /Game/Mods/PortalHubLooks/Materials/M_PortalHubLooks_Rift"))
check("end logged, camera removed", has(L, "STILLS END (run finished: 304 designs") and calls(L)[-1] == "camdestroy", calls(L)[-3:])

print("=== colours mode, Shift + SCROLL LOCK after the test shot: only Rift's 8 (CRD-050)")
L = lab()
L.execute("PADS = { (st_pad('hub_B1', 'Niagara_Portal', 100)) }")
mode(L, 6)
L.execute("KEYS['SCROLL_LOCK+SHIFT'](); pump()")
check("before the test shot it only says what it does (no camera)", has(L, "after the test shot (SCROLL LOCK x3 first) it shoots only Rift's 8")
      and not any(x.startswith("spawn CameraActor") for x in calls(L)))
press(L, "SCROLL_LOCK"); press(L, "SCROLL_LOCK"); press(L, "SCROLL_LOCK")
check("the test shot names the Rift-only run too", has(L, "or Shift + SCROLL LOCK: only Rift's 8 shots"))
n = len(calls(L))
L.execute("KEYS['SCROLL_LOCK+SHIFT'](); KEYS['SCROLL_LOCK'](); pump()")   # UE4SS fires the plain bind with the Shift one
drain(L)
c = calls(L)[n:]
names = [x.split("\t")[2] for x in notes(L) if x.startswith("shot\t") and x.split("\t")[2] != "test"]
check("8 shots, Rift and Rift--Red ... --Violet, the plain press gathered (one run, not the whole 304)",
      names == colour_keys[-8:] and c.count("console shot") == 8 and sum(x.startswith("run\t") for x in notes(L)) == 1, names)
check("the run line says colours (make_previews.py crops it like the colours run) with 8 shots", any(x.endswith("\thub_B1\t8\tcolours") for x in notes(L)),
      [x for x in notes(L) if x.startswith("run")])
check("logged as the Rift-only run, ended", has(L, "STILLS (Shift + SCROLL LOCK in colours mode): only Rift's shots") and has(L, "STILLS END (run finished: 8 designs"))

print("=== rings mode, Shift + SCROLL LOCK after the test shot: nothing starts (LuciDin, 26 Nov: it started the rings run)")
L = lab()
L.execute("PADS = { (st_pad('hub_B1', 'Niagara_Portal', 100)) }")
mode(L, 5)
check("[ x5 = rings mode", has(L, "LOOK KEYS MODE ([): rings"))
press(L, "SCROLL_LOCK"); press(L, "SCROLL_LOCK"); press(L, "SCROLL_LOCK")
n = len(calls(L))
L.execute("KEYS['SCROLL_LOCK+SHIFT'](); KEYS['SCROLL_LOCK'](); pump()")   # UE4SS fires the plain bind with the Shift one
drain(L)
check("no run, no shot, the plain press held back; the log and screen say colours mode only", calls(L)[n:].count("console shot") == 0
      and not any(x.startswith("run\t") for x in notes(L)) and has(L, "the Rift-only run is in colours mode; this is rings mode, so nothing was started"), calls(L)[n:])
n = len(calls(L))
press(L, "SCROLL_LOCK")
drain(L)
check("SCROLL LOCK alone then starts the rings run as before (34 shots)", calls(L)[n:].count("console shot") == 34, calls(L)[n:].count("console shot"))
L = lab()
L.execute("PADS = { (st_pad('hub_B1', 'Niagara_Portal', 100)) }")
mode(L, 6)
L.execute("KEYS['SCROLL_LOCK+SHIFT'](); KEYS['SCROLL_LOCK'](); pump()")
drain(L)
check("colours mode before the camera: Shift + SCROLL LOCK places nothing", not any(x.startswith("spawn CameraActor") for x in calls(L))
      and has(L, "after the test shot (SCROLL LOCK x3 first) it shoots only Rift's 8; nothing was started"))

print("=== colours mode without the pak: Rift shows the game's crack, uncoloured (CRD-050)")
L = lab()
L.execute("""
local oldSFO3 = StaticFindObject
function StaticFindObject(path)
    if path == "/Script/AssetRegistry.Default__AssetRegistryHelpers" then
        return { IsValid = function() return true end, GetFName = function() return FName("Default__AssetRegistryHelpers") end,
            GetAsset = function(self, d) CALLS2[#CALLS2 + 1] = "getasset " .. d.AssetName:ToString() end }
    end
    if path:find("^/Game/Mods/PortalHubLooks/") then return nil end
    return oldSFO3(path)
end
function LoadAsset(p) if p:find("PortalHubLooks") then error("asset not found in the asset registry") end end
""")
L.execute("PADS = { (st_pad('hub_B1', 'Niagara_Portal', 100)) }")
mode(L, 6)
press(L, "SCROLL_LOCK"); press(L, "SCROLL_LOCK"); press(L, "SCROLL_LOCK")
n = len(calls(L))
L.execute("KEYS['SCROLL_LOCK+SHIFT'](); KEYS['SCROLL_LOCK'](); pump()")
drain(L)
c = calls(L)[n:]
check("the game's M_Portal_Rift instead, no Color set, noted", "mmat 0 MID_M_Portal_Rift" in c and not any(x.startswith("vec Color") for x in c)
      and has(L, "our crack not found (is PortalHubLooks_P in") and has(L, "Rift (type, 2.00 x 2.00 m, the game's M_Portal_Rift (no pak), no colour"), c[:8])
press(L, "OEM_FOUR")
check("[ from colours = variants", has(L, "LOOK KEYS MODE ([): variants"))
L = lab()
L.execute("PADS = { (st_pad('hub_B1', 'Niagara_Portal', 100)) }")
mode(L, 6)
press(L, "SCROLL_LOCK"); press(L, "SCROLL_LOCK")
press(L, "OEM_FOUR")
check("[ out of colours mode ends it", calls(L)[-2:] == ["view Player", "camdestroy"] and has(L, "STILLS END ([)"), calls(L))

print("=== variants mode: before a candidate")
L = lab()
L.execute("PADS = { (va_pad('hub_B1', 'Niagara_Portal', 100)) }")
mode(L, 7)
check("[ x7 = variants mode, logged with its keys", has(L, "LOOK KEYS MODE ([): variants: Black Hole / Rift / Tiny survey"))
for k in ("OEM_PERIOD", "OEM_COMMA", "M", "O"):
    press(L, k)
check(". , M O before SCROLL LOCK: ask for SCROLL LOCK, no call", calls(L) == [] and has(L, "variants colour: SCROLL LOCK first"), calls(L))
press(L, "PAUSE")
check("PAUSE with nothing on: nothing to end", has(L, "variants (PAUSE): nothing to end") and calls(L) == [])

print("=== 1 Black Hole A: SnowFlurry, only its Blackhole part")
press(L, "SCROLL_LOCK")
c = calls(L)
check("SnowFlurry on, then its 5 other parts off, then at its height (no sheet next to the mock lab: the pad's own 158 cm)",
      c == ["setasset Niagara_Portal_SnowFlurry", "emitter smoke false", "emitter snowflakes false", "emitter SnowParticle01 false",
            "emitter SnowParticle02 false", "emitter Swirl false", "ownloc 158.0"], c)
check("each part's switch-off named before its first run", has(L, "untried native call next: NiagaraComponent:SetEmitterEnable('Swirl', false) on this pad's Niagara_Portal_SnowFlurry"))
check("logged with the pad's start", has(L, "VARIANTS on pad hub_B1 (Niagara_Portal): effect at 0.0, 0.0, 158.0, scale 1.00") and has(L, "VARIANT 1/9 (SCROLL LOCK): Black Hole A"))
n = len(calls(L))
press(L, "OEM_PERIOD")
check(". on Black Hole A: no colour, no call", calls(L)[n:] == [] and has(L, "Black Hole A takes no colour"))
L.execute("KEYS['M'](); pump()")
check("M: SnowFlurry's effect x1.1, named first", calls(L)[-1] == "ownscale 1.100 1.100 1.100" and
      has(L, "untried native call next: SceneComponent:SetRelativeScale3D on this pad's Niagara_Portal_SnowFlurry"), calls(L)[-1])
L.execute("KEYS['O'](); pump()")
check("O: 10 cm up", calls(L)[-1] == "ownloc 168.0", calls(L)[-1])

print("=== 2 Black Hole B: the sphere as our mesh")
n = len(calls(L))
press(L, "SCROLL_LOCK")
c = calls(L)[n:]
check("the look before put back first (asset, scale, place)", c[:3] == ["setasset Niagara_Portal", "ownscale 1.000 1.000 1.000", "ownloc 158.0"], c[:4])
check("then our mesh: collision off before the shape, the sphere, its material, at the effect's place, unturned, size 1",
      c[3:11] == ["addcomp StaticMeshComponent false false W=1", "collision 0", "mesh SM_Sphere_BlackHole", "kml M_BlackHole_SnowPortal",
                  "mmat 0 MID_M_BlackHole_SnowPortal", "mloc 0.0 0.0 158.0", "mrot 0 0 0", "mscale 1.000 1.000 1.000"], c[3:12])
check("and the pad's own look hidden", "ownvis false false" in c, c)
check("Black Hole B starts completely black (LuciDin): InnerColor and OuterColor 0, 0, 0", c[-2:] == ["vec InnerColor 0.000 0.000 0.000", "vec OuterColor 0.000 0.000 0.000"], c[-3:])
n = len(calls(L))
press(L, "OEM_PERIOD")
check(". on Black Hole B: Red into both colours", calls(L)[n:] == ["vec InnerColor 1.000 0.125 0.125", "vec OuterColor 1.000 0.125 0.125"], calls(L)[n:])
for _ in range(7):
    press(L, "OEM_PERIOD")
check("... after Violet: the material's own colours (read when it went on; unreadable in the mock = white)", calls(L)[-2:] == ["vec InnerColor 1.000 1.000 1.000", "vec OuterColor 1.000 1.000 1.000"]
      and has(L, "the material's own colours"), calls(L)[-2:])
press(L, "OEM_PERIOD")
check("... then black again", calls(L)[-2:] == ["vec InnerColor 0.000 0.000 0.000", "vec OuterColor 0.000 0.000 0.000"], calls(L)[-2:])
press(L, "U")
check("U: our mesh mirrored (inside out), logged", calls(L)[-1] == "mscale -1.000 1.000 1.000" and has(L, "VARIANT INSIDE OUT (U): Black Hole B"), calls(L)[-1])
L.execute("KEYS['M'](); pump()")
check("M keeps the mirror", calls(L)[-1] == "mscale -1.100 1.100 1.100", calls(L)[-1])
press(L, "U")
L.execute("KEYS['N'](); pump()")
check("the new mesh and material named before they load", has(L, "untried native call next: first load of /Game/Particles/Materials/SM_Sphere_BlackHole.SM_Sphere_BlackHole")
      and has(L, "untried native call next: first load of the game material M_BlackHole_SnowPortal"))
L.execute("KEYS['N+SHIFT'](); KEYS['N'](); pump()")
check("Shift + N (plain N too): our mesh /1.01 only", calls(L)[-1] == "mscale 0.990 0.990 0.990", calls(L)[-1])
L.execute("KEYS['P'](); pump()")
check("P: our mesh 10 cm down", calls(L)[-1] == "mloc 0.0 0.0 148.0", calls(L)[-1])

print("=== 3 Rift A: the look, User.Color")
n = len(calls(L))
press(L, "SCROLL_LOCK")
c = calls(L)[n:]
check("our mesh removed, own look shown, Rift on at 158 cm", c[0] == "mdestroy" and "ownvis true false" in c and c[-2:] == ["setasset Niagara_Portal_Rift", "ownloc 158.0"], c)
press(L, "OEM_PERIOD")
check(". = Red into User.Color (x6, as October's try)", calls(L)[-1] == "uservar User.Color 6.000 0.753 0.753", calls(L)[-1])
for _ in range(7):
    press(L, "OEM_PERIOD")
check("... Violet, then back to grey (white 1, 1, 1)", calls(L)[-2] == "uservar User.Color 3.765 1.129 6.000" and calls(L)[-1] == "uservar User.Color 1.000 1.000 1.000", calls(L)[-2:])

print("=== 4 Rift B: M_Portal_Rift on our plane")
n = len(calls(L))
press(L, "SCROLL_LOCK")
c = calls(L)[n:]
check("plane as square C, M_Portal_Rift, 2 x 2 m", "mesh Plane" in c and "mmat 0 MID_M_Portal_Rift" in c and "mrot 0 90 90" in c and "mscale 2.000 2.000 1.000" in c, c)
check("ColorMultiplier read both ways and logged (scalar read named first)", has(L, "ColorMultiplier reads: vector none, scalar 1.0") and
      has(L, "untried native call next: MaterialInstanceDynamic:K2_GetScalarParameterValue (read only)"))
press(L, "OEM_PERIOD")
check(". = Red into ColorMultiplier", calls(L)[-1] == "vec ColorMultiplier 1.000 0.125 0.125", calls(L)[-1])
L.execute("KEYS['M'](); pump()")
check("M: the plane x1.1 on its own size", calls(L)[-1] == "mscale 2.200 2.200 1.100", calls(L)[-1])

print("=== 5 Tiny A: the look, a material of ours in its window")
press(L, "SCROLL_LOCK")
check("Tiny on", calls(L)[-2] == "setasset Niagara_Portal_Tiny", calls(L)[-3:])
n = len(calls(L))
press(L, "OEM_PERIOD")
check(". before , : asks for a material first, no call", calls(L)[n:] == [] and has(L, ", first: a material of ours in Tiny's window"))
press(L, "OEM_COMMA")
check(", = its own M_WorldPortal as an instance in User.PortalTexture, named first", calls(L)[-1] == "varmat User.PortalTexture MID_M_WorldPortal" and
      has(L, "untried native call next: NiagaraComponent:SetVariableMaterial('User.PortalTexture') on Tiny"), calls(L)[-1])
press(L, "OEM_COMMA")
check(", again = M_Sprite", calls(L)[-1] == "varmat User.PortalTexture MID_M_Sprite", calls(L)[-1])
n = len(calls(L))
press(L, "OEM_PERIOD")
check(". = Red on that instance (Color, and the ring colours a ring material would take)", "vec Color 1.000 0.125 0.125" in calls(L)[n:], calls(L)[n:])

print("=== 6 Tiny B and 7 Tiny C")
press(L, "SCROLL_LOCK")
c = calls(L)
check("6: a glow (M_Sprite) on the plane, 0.6 m", "mmat 0 MID_M_Sprite" in c and "mscale 0.600 0.600 1.000" in c)
press(L, "OEM_PERIOD")
check("6: . = Red into Color", calls(L)[-1] == "vec Color 1.000 0.125 0.125", calls(L)[-1])
n = len(calls(L))
press(L, "SCROLL_LOCK")
c = calls(L)[n:]
check("7: the lightning sphere, its material, 0.5 m, named before loading", "mesh SM_Sphere_Lightning" in c and "mmat 0 MID_M_Lightning_Sphere" in c and
      "mscale 0.500 0.500 0.500" in c and has(L, "untried native call next: first load of the game material M_Lightning_Sphere"), c)
n = len(calls(L))
press(L, "OEM_PERIOD")
check("7: . = Red into ShockColor and OutlineColor", calls(L)[n:] == ["vec ShockColor 1.000 0.125 0.125", "vec OutlineColor 1.000 0.125 0.125"], calls(L)[n:])
press(L, "U")
check("7: U turns the lightning sphere inside out (it drew inside-out in run 1)", calls(L)[-1] == "mscale -0.500 0.500 0.500", calls(L)[-1])
print("=== 7: the lightning sphere's own settings (LuciDin, run 3: try them first)")
n = len(calls(L))
L.execute("KEYS['RIGHT_ARROW'](); pump()")
check("RIGHT before , : asks for a setting first, no call", calls(L)[n:] == [] and has(L, ", on Tiny C or Rift D first"))
press(L, "OEM_COMMA")
check(", = Fresnel_ExponentIn picked, its value read and logged", has(L, "LEFT / RIGHT now change Fresnel_ExponentIn (reads"))
L.execute("KEYS['RIGHT_ARROW'](); pump()")
check("RIGHT from 0: 0.1", calls(L)[-1] == "scalar Fresnel_ExponentIn 0.100", calls(L)[-1])
L.execute("KEYS['RIGHT_ARROW'](); pump()")
check("RIGHT: x 1.5", calls(L)[-1] == "scalar Fresnel_ExponentIn 0.150", calls(L)[-1])
L.execute("KEYS['LEFT_ARROW'](); pump()")
check("LEFT: / 1.5", calls(L)[-1] == "scalar Fresnel_ExponentIn 0.100", calls(L)[-1])
press(L, "OEM_COMMA"); press(L, "OEM_COMMA")
for _ in range(9):
    L.execute("KEYS['RIGHT_ARROW'](); pump()")
check("Opacity stays inside 0-1", calls(L)[-1] == "scalar Opacity 1.000", calls(L)[-1])
press(L, "OEM_COMMA")
check(", steps on to Zaps_Speed", has(L, "now change Zaps_Speed"))
n = len(calls(L))
press(L, "OEM_SLASH" if False else "OEM_TWO")
check("/ measures the sphere (StaticMesh GetBounds, read only, named first): size at scale 1 and as shown",
      has(L, "VARIANT MEASURE (/): Tiny C: the lightning sphere as our mesh: SM_Sphere_Lightning at scale 1 is 100.0 x 100.0 x 100.0 cm")
      and has(L, "50.0 cm across") and has(L, "untried native call next: StaticMesh:GetBounds on /Game/Particles/Materials/SM_Sphere_Lightning"), [x for x in logs(L) if "MEASURE" in x])

print("=== 8 Rift C: Rift's effects + our plane (LuciDin, run 1; his pick)")
n = len(calls(L))
press(L, "SCROLL_LOCK")
c = calls(L)[n:]
check("Rift on, only its rift part off, then M_Portal_Rift on our plane at the look's height; the look stays visible",
      "setasset Niagara_Portal_Rift" in c and "emitter rift false" in c and not any(x.startswith("emitter ") and x != "emitter rift false" for x in c)
      and "mmat 0 MID_M_Portal_Rift" in c and "mloc 0.0 0.0 158.0" in c and "ownvis false false" not in c, c)
check("the rift part's switch-off named first", has(L, "untried native call next: NiagaraComponent:SetEmitterEnable('rift', false) on this pad's Niagara_Portal_Rift"))
n = len(calls(L))
press(L, "OEM_PERIOD")
check(". = Red on the plane's ColorMultiplier and the look's User.Color", calls(L)[n:] == ["vec ColorMultiplier 1.000 0.125 0.125", "uservar User.Color 6.000 0.753 0.753"], calls(L)[n:])
L.execute("KEYS['M'](); pump()")
check("M scales the plane, not the effects", calls(L)[-1] == "mscale 2.200 2.200 1.100" and not any(x.startswith("ownscale") for x in calls(L)[n:]), calls(L)[-1])
L.execute("KEYS['O'](); pump()")
check("O moves the effects and the plane together", calls(L)[-2:] == ["ownloc 168.0", "mloc 0.0 0.0 168.0"], calls(L)[-2:])
check("dropped after runs 2-3: Tiny D, Tiny E, the Salem / Shadowgate routes, Garden / Torii",
      not any(k in vblock.split("LK.VARIANTS = {")[1].split("LK.VA_FACE_MS")[0] for k in ("tiny_window", "tiny_bundle", "salem_mhe", "shadowgate_mhe", "garden_look", "torii_look")))

print("=== I: face me, sideways only, every 100 ms on the game thread")
check("the face-me step is 100 ms", "LK.VA_FACE_MS = 100" in src)
press(L, "I")
check("I on Rift C's plane: square C turned by the angle to the player (pad yaw 90 at x 100, player at 0: 90 degrees) -> yaw 180",
      calls(L)[-1] == "mrot 0 180 90" and has(L, "VARIANT FACE ME (I): Rift C") and has(L, "you are at 90 degrees from its front"), calls(L)[-1])
L.execute("LPAWN_X = 100; pump()")
check("I in variants mode runs only face-me: I is bound once, and no axis switch (overlay / own / mesh) is logged",
      len(re.findall(r"Key\.I\b", src)) == 1 and not any("AXIS (I)" in x or "OVERLAY FIT (I)" in x for x in logs(L)))
check("next step follows the player (now straight out of the pad's side: -90 -> yaw 0)", calls(L)[-1] == "mrot 0 0 90", calls(L)[-1])
check("the turn goes on through the game-thread delay helper (one pending step)", L.eval("#DELAYED") == 1)
press(L, "I")
L.execute("pump(); pump()")
check("I again: stops, the plane back to square C, no more steps", calls(L)[-1] == "mrot 0 90 90" and L.eval("#DELAYED") == 0 and has(L, "FACE ME (I): stopped"), calls(L)[-2:])
L.execute("LPAWN_X = 0")

print("=== 9 Rift D: Rift's effects + our own crack (CRD-050)")
n = len(calls(L))
press(L, "SCROLL_LOCK")
c = calls(L)[n:]
check("Rift on, only its rift part off, our crack (M_PortalHubLooks_Rift) on our plane as square C at the look's height, white; look visible",
      "setasset Niagara_Portal_Rift" in c and "emitter rift false" in c and "mmat 0 MID_M_PortalHubLooks_Rift" in c and "mloc 0.0 0.0 158.0" in c
      and "mrot 0 90 90" in c and c[-1] == "vec Color 1.000 1.000 1.000" and "ownvis false false" not in c and has(L, "VARIANT 9/9 (SCROLL LOCK): Rift D"), c)
check("its first load named before it runs", has(L, "untried native call next: first load of our own Rift crack /Game/Mods/PortalHubLooks/Materials/M_PortalHubLooks_Rift"))
n = len(calls(L))
press(L, "OEM_PERIOD")
check(". = Red into its Color only (no User.Color, no ColorMultiplier)", calls(L)[n:] == ["vec Color 1.000 0.125 0.125"], calls(L)[n:])
for _ in range(7):
    press(L, "OEM_PERIOD")
check("... Violet, then white again", calls(L)[-2] == "vec Color 0.627 0.188 1.000" and calls(L)[-1] == "vec Color 1.000 1.000 1.000", calls(L)[-2:])
press(L, "OEM_COMMA")
check(", picks Glow first (read and logged)", has(L, "VARIANT SETTING (,): Rift D") and has(L, "now change Glow"))
n = len(calls(L))
L.execute("KEYS['RIGHT_ARROW'](); pump()")
check("RIGHT changes Glow (unreadable in the mock: 0 -> 0.1)", calls(L)[n:] == ["scalar Glow 0.100"], calls(L)[n:])
press(L, "OEM_COMMA"); press(L, "OEM_COMMA")
for _ in range(9):
    L.execute("KEYS['RIGHT_ARROW'](); pump()")
check("CoreWhite stays inside 0-1", calls(L)[-1] == "scalar CoreWhite 1.000", calls(L)[-1])
n = len(calls(L))
press(L, "SCROLL_LOCK")
check("SCROLL LOCK after 9 = 1 again, new assets not named twice", has(L, "VARIANT 1/9") and calls(L)[n] == "mdestroy" and
      sum("first load of the game material M_BlackHole_SnowPortal" in x for x in logs(L)) == 1, calls(L)[n:n + 3])
press(L, "I")
check("I on a game look (Black Hole A): the look itself turns by the angle", calls(L)[-1] == "ownrot 0 90 0", calls(L)[-1])
n = len(calls(L))
press(L, "SCROLL_LOCK")
c = calls(L)[n:]
check("the switch stopped the turn and put the look's turn back first", c[0] == "ownrot 0 0 0", c)
L.execute("pump(); pump()")
check("... and no turn step runs after the switch", not any(x.startswith("ownrot 0 9") for x in calls(L)[n + len(c):]), calls(L)[n + len(c):])
press(L, "I")
check("I on a sphere (Black Hole B): no turning needed", has(L, "is a sphere: it looks the same from every side"))
for _ in range(8):
    press(L, "SCROLL_LOCK")
n = len(calls(L))
press(L, "PAUSE")
c = calls(L)[n:]
check("PAUSE: own look, scale and place back, logged", c == ["setasset Niagara_Portal", "ownscale 1.000 1.000 1.000", "ownloc 158.0"] and
      has(L, "VARIANTS END (PAUSE): own look back (Niagara_Portal): true"), c)
press(L, "SCROLL_LOCK")
check("SCROLL LOCK after PAUSE starts again at 1", sum("VARIANT 1/9" in x for x in logs(L)) == 4)
n = len(calls(L))
press(L, "OEM_FOUR")
check("[ out of variants ends it (own look back)", calls(L)[n:][:1] == ["setasset Niagara_Portal"] and has(L, "VARIANTS END ([)"), calls(L)[n:])

print("=== sizes mode: each game look's ring alone, then that ring on our plane (LuciDin: the game's own dimensions)")
L = lab()
L.execute("PADS = { (st_pad('hub_B1', 'Niagara_Portal', 100)) }")
mode(L, 8)
check("[ x8 = sizes mode, logged", has(L, "LOOK KEYS MODE ([): sizes"))
press(L, "SCROLL_LOCK")
check("the rings' framing: camera from 439 cm / -20 cm", calls(L)[-1] == "spawn CameraActor 100 439 138 yaw 270", calls(L))
press(L, "SCROLL_LOCK"); press(L, "SCROLL_LOCK")
check("test shot says 19 shots", has(L, "shoot all 19 shots: each game look's ring alone, then that ring on our plane"))
n = len(calls(L))
press(L, "SCROLL_LOCK")
drain(L)
c = calls(L)[n:]
names = [x.split("\t")[2] for x in notes(L) if x.startswith("shot\t") and x.split("\t")[2] != "test"]
rings_mp = [n_ for n_, _, _, _ in hubdata.GAME_RINGS]
check("19 shots: each look then its ring (Shadowgate Blue after Shadowgate), the Designer's 10 game rings all measured",
      len(names) == 19 and names[:2] == ["size_look:Niagara_Portal_Friendly_White", "size_ring:M_Portal_Friendly_White"]
      and sorted(x[10:] for x in names if x.startswith("size_ring:")) == sorted(rings_mp) and c.count("console shot") == 19, names)
check("the run line says sizes", any(x.endswith("\t19\tsizes") for x in notes(L)))
g0 = c.index("setasset Niagara_Portal_Garden")
check("the look at the effect's place (not its sheet height), the plane untinted",
      "ownloc 158.0" in c[g0:g0 + 3] and not any(x.startswith("vec ") for x in c), c[g0:g0 + 3])
check("logged with the parts switched off", has(L, "size_look:Niagara_Portal_Garden (look_ring, only its ring on (sparks, Vine1"))
press(L, "OEM_FOUR")
check("[ from sizes = effects (CRD-055)", has(L, "LOOK KEYS MODE ([): effects"))
press(L, "OEM_FOUR")
check("[ from effects = overlay again", has(L, "LOOK KEYS MODE ([): overlay"))

print("=== no pad within 15 m: the stills' stand-in pad")
L = lab()
L.execute("PADS = {}")
mode(L, 7)
press(L, "SCROLL_LOCK")
c = calls(L)
check("a stand-in pad spawned first, then the candidate on it", c and c[0].startswith("spawn pad") and "setasset Niagara_Portal_SnowFlurry" in c, c[:3])
press(L, "PAUSE")
check("PAUSE removes the stand-in pad too", "standin destroy" in calls(L) and has(L, "stand-in pad removed: true"), calls(L)[-3:])

print()
failed = [n for n, ok in results if not ok]
print("%d checks, %d failed" % (len(results), len(failed)))
sys.exit(1 if failed else 0)
