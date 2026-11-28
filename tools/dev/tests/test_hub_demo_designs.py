# The author's demo designs (CRD-053, LuciDin 28 Nov): the package ships Mods\PortalHub\Presets\demo-designs.lua, and the hub reads it beside
# designs.lua as a second, read-only source, so the Custom Portal Demo preset's portals work for everyone without the player's designs.lua
# ever being written. The player's own design wins on a same name. A missing or broken demo file is skipped with one log line (and one
# again only when its state changes); a broken designs.lua still means no saved designs, the demo ones still load. Nothing writes either file.
#   python test_hub_demo_designs.py [path to a main.lua, default the repo's]
import sys, os, re, tempfile, shutil
sys.path.insert(0, os.path.join(os.environ.get("TEMP", ""), "pylib"))   # lupa fallback (pip install --target %TEMP%\pylib lupa)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "Cordona pylib"))   # lupa: <repo parent>\Cordona pylib first
import lupa

S = os.path.dirname(os.path.abspath(__file__))
HUB = os.path.join(S, "..", "..", "..", "mod", "PortalHub", "Scripts")
MAIN = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HUB, "main.lua")
MAIN_TEXT = open(MAIN, encoding="utf-8").read()

results = []
def check(name, cond, detail=""):
    results.append(bool(cond))
    print(("PASS  " if cond else "FAIL  ") + name + (("   -> " + str(detail)) if detail and not cond else ""))


def write(path, text, bom=False):
    with open(path, "wb") as f:
        f.write((b"\xef\xbb\xbf" if bom else b"") + text.encode("utf-8"))


CONFIG = ('return { portals = {\n'
          '  { slot = "A-3", name = "Flathill", destination = "fog_start", design = "Demo Arch" },\n'
          '  { slot = "A-4", name = "The Train", destination = "train_start", design = "Shared" },\n'
          '  { slot = "B-1", name = "Rise", destination = "rise_start", design = "Nowhere" },\n'
          '} }\n')
DEMO = ('return {\n'
        '    ["Demo Arch"] = { ring = "Arch_Col", tint = { 0.2, 0.6, 1.0 } },\n'
        '    ["Shared"] = { ring = "Round_Pri" },\n'
        '    ["Demo Hole"] = { ring = "BlackHole" },\n'
        '}\n')
MINE = 'return {\n    ["Shared"] = { ring = "Gothic_Con" },\n}\n'


def run(scripts, demo_path, designs_path):
    """A fresh Lua state (a game start): main.lua with config.lua, designs.lua and the demo file at the given paths."""
    L = lupa.LuaRuntime(unpack_returned_tuples=True)
    L.execute("package.path = [[%s\\?.lua;]]" % scripts)
    L.execute(open(os.path.join(S, "hub_mock.lua"), encoding="utf-8").read())
    L.execute('package.preload["config"] = nil; package.preload["designs"] = nil')
    L.execute("PORTALHUB_CONFIG_PATH = [[%s]]; PORTALHUB_MHE_PATH = [[%s]]; PORTALHUB_DESIGNS_PATH = [[%s]]; PORTALHUB_DEMO_DESIGNS_PATH = [[%s]]"
              % (os.path.join(scripts, "config.lua"), os.path.join(scripts, "none-mhe.lua"), designs_path, demo_path))
    L.execute('package.preload["manual_exits"] = function() return {} end')
    L.execute("function count_log(s) local n = 0; for _, l in ipairs(LOGS) do if l:find(s, 1, true) then n = n + 1 end end; return n end")
    L.execute("KEYS = {}; function RegisterKeyBind(key, a, b) KEYS[key] = b or a end")
    L.execute(MAIN_TEXT)
    return L


def n(L, s):
    return L.eval("count_log([==[%s]==])" % s)


tmp = tempfile.mkdtemp(prefix="crd053-demo-")
try:
    scripts = os.path.join(tmp, "Scripts")
    presets = os.path.join(tmp, "Presets")
    os.makedirs(scripts)
    os.makedirs(presets)
    shutil.copy(os.path.join(HUB, "slots.lua"), scripts)
    write(os.path.join(scripts, "config.lua"), CONFIG)
    demo = os.path.join(presets, "demo-designs.lua")
    mine = os.path.join(scripts, "designs.lua")

    # 1. demo file only (a fresh install: no designs.lua of the player's yet)
    write(demo, DEMO)
    L = run(scripts, demo, mine)
    check("demo only: one line counts the demo designs", n(L, "demo designs: 3 from Presets\\demo-designs.lua") == 1, [l for l in L.globals().LOGS.values() if "demo" in l])
    check("demo only: a portal naming a demo design finds it", n(L, "design 'Demo Arch' is not in designs.lua") == 0)
    check("demo only: a name in neither file still falls back with its line", n(L, "design 'Nowhere' is not in designs.lua") == 1)
    check("demo only: designs.lua's own count stays 0 (the demo ones are not the player's)", n(L, "0 saved design(s) in designs.lua") == 1)

    # 2. the player's designs.lua has a design of the same name: theirs is used, and the line says so
    write(mine, MINE)
    L = run(scripts, demo, mine)
    check("same name: the demo line counts only the demo designs used (2) and names the clash",
          n(L, "demo designs: 2 from Presets\\demo-designs.lua (1 more have the same name as one of yours; yours are used)") == 1)
    check("same name: designs.lua's own count is 1", n(L, "1 saved design(s) in designs.lua") == 1)
    check("same name: nothing is missing", n(L, "is not in designs.lua") == 1)       # only 'Nowhere'

    # 3. no demo file (an older package, or a manual install without it): skipped, one line
    os.remove(demo)
    L = run(scripts, demo, mine)
    check("no demo file: the hub loads and says so, once", n(L, "demo designs: no Presets\\demo-designs.lua, none used") == 1)
    check("no demo file: a demo-only name falls back to the default look", n(L, "design 'Demo Arch' is not in designs.lua") == 1)
    check("no demo file: the player's designs still load", n(L, "1 saved design(s) in designs.lua") == 1)

    # 4. a broken demo file: skipped with its error, the player's designs still load, no Lua error
    write(demo, "return { [\"Bad\"] = { ring = \n")
    try:
        L = run(scripts, demo, mine)
        ok = True
    except lupa.LuaError as e:
        ok, L = False, None
    check("broken demo file: the hub still loads", ok)
    if ok:
        check("broken demo file: one line names it and says it is not used", n(L, "demo designs: Presets\\demo-designs.lua can't be read (") == 1
              and n(L, "); not used") == 1)
        check("broken demo file: the player's designs still load", n(L, "1 saved design(s) in designs.lua") == 1)
    write(demo, "return 5\n")
    L = run(scripts, demo, mine)
    check("demo file not a table: skipped with its line", n(L, "can't be read (it did not return a table)") == 1)

    # 5. a broken designs.lua: no saved designs (as before), the demo ones still load
    write(demo, DEMO, bom=True)        # and a BOM on the demo file is fine
    write(mine, "return { [\"Shared\"] = \n")
    L = run(scripts, demo, mine)
    check("broken designs.lua: logged as before", n(L, "designs.lua can't be read (") == 1)
    check("broken designs.lua: the demo designs still load (all 3; a BOM is dropped)", n(L, "demo designs: 3 from Presets\\demo-designs.lua") == 1)

    # 6. a demo file changed since the last start is picked up at the next one; nothing writes either file
    write(mine, MINE)
    write(demo, DEMO)
    before = {p: open(p, "rb").read() for p in (demo, mine)}
    L = run(scripts, demo, mine)
    check("a second start with nothing changed: the same demo line", n(L, "demo designs: 2 from") == 1)
    check("nothing wrote either file", open(mine, "rb").read() == before[mine] and open(demo, "rb").read() == before[demo])
finally:
    shutil.rmtree(tmp, ignore_errors=True)

# 7. the code: the demo path is the package's Presets folder, read only; NUMPAD 1 (spawn_all calls Designs.load, tested with designs.lua
# in test_hub_designs.py) notices a changed demo file too, because the change key is taken over the merged list
body = MAIN_TEXT[MAIN_TEXT.index("function Designs.load()"):]
body = body[:body.index("\nend\n")]
check("Designs.load merges the demo designs before it takes the change key",
      body.index("Designs.read(Designs.DEMO_PATH") < body.index("local key = Designs.text(list)"))
check("the default demo path is Mods/PortalHub/Presets/demo-designs.lua beside Scripts",
      'or "ue4ss/Mods/PortalHub/Presets/demo-designs.lua"' in MAIN_TEXT)
check("main.lua opens files for reading only", all(m in ('"rb"', '"r"') for m in re.findall(r'io\.open\([^,]+,\s*("[a-z+]+")', MAIN_TEXT)))
check("no io.write / os.remove / os.rename in main.lua", not re.search(r"\bio\.write\b|\bos\.remove\b|\bos\.rename\b", MAIN_TEXT))

passed = sum(results)
print("%d checks, %d passed, %d failed" % (len(results), passed, len(results) - passed))
sys.exit(0 if passed == len(results) else 1)
