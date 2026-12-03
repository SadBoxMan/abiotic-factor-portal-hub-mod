# Runs the real mod/PortalMaterialLab/Scripts/main.lua against the lab's mock game (test_lab_assessment.py's mock plus test_lab_looks.py's
# look mocks) and checks CRD-055's effects mode: [ -> effects; L / Shift + L put one effect of a game look on the nearest pad (a Designer
# portal: its effect component hidden), every other part of that look off, with CRD-039's overlay calls only; O / P / M / N fit it; after the
# last effect, off. Also: the parts table matches the editor's DESIGN_PARTS, every non-ring part of those looks is offered, ring parts are
# always off, overlay mode is unchanged, nothing is written to a game object, keys bound as expected. U / Shift + U (after run 1): the
# effect's facing / alignment written on its own renderers, the next U restarts it and switches its other parts off again.
# Run:  python tools\dev\tests\test_lab_effects.py
import os
import re
import sys

sys.path.insert(0, os.path.join(os.environ.get("TEMP", ""), "pylib"))   # lupa fallback (pip install --target %TEMP%\pylib lupa)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "Cordona pylib"))   # lupa: <repo parent>\Cordona pylib first
import lupa  # noqa: E402

S = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(S, "..", "..", ".."))
LAB = os.path.join(REPO, "mod", "PortalMaterialLab", "Scripts", "main.lua")
sys.path.insert(0, os.path.join(REPO, "tools", "PortalHubConfig"))
import hubdata as hd  # noqa: E402

MOCK = re.search(r'MOCK = r"""(.*?)"""', open(os.path.join(S, "test_lab_assessment.py"), encoding="utf-8").read(), re.S).group(1)
LOOKS = re.search(r'LOOKS = r"""(.*?)"""', open(os.path.join(S, "test_lab_looks.py"), encoding="utf-8").read(), re.S).group(1)
# A Designer pad: the hub hid its effect component (SetVisibility(false, false)); the lab only reads bVisible.
DPAD = r"""
function new_dpad(id, look, x, vis)
    local pad = new_pad(id, look, {}, x)
    local eff = pad.ParticleLoop
    local e2 = setmetatable({}, { __index = function(_, k) if k == "bVisible" then return vis end return eff[k] end,
        __newindex = function(_, k) error("the lab wrote " .. tostring(k)) end })
    return setmetatable({}, { __index = function(_, k) if k == "ParticleLoop" then return e2 end return pad[k] end,
        __newindex = function(_, k) error("the lab wrote " .. tostring(k)) end })
end
"""

results = []


def check(name, cond, detail=""):
    results.append((name, bool(cond)))
    print(("PASS  " if cond else "FAIL  ") + name + (("   -> " + str(detail)) if detail and not cond else ""))


def lab():
    L = lupa.LuaRuntime(unpack_returned_tuples=True)
    L.execute(MOCK)
    L.execute(open(LAB, encoding="utf-8").read() + "\nLK_TEST = LK\n")      # the lab's LK is a main-chunk local: exposed for reading here only
    L.execute(LOOKS)
    L.execute(DPAD)
    return L


def logs(L):
    g = L.globals()
    return [g.LOGS[i] for i in range(1, len(g.LOGS) + 1)]


def calls(L):
    g = L.globals()
    return [g.CALLS2[i] for i in range(1, len(g.CALLS2) + 1)]


def has(L, text):
    return any(text in line for line in logs(L))


def press(L, key):
    L.execute("KEYS['%s'](); pump()" % key)


def shift_l(L):
    L.execute("KEYS['L'](); KEYS['L+SHIFT'](); pump()")       # UE4SS fires both on Shift + L


def to_effects(L):
    for _ in range(9):
        press(L, "OEM_FOUR")


src = open(LAB, encoding="utf-8").read()

print("=== keys and code shape")
check("Shift + L bound to LK.shift_l", re.search(r"RegisterKeyBind\(Key\.L, \{ ModifierKey\.SHIFT \}, function\(\) ExecuteInGameThread\(LK\.shift_l\)", src))
check("L stays bound to LK.next_overlay (effects mode wraps it)", re.search(r"RegisterKeyBind\(Key\.L, function\(\) ExecuteInGameThread\(LK\.next_overlay\)", src))
check("no new main-chunk local", len(re.findall(r"^local LK\b", src, re.M)) == 1 and "local EFFECTS" not in src)
check("no bare ExecuteWithDelay added", src.count("ExecuteWithDelay(") == 1)
others = "".join(open(os.path.join(REPO, "mod", m, "Scripts", "main.lua"), encoding="utf-8").read()
                 for m in ("PortalHub", "CordonaProbe", "PortalLogger", "CordonaDlcSurvey"))
check("no other mod of ours binds L", not re.search(r"Key\.L\b", others))

print("=== the parts table and the effects list")
L = lab()
g = L.globals()
parts = {k: [v[i] for i in range(1, len(v) + 1)] for k, v in g.LK_TEST.LOOK_PARTS.items()}
check("LOOK_PARTS matches the editor's DESIGN_PARTS for every look in it", all(parts[k] == hd.DESIGN_PARTS.get(k) for k in parts),
      [k for k in parts if parts[k] != hd.DESIGN_PARTS.get(k)])
eff = [g.LK_TEST.EFFECTS[i] for i in range(1, len(g.LK_TEST.EFFECTS) + 1)]
check("31 effects", len(eff) == 31, len(eff))
RING = {"portal", "portalmap", "rift", "Blackhole"}
ok_all, offered = True, set()
for e in eff:
    keep = [e.keep[i] for i in range(1, len(e.keep) + 1)]
    off_t = L.eval("LK_TEST.effect_off")(e)
    off = [off_t[i] for i in range(1, len(off_t) + 1)]
    look_parts = parts.get(e.look)
    if look_parts is None or sorted(keep + off) != sorted(look_parts) or set(keep) & set(off) or set(keep) & RING or not RING & set(look_parts) <= set(off):
        ok_all = False
        print("   bad effect:", e.name, keep, off)
    offered |= {(e.look, k) for k in keep}
check("each effect: keep + off = the look's parts, none kept is a ring part, every ring part off", ok_all)
missing = [(k, p) for k, ps in parts.items() for p in ps if p not in RING and (k, p) not in offered]
check("every non-ring part of those looks is in some effect", not missing, missing)
check("names are unique", len({e.name for e in eff}) == len(eff))

print("=== mode switch")
L = lab()
to_effects(L)
check("[ x9 = effects mode, logged with its help", has(L, "LOOK KEYS MODE ([): effects: L next effect, Shift + L the one before"))
check("mode switch alone makes no call", calls(L) == [], calls(L))

print("=== no pad nearby")
L.execute("PADS = { new_dpad('hub_A3', 'Niagara_Portal', 5000, false) }")
press(L, "L")
check("says no pad within 15 m, no call", has(L, "effect: no pad within 15 m") and calls(L) == [], calls(L))

print("=== L on a Designer pad")
L = lab()
to_effects(L)
L.execute("PADS = { new_dpad('hub_A3', 'Niagara_Portal', 100, false) }")
press(L, "L")
c = calls(L)
check("Garden attached to the pad's effect, relative offset, no pooling", c[:1] == ["spawn Niagara_Portal_Garden lt=0 pool=0"], c)
check("Garden's ring and sparks off, vines kept", "emit Niagara_Portal_Garden portal false" in c and "emit Niagara_Portal_Garden sparks false" in c
      and not any("Vine" in x for x in c), c)
check("logs the step: 1/31, the effect, the pad, its hidden effect component",
      has(L, "---- EFFECT (L) 1/31: Garden vines (Niagara_Portal_Garden: Vine1, Vine2") and has(L, "on hub_A3; its effect component holds Niagara_Portal, hidden (a Designer portal)"),
      logs(L)[-4:])
check("names SpawnSystemAttached before it runs", has(L, "untried native call next: NiagaraFunctionLibrary:SpawnSystemAttached (proven in CRD-039"))
check("logs the parts switched off", has(L, "  attached; parts off: portal, sparks. Watch the pad"))
press(L, "L")
c = calls(L)
check("second L: Garden vines removed, Garden sparks on (vines off)", c[3] == "destroy Niagara_Portal_Garden" and c[4] == "spawn Niagara_Portal_Garden lt=0 pool=0"
      and "emit Niagara_Portal_Garden Vine8 false" in c[5:] and not any("sparks" in x for x in c[5:]), c)
check("logs 2/31 Garden sparks", has(L, "---- EFFECT (L) 2/31: Garden sparks"))
shift_l(L)
check("Shift + L: back to 1/31 (Shift wins over the plain L that fires with it)", L.eval("LK_TEST.effect") == 1
      and any(l.startswith("[MaterialLab] ---- EFFECT (L) 1/31: Garden vines") for l in logs(L)[-4:]), (L.eval("LK_TEST.effect"), logs(L)[-4:]))
shift_l(L)
check("Shift + L from the first: off, the effect removed", L.eval("LK_TEST.effect") == 0 and logs(L)[-1].endswith("---- EFFECT (L): off") and calls(L)[-1] == "destroy Niagara_Portal_Garden",
      (L.eval("LK_TEST.effect"), logs(L)[-2:], calls(L)[-1:]))
shift_l(L)
check("Shift + L from off: the last one, Sun Disk smoke", L.eval("LK_TEST.effect") == 31 and has(L, "EFFECT (L) 31/31: Sun Disk smoke (Niagara_Portal_SunDisk: smoke)"))
c = calls(L)
check("... SunDisk with everything but smoke off (its black hole too)", "emit Niagara_Portal_SunDisk Blackhole false" in c[-5:] and "emit Niagara_Portal_SunDisk Swirl false" in c[-5:]
      and not any(x.endswith(" smoke false") for x in c[-5:]), c[-7:])
press(L, "L")
check("L from the last: off", L.eval("LK_TEST.effect") == 0 and calls(L)[-1] == "destroy Niagara_Portal_SunDisk")
seen = []
for _ in range(31):
    press(L, "L")
    seen.append(L.eval("LK_TEST.fx_label"))
check("31 presses walk every effect once", seen == [e.name for e in eff], seen)
spawns = [x for x in calls(L) if x.startswith("spawn ")]
check("every effect spawned with relative offset and no pooling", all(x.endswith(" lt=0 pool=0") for x in spawns) and len(spawns) >= 31)
press(L, "L")
check("32nd press: off again", L.eval("LK_TEST.effect") == 0 and has(L, "---- EFFECT (L): off"))

print("=== fitting an effect: O / P / M / N")
L = lab()
to_effects(L)
L.execute("PADS = { new_dpad('hub_A3', 'Niagara_Portal', 100, false) }")
press(L, "L")
press(L, "O")
check("O moves the effect up 10 cm", calls(L)[-1] == "loc Niagara_Portal_Garden 0 0 10", calls(L)[-1:])
check("the fit line names the effect", has(L, "OVERLAY FIT (O/P): Garden vines: offset X +0 Y +0 Z +10 cm"), logs(L)[-1:])
press(L, "M")
check("M scales it x1.1", calls(L)[-1] == "scale Niagara_Portal_Garden 1.100 1.100 1.100", calls(L)[-1:])
check("... named", has(L, "OVERLAY FIT (M/N): Garden vines: offset"))
press(L, "L")
press(L, "O")
check("the next effect starts again at 0 cm", calls(L)[-1] == "loc Niagara_Portal_Garden 0 0 10", calls(L)[-1:])

print("=== a pad whose effect component shows (Rift design, or a plain look)")
L = lab()
to_effects(L)
L.execute("PADS = { new_dpad('hub_C2', 'Niagara_Portal_Rift', 100, true) }")
press(L, "L")
check("logs that the effect component is visible", has(L, "its effect component holds Niagara_Portal_Rift, visible (not a Designer ring, or Rift)"))
L.execute("PADS = { new_pad('hub_A4', 'Niagara_Portal', {}, 100) }")
press(L, "L")
check("unreadable visibility is said, the effect still goes on (Garden sparks)", has(L, "visibility unreadable") and calls(L)[-10] == "spawn Niagara_Portal_Garden lt=0 pool=0", calls(L)[-11:])

print("=== overlay mode unchanged; Shift + L elsewhere")
L = lab()
L.execute("PADS = { new_pad('hub_A3', 'Niagara_Portal_Friendly_Red', { 'M_Portal_Friendly_Red' }, 100) }")
shift_l(L)
check("Shift + L outside effects mode: said, and plain L runs CRD-039's overlay as before", has(L, "Shift + L: effects mode only")
      and "spawn Niagara_Portal_Garden lt=0 pool=0" in calls(L) and has(L, "---- OVERLAY (L): Niagara_Portal_Garden"), calls(L))
press(L, "O")
check("overlay fit line still names the look", has(L, "OVERLAY FIT (O/P): Niagara_Portal_Garden: offset X +0 Y +0 Z +10 cm"), logs(L)[-1:])

print("=== effect facing: U / Shift + U (LuciDin after run 1: \"Stop them turning\")")
FACE = r"""
-- renderer properties objects of the loaded looks (writable, as the real ones are), and an effect that can be restarted
RENDS = {}
function new_rend(look, part, cls, facing, align)
    local r = { FacingMode = facing, Alignment = align }
    r.GetFullName = function() return cls .. " /Game/Particles/" .. look .. "." .. look .. ":" .. part .. "_0." .. cls .. "_0" end
    RENDS[#RENDS + 1] = { cls = cls, r = r }
    return r
end
IVY = new_rend("Niagara_Portal_Botanical_Green", "Ivy", "NiagaraSpriteRendererProperties", 0, 0)
RING = new_rend("Niagara_Portal_Botanical_Green", "portal", "NiagaraSpriteRendererProperties", 0, 0)
VINE = new_rend("Niagara_Portal_Garden", "Vine1", "NiagaraMeshRendererProperties", 2, nil)
local base_find = FindAllOf
function FindAllOf(name)
    if name == "NiagaraSpriteRendererProperties" or name == "NiagaraMeshRendererProperties" then
        local out = {}
        for _, x in ipairs(RENDS) do if x.cls == name then out[#out + 1] = x.r end end
        return out
    end
    return base_find(name)
end
local base_spawn = NFL.SpawnSystemAttached
NFL = setmetatable({}, { __index = function(_, k)
    if k == "SpawnSystemAttached" then
        return function(self, sys, ...)
            local fx = base_spawn(self, sys, ...)
            local n = sys:GetFName():ToString()
            return setmetatable({}, { __index = function(_, k2)
                if k2 == "ReinitializeSystem" then return function() CALLS2[#CALLS2 + 1] = "reinit " .. n end end
                return fx[k2]
            end, __newindex = function(_, k2) error("the lab wrote " .. tostring(k2)) end })
        end
    end
    if k == "IsValid" then return function() return true end end
    return nil
end })
"""
L = lab()
L.execute(FACE)
to_effects(L)
L.execute("PADS = { new_dpad('hub_A3', 'Niagara_Portal', 100, false) }")
press(L, "U")
check("U with no effect on: press L first, nothing written", has(L, "effect facing: no effect on (press L first)") and L.eval("IVY.FacingMode") == 0)
for _ in range(3):
    press(L, "L")                                   # 3/31: Botanical ivy (green)
check("on Botanical ivy (green)", L.eval("LK_TEST.fx_label") == "Botanical ivy (green)")
press(L, "U")
check("U writes the ivy's FacingMode 0 -> 1, not the ring's", L.eval("IVY.FacingMode") == 1 and L.eval("RING.FacingMode") == 0)
check("... logged with the look's own value and the read-back", has(L, "  Ivy (sprite): FaceCamera -> FaceCameraPlane (the look's own: FaceCamera); reads back FaceCameraPlane"), logs(L)[-4:])
check("... warns that it changes every pad with that look", has(L, "EVERY pad and effect with this look changes until the game restarts"))
check("... names the write before it", has(L, "untried native call next: writing FacingMode (enum byte) on a renderer properties object (proven in CRD-042)"))
n0 = len(calls(L))
press(L, "U")
c = calls(L)[n0:]
check("second U restarts the effect and switches its ring off again", c == ["reinit Niagara_Portal_Botanical_Green", "emit Niagara_Portal_Botanical_Green portal false"], c)
check("... logged", has(L, "---- EFFECT FACING (U): Botanical ivy (green) restarted: ok; parts off again: portal."))
press(L, "U")
check("third U: the next facing (1 -> 2), not a restart", L.eval("IVY.FacingMode") == 2 and calls(L)[-1] != "reinit Niagara_Portal_Botanical_Green")
for _ in range(3):
    press(L, "U"); press(L, "U")
check("FacingMode wraps after the sprite's 5 modes (2 -> 3 -> 4 -> 0)", L.eval("IVY.FacingMode") == 0, L.eval("IVY.FacingMode"))
L.execute("KEYS['U'](); KEYS['U+SHIFT'](); pump()")
check("Shift + U: the ivy's Alignment 0 -> 1 (Shift wins over the U that fires with it)", L.eval("IVY.Alignment") == 1 and L.eval("IVY.FacingMode") == 0)
check("... the untried write named first", has(L, "untried native call next: writing Alignment (enum byte) on a sprite renderer properties object: FIRST TIME"))
check("... logged", has(L, "  Ivy (sprite): VelocityAligned") is False and has(L, "  Ivy (sprite): Unaligned -> VelocityAligned (the look's own: Unaligned)"))
press(L, "U")
check("then U restarts", calls(L)[-2] == "reinit Niagara_Portal_Botanical_Green", calls(L)[-2:])
# a mesh effect: Garden vines
L = lab()
L.execute(FACE)
to_effects(L)
L.execute("PADS = { new_dpad('hub_A3', 'Niagara_Portal', 100, false) }")
press(L, "L")
press(L, "U")
check("Garden vines (mesh): FacingMode 2 -> 3 (CameraPosition -> CameraPlane)", L.eval("VINE.FacingMode") == 3 and has(L, "  Vine1 (mesh): CameraPosition -> CameraPlane"))
press(L, "L")                                       # a new effect (Garden sparks) forgets the pending restart
press(L, "L")                                       # ... Botanical ivy (green)
press(L, "U")
check("a new effect: the next U writes (no stale restart of the old effect)", L.eval("IVY.FacingMode") == 1 and not any(x.startswith("reinit Niagara_Portal_Garden") for x in calls(L)))
L.execute("KEYS['U+SHIFT'](); pump()")
press(L, "L"); press(L, "L"); press(L, "L"); press(L, "L"); press(L, "L")
L.execute("LK_TEST.effect = 0")
L.execute("KEYS['U+SHIFT'](); pump()")
check("Shift + U with no effect: press L first", logs(L)[-1].endswith("effect facing: no effect on (press L first)"), logs(L)[-1:])
# outside effects mode U and Shift + U do what they did
L = lab()
L.execute(FACE)
L.execute("PADS = { new_dpad('hub_A3', 'Niagara_Portal', 100, false) }")
press(L, "U")
check("U in overlay mode: unchanged (asks for an instance)", not has(L, "effect facing") and L.eval("IVY.FacingMode") == 0)
src2 = open(LAB, encoding="utf-8").read()
check("U and Shift + U still bound once each (no new keys for facing)", len(re.findall(r"RegisterKeyBind\(Key\.U\b", src2)) == 2)

failed = [n for n, ok in results if not ok]
print("\n%d checks, %d failed" % (len(results), len(failed)))
sys.exit(1 if failed else 0)
